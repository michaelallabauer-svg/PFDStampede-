"""create pdf stamp template tables

Revision ID: 20260424_0001
Revises:
Create Date: 2026-04-24 12:00:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260424_0001"
down_revision = None
branch_labels = None
depends_on = None


stamp_item_kind = sa.Enum("INDEX_TEXT", "STATIC_TEXT", "IMAGE", name="stampitemkind")
horizontal_anchor = sa.Enum("LEFT", "CENTER", "RIGHT", name="horizontalanchor")
vertical_anchor = sa.Enum("TOP", "MIDDLE", "BOTTOM", name="verticalanchor")
page_anchor = sa.Enum(
    "TOP_LEFT",
    "TOP_CENTER",
    "TOP_RIGHT",
    "MIDDLE_LEFT",
    "CENTER",
    "MIDDLE_RIGHT",
    "BOTTOM_LEFT",
    "BOTTOM_CENTER",
    "BOTTOM_RIGHT",
    name="pageanchor",
)


def upgrade() -> None:
    bind = op.get_bind()
    stamp_item_kind.create(bind, checkfirst=True)
    horizontal_anchor.create(bind, checkfirst=True)
    vertical_anchor.create(bind, checkfirst=True)
    page_anchor.create(bind, checkfirst=True)

    op.create_table(
        "pdf_stamp_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("page_strategy", sa.String(length=50), nullable=False, server_default="all"),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
    )
    op.create_index("ix_pdf_stamp_templates_name", "pdf_stamp_templates", ["name"], unique=True)

    op.create_table(
        "pdf_stamp_template_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("template_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("kind", stamp_item_kind, nullable=False),
        sa.Column("source_key", sa.String(length=120), nullable=True),
        sa.Column("static_value", sa.Text(), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("page_anchor", page_anchor, nullable=False, server_default="BOTTOM_LEFT"),
        sa.Column("x", sa.Numeric(10, 2), nullable=False),
        sa.Column("y", sa.Numeric(10, 2), nullable=False),
        sa.Column("width", sa.Numeric(10, 2), nullable=True),
        sa.Column("height", sa.Numeric(10, 2), nullable=True),
        sa.Column("rotation", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("font_name", sa.String(length=100), nullable=False, server_default="Helvetica"),
        sa.Column("font_size", sa.Integer(), nullable=False, server_default="11"),
        sa.Column("text_color", sa.String(length=7), nullable=False, server_default="#000000"),
        sa.Column("fill_color", sa.String(length=7), nullable=True),
        sa.Column("opacity", sa.Numeric(3, 2), nullable=False, server_default="1.00"),
        sa.Column("horizontal_anchor", horizontal_anchor, nullable=False, server_default="LEFT"),
        sa.Column("vertical_anchor", vertical_anchor, nullable=False, server_default="BOTTOM"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["template_id"], ["pdf_stamp_templates.id"], ondelete="CASCADE"),
    )
    op.create_index(
        "ix_pdf_stamp_template_items_template_id_sort_order",
        "pdf_stamp_template_items",
        ["template_id", "sort_order"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_pdf_stamp_template_items_template_id_sort_order", table_name="pdf_stamp_template_items")
    op.drop_table("pdf_stamp_template_items")
    op.drop_index("ix_pdf_stamp_templates_name", table_name="pdf_stamp_templates")
    op.drop_table("pdf_stamp_templates")

    bind = op.get_bind()
    page_anchor.drop(bind, checkfirst=True)
    vertical_anchor.drop(bind, checkfirst=True)
    horizontal_anchor.drop(bind, checkfirst=True)
    stamp_item_kind.drop(bind, checkfirst=True)
