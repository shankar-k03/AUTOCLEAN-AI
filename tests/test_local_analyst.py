import pandas as pd

from autoclean.local_analyst import answer_question, build_brief


def sample_data():
    return pd.DataFrame({
        "sales": [10, 20, 30, 1000],
        "region": ["East", "West", "East", "East"],
        "note": ["ok", None, "ok", "review"],
    })


def test_build_brief_reports_dataset_shape_and_missing_values():
    brief = build_brief(sample_data())
    assert any("4 rows and 3 columns" in item for item in brief)
    assert any("1 cells are missing" in item for item in brief)


def test_missing_question_reports_column():
    answer = answer_question(sample_data(), "Which columns have missing values?")
    assert "note" in answer
    assert "1 missing" in answer


def test_outlier_question_uses_iqr():
    answer = answer_question(sample_data(), "Find outliers")
    assert "sales" in answer
    assert "IQR" in answer


def test_correlation_requires_two_numeric_columns():
    answer = answer_question(pd.DataFrame({"sales": [1, 2, 3]}), "show correlations")
    assert "two numeric columns" in answer


def test_unsupported_question_does_not_make_up_an_answer():
    answer = answer_question(sample_data(), "Tell me tomorrow's lottery number")
    assert "I can answer questions" in answer
