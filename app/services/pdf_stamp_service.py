from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.schemas.pdf_stamp import (
    HorizontalAnchor,
    PageAnchor,
    PdfStampRequest,
    StampItemKind,
    StampPlacement,
    VerticalAnchor,
)


@dataclass(slots=True)
class StampRenderContext:
    page_width: float
    page_height: float


class PdfStampService:
    """Renders text and image stamps on top of an existing PDF."""

    def stamp_pdf(
        self,
        pdf_bytes: bytes,
        payload: PdfStampRequest,
        image_bytes_by_key: dict[str, bytes] | None = None,
    ) -> bytes:
        reader = PdfReader(BytesIO(pdf_bytes))
        writer = PdfWriter()
        image_bytes_by_key = image_bytes_by_key or {}

        for page_index, page in enumerate(reader.pages, start=1):
            overlay = self._build_overlay_for_page(
                page_width=float(page.mediabox.width),
                page_height=float(page.mediabox.height),
                page_number=page_index,
                page_count=len(reader.pages),
                payload=payload,
                image_bytes_by_key=image_bytes_by_key,
            )
            if overlay is not None:
                page.merge_page(overlay.pages[0])
            writer.add_page(page)

        output = BytesIO()
        writer.write(output)
        return output.getvalue()

    def _build_overlay_for_page(
        self,
        page_width: float,
        page_height: float,
        page_number: int,
        page_count: int,
        payload: PdfStampRequest,
        image_bytes_by_key: dict[str, bytes],
    ) -> PdfReader | None:
        if not self._should_render_page(page_number, page_count, payload.page_strategy):
            return None

        packet = BytesIO()
        pdf_canvas = canvas.Canvas(packet, pagesize=(page_width, page_height))
        render_context = StampRenderContext(page_width=page_width, page_height=page_height)

        has_content = False
        for placement in payload.placements:
            if placement.page_number is not None and placement.page_number != page_number:
                continue

            if placement.kind == StampItemKind.IMAGE:
                self._draw_image(pdf_canvas, render_context, placement, image_bytes_by_key)
                has_content = True
                continue

            self._draw_text(pdf_canvas, render_context, placement, payload.index_data)
            has_content = True

        if not has_content:
            return None

        pdf_canvas.save()
        packet.seek(0)
        return PdfReader(packet)

    def _should_render_page(self, page_number: int, page_count: int, page_strategy: str) -> bool:
        if page_strategy == "first":
            return page_number == 1
        if page_strategy == "last":
            return page_number == page_count
        return True

    def _draw_text(
        self,
        pdf_canvas: canvas.Canvas,
        context: StampRenderContext,
        placement: StampPlacement,
        index_data: dict[str, str],
    ) -> None:
        text = self._resolve_text(placement, index_data)
        if not text:
            return

        x, y = self._resolve_position(context, placement)
        pdf_canvas.saveState()
        pdf_canvas.translate(x, y)
        if placement.rotation:
            pdf_canvas.rotate(placement.rotation)

        pdf_canvas.setFillColor(self._hex_to_color(placement.text_color, placement.opacity))
        pdf_canvas.setFont(placement.font_name, placement.font_size)

        if placement.fill_color and placement.width and placement.height:
            pdf_canvas.setFillColor(self._hex_to_color(placement.fill_color, placement.opacity))
            pdf_canvas.rect(0, 0, placement.width, placement.height, stroke=0, fill=1)
            pdf_canvas.setFillColor(self._hex_to_color(placement.text_color, placement.opacity))

        if placement.width:
            text_object = pdf_canvas.beginText()
            text_object.setTextOrigin(0, 0)
            text_object.setFont(placement.font_name, placement.font_size)
            text_object.setFillColor(self._hex_to_color(placement.text_color, placement.opacity))
            for line in self._split_text_to_width(pdf_canvas, text, placement.width, placement):
                text_object.textLine(line)
            pdf_canvas.drawText(text_object)
        else:
            pdf_canvas.drawString(0, 0, text)

        pdf_canvas.restoreState()

    def _draw_image(
        self,
        pdf_canvas: canvas.Canvas,
        context: StampRenderContext,
        placement: StampPlacement,
        image_bytes_by_key: dict[str, bytes],
    ) -> None:
        if not placement.source_key:
            return
        image_bytes = image_bytes_by_key.get(placement.source_key)
        if not image_bytes:
            return

        width = placement.width or 120
        height = placement.height or 60
        x, y = self._resolve_image_position(context, placement, width, height)

        pdf_canvas.saveState()
        pdf_canvas.translate(x, y)
        if placement.rotation:
            pdf_canvas.rotate(placement.rotation)

        image = Image.open(BytesIO(image_bytes))
        pdf_canvas.drawImage(
            ImageReader(image),
            0,
            0,
            width=width,
            height=height,
            mask="auto",
        )
        pdf_canvas.restoreState()

    def _resolve_image_position(
        self,
        context: StampRenderContext,
        placement: StampPlacement,
        width: float,
        height: float,
    ) -> tuple[float, float]:
        anchor_x, anchor_y = self._resolve_page_anchor(context, placement.page_anchor)

        if placement.page_anchor == PageAnchor.TOP_LEFT:
            return anchor_x + placement.x, anchor_y + placement.y - height
        if placement.page_anchor == PageAnchor.TOP_CENTER:
            return anchor_x + placement.x - (width / 2), anchor_y + placement.y - height
        if placement.page_anchor == PageAnchor.TOP_RIGHT:
            return anchor_x + placement.x - width, anchor_y + placement.y - height
        if placement.page_anchor == PageAnchor.MIDDLE_LEFT:
            return anchor_x + placement.x, anchor_y + placement.y - (height / 2)
        if placement.page_anchor == PageAnchor.CENTER:
            return anchor_x + placement.x - (width / 2), anchor_y + placement.y - (height / 2)
        if placement.page_anchor == PageAnchor.MIDDLE_RIGHT:
            return anchor_x + placement.x - width, anchor_y + placement.y - (height / 2)
        if placement.page_anchor == PageAnchor.BOTTOM_CENTER:
            return anchor_x + placement.x - (width / 2), anchor_y + placement.y
        if placement.page_anchor == PageAnchor.BOTTOM_RIGHT:
            return anchor_x + placement.x - width, anchor_y + placement.y
        return anchor_x + placement.x, anchor_y + placement.y

    def _resolve_text(self, placement: StampPlacement, index_data: dict[str, str]) -> str:
        if placement.kind == StampItemKind.STATIC_TEXT:
            return placement.static_value or ""
        if placement.kind == StampItemKind.INDEX_TEXT and placement.source_key:
            return index_data.get(placement.source_key, "")
        return ""

    def _resolve_position(self, context: StampRenderContext, placement: StampPlacement) -> tuple[float, float]:
        anchor_x, anchor_y = self._resolve_page_anchor(context, placement.page_anchor)
        x = anchor_x + placement.x
        y = anchor_y + placement.y

        if placement.width:
            if placement.horizontal_anchor == HorizontalAnchor.CENTER:
                x -= placement.width / 2
            elif placement.horizontal_anchor == HorizontalAnchor.RIGHT:
                x -= placement.width

        if placement.height:
            if placement.vertical_anchor == VerticalAnchor.MIDDLE:
                y -= placement.height / 2
            elif placement.vertical_anchor == VerticalAnchor.TOP:
                y -= placement.height

        return x, y

    def _resolve_page_anchor(
        self,
        context: StampRenderContext,
        page_anchor: PageAnchor,
    ) -> tuple[float, float]:
        if page_anchor == PageAnchor.TOP_LEFT:
            return 0, context.page_height
        if page_anchor == PageAnchor.TOP_CENTER:
            return context.page_width / 2, context.page_height
        if page_anchor == PageAnchor.TOP_RIGHT:
            return context.page_width, context.page_height
        if page_anchor == PageAnchor.MIDDLE_LEFT:
            return 0, context.page_height / 2
        if page_anchor == PageAnchor.CENTER:
            return context.page_width / 2, context.page_height / 2
        if page_anchor == PageAnchor.MIDDLE_RIGHT:
            return context.page_width, context.page_height / 2
        if page_anchor == PageAnchor.BOTTOM_CENTER:
            return context.page_width / 2, 0
        if page_anchor == PageAnchor.BOTTOM_RIGHT:
            return context.page_width, 0
        return 0, 0

    def _split_text_to_width(
        self,
        pdf_canvas: canvas.Canvas,
        text: str,
        width: float,
        placement: StampPlacement,
    ) -> list[str]:
        words = text.split()
        if not words:
            return []

        lines: list[str] = []
        current_line = words[0]
        for word in words[1:]:
            candidate = f"{current_line} {word}"
            candidate_width = pdf_canvas.stringWidth(candidate, placement.font_name, placement.font_size)
            if candidate_width <= width:
                current_line = candidate
                continue
            lines.append(current_line)
            current_line = word
        lines.append(current_line)
        return lines

    def _hex_to_color(self, value: str, opacity: float) -> Color:
        color = HexColor(value)
        return Color(color.red, color.green, color.blue, alpha=opacity)
