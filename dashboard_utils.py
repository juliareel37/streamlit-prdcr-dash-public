from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

INDICATOR_COLS = ["bind_ind", "quote_lost_ind", "decl_ind", "quote_ind", "loss_ind"]
STATUS_LABELS = ["Bound", "Quote Lost", "Declined", "Quoted", "Lost"]
QUOTE_LIKE_COL = "quote_like"



def _coerce_indicator(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return series.fillna(0).astype(int)
    normalized = series.astype(str).str.strip().str.lower()
    return normalized.isin(["1", "y", "yes", "true", "t"]).astype(int)



def prepare_data(df: pd.DataFrame) -> pd.DataFrame:
    # Drop any unnamed index-like columns
    df = df.loc[:, ~df.columns.str.contains(r"^Unnamed", regex=True)]

    # Normalize column names
    df.columns = (
        df.columns.str.strip()
        .str.lower()
        .str.replace(r"\s+", "_", regex=True)
    )

    # Full Name (if first/last present)
    if "producer_first_name" in df.columns and "producer_last_name" in df.columns:
        df["producer_name_full"] = (
            df["producer_first_name"].astype(str).str.strip()
            + " "
            + df["producer_last_name"].astype(str).str.strip()
        )

    # Normalize text columns
    for col in ["status", "producer", "producer_email", "producer_name_full", "credited_branch"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    # Normalize status text
    if "status" in df.columns:
        df["status"] = (
            df["status"].astype(str).str.strip().str.lower()
            .str.replace(r"[-_/]+", " ", regex=True)
        )

    # Dates
    if "effective_date" in df.columns:
        df["effective_date"] = pd.to_datetime(df["effective_date"], errors="coerce")
        df["effective_year"] = df["effective_date"].dt.year

    if "accounting_year" in df.columns:
        df["accounting_year"] = pd.to_numeric(df["accounting_year"], errors="coerce")

    # Indicators (fallback to status if missing)
    status_col = df["status"] if "status" in df.columns else pd.Series([""] * len(df))

    def ensure_indicator(col_name: str, status_values: set[str]) -> None:
        if col_name in df.columns:
            df[col_name] = _coerce_indicator(df[col_name])
        else:
            df[col_name] = status_col.isin(status_values).astype(int)

    ensure_indicator("bind_ind", {"bound"})
    ensure_indicator("quote_lost_ind", {"quoted lost"})
    ensure_indicator("decl_ind", {"declined"})
    ensure_indicator("quote_ind", {"quoted"})
    ensure_indicator("loss_ind", {"lost"})

    # Status label (for charts)
    df["status_label"] = np.select(
        [
            df["bind_ind"] == 1,
            df["quote_lost_ind"] == 1,
            df["decl_ind"] == 1,
            df["quote_ind"] == 1,
            df["loss_ind"] == 1,
        ],
        STATUS_LABELS,
        default=status_col.str.title() if "status" in df.columns else "Unknown",
    )

    # Quote-like denominator for bind rate
    df[QUOTE_LIKE_COL] = (
        df["bind_ind"]
        + df["quote_lost_ind"]
        + df["decl_ind"]
        + df["quote_ind"]
    )

    return df


def load_data() -> pd.DataFrame:
    path = Path(__file__).parent / "data.xlsx"
    df = pd.read_excel(path)
    return prepare_data(df)



def year_candidates(df: pd.DataFrame) -> list[str]:
    return [c for c in ["accounting_year", "effective_year"] if c in df.columns]



def safe_rate(numer: float, denom: float) -> float:
    if denom == 0 or pd.isna(denom):
        return 0.0
    return float(numer) / float(denom)



def build_yearly_rates(
    frame: pd.DataFrame, year_col: str, full_years: list[int] | None = None
) -> pd.DataFrame:
    grouped = (
        frame.groupby(year_col, dropna=False)
        .agg(binds=("bind_ind", "sum"), quote_like=(QUOTE_LIKE_COL, "sum"))
        .reset_index()
        .sort_values(year_col)
    )
    if full_years:
        full = pd.DataFrame({year_col: full_years})
        grouped = full.merge(grouped, on=year_col, how="left").fillna(0)
    grouped["bind_rate"] = grouped.apply(
        lambda r: safe_rate(r["binds"], r["quote_like"]), axis=1
    )
    return grouped


def full_years_from_range(year_range: tuple[int, int]) -> list[int]:
    start, end = int(year_range[0]), int(year_range[1])
    return list(range(start, end + 1))


def complete_year_grid(
    frame: pd.DataFrame,
    year_col: str,
    value_col: str,
    full_years: list[int],
    group_cols: list[str] | None = None,
    group_values: dict[str, list[str]] | None = None,
) -> pd.DataFrame:
    group_cols = group_cols or []
    group_values = group_values or {}

    levels = [full_years]
    for col in group_cols:
        if col in group_values:
            values = group_values[col]
        else:
            values = sorted(frame[col].dropna().unique().tolist())
        levels.append(values)

    grid = (
        pd.MultiIndex.from_product([full_years] + levels[1:], names=[year_col] + group_cols)
        .to_frame(index=False)
    )
    merged = grid.merge(frame, on=[year_col] + group_cols, how="left")
    merged[value_col] = merged[value_col].fillna(0)
    return merged



def top_values(frame: pd.DataFrame, group_col: str, metric_col: str, top_n: int) -> list[str]:
    if group_col not in frame.columns:
        return []
    top = (
        frame.groupby(group_col, dropna=False)[metric_col]
        .sum()
        .sort_values(ascending=False)
        .head(top_n)
        .index
    )
    return list(top)



def summary_by_group(frame: pd.DataFrame, year_col: str, group_col: str) -> pd.DataFrame:
    summary = (
        frame.groupby([year_col, group_col], dropna=False)
        .agg(
            binds=("bind_ind", "sum"),
            quote_like=(QUOTE_LIKE_COL, "sum"),
            quote_lost=("quote_lost_ind", "sum"),
            declines=("decl_ind", "sum"),
            submissions=("status_label", "size"),
        )
        .reset_index()
    )
    summary["bind_rate"] = summary.apply(
        lambda r: safe_rate(r["binds"], r["quote_like"]), axis=1
    )
    return summary



def add_yoy(summary: pd.DataFrame, frame: pd.DataFrame, group_col: str, year_col: str) -> pd.DataFrame:
    if frame.empty:
        return summary
    last_year = int(frame[year_col].dropna().max())
    prior_year = last_year - 1

    last_year_binds = (
        frame[frame[year_col] == last_year]
        .groupby(group_col, dropna=False)["bind_ind"]
        .sum()
        .reset_index(name="binds_last_year")
    )
    prior_year_binds = (
        frame[frame[year_col] == prior_year]
        .groupby(group_col, dropna=False)["bind_ind"]
        .sum()
        .reset_index(name="binds_prior_year")
    )

    summary = summary.merge(last_year_binds, on=group_col, how="left")
    summary = summary.merge(prior_year_binds, on=group_col, how="left")

    summary["binds_yoy_change"] = (
        summary["binds_last_year"].fillna(0)
        - summary["binds_prior_year"].fillna(0)
    )
    return summary



def filter_frame(
    frame: pd.DataFrame,
    year_col: str,
    year_range: tuple[int, int] | None = None,
    branches: list[str] | None = None,
    producers: list[str] | None = None,
    names: list[str] | None = None,
    statuses: list[str] | None = None,
    producer_query: str | None = None,
) -> pd.DataFrame:
    out = frame.copy()

    if year_range:
        out = out[out[year_col].between(year_range[0], year_range[1])]

    if branches is not None and "credited_branch" in out.columns:
        out = out[out["credited_branch"].isin(branches)]

    if producers is not None and "producer" in out.columns:
        out = out[out["producer"].isin(producers)]

    if names is not None and "producer_name_full" in out.columns:
        out = out[out["producer_name_full"].isin(names)]

    if producer_query and "producer" in out.columns:
        out = out[
            out["producer"].str.contains(producer_query.strip(), case=False, na=False)
        ]

    if statuses:
        out = out[out["status_label"].isin(statuses)]

    return out
