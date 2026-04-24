from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.dependencies import get_template_repository
from app.repositories.pdf_stamp_template_repository import PdfStampTemplateRepository
from app.schemas.pdf_stamp import (
    PdfStampTemplateCreate,
    PdfStampTemplateRead,
    PdfStampTemplateSummary,
    PdfStampTemplateUpdate,
)

router = APIRouter(prefix="/pdf-stamp-templates", tags=["pdf-stamp-templates"])


@router.get("", response_model=list[PdfStampTemplateSummary])
def list_templates(
    repository: PdfStampTemplateRepository = Depends(get_template_repository),
) -> list[PdfStampTemplateSummary]:
    return repository.list_templates()


@router.post("", response_model=PdfStampTemplateRead, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: PdfStampTemplateCreate,
    repository: PdfStampTemplateRepository = Depends(get_template_repository),
) -> PdfStampTemplateRead:
    try:
        return repository.create_template(payload)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{template_id}", response_model=PdfStampTemplateRead)
def get_template(
    template_id: str,
    repository: PdfStampTemplateRepository = Depends(get_template_repository),
) -> PdfStampTemplateRead:
    try:
        template = repository.get_template(template_id)
    except ValueError:
        template = None
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found.")
    return template


@router.put("/{template_id}", response_model=PdfStampTemplateRead)
def update_template(
    template_id: str,
    payload: PdfStampTemplateUpdate,
    repository: PdfStampTemplateRepository = Depends(get_template_repository),
) -> PdfStampTemplateRead:
    try:
        template = repository.update_template(template_id, payload)
    except ValueError as exc:
        detail = str(exc)
        status_code = 404 if "badly formed" in detail.lower() else 409
        raise HTTPException(status_code=status_code, detail=detail) from exc
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found.")
    return template


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(
    template_id: str,
    repository: PdfStampTemplateRepository = Depends(get_template_repository),
) -> Response:
    try:
        deleted = repository.delete_template(template_id)
    except ValueError:
        deleted = False
    if not deleted:
        raise HTTPException(status_code=404, detail="Template not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
