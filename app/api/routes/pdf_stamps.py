from __future__ import annotations

import json
from dataclasses import asdict
from io import BytesIO
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.dependencies import get_stamped_pdf_persistence
from app.schemas.pdf_stamp import (
    EcmStampPersistRequest,
    PdfStampRequest,
    PdfStampSaveLocalRequest,
    PdfStampTemplatePreviewRequest,
    SavedPdfResponse,
)
from app.services.pdf_stamp_service import PdfStampService
from app.services.pdf_preview_service import PdfPreviewService
from app.services.stamped_pdf_persistence import LocalFilesystemStampedPdfPersistence

router = APIRouter(prefix="/pdf-stamps", tags=["pdf-stamps"])
pdf_stamp_service = PdfStampService()
pdf_preview_service = PdfPreviewService()


def _image_key_from_filename(filename: str) -> str:
    return filename.rsplit(".", maxsplit=1)[0].strip()


def _build_request_payload(template, index_data: dict[str, str]) -> PdfStampRequest:
    return PdfStampRequest(
        placements=template.items,
        page_strategy=template.page_strategy,
        index_data=index_data,
    )


def _require_image_files(request_payload: PdfStampRequest, image_bytes_by_key: dict[str, bytes]) -> None:
    missing_keys = sorted(
        {
            placement.source_key
            for placement in request_payload.placements
            if placement.kind.value == "image" and placement.source_key not in image_bytes_by_key
        }
    )
    if missing_keys:
        raise HTTPException(
            status_code=422,
            detail=(
                "Bilddatei fehlt fuer den/die Source Key(s): "
                f"{', '.join(missing_keys)}. Bitte die Grafik erneut auswaehlen."
            ),
        )


def _default_output_filename(original_filename: str | None, requested_filename: str | None = None) -> str:
    if requested_filename:
        return requested_filename if requested_filename.lower().endswith(".pdf") else f"{requested_filename}.pdf"

    original_name = original_filename or "document.pdf"
    if "." in original_name:
        stem, ext = original_name.rsplit(".", maxsplit=1)
        return f"{stem}-stamped.{ext}"
    return f"{original_name}-stamped.pdf"


@router.post("/render")
async def render_pdf_stamp(
    pdf_file: Annotated[UploadFile, File(description="Original PDF document")],
    payload: Annotated[str, Form(description="JSON payload matching PdfStampRequest")],
    stamp_images: Annotated[list[UploadFile], File(description="Optional image files keyed by filename")] = [],
) -> StreamingResponse:
    if pdf_file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    try:
        request_payload = PdfStampRequest.model_validate(json.loads(payload))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {exc.msg}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    pdf_bytes = await pdf_file.read()
    image_bytes_by_key = {
        _image_key_from_filename(image.filename): await image.read()
        for image in stamp_images
        if image.filename
    }
    _require_image_files(request_payload, image_bytes_by_key)

    stamped_pdf = pdf_stamp_service.stamp_pdf(
        pdf_bytes=pdf_bytes,
        payload=request_payload,
        image_bytes_by_key=image_bytes_by_key,
    )

    return StreamingResponse(
        iter([stamped_pdf]),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="stamped-{pdf_file.filename or "document.pdf"}"'},
    )


@router.post("/preview")
async def preview_pdf_stamp(
    pdf_file: Annotated[UploadFile, File(description="Original PDF document")],
    payload: Annotated[str, Form(description="JSON payload matching PdfStampTemplatePreviewRequest")],
    stamp_images: Annotated[list[UploadFile], File(description="Optional image files keyed by filename")] = [],
) -> StreamingResponse:
    if pdf_file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    try:
        preview_payload = PdfStampTemplatePreviewRequest.model_validate(json.loads(payload))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {exc.msg}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    request_payload = _build_request_payload(preview_payload.template, preview_payload.index_data)
    pdf_bytes = await pdf_file.read()
    image_bytes_by_key = {
        _image_key_from_filename(image.filename): await image.read()
        for image in stamp_images
        if image.filename
    }
    _require_image_files(request_payload, image_bytes_by_key)
    stamped_pdf = pdf_stamp_service.stamp_pdf(pdf_bytes, request_payload, image_bytes_by_key)

    return StreamingResponse(
        BytesIO(stamped_pdf),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="preview-{pdf_file.filename or "document.pdf"}"'},
    )


@router.post("/preview-page")
async def preview_pdf_stamp_page(
    pdf_file: Annotated[UploadFile, File(description="Original PDF document")],
    payload: Annotated[str, Form(description="JSON payload matching PdfStampTemplatePreviewRequest")],
    stamp_images: Annotated[list[UploadFile], File(description="Optional image files keyed by filename")] = [],
) -> StreamingResponse:
    """Return page one as a PNG so the editor can position stamps by dragging."""
    if pdf_file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    try:
        preview_payload = PdfStampTemplatePreviewRequest.model_validate(json.loads(payload))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {exc.msg}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    request_payload = _build_request_payload(preview_payload.template, preview_payload.index_data)
    pdf_bytes = await pdf_file.read()
    image_bytes_by_key = {
        _image_key_from_filename(image.filename): await image.read()
        for image in stamp_images
        if image.filename
    }
    _require_image_files(request_payload, image_bytes_by_key)
    stamped_pdf = pdf_stamp_service.stamp_pdf(pdf_bytes, request_payload, image_bytes_by_key)

    try:
        rendered_page = pdf_preview_service.render_first_page(stamped_pdf)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return StreamingResponse(
        BytesIO(rendered_page.image_bytes),
        media_type="image/png",
        headers={
            "X-PDF-Page-Width": str(rendered_page.width),
            "X-PDF-Page-Height": str(rendered_page.height),
            "X-PDF-Page-Count": str(rendered_page.page_count),
        },
    )


@router.post("/save-local", response_model=SavedPdfResponse)
async def save_pdf_stamp_locally(
    pdf_file: Annotated[UploadFile, File(description="Original PDF document")],
    payload: Annotated[str, Form(description="JSON payload matching PdfStampSaveLocalRequest")],
    stamp_images: Annotated[list[UploadFile], File(description="Optional image files keyed by filename")] = [],
    persistence: LocalFilesystemStampedPdfPersistence = Depends(get_stamped_pdf_persistence),
) -> SavedPdfResponse:
    if pdf_file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    try:
        save_payload = PdfStampSaveLocalRequest.model_validate(json.loads(payload))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {exc.msg}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    request_payload = _build_request_payload(save_payload.template, save_payload.index_data)
    pdf_bytes = await pdf_file.read()
    image_bytes_by_key = {
        _image_key_from_filename(image.filename): await image.read()
        for image in stamp_images
        if image.filename
    }
    _require_image_files(request_payload, image_bytes_by_key)
    stamped_pdf = pdf_stamp_service.stamp_pdf(pdf_bytes, request_payload, image_bytes_by_key)
    saved = persistence.save_local_pdf(
        _default_output_filename(pdf_file.filename, save_payload.output_filename),
        stamped_pdf,
    )
    return SavedPdfResponse(**asdict(saved))


@router.post("/persist-ecm", response_model=SavedPdfResponse)
async def persist_pdf_stamp_to_ecm(
    pdf_file: Annotated[UploadFile, File(description="Original PDF document")],
    payload: Annotated[str, Form(description="JSON payload matching EcmStampPersistRequest")],
    stamp_images: Annotated[list[UploadFile], File(description="Optional image files keyed by filename")] = [],
    persistence: LocalFilesystemStampedPdfPersistence = Depends(get_stamped_pdf_persistence),
) -> SavedPdfResponse:
    if pdf_file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    try:
        persist_payload = EcmStampPersistRequest.model_validate(json.loads(payload))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {exc.msg}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    request_payload = _build_request_payload(persist_payload.template, persist_payload.index_data)
    pdf_bytes = await pdf_file.read()
    image_bytes_by_key = {
        _image_key_from_filename(image.filename): await image.read()
        for image in stamp_images
        if image.filename
    }
    _require_image_files(request_payload, image_bytes_by_key)
    stamped_pdf = pdf_stamp_service.stamp_pdf(pdf_bytes, request_payload, image_bytes_by_key)

    try:
        saved = persistence.persist_ecm_document_version(
            persist_payload.document_reference,
            stamped_pdf,
            comment=persist_payload.comment,
        )
    except NotImplementedError as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc

    return SavedPdfResponse(**asdict(saved))
