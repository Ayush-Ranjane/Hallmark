from datetime import datetime
from io import BytesIO
from uuid import UUID
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from sqlalchemy.engine import RowMapping

from app.schemas.reports import ReportFilters
from app.services.report_data import REPORT_LIMITATIONS, summarize_report_rows, utc_text


PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 42
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN
INK = colors.HexColor("#142637")
MUTED = colors.HexColor("#45596b")
BORDER = colors.HexColor("#d9e2ea")
ACCENT = colors.HexColor("#eef4f7")
BODY = ParagraphStyle("ReportBody", fontName="Helvetica", fontSize=9, leading=12, textColor=INK)
COL_WIDTHS = (CONTENT_WIDTH * 0.37, CONTENT_WIDTH * 0.31, CONTENT_WIDTH * 0.32)


def _safe_text(value: object, limit: int = 1000) -> str:
    text = " ".join(str(value if value is not None else "").split())
    if len(text) > limit:
        text = text[:limit - 3] + "..."
    # Standard PDF fonts cover Windows-1252. Preserve other characters as
    # visible escape sequences and keep literal markup out of Paragraph.
    text = text.encode("cp1252", errors="backslashreplace").decode("cp1252")
    return escape(text[:limit - 3] + "..." if len(text) > limit else text)


def _paragraph(canvas: Canvas, text: str, top: float, width: float = CONTENT_WIDTH) -> float:
    paragraph = Paragraph(text, BODY)
    _, height = paragraph.wrap(width, PAGE_HEIGHT)
    paragraph.drawOn(canvas, MARGIN, top - height)
    return top - height


def _table_heading(canvas: Canvas, top: float) -> float:
    canvas.setFillColor(ACCENT)
    canvas.rect(MARGIN, top - 23, CONTENT_WIDTH, 23, fill=1, stroke=0)
    x = MARGIN
    canvas.setFillColor(INK)
    canvas.setFont("Helvetica-Bold", 9)
    for heading, width in zip(("Inspection", "Model prediction", "Human review"), COL_WIDTHS, strict=True):
        canvas.drawString(x + 8, top - 15, heading)
        x += width
    return top - 23


def _page_footer(canvas: Canvas) -> None:
    canvas.setStrokeColor(BORDER)
    canvas.line(MARGIN, 38, PAGE_WIDTH - MARGIN, 38)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 24, "Hallmark  |  Inspection report")
    canvas.drawRightString(PAGE_WIDTH - MARGIN, 24, f"Page {canvas.getPageNumber()}")


def _inspection_cells(row: RowMapping) -> tuple[str, str, str]:
    inspection = (
        f"<b>{_safe_text(row['filename'], 180)}</b><br/>"
        f"{row['inspection_id']}<br/>{utc_text(row['created_at'])}"
    )
    prediction = (
        f"<b>{_safe_text(row['label'], 40)}</b><br/>"
        f"Model {_safe_text(row['model_version'], 80)}<br/>"
        f"Defect score {row['defect_probability']}<br/>Threshold {row['threshold']}<br/>"
        f"Inference {row['inference_time_ms']:.2f} ms"
    )
    review = _safe_text((row["review_status"] or "Unreviewed").replace("_", " ").capitalize(), 60)
    if row["review_notes"]:
        review += f"<br/>{_safe_text(row['review_notes'])}"
    return inspection, prediction, review


def render_pdf(
    rows: list[RowMapping], report_id: UUID, created_at: datetime, filters: ReportFilters,
) -> bytes:
    counts = summarize_report_rows(rows)
    with BytesIO() as output:
        canvas = Canvas(output, pagesize=A4, pageCompression=1)
        canvas.setTitle("Hallmark inspection report")
        canvas.setAuthor("Hallmark")
        canvas.setFillColor(INK)
        canvas.setFont("Helvetica-Bold", 22)
        canvas.drawString(MARGIN, PAGE_HEIGHT - 60, "Inspection report")
        top = _paragraph(
            canvas, f"<b>Report ID</b> {report_id}<br/><b>Generated (UTC)</b> {utc_text(created_at)}",
            PAGE_HEIGHT - 75,
        )
        top = _paragraph(
            canvas,
            f"<b>Saved inspections</b> {counts.total} &nbsp;&nbsp; "
            f"<b>Defective</b> {counts.defective} &nbsp;&nbsp; <b>Non-defective</b> {counts.non_defective}<br/>"
            f"<b>Reviewed</b> {counts.reviewed} &nbsp;&nbsp; <b>Verified</b> {counts.verified}",
            top - 15,
        )
        prediction_filter = "All" if filters.predicted_class is None else str(filters.predicted_class)
        top = _paragraph(
            canvas,
            f"<b>Filters</b> &nbsp; Model {_safe_text(filters.model_version or 'All', 100)}"
            f" &nbsp; Predicted class {prediction_filter}<br/>"
            f"Start (inclusive) {utc_text(filters.start) or 'Any'}<br/>"
            f"End (exclusive) {utc_text(filters.end) or 'Any'}",
            top - 13,
        )
        top = _paragraph(
            canvas, REPORT_LIMITATIONS + " Long text may be shortened in the PDF. CSV retains full values.",
            top - 13,
        )
        top = _table_heading(canvas, top - 17)
        for row in rows:
            cells = [Paragraph(text, BODY) for text in _inspection_cells(row)]
            heights = [
                cell.wrap(width - 16, PAGE_HEIGHT)[1]
                for cell, width in zip(cells, COL_WIDTHS, strict=True)
            ]
            row_height = max(heights) + 14
            if top - row_height < 50:
                _page_footer(canvas)
                canvas.showPage()
                top = _table_heading(canvas, PAGE_HEIGHT - MARGIN)
            x = MARGIN
            for cell, width, height in zip(cells, COL_WIDTHS, heights, strict=True):
                cell.drawOn(canvas, x + 8, top - height - 7)
                x += width
            top -= row_height
            canvas.setStrokeColor(BORDER)
            canvas.line(MARGIN, top, PAGE_WIDTH - MARGIN, top)
        _page_footer(canvas)
        canvas.save()
        return output.getvalue()
