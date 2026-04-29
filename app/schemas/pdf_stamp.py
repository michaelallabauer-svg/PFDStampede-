from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StampItemKind(str, Enum):
    INDEX_TEXT = "index_text"
    STATIC_TEXT = "static_text"
    IMAGE = "image"


class HorizontalAnchor(str, Enum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class VerticalAnchor(str, Enum):
    TOP = "top"
    MIDDLE = "middle"
    BOTTOM = "bottom"


class PageAnchor(str, Enum):
    TOP_LEFT = "top_left"
    TOP_CENTER = "top_center"
    TOP_RIGHT = "top_right"
    MIDDLE_LEFT = "middle_left"
    CENTER = "center"
    MIDDLE_RIGHT = "middle_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_CENTER = "bottom_center"
    BOTTOM_RIGHT = "bottom_right"


class StampPlacement(BaseModel):
    kind: StampItemKind
    source_key: str | None = Field(default=None, description="Key inside the supplied index data or image map.")
    static_value: str | None = Field(default=None, description="Literal value for fixed labels.")
    page_number: int | None = Field(
        default=None,
        ge=1,
        description="1-based page number. If omitted, the item is applied to all pages.",
    )
    page_anchor: PageAnchor = Field(
        default=PageAnchor.BOTTOM_LEFT,
        description="Anchor point on the page that acts as the reference for offsets.",
    )
    x: float = Field(default=0, description="Horizontal offset from the selected page anchor in PDF points.")
    y: float = Field(default=0, description="Vertical offset from the selected page anchor in PDF points.")
    width: float | None = Field(default=None, gt=0, description="Optional bounding box width.")
    height: float | None = Field(default=None, gt=0, description="Optional bounding box height.")
    rotation: int = Field(default=0, description="Rotation in degrees.")
    font_name: str = Field(default="Helvetica")
    font_size: int = Field(default=11, ge=1, le=72)
    text_color: str = Field(default="#000000", pattern=r"^#[0-9A-Fa-f]{6}$")
    fill_color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    opacity: float = Field(default=1.0, ge=0.0, le=1.0)
    horizontal_anchor: HorizontalAnchor = HorizontalAnchor.LEFT
    vertical_anchor: VerticalAnchor = VerticalAnchor.BOTTOM

    @field_validator("static_value")
    @classmethod
    def validate_static_value(cls, value: str | None, info) -> str | None:
        kind = info.data.get("kind")
        if kind == StampItemKind.STATIC_TEXT and not value:
            raise ValueError("static_value is required for static_text items")
        return value

    @field_validator("source_key")
    @classmethod
    def validate_source_key(cls, value: str | None, info) -> str | None:
        kind = info.data.get("kind")
        if kind in {StampItemKind.INDEX_TEXT, StampItemKind.IMAGE} and not value:
            raise ValueError("source_key is required for index_text and image items")
        return value


class PdfStampRequest(BaseModel):
    placements: list[StampPlacement] = Field(min_length=1)
    page_strategy: str = Field(default="all", pattern=r"^(all|first|last|custom)$")
    index_data: dict[str, str] = Field(
        default_factory=dict,
        description="Index values that will be stamped onto the PDF.",
    )


class PdfStampTemplateItemCreate(StampPlacement):
    sort_order: int = Field(default=0, ge=0)


class PdfStampTemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    page_strategy: str = Field(default="all", pattern=r"^(all|first|last|custom)$")
    metadata: dict = Field(default_factory=dict)
    items: list[PdfStampTemplateItemCreate] = Field(min_length=1)


class PdfStampTemplateUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    page_strategy: str = Field(default="all", pattern=r"^(all|first|last|custom)$")
    metadata: dict = Field(default_factory=dict)
    items: list[PdfStampTemplateItemCreate] = Field(min_length=1)


class PdfStampTemplatePreview(BaseModel):
    name: str | None = None
    description: str | None = None
    page_strategy: str = Field(default="all", pattern=r"^(all|first|last|custom)$")
    metadata: dict = Field(default_factory=dict)
    items: list[PdfStampTemplateItemCreate] = Field(min_length=1)


class PdfStampTemplateRead(PdfStampTemplateCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str


class PdfStampTemplateSummary(BaseModel):
    id: str
    name: str
    description: str | None = None
    page_strategy: str
    item_count: int


class PdfStampTemplatePreviewRequest(BaseModel):
    template: PdfStampTemplatePreview
    index_data: dict[str, str] = Field(default_factory=dict)


class PdfStampSaveLocalRequest(BaseModel):
    template: PdfStampTemplatePreview
    index_data: dict[str, str] = Field(default_factory=dict)
    output_filename: str | None = Field(default=None, max_length=255)


class SavedPdfResponse(BaseModel):
    mode: str
    filename: str
    absolute_path: str
    relative_path: str


class EcmStampPersistRequest(BaseModel):
    document_reference: str = Field(min_length=1, max_length=255)
    template: PdfStampTemplatePreview
    index_data: dict[str, str] = Field(default_factory=dict)
    comment: str | None = Field(default=None, max_length=500)
