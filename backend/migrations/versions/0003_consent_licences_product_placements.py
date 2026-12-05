"""Marketing consent, licence expiry and multiple product placements.

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("licence_expires_on", sa.Date(), nullable=True))
        batch.add_column(sa.Column("marketing_opt_in", sa.Boolean(), server_default=sa.false(), nullable=False))
        batch.add_column(sa.Column("marketing_consent_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("marketing_consent_version", sa.String(40), nullable=True))
    with op.batch_alter_table("matches") as batch:
        batch.add_column(sa.Column("lead_fee", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("lead_fee_paid", sa.Boolean(), server_default=sa.false(), nullable=False))
    with op.batch_alter_table("credit_entries") as batch:
        batch.add_column(sa.Column("match_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("project_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("refund_of_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_credit_entries_match_id_matches", "matches", ["match_id"], ["id"], ondelete="SET NULL")
        batch.create_foreign_key("fk_credit_entries_project_id_projects", "projects", ["project_id"], ["id"], ondelete="SET NULL")
        batch.create_foreign_key("fk_credit_entries_refund_of_id_credit_entries", "credit_entries", ["refund_of_id"], ["id"], ondelete="SET NULL")
        batch.create_unique_constraint("uq_credit_entries_match_id", ["match_id"])
        batch.create_unique_constraint("uq_credit_entries_refund_of_id", ["refund_of_id"])
        batch.drop_constraint("ck_credit_entries_kind", type_="check")
        batch.create_check_constraint("ck_credit_entries_kind", "kind IN ('topup', 'bid_fee', 'lead_fee', 'refund', 'adjustment')")
    op.create_index("ix_credit_entries_project_id", "credit_entries", ["project_id"])
    op.execute(
        "UPDATE credit_entries SET project_id = (SELECT project_id FROM bids WHERE bids.id = credit_entries.bid_id) "
        "WHERE kind = 'bid_fee' AND bid_id IS NOT NULL"
    )
    with op.batch_alter_table("leads") as batch:
        batch.add_column(sa.Column("marketing_consent_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("marketing_consent_version", sa.String(40), nullable=True))
        batch.add_column(sa.Column("marketing_unsubscribed_at", sa.DateTime(timezone=True), nullable=True))
        batch.drop_constraint("ck_leads_kind", type_="check")
        batch.create_check_constraint(
            "ck_leads_kind",
            "kind IN ('early_access', 'financing', 'pm_consultation', 'bidding_early_access', 'supplier_inquiry', 'contact')",
        )
    op.create_table(
        "product_project_types",
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("project_type", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("product_id", "project_type"),
    )
    op.create_index("ix_product_project_types_project_type", "product_project_types", ["project_type"])
    op.execute(
        "INSERT INTO product_project_types (product_id, project_type) "
        "SELECT id, project_type FROM products"
    )


def downgrade() -> None:
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM leads WHERE kind = 'contact'")).scalar():
        raise RuntimeError("Cannot downgrade while contact requests exist; preserve them before downgrading.")
    if op.get_bind().execute(sa.text(
        "SELECT COUNT(*) FROM leads WHERE marketing_consent_at IS NOT NULL "
        "OR marketing_consent_version IS NOT NULL OR marketing_unsubscribed_at IS NOT NULL"
    )).scalar():
        raise RuntimeError("Cannot downgrade while email consent history would be lost.")
    if op.get_bind().execute(sa.text(
        "SELECT COUNT(*) FROM users WHERE marketing_opt_in = true "
        "OR marketing_consent_at IS NOT NULL OR marketing_consent_version IS NOT NULL"
    )).scalar():
        raise RuntimeError("Cannot downgrade while account email consent history would be lost.")
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM users WHERE licence_expires_on IS NOT NULL")).scalar():
        raise RuntimeError("Cannot downgrade while licence verification dates would be lost.")
    if op.get_bind().execute(sa.text(
        "SELECT COUNT(*) FROM matches WHERE lead_fee IS NOT NULL OR lead_fee_paid = true"
    )).scalar():
        raise RuntimeError("Cannot downgrade while homeowner lead fee history would be lost.")
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM credit_entries WHERE kind = 'lead_fee'")).scalar():
        raise RuntimeError("Cannot downgrade while homeowner lead charges exist; preserve them before downgrading.")
    if op.get_bind().execute(sa.text(
        "SELECT COUNT(*) FROM credit_entries WHERE refund_of_id IS NOT NULL "
        "OR (project_id IS NOT NULL AND NOT EXISTS "
        "(SELECT 1 FROM bids WHERE bids.id = credit_entries.bid_id AND bids.project_id = credit_entries.project_id))"
    )).scalar():
        raise RuntimeError("Cannot downgrade while bid refund history would be lost.")
    if op.get_bind().execute(sa.text(
        "SELECT COUNT(*) FROM products WHERE "
        "(SELECT COUNT(*) FROM product_project_types WHERE product_id = products.id) <> 1 "
        "OR NOT EXISTS (SELECT 1 FROM product_project_types WHERE product_id = products.id "
        "AND project_type = products.project_type)"
    )).scalar():
        raise RuntimeError("Cannot downgrade while additional product placements would be lost.")
    op.drop_index("ix_product_project_types_project_type", table_name="product_project_types")
    op.drop_table("product_project_types")
    with op.batch_alter_table("leads") as batch:
        batch.drop_constraint("ck_leads_kind", type_="check")
        batch.create_check_constraint(
            "ck_leads_kind",
            "kind IN ('early_access', 'financing', 'pm_consultation', 'bidding_early_access', 'supplier_inquiry')",
        )
        batch.drop_column("marketing_unsubscribed_at")
        batch.drop_column("marketing_consent_version")
        batch.drop_column("marketing_consent_at")
    op.drop_index("ix_credit_entries_project_id", table_name="credit_entries")
    with op.batch_alter_table("credit_entries") as batch:
        batch.drop_constraint("ck_credit_entries_kind", type_="check")
        batch.create_check_constraint("ck_credit_entries_kind", "kind IN ('topup', 'bid_fee', 'refund', 'adjustment')")
        batch.drop_constraint("uq_credit_entries_match_id", type_="unique")
        batch.drop_constraint("uq_credit_entries_refund_of_id", type_="unique")
        batch.drop_constraint("fk_credit_entries_match_id_matches", type_="foreignkey")
        batch.drop_constraint("fk_credit_entries_project_id_projects", type_="foreignkey")
        batch.drop_constraint("fk_credit_entries_refund_of_id_credit_entries", type_="foreignkey")
        batch.drop_column("match_id")
        batch.drop_column("project_id")
        batch.drop_column("refund_of_id")
    with op.batch_alter_table("matches") as batch:
        batch.drop_column("lead_fee_paid")
        batch.drop_column("lead_fee")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("marketing_consent_version")
        batch.drop_column("marketing_consent_at")
        batch.drop_column("marketing_opt_in")
        batch.drop_column("licence_expires_on")
