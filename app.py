
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from streamlit_plotly_events import plotly_events
import io
import time

# ==========================================================
# 1. PAGE SETTINGS
# ==========================================================

st.set_page_config(
    page_title="AutoClean AI | Analytics",
    page_icon="🧹",
    layout="wide"
)

# ==========================================================
# 2. DESIGN / CSS
# ==========================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&family=Red+Hat+Text:wght@400;500;600;700;800&display=swap');
:root{--ink:#191b23;--muted:#6c7080;--line:#c3c6d7;--blue:#004ac6;--blue-soft:#eaf1ff;--canvas:#f3f3fe;--surface:#fff;--green:#16856c;--amber:#b7791f;--red:#c2414b}
html,body,[class*="css"]{font-family:'Instrument Sans',sans-serif}
.stApp{background:#f3f3fe;color:var(--ink)}
[data-testid="stHeader"]{background:rgba(243,243,254,.94)}
.block-container{max-width:1600px;padding:1.7rem 2.2rem 3rem}
h1,h2,h3,h4{font-family:'Red Hat Text',sans-serif!important;color:var(--ink)!important;letter-spacing:-.035em}
h1{font-size:2.1rem!important;font-weight:800!important}h2{font-size:1.55rem!important;font-weight:700!important}h3{font-size:1.12rem!important;font-weight:700!important}h4{font-weight:700!important}
p,li,label,.stCaption{color:#555968}
[data-testid="stSidebar"]{background:#fff;border-right:1px solid #c3c6d7}
[data-testid="stSidebar"]>div{padding-top:.8rem}
[data-testid="stSidebar"] *{color:#434655}
[data-testid="stSidebar"] h1{font-size:1.15rem!important;font-weight:700!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label{padding:8px 12px;border-radius:8px;font-size:14px;transition:background .16s ease}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:#f1f4fb}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){background:#eaf1ff;color:#004ac6!important;font-weight:700}
[data-testid="stSidebar"] [data-testid="stFileUploader"]{background:#f7f8fc;border:1px dashed #c3c6d7;border-radius:12px}
[data-testid="stSidebar"] hr{border-color:#e7e8ef}
[data-testid="stMetric"]{background:#fff;border:1px solid #dfe1eb;border-radius:12px;padding:17px 19px;box-shadow:0 2px 8px rgba(25,27,35,.035);transition:transform .18s ease,box-shadow .18s ease;animation:fadeUp .35s both}
[data-testid="stMetric"]:hover{transform:translateY(-2px);box-shadow:0 7px 20px rgba(25,27,35,.07)}
[data-testid="stMetricLabel"]{font-weight:600;color:#656979!important;font-size:.82rem}
[data-testid="stMetricValue"]{color:#004ac6!important;font-family:'Red Hat Text',sans-serif;font-weight:800}
.stButton>button,.stDownloadButton>button{border:1px solid #004ac6;border-radius:8px;background:#004ac6;color:#fff;font-weight:600;padding:.55rem 1rem;box-shadow:none;transition:background .18s ease,transform .18s ease}
.stButton>button:hover,.stDownloadButton>button:hover{background:#003b9f;color:#fff;transform:translateY(-1px)}
.stButton>button[kind="secondary"]{background:#fff;color:#004ac6;border:1px solid #b7c8e8}
[data-testid="stFileUploader"]{background:#fff;border:1.5px dashed #b8c7e3;border-radius:12px;padding:12px}
[data-testid="stPlotlyChart"],[data-testid="stDataFrame"],[data-testid="stTable"]{background:#fff;border:1px solid #e0e2eb;border-radius:12px;padding:7px;box-shadow:0 2px 8px rgba(25,27,35,.025);overflow:hidden}
[data-testid="stTabs"] button{font-weight:600}
[data-testid="stAlert"]{border-radius:10px}
[data-testid="stExpander"]{background:#fff;border:1px solid #e0e2eb;border-radius:10px}
[data-testid="stProgressBar"]>div>div{background:#004ac6}
.stSelectbox>div>div,.stTextInput>div>div,.stNumberInput>div>div,.stMultiSelect>div>div{border-radius:8px}
hr{border-color:#e2e4ed}
div[data-testid="stVerticalBlock"]>div:has(>div[data-testid="stMetric"]){min-width:0}
@keyframes fadeUp{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}
@media(max-width:768px){.block-container{padding:1rem .8rem 2rem}h1{font-size:1.65rem!important}[data-testid="stMetric"]{padding:12px}}
</style>
""", unsafe_allow_html=True)


# ==========================================================
# 3. PLOT SETTINGS
# ==========================================================

PLOT_TEMPLATE = "plotly_white"

CHART_COLORS = [
    "#14B8A6",
    "#6699EE",
    "#F5B971",
    "#B39DDB",
    "#F28B82",
    "#5F9EA0",
    "#85C1E9",
    "#65B891"
]


def style_chart(fig, height=340):
    fig.update_layout(
        template=PLOT_TEMPLATE,
        height=height,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(
            color="#334155",
            family="Arial"
        ),
        margin=dict(l=35, r=20, t=45, b=40),
        transition=dict(
            duration=500,
            easing="cubic-in-out"
        ),
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            font_color="#263449"
        )
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False
    )

    fig.update_yaxes(
        gridcolor="#EDF1F6",
        zeroline=False
    )

    return fig


# ==========================================================
# 4. CHART CLICK / DRILL-DOWN FUNCTION
# ==========================================================

def show_chart(
    container,
    fig,
    chart_title,
    chart_key,
    filter_column=None,
    source_df=None
):

    with container:

        st.markdown(f"#### {chart_title}")

        clicked = plotly_events(
            fig,
            click_event=True,
            select_event=False,
            hover_event=False,
            key=chart_key
        )

        if clicked:

            point = clicked[0]

            st.markdown("**🔎 Selected chart point**")

            selected_x = point.get("x")
            selected_y = point.get("y")

            st.write(f"Selected value: **{selected_x}**")

            if selected_y is not None:
                st.write(f"Measured value: **{selected_y}**")

            # If chart is category based,
            # display records matching the selected category.
            if (
                filter_column is not None
                and source_df is not None
                and filter_column in source_df.columns
            ):

                try:
                    matching_data = source_df[
                        source_df[filter_column].astype(str)
                        == str(selected_x)
                    ]

                    if not matching_data.empty:

                        st.caption(
                            f"{len(matching_data):,} matching records"
                        )

                        st.dataframe(
                            matching_data.head(100),
                            use_container_width=True,
                            hide_index=True
                        )

                except Exception:
                    pass


# ==========================================================
# 5. DATASET DETECTION FUNCTIONS
# ==========================================================

def detect_columns(data):

    numeric_columns = data.select_dtypes(
        include="number"
    ).columns.tolist()

    categorical_columns = data.select_dtypes(
        include=["object", "category", "bool", "string"]
    ).columns.tolist()

    date_columns = []

    for col in data.columns:

        if col in numeric_columns:
            continue

        try:

            sample = data[col].dropna().head(1000)

            if sample.empty:
                continue

            # Already datetime
            if pd.api.types.is_datetime64_any_dtype(data[col]):
                date_columns.append(col)
                continue

            # Attempt date detection
            parsed = pd.to_datetime(
                sample,
                errors="coerce"
            )

            ratio = parsed.notna().mean()

            # Detect dates when column name suggests date
            # or most values successfully parse as dates
            name_suggests_date = any(
                word in str(col).lower()
                for word in ["date", "time", "year", "month"]
            )

            if ratio >= 0.80 and (
                name_suggests_date or ratio >= 0.95
            ):
                date_columns.append(col)

        except Exception:
            pass

    # Categoricals with too many unique values
    useful_categories = []

    for col in categorical_columns:

        unique_count = data[col].nunique(dropna=True)

        if 1 <= unique_count <= 50:
            useful_categories.append(col)

    return numeric_columns, useful_categories, date_columns


# ==========================================================
# 6. SIDEBAR
# ==========================================================

with st.sidebar:

    st.markdown("# 🧹 AutoClean AI")
    st.caption("DATA INTELLIGENCE WORKSPACE")

    st.divider()

    page = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Data Workspace",
            "AI Data Scientist",
            "Predictive Model Lab",
            "Forecasting Studio",
            "Anomaly Detection",
            "Statistical Analysis",
            "Data Explorer",
            "Data Cleaning",
            "Quality Reports",
            "Insights"
        ]
    )

    st.divider()

    st.markdown("### 📂 Upload Dataset")

    uploaded_file = st.file_uploader(
        "Upload CSV or Excel",
        type=["csv", "xlsx"],
        key="dataset_upload"
    )

    st.divider()

    st.caption("Automatic Analytics")
    st.caption("Interactive Charts")
    st.caption("Data Cleaning")
    st.caption("Quality Monitoring")
    st.caption("CSV / Excel Export")


# Keep the redesigned navigation connected to the existing, tested feature pages.
# These are entry points into existing workflows, not claims of separate engines.
page_routes = {
    "Dashboard": "Overview",
    "Data Workspace": "Overview",
    "AI Data Scientist": "AI Analyst",
    "Predictive Model Lab": "Model Lab",
    "Statistical Analysis": "Model Lab",
    "Data Explorer": "Explore Charts",
    "Quality Reports": "Quality Report",
}
active_page = page_routes.get(page, page)


# ==========================================================
# 7. HEADER
# ==========================================================

st.title("AutoClean AI")

st.markdown(
    "### Data Intelligence & Interactive Analytics"
)

st.caption(
    "Automatically explore, visualize, analyze and clean your data."
)

st.divider()


# ==========================================================
# 8. EMPTY HOME PAGE
# ==========================================================

if uploaded_file is None:

    st.markdown("## Welcome 👋")

    st.info(
        "Upload your CSV or Excel dataset from the sidebar to start."
    )

    col1, col2, col3 = st.columns(3)

    col1.markdown("### 📊 Auto Analytics")
    col1.write("Charts generated according to your dataset.")

    col2.markdown("### 🖱️ Interactive")
    col2.write("Click chart data to inspect values and records.")

    col3.markdown("### 🧹 Data Cleaning")
    col3.write("Remove duplicates and fix common data issues.")

    st.divider()

    st.markdown("### How it works")

    st.write("**1.** Upload your dataset")
    st.write("**2.** Explore automatic chart panels")
    st.write("**3.** Click chart points to inspect data")
    st.write("**4.** Clean your dataset")
    st.write("**5.** Download the result")


# ==========================================================
# 9. READ UPLOADED DATA
# ==========================================================

else:

    try:

        if uploaded_file.name.lower().endswith(".csv"):

            df = pd.read_csv(uploaded_file)

        else:

            df = pd.read_excel(uploaded_file)

    except Exception as error:

        st.error(f"File reading error: {error}")
        st.stop()

    if df.empty:

        st.warning("The dataset is empty.")
        st.stop()

    # ======================================================
    # 10. DATA METRICS
    # ======================================================

    total_rows = len(df)
    total_columns = len(df.columns)
    total_cells = df.size

    missing_count = int(df.isna().sum().sum())
    duplicate_count = int(df.duplicated().sum())

    completeness = (
        ((total_cells - missing_count) / total_cells) * 100
        if total_cells > 0
        else 100
    )

    duplicate_percentage = (
        (duplicate_count / total_rows) * 100
        if total_rows > 0
        else 0
    )

    quality_score = max(
        0,
        round(completeness - duplicate_percentage, 1)
    )

    numeric_columns, categorical_columns, date_columns = (
        detect_columns(df)
    )

    st.caption(f"Dataset loaded: {uploaded_file.name}")

    # ======================================================
    # 11. OVERVIEW PAGE
    # ======================================================

    if active_page == "Overview":

        st.markdown("## 📊 Dataset Snapshot")

        # KPI cards

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Records",
            f"{total_rows:,}"
        )

        col2.metric(
            "Columns",
            f"{total_columns:,}"
        )

        col3.metric(
            "Duplicates",
            f"{duplicate_count:,}"
        )

        col4.metric(
            "Quality Score",
            f"{quality_score}%"
        )

        st.divider()

        # Automatic chart panel grid

        st.markdown("## 📈 Automatic Analytics")

        chart_columns = st.columns(2)

        chart_index = 0

        # ---- Missing values chart ----

        missing_series = df.isna().sum()

        missing_series = missing_series[
            missing_series > 0
        ].sort_values(ascending=False)

        if not missing_series.empty:

            missing_plot_df = missing_series.reset_index()

            missing_plot_df.columns = [
                "Column",
                "Missing Values"
            ]

            fig = px.bar(
                missing_plot_df,
                x="Column",
                y="Missing Values",
                color="Missing Values",
                text="Missing Values",
                color_continuous_scale=[
                    "#C7F0E8",
                    "#14B8A6",
                    "#087F68"
                ]
            )

            fig.update_layout(coloraxis_showscale=False)

            fig = style_chart(fig)

            show_chart(
                chart_columns[chart_index % 2],
                fig,
                "Missing Values by Column",
                "overview_missing"
            )

            chart_index += 1

        # ---- Numeric histogram ----

        if numeric_columns:

            numeric_col = numeric_columns[0]

            fig = px.histogram(
                df,
                x=numeric_col,
                nbins=25,
                color_discrete_sequence=["#6699EE"]
            )

            fig.update_layout(
                xaxis_title=numeric_col,
                yaxis_title="Record Count"
            )

            fig = style_chart(fig)

            show_chart(
                chart_columns[chart_index % 2],
                fig,
                f"Distribution: {numeric_col}",
                "overview_numeric"
            )

            chart_index += 1

        # ---- Categorical chart ----

        if categorical_columns:

            category_col = categorical_columns[0]

            category_counts = (
                df[category_col]
                .fillna("Missing")
                .astype(str)
                .value_counts()
                .head(12)
                .reset_index()
            )

            category_counts.columns = [
                category_col,
                "Count"
            ]

            fig = px.bar(
                category_counts,
                x="Count",
                y=category_col,
                orientation="h",
                text="Count",
                color_discrete_sequence=["#14B8A6"]
            )

            fig.update_layout(
                yaxis={"categoryorder": "total ascending"}
            )

            fig = style_chart(fig)

            show_chart(
                chart_columns[chart_index % 2],
                fig,
                f"Top Categories: {category_col}",
                "overview_category",
                filter_column=category_col,
                source_df=df
            )

            chart_index += 1

        # ---- Date trend chart ----

        if date_columns:

            date_col = date_columns[0]

            date_data = df[[date_col]].copy()

            date_data[date_col] = pd.to_datetime(
                date_data[date_col],
                errors="coerce"
            )

            date_data = date_data.dropna()

            if not date_data.empty:

                trend = (
                    date_data
                    .groupby(date_col)
                    .size()
                    .reset_index(name="Records")
                    .sort_values(date_col)
                )

                fig = px.line(
                    trend,
                    x=date_col,
                    y="Records",
                    markers=True,
                    color_discrete_sequence=["#6699EE"]
                )

                fig.update_traces(
                    line=dict(width=3),
                    marker=dict(size=6)
                )

                fig = style_chart(fig)

                show_chart(
                    chart_columns[chart_index % 2],
                    fig,
                    f"Records Over Time: {date_col}",
                    "overview_dates"
                )

                chart_index += 1

        # ---- Numeric correlation chart ----

        if len(numeric_columns) >= 2:

            correlation = df[numeric_columns].corr()

            fig = px.imshow(
                correlation,
                text_auto=".2f",
                color_continuous_scale="RdBu",
                zmin=-1,
                zmax=1,
                aspect="auto"
            )

            fig = style_chart(fig, height=400)

            show_chart(
                chart_columns[chart_index % 2],
                fig,
                "Numeric Correlation Heatmap",
                "overview_correlation"
            )

            chart_index += 1

        # ---- Completeness donut ----

        chart_col = chart_columns[chart_index % 2]

        filled_cells = total_cells - missing_count

        fig = px.pie(
            names=["Filled", "Missing"],
            values=[filled_cells, missing_count],
            hole=0.65,
            color_discrete_sequence=[
                "#14B8A6",
                "#F28B82"
            ]
        )

        fig = style_chart(fig)

        show_chart(
            chart_col,
            fig,
            "Data Completeness",
            "overview_completeness"
        )

        st.divider()

        st.markdown("## 📋 Data Preview")

        st.dataframe(
            df.head(100),
            use_container_width=True,
            hide_index=True
        )


    # ======================================================
    # ======================================================
    # 12. SMART DATA INSIGHTS (LOCAL — NO PAID AI API)
    # ======================================================

    elif active_page == "Insights":

        st.markdown("## ✨ Smart Data Insights")
        st.caption("Automatic statistical discovery runs locally on your dataset — no paid AI key or external API required.")
        insight_tabs = st.tabs(["Highlights", "Outliers", "Relationships", "Column profiles"])

        with insight_tabs[0]:
            st.markdown("### Dataset at a glance")
            a, b, d = st.columns(3)
            a.metric("Numeric fields", len(numeric_columns))
            b.metric("Categorical fields", len(categorical_columns))
            d.metric("Date fields", len(date_columns))
            if missing_count:
                st.warning(f"{missing_count:,} missing cells ({missing_count / max(total_cells, 1) * 100:.1f}% of the dataset).")
            else:
                st.success("No missing cells detected.")
            if duplicate_count:
                st.warning(f"{duplicate_count:,} duplicate rows can be reviewed or removed in Data Cleaning.")
            else:
                st.success("No exact duplicate rows detected.")
            for col in numeric_columns[:10]:
                values = pd.to_numeric(df[col], errors="coerce").dropna()
                if len(values) > 2:
                    skew = float(values.skew())
                    if pd.notna(skew) and abs(skew) >= 1:
                        st.info(f"{col} has a {'right' if skew > 0 else 'left'}-skewed distribution (skewness {skew:.2f}); compare median with mean.")
            if numeric_columns:
                st.markdown("### Numeric summary")
                st.dataframe(df[numeric_columns].describe().T, use_container_width=True)

        with insight_tabs[1]:
            st.markdown("### Potential numeric outliers")
            st.caption("Uses the 1.5 × IQR rule. These are review flags, not automatic errors.")
            if numeric_columns:
                rows = []
                for col in numeric_columns:
                    values = pd.to_numeric(df[col], errors="coerce").dropna()
                    if values.empty: continue
                    q1, q3 = values.quantile(.25), values.quantile(.75)
                    spread = q3 - q1
                    low, high = q1 - 1.5 * spread, q3 + 1.5 * spread
                    count = int(((values < low) | (values > high)).sum())
                    rows.append({"Column": col, "Outliers": count, "Outlier (%)": round(count / len(values) * 100, 2), "Lower fence": low, "Upper fence": high})
                if rows:
                    st.dataframe(pd.DataFrame(rows).sort_values("Outliers", ascending=False), use_container_width=True, hide_index=True)
                    selected = st.selectbox("Inspect outliers in", numeric_columns, key="insight_outlier_column")
                    values = pd.to_numeric(df[selected], errors="coerce")
                    q1, q3 = values.quantile(.25), values.quantile(.75)
                    spread = q3 - q1
                    flagged = df.loc[(values < q1 - 1.5 * spread) | (values > q3 + 1.5 * spread)]
                    st.caption(f"{len(flagged):,} flagged records")
                    if not flagged.empty: st.dataframe(flagged.head(200), use_container_width=True, hide_index=True)
                else: st.info("No numeric values available for outlier analysis.")
            else: st.info("No numeric columns detected.")

        with insight_tabs[2]:
            st.markdown("### Correlation explorer")
            if len(numeric_columns) >= 2:
                corr = df[numeric_columns].corr(numeric_only=True)
                fig_corr = px.imshow(corr, text_auto=".2f", color_continuous_scale=["#e7eaff", "#8b7cf0", "#273b72"], zmin=-1, zmax=1, aspect="auto")
                fig_corr.update_layout(height=max(380, len(numeric_columns) * 42), margin=dict(l=20, r=20, t=35, b=20))
                st.plotly_chart(fig_corr, use_container_width=True)
                pairs = []
                for n, left in enumerate(numeric_columns):
                    for right in numeric_columns[n + 1:]:
                        value = corr.loc[left, right]
                        if pd.notna(value): pairs.append({"Field 1": left, "Field 2": right, "Correlation": round(float(value), 3)})
                if pairs:
                    pairs_df = pd.DataFrame(pairs)
                    pairs_df["_strength"] = pairs_df["Correlation"].abs()
                    st.markdown("#### Strongest relationships")
                    st.dataframe(pairs_df.sort_values("_strength", ascending=False).drop(columns="_strength").head(15), use_container_width=True, hide_index=True)
            else: st.info("At least two numeric columns are needed for correlation analysis.")

        with insight_tabs[3]:
            st.markdown("### Column-level profiles")
            profiles = []
            for col in df.columns:
                series = df[col]
                mode = series.mode(dropna=True)
                item = {"Column": col, "Type": str(series.dtype), "Filled": int(series.notna().sum()), "Missing": int(series.isna().sum()), "Unique": int(series.nunique(dropna=True)), "Unique (%)": round(series.nunique(dropna=True) / max(len(series), 1) * 100, 1)}
                if pd.api.types.is_numeric_dtype(series) and series.notna().any():
                    item.update({"Mean": round(float(series.mean()), 3), "Median": round(float(series.median()), 3), "Min": series.min(), "Max": series.max()})
                else:
                    item["Most common"] = str(mode.iloc[0])[:80] if not mode.empty else "—"
                profiles.append(item)
            profile_df = pd.DataFrame(profiles)
            st.dataframe(profile_df, use_container_width=True, hide_index=True)
            st.download_button("Download column profiles (CSV)", profile_df.to_csv(index=False).encode("utf-8"), "autoclean_column_profiles.csv", "text/csv")

    # 13. NO-KEY DATA ANALYST
    # ======================================================

    elif active_page == "AI Analyst":

        from autoclean.local_analyst import answer_question, build_brief

        st.markdown("## ✨ AI Data Analyst")
        st.caption("Private, no-key analysis. Answers are calculated locally from your uploaded dataset; no external AI service is called.")

        brief = build_brief(df)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Rows", f"{len(df):,}")
        k2.metric("Columns", f"{len(df.columns):,}")
        k3.metric("Missing cells", f"{int(df.isna().sum().sum()):,}")
        k4.metric("Numeric fields", f"{len(numeric_columns):,}")

        with st.container(border=True):
            st.markdown("### Dataset executive brief")
            for item in brief:
                st.markdown(f"- {item}")

        st.markdown("### Ask a question about your data")
        suggestions = [
            "Give me a complete summary",
            "Which columns have missing values?",
            "Show numerical statistics",
            "Find unusual values and outliers",
            "What are the strongest correlations?",
            "Show the most common values",
            "What should I clean first?"
        ]
        chosen = st.selectbox("Quick questions", ["Choose a question..."] + suggestions)
        question = st.text_input(
            "Your question",
            value="" if chosen == "Choose a question..." else chosen,
            placeholder="Example: Which product category has the most records?",
            key="local_analyst_question"
        )
        if st.button("Analyze dataset", type="primary"):
            if question.strip():
                st.session_state["local_analyst_answer"] = answer_question(df, question)
            else:
                st.warning("Enter a question or choose one from Quick questions.")

        if st.session_state.get("local_analyst_answer"):
            st.markdown("### Analyst response")
            st.markdown(st.session_state["local_analyst_answer"])
            st.caption("Method: deterministic Python/Pandas analysis. This is not a hosted large language model.")
        with st.expander("How does the no-key analyst work?"):
            st.write("The app computes answers directly from the uploaded dataset using Python and Pandas. It needs no API key, sends no dataset to an AI provider, and continues working without an internet connection after the app loads. It does not generate open-ended reasoning like ChatGPT; unsupported questions are identified rather than guessed.")


    # ======================================================
    # 14. LOCAL MACHINE LEARNING & STATISTICS
    # ======================================================

    elif page == "Forecasting Studio":

        from autoclean.model_lab import linear_forecast
        import math

        st.markdown("## Forecasting Studio")
        st.caption("Compare simple, transparent forecasting baselines with chronological holdout validation. No external AI API is used.")
        numeric = df.select_dtypes(include="number").columns.tolist()
        if not numeric:
            st.warning("This dataset has no numeric fields to forecast.")
        else:
            fc1, fc2, fc3 = st.columns([2, 1, 1])
            with fc1:
                target = st.selectbox("Metric to forecast", numeric, key="forecast_target")
            with fc2:
                horizon = st.slider("Forecast horizon (rows)", 1, 36, 6, key="forecast_horizon")
            with fc3:
                method = st.selectbox("Forecast method", ["Linear trend", "Moving average", "Seasonal naive"], key="forecast_method")
            series = pd.to_numeric(df[target], errors="coerce").replace([float("inf"), float("-inf")], pd.NA).dropna().reset_index(drop=True)
            season = 7
            if method == "Moving average":
                window = st.slider("Moving average window", 2, min(30, max(2, len(series) - 2)), min(5, max(2, len(series) - 2)), key="forecast_window")
            elif method == "Seasonal naive":
                season = st.slider("Season length (observations)", 2, min(30, max(2, len(series) // 2)), min(7, max(2, len(series) // 2)), key="forecast_season")
            a, b, d = st.columns(3)
            a.metric("Valid observations", f"{len(series):,}")
            b.metric("Missing / invalid", f"{len(df) - len(series):,}")
            d.metric("Method", method)
            if len(series) < 10:
                st.info("At least 10 valid observations are required for holdout validation and forecasting.")
            elif st.button("Run forecast", type="primary", key="run_forecast_studio"):
                try:
                    test_size = max(2, int(round(len(series) * 0.2)))
                    train, actual = series.iloc[:-test_size], series.iloc[-test_size:]

                    def make_forecast(values, steps):
                        values = pd.Series(values, dtype="float64").reset_index(drop=True)
                        if method == "Linear trend":
                            return linear_forecast(values, steps)["Forecast"].reset_index(drop=True)
                        if method == "Moving average":
                            baseline = float(values.tail(window).mean())
                            return pd.Series([baseline] * steps, dtype="float64")
                        if len(values) < season:
                            raise ValueError("Seasonal naive requires at least one complete season in the training data.")
                        repeated = values.iloc[-season:].reset_index(drop=True)
                        return pd.Series([float(repeated.iloc[i % season]) for i in range(steps)], dtype="float64")

                    validation = make_forecast(train, len(actual))
                    errors = actual.reset_index(drop=True) - validation
                    mae = float(errors.abs().mean())
                    rmse = math.sqrt(float((errors ** 2).mean()))
                    future_values = make_forecast(series, horizon)
                    future = pd.DataFrame({"Period": range(1, horizon + 1), "Forecast": future_values})
                    st.markdown("### Backtest results")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("MAE", f"{mae:,.4g}")
                    m2.metric("RMSE", f"{rmse:,.4g}")
                    m3.metric("Holdout rows", f"{test_size:,}")
                    history = pd.DataFrame({"Step": range(max(1, len(series)-199), len(series)+1), "Value": series.tail(200).to_numpy()})
                    history["Type"] = "Historical"
                    future_plot = pd.DataFrame({"Step": range(len(series)+1, len(series)+horizon+1), "Value": future["Forecast"].to_numpy()})
                    future_plot["Type"] = "Forecast"
                    combined = pd.concat([history, future_plot], ignore_index=True)
                    fig = px.line(combined, x="Step", y="Value", color="Type", markers=True, color_discrete_map={"Historical":"#64748b", "Forecast":"#004ac6"})
                    st.plotly_chart(style_chart(fig, height=420), use_container_width=True)
                    st.markdown("### Forecast values")
                    st.dataframe(future.round(4), use_container_width=True, hide_index=True)
                    st.download_button("Download forecast CSV", future.to_csv(index=False).encode("utf-8"), "autoclean_forecast.csv", "text/csv")
                    st.caption(f"Backtest: last {test_size} observations held out in chronological order. MAE and RMSE are measured on that holdout.")
                    st.warning("These are baseline forecasts, not seasonal decomposition or causal models. Forecasts are uncertain, and performance may change outside the observed data.")
                except Exception as error:
                    st.error(f"Forecast could not be generated: {error}")

    elif page == "Anomaly Detection":

        from autoclean.model_lab import flag_anomalies
        st.markdown("## Anomaly Detection")
        st.caption("Isolation Forest flags records that differ from selected numeric patterns. Flags are review candidates, not proof of errors.")
        numeric = df.select_dtypes(include="number").columns.tolist()
        if not numeric:
            st.warning("Anomaly detection requires at least one numeric column.")
        else:
            anomaly_cols = st.multiselect("Numeric fields to inspect", numeric, default=numeric[:min(4, len(numeric))], key="dedicated_anomaly_cols")
            contamination = st.slider("Expected anomaly proportion", 0.01, 0.20, 0.05, 0.01, key="dedicated_anomaly_rate")
            if st.button("Scan dataset", type="primary", key="run_dedicated_anomaly"):
                try:
                    flagged = flag_anomalies(df, anomaly_cols, contamination)
                    unusual = flagged[flagged["Anomaly"]]
                    x1, x2, x3 = st.columns(3)
                    x1.metric("Records scanned", f"{len(flagged):,}")
                    x2.metric("Potential anomalies", f"{len(unusual):,}")
                    x3.metric("Share flagged", f"{len(unusual) / max(len(flagged), 1) * 100:.1f}%")
                    fig = px.histogram(flagged, x="Anomaly score", color="Anomaly", nbins=30, color_discrete_map={True:"#c2414b", False:"#6699ee"})
                    st.plotly_chart(style_chart(fig), use_container_width=True)
                    st.markdown("### Highest anomaly scores")
                    st.dataframe(flagged.head(100), use_container_width=True, hide_index=True)
                    st.download_button("Download full anomaly review", flagged.to_csv(index=False).encode("utf-8"), "autoclean_anomaly_review.csv", "text/csv")
                    st.caption("Isolation Forest is sensitive to feature selection and the chosen expected anomaly proportion.")
                except Exception as error:
                    st.error(f"Anomaly scan could not be completed: {error}")

    elif active_page == "Model Lab":

        from autoclean.model_lab import (
            train_predictor, cluster_records, flag_anomalies,
            statistical_tests, linear_forecast
        )

        st.markdown("## 🧠 Model Lab")
        st.caption("Machine learning and statistical analysis run locally on this dataset. Results are exploratory, not guarantees.")

        numeric = df.select_dtypes(include="number").columns.tolist()
        usable_features = [c for c in df.columns if df[c].nunique(dropna=True) > 1]

        tab_model, tab_cluster, tab_anomaly, tab_stats = st.tabs(
            ["Predictive modelling", "Customer / record segments", "Anomaly detection", "Statistics & forecast"]
        )

        with tab_model:
            st.markdown("### Train a prediction model")
            if len(usable_features) < 2:
                st.info("At least two usable columns are required.")
            else:
                target = st.selectbox("What should the model predict?", usable_features, key="model_target")
                task = st.selectbox("Prediction type", ["auto", "regression", "classification"], format_func=lambda x: {"auto":"Automatic detection","regression":"Predict a number (regression)","classification":"Predict a category (classification)"}[x])
                if st.button("Train and evaluate model", type="primary"):
                    try:
                        result = train_predictor(df, target, task)
                        st.success(f"Model evaluated on {result['test_rows']:,} held-out rows")
                        st.metric("Evaluation", result["metric"])
                        st.caption(f"Training rows: {result['train_rows']:,} · Test rows: {result['test_rows']:,} · Fixed random seed: 42")
                        st.dataframe(result["preview"], use_container_width=True, hide_index=True)
                        if not result["importance"].empty:
                            st.markdown("#### Most influential input features")
                            st.dataframe(result["importance"], use_container_width=True, hide_index=True)
                        st.info("A hold-out score is a baseline, not proof of future performance. Check leakage, class balance and business context before using predictions.")
                    except Exception as error:
                        st.error(str(error))

        with tab_cluster:
            st.markdown("### Discover groups in your records")
            if len(numeric) < 1:
                st.info("Clustering requires numeric columns.")
            else:
                cluster_cols = st.multiselect("Numeric fields to use", numeric, default=numeric[:min(4, len(numeric))], key="cluster_cols")
                cluster_count = st.slider("Number of groups", 2, 8, 3)
                if st.button("Find segments"):
                    try:
                        segmented = cluster_records(df, cluster_cols, cluster_count)
                        st.success(f"Created {segmented['Cluster'].nunique()} exploratory segments")
                        st.dataframe(segmented.groupby("Cluster").mean(numeric_only=True).round(2), use_container_width=True)
                        st.download_button("Download segmented data", segmented.to_csv(index=False).encode("utf-8"), "autoclean_segments.csv", "text/csv")
                    except Exception as error:
                        st.error(str(error))

        with tab_anomaly:
            st.markdown("### Flag unusual records")
            if not numeric:
                st.info("Anomaly detection requires numeric columns.")
            else:
                anomaly_cols = st.multiselect("Fields to inspect", numeric, default=numeric[:min(4, len(numeric))], key="anomaly_cols")
                contamination = st.slider("Expected unusual-record share", 0.01, 0.20, 0.05, 0.01)
                if st.button("Detect anomalies"):
                    try:
                        flagged = flag_anomalies(df, anomaly_cols, contamination)
                        unusual = flagged[flagged["Anomaly"]]
                        st.metric("Flagged records", f"{len(unusual):,}")
                        st.dataframe(flagged.head(100), use_container_width=True, hide_index=True)
                        st.download_button("Download anomaly review", flagged.to_csv(index=False).encode("utf-8"), "autoclean_anomalies.csv", "text/csv")
                    except Exception as error:
                        st.error(str(error))

        with tab_stats:
            st.markdown("### Descriptive statistics and significance tests")
            if numeric:
                stat_col = st.selectbox("Numeric field", numeric, key="stat_col")
                group_options = ["No grouping"] + [c for c in df.columns if c != stat_col and df[c].nunique(dropna=True) <= 20]
                group_col = st.selectbox("Compare groups (optional)", group_options, key="stat_group")
                if st.button("Calculate statistics"):
                    try:
                        summary = statistical_tests(df, stat_col, None if group_col == "No grouping" else group_col)
                        st.json(summary)
                        if "p_value" in summary:
                            st.caption("A p-value is not the probability that a hypothesis is true. Interpret it with sample size, assumptions and practical effect size.")
                    except Exception as error:
                        st.error(str(error))
                st.divider()
                st.markdown("### Simple trend projection")
                periods = st.slider("Future periods", 1, 24, 6)
                if st.button("Generate trend projection"):
                    try:
                        forecast = linear_forecast(df[stat_col], periods)
                        st.dataframe(forecast, use_container_width=True, hide_index=True)
                        fig = px.line(forecast, x="Period", y="Forecast", markers=True, title="Linear trend projection")
                        st.plotly_chart(style_chart(fig), use_container_width=True)
                        st.caption("This is a simple linear trend baseline, not a seasonal or causal forecast. Use time-ordered data and validate against a holdout period.")
                    except Exception as error:
                        st.error(str(error))
            else:
                st.info("Statistics and trend projection require a numeric column.")


    # ======================================================
    # 14. EXPLORE CHARTS PAGE
    # ======================================================

    elif active_page == "Explore Charts":

        st.markdown("## 🖱️ Interactive Data Explorer")

        st.write(
            "Explore different chart types generated from your columns."
        )

        # Choose column

        selected_column = st.selectbox(
            "Choose a column to analyze",
            df.columns.tolist()
        )

        selected_dtype = str(df[selected_column].dtype)

        st.caption(
            f"Selected column: {selected_column} • Type: {selected_dtype}"
        )

        explore_col1, explore_col2 = st.columns(2)

        # Numeric selected

        if selected_column in numeric_columns:

            with explore_col1:

                fig = px.histogram(
                    df,
                    x=selected_column,
                    nbins=30,
                    color_discrete_sequence=["#6699EE"]
                )

                fig = style_chart(fig)

                show_chart(
                    explore_col1,
                    fig,
                    f"Histogram: {selected_column}",
                    "explore_histogram"
                )

            with explore_col2:

                fig = px.box(
                    df,
                    y=selected_column,
                    points="outliers",
                    color_discrete_sequence=["#14B8A6"]
                )

                fig = style_chart(fig)

                show_chart(
                    explore_col2,
                    fig,
                    f"Box Plot: {selected_column}",
                    "explore_boxplot"
                )

        # Categorical selected

        elif selected_column in categorical_columns:

            counts = (
                df[selected_column]
                .fillna("Missing")
                .astype(str)
                .value_counts()
                .head(30)
                .reset_index()
            )

            counts.columns = [
                selected_column,
                "Count"
            ]

            with explore_col1:

                fig = px.bar(
                    counts,
                    x=selected_column,
                    y="Count",
                    color_discrete_sequence=["#14B8A6"]
                )

                fig = style_chart(fig)

                show_chart(
                    explore_col1,
                    fig,
                    f"Category Counts: {selected_column}",
                    "explore_category",
                    filter_column=selected_column,
                    source_df=df
                )

            with explore_col2:

                fig = px.pie(
                    counts.head(12),
                    names=selected_column,
                    values="Count",
                    hole=0.5,
                    color_discrete_sequence=CHART_COLORS
                )

                fig = style_chart(fig)

                show_chart(
                    explore_col2,
                    fig,
                    f"Category Share: {selected_column}",
                    "explore_pie",
                    filter_column=selected_column,
                    source_df=df
                )

        # Date selected

        elif selected_column in date_columns:

            date_data = df[[selected_column]].copy()

            date_data[selected_column] = pd.to_datetime(
                date_data[selected_column],
                errors="coerce"
            )

            date_data = date_data.dropna()

            trend = (
                date_data
                .groupby(selected_column)
                .size()
                .reset_index(name="Records")
                .sort_values(selected_column)
            )

            with explore_col1:

                fig = px.line(
                    trend,
                    x=selected_column,
                    y="Records",
                    markers=True,
                    color_discrete_sequence=["#14B8A6"]
                )

                fig = style_chart(fig)

                show_chart(
                    explore_col1,
                    fig,
                    "Date Trend",
                    "explore_date_line"
                )

            with explore_col2:

                fig = px.area(
                    trend,
                    x=selected_column,
                    y="Records",
                    color_discrete_sequence=["#6699EE"]
                )

                fig = style_chart(fig)

                show_chart(
                    explore_col2,
                    fig,
                    "Area Trend",
                    "explore_date_area"
                )

        else:

            st.info(
                "This column has too many unique values or is not "
                "recognized as numeric, categorical, or date data."
            )

        st.divider()

        st.markdown("## 🔢 Quick Statistics")

        if selected_column in numeric_columns:

            st.dataframe(
                df[selected_column].describe().to_frame(),
                use_container_width=True
            )

        else:

            st.write("Unique values:", df[selected_column].nunique())

            st.write(
                "Missing values:",
                int(df[selected_column].isna().sum())
            )

            st.write(
                "Most frequent values:"
            )

            st.dataframe(
                df[selected_column]
                .value_counts(dropna=False)
                .head(20)
                .to_frame("Count"),
                use_container_width=True
            )


    # ======================================================
    # 14. DATA CLEANING PAGE
    # ======================================================

    elif active_page == "Data Cleaning":

        st.markdown("## 🧹 Data Cleaning Studio")

        col1, col2, col3 = st.columns(3)

        col1.metric("Total Rows", f"{total_rows:,}")
        col2.metric("Duplicates", f"{duplicate_count:,}")
        col3.metric("Missing Cells", f"{missing_count:,}")

        st.divider()

        st.markdown("### Cleaning Options")

        remove_duplicates = st.checkbox(
            "Remove duplicate rows",
            value=True
        )

        trim_spaces = st.checkbox(
            "Remove extra spaces from text",
            value=True
        )

        remove_empty_rows = st.checkbox(
            "Remove completely empty rows",
            value=True
        )

        fill_missing = st.checkbox(
            "Fill missing values with Unknown",
            value=False
        )

        if st.button("✨ Clean My Data", type="primary"):

            clean_df = df.copy()

            progress = st.progress(0, text="Starting cleaning...")

            if remove_duplicates:

                progress.progress(20, text="Removing duplicates...")
                time.sleep(0.25)
                clean_df = clean_df.drop_duplicates()

            if trim_spaces:

                progress.progress(45, text="Trimming extra spaces...")
                time.sleep(0.25)

                text_columns = clean_df.select_dtypes(
                    include=["object", "string"]
                ).columns

                for col in text_columns:

                    clean_df[col] = clean_df[col].str.strip()

            if remove_empty_rows:

                progress.progress(65, text="Removing empty rows...")
                time.sleep(0.25)

                clean_df = clean_df.dropna(how="all")

            if fill_missing:

                progress.progress(85, text="Filling missing values...")
                time.sleep(0.25)

                clean_df = clean_df.fillna("Unknown")

            progress.progress(100, text="Cleaning completed!")
            time.sleep(0.3)
            progress.empty()

            st.session_state["autoclean_result"] = clean_df
            st.session_state["autoclean_original"] = df.copy()

            st.success("Cleaning successfully completed!")

        # Display stored cleaning result

        if "autoclean_result" in st.session_state:

            clean_df = st.session_state["autoclean_result"]

            original_df = st.session_state.get(
                "autoclean_original",
                df
            )

            st.divider()

            st.markdown("## 📈 Before vs After")

            before_missing = int(original_df.isna().sum().sum())
            after_missing = int(clean_df.isna().sum().sum())

            before_duplicates = int(original_df.duplicated().sum())
            after_duplicates = int(clean_df.duplicated().sum())

            rows_removed = len(original_df) - len(clean_df)

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Rows Removed",
                rows_removed
            )

            col2.metric(
                "Duplicates",
                before_duplicates,
                f"{after_duplicates} remaining",
                delta_color="inverse"
            )

            col3.metric(
                "Missing Values",
                before_missing,
                f"{after_missing - before_missing} change",
                delta_color="inverse"
            )

            col4.metric(
                "Rows Remaining",
                len(clean_df)
            )

            # Comparison chart

            comparison = pd.DataFrame({
                "Stage": ["Before", "After"],
                "Duplicates": [
                    before_duplicates,
                    after_duplicates
                ],
                "Missing Values": [
                    before_missing,
                    after_missing
                ]
            })

            fig = px.bar(
                comparison,
                x="Stage",
                y=["Duplicates", "Missing Values"],
                barmode="group",
                color_discrete_sequence=[
                    "#14B8A6",
                    "#F5B971"
                ],
                text_auto=True
            )

            fig = style_chart(fig)

            show_chart(
                st.container(),
                fig,
                "Cleaning Comparison",
                "cleaning_comparison"
            )

            st.markdown("### ✨ Cleaned Dataset")

            st.dataframe(
                clean_df.head(100),
                use_container_width=True,
                hide_index=True
            )

            st.divider()

            st.markdown("### 📥 Download Your Cleaned Data")

            download_col1, download_col2 = st.columns(2)

            with download_col1:

                csv_data = clean_df.to_csv(
                    index=False
                ).encode("utf-8")

                st.download_button(
                    "📥 Download CSV",
                    data=csv_data,
                    file_name="cleaned_data.csv",
                    mime="text/csv",
                    use_container_width=True
                )

            with download_col2:

                excel_buffer = io.BytesIO()

                clean_df.to_excel(
                    excel_buffer,
                    index=False,
                    engine="openpyxl"
                )

                st.download_button(
                    "📥 Download Excel",
                    data=excel_buffer.getvalue(),
                    file_name="cleaned_data.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )


    # ======================================================
    # 15. QUALITY REPORT PAGE
    # ======================================================

    elif active_page == "Quality Report":

        st.markdown("## 🔍 Dataset Quality Report")

        col1, col2, col3 = st.columns(3)

        col1.metric("Completeness", f"{completeness:.1f}%")
        col2.metric("Missing Values", f"{missing_count:,}")
        col3.metric("Duplicate Rows", f"{duplicate_count:,}")

        st.divider()

        quality_report = pd.DataFrame({
            "Column": df.columns,
            "Data Type": df.dtypes.astype(str).values,
            "Missing Values": df.isna().sum().values,
            "Missing (%)": (
                df.isna().mean() * 100
            ).round(2).values,
            "Unique Values": df.nunique().values
        })

        st.markdown("### Column Analysis")

        st.dataframe(
            quality_report,
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        # Missing values chart

        st.markdown("### Missing Values by Column")

        missing_data = (
            df.isna().sum()
            .reset_index()
        )

        missing_data.columns = [
            "Column",
            "Missing Values"
        ]

        missing_data = missing_data[
            missing_data["Missing Values"] > 0
        ]

        if not missing_data.empty:

            fig = px.bar(
                missing_data,
                x="Column",
                y="Missing Values",
                text="Missing Values",
                color="Missing Values",
                color_continuous_scale=[
                    "#C7F0E8",
                    "#14B8A6",
                    "#087F68"
                ]
            )

            fig.update_layout(coloraxis_showscale=False)

            fig = style_chart(fig)

            show_chart(
                st.container(),
                fig,
                "Missing Data Analysis",
                "quality_missing"
            )

        else:

            st.success("🎉 No missing values found!")

        # Data types

        st.markdown("### Data Type Distribution")

        dtype_counts = (
            df.dtypes.astype(str)
            .value_counts()
            .reset_index()
        )

        dtype_counts.columns = [
            "Data Type",
            "Count"
        ]

        fig = px.pie(
            dtype_counts,
            names="Data Type",
            values="Count",
            hole=0.5,
            color_discrete_sequence=CHART_COLORS
        )

        fig = style_chart(fig)

        show_chart(
            st.container(),
            fig,
            "Column Data Types",
            "quality_dtype"
        )

        # Numerical statistics

        if numeric_columns:

            st.divider()

            st.markdown("### Numerical Statistics")

            st.dataframe(
                df[numeric_columns].describe().T,
                use_container_width=True
            )
