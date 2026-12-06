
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
.stApp {
    background: #F4F7FB;
    color: #263449;
}

[data-testid="stSidebar"] {
    background: #FFFFFF;
    border-right: 1px solid #E4EAF2;
}

.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2rem;
}

h1, h2, h3, h4 {
    color: #1E293B !important;
}

div[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #E3EAF2;
    padding: 18px;
    border-radius: 15px;
    box-shadow: 0 4px 15px rgba(30, 41, 59, 0.04);
    transition: all 0.25s ease;
    animation: appear 0.5s ease;
}

div[data-testid="stMetric"]:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 20px rgba(30, 41, 59, 0.08);
}

div[data-testid="stMetricValue"] {
    color: #0D9D87 !important;
}

.stButton button {
    background: #14B8A6;
    color: white;
    border-radius: 10px;
    border: 0;
    font-weight: 600;
    transition: all 0.2s ease;
}

.stButton button:hover {
    background: #0E9788;
    color: white;
    transform: translateY(-2px);
}

div[data-testid="stPlotlyChart"] {
    background: #FFFFFF;
    border: 1px solid #E5EAF1;
    border-radius: 14px;
    padding: 8px;
    animation: appear 0.5s ease;
}

div[data-testid="stDataFrame"] {
    background: #FFFFFF;
    border-radius: 12px;
}

div[data-testid="stFileUploader"] {
    background: #FFFFFF;
    border: 1px dashed #B9C9D9;
    border-radius: 12px;
    padding: 10px;
}

@keyframes appear {
    from {
        opacity: 0;
        transform: translateY(8px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

hr {
    border-color: #E2E8F0;
}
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
            "Overview",
            "Explore Charts",
            "Insights",
            "Data Cleaning",
            "Quality Report"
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

    if page == "Overview":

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
    # 12. EXPLORE CHARTS PAGE
    # ======================================================

    elif page == "Explore Charts":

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
    # 13. DATA CLEANING PAGE
    # ======================================================

    elif page == "Data Cleaning":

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
    # 14. QUALITY REPORT PAGE
    # ======================================================

    elif page == "Quality Report":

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
