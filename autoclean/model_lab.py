"""Practical, local machine-learning utilities for AutoClean AI.

All calculations run in-process. No external API or data upload is used.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest, RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.cluster import KMeans
from sklearn.metrics import accuracy_score, classification_report, mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def _features(frame: pd.DataFrame):
    numeric = frame.select_dtypes(include="number").columns.tolist()
    categorical = frame.select_dtypes(include=["object", "category", "bool", "string"]).columns.tolist()
    transformers = []
    if numeric:
        transformers.append(("numeric", Pipeline([("imputer", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric))
    if categorical:
        transformers.append(("categorical", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("encode", OneHotEncoder(handle_unknown="ignore"))]), categorical))
    if not transformers:
        raise ValueError("Choose at least one usable numeric or categorical feature.")
    return ColumnTransformer(transformers)


def train_predictor(df: pd.DataFrame, target: str, task: str = "auto") -> dict:
    if target not in df.columns:
        raise ValueError("Select a valid target column.")
    data = df.dropna(subset=[target]).copy()
    if len(data) < 12:
        raise ValueError("At least 12 rows with a target value are required.")
    y = data[target]
    X = data.drop(columns=[target])
    X = X.loc[:, X.nunique(dropna=True) > 1]
    if X.empty:
        raise ValueError("No usable feature columns remain after excluding the target.")
    if task == "auto":
        task = "classification" if (not pd.api.types.is_numeric_dtype(y) or y.nunique() <= 15) else "regression"
    if task == "classification":
        if y.nunique() < 2:
            raise ValueError("Classification requires at least two target classes.")
        counts = y.value_counts()
        stratify = y if counts.min() >= 2 else None
        model = RandomForestClassifier(n_estimators=160, random_state=42, class_weight="balanced")
    elif task == "regression":
        y = pd.to_numeric(y, errors="coerce")
        valid = y.notna()
        X, y = X.loc[valid], y.loc[valid]
        if len(y) < 12:
            raise ValueError("At least 12 valid numeric target values are required.")
        stratify = None
        model = RandomForestRegressor(n_estimators=160, random_state=42, n_jobs=-1)
    else:
        raise ValueError("Task must be auto, classification or regression.")
    test_size = max(2, int(round(len(data) * 0.2)))
    if len(y) - test_size < 2:
        raise ValueError("Not enough rows for a reliable train/test split.")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size / len(y), random_state=42, stratify=stratify
    )
    pipeline = Pipeline([("preprocess", _features(X)), ("model", model)])
    pipeline.fit(X_train, y_train)
    pred = pipeline.predict(X_test)
    if task == "classification":
        score = accuracy_score(y_test, pred)
        metric = f"Accuracy: {score:.3f}"
        details = classification_report(y_test, pred, output_dict=True, zero_division=0)
    else:
        rmse = float(np.sqrt(mean_squared_error(y_test, pred)))
        score = float(r2_score(y_test, pred)) if len(y_test) > 1 else float("nan")
        metric = f"R²: {score:.3f} · MAE: {mean_absolute_error(y_test, pred):.3f} · RMSE: {rmse:.3f}"
        details = {"mae": float(mean_absolute_error(y_test, pred)), "rmse": rmse}
    importance = []
    try:
        names = pipeline.named_steps["preprocess"].get_feature_names_out()
        vals = pipeline.named_steps["model"].feature_importances_
        importance = sorted(
            [{"feature": str(n).split("__", 1)[-1], "importance": float(v)} for n, v in zip(names, vals)],
            key=lambda item: item["importance"], reverse=True
        )[:20]
    except (AttributeError, ValueError):
        pass
    preview = pd.DataFrame({"Actual": y_test.astype(str).values, "Predicted": pd.Series(pred).astype(str).values})
    return {"task": task, "metric": metric, "score": score, "details": details,
            "importance": pd.DataFrame(importance), "preview": preview, "train_rows": len(X_train), "test_rows": len(X_test)}


def cluster_records(df: pd.DataFrame, columns: list[str], clusters: int = 3) -> pd.DataFrame:
    if not columns:
        raise ValueError("Select numeric columns for clustering.")
    X = df[columns].apply(pd.to_numeric, errors="coerce")
    X = X.replace([np.inf, -np.inf], np.nan)
    X = X.dropna(axis=1, how="all")
    if X.shape[1] == 0 or len(X) < clusters:
        raise ValueError("Not enough usable numeric data for the selected cluster count.")
    X = X.fillna(X.median()).fillna(0)
    scaled = StandardScaler().fit_transform(X)
    labels = KMeans(n_clusters=clusters, random_state=42, n_init=10).fit_predict(scaled)
    result = df.loc[X.index].copy()
    result["Cluster"] = labels.astype(int)
    return result


def flag_anomalies(df: pd.DataFrame, columns: list[str], contamination: float = 0.05) -> pd.DataFrame:
    if not columns:
        raise ValueError("Select numeric columns for anomaly detection.")
    X = df[columns].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    X = X.dropna(axis=1, how="all")
    if X.shape[1] == 0 or len(X) < 10:
        raise ValueError("At least 10 rows and one usable numeric column are required.")
    X = X.fillna(X.median()).fillna(0)
    model = IsolationForest(contamination=contamination, random_state=42)
    result = df.loc[X.index].copy()
    result["Anomaly"] = model.fit_predict(X) == -1
    result["Anomaly score"] = -model.score_samples(X)
    return result.sort_values("Anomaly score", ascending=False)


def statistical_tests(df: pd.DataFrame, numeric_col: str, group_col: str | None = None) -> dict:
    values = pd.to_numeric(df[numeric_col], errors="coerce").dropna()
    if len(values) < 3:
        raise ValueError("At least three valid numeric observations are required.")
    result = {"count": int(len(values)), "mean": float(values.mean()), "median": float(values.median()),
              "std": float(values.std()), "skew": float(values.skew()), "kurtosis": float(values.kurtosis())}
    if group_col and group_col in df.columns:
        paired = pd.DataFrame({"value": pd.to_numeric(df[numeric_col], errors="coerce"), "group": df[group_col]}).dropna()
        groups = [g["value"].to_numpy() for _, g in paired.groupby("group") if len(g) >= 2]
        if len(groups) == 2:
            test = stats.ttest_ind(groups[0], groups[1], equal_var=False)
            result.update({"test": "Welch two-sample t-test", "statistic": float(test.statistic), "p_value": float(test.pvalue)})
        elif len(groups) > 2:
            test = stats.f_oneway(*groups)
            result.update({"test": "One-way ANOVA", "statistic": float(test.statistic), "p_value": float(test.pvalue)})
    return result


def linear_forecast(values: pd.Series, periods: int = 6) -> pd.DataFrame:
    series = pd.to_numeric(values, errors="coerce").dropna().reset_index(drop=True)
    if len(series) < 5:
        raise ValueError("At least five valid observations are required for a simple trend forecast.")
    periods = max(1, min(int(periods), 36))
    x = np.arange(len(series), dtype=float)
    slope, intercept = np.polyfit(x, series.to_numpy(dtype=float), 1)
    future_x = np.arange(len(series), len(series) + periods, dtype=float)
    return pd.DataFrame({"Period": np.arange(1, periods + 1), "Forecast": intercept + slope * future_x})


def evaluate_forecast(values: pd.Series, periods: int = 6, method: str = "linear", seasonal_periods: int = 4) -> dict:
    """Forecast a numeric sequence and report a simple chronological holdout check."""
    series = pd.to_numeric(values, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna().reset_index(drop=True)
    if len(series) < 10:
        raise ValueError("At least 10 valid ordered observations are required for forecast validation.")
    periods = max(1, min(int(periods), 36))
    holdout_size = max(2, min(int(round(len(series) * 0.2)), len(series) // 3))
    train = series.iloc[:-holdout_size].to_numpy(dtype=float)
    actual = series.iloc[-holdout_size:].to_numpy(dtype=float)
    def predict(history: np.ndarray, steps: int, mode: str) -> np.ndarray:
        if mode == "linear":
            x = np.arange(len(history), dtype=float)
            slope, intercept = np.polyfit(x, history, 1)
            return intercept + slope * np.arange(len(history), len(history) + steps, dtype=float)
        if mode == "moving_average":
            return np.repeat(float(np.mean(history[-min(5, len(history)): ])), steps)
        if mode == "seasonal_naive":
            season = max(2, min(int(seasonal_periods), len(history)))
            return np.resize(history[-season:], steps)
        raise ValueError("Choose linear, moving_average or seasonal_naive.")
    validation = predict(train, holdout_size, method)
    mae = float(np.mean(np.abs(actual - validation)))
    rmse = float(np.sqrt(np.mean((actual - validation) ** 2)))
    future = predict(series.to_numpy(dtype=float), periods, method)
    return {"forecast": pd.DataFrame({"Period": np.arange(1, periods + 1), "Forecast": future}),
            "mae": mae, "rmse": rmse, "holdout_rows": holdout_size, "method": method}
