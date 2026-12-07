import numpy as np
import pandas as pd
import pytest

from autoclean.model_lab import (
    train_predictor, cluster_records, flag_anomalies,
    statistical_tests, linear_forecast, evaluate_forecast
)


def frame():
    rng = np.random.default_rng(4)
    n = 80
    x = rng.normal(size=n)
    group = np.where(x > 0, "high", "low")
    return pd.DataFrame({
        "x": x,
        "y": 2 * x + rng.normal(scale=.2, size=n),
        "group": group,
        "segment_value": np.repeat([1, 2, 3, 4], 20),
    })


def test_regression_model_returns_holdout_metrics():
    result = train_predictor(frame(), "y", "regression")
    assert result["task"] == "regression"
    assert result["test_rows"] > 0
    assert "RMSE" in result["metric"]
    assert not result["preview"].empty


def test_classification_model_returns_accuracy():
    result = train_predictor(frame(), "group", "classification")
    assert result["task"] == "classification"
    assert "Accuracy" in result["metric"]


def test_clustering_adds_cluster_labels():
    result = cluster_records(frame(), ["x", "y"], 3)
    assert "Cluster" in result.columns
    assert result["Cluster"].nunique() == 3


def test_anomaly_detection_adds_flags_and_scores():
    result = flag_anomalies(frame(), ["x", "y"], .05)
    assert "Anomaly" in result.columns
    assert "Anomaly score" in result.columns
    assert result["Anomaly"].any()


def test_statistics_and_group_test():
    result = statistical_tests(frame(), "y", "group")
    assert result["count"] == 80
    assert "p_value" in result


def test_linear_forecast_returns_requested_periods():
    result = linear_forecast(frame()["y"], 5)
    assert len(result) == 5
    assert result["Forecast"].notna().all()


def test_model_rejects_unknown_target():
    with pytest.raises(ValueError):
        train_predictor(frame(), "missing", "regression")


def test_forecast_methods_return_holdout_metrics():
    values = pd.Series(np.linspace(10, 30, 40) + np.sin(np.arange(40)))
    for method in ("linear", "moving_average", "seasonal_naive"):
        result = evaluate_forecast(values, periods=4, method=method, seasonal_periods=4)
        assert len(result["forecast"]) == 4
        assert result["mae"] >= 0 and result["rmse"] >= 0
        assert result["holdout_rows"] >= 2


def test_forecast_requires_enough_ordered_observations():
    with pytest.raises(ValueError):
        evaluate_forecast(pd.Series([1, 2, 3]), method="linear")
