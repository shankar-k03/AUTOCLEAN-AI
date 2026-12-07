"""Professional, local-only PDF and Excel reporting for AutoClean AI."""
from __future__ import annotations
import io
from datetime import datetime
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


def _quality_frame(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "Column": [str(c) for c in df.columns],
        "Data Type": [str(t) for t in df.dtypes],
        "Missing": [int(v) for v in df.isna().sum().values],
        "Missing (%)": [round(float(v) * 100, 2) for v in df.isna().mean().values],
        "Unique": [int(v) for v in df.nunique(dropna=True).values],
    })


def build_excel_report(df: pd.DataFrame, dataset_name: str = "Dataset") -> bytes:
    output = io.BytesIO()
    quality = _quality_frame(df)
    numeric = df.select_dtypes(include="number")
    overview = pd.DataFrame([
        ("Dataset", str(dataset_name)),
        ("Generated (UTC)", datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")),
        ("Rows", int(len(df))), ("Columns", int(len(df.columns))),
        ("Missing cells", int(df.isna().sum().sum())),
        ("Duplicate rows", int(df.duplicated().sum())),
        ("Completeness (%)", round(float(df.notna().mean().mean() * 100), 2) if df.size else 100.0),
    ], columns=["Metric", "Value"])
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        overview.to_excel(writer, sheet_name="Overview", index=False)
        quality.to_excel(writer, sheet_name="Column Quality", index=False)
        if not numeric.empty:
            numeric.describe().T.reset_index(names="Column").to_excel(writer, sheet_name="Numeric Statistics", index=False)
        category_rows = []
        for col in df.select_dtypes(include=["object", "category", "bool", "string"]).columns[:12]:
            for value, count in df[col].fillna("(Missing)").astype(str).value_counts().head(10).items():
                category_rows.append((str(col), str(value), int(count)))
        pd.DataFrame(category_rows, columns=["Column", "Value", "Count"]).to_excel(writer, sheet_name="Top Categories", index=False)
        for sheet in writer.book.worksheets:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            for cells in sheet.columns:
                letter = cells[0].column_letter
                sheet.column_dimensions[letter].width = min(max(max(len(str(c.value or "")) for c in cells) + 2, 12), 38)
    return output.getvalue()


def build_pdf_report(df: pd.DataFrame, dataset_name: str = "Dataset") -> bytes:
    output = io.BytesIO()
    doc = SimpleDocTemplate(output, pagesize=landscape(A4), rightMargin=14*mm, leftMargin=14*mm,
                            topMargin=14*mm, bottomMargin=14*mm, title="AutoClean AI Data Report", author="AutoClean AI")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", parent=styles["Title"], textColor=colors.HexColor("#24345B"), fontSize=23, leading=28))
    styles.add(ParagraphStyle(name="Subtle", parent=styles["Normal"], textColor=colors.HexColor("#667085"), fontSize=9))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=colors.HexColor("#5145CD"), spaceBefore=10, spaceAfter=6))
    story = [Paragraph("AutoClean AI", styles["ReportTitle"]), Paragraph("DATA QUALITY & ANALYTICS REPORT", styles["Subtle"]),
             Spacer(1, 6*mm), Paragraph(str(dataset_name).replace("&", "&amp;"), styles["Heading1"]),
             Paragraph(f"Generated {datetime.utcnow().strftime('%d %b %Y, %H:%M UTC')}", styles["Subtle"]), Spacer(1, 5*mm)]
    missing, duplicates = int(df.isna().sum().sum()), int(df.duplicated().sum())
    completeness = float(df.notna().mean().mean() * 100) if df.size else 100.0
    kpi = [["Rows", "Columns", "Missing cells", "Duplicate rows", "Completeness"],
           [f"{len(df):,}", f"{len(df.columns):,}", f"{missing:,}", f"{duplicates:,}", f"{completeness:.1f}%"]]
    table = Table(kpi, colWidths=[48*mm]*5)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#26365B")),("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("BACKGROUND",(0,1),(-1,1),colors.HexColor("#F1F4FB")),("TEXTCOLOR",(0,1),(-1,1),colors.HexColor("#26365B")),
        ("FONTNAME",(0,0),(-1,-1),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),10),("ALIGN",(0,0),(-1,-1),"CENTER"),
        ("TOPPADDING",(0,0),(-1,-1),9),("BOTTOMPADDING",(0,0),(-1,-1),9),("BOX",(0,0),(-1,-1),.5,colors.HexColor("#DCE3F0")),
        ("INNERGRID",(0,0),(-1,-1),.35,colors.HexColor("#DCE3F0"))]))
    story += [table, Paragraph("Column quality profile", styles["Section"])]
    quality = _quality_frame(df)
    data = [quality.columns.tolist()] + quality.head(45).astype(str).values.tolist()
    qtable = Table(data, repeatRows=1, colWidths=[55*mm,38*mm,28*mm,30*mm,25*mm])
    qtable.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#26365B")),("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),8),
        ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F6F8FC")]),
        ("GRID",(0,0),(-1,-1),.3,colors.HexColor("#DCE3F0")),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
    story.append(qtable)
    if len(quality) > 45:
        story.append(Paragraph(f"Showing first 45 of {len(quality)} columns. See Excel report for all columns.", styles["Subtle"]))
    numeric = df.select_dtypes(include="number")
    if not numeric.empty:
        story.append(Paragraph("Numeric summary", styles["Section"]))
        summary = numeric.describe().T.reset_index(names="Column").round(3)
        summary_data = [summary.columns.tolist()] + summary.head(25).astype(str).values.tolist()
        summary_table = Table(summary_data, repeatRows=1)
        summary_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#26365B")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
            ("FONTSIZE",(0,0),(-1,-1),7),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F6F8FC")]),
            ("GRID",(0,0),(-1,-1),.3,colors.HexColor("#DCE3F0"))]))
        story.append(summary_table)
    story += [Spacer(1,5*mm), Paragraph("Interpretation note",styles["Section"]),
              Paragraph("Missingness and duplicate flags identify records for review; they do not automatically mean data is incorrect. Confirm business rules before deleting or imputing values.",styles["BodyText"])]
    doc.build(story)
    return output.getvalue()
