# AutoClean AI

**A local-first data cleaning and analytics workspace built with Streamlit, Pandas and Plotly.**

AutoClean AI helps you inspect messy datasets, understand data quality, explore patterns and prepare cleaned exports — without requiring a paid AI API key.

## Features

- **Dataset upload:** CSV and Excel (`.xlsx`) files.
- **Automatic overview:** row/column counts, missing values, duplicates and a quality score.
- **Interactive exploration:** charts, category drill-downs, date trends and numeric summaries.
- **Smart insights:** local statistical highlights, IQR outlier review, correlation heatmaps and column profiles.
- **Data cleaning:** duplicate removal, whitespace trimming, empty-row removal and optional missing-value filling.
- **Quality reporting:** column types, completeness, unique counts and numerical statistics.
- **Exports:** cleaned CSV/Excel, professional PDF quality reports and multi-sheet Excel analysis workbooks.
- **Local AI Analyst:** deterministic answers for common data questions, without API keys or data upload.
- **Predictive Model Lab:** local regression/classification with holdout evaluation, prediction preview and feature importance.
- **Forecasting Studio:** chronological holdout evaluation for linear trend, moving-average and seasonal-naive forecasts.
- **Anomaly Detection:** Isolation Forest review with downloadable flagged records.
- **Statistical Analysis:** descriptive profiles, Welch t-test / ANOVA group comparisons and correlations.
- **AI Data Scientist:** local deterministic dataset briefing and guided analysis questions.

## Run locally

Python 3.12 or newer is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit (normally http://localhost:8501).

## Run tests

```powershell
pip install -r requirements-dev.txt
pytest -q
python -m compileall -q app.py autoclean
```

## Deployment

Deploy this repository on Streamlit Community Cloud:
1. Connect the GitHub repository.
2. Select branch `main`.
3. Set the main file path to `app.py`.
4. Deploy.

The app does not require secrets or paid model credentials for its core functionality.

## Privacy and limitations

Uploaded data is processed by the running Streamlit app. Do not upload confidential or regulated information to a hosted deployment unless you have reviewed that hosting provider's data handling terms. Statistical outlier flags indicate records worth reviewing; they do not prove a value is erroneous. Always review cleaning choices before using the exported data.

## Project structure

- `app.py` — Streamlit user interface and interactive analytics.
- `autoclean/` — reusable dataset loading, cleaning and quality-reporting engine.
- `tests/` — automated regression tests.
- `samples/` — sample CSV and Excel datasets.
