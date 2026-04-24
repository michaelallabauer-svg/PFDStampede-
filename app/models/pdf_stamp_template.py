from __future__ import annotations

import enum
import uuid
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class StampItemKind(str, enum.Enum):
    INDEX_TEXT = "index_text"
    STATIC_TEXT = "static_text"
    IMAGE = "image"


class HorizontalAnchor(str, enum.Enum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class VerticalAnchor(str, enum.Enum):
    TOP = "top"
    MIDDLE = "middle"
    BOTTOM = "bottom"


class PageAnchor(str, enum.Enum):
    TOP_LEFT = "top_left"
    TOP_CENTER = "top_center"
    TOP_RIGHT = "top_right"
    MIDDLE_LEFT = "middle_left"
    CENTER = "center"
    MIDDLE_RIGHT = "middle_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_CENTER = "bottom_center"
    BOTTOM_RIGHT = "bottom_right"


class PdfStampTemplate(Base):
    __tablename__ = "pdf_stamp_templates"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text(), nullable=True)
    page_strategy: Mapped[str] = mapped_column(String(50), default="all", nullable=False)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONB, default=dict, nullable=False)

    items: Mapped[list["PdfStampTemplateItem"]] = relationship(
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="PdfStampTemplateItem.sort_order",
    )


class PdfStampTemplateItem(Base):
    __tablename__ = "pdf_stamp_template_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pdf_stamp_templates.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[StampItemKind] = mapped_column(Enum(StampItemKind), nullable=False)
    source_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    static_value: Mapped[str | None] = mapped_column(Text(), nullable=True)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_anchor: Mapped[PageAnchor] = mapped_column(
        Enum(PageAnchor),
        default=PageAnchor.BOTTOM_LEFT,
        nullable=False,
    )
    x: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    y: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    width: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    height: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    rotation: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    font_name: Mapped[str] = mapped_column(String(100), default="Helvetica", nullable=False)
    font_size: Mapped[int] = mapped_column(Integer, default=11, nullable=False)
    text_color: Mapped[str] = mapped_column(String(7), default="#000000", nullable=False)
    fill_color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    opacity: Mapped[Decimal] = mapped_column(Numeric(3, 2), default=Decimal("1.00"), nullable=False)
    horizontal_anchor: Mapped[HorizontalAnchor] = mapped_column(
        Enum(HorizontalAnchor),
        default=HorizontalAnchor.LEFT,
        nullable=False,
    )
    vertical_anchor: Mapped[VerticalAnchor] = mapped_column(
        Enum(VerticalAnchor),
        default=VerticalAnchor.BOTTOM,
        nullable=False,
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped[PdfStampTemplate] = relationship(back_populates="items")
