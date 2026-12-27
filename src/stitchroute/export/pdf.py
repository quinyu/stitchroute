"""Render a project and its route to PDF bytes (SPEC 8).

The output is deterministic: ReportLab runs in invariant mode (fixed dates
and document id), only the standard Helvetica and Courier fonts are used, and
every page is drawn from :func:`~stitchroute.export.layout.plan_document`.
"""

from __future__ import annotations

import io

from reportlab.pdfgen.canvas import Canvas

from stitchroute.core.model import Project
from stitchroute.core.route import Route

from .chart_pdf import draw_chart_page, draw_cover, draw_key_page
from .layout import MM, PAGE_HEIGHT, PAGE_WIDTH, DocumentPlan, plan_document, safe_text
from .route_pdf import draw_report_page, draw_route_page, draw_steps_page
from .sheet import Sheet


def render_pdf(
    project: Project,
    route: Route,
    *,
    step_table: bool = False,
    enlarged: bool = False,
    tint: bool = True,
    plan: DocumentPlan | None = None,
) -> bytes:
    """The PDF for ``route`` (which must be a route of ``project``), as bytes."""
    if plan is None:
        plan = plan_document(project, route, step_table=step_table, enlarged=enlarged)
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(PAGE_WIDTH * MM, PAGE_HEIGHT * MM), invariant=1, pageCompression=1)
    name = safe_text(project.name or "Untitled")
    canvas.setTitle(name)
    canvas.setAuthor("stitchroute")
    canvas.setCreator("stitchroute")
    canvas.setSubject("Cross-stitch chart and needle route")
    sheet = Sheet(canvas)
    total = len(plan.pages)
    for page in plan.pages:
        canvas.bookmarkPage(f"p{page.number}")
        if page.kind == "cover":
            sheet.frame(name, page.number, total, name)
            draw_cover(sheet, project, plan)
        else:
            sheet.frame(page.title, page.number, total, name)
            if page.kind == "key":
                draw_key_page(sheet, project, page, plan)
            elif page.kind == "chart":
                draw_chart_page(sheet, project, page, use_tint=tint)
            elif page.kind == "route":
                draw_route_page(sheet, project, route, page, plan.stats)
            elif page.kind == "report":
                draw_report_page(sheet, page)
            elif page.kind == "steps":
                draw_steps_page(sheet, project, route, page, plan.stats)
        canvas.addOutlineEntry(page.title if page.kind != "cover" else name, f"p{page.number}", level=0)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


__all__ = ["render_pdf"]
