from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.dependencies import get_template_image_asset_service, get_template_repository
from app.repositories.pdf_stamp_template_repository import PdfStampTemplateRepository
from app.schemas.pdf_stamp import (
    PdfStampTemplateCreate,
    PdfStampTemplateRead,
    PdfStampTemplateSummary,
    PdfStampTemplateUpdate,
)
from app.services.template_image_asset_service import TemplateImageAssetService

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


@router.put("/{template_id}/images/{source_key}", status_code=status.HTTP_204_NO_CONTENT)
async def upload_template_image(
    template_id: str,
    source_key: str,
    image_file: UploadFile = File(...),
    repository: PdfStampTemplateRepository = Depends(get_template_repository),
    asset_service: TemplateImageAssetService = Depends(get_template_image_asset_service),
) -> Response:
    if repository.get_template(template_id) is None:
        raise HTTPException(status_code=404, detail="Template not found.")
    if not source_key.strip():
        raise HTTPException(status_code=422, detail="Source key is required.")
    try:
        asset_service.save_image(template_id, source_key, image_file.filename or "image.png", await image_file.read())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{template_id}/images/{source_key}")
def get_template_image(
    template_id: str,
    source_key: str,
    repository: PdfStampTemplateRepository = Depends(get_template_repository),
    asset_service: TemplateImageAssetService = Depends(get_template_image_asset_service),
) -> FileResponse:
    if repository.get_template(template_id) is None:
        raise HTTPException(status_code=404, detail="Template not found.")
    image_path = asset_service.get_image_path(template_id, source_key)
    if image_path is None:
        raise HTTPException(status_code=404, detail="Template image not found.")
    return FileResponse(image_path, headers={"Cache-Control": "no-store, max-age=0"})


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(
    template_id: str,
    repository: PdfStampTemplateRepository = Depends(get_template_repository),
    asset_service: TemplateImageAssetService = Depends(get_template_image_asset_service),
) -> Response:
    try:
        deleted = repository.delete_template(template_id)
    except ValueError:
        deleted = False
    if not deleted:
        raise HTTPException(status_code=404, detail="Template not found.")
    asset_service.delete_template_assets(template_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
