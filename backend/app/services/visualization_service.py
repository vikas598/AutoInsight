# visualization service

from __future__ import annotations

import io
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from app.state import AutoInsightState, QueryResult, VizConfig


_DATE_LIKE_NAMES = {"month", "date", "day", "year", "quarter", "week",
                    "created_at", "sale_date", "service_date", "expense_date",
                    "logged_at", "updated_at", "hire_date"}

_ID_LIKE_NAMES = {"id", "pk", "uuid"}


def _is_datelike(col_name: str, sample_value: Any) -> bool:
    name = col_name.lower()
    if any(name == dn or name.endswith("_" + dn) or name.startswith(dn + "_")
           for dn in _DATE_LIKE_NAMES):
        return True
    if isinstance(sample_value, str):
        if re.match(r"^\d{4}-\d{2}(-\d{2})?$", sample_value):
            return True
    return False


def _is_numeric(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# rule-based chart picker for an SQL query_result
def _detect_sql_chart(result: QueryResult) -> VizConfig:
    columns = result.get("columns") or []
    rows = result.get("rows") or []
    row_count = result.get("row_count", 0)

    if row_count == 0 or not columns or not rows:
        return VizConfig(chart_type="table", data=[], x_key="", y_keys=[], title="No results")

    records = [dict(zip(columns, r)) for r in rows]

    numeric_cols = [c for c in columns if _is_numeric(rows[0][columns.index(c)])]

    if row_count == 1 and len(numeric_cols) == 1 and len(columns) == 1:
        return VizConfig(
            chart_type="kpi",
            data=records,
            x_key=columns[0],
            y_keys=numeric_cols,
            title=columns[0].replace("_", " ").title(),
        )

    if _is_datelike(columns[0], rows[0][0]) and numeric_cols:
        return VizConfig(
            chart_type="line",
            data=records,
            x_key=columns[0],
            y_keys=numeric_cols,
            title=f"{', '.join(numeric_cols)} over {columns[0]}",
        )

    first_is_cat = not _is_numeric(rows[0][0]) and not _is_datelike(columns[0], rows[0][0])
    if first_is_cat and numeric_cols:
        chart_type = "bar" if len(numeric_cols) == 1 else "grouped_bar"
        return VizConfig(
            chart_type=chart_type,
            data=records,
            x_key=columns[0],
            y_keys=numeric_cols,
            title=f"{', '.join(numeric_cols)} by {columns[0]}",
        )

    return VizConfig(
        chart_type="table",
        data=records,
        x_key=columns[0],
        y_keys=[c for c in columns if c != columns[0]],
        title=", ".join(columns),
    )


# chart picker for ML results — switch on technique
def _detect_ml_chart(ml_result: dict) -> VizConfig:
    technique = ml_result.get("technique", "")
    chart_data = ml_result.get("chart_data") or []

    summary = ml_result.get("summary") or {}
    feats = [f["id"] for f in summary.get("features") or []]

    if technique == "forecast":
        return VizConfig(
            chart_type="forecast_line",
            data=chart_data,
            x_key="month",
            y_keys=["actual", "forecast", "lower", "upper"],
            title=f"{summary.get('metric_label') or 'Forecast'}: recorded and forecast",
        )

    if technique == "cluster":
        x, y = (feats + ["total_spend", "num_purchases"])[:2] if len(feats) >= 2 else ("total_spend", "num_purchases")
        return VizConfig(
            chart_type="scatter",
            data=chart_data,
            x_key=x,
            y_keys=[y],
            title=f"{(summary.get('entity_plural') or 'Customer').capitalize()} segments (k={summary.get('k', '?')})",
        )

    if technique == "anomaly":
        x, y = (feats[0], feats[1]) if len(feats) >= 2 else ("sale_price", "discount_pct")
        return VizConfig(
            chart_type="scatter",
            data=chart_data,
            x_key=x,
            y_keys=[y],
            title=f"Unusual {summary.get('entity_plural') or 'records'} ({summary.get('anomalies_found', 0)} flagged)",
        )

    return VizConfig(chart_type="table", data=chart_data, x_key="", y_keys=[], title="ML result")


# decide a chart config for the current state
def generate_chart_config(state: AutoInsightState) -> VizConfig:
    ml_result = state.get("ml_result") or {}
    if ml_result.get("technique"):
        return _detect_ml_chart(ml_result)

    query_result = state.get("query_result") or {}
    if query_result.get("rows"):
        return _detect_sql_chart(query_result)

    return VizConfig(chart_type="table", data=[], x_key="", y_keys=[], title="No result")


# render a VizConfig as a PNG via matplotlib
def _render_chart_png(viz: VizConfig) -> bytes | None:
    chart_type = viz.get("chart_type")
    data = viz.get("data") or []

    if chart_type in ("table", "empty", "kpi") or not data:
        return None

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None

    fig, ax = plt.subplots(figsize=(7, 3.5), dpi=120)
    x_key = viz.get("x_key", "")
    y_keys = viz.get("y_keys") or []

    try:
        if chart_type == "line":
            x = [d.get(x_key) for d in data]
            for yk in y_keys:
                y = [d.get(yk) for d in data]
                ax.plot(x, y, marker="o", label=yk, linewidth=2)

        elif chart_type == "forecast_line":
            months = [d.get("month") for d in data]
            actuals = [d.get("actual") for d in data]
            forecasts = [d.get("forecast") for d in data]
            lowers = [d.get("lower") for d in data]
            uppers = [d.get("upper") for d in data]
            ax.plot(months, actuals, marker="o", label="Actual", linewidth=2, color="#2563eb")
            ax.plot(months, forecasts, marker="s", label="Forecast", linewidth=2, color="#ef4444", linestyle="--")
            lb = [l if l is not None else None for l in lowers]
            ub = [u if u is not None else None for u in uppers]
            ci_months = [m for m, l, u in zip(months, lb, ub) if l is not None and u is not None]
            ci_lower = [l for l in lb if l is not None]
            ci_upper = [u for u in ub if u is not None]
            if ci_months:
                ax.fill_between(ci_months, ci_lower, ci_upper, alpha=0.2, color="#ef4444", label="80% CI")

        elif chart_type in ("bar", "grouped_bar"):
            x_labels = [str(d.get(x_key)) for d in data]
            if chart_type == "bar" and y_keys:
                y = [d.get(y_keys[0]) for d in data]
                ax.bar(x_labels, y, color="#2563eb")
            else:
                import numpy as np
                xs = np.arange(len(x_labels))
                width = 0.8 / max(len(y_keys), 1)
                for i, yk in enumerate(y_keys):
                    y = [d.get(yk) for d in data]
                    ax.bar(xs + i * width, y, width=width, label=yk)
                ax.set_xticks(xs + width * (len(y_keys) - 1) / 2)
                ax.set_xticklabels(x_labels)

        elif chart_type == "scatter":
            if y_keys:
                x = [d.get(x_key) for d in data]
                y = [d.get(y_keys[0]) for d in data]
                ax.scatter(x, y, s=40, alpha=0.6, color="#ef4444")

        else:
            return None

        ax.set_title(viz.get("title", ""), fontsize=11)
        ax.set_xlabel(x_key)
        ax.grid(True, alpha=0.3)
        if y_keys and chart_type != "scatter":
            ax.legend(loc="best", fontsize=8)
        if chart_type in ("bar", "grouped_bar") and len(data) > 5:
            fig.autofmt_xdate(rotation=35)

        buf = io.BytesIO()
        fig.tight_layout()
        fig.savefig(buf, format="png", bbox_inches="tight")
        plt.close(fig)
        return buf.getvalue()
    except Exception:
        plt.close(fig)
        return None


# build a PDF report from a list of session entries
def build_pdf_report(
    sessions: list[dict[str, Any]],
    output_path: str | Path,
    *,
    title: str = "AutoInsight — Session Report",
) -> Path:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.lib import colors
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak,
            Table, TableStyle,
        )
    except ImportError as e:
        raise RuntimeError("reportlab not installed — run: pip install reportlab") from e

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        title=title,
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="SmallCode", parent=styles["Code"],
        fontSize=8, leading=10, backColor=colors.whitesmoke,
    ))
    styles.add(ParagraphStyle(
        name="SmallGrey", parent=styles["BodyText"],
        fontSize=9, textColor=colors.grey,
    ))

    story: list[Any] = []

    story.append(Paragraph(title, styles["Title"]))
    story.append(Paragraph(
        f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · "
        f"{len(sessions)} queries in this session",
        styles["SmallGrey"],
    ))
    story.append(Spacer(1, 8 * mm))

    for idx, s in enumerate(sessions, start=1):
        story.append(Paragraph(
            f"<b>Q{idx}.</b> {_escape(s.get('user_query', '—'))}",
            styles["Heading3"],
        ))

        resp = s.get("response") or ""
        if resp:
            story.append(Spacer(1, 2 * mm))
            story.append(Paragraph(_escape(resp), styles["BodyText"]))

        sql = s.get("sql_query") or ""
        if sql:
            story.append(Spacer(1, 3 * mm))
            story.append(Paragraph("<b>SQL</b>", styles["SmallGrey"]))
            story.append(Paragraph(_escape(sql), styles["SmallCode"]))

        viz = s.get("viz_config") or {}
        if viz:
            png = _render_chart_png(viz)
            if png:
                img = Image(io.BytesIO(png), width=160 * mm, height=80 * mm)
                story.append(Spacer(1, 3 * mm))
                story.append(img)

        rc = s.get("row_count")
        if rc is not None:
            story.append(Paragraph(f"Rows affected: {rc}", styles["SmallGrey"]))

        story.append(Spacer(1, 6 * mm))

        if idx % 2 == 0 and idx != len(sessions):
            story.append(PageBreak())

    doc.build(story)
    return output_path


# escape HTML-ish characters for ReportLab Paragraphs
def _escape(text: str) -> str:
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;"))


# public API — one method per output type
class VisualizationService:

    def generate_chart_config(self, state: AutoInsightState) -> VizConfig:
        return generate_chart_config(state)

    def build_pdf_report(
        self,
        sessions: list[dict[str, Any]],
        output_path: str | Path,
        *,
        title: str = "AutoInsight — Session Report",
    ) -> Path:
        return build_pdf_report(sessions, output_path, title=title)


_viz_service: VisualizationService | None = None


def get_visualization_service() -> VisualizationService:
    global _viz_service
    if _viz_service is None:
        _viz_service = VisualizationService()
    return _viz_service
