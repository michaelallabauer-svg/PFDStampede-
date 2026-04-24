from __future__ import annotations

import json
from io import BytesIO
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.schemas.pdf_stamp import PdfStampRequest, PdfStampTemplatePreviewRequest
from app.services.pdf_stamp_service import PdfStampService

router = APIRouter(prefix="/pdf-stamps", tags=["pdf-stamps"])
pdf_stamp_service = PdfStampService()


def _image_key_from_filename(filename: str) -> str:
    return filename.rsplit(".", maxsplit=1)[0].strip()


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

    request_payload = PdfStampRequest(
        placements=preview_payload.template.items,
        page_strategy=preview_payload.template.page_strategy,
        index_data=preview_payload.index_data,
    )
    pdf_bytes = await pdf_file.read()
    image_bytes_by_key = {
        _image_key_from_filename(image.filename): await image.read()
        for image in stamp_images
        if image.filename
    }
    stamped_pdf = pdf_stamp_service.stamp_pdf(pdf_bytes, request_payload, image_bytes_by_key)

    return StreamingResponse(
        BytesIO(stamped_pdf),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="preview-{pdf_file.filename or "document.pdf"}"'},
    )
