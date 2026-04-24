from __future__ import annotations

from copy import deepcopy
from typing import Protocol
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.pdf_stamp_template import PdfStampTemplate, PdfStampTemplateItem
from app.schemas.pdf_stamp import (
    PdfStampTemplateCreate,
    PdfStampTemplateRead,
    PdfStampTemplateSummary,
    PdfStampTemplateUpdate,
)


class PdfStampTemplateRepository(Protocol):
    def list_templates(self) -> list[PdfStampTemplateSummary]:
        ...

    def create_template(self, template: PdfStampTemplateCreate) -> PdfStampTemplateRead:
        ...

    def get_template(self, template_id: str) -> PdfStampTemplateRead | None:
        ...

    def update_template(self, template_id: str, template: PdfStampTemplateUpdate) -> PdfStampTemplateRead | None:
        ...

    def delete_template(self, template_id: str) -> bool:
        ...


class InMemoryPdfStampTemplateRepository:
    """A lightweight repository that can later be swapped with SQLAlchemy persistence."""

    def __init__(self) -> None:
        self._templates: dict[str, PdfStampTemplateRead] = {}
        self._seed()

    def list_templates(self) -> list[PdfStampTemplateSummary]:
        return [
            PdfStampTemplateSummary(
                id=template.id,
                name=template.name,
                description=template.description,
                page_strategy=template.page_strategy,
                item_count=len(template.items),
            )
            for template in self._templates.values()
        ]

    def create_template(self, template: PdfStampTemplateCreate) -> PdfStampTemplateRead:
        template_id = str(uuid4())
        stored = PdfStampTemplateRead(id=template_id, **template.model_dump())
        self._templates[template_id] = stored
        return deepcopy(stored)

    def get_template(self, template_id: str) -> PdfStampTemplateRead | None:
        template = self._templates.get(template_id)
        return deepcopy(template) if template else None

    def update_template(self, template_id: str, template: PdfStampTemplateUpdate) -> PdfStampTemplateRead | None:
        if template_id not in self._templates:
            return None
        stored = PdfStampTemplateRead(id=template_id, **template.model_dump())
        self._templates[template_id] = stored
        return deepcopy(stored)

    def delete_template(self, template_id: str) -> bool:
        return self._templates.pop(template_id, None) is not None

    def _seed(self) -> None:
        sample = PdfStampTemplateCreate(
            name="Standard Archivstempel",
            description="Beispielvorlage fuer Archivierungs- und Logo-Stempel im Kopfbereich.",
            page_strategy="all",
            metadata={"category": "archive"},
            items=[
                {
                    "kind": "static_text",
                    "static_value": "Archiviert am:",
                    "page_anchor": "top_left",
                    "x": 24,
                    "y": -28,
                    "font_size": 10,
                    "text_color": "#5A5F73",
                    "sort_order": 0,
                },
                {
                    "kind": "index_text",
                    "source_key": "archived_at",
                    "page_anchor": "top_left",
                    "x": 110,
                    "y": -28,
                    "font_size": 10,
                    "text_color": "#111827",
                    "sort_order": 1,
                },
                {
                    "kind": "image",
                    "source_key": "company_logo",
                    "page_anchor": "top_right",
                    "x": -140,
                    "y": -44,
                    "width": 110,
                    "height": 36,
                    "sort_order": 2,
                },
            ],
        )
        self.create_template(sample)


class SqlAlchemyPdfStampTemplateRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_templates(self) -> list[PdfStampTemplateSummary]:
        templates = self.session.scalars(
            select(PdfStampTemplate)
            .options(selectinload(PdfStampTemplate.items))
            .order_by(PdfStampTemplate.name.asc())
        ).all()
        return [
            PdfStampTemplateSummary(
                id=str(template.id),
                name=template.name,
                description=template.description,
                page_strategy=template.page_strategy,
                item_count=len(template.items),
            )
            for template in templates
        ]

    def create_template(self, template: PdfStampTemplateCreate) -> PdfStampTemplateRead:
        db_template = PdfStampTemplate(
            name=template.name,
            description=template.description,
            page_strategy=template.page_strategy,
            metadata_json=template.metadata,
            items=[self._to_db_item(item) for item in template.items],
        )
        self.session.add(db_template)
        self._commit()
        self.session.refresh(db_template)
        db_template = self._load_template_or_raise(str(db_template.id))
        return self._to_schema(db_template)

    def get_template(self, template_id: str) -> PdfStampTemplateRead | None:
        template = self._load_template(template_id)
        return self._to_schema(template) if template else None

    def update_template(self, template_id: str, template: PdfStampTemplateUpdate) -> PdfStampTemplateRead | None:
        db_template = self._load_template(template_id)
        if db_template is None:
            return None

        db_template.name = template.name
        db_template.description = template.description
        db_template.page_strategy = template.page_strategy
        db_template.metadata_json = template.metadata
        db_template.items.clear()
        db_template.items.extend(self._to_db_item(item) for item in template.items)

        self.session.add(db_template)
        self._commit()
        reloaded = self._load_template_or_raise(template_id)
        return self._to_schema(reloaded)

    def delete_template(self, template_id: str) -> bool:
        db_template = self._load_template(template_id)
        if db_template is None:
            return False
        self.session.delete(db_template)
        self._commit()
        return True

    def _load_template(self, template_id: str) -> PdfStampTemplate | None:
        template_uuid = UUID(template_id)
        return self.session.scalar(
            select(PdfStampTemplate)
            .options(selectinload(PdfStampTemplate.items))
            .where(PdfStampTemplate.id == template_uuid)
        )

    def _load_template_or_raise(self, template_id: str) -> PdfStampTemplate:
        template = self._load_template(template_id)
        if template is None:
            raise LookupError(f"Template {template_id} not found after persistence.")
        return template

    def _to_db_item(self, item) -> PdfStampTemplateItem:
        return PdfStampTemplateItem(**item.model_dump())

    def _commit(self) -> None:
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise ValueError("A template with this name already exists.") from exc

    def _to_schema(self, template: PdfStampTemplate) -> PdfStampTemplateRead:
        return PdfStampTemplateRead(
            id=str(template.id),
            name=template.name,
            description=template.description,
            page_strategy=template.page_strategy,
            metadata=template.metadata_json,
            items=[
                {
                    "kind": item.kind.value,
                    "source_key": item.source_key,
                    "static_value": item.static_value,
                    "page_number": item.page_number,
                    "page_anchor": item.page_anchor.value,
                    "x": float(item.x),
                    "y": float(item.y),
                    "width": float(item.width) if item.width is not None else None,
                    "height": float(item.height) if item.height is not None else None,
                    "rotation": item.rotation,
                    "font_name": item.font_name,
                    "font_size": item.font_size,
                    "text_color": item.text_color,
                    "fill_color": item.fill_color,
                    "opacity": float(item.opacity),
                    "horizontal_anchor": item.horizontal_anchor.value,
                    "vertical_anchor": item.vertical_anchor.value,
                    "sort_order": item.sort_order,
                }
                for item in sorted(template.items, key=lambda value: value.sort_order)
            ],
        )
