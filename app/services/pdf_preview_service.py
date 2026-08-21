from __future__ import annotations

from dataclasses import dataclass

import pymupdf


@dataclass(slots=True)
class RenderedPdfPage:
    image_bytes: bytes
    width: float
    height: float
    page_count: int


class PdfPreviewService:
    """Renders a PDF page to an image for interactive browser-side placement."""

    def render_first_page(self, pdf_bytes: bytes, scale: float = 1.6) -> RenderedPdfPage:
        document = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        try:
            if document.page_count == 0:
                raise ValueError("The PDF does not contain any pages.")

            page = document.load_page(0)
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
            return RenderedPdfPage(
                image_bytes=pixmap.tobytes("png"),
                width=page.rect.width,
                height=page.rect.height,
                page_count=document.page_count,
            )
        finally:
            document.close()
