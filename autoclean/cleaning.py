"""Data-cleaning engine.

Design rules
------------
* The input DataFrame is never modified; a new one is returned.
* Every step is optional and recorded in an operation log, so the UI can show
  exactly what happened (nothing destructive is silent).
* Text operations only touch real strings, so numbers inside mixed columns
  are never destroyed.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Callable

import numpy as np
import pandas as pd

from .profiling import (
    MISSING_TOKENS,
    QualityReport,
    build_quality_report,
    infer_role,
    invalid_email_mask,
    is_text_series,
    iqr_bounds,
    outlier_mask,
    parse_dates,
    parse_numeric,
    string_mask,
    suspicious_values,
    token_mask,
)

ProgressFn = Callable[[float, str], None]

NUMERIC_STRATEGIES = ("none", "mean", "median", "mode", "zero", "drop_rows")
CATEGORICAL_STRATEGIES = ("none", "mode", "unknown", "drop_rows")
CASE_MODES = ("none", "title", "lower", "upper")
OUTLIER_ACTIONS = ("report", "cap", "remove")


@dataclass
class CleaningOptions:
    # text
    standardize_missing_tokens: bool = True
    trim_whitespace: bool = True
    case_mode: str = "none"
    case_columns: list[str] | None = None
    normalize_emails: bool = True
    # structure
    drop_empty_rows: bool = True
    drop_empty_columns: bool = False
    # types
    convert_numeric: bool = True
    convert_dates: bool = True
    dayfirst: bool = False
    # validation
    invalid_email_action: str = "report"  # report | set_missing
    outlier_action: str = "report"  # report | cap | remove
    outlier_iqr_factor: float = 1.5
    # duplicates
    remove_duplicates: bool = True
    duplicate_subset: list[str] | None = None
    # missing values
    missing_numeric: str = "none"
    missing_categorical: str = "none"
    unknown_label: str = "Unknown"
    column_strategies: dict[str, str] = field(default_factory=dict)

    @classmethod
    def recommended(cls) -> "CleaningOptions":
        """Sensible, reversible defaults shown pre-selected in the UI."""
        return cls(case_mode="none", missing_numeric="median", missing_categorical="unknown")

    def validate(self) -> None:
        if self.case_mode not in CASE_MODES:
            raise ValueError(f"case_mode must be one of {CASE_MODES}")
        if self.missing_numeric not in NUMERIC_STRATEGIES:
            raise ValueError(f"missing_numeric must be one of {NUMERIC_STRATEGIES}")
        if self.missing_categorical not in CATEGORICAL_STRATEGIES:
            raise ValueError(f"missing_categorical must be one of {CATEGORICAL_STRATEGIES}")
        if self.outlier_action not in OUTLIER_ACTIONS:
            raise ValueError(f"outlier_action must be one of {OUTLIER_ACTIONS}")
        if self.invalid_email_action not in ("report", "set_missing"):
            raise ValueError("invalid_email_action must be 'report' or 'set_missing'")

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class OperationLog:
    key: str
    title: str
    detail: str
    rows_removed: int = 0
    cells_changed: int = 0
    columns: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)

    @property
    def affected(self) -> int:
        return self.rows_removed + self.cells_changed


@dataclass
class CleaningResult:
    original: pd.DataFrame
    cleaned: pd.DataFrame
    operations: list[OperationLog]
    warnings: list[str]
    before: QualityReport
    after: QualityReport
    removed_rows: pd.DataFrame

    @property
    def rows_removed(self) -> int:
        return len(self.original) - len(self.cleaned)

    @property
    def total_changes(self) -> int:
        return sum(op.affected for op in self.operations)

    def summary(self) -> dict:
        return {
            "rows_before": len(self.original),
            "rows_after": len(self.cleaned),
            "rows_removed": self.rows_removed,
            "duplicates_removed": sum(o.rows_removed for o in self.operations if o.key == "duplicates"),
            "missing_before": self.before.total_missing,
            "missing_after": self.after.total_missing,
            "invalid_before": self.before.invalid_cells,
            "invalid_after": self.after.invalid_cells,
            "score_before": self.before.score,
            "score_after": self.after.score,
            "operations": len(self.operations),
        }


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _apply_str(s: pd.Series, fn: Callable[[pd.Series], pd.Series]) -> pd.Series:
    """Apply a vectorised .str transformation to the string cells only."""
    if isinstance(s.dtype, pd.StringDtype):
        return fn(s)
    mask = string_mask(s)
    if not mask.any():
        return s
    out = s.copy()
    out.loc[mask] = fn(s.loc[mask].astype(str)).astype(object)
    return out


def _count_changed(before: pd.Series, after: pd.Series) -> int:
    both_na = before.isna() & after.isna()
    return int(((before != after) & ~both_na).sum())


def _mode(s: pd.Series):
    m = s.dropna().mode()
    return m.iloc[0] if not m.empty else None


def _examples(values, limit: int = 5) -> list[str]:
    out, seen = [], set()
    for v in values:
        t = str(v)
        if t not in seen:
            seen.add(t)
            out.append(t)
        if len(out) >= limit:
            break
    return out


# --------------------------------------------------------------------------
# Main entry point
# --------------------------------------------------------------------------
def clean_dataframe(
    df: pd.DataFrame,
    options: CleaningOptions | None = None,
    progress: ProgressFn | None = None,
) -> CleaningResult:
    """Clean *df* according to *options*. Returns a CleaningResult; *df* is untouched."""
    opts = options or CleaningOptions()
    opts.validate()
    if df is None or df.shape[1] == 0:
        raise ValueError("Cannot clean an empty dataset.")

    original = df.copy()
    work = df.copy()
    ops: list[OperationLog] = []
    warns: list[str] = []
    removed_frames: list[pd.DataFrame] = []

    def tick(frac: float, text: str):
        if progress:
            progress(frac, text)

    before = build_quality_report(original, opts.dayfirst)

    # 1 ---- hidden-missing tokens -> real missing
    tick(0.05, "Standardizing missing-value placeholders...")
    if opts.standardize_missing_tokens:
        total, cols = 0, []
        for col in work.columns:
            s = work[col]
            if not is_text_series(s):
                continue
            m = token_mask(s) & s.notna()
            # genuine NaN already counted as missing; only convert placeholders
            n = int(m.sum())
            if n:
                work[col] = s.mask(m, np.nan) if isinstance(s.dtype, pd.StringDtype) else s.where(~m, np.nan)
                total += n
                cols.append(col)
        if total:
            ops.append(OperationLog("missing_tokens", "Standardized missing placeholders",
                                    f"Converted {total:,} placeholder value(s) such as 'N/A' or blank text to real missing values.",
                                    cells_changed=total, columns=cols))

    # 2 ---- whitespace
    tick(0.12, "Trimming extra spaces...")
    if opts.trim_whitespace:
        total, cols, ex = 0, [], []
        for col in work.columns:
            s = work[col]
            if not is_text_series(s):
                continue
            new = _apply_str(s, lambda x: x.str.replace(r"\s+", " ", regex=True).str.strip())
            n = _count_changed(s, new)
            if n:
                changed = (s != new) & ~(s.isna() & new.isna())
                ex += _examples(s[changed].astype(str).map(repr).head(3))
                work[col] = new
                total += n
                cols.append(col)
        if total:
            ops.append(OperationLog("whitespace", "Removed extra spaces",
                                    f"Trimmed leading/trailing and repeated spaces in {total:,} cell(s).",
                                    cells_changed=total, columns=cols, examples=ex[:5]))

    # 3 ---- empty rows / columns
    tick(0.2, "Removing empty rows...")
    if opts.drop_empty_rows:
        empty = work.isna().all(axis=1)
        n = int(empty.sum())
        if n:
            removed_frames.append(original.loc[empty.index[empty]])
            work = work.loc[~empty]
            ops.append(OperationLog("empty_rows", "Removed empty rows", f"Dropped {n:,} completely empty row(s).", rows_removed=n))
    if opts.drop_empty_columns:
        empty_cols = [c for c in work.columns if work[c].isna().all()]
        if empty_cols:
            work = work.drop(columns=empty_cols)
            ops.append(OperationLog("empty_columns", "Removed empty columns",
                                    f"Dropped {len(empty_cols)} column(s) with no data.", columns=empty_cols))

    roles = {c: infer_role(work[c], c, opts.dayfirst) for c in work.columns}

    # 4 ---- text case
    tick(0.3, "Standardizing text...")
    if opts.case_mode != "none":
        fn = {"title": lambda x: x.str.title(), "lower": lambda x: x.str.lower(), "upper": lambda x: x.str.upper()}[opts.case_mode]
        targets = opts.case_columns if opts.case_columns is not None else [
            c for c, r in roles.items() if r in ("categorical", "text")
        ]
        total, cols = 0, []
        for col in targets:
            if col not in work.columns or not is_text_series(work[col]):
                continue
            s = work[col]
            new = _apply_str(s, fn)
            n = _count_changed(s, new)
            if n:
                work[col] = new
                total += n
                cols.append(col)
        if total:
            ops.append(OperationLog("case", f"Standardized capitalization ({opts.case_mode})",
                                    f"Changed capitalization in {total:,} cell(s).", cells_changed=total, columns=cols))

    # 5 ---- emails
    if opts.normalize_emails or opts.invalid_email_action == "set_missing":
        email_cols = [c for c, r in roles.items() if r == "email" and c in work.columns]
        total_norm, total_invalid, cols = 0, 0, []
        for col in email_cols:
            s = work[col]
            if opts.normalize_emails:
                new = _apply_str(s, lambda x: x.str.strip().str.lower())
                n = _count_changed(s, new)
                if n:
                    work[col] = new
                    total_norm += n
            bad = invalid_email_mask(work[col])
            nb = int(bad.sum())
            if nb:
                total_invalid += nb
                cols.append(col)
                if opts.invalid_email_action == "set_missing":
                    work[col] = work[col].mask(bad, np.nan) if isinstance(work[col].dtype, pd.StringDtype) else work[col].where(~bad, np.nan)
        if total_norm:
            ops.append(OperationLog("emails", "Normalized email addresses",
                                    f"Lower-cased and trimmed {total_norm:,} email value(s).", cells_changed=total_norm, columns=email_cols))
        if total_invalid:
            if opts.invalid_email_action == "set_missing":
                ops.append(OperationLog("invalid_emails", "Cleared invalid emails",
                                        f"Set {total_invalid:,} invalid email(s) to missing.", cells_changed=total_invalid, columns=cols))
            else:
                warns.append(f"{total_invalid:,} invalid email address(es) were found in {cols} and left unchanged.")

    # 6 ---- numeric conversion
    tick(0.45, "Correcting data types...")
    if opts.convert_numeric:
        for col in [c for c, r in roles.items() if r == "numeric_text" and c in work.columns]:
            s = work[col]
            parsed = parse_numeric(s)
            present = s.notna()
            invalid = present & parsed.isna()
            n_invalid = int(invalid.sum())
            changed_cells = int(present.sum())
            if not parsed.dropna().empty and (parsed.dropna() % 1 == 0).all() and not parsed.isna().any():
                parsed = parsed.astype("int64")
            work[col] = parsed
            detail = f"Converted '{col}' from text to numbers."
            ex = []
            if n_invalid:
                ex = _examples(s[invalid].head(10))
                detail += f" {n_invalid:,} value(s) could not be read as numbers and were set to missing."
                warns.append(f"'{col}': {n_invalid:,} non-numeric value(s) set to missing (e.g. {', '.join(ex)}).")
            ops.append(OperationLog("numeric", f"Converted '{col}' to numeric", detail,
                                    cells_changed=changed_cells, columns=[col], examples=ex))

    # 7 ---- date conversion
    if opts.convert_dates:
        for col in [c for c, r in roles.items() if r == "datetime_text" and c in work.columns]:
            s = work[col]
            parsed = parse_dates(s, opts.dayfirst)
            present = s.notna()
            invalid = present & parsed.isna()
            n_invalid = int(invalid.sum())
            work[col] = parsed
            detail = f"Converted '{col}' to dates."
            ex = []
            if n_invalid:
                ex = _examples(s[invalid].head(10))
                detail += f" {n_invalid:,} unreadable date(s) were set to missing."
                warns.append(f"'{col}': {n_invalid:,} invalid date(s) set to missing (e.g. {', '.join(ex)}).")
            ops.append(OperationLog("dates", f"Converted '{col}' to dates", detail,
                                    cells_changed=int(present.sum()), columns=[col], examples=ex))
        if any(o.key == "dates" for o in ops):
            warns.append("Ambiguous dates like 03/04/2024 are read as "
                         + ("day-first (DD/MM)." if opts.dayfirst else "month-first (MM/DD). Change this in Settings if your data is DD/MM."))

    # 8 ---- duplicates (after normalisation so near-duplicates are caught)
    tick(0.6, "Removing duplicates...")
    if opts.remove_duplicates:
        subset = [c for c in (opts.duplicate_subset or []) if c in work.columns] or None
        try:
            dup = work.duplicated(subset=subset, keep="first")
        except TypeError:
            dup = work.astype(str).duplicated(subset=subset, keep="first")
        n = int(dup.sum())
        if n:
            removed_frames.append(original.loc[dup.index[dup]])
            work = work.loc[~dup]
            scope = f"based on {subset}" if subset else "across all columns"
            ops.append(OperationLog("duplicates", "Removed duplicate rows",
                                    f"Removed {n:,} duplicate row(s) {scope}, keeping the first occurrence.", rows_removed=n))

    # 9 ---- outliers
    tick(0.72, "Checking outliers...")
    roles = {c: infer_role(work[c], c, opts.dayfirst) for c in work.columns}
    outlier_total, outlier_cols = 0, {}
    for col in [c for c, r in roles.items() if r == "numeric"]:
        mask = outlier_mask(work[col], opts.outlier_iqr_factor)
        n = int(mask.sum())
        if n:
            outlier_cols[col] = n
    if outlier_cols:
        outlier_total = sum(outlier_cols.values())
        if opts.outlier_action == "report":
            warns.append(f"{outlier_total:,} outlier(s) detected in {list(outlier_cols)} (not changed).")
        elif opts.outlier_action == "cap":
            for col in outlier_cols:
                lo, hi = iqr_bounds(work[col], opts.outlier_iqr_factor)
                work[col] = work[col].clip(lower=lo, upper=hi)
            ops.append(OperationLog("outliers", "Capped outliers",
                                    f"Limited {outlier_total:,} extreme value(s) to the {opts.outlier_iqr_factor}×IQR range.",
                                    cells_changed=outlier_total, columns=list(outlier_cols)))
        elif opts.outlier_action == "remove":
            drop = pd.Series(False, index=work.index)
            for col in outlier_cols:
                drop |= outlier_mask(work[col], opts.outlier_iqr_factor)
            n = int(drop.sum())
            removed_frames.append(original.loc[drop.index[drop]])
            work = work.loc[~drop]
            ops.append(OperationLog("outliers", "Removed outlier rows",
                                    f"Dropped {n:,} row(s) containing extreme values.", rows_removed=n, columns=list(outlier_cols)))

    for s_ in suspicious_values(work):
        warns.append(s_["message"] + " (not changed - please review).")

    # 10 --- missing values
    tick(0.85, "Handling missing values...")
    roles = {c: infer_role(work[c], c, opts.dayfirst) for c in work.columns}
    filled_cells, filled_cols, drop_mask = 0, [], pd.Series(False, index=work.index)
    notes: list[str] = []
    for col in work.columns:
        s = work[col]
        n_missing = int(s.isna().sum())
        if not n_missing:
            continue
        role = roles[col]
        if role in ("id", "email", "datetime", "empty") and col not in opts.column_strategies:
            continue
        is_num = role == "numeric"
        strategy = opts.column_strategies.get(col, opts.missing_numeric if is_num else opts.missing_categorical)
        if strategy == "none":
            continue
        if strategy == "drop_rows":
            drop_mask |= s.isna()
            continue
        value = None
        if is_num or pd.api.types.is_numeric_dtype(s):
            x = pd.to_numeric(s, errors="coerce")
            if x.dropna().empty:
                warns.append(f"'{col}' has no values to compute a '{strategy}' fill from; left unchanged.")
                continue
            value = {"mean": x.mean(), "median": x.median(), "mode": _mode(x), "zero": 0.0}.get(strategy)
            if strategy == "unknown":
                value = None
        else:
            value = opts.unknown_label if strategy == "unknown" else (_mode(s) if strategy == "mode" else None)
        if value is None:
            warns.append(f"Strategy '{strategy}' is not valid for column '{col}'; left unchanged.")
            continue
        if pd.api.types.is_integer_dtype(s) and not float(value).is_integer():
            work[col] = s.astype("float64")
        elif pd.api.types.is_float_dtype(s) or pd.api.types.is_integer_dtype(s):
            pass
        work[col] = work[col].fillna(value)
        filled_cells += n_missing
        filled_cols.append(f"{col} → {strategy}")
        notes.append(f"'{col}': {n_missing:,} filled using {strategy} ({value if not isinstance(value, float) else round(value, 4)})")
    if drop_mask.any():
        n = int(drop_mask.sum())
        removed_frames.append(original.loc[drop_mask.index[drop_mask]])
        work = work.loc[~drop_mask]
        ops.append(OperationLog("drop_missing", "Removed rows with missing values",
                                f"Dropped {n:,} row(s) that had missing values in selected columns.", rows_removed=n))
    if filled_cells:
        ops.append(OperationLog("fill_missing", "Filled missing values",
                                f"Filled {filled_cells:,} missing cell(s) across {len(filled_cols)} column(s).",
                                cells_changed=filled_cells, columns=[c.split(" → ")[0] for c in filled_cols], examples=notes[:5]))

    # 11 --- case-only re-dedupe is not needed; finalise
    tick(0.95, "Calculating results...")
    work = work.reset_index(drop=True)
    after = build_quality_report(work, opts.dayfirst)
    if removed_frames:
        removed = pd.concat(removed_frames)
        removed = removed.loc[~removed.index.duplicated(keep="first")].sort_index()
    else:
        removed = original.iloc[0:0]
    tick(1.0, "Done")

    return CleaningResult(original=original, cleaned=work, operations=ops, warnings=warns,
                          before=before, after=after, removed_rows=removed.head(5000))


def default_changes_preview(result: CleaningResult, n: int = 50) -> pd.DataFrame:
    """Side-by-side sample of cells that changed (aligned rows only)."""
    o, c = result.original, result.cleaned
    if len(o) != len(c) or list(o.columns) != list(c.columns):
        return pd.DataFrame()
    rows = []
    for col in o.columns:
        a, b = o[col].reset_index(drop=True), c[col].reset_index(drop=True)
        diff = (a.astype(str) != b.astype(str)) & ~(a.isna() & b.isna())
        for i in np.flatnonzero(diff.to_numpy())[:n]:
            rows.append({"Row": int(i) + 2, "Column": col, "Before": a.iloc[i], "After": b.iloc[i]})
        if len(rows) >= n * 3:
            break
    return pd.DataFrame(rows).head(n)
