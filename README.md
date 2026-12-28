# DEVA AI 
https://deva-ai-ddnodcixg8vmrdxzwndqwt.streamlit.app

**Explore · Visualize · Analyze**

DEVA AI is an interactive data analysis application built with Streamlit. It helps users upload tabular datasets, inspect data quality, prepare features, explore patterns, evaluate predictive models, and review AI-assisted interpretations in a minimal, dark interface.

## Features

- **CSV and Excel ingestion:** Upload `.csv` or `.xlsx` datasets and inspect column profiles, missing values, and duplicates.
- **Data preparation:** Clean records, handle missing values, choose an outlier policy (`Keep` or `Clip`), and prepare model-ready features.
- **Exploratory analysis:** Review statistics, distributions, relationships, and visualizations.
- **Predictive evaluation:** Run classification or regression when an appropriate target and sufficient data are available, with baseline comparisons where supported.
- **AI-assisted insights:** Generate explanatory reports using the configured NVIDIA model when API access is available.
- **Execution modes:** Use CrewAI-coordinated agents or direct Python processing, with recorded stage activity.
- **Results and exports:** Explore findings and download cleaned CSV, Markdown reports (when available), and structured JSON results.
- **Obsidian UI:** A restrained dark design with responsive navigation and subtle pink-purple accents.

## Application navigation

- **Analyse:** Upload, configure, run, and explore an analysis.
- **About:** Learn about the processing architecture.
- **Sessions:** Review the current analysis session.
- **Settings:** Manage available execution options.

> Sessions refers to the current application session; persistent user accounts or historical session storage are not claimed.

## Technology

- Python and Streamlit
- Pandas and data-processing / machine-learning libraries specified in `requirements.txt`
- Plotly for interactive charts
- CrewAI for agent orchestration
- NVIDIA API for optional AI-generated interpretations

## Run locally

### 1. Get the source code

Download or clone this repository, then open the project root (the directory containing `streamlit_app.py`) in a terminal.

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

**Windows PowerShell**

```powershell
.venv\Scripts\Activate.ps1
```

**Windows Git Bash**

```bash
source .venv/Scripts/activate
```

**macOS / Linux**

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure credentials (optional)

AI features require a valid NVIDIA API credential. Configure the variable expected by your installed application settings (for example, `NVIDIA_API_KEY`) in your local environment or Streamlit secrets. Never commit keys to the repository.

Without AI credentials, use direct processing where supported; AI-generated interpretations may be unavailable.

### 5. Start the application

```bash
python -m streamlit run streamlit_app.py
```

Open the local URL displayed in your terminal (usually `http://localhost:8501`).

## Quick test

1. Upload a CSV or XLSX file.
2. Review the dataset profile and select a meaningful target, or leave it unset for exploratory analysis.
3. Choose an outlier policy and execution mode.
4. Run the analysis and inspect the charts, metrics, agent activity, and report.
5. Test the available downloads.

**Example test datasets:** Titanic `train.csv` with target `Survived`, House Prices `train.csv` with target `SalePrice`, and Telco Customer Churn with target `Churn`.

Avoid treating identifier columns (such as `order_id`) as prediction targets. A perfect score can also signal leakage: for example, retail `Total Amount` may be calculated directly from `Quantity × Price per Unit`.

## Tests

```bash
python -m pytest tests -q
```

The most recently reported local test run passed **40 tests**. This is a local result, not a claim that the cloud deployment has been validated.

## Deploy on Streamlit Community Cloud

1. Push the project to a GitHub repository with `streamlit_app.py` at the root.
2. Ensure `requirements.txt` contains all runtime dependencies.
3. Open [Streamlit Community Cloud](https://share.streamlit.io/) and create an app from the repository.
4. Select the branch and set the main file path to `streamlit_app.py`.
5. Configure a compatible Python version and any required secrets in the app's settings.
6. Deploy, inspect the logs, and test uploads, navigation, charts, reports, and downloads on the live app.

### Security and data handling

Do **not** commit:

- `.env`, `.streamlit/secrets.toml`, API keys, or credentials
- `.venv/`, caches, or local build artifacts
- Uploaded datasets, generated reports, or run output directories
- Sensitive or personal data without permission

Streamlit Community Cloud is not a private data vault. Use non-sensitive sample datasets for public demonstrations and review your application's storage and retention behavior before accepting real user data.

## Limitations

- Predictive metrics depend on dataset size, data quality, target choice, and evaluation configuration.
- Feature importance is not proof of causation.
- AI-generated narratives should be checked against the underlying computed evidence.
- Availability of AI reports depends on API configuration and service access.
- The app's upload limit is configured separately from this README; check `.streamlit/config.toml` and hosting limits.

---
