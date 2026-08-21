from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(tags=["admin"])

ADMIN_EDITOR_PATH = Path(__file__).resolve().parents[2] / "web" / "static" / "admin" / "pdf-stamp-editor.html"


@router.get("/admin/pdf-stamp-editor", include_in_schema=False)
def open_pdf_stamp_editor() -> FileResponse:
    return FileResponse(
        ADMIN_EDITOR_PATH,
        headers={"Cache-Control": "no-store, max-age=0"},
    )
