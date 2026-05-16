# FinSight – Bank Statement Analyzer

An AI-powered bank statement analyzer. Upload your bank statement and get instant financial insights, spending breakdowns, risk assessment, and loan eligibility analysis.


## What it does

- Extracts and structures transactions from uploaded statements using Gemini LLM
- Categorizes spending (Food, Travel, Shopping, Utilities, etc.)
- Detects recurring and suspicious transactions
- Calculates an AML Risk Score (0–100) based on 9 weighted factors
- Generates a written financial analysis with savings recommendations
- Visualizes monthly balance trends, inflow/outflow, and category breakdowns


## Tech Stack

- **Frontend** — Streamlit
- **AI** — Google Gemini 2.0 Flash via LangChain
- **Charts** — Plotly
- **OCR** — Tesseract
