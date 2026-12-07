import io
import pandas as pd
from pypdf import PdfReader
from autoclean.reporting import build_excel_report, build_pdf_report


def sample_frame():
    return pd.DataFrame({"region":["North","South","North",None],"sales":[100.0,150.0,None,220.0],"orders":[2,3,2,4]})


def test_pdf_report_is_valid_and_contains_dataset_title():
    payload = build_pdf_report(sample_frame(), "Quarterly Sales")
    assert payload.startswith(b"%PDF")
    reader = PdfReader(io.BytesIO(payload))
    text = " ".join(page.extract_text() or "" for page in reader.pages)
    assert "Quarterly Sales" in text
    assert "Column quality profile" in text


def test_excel_report_contains_expected_sheets_and_metrics():
    payload = build_excel_report(sample_frame(), "Quarterly Sales")
    workbook = pd.ExcelFile(io.BytesIO(payload))
    assert {"Overview","Column Quality","Numeric Statistics","Top Categories"}.issubset(workbook.sheet_names)
    overview = pd.read_excel(io.BytesIO(payload), sheet_name="Overview")
    assert int(overview.loc[overview["Metric"]=="Rows","Value"].iloc[0]) == 4


def test_report_handles_empty_dataframe():
    assert build_pdf_report(pd.DataFrame()).startswith(b"%PDF")
    assert build_excel_report(pd.DataFrame())
