"""Dataset profiling: column roles, quality metrics, validation and outliers.

Pure pandas/numpy, no UI code. Used by the cleaning engine, the dashboard
and the AI insights engine so every part of the app agrees on the numbers.
"""
from __future__ import annotations

import re
import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MISSING_TOKENS = frozenset({"", "n/a", "na", "nan", "null", "none", "nil", "-", "--", "?", "#n/a"})
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_NUM_STRIP = re.compile(r"[,\s$€£₹]")

DATE_NAME_HINTS = ("date", "time", "dob", "timestamp", "created", "updated", "joined", "signup")
IDENTIFIER_NAME_HINTS = ("phone", "mobile", "zip", "postal", "pincode", "pin_code", "code", "ssn")
NON_NEGATIVE_HINTS = (
    "age", "price", "salary", "income", "quantity", "qty", "count",
    "amount", "cost", "revenue", "weight", "height", "distance",
)

# Score weights (explained to the user on the Insights page).
SCORE_WEIGHTS = {"completeness": 0.35, "uniqueness": 0.25, "validity": 0.25, "consistency": 0.15}


# --------------------------------------------------------------------------
# Low-level helpers
# --------------------------------------------------------------------------
def is_text_series(s: pd.Series) -> bool:
    return s.dtype == object or isinstance(s.dtype, pd.StringDtype)


def _is_str(v) -> bool:
    return isinstance(v, str)


def is_missing_token(v) -> bool:
    return isinstance(v, str) and v.strip().lower() in MISSING_TOKENS


def string_mask(s: pd.Series) -> pd.Series:
    """True where the cell holds a real string (not NaN, not a number)."""
    if isinstance(s.dtype, pd.StringDtype):
        return s.notna()
    return s.map(_is_str).astype(bool)


def token_mask(s: pd.Series) -> pd.Series:
    """True where a text cell is a hidden-missing token such as 'N/A' or ''."""
    if not is_text_series(s):
        return pd.Series(False, index=s.index)
    return s.map(is_missing_token).astype(bool)


def parse_numeric(s: pd.Series) -> pd.Series:
    """Parse numbers out of text (handles 1,234 / $12 / spaces); failures -> NaN."""

    def _f(v):
        if isinstance(v, str):
            v = _NUM_STRIP.sub("", v)
            if v.lower() in MISSING_TOKENS:
                return np.nan
        return v

    return pd.to_numeric(s.map(_f), errors="coerce")


def parse_dates(s: pd.Series, dayfirst: bool = False) -> pd.Series:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return pd.to_datetime(s, errors="coerce", format="mixed", dayfirst=dayfirst)


def safe_nunique(s: pd.Series) -> int:
    try:
        return int(s.nunique(dropna=True))
    except TypeError:  # unhashable cells such as lists / dicts
        return int(s.dropna().astype(str).nunique())


def _has_unhashable(s: pd.Series) -> bool:
    return s.dtype == object and bool(s.dropna().head(200).map(lambda v: isinstance(v, (list, dict, set))).any())


def _name_has(name: str, hints) -> bool:
    n = str(name).lower()
    return any(h in n for h in hints)


def _has_leading_zero_ids(values: pd.Series) -> bool:
    """e.g. '007', '0123' -> identifiers that must not become numbers."""
    strs = values[values.map(_is_str)].astype(str).str.strip()
    if strs.empty:
        return False
    return bool(strs.str.match(r"^0\d+$").any())


# --------------------------------------------------------------------------
# Column role inference
# --------------------------------------------------------------------------
def infer_role(s: pd.Series, name: str = "", dayfirst: bool = False) -> str:
    """Return one of: empty, boolean, datetime, numeric, id, numeric_text,
    datetime_text, email, categorical, text."""
    name = str(name or s.name or "")
    nn = s.dropna()
    if is_text_series(s) and not nn.empty:
        nn = nn[~token_mask(nn)]
    if nn.empty:
        return "empty"

    if _has_unhashable(nn):
        return "text"
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"

    n_unique = safe_nunique(nn)
    if pd.api.types.is_numeric_dtype(s):
        lname = name.lower()
        looks_id = lname == "id" or lname.endswith("_id") or lname.endswith(" id") or lname.endswith("id")
        if looks_id and n_unique == len(nn):
            return "id"
        return "numeric"

    # ---- text / object columns ----
    sample = nn.head(2000)
    str_sample = sample[sample.map(_is_str)]

    if not str_sample.empty:
        if (str_sample.str.contains("@", regex=False).mean() >= 0.5) or _name_has(name, ("email", "e-mail")):
            return "email"

    if not _name_has(name, IDENTIFIER_NAME_HINTS) and not _has_leading_zero_ids(sample):
        num_ratio = parse_numeric(sample).notna().mean()
        if num_ratio >= 0.8:
            return "numeric_text"

    date_ratio = parse_dates(sample, dayfirst).notna().mean() if not str_sample.empty else 0.0
    hinted = _name_has(name, DATE_NAME_HINTS)
    if (hinted and date_ratio >= 0.7) or date_ratio >= 0.95:
        # numeric-looking strings are not dates
        if parse_numeric(sample).notna().mean() < 0.5:
            return "datetime_text"

    if n_unique <= 50 or n_unique / max(len(nn), 1) <= 0.5:
        return "categorical"
    return "text"


# --------------------------------------------------------------------------
# Validation helpers
# --------------------------------------------------------------------------
def invalid_email_mask(s: pd.Series) -> pd.Series:
    """True for non-empty values that are not valid email addresses."""
    mask = string_mask(s) & ~token_mask(s)
    out = pd.Series(False, index=s.index)
    if mask.any():
        vals = s[mask].astype(str).str.strip()
        out.loc[mask] = ~vals.map(lambda v: bool(EMAIL_RE.match(v)))
    return out


def iqr_bounds(s: pd.Series, factor: float = 1.5) -> tuple[float, float] | None:
    x = pd.to_numeric(s, errors="coerce").dropna()
    if len(x) < 8:
        return None
    q1, q3 = x.quantile(0.25), x.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return None
    return float(q1 - factor * iqr), float(q3 + factor * iqr)


def outlier_mask(s: pd.Series, factor: float = 1.5) -> pd.Series:
    b = iqr_bounds(s, factor)
    x = pd.to_numeric(s, errors="coerce")
    if b is None:
        return pd.Series(False, index=s.index)
    return ((x < b[0]) | (x > b[1])).fillna(False)


def suspicious_values(df: pd.DataFrame) -> list[dict]:
    """Rule-based warnings, e.g. negative ages or ages above 120."""
    found: list[dict] = []
    for col in df.columns:
        s = df[col]
        if _name_has(col, NON_NEGATIVE_HINTS):
            x = parse_numeric(s) if is_text_series(s) else (
                pd.to_numeric(s, errors="coerce") if pd.api.types.is_numeric_dtype(s) else None
            )
            if x is not None:
                neg = int((x < 0).sum())
                if neg:
                    found.append({"column": col, "count": neg, "message": f"{neg} negative value(s) in '{col}', which should not be negative."})
                if str(col).lower() == "age":
                    big = int((x > 120).sum())
                    if big:
                        found.append({"column": col, "count": big, "message": f"{big} value(s) in '{col}' above 120, which is unrealistic."})
    return found


def _inconsistent_cells(s: pd.Series) -> int:
    """Cells that differ from their group's dominant spelling only by case/spacing."""
    if not is_text_series(s):
        return 0
    t = s[string_mask(s) & ~token_mask(s)]
    if t.empty:
        return 0
    t = t.astype(str)
    if t.nunique() / len(t) > 0.5:
        return 0  # free text / identifiers, not a category
    norm = t.str.strip().str.replace(r"\s+", " ", regex=True).str.lower()
    counts = pd.DataFrame({"norm": norm, "raw": t}).groupby(["norm", "raw"]).size()
    total = counts.groupby(level=0).sum()
    top = counts.groupby(level=0).max()
    return int((total - top).sum())


# --------------------------------------------------------------------------
# Quality report
# --------------------------------------------------------------------------
@dataclass
class QualityReport:
    rows: int
    columns: int
    cells: int
    missing_cells: int
    hidden_missing_cells: int
    duplicate_rows: int
    invalid_cells: int
    inconsistent_cells: int
    completeness: float
    uniqueness: float
    validity: float
    consistency: float
    score: float
    column_table: pd.DataFrame
    roles: dict[str, str] = field(default_factory=dict)
    issues: list[dict] = field(default_factory=list)
    outliers: dict[str, dict] = field(default_factory=dict)
    suspicious: list[dict] = field(default_factory=list)
    invalid_by_column: dict[str, int] = field(default_factory=dict)

    @property
    def total_missing(self) -> int:
        return self.missing_cells + self.hidden_missing_cells

    def score_breakdown(self) -> list[dict]:
        return [
            {"component": k.title(), "weight": w, "value": round(getattr(self, k), 1),
             "contribution": round(getattr(self, k) * w, 1)}
            for k, w in SCORE_WEIGHTS.items()
        ]


def build_quality_report(df: pd.DataFrame, dayfirst: bool = False) -> QualityReport:
    rows, cols = df.shape
    cells = int(df.size)
    missing = int(df.isna().sum().sum())

    roles: dict[str, str] = {}
    hidden_missing = 0
    invalid_by_col: dict[str, int] = {}
    inconsistent = 0
    outliers: dict[str, dict] = {}
    col_rows = []
    checked_non_null = 0

    for col in df.columns:
        s = df[col]
        role = infer_role(s, col, dayfirst)
        roles[col] = role

        tok = int(token_mask(s).sum()) if is_text_series(s) else 0
        hidden_missing += tok
        n_missing = int(s.isna().sum())
        issues_here: list[str] = []
        invalid = 0

        if tok:
            issues_here.append(f"{tok} hidden-missing token(s)")

        if role == "numeric_text":
            parsed = parse_numeric(s)
            present = string_mask(s) & ~token_mask(s)
            bad = int((present & parsed.isna()).sum())
            invalid += bad
            checked_non_null += int(present.sum()) + int((s.notna() & ~string_mask(s)).sum())
            issues_here.append("stored as text")
            if bad:
                issues_here.append(f"{bad} non-numeric value(s)")
        elif role == "datetime_text":
            parsed = parse_dates(s, dayfirst)
            present = string_mask(s) & ~token_mask(s)
            bad = int((present & parsed.isna()).sum())
            invalid += bad
            checked_non_null += int(present.sum())
            issues_here.append("dates stored as text")
            if bad:
                issues_here.append(f"{bad} invalid date(s)")
        elif role == "email":
            bad = int(invalid_email_mask(s).sum())
            invalid += bad
            checked_non_null += int((string_mask(s) & ~token_mask(s)).sum())
            if bad:
                issues_here.append(f"{bad} invalid email(s)")

        if invalid:
            invalid_by_col[col] = invalid

        inc = _inconsistent_cells(s) if role in ("categorical", "text") else 0
        inconsistent += inc
        if inc:
            issues_here.append(f"{inc} inconsistent spelling/case cell(s)")

        if role in ("numeric", "numeric_text"):
            x = pd.to_numeric(s, errors="coerce") if role == "numeric" else parse_numeric(s)
            b = iqr_bounds(x)
            if b is not None:
                n_out = int(((x < b[0]) | (x > b[1])).sum())
                if n_out:
                    outliers[col] = {"count": n_out, "lower": b[0], "upper": b[1]}
                    issues_here.append(f"{n_out} outlier(s)")

        col_rows.append({
            "Column": col,
            "Detected Type": role.replace("_", " "),
            "Stored As": str(s.dtype),
            "Missing": n_missing + tok,
            "Missing %": round((n_missing + tok) / rows * 100, 2) if rows else 0.0,
            "Unique": safe_nunique(s),
            "Issues": "; ".join(issues_here) if issues_here else "OK",
        })

    sus = suspicious_values(df)
    sus_cells = sum(x["count"] for x in sus)
    invalid_total = sum(invalid_by_col.values()) + sus_cells
    checked_non_null += sum(
        int(df[x["column"]].notna().sum()) for x in sus if x["column"] not in invalid_by_col
    )
    # duplicates are counted over the original values
    try:
        dup = int(df.duplicated().sum())
    except TypeError:  # unhashable cells (lists/dicts)
        dup = int(df.astype(str).duplicated().sum())

    effective_missing = missing + hidden_missing
    completeness = 100.0 * (1 - effective_missing / cells) if cells else 100.0
    uniqueness = 100.0 * (1 - dup / rows) if rows else 100.0
    validity = 100.0 * (1 - invalid_total / checked_non_null) if checked_non_null else 100.0
    text_cells = sum(int(string_mask(df[c]).sum()) for c in df.columns if is_text_series(df[c]))
    consistency = 100.0 * (1 - (inconsistent / text_cells)) if text_cells else 100.0

    clamp = lambda v: float(min(100.0, max(0.0, v)))  # noqa: E731
    completeness, uniqueness, validity, consistency = map(clamp, (completeness, uniqueness, validity, consistency))
    score = sum(w * v for w, v in zip(
        SCORE_WEIGHTS.values(), (completeness, uniqueness, validity, consistency)
    ))

    report = QualityReport(
        rows=rows, columns=cols, cells=cells, missing_cells=missing,
        hidden_missing_cells=hidden_missing, duplicate_rows=dup,
        invalid_cells=invalid_total, inconsistent_cells=inconsistent,
        completeness=completeness, uniqueness=uniqueness, validity=validity,
        consistency=consistency, score=round(score, 1),
        column_table=pd.DataFrame(col_rows), roles=roles, outliers=outliers,
        suspicious=sus, invalid_by_column=invalid_by_col,
    )
    report.issues = _build_issues(report)
    return report


def _build_issues(r: QualityReport) -> list[dict]:
    issues: list[dict] = []

    def add(sev, title, detail, fix):
        issues.append({"severity": sev, "title": title, "detail": detail, "fix": fix})

    if r.duplicate_rows:
        pct = r.duplicate_rows / r.rows * 100
        add("high" if pct >= 5 else "medium", "Duplicate rows",
            f"{r.duplicate_rows:,} duplicate row(s) ({pct:.1f}% of records).", "remove_duplicates")
    if r.hidden_missing_cells:
        add("medium", "Hidden missing values",
            f"{r.hidden_missing_cells:,} cell(s) contain placeholders like 'N/A' or blanks.",
            "standardize_missing_tokens")
    if r.missing_cells:
        worst = r.column_table.sort_values("Missing %", ascending=False).iloc[0]
        pct_total = r.missing_cells / r.cells * 100
        add("high" if pct_total >= 10 else "medium", "Missing values",
            f"{r.missing_cells:,} empty cell(s) ({pct_total:.1f}% of all cells). "
            f"Most affected column: '{worst['Column']}' ({worst['Missing %']}%).", "fill_missing")
    text_num = [c for c, role in r.roles.items() if role == "numeric_text"]
    if text_num:
        add("medium", "Numbers stored as text", f"Columns {_fmt(text_num)} hold numbers as text.", "convert_numeric")
    text_dates = [c for c, role in r.roles.items() if role == "datetime_text"]
    if text_dates:
        add("medium", "Dates stored as text", f"Columns {_fmt(text_dates)} hold dates as text.", "convert_dates")
    for col, n in r.invalid_by_column.items():
        role = r.roles.get(col, "")
        label = {"email": "Invalid emails", "datetime_text": "Invalid dates", "numeric_text": "Non-numeric values in numeric column"}.get(role, "Invalid values")
        add("medium", label, f"{n:,} invalid value(s) in '{col}'.", "validate")
    for s in r.suspicious:
        add("medium", "Suspicious values", s["message"], "review")
    if r.inconsistent_cells:
        add("low", "Inconsistent text", f"{r.inconsistent_cells:,} cell(s) differ only by capitalization or spacing.", "standardize_text")
    for col, o in r.outliers.items():
        add("low", "Outliers", f"{o['count']:,} outlier(s) in '{col}' outside [{o['lower']:.4g}, {o['upper']:.4g}].", "outliers")
    order = {"high": 0, "medium": 1, "low": 2}
    issues.sort(key=lambda i: order[i["severity"]])
    return issues


def _fmt(cols: list[str], limit: int = 4) -> str:
    shown = ", ".join(f"'{c}'" for c in cols[:limit])
    return shown + (f" and {len(cols) - limit} more" if len(cols) > limit else "")
