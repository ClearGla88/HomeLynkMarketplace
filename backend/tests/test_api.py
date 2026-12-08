"""End-to-end API tests against a seeded temporary database."""

import uuid

import pytest

from conftest import auth_headers, token_for

PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


def _signup(client, role, **extra):
    email = f"{role}-{uuid.uuid4().hex[:8]}@homelynk.example"
    payload = {"email": email, "password": "correct horse 42", "name": f"Test {role}", "role": role, **extra}
    response = client.post("/api/auth/signup", json=payload)
    assert response.status_code == 201, response.text
    body = response.json()
    client.cookies.clear()  # keep the shared client cookie-free; these tests use bearer tokens
    return token_for(client, email, "correct horse 42"), body["user"]


# ------------------------------------------------------------------------ basics


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"


def test_signup_login_and_me(client):
    headers, user = _signup(client, "homeowner", town="Barrie")
    assert user["role"] == "homeowner" and user["initials"] == "TH"
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["email"] == user["email"]

    duplicate = client.post(
        "/api/auth/signup",
        json={"email": user["email"].upper(), "password": "another pass 1", "name": "X", "role": "homeowner"},
    )
    assert duplicate.status_code == 409

    bad = client.post("/api/auth/login", json={"email": user["email"], "password": "wrong password"})
    assert bad.status_code == 401
    unknown = client.post("/api/auth/login", json={"email": "nobody@homelynk.example", "password": "whatever1"})
    assert unknown.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


def test_signup_rejects_unknown_role_and_extra_fields(client):
    for staff_role in ("admin", "pm"):
        r = client.post(
            "/api/auth/signup",
            json={"email": f"{staff_role}x@homelynk.example", "password": "password123", "name": "A", "role": staff_role},
        )
        assert r.status_code == 422, staff_role
    r = client.post(
        "/api/auth/signup",
        json={"email": "x@homelynk.example", "password": "password123", "name": "A", "role": "homeowner", "credit_balance": 999},
    )
    assert r.status_code == 422


def test_profile_update_rules(client, jordan, sam):
    # The plan is paid for through billing, never set directly.
    assert client.patch("/api/auth/me", json={"plan": "pro"}, headers=jordan).status_code == 422
    r = client.patch("/api/auth/me", json={"reply_time": "~1 hr"}, headers=sam)
    assert r.status_code == 403
    r = client.patch("/api/auth/me", json={"reply_time": "~1 hr"}, headers=jordan)
    assert r.status_code == 200 and r.json()["reply_time"] == "~1 hr"


# ----------------------------------------------------------------------- tools


@pytest.fixture
def member(client):
    return token_for(client, "sam@homelynk.example")


def test_budget_planner_is_members_only(client):
    # Aric's spec: logged-out visitors are asked to log in or create a free account.
    assert client.get("/api/estimate/options").status_code == 401
    r = client.post("/api/estimate", json={"project_type": "basement", "sqft": 900, "finish": "mid"})
    assert r.status_code == 401
    # The calculators on the public pages stay open.
    assert client.post("/api/pm/fee", json={"cost": 30000}).status_code == 200


def test_estimate_endpoint(client, member):
    payload = {"project_type": "basement", "sqft": 900, "finish": "mid", "region": "barrie", "budget": 40000}
    r = client.post("/api/estimate", json=payload, headers=member)
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["low"], body["high"], round(body["monthly"])) == (57000, 83000, 348)
    assert body["contingency_pct"] == 15
    assert body["pm_minimum_project"] == 5_000
    assert body["breakdown"][-1]["label"] == "HST (13%)"


def test_estimate_validation(client, member):
    r = client.post("/api/estimate", headers=member, json={"project_type": "basement", "sqft": 900, "finish": "mid", "extras": ["island"]})
    assert r.status_code == 422
    r = client.post("/api/estimate", headers=member, json={"project_type": "bathroom", "sqft": 5000, "finish": "mid"})
    assert r.status_code == 422
    r = client.post("/api/estimate", headers=member, json={"project_type": "pool", "sqft": 100, "finish": "mid"})
    assert r.status_code == 422


def test_estimate_options(client, member):
    body = client.get("/api/estimate/options", headers=member).json()
    assert body["defaults"]["project_type"] == "basement"
    assert len(body["project_types"]) == 8
    assert body["defaults"]["contingency_pct"] == 15
    assert all(t["unit"] == "sq ft" for t in body["project_types"] if t["key"] in ("kitchen", "bathroom"))


def test_financing_and_pm_fee_endpoints(client):
    r = client.post("/api/financing/calc", json={"amount": 40000, "rate": 7, "years": 10})
    assert r.status_code == 200 and round(r.json()["monthly"]) == 464
    r = client.post("/api/pm/fee", json={"cost": 60000})
    assert r.status_code == 200 and r.json()["fee"] == 7000
    assert client.post("/api/financing/calc", json={"amount": -5, "rate": 7, "years": 10}).status_code == 422


def test_bid_fee_quote(client):
    assert client.get("/api/bids/fee", params={"value": 10500}).json()["fee"] == 25
    assert client.get("/api/bids/fee", params={"value": 10500, "plan": "pro"}).json()["fee"] == 0


# ----------------------------------------------------------------------- leads


def test_leads(client, riley, sam, lead_mailer):
    base = {"kind": "pm_consultation", "name": "Pat Lee", "email": "pat@homelynk.example", "details": {"budget": "$50k"}}
    assert client.post("/api/leads", json={**base, "consent": False}).status_code == 422
    ok = client.post("/api/leads", json={**base, "consent": True})
    assert ok.status_code == 201 and ok.json()["ok"] is True
    bot = client.post("/api/leads", json={**base, "consent": True, "name": "Bot", "website": "http://spam"})
    assert bot.status_code == 201

    listed = client.get("/api/leads", headers=riley)
    assert listed.status_code == 200
    names = [lead["name"] for lead in listed.json()]
    assert "Pat Lee" in names and "Bot" not in names
    assert client.get("/api/leads", headers=sam).status_code == 403


# -------------------------------------------------------------- homeowner flow


def _projects(client, headers, scope="mine"):
    r = client.get("/api/projects", params={"scope": scope}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_seeded_homeowner_projects(client, sam):
    projects = _projects(client, sam)
    titles = [p["title"] for p in projects]
    assert titles[:2] == ["Bathroom, 120 sq ft", "Basement finishing, 850 sq ft"]
    basement = projects[1]
    assert basement["interested_count"] == 5 and basement["chosen_count"] == 0


def test_choose_up_to_three(client, sam):
    basement = next(p for p in _projects(client, sam) if p["project_type"] == "basement")
    summary = client.get(f"/api/projects/{basement['id']}/match", headers=sam).json()
    ids = [c["id"] for c in summary["contractors"]]
    assert len(ids) == 5 and all(c["phone"] is None for c in summary["contractors"])

    for contractor_id in ids[:3]:
        r = client.post(f"/api/projects/{basement['id']}/match/{contractor_id}/choose", headers=sam)
        assert r.status_code == 200
    chosen = [c for c in r.json()["contractors"] if c["match_status"] == "chosen"]
    assert len(chosen) == 3 and all(c["phone"] for c in chosen)

    fourth = client.post(f"/api/projects/{basement['id']}/match/{ids[3]}/choose", headers=sam)
    assert fourth.status_code == 409

    undo = client.delete(f"/api/projects/{basement['id']}/match/{ids[0]}/choose", headers=sam)
    assert undo.status_code == 200 and undo.json()["chosen"] == 2


def test_lead_interest_and_contact_privacy(client, sam, jordan):
    leads = _projects(client, jordan, scope="leads")
    assert len(leads) == 2
    bathroom = next(p for p in leads if p["project_type"] == "bathroom")
    assert bathroom["owner"]["name"] == "Homeowner"
    assert bathroom["homeowner_contact"] is None
    assert bathroom["my_match_status"] == "invited"

    r = client.post(f"/api/projects/{bathroom['id']}/match/interest", headers=jordan)
    assert r.status_code == 200 and r.json()["my_match_status"] == "interested"

    summary = client.get(f"/api/projects/{bathroom['id']}/match", headers=sam).json()
    jordan_card = next(c for c in summary["contractors"] if c["company"] == "Reid Renovations")
    client.post(f"/api/projects/{bathroom['id']}/match/{jordan_card['id']}/choose", headers=sam)

    seen = client.get(f"/api/projects/{bathroom['id']}", headers=jordan).json()
    assert seen["my_match_status"] == "chosen"
    assert seen["homeowner_contact"]["name"] == "Sam Taylor"


def test_new_homeowner_project_invites_contractors(client, sam, jordan):
    r = client.post(
        "/api/projects",
        json={"project_type": "kitchen", "size_sqft": 160, "town": "Barrie", "budget_low": 25000, "budget_high": 50000, "timeline": "3–6 months"},
        headers=sam,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["title"] == "Kitchen, 160 sq ft"
    assert body["invited_count"] > 0
    lead_ids = [p["id"] for p in _projects(client, jordan, scope="leads")]
    assert body["id"] in lead_ids


def test_project_role_and_ownership_rules(client, sam, jordan):
    r = client.post("/api/projects", json={"project_type": "deck", "town": "Barrie"}, headers=jordan)
    assert r.status_code == 403
    r = client.post(
        "/api/projects",
        json={"kind": "trade_package", "trade": "painting", "title": "Paint", "town": "Barrie", "price_low": 1000, "price_high": 2000},
        headers=sam,
    )
    assert r.status_code == 403

    other, _ = _signup(client, "homeowner")
    sams_project = _projects(client, sam)[0]
    assert client.get(f"/api/projects/{sams_project['id']}", headers=other).status_code == 404
    assert client.get(f"/api/projects/{sams_project['id']}/match", headers=other).status_code == 404
    assert client.patch(f"/api/projects/{sams_project['id']}", json={"title": "Mine now"}, headers=other).status_code == 404
    assert client.delete(f"/api/projects/{sams_project['id']}", headers=other).status_code == 404


def test_homeowner_can_edit_and_close_project(client, sam):
    created = client.post("/api/projects", json={"project_type": "roofing", "town": "Essa"}, headers=sam).json()
    r = client.patch(f"/api/projects/{created['id']}", json={"title": "New roof before winter", "status": "closed"}, headers=sam)
    assert r.status_code == 200 and r.json()["status"] == "closed"
    assert client.delete(f"/api/projects/{created['id']}", headers=sam).status_code == 204


# ------------------------------------------------------------------ bid board


def test_bid_board_and_bidding(client, jordan):
    board = _projects(client, jordan, scope="board")
    assert len(board) == 3
    assert all(p["price_check"] == "passed" and p["bid_fee"] == 25 for p in board)
    electrical = next(p for p in board if p["trade"] == "electrical")
    assert electrical["bid_count"] == 3

    r = client.post("/api/bids", json={"project_id": electrical["id"], "amount": 10900, "message": "Can start Jan 20."}, headers=jordan)
    assert r.status_code == 201, r.text
    assert r.json()["fee"] == 25
    again = client.post("/api/bids", json={"project_id": electrical["id"], "amount": 10000}, headers=jordan)
    assert again.status_code == 409

    mine = client.get("/api/bids", headers=jordan).json()
    assert any(b["project_id"] == electrical["id"] for b in mine)

    bid_id = r.json()["id"]
    assert client.delete(f"/api/bids/{bid_id}", headers=jordan).status_code == 204


def test_package_owner_awards_a_bid(client, jordan):
    own = [p for p in _projects(client, jordan) if p["kind"] == "trade_package"]
    tile = next(p for p in own if p["trade"] == "tile_flooring")
    assert client.post("/api/bids", json={"project_id": tile["id"], "amount": 5000}, headers=jordan).status_code == 409

    bids = client.get("/api/bids", params={"project_id": tile["id"]}, headers=jordan).json()
    assert [b["amount"] for b in bids] == [5200, 5800]
    assert all(b["bidder"]["phone"] is None for b in bids)

    award = client.post(f"/api/bids/{bids[0]['id']}/award", headers=jordan)
    assert award.status_code == 200
    assert award.json()["status"] == "awarded" and award.json()["bidder"]["phone"]
    after = client.get("/api/bids", params={"project_id": tile["id"]}, headers=jordan).json()
    assert sorted(b["status"] for b in after) == ["awarded", "declined"]
    assert client.post(f"/api/bids/{bids[1]['id']}/award", headers=jordan).status_code == 409


def test_low_package_is_held_and_hidden(client, jordan):
    r = client.post(
        "/api/projects",
        json={
            "kind": "trade_package",
            "trade": "electrical",
            "title": "Whole-house rewire",
            "town": "Barrie",
            "size_sqft": 2000,
            "price_low": 2000,
            "price_high": 3000,
        },
        headers=jordan,
    )
    assert r.status_code == 201
    assert r.json()["status"] == "held" and r.json()["price_check"] == "held"
    assert "below typical" in r.json()["price_check_note"]

    sub, _ = _signup(client, "contractor", trade="electrical")
    board_ids = [p["id"] for p in _projects(client, sub, scope="board")]
    assert r.json()["id"] not in board_ids

    fixed = client.patch(f"/api/projects/{r.json()['id']}", json={"price_low": 14000, "price_high": 18000}, headers=jordan)
    assert fixed.json()["status"] == "open" and fixed.json()["price_check"] == "passed"


def test_package_price_range_cant_be_cleared(client, jordan):
    created = client.post(
        "/api/projects",
        json={
            "kind": "trade_package",
            "trade": "painting",
            "title": "Garage and porch paint",
            "town": "Barrie",
            "price_low": 3000,
            "price_high": 4500,
        },
        headers=jordan,
    ).json()
    url = f"/api/projects/{created['id']}"
    for body in ({"price_low": None}, {"price_high": None}, {"price_low": None, "price_high": None}):
        r = client.patch(url, json=body, headers=jordan)
        assert r.status_code == 422, (body, r.text)
        assert r.json()["detail"] == "Enter the price range you expect to pay."
    kept = client.get(url, headers=jordan).json()
    assert (kept["price_low"], kept["price_high"], kept["status"]) == (3000, 4500, "open")
    # The size is optional, so clearing it is still allowed.
    assert client.patch(url, json={"size_sqft": None}, headers=jordan).status_code == 200
    assert client.delete(url, headers=jordan).status_code == 204


def test_flag_holds_package_and_only_confirmed_review_credits_fees(client, admin):
    keystone = auth_headers(client, "keystone")
    created = client.post(
        "/api/projects",
        json={
            "kind": "trade_package",
            "trade": "painting",
            "title": "Interior paint, three bedrooms",
            "town": "Barrie",
            "size_sqft": 900,
            "price_low": 3000,
            "price_high": 4500,
        },
        headers=keystone,
    ).json()
    assert created["status"] == "open"

    sub = auth_headers(client, "northline")
    northline_id = client.get("/api/auth/me", headers=sub).json()["id"]
    topped = client.post(f"/api/admin/users/{northline_id}/credits", json={"amount": 50, "note": "Test credit"}, headers=admin)
    assert topped.status_code == 200, topped.text
    bid = client.post("/api/bids", json={"project_id": created["id"], "amount": 3900}, headers=sub)
    assert bid.status_code == 201 and bid.json()["fee"] == 10
    assert client.get("/api/auth/me", headers=sub).json()["credit_balance"] == 40

    r = client.post(f"/api/projects/{created['id']}/flag", headers=sub)
    assert r.status_code == 200
    assert r.json()["status"] == "held"
    assert client.get("/api/auth/me", headers=sub).json()["credit_balance"] == 40
    revised = client.patch(f"/api/projects/{created['id']}", json={"price_low": 4000, "price_high": 5000}, headers=keystone)
    assert revised.json()["status"] == "held"
    assert client.patch(f"/api/projects/{created['id']}", json={"status": "closed"}, headers=keystone).status_code == 409
    assert client.delete(f"/api/projects/{created['id']}", headers=keystone).status_code == 409
    confirmed = client.post(f"/api/admin/packages/{created['id']}/confirm-low-price", headers=admin)
    assert confirmed.status_code == 200
    assert client.post(f"/api/admin/packages/{created['id']}/confirm-low-price", headers=admin).status_code == 200

    me = client.get("/api/auth/me", headers=sub).json()
    assert me["credit_balance"] == 50  # The fee was credited once, after confirmation.


def test_confirmed_price_issue_returns_withdrawn_bid_fees_once(client, admin):
    owner = auth_headers(client, "keystone")
    sub = auth_headers(client, "northline")
    account = client.get("/api/auth/me", headers=sub).json()
    initial = account["credit_balance"]
    client.post(f"/api/admin/users/{account['id']}/credits", json={"amount": 50, "note": "Test credit"}, headers=admin)
    project = client.post(
        "/api/projects",
        json={
            "kind": "trade_package", "trade": "painting", "title": "Withdrawn bid review", "town": "Barrie",
            "size_sqft": 900, "price_low": 3000, "price_high": 4500,
        },
        headers=owner,
    ).json()
    first = client.post("/api/bids", json={"project_id": project["id"], "amount": 3900}, headers=sub).json()
    assert client.delete(f"/api/bids/{first['id']}", headers=sub).status_code == 204
    second = client.post("/api/bids", json={"project_id": project["id"], "amount": 4000}, headers=sub).json()
    assert client.post(f"/api/projects/{project['id']}/flag", headers=sub).status_code == 200
    assert client.delete(f"/api/bids/{second['id']}", headers=sub).status_code == 204
    assert client.get("/api/auth/me", headers=sub).json()["credit_balance"] == initial + 30
    assert client.post(f"/api/admin/packages/{project['id']}/confirm-low-price", headers=admin).status_code == 200
    assert client.post(f"/api/admin/packages/{project['id']}/confirm-low-price", headers=admin).status_code == 200
    assert client.get("/api/auth/me", headers=sub).json()["credit_balance"] == initial + 50


# ------------------------------------------------------------------- products


def test_public_products_and_supplier_crud(client, alex):
    public = client.get("/api/products", params={"project_type": "kitchen"}).json()
    assert [p["name"] for p in public] == ["Quartz countertop package", "Shaker cabinet collection"]
    assert public[0]["impressions"] is None  # stats stay private

    bad = client.post(
        "/api/products",
        json={"name": "Sneaky", "category": "Tile", "project_type": "bathroom", "link_url": "javascript:alert(1)"},
        headers=alex,
    )
    assert bad.status_code == 422

    created = client.post(
        "/api/products",
        json={"name": "Porcelain tile sale", "category": "Tile", "project_type": "bathroom", "offer": "15% off for HomeLynk homeowners", "link_url": "https://example.com/tile"},
        headers=alex,
    )
    assert created.status_code == 201, created.text
    product_id = created.json()["id"]

    paused = client.patch(f"/api/products/{product_id}", json={"status": "paused"}, headers=alex)
    assert paused.json()["status"] == "paused"
    public_bath = client.get("/api/products", params={"project_type": "bathroom"}).json()
    assert product_id not in [p["id"] for p in public_bath]

    rival, _ = _signup(client, "supplier", company="Rival Supply")
    assert client.patch(f"/api/products/{product_id}", json={"name": "Hijacked"}, headers=rival).status_code == 404
    assert client.delete(f"/api/products/{product_id}", headers=rival).status_code == 404
    assert client.delete(f"/api/products/{product_id}", headers=alex).status_code == 204


def test_product_click_and_impressions(client, alex):
    shown = client.get("/api/products", params={"project_type": "kitchen", "track": True}).json()
    client.post(f"/api/products/{shown[0]['id']}/click")
    mine = client.get("/api/products", params={"scope": "mine", "project_type": "kitchen"}, headers=alex).json()
    quartz = next(p for p in mine if p["id"] == shown[0]["id"])
    assert quartz["impressions"] >= 1 and quartz["clicks"] >= 1


def test_product_targets_multiple_project_types_and_can_be_retargeted(client, alex):
    created = client.post(
        "/api/products",
        json={
            "name": "Multi-room tile",
            "category": "Tile",
            "project_types": ["kitchen", "bathroom"],
            "photo_url": "https://example.com/tile.jpg",
        },
        headers=alex,
    )
    assert created.status_code == 201, created.text
    product = created.json()
    assert set(product["project_types"]) == {"kitchen", "bathroom"}
    for kind in ("kitchen", "bathroom"):
        assert product["id"] in [p["id"] for p in client.get("/api/products", params={"project_type": kind}).json()]
    updated = client.patch(
        f"/api/products/{product['id']}",
        json={"project_types": ["bathroom", "deck"]},
        headers=alex,
    )
    assert updated.status_code == 200 and set(updated.json()["project_types"]) == {"bathroom", "deck"}
    assert product["id"] not in [p["id"] for p in client.get("/api/products", params={"project_type": "kitchen"}).json()]
    assert product["id"] in [p["id"] for p in client.get("/api/products", params={"project_type": "deck"}).json()]
    assert client.patch(f"/api/products/{product['id']}", json={"project_types": []}, headers=alex).status_code == 422
    client.delete(f"/api/products/{product['id']}", headers=alex)


def test_products_mine_requires_supplier(client, sam):
    assert client.get("/api/products", params={"scope": "mine"}).status_code == 401
    assert client.get("/api/products", params={"scope": "mine"}, headers=sam).status_code == 403
    r = client.post("/api/products", json={"name": "X1", "category": "Tile", "project_type": "deck"}, headers=sam)
    assert r.status_code == 403


# -------------------------------------------------------------------- uploads


def test_image_upload(client, alex):
    files = {"file": ("dot.png", PNG_1PX, "image/png")}
    assert client.post("/api/uploads", files=files).status_code == 401
    r = client.post("/api/uploads", files=files, headers=alex)
    assert r.status_code == 201, r.text
    url = r.json()["url"]
    assert url.startswith("/uploads/") and url.endswith(".png")
    served = client.get(url)
    assert served.status_code == 200 and served.headers["x-content-type-options"] == "nosniff"

    fake = client.post("/api/uploads", files={"file": ("x.png", b"<svg onload=alert(1)>", "image/png")}, headers=alex)
    assert fake.status_code == 415
