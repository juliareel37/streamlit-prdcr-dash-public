from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from dashboard_utils import (
    STATUS_LABELS,
    build_yearly_rates,
    complete_year_grid,
    filter_frame,
    full_years_from_range,
    load_data,
    prepare_data,
    safe_rate,
    summary_by_group,
    top_values,
    year_candidates,
)

alt.data_transformers.disable_max_rows()

def get_data() -> pd.DataFrame:
    uploaded = st.sidebar.file_uploader(
        "Upload data file (Excel or CSV)",
        type=["xlsx", "xls", "csv"],
        key="data_upload",
    )
    if uploaded is None:
        if "uploaded_df" in st.session_state:
            return st.session_state["uploaded_df"]
        st.info("Upload an Excel or CSV file to view the dashboard.")
        st.stop()

    try:
        if uploaded.name.lower().endswith(".csv"):
            df = pd.read_csv(uploaded)
        else:
            df = pd.read_excel(uploaded)
    except Exception as exc:
        st.error(f"Failed to read file: {exc}")
        st.stop()

    df = prepare_data(df)
    st.session_state["uploaded_df"] = df
    return df


def _kpi_row(frame: pd.DataFrame, year_col: str) -> None:
    if frame.empty or year_col not in frame.columns:
        st.info("No data for selected filters.")
        return

    last_year = int(frame[year_col].dropna().max())
    year_frame = frame[frame[year_col] == last_year]

    binds = int(year_frame["bind_ind"].sum())
    quote_like = int(year_frame["quote_like"].sum())
    quote_lost = int(year_frame["quote_lost_ind"].sum())
    declines = int(year_frame["decl_ind"].sum())

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    with kpi1:
        st.metric(f"Submissions ({last_year})", f"{len(year_frame):,}")
    with kpi2:
        st.metric(f"Binds ({last_year})", f"{binds:,}")
    with kpi3:
        st.metric(f"Bind Rate ({last_year})", f"{safe_rate(binds, quote_like):.1%}")
    with kpi4:
        st.metric(f"Quote Lost + Declined ({last_year})", f"{quote_lost + declines:,}")



def _year_controls(df: pd.DataFrame) -> tuple[str, tuple[int, int]]:
    candidates = year_candidates(df)
    if not candidates:
        st.error("No year field found. Add 'accounting_year' or 'effective_date'.")
        st.stop()

    year_col = st.sidebar.selectbox("Year field", candidates, index=0)
    valid_years = df[year_col].dropna().astype(int)
    if valid_years.empty:
        st.error("Year column has no valid values.")
        st.stop()

    min_year = int(valid_years.min())
    max_year = int(valid_years.max())

    year_range = st.sidebar.slider(
        "Year range",
        min_value=min_year,
        max_value=max_year,
        value=(min_year, max_year),
    )
    return year_col, year_range



def overview_page() -> None:
    st.set_page_config(
        page_title="City Overview",
        page_icon="📊",
        layout="wide",
    )

    st.title("City Overview")
    st.caption("Trends across all cities with filters for year, status, and producer.")

    df = get_data()

    st.sidebar.header("Filters")
    year_col, year_range = _year_controls(df)
    full_years = full_years_from_range(year_range)
    full_years = full_years_from_range(year_range)
    full_years = full_years_from_range(year_range)
    full_years = full_years_from_range(year_range)

    cities = sorted(df.get("credited_branch", pd.Series([], dtype=str)).dropna().unique())
    city_sel = st.sidebar.multiselect("City", cities, default=cities)

    status_sel = st.sidebar.multiselect("Status", STATUS_LABELS, default=STATUS_LABELS)

    producer_query = st.sidebar.text_input("Producer contains", value="")

    producer_options = sorted(df.get("producer", pd.Series([], dtype=str)).dropna().unique())
    producer_sel = st.sidebar.multiselect(
        "Producer companies",
        producer_options,
        default=producer_options,
    )

    full_years = full_years_from_range(year_range)

    filtered = filter_frame(
        df,
        year_col=year_col,
        year_range=year_range,
        branches=city_sel,
        producers=producer_sel,
        statuses=status_sel,
        producer_query=producer_query,
    )

    _kpi_row(filtered, year_col)

    st.divider()

    left, right = st.columns([2, 1])

    with left:
        st.subheader("Submissions by Year (Selected Cities)")
        yearly_city_raw = (
            filtered.groupby([year_col, "credited_branch"], dropna=False)
            .size()
            .reset_index(name="submissions")
        )
        yearly_city = complete_year_grid(
            yearly_city_raw,
            year_col=year_col,
            value_col="submissions",
            full_years=full_years,
            group_cols=["credited_branch"],
            group_values={"credited_branch": city_sel},
        )
        city_chart = (
            alt.Chart(yearly_city)
            .mark_line(point=True)
            .encode(
                x=alt.X(
                    f"{year_col}:O",
                    title="Year",
                    scale=alt.Scale(domain=full_years),
                ),
                y=alt.Y("submissions:Q", title="Submissions", axis=alt.Axis(format="d")),
                color=alt.Color("credited_branch:N", title="City"),
                tooltip=[year_col, "credited_branch", "submissions"],
            )
        )
        st.altair_chart(city_chart, use_container_width=True)

    with right:
        st.subheader("Bind Rate by Year")
        yearly_rates = build_yearly_rates(filtered, year_col, full_years=full_years)
        rate_chart = (
            alt.Chart(yearly_rates)
            .mark_line(point=True)
            .encode(
                x=alt.X(
                    f"{year_col}:O",
                    title="Year",
                    scale=alt.Scale(domain=full_years),
                ),
                y=alt.Y("bind_rate:Q", title="Bind Rate", axis=alt.Axis(format="%")),
                tooltip=[year_col, "binds", "quote_like", alt.Tooltip("bind_rate:Q", format=".1%")],
            )
        )
        st.altair_chart(rate_chart, use_container_width=True)

    st.subheader("Status Mix by Year")
    status_year_raw = (
        filtered.groupby([year_col, "status_label"], dropna=False)
        .size()
        .reset_index(name="count")
    )
    status_year = complete_year_grid(
        status_year_raw,
        year_col=year_col,
        value_col="count",
        full_years=full_years,
        group_cols=["status_label"],
        group_values={"status_label": status_sel},
    )
    status_chart = (
        alt.Chart(status_year)
        .mark_bar()
        .encode(
            x=alt.X(
                f"{year_col}:O",
                title="Year",
                scale=alt.Scale(domain=full_years),
            ),
            y=alt.Y("count:Q", title="Records", axis=alt.Axis(format="d")),
            color=alt.Color("status_label:N", title="Status"),
            tooltip=[year_col, "status_label", "count"],
        )
    )
    st.altair_chart(status_chart, use_container_width=True)

    st.subheader("Submissions Heatmap by City and Year")
    heatmap_raw = (
        filtered.groupby(["credited_branch", year_col], dropna=False)
        .size()
        .reset_index(name="submissions")
    )
    heatmap_data = complete_year_grid(
        heatmap_raw,
        year_col=year_col,
        value_col="submissions",
        full_years=full_years,
        group_cols=["credited_branch"],
        group_values={"credited_branch": city_sel},
    )
    heatmap = (
        alt.Chart(heatmap_data)
        .mark_rect()
        .encode(
            x=alt.X(
                f"{year_col}:O",
                title="Year",
                scale=alt.Scale(domain=full_years),
            ),
            y=alt.Y("credited_branch:N", title="City"),
            color=alt.Color("submissions:Q", title="Submissions"),
            tooltip=["credited_branch", year_col, "submissions"],
        )
    )
    st.altair_chart(heatmap, use_container_width=True)

    st.subheader("City Summary")
    city_summary = summary_by_group(filtered, year_col, "credited_branch")
    city_summary = city_summary.sort_values([year_col, "submissions"], ascending=[True, False])
    with st.expander("City Summary Table", expanded=False):
        st.dataframe(city_summary, use_container_width=True, hide_index=True)

    show_raw = st.checkbox("Show filtered data", value=False)
    if show_raw:
        st.subheader("Filtered Data")
        with st.expander("Filtered Data Table", expanded=False):
            st.dataframe(filtered, use_container_width=True, hide_index=True)



def city_page(city_name: str) -> None:
    st.set_page_config(
        page_title=f"{city_name} Detail",
        page_icon="📍",
        layout="wide",
    )

    st.title(f"{city_name} Detail")
    st.caption("Drill-down on producers and producer emails for this city.")

    df = get_data()

    st.sidebar.header("Filters")
    year_col, year_range = _year_controls(df)
    full_years = full_years_from_range(year_range)

    status_sel = st.sidebar.multiselect("Status", STATUS_LABELS, default=STATUS_LABELS)

    city_df = df[df.get("credited_branch") == city_name]
    producer_options = sorted(city_df.get("producer", pd.Series([], dtype=str)).dropna().unique())
    top_default = (
        city_df.groupby("producer", dropna=False)
        .size()
        .sort_values(ascending=False)
        .head(15)
        .index
        .tolist()
    )
    producer_sel = st.sidebar.multiselect(
        "Producer companies",
        producer_options,
        default=top_default if top_default else producer_options,
    )

    name_options = sorted(city_df.get("producer_name_full", pd.Series([], dtype=str)).dropna().unique())
    name_sel = st.sidebar.multiselect("Producer names", name_options)

    producer_query = st.sidebar.text_input("Producer contains", value="")

    filtered = filter_frame(
        df,
        year_col=year_col,
        year_range=year_range,
        branches=[city_name],
        producers=producer_sel,
        names=name_sel if name_sel else None,
        statuses=status_sel,
        producer_query=producer_query,
    )

    _kpi_row(filtered, year_col)

    st.divider()

    st.subheader("Submissions by Year")
    yearly_raw = (
        filtered.groupby(year_col, dropna=False)
        .size()
        .reset_index(name="submissions")
    )
    yearly = complete_year_grid(
        yearly_raw,
        year_col=year_col,
        value_col="submissions",
        full_years=full_years,
    )
    chart = (
        alt.Chart(yearly)
        .mark_line(point=True)
        .encode(
            x=alt.X(
                f"{year_col}:O",
                title="Year",
                scale=alt.Scale(domain=full_years),
            ),
            y=alt.Y("submissions:Q", title="Submissions", axis=alt.Axis(format="d")),
            tooltip=[year_col, "submissions"],
        )
    )
    st.altair_chart(chart, use_container_width=True)

    st.subheader("Top Producers by Year")
    top_controls_left, top_controls_right = st.columns([2, 1])
    with top_controls_left:
        top_mode = st.radio(
            "Top producer selection",
            ["Top overall", "Top per year"],
            horizontal=True,
            label_visibility="collapsed",
        )
    with top_controls_right:
        top_n = st.slider("Top N", min_value=3, max_value=20, value=8)

    producer_year = (
        filtered.dropna(subset=[year_col])
        .groupby([year_col, "producer"], dropna=False)
        .size()
        .reset_index(name="submissions")
    )

    if top_mode == "Top overall":
        top_producers = (
            producer_year.groupby("producer", dropna=False)["submissions"]
            .sum()
            .sort_values(ascending=False)
            .head(top_n)
            .index
        )
        producer_year = producer_year[producer_year["producer"].isin(top_producers)]
    else:
        producer_year["rank"] = (
            producer_year.groupby(year_col)["submissions"]
            .rank(method="first", ascending=False)
        )
        producer_year = producer_year[producer_year["rank"] <= top_n]

    trend_chart = (
        alt.Chart(producer_year)
        .mark_bar()
        .encode(
            x=alt.X(
                f"{year_col}:O",
                title="Year",
                scale=alt.Scale(domain=full_years),
            ),
            y=alt.Y("submissions:Q", title="Submissions", axis=alt.Axis(format="d")),
            color=alt.Color(
                "producer:N",
                title="Producer",
                legend=alt.Legend(
                    orient="right",
                    labelLimit=120,
                ),
            ),
            tooltip=[year_col, "producer", "submissions"],
        )
    )
    st.altair_chart(trend_chart, use_container_width=True)

    row2_left, row2_right = st.columns([2.4, 1.6])

    with row2_left:
        st.subheader("Status Mix by Year")
        status_year_raw = (
            filtered.groupby([year_col, "status_label"], dropna=False)
            .size()
            .reset_index(name="count")
        )
        status_year = complete_year_grid(
            status_year_raw,
            year_col=year_col,
            value_col="count",
            full_years=full_years,
            group_cols=["status_label"],
            group_values={"status_label": status_sel},
        )
        status_chart = (
            alt.Chart(status_year)
            .mark_bar()
            .encode(
                x=alt.X(
                    f"{year_col}:O",
                    title="Year",
                    scale=alt.Scale(domain=full_years),
                ),
                y=alt.Y("count:Q", title="Records", axis=alt.Axis(format="d")),
                color=alt.Color(
                    "status_label:N",
                    title="Status",
                    legend=alt.Legend(orient="left", labelLimit=80),
                ),
                tooltip=[year_col, "status_label", "count"],
            )
        )
        st.altair_chart(status_chart, use_container_width=True)

    with row2_right:
        st.subheader("Bind Rate by Year")
        yearly_rates = build_yearly_rates(filtered, year_col, full_years=full_years)
        rate_chart = (
            alt.Chart(yearly_rates)
            .mark_line(point=True)
            .encode(
                x=alt.X(
                    f"{year_col}:O",
                    title="Year",
                    scale=alt.Scale(domain=full_years),
                ),
                y=alt.Y("bind_rate:Q", title="Bind Rate", axis=alt.Axis(format="%")),
                tooltip=[year_col, "binds", "quote_like", alt.Tooltip("bind_rate:Q", format=".1%")],
            )
        )
        st.altair_chart(rate_chart, use_container_width=True)

    st.subheader("Lost Business Signals")
    if "producer" in filtered.columns:
        year_values = full_years
        if year_values:
            last_year = st.selectbox(
                "Analysis year",
                year_values,
                index=len(year_values) - 1,
                key="lost_year",
            )
            last_year = int(last_year)
            prev_year = last_year - 1
            min_decline = 1

            producer_year = (
                filtered.groupby([year_col, "producer"], dropna=False)
                .size()
                .reset_index(name="submissions")
            )
            all_producers = producer_year["producer"].dropna().unique()

            # Build a complete grid for recent years to include zeroes
            year_values_full = sorted(set(year_values) | {prev_year})
            grid = (
                pd.MultiIndex.from_product(
                    [year_values_full, all_producers], names=[year_col, "producer"]
                )
                .to_frame(index=False)
            )
            producer_year_full = (
                grid.merge(producer_year, on=[year_col, "producer"], how="left")
                .fillna({"submissions": 0})
            )

            last = producer_year_full[producer_year_full[year_col] == last_year][
                ["producer", "submissions"]
            ].rename(columns={"submissions": "submissions_last_year"})
            prev = producer_year_full[producer_year_full[year_col] == prev_year][
                ["producer", "submissions"]
            ].rename(columns={"submissions": "submissions_prev_year"})

            lifetime = (
                producer_year_full.groupby("producer", dropna=False)["submissions"]
                .sum()
                .reset_index(name="submissions_total")
            )

            lost = last.merge(prev, on="producer", how="left").merge(
                lifetime, on="producer", how="left"
            )
            lost["baseline_value"] = lost["submissions_prev_year"].fillna(0)
            lost["baseline_year"] = prev_year
            lost["delta_vs_prev"] = lost["submissions_last_year"] - lost["baseline_value"]
            lost["abs_delta_vs_prev"] = lost["delta_vs_prev"].abs()
            lost["dormant"] = (lost["submissions_last_year"] == 0) & (
                lost["submissions_total"] > 0
            )
            lost["significant_change"] = lost["delta_vs_prev"] <= -min_decline
            lost["year"] = last_year

            lost_filtered = lost[lost["significant_change"] | lost["dormant"]]
            lost_sorted = lost_filtered.sort_values(
                ["dormant", "delta_vs_prev"],
                ascending=[False, True],
            )

            lost_cols = [
                "year",
                "producer",
                "submissions_last_year",
                "submissions_prev_year",
                "delta_vs_prev",
                "abs_delta_vs_prev",
                "dormant",
            ]

            top_changes = (
                lost_sorted[
                    (lost_sorted["delta_vs_prev"] <= -min_decline)
                    & ~lost_sorted["dormant"]
                ]
                .assign(drop_magnitude=lambda d: -d["delta_vs_prev"])
                .sort_values("drop_magnitude", ascending=False)
                .head(15)
            )

            if top_changes.empty:
                st.info("No producers with declines versus the previous year.")
            else:
                producer_domain = top_changes["producer"].tolist()
                producer_colors = alt.Scale(domain=producer_domain, scheme="tableau20")

                decline_col, trend_col = st.columns([3, 3])

                with decline_col:
                    st.markdown(
                        f"###### Largest Submission Drop vs. Prior Year ({last_year})"
                    )
                    change_chart = (
                        alt.Chart(top_changes)
                        .mark_bar()
                        .encode(
                            y=alt.Y("producer:N", sort="-x", title="Producer"),
                            x=alt.X(
                                "drop_magnitude:Q",
                                title="Drop in Submissions (vs Previous Year)",
                                axis=alt.Axis(format="d"),
                            ),
                            color=alt.Color(
                                "producer:N",
                                scale=producer_colors,
                                legend=None,
                            ),
                            tooltip=["producer", "drop_magnitude", "submissions_last_year"],
                        )
                    )
                    st.altair_chart(change_chart, use_container_width=True)

                with trend_col:
                    st.markdown("###### Decreasing Submissions Over Time")
                    trend_producers = top_changes["producer"].tolist()
                    recent_years = [
                        y for y in year_values if last_year - 4 <= y <= last_year
                    ]
                    trend_series = producer_year_full[
                        (producer_year_full["producer"].isin(trend_producers))
                        & (producer_year_full[year_col].isin(recent_years))
                    ]
                    trend_chart = (
                        alt.Chart(trend_series)
                        .mark_line(point=True)
                        .encode(
                            x=alt.X(
                                f"{year_col}:O",
                                title="Year",
                                scale=alt.Scale(domain=recent_years),
                            ),
                            y=alt.Y(
                                "submissions:Q",
                                title="Submissions",
                                axis=alt.Axis(format="d"),
                            ),
                            color=alt.Color(
                                "producer:N",
                                scale=producer_colors,
                                legend=None,
                            ),
                            tooltip=[year_col, "producer", "submissions"],
                        )
                    )
                    st.altair_chart(trend_chart, use_container_width=True)

            st.markdown(f"###### Dormant Producer Companies ({last_year})")
            if "producer" in filtered.columns:
                company_year = (
                    filtered.groupby([year_col, "producer"], dropna=False)
                    .size()
                    .reset_index(name="submissions")
                )
                company_full = complete_year_grid(
                    company_year,
                    year_col=year_col,
                    value_col="submissions",
                    full_years=full_years,
                    group_cols=["producer"],
                )
                company_last = company_full[company_full[year_col] == last_year][
                    ["producer", "submissions"]
                ].rename(columns={"submissions": "submissions_last_year"})
                company_prior = company_full[company_full[year_col] < last_year]
                company_prior_total = (
                    company_prior.groupby("producer", dropna=False)["submissions"]
                    .sum()
                    .reset_index(name="submissions_prior_total")
                )

                company_status = (
                    company_last.merge(company_prior_total, on="producer", how="left")
                    .fillna({"submissions_prior_total": 0})
                )
                dormant_company = company_status[
                    (company_status["submissions_last_year"] == 0)
                    & (company_status["submissions_prior_total"] > 0)
                ].sort_values("submissions_prior_total", ascending=False)

                with st.expander("Dormant Producer Companies", expanded=False):
                    if dormant_company.empty:
                        st.info("No dormant producer companies for the selected year.")
                    else:
                        st.dataframe(
                            dormant_company,
                            use_container_width=True,
                            hide_index=True,
                        )
            else:
                st.info("No producer column found for dormant companies.")

            with st.expander("Significant Change or Dormant Producers", expanded=False):
                if lost_sorted.empty:
                    st.info("No significant changes or dormant producers for the selected period.")
                else:
                    st.dataframe(
                        lost_sorted[lost_cols],
                        use_container_width=True,
                        hide_index=True,
                    )

            dormant_only = lost_sorted[lost_sorted["dormant"]]
            with st.expander("Dormant Producers (No Submissions Last Year)", expanded=False):
                if dormant_only.empty:
                    st.info("No dormant producers for the selected period.")
                else:
                    st.dataframe(
                        dormant_only[lost_cols],
                        use_container_width=True,
                        hide_index=True,
                    )
        else:
            st.info("No year values available for lost business analysis.")
    else:
        st.info("No producer column found for lost business analysis.")

    st.subheader("Producer Drilldown")
    producer_list = sorted(filtered.get("producer", pd.Series([], dtype=str)).dropna().unique())
    if not producer_list:
        st.info("No producers available for drilldown.")
    else:
        drill_cols = st.columns([1.5, 5])
        with drill_cols[0]:
            producer_choice = st.radio(
                "Select a producer",
                producer_list,
                index=0,
                key="drill_producer",
            )

        drill = filtered[filtered["producer"] == producer_choice]

        if drill.empty:
            st.info("No records for that drilldown selection.")
        else:
            with drill_cols[1]:
                st.markdown("###### Broker Submissions by Year")
                drill_plot = drill.copy()
                if "producer_name_full" in drill_plot.columns:
                    drill_plot["producer_name_full"] = drill_plot["producer_name_full"].fillna("Unknown")
                else:
                    drill_plot["producer_name_full"] = "Unknown"
                drill_year = (
                    drill_plot.groupby([year_col, "producer_name_full"], dropna=False)
                    .size()
                    .reset_index(name="submissions")
                )

                base = (
                    alt.Chart(drill_year)
                    .mark_bar()
                    .encode(
                        x=alt.X(
                            f"{year_col}:O",
                            title="Year",
                        ),
                        y=alt.Y("submissions:Q", title="Submissions", stack="zero", axis=alt.Axis(format="d")),
                        color=alt.Color("producer_name_full:N", title="Producer Name"),
                        order=alt.Order("producer_name_full:N"),
                        tooltip=[year_col, "producer_name_full", "submissions"],
                    )
                )
                label_base = (
                    alt.Chart(drill_year[drill_year["submissions"] > 0])
                    .transform_stack(
                        stack="submissions",
                        groupby=[year_col],
                        sort=[{"field": "producer_name_full", "order": "ascending"}],
                        as_=["y0", "y1"],
                    )
                    .transform_calculate(
                        ycenter="(datum.y0 + datum.y1) / 2",
                        first_name="split(datum.producer_name_full, ' ')[0]",
                        last_name="split(datum.producer_name_full, ' ')[length(split(datum.producer_name_full, ' ')) - 1]",
                    )
                )

                label_first = (
                    label_base.mark_text(
                        align="center",
                        baseline="middle",
                        color="white",
                        fontWeight="bold",
                        fontSize=10,
                        dy=-6,
                    ).encode(
                        x=alt.X(
                            f"{year_col}:O",
                        ),
                        y=alt.Y("ycenter:Q"),
                        text=alt.Text("first_name:N"),
                    )
                )

                label_last = (
                    label_base.mark_text(
                        align="center",
                        baseline="middle",
                        color="white",
                        fontWeight="bold",
                        fontSize=10,
                        dy=6,
                    ).encode(
                        x=alt.X(
                            f"{year_col}:O",
                        ),
                        y=alt.Y("ycenter:Q"),
                        text=alt.Text("last_name:N"),
                    )
                )
                st.altair_chart(base + label_first + label_last, use_container_width=True)

                st.markdown("###### Overall Status Mix")
                drill_status = (
                    drill.groupby("status_label", dropna=False)
                    .size()
                    .reset_index(name="count")
                )
                status_bar = (
                    alt.Chart(drill_status)
                    .mark_bar()
                    .encode(
                        y=alt.Y("status_label:N", sort="-x", title="Status"),
                        x=alt.X("count:Q", title="Records", axis=alt.Axis(format="d")),
                        tooltip=["status_label", "count"],
                    )
                )
                st.altair_chart(status_bar, use_container_width=True)

            if "producer_name_full" in drill.columns and not drill["producer_name_full"].dropna().empty:
                drill_name_summary = summary_by_group(drill, year_col, "producer_name_full")
                drill_name_summary = drill_name_summary.sort_values(
                    [year_col, "submissions"], ascending=[True, False]
                )
                with st.expander("Drilldown Name Summary Table", expanded=False):
                    st.dataframe(drill_name_summary, use_container_width=True, hide_index=True)
            else:
                st.info("No producer name data for this selection.")

            with st.expander("Drilldown Records Table", expanded=False):
                st.dataframe(drill, use_container_width=True, hide_index=True)

    show_raw = st.checkbox("Show filtered data", value=False)
    if show_raw:
        st.subheader("Filtered Data")
        with st.expander("Filtered Data Table", expanded=False):
            st.dataframe(filtered, use_container_width=True, hide_index=True)

    st.subheader("Top Brokers Annual View")
    top_brokers_left, top_brokers_right = st.columns(2)

    with top_brokers_left:
        available_years = (
            filtered[year_col].dropna().astype(int).sort_values().unique().tolist()
        )
        name_year_selected = st.selectbox(
            "Year for top producer names",
            available_years,
            index=len(available_years) - 1 if available_years else 0,
            key="top_producer_names_year",
        )
        name_top_n = 10
        st.caption("Showing top 10 producer names for the selected year.")
        name_year = (
            filtered.groupby([year_col, "producer_name_full", "producer"], dropna=False)
            .size()
            .reset_index(name="submissions")
        )
        name_year = name_year[name_year[year_col] == name_year_selected]
        name_year = name_year.sort_values("submissions", ascending=False).head(name_top_n)

        name_chart = (
            alt.Chart(name_year)
            .mark_bar()
            .encode(
                y=alt.Y("producer_name_full:N", sort="-x", title="Producer Name"),
                x=alt.X("submissions:Q", title="Submissions", axis=alt.Axis(format="d")),
                color=alt.Color("producer:N", title="Producer Company"),
                tooltip=[year_col, "producer_name_full", "producer", "submissions"],
            )
        )
        st.altair_chart(name_chart, use_container_width=True)

    with top_brokers_right:
        st.markdown("###### Multi-Submission Producers (Threshold > 1)")
        threshold = st.slider(
            "Submission threshold",
            min_value=1,
            max_value=5,
            value=1,
            help="Counts producers with submissions greater than this number in a year.",
            key="multi_threshold",
        )

        if "producer_name_full" in filtered.columns:
            name_year_counts = (
                filtered.groupby([year_col, "producer_name_full", "producer"], dropna=False)
                .size()
                .reset_index(name="submissions")
            )
            multi = name_year_counts[name_year_counts["submissions"] > threshold]

            multi_counts_raw = (
                multi.groupby(year_col, dropna=False)["producer_name_full"]
                .nunique()
                .reset_index(name="producers_over_threshold")
            )
            multi_counts = complete_year_grid(
                multi_counts_raw,
                year_col=year_col,
                value_col="producers_over_threshold",
                full_years=full_years,
            )
            multi_chart = (
                alt.Chart(multi_counts)
                .mark_bar()
                .encode(
                    x=alt.X(
                        f"{year_col}:O",
                        title="Year",
                        scale=alt.Scale(domain=full_years),
                    ),
                    y=alt.Y("producers_over_threshold:Q", title="Producers > Threshold"),
                    tooltip=[year_col, "producers_over_threshold"],
                )
            )
            st.altair_chart(multi_chart, use_container_width=True)

            company_year = (
                multi.groupby([year_col, "producer"], dropna=False)["producer_name_full"]
                .nunique()
                .reset_index(name="producers_over_threshold")
                .sort_values([year_col, "producers_over_threshold"], ascending=[True, False])
            )
            with st.expander("Companies With Multi-Submission Producers", expanded=False):
                st.dataframe(company_year, use_container_width=True, hide_index=True)

            with st.expander("Multi-Submission Producer List", expanded=False):
                multi_list = multi.sort_values([year_col, "submissions"], ascending=[True, False])
                st.dataframe(multi_list, use_container_width=True, hide_index=True)
        else:
            st.info("No producer_name_full column found in data.")

    producer_summary = summary_by_group(filtered, year_col, "producer")
    producer_summary = producer_summary.sort_values([year_col, "submissions"], ascending=[True, False])
    with st.expander("Producer Summary Table", expanded=False):
        st.dataframe(producer_summary, use_container_width=True, hide_index=True)

    if "producer_name_full" in filtered.columns:
        name_summary = summary_by_group(filtered, year_col, "producer_name_full")
        name_summary = name_summary.sort_values([year_col, "submissions"], ascending=[True, False])
        with st.expander("Producer Name Summary Table", expanded=False):
            st.dataframe(name_summary, use_container_width=True, hide_index=True)
    else:
        st.info("No producer_name_full column found in data.")
