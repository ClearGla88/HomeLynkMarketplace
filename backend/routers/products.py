"""Supplier placements shown next to budget-planner estimates."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from database import get_db
from models import Product, ProductProjectType, User
from schemas import ProductCreate, ProductOut, ProductUpdate, ProjectTypeKey
from ratelimit import client_ip, limit_by_ip, limit_by_user, limiter
from security import get_optional_user, require_role
from settings import settings
from serializers import product_out

router = APIRouter(prefix="/api/products", tags=["products"])

MAX_PRODUCTS_PER_SUPPLIER = 50


def _own_product(db: Session, product_id: int, user: User) -> Product:
    product = db.get(Product, product_id)
    if product is None or product.supplier_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "We couldn't find that product.")
    return product


@router.get("", response_model=list[ProductOut])
def list_products(
    request: Request,
    project_type: ProjectTypeKey | None = None,
    scope: Literal["public", "mine"] = "public",
    limit: int = Query(6, ge=1, le=50),
    track: bool = False,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = select(Product).options(joinedload(Product.supplier), selectinload(Product.placements))
    if scope == "mine":
        if user is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please log in to continue.")
        if user.role != "supplier":
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only supplier accounts have products.")
        query = query.where(Product.supplier_id == user.id)
        if project_type:
            query = query.where(Product.placements.any(ProductProjectType.project_type == project_type))
        products = db.scalars(query.order_by(Product.created_at, Product.id)).all()
        return [product_out(p, include_stats=True) for p in products]

    query = query.where(Product.status == "showing")
    if project_type:
        query = query.where(Product.placements.any(ProductProjectType.project_type == project_type))
    products = db.scalars(query.order_by(Product.created_at, Product.id).limit(limit)).all()
    # Count an impression at most 30 times an hour per visitor, so reloading can't inflate results.
    counted = not settings.rate_limits_enabled or limiter.hit("impressions", client_ip(request), 30, 3600)[0]
    if track and products and counted:
        for product in products:
            product.impressions += 1
        db.commit()
    return [product_out(p) for p in products]


@router.post(
    "",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[limit_by_user("add-product", 60, 3600)],
)
def create_product(body: ProductCreate, user: User = Depends(require_role("supplier")), db: Session = Depends(get_db)) -> dict:
    count = db.scalar(select(func.count()).select_from(Product).where(Product.supplier_id == user.id)) or 0
    if count >= MAX_PRODUCTS_PER_SUPPLIER:
        raise HTTPException(status.HTTP_409_CONFLICT, "You've reached the product limit for your account.")
    data = body.model_dump()
    project_types = data.pop("project_types")
    product = Product(
        supplier=user,
        status="showing",
        impressions=0,
        clicks=0,
        placements=[ProductProjectType(project_type=key) for key in project_types],
        **data,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product_out(product, include_stats=True)


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: int,
    body: ProductUpdate,
    user: User = Depends(require_role("supplier")),
    db: Session = Depends(get_db),
) -> dict:
    product = _own_product(db, product_id, user)
    data = body.model_dump(exclude_unset=True)
    project_types = data.pop("project_types", None)
    if project_types is not None:
        selected = list(dict.fromkeys(project_types))
        existing = {placement.project_type: placement for placement in product.placements}
        product.placements[:] = [existing[key] if key in existing else ProductProjectType(project_type=key) for key in selected]
        product.project_type = selected[0]
    for field, value in data.items():
        if value is None and field in ("name", "category", "status"):
            continue
        if field == "offer" and value is None:
            value = ""
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product_out(product, include_stats=True)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, user: User = Depends(require_role("supplier")), db: Session = Depends(get_db)) -> Response:
    product = _own_product(db, product_id, user)
    db.delete(product)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{product_id}/click", dependencies=[limit_by_ip("product-click", 60, 3600)])
def record_click(product_id: int, db: Session = Depends(get_db)) -> dict:
    product = db.get(Product, product_id)
    if product is None or product.status != "showing":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That offer isn't available.")
    product.clicks += 1
    db.commit()
    return {"ok": True, "link_url": product.link_url}
