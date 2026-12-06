import io
import numpy as np
import pandas as pd
import pytest

from autoclean import (CleaningOptions, DatasetLoadError, build_quality_report,
                       clean_dataframe, load_dataset)
from autoclean.cleaning import default_changes_preview

SAMPLES = __import__("pathlib").Path(__file__).resolve().parents[1] / "samples"


# ------------------------------------------------------------------ loading
def test_load_csv_and_xlsx_samples():
    for name in ("messy_customers.csv", "messy_customers.xlsx"):
        ds = load_dataset(SAMPLES / name, name)
        assert ds.df.shape == (325, 8)
        assert ds.size_bytes > 0


def test_load_xls_legacy_rejected_gracefully_when_corrupt():
    with pytest.raises(DatasetLoadError):
        load_dataset(b"not really excel", "broken.xls")
    with pytest.raises(DatasetLoadError):
        load_dataset(b"not really excel", "broken.xlsx")


def test_load_validation_errors():
    with pytest.raises(DatasetLoadError, match="Unsupported"):
        load_dataset(b"x", "notes.txt")
    with pytest.raises(DatasetLoadError, match="empty"):
        load_dataset(b"", "a.csv")
    with pytest.raises(DatasetLoadError):
        load_dataset(b"a,b\n", "headers_only.csv")
    with pytest.raises(DatasetLoadError, match="limit"):
        load_dataset(b"a,b\n1,2\n", "a.csv", max_mb=0.0000001)


def test_load_latin1_and_dup_columns():
    raw = "name,name,\nJosé,1,2\n".encode("cp1252")
    ds = load_dataset(raw, "x.csv")
    assert ds.df.columns[0] == "name" and ds.df.columns[1] in ("name.1", "name_2")
    assert ds.df.columns[2] == "column_3"  # 'Unnamed: 2' replaced
    assert ds.df.iloc[0, 0] == "José"
    assert len(ds.df.columns) == len(set(ds.df.columns))


# --------------------------------------------------------- regression: bugs
def test_mixed_column_numbers_survive_trim():
    """v1 bug: .str.strip() turned real numbers in mixed columns into NaN."""
    df = pd.DataFrame({"mixed": pd.Series(["  a ", 5, None, 7.5, "b"], dtype="object"), "k": range(5)})
    res = clean_dataframe(df, CleaningOptions(remove_duplicates=False, convert_numeric=False))
    vals = res.cleaned["mixed"].tolist()
    assert vals[0] == "a" and vals[1] == 5 and vals[3] == 7.5


def test_numeric_dtype_preserved_when_filling():
    """v1 bug: fillna('Unknown') turned numeric columns into text."""
    df = pd.DataFrame({"salary": [1.5, np.nan, 3.0, 4.0, 5.0], "name": ["a", None, "c", "d", "e"], "k": range(5)})
    res = clean_dataframe(df, CleaningOptions.recommended())
    assert pd.api.types.is_numeric_dtype(res.cleaned["salary"])
    assert res.cleaned["salary"].isna().sum() == 0
    assert res.cleaned["name"].tolist()[1] == "Unknown"


def test_input_not_mutated():
    df = pd.read_csv(SAMPLES / "messy_customers.csv")
    snapshot = df.copy(deep=True)
    clean_dataframe(df, CleaningOptions.recommended())
    pd.testing.assert_frame_equal(df, snapshot)


# ------------------------------------------------------------- core features
def test_duplicates_removed_and_reviewable():
    df = pd.DataFrame({"a": [1, 1, 2], "b": ["x", "x", "y"]})
    res = clean_dataframe(df)
    assert len(res.cleaned) == 2
    assert res.summary()["duplicates_removed"] == 1
    assert len(res.removed_rows) == 1


def test_near_duplicates_caught_after_normalisation():
    df = pd.DataFrame({"name": ["Alice ", "alice", "ALICE", "Bob"], "n": [1, 1, 1, 2]})
    res = clean_dataframe(df, CleaningOptions(case_mode="lower"))
    assert len(res.cleaned) == 2


def test_missing_strategies():
    df = pd.DataFrame({"x": [1.0, 2.0, np.nan, 100.0, 3.0, 4.0, 5.0, 6.0, 7.0],
                       "c": ["a", "a", None, "b", "a", "b", "a", "a", "b"], "k": range(9)})
    r = clean_dataframe(df, CleaningOptions(missing_numeric="median", missing_categorical="mode", remove_duplicates=False))
    assert r.cleaned["x"].iloc[2] == df["x"].median()
    assert r.cleaned["c"].iloc[2] == "a"
    r2 = clean_dataframe(df, CleaningOptions(missing_numeric="drop_rows", remove_duplicates=False))
    assert len(r2.cleaned) == 8
    r3 = clean_dataframe(df, CleaningOptions(column_strategies={"x": "zero"}, remove_duplicates=False))
    assert r3.cleaned["x"].iloc[2] == 0
    r4 = clean_dataframe(df, CleaningOptions(remove_duplicates=False))  # none -> untouched
    assert r4.cleaned["x"].isna().sum() == 1


def test_placeholder_tokens_become_missing():
    df = pd.DataFrame({"c": ["a", "N/A", "  ", "-", "b", "null"], "k": range(6)})
    r = clean_dataframe(df, CleaningOptions(remove_duplicates=False))
    assert r.cleaned["c"].isna().sum() == 4


def test_text_numbers_converted_and_invalid_reported():
    df = pd.DataFrame({"price": ["1,200", "$30", "45", "abc", "50", "60", "70", "80", "90", "100"]})
    r = clean_dataframe(df, CleaningOptions(remove_duplicates=False))
    assert pd.api.types.is_numeric_dtype(r.cleaned["price"])
    assert r.cleaned["price"].iloc[0] == 1200
    assert r.cleaned["price"].isna().sum() == 1
    assert any("abc" in w for w in r.warnings)


def test_leading_zero_ids_not_converted():
    df = pd.DataFrame({"zip": ["00123", "01234", "99999", "02134"], "phone": ["0987654321", "0123456789", "0555", "0777"]})
    r = clean_dataframe(df, CleaningOptions(remove_duplicates=False))
    assert r.cleaned["zip"].tolist() == df["zip"].tolist()
    assert r.cleaned["phone"].tolist() == df["phone"].tolist()


def test_dates_converted_and_invalid_reported():
    df = pd.DataFrame({"signup_date": ["2024-01-15", "2024-02-20", "not a date", "2024-03-01", None, "2024-04-04"], "k": range(6)})
    r = clean_dataframe(df, CleaningOptions(remove_duplicates=False))
    assert pd.api.types.is_datetime64_any_dtype(r.cleaned["signup_date"])
    assert r.cleaned["signup_date"].isna().sum() == 2
    assert any("invalid date" in w for w in r.warnings)


def test_dayfirst_option():
    df = pd.DataFrame({"d": ["03/04/2024", "05/06/2024", "07/08/2024", "09/10/2024"], "k": [1, 2, 3, 4]})
    mf = clean_dataframe(df, CleaningOptions(dayfirst=False)).cleaned["d"].iloc[0]
    df_ = clean_dataframe(df, CleaningOptions(dayfirst=True)).cleaned["d"].iloc[0]
    assert (mf.month, df_.month) == (3, 4)


def test_email_validation_report_and_clear():
    df = pd.DataFrame({"email": ["A@X.com ", "bad", "c@z", "ok@y.org", None], "k": range(5)})
    r = clean_dataframe(df)
    assert r.cleaned["email"].iloc[0] == "a@x.com"
    assert r.cleaned["email"].iloc[1] == "bad"  # report-only by default
    assert any("invalid email" in w for w in r.warnings)
    r2 = clean_dataframe(df, CleaningOptions(invalid_email_action="set_missing"))
    assert r2.cleaned["email"].isna().sum() == 3  # bad, c@z, None


def test_outlier_actions():
    vals = [10, 11, 12, 10, 11, 13, 12, 11, 10, 12, 9_999]
    df = pd.DataFrame({"v": vals, "k": range(11)})
    rep = clean_dataframe(df, CleaningOptions(outlier_action="report"))
    assert rep.cleaned["v"].max() == 9_999 and any("outlier" in w for w in rep.warnings)
    cap = clean_dataframe(df, CleaningOptions(outlier_action="cap"))
    assert cap.cleaned["v"].max() < 100
    rem = clean_dataframe(df, CleaningOptions(outlier_action="remove"))
    assert len(rem.cleaned) == 10


def test_case_modes():
    df = pd.DataFrame({"city": ["chennai", "CHENNAI", "Mumbai", "mumbai"] * 3, "i": range(12)})
    r = clean_dataframe(df, CleaningOptions(case_mode="title", remove_duplicates=False))
    assert set(r.cleaned["city"]) == {"Chennai", "Mumbai"}


# ------------------------------------------------------------------- scoring
def test_quality_score_improves_on_sample():
    df = pd.read_csv(SAMPLES / "messy_customers.csv")
    r = clean_dataframe(df, CleaningOptions(case_mode="title", missing_numeric="median", missing_categorical="unknown"))
    assert r.after.score > r.before.score
    assert r.after.duplicate_rows == 0
    assert r.after.total_missing < r.before.total_missing
    # numeric + category columns are fully filled; emails/dates are never invented
    for col in ("age", "salary", "name", "city", "status"):
        assert r.cleaned[col].isna().sum() == 0, col
    assert 0 <= r.before.score <= 100


def test_clean_dataset_scores_100():
    df = pd.DataFrame({"a": range(20), "b": list("abcdefghijklmnopqrst")})
    assert build_quality_report(df).score == 100.0


def test_score_breakdown_adds_up():
    df = pd.read_csv(SAMPLES / "messy_customers.csv")
    rep = build_quality_report(df)
    assert abs(sum(x["contribution"] for x in rep.score_breakdown()) - rep.score) < 0.5
    assert rep.issues, "messy sample should produce issues"


# ------------------------------------------------------------ edge cases
def test_empty_and_degenerate_inputs():
    with pytest.raises(ValueError):
        clean_dataframe(pd.DataFrame())
    one = pd.DataFrame({"a": [1]})
    assert len(clean_dataframe(one).cleaned) == 1
    allnull = pd.DataFrame({"a": [None, None], "b": [None, None]})
    r = clean_dataframe(allnull)
    assert len(r.cleaned) == 0


def test_unusual_column_names_and_unhashable_cells():
    df = pd.DataFrame({"weird col!@#": [1, 1, 2], "日本語": ["a", "a", "b"], 3: [[1], [1], [2]]})
    df.columns = [str(c) for c in df.columns]
    r = clean_dataframe(df)
    assert len(r.cleaned) == 2


def test_progress_callback_reaches_100():
    seen = []
    clean_dataframe(pd.DataFrame({"a": [1, 2]}), progress=lambda f, t: seen.append(f))
    assert seen[-1] == 1.0 and seen == sorted(seen)


def test_invalid_options_rejected():
    with pytest.raises(ValueError):
        clean_dataframe(pd.DataFrame({"a": [1]}), CleaningOptions(missing_numeric="banana"))


def test_changes_preview():
    df = pd.DataFrame({"a": ["x ", "y"], "b": [1, 2]})
    r = clean_dataframe(df, CleaningOptions(remove_duplicates=False))
    p = default_changes_preview(r)
    assert not p.empty and p.iloc[0]["Column"] == "a"


def test_large_dataset_speed():
    import time
    n = 200_000
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"id": np.arange(n), "v": rng.normal(size=n),
                       "c": rng.choice(["a ", "A", "b", None], n)})
    t = time.time()
    clean_dataframe(df, CleaningOptions.recommended())
    assert time.time() - t < 30


def test_suspicious_values_warned_not_changed():
    df = pd.DataFrame({"age": [25, -4, 150, 30, 41], "k": range(5)})
    r = clean_dataframe(df)
    assert r.cleaned["age"].tolist() == [25, -4, 150, 30, 41]
    assert any("negative" in w for w in r.warnings) and any("above 120" in w for w in r.warnings)
