"""No-key, local-first dataset analyst built with deterministic Pandas logic."""
from __future__ import annotations

import pandas as pd


def _numeric(df: pd.DataFrame) -> list[str]:
    return df.select_dtypes(include="number").columns.tolist()


def build_brief(df: pd.DataFrame) -> list[str]:
    rows, cols = df.shape
    missing = int(df.isna().sum().sum())
    duplicates = int(df.duplicated().sum())
    numeric = _numeric(df)
    categorical = df.select_dtypes(include=["object", "category", "bool", "string"]).columns.tolist()
    brief = [
        f"The dataset contains {rows:,} rows and {cols:,} columns.",
        f"{missing:,} cells are missing ({missing / max(df.size, 1) * 100:.1f}% of all cells).",
        f"{duplicates:,} exact duplicate rows were detected.",
        f"{len(numeric)} numeric and {len(categorical)} text/category columns were detected.",
    ]
    if missing:
        worst = df.isna().sum().sort_values(ascending=False)
        top = [f"{c} ({int(n)})" for c, n in worst.items() if n > 0][:3]
        brief.append("Columns with the most missing values: " + ", ".join(top) + ".")
    if duplicates:
        brief.append("Review duplicate rows before removing them; repeated records are not always errors.")
    return brief


def answer_question(df: pd.DataFrame, question: str) -> str:
    q = question.lower().strip()
    numeric = _numeric(df)
    missing = df.isna().sum()
    total_missing = int(missing.sum())

    if any(word in q for word in ("summary", "summar", "overview", "dataset", "complete")):
        return "\n".join(f"- {line}" for line in build_brief(df))

    if any(word in q for word in ("missing", "null", "blank")):
        items = missing[missing > 0].sort_values(ascending=False)
        if items.empty:
            return "No missing values were found in this dataset."
        lines = [f"- **{col}:** {int(count):,} missing ({count / max(len(df), 1) * 100:.1f}% of rows)" for col, count in items.items()]
        return f"Found **{total_missing:,} missing cells** across {len(items)} columns.\n\n" + "\n".join(lines) + "\n\nPrioritize columns with the highest missing percentage and choose a strategy based on what each field means."

    if "duplicate" in q or "repeated row" in q:
        count = int(df.duplicated().sum())
        return f"Found **{count:,} exact duplicate rows** ({count / max(len(df), 1) * 100:.1f}% of records). Review them before deletion; repeated transactions may be valid."

    if any(word in q for word in ("outlier", "unusual", "anomal", "extreme")):
        if not numeric:
            return "No numeric columns were detected, so numeric outlier analysis is unavailable."
        rows = []
        for col in numeric:
            s = pd.to_numeric(df[col], errors="coerce").dropna()
            if len(s) < 4:
                continue
            q1, q3 = s.quantile(.25), s.quantile(.75)
            spread = q3 - q1
            n = int(((s < q1 - 1.5 * spread) | (s > q3 + 1.5 * spread)).sum())
            if n:
                rows.append((col, n, n / len(s) * 100))
        if not rows:
            return "No IQR outliers were detected in numeric columns with enough valid values."
        rows.sort(key=lambda x: x[1], reverse=True)
        return "Potential outliers using the 1.5 × IQR rule:\n\n" + "\n".join(f"- **{c}:** {n:,} values ({p:.1f}%)" for c, n, p in rows[:15]) + "\n\nThese are review flags, not proof of incorrect data."

    if any(word in q for word in ("correlation", "relationship", "related")):
        if len(numeric) < 2:
            return "At least two numeric columns are required for correlation analysis."
        corr = df[numeric].corr(numeric_only=True)
        pairs = []
        for i, left in enumerate(numeric):
            for right in numeric[i + 1:]:
                value = corr.loc[left, right]
                if pd.notna(value):
                    pairs.append((left, right, float(value)))
        pairs.sort(key=lambda x: abs(x[2]), reverse=True)
        if not pairs:
            return "No usable numeric column pairs were found."
        return "Strongest Pearson correlations:\n\n" + "\n".join(f"- **{a} ↔ {b}:** {v:.3f}" for a, b, v in pairs[:10]) + "\n\nCorrelation does not establish causation."

    if any(word in q for word in ("statistic", "average", "mean", "median", "minimum", "maximum", "describe", "numeric")):
        if not numeric:
            return "No numeric columns were detected."
        return "**Numerical summary** (count, mean, standard deviation, minimum, quartiles and maximum):\n\n" + df[numeric].describe().T.round(3).to_markdown()

    if any(word in q for word in ("common", "popular", "top value", "frequency", "category")):
        categorical = df.select_dtypes(include=["object", "category", "bool", "string"]).columns.tolist()
        if not categorical:
            return "No text or category columns were detected."
        match = next((c for c in categorical if c.lower() in q), None)
        col = match or categorical[0]
        counts = df[col].fillna("(Missing)").astype(str).value_counts().head(10)
        result = f"Most common values in **{col}**:\n\n" + "\n".join(f"- {value}: {count:,}" for value, count in counts.items())
        if not match:
            result += "\n\nI selected the first detected category column. Include an exact column name for a targeted result."
        return result

    if any(word in q for word in ("clean", "improve", "recommend", "first", "fix")):
        actions = []
        if total_missing:
            worst = missing.idxmax()
            actions.append(f"Investigate missing values first: **{worst}** has {int(missing[worst]):,} missing cells.")
        duplicates = int(df.duplicated().sum())
        if duplicates:
            actions.append(f"Review {duplicates:,} exact duplicate rows.")
        text_cols = df.select_dtypes(include=["object", "string"]).columns
        whitespace = [c for c in text_cols if df[c].dropna().astype(str).str.strip().ne(df[c].dropna().astype(str)).any()]
        if whitespace:
            actions.append("Trim leading/trailing spaces in: " + ", ".join(whitespace[:8]) + ".")
        constant = [c for c in df.columns if df[c].nunique(dropna=False) <= 1]
        if constant:
            actions.append("Review constant columns: " + ", ".join(map(str, constant[:8])) + ".")
        return "\n".join(f"- {item}" for item in actions) if actions else "No common cleaning issues were detected. Review field meanings and business rules before changing data."

    named = next((c for c in numeric if c.lower() in q), None)
    if named:
        s = pd.to_numeric(df[named], errors="coerce").dropna()
        if s.empty:
            return f"Column **{named}** has no valid numeric values."
        return f"**{named}**\n\n- Valid values: {len(s):,}\n- Mean: {s.mean():,.4g}\n- Median: {s.median():,.4g}\n- Min: {s.min():,.4g}\n- Max: {s.max():,.4g}\n- Standard deviation: {s.std():,.4g}"

    return ("I can answer questions about summaries, missing values, duplicates, numeric statistics, "
            "IQR outliers, correlations, common category values and cleaning priorities. "
            "Try a quick question or include an exact column name.")
