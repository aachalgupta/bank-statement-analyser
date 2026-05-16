import streamlit as st
import os
import tempfile
import logging
import json
import re
import asyncio
import nest_asyncio
from datetime import datetime, timedelta

import plotly.express as px
import plotly.graph_objects as go
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from PIL import Image
from pypdf import PdfReader
import io
import msoffcrypto
import pytesseract
import docx2txt
import pandas as pd
import numpy as np

nest_asyncio.apply()
logging.basicConfig(level=logging.INFO)
load_dotenv()

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="FinSight – Bank Statement Analyzer",
    page_icon="₹",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global styles ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,300&display=swap');

:root {
    --bg:        #0d0f14;
    --surface:   #13161e;
    --surface2:  #1a1e2a;
    --border:    #242836;
    --accent:    #f97316;
    --accent2:   #fb923c;
    --text:      #e8eaf0;
    --muted:     #6b7280;
    --green:     #22c55e;
    --red:       #ef4444;
    --blue:      #3b82f6;
    --gold:      #f59e0b;
}

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
    background-color: var(--bg) !important;
    color: var(--text) !important;
}

/* Hide default streamlit chrome */
#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 2rem 2.5rem 4rem !important; max-width: 1400px; }

/* ── SIDEBAR ── */
[data-testid="stSidebar"] {
    background: var(--surface) !important;
    border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebar"] * { color: var(--text) !important; }

/* ── HERO HEADER ── */
.hero {
    display: flex;
    align-items: center;
    gap: 1.2rem;
    padding: 2.5rem 0 1rem;
    border-bottom: 1px solid var(--border);
    margin-bottom: 2rem;
}
.hero-icon {
    font-size: 3rem;
    background: linear-gradient(135deg, var(--accent), var(--gold));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    line-height: 1;
}
.hero-title {
    font-family: 'Syne', sans-serif;
    font-size: 2.4rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    background: linear-gradient(135deg, #fff 40%, var(--accent));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    line-height: 1.1;
    margin: 0;
}
.hero-sub {
    font-size: 0.9rem;
    color: var(--muted);
    margin: 0.3rem 0 0;
    font-style: italic;
}

/* ── SECTION HEADING ── */
.section-heading {
    font-family: 'Syne', sans-serif;
    font-size: 1.1rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--accent);
    margin: 2rem 0 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}
.section-heading::after {
    content: '';
    flex: 1;
    height: 1px;
    background: var(--border);
    margin-left: 0.5rem;
}

/* ── METRIC CARDS ── */
.cards-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 1rem;
    margin-bottom: 2rem;
}
.metric-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.25rem 1.4rem;
    transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease;
    position: relative;
    overflow: hidden;
}
.metric-card::before {
    content: '';
    position: absolute;
    inset: 0;
    background: linear-gradient(135deg, rgba(249,115,22,.08), transparent 60%);
    opacity: 0;
    transition: opacity .18s;
}
.metric-card:hover { transform: translateY(-4px); border-color: var(--accent); box-shadow: 0 8px 28px rgba(249,115,22,.15); }
.metric-card:hover::before { opacity: 1; }
.metric-card .mc-label {
    font-size: 0.72rem;
    font-weight: 500;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 0.5rem;
}
.metric-card .mc-value {
    font-family: 'Syne', sans-serif;
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--text);
    line-height: 1.1;
}
.metric-card .mc-value.accent  { color: var(--accent); }
.metric-card .mc-value.green   { color: var(--green); }
.metric-card .mc-value.red     { color: var(--red); }
.metric-card .mc-value.gold    { color: var(--gold); }

/* ── AML BADGE ── */
.aml-badge {
    display: block;
    align-items: center;
    gap: 0.4rem;
    padding: 0.25rem 0.75rem;
    border-radius: 99px;
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.05em;
    margin-top: 0.4rem;
}
.aml-low    { background: rgba(34,197,94,.15);  color: var(--green); border: 1px solid rgba(34,197,94,.3); }
.aml-medium { background: rgba(245,158,11,.15); color: var(--gold);  border: 1px solid rgba(245,158,11,.3); }
.aml-high   { background: rgba(239,68,68,.15);  color: var(--red);   border: 1px solid rgba(239,68,68,.3); }

/* ── CHART WRAPPER ── */
.chart-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    padding: 1.5rem;
    margin-bottom: 1.5rem;
}

/* ── ANALYSIS BOX ── */
.analysis-box {
    background: var(--surface);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    border-radius: 12px;
    padding: 1.75rem 2rem;
    line-height: 1.75;
    font-size: 0.95rem;
}
.analysis-box h1, .analysis-box h2, .analysis-box h3 {
    font-family: 'Syne', sans-serif;
    color: var(--accent2);
    margin-top: 1.2rem;
}
.analysis-box strong { color: var(--text); }
.analysis-box ul { padding-left: 1.2rem; }
.analysis-box li { margin-bottom: 0.4rem; color: #c4c9d4; }

/* ── DATAFRAME ── */
[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; }

/* ── RADIO / FILTER PILLS ── */
.stRadio > div { gap: 0.5rem !important; flex-wrap: wrap; }
.stRadio label {
    background: var(--surface2) !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    padding: 0.35rem 1rem !important;
    cursor: pointer;
    transition: all .15s;
    font-size: 0.88rem !important;
}
.stRadio label:hover { border-color: var(--accent) !important; }

/* ── UPLOAD AREA ── */
[data-testid="stFileUploader"] {
    background: var(--surface) !important;
    border: 1.5px dashed var(--border) !important;
    border-radius: 12px !important;
    padding: 1rem !important;
}

/* ── ALERT / WARNING ── */
.stAlert { border-radius: 10px !important; }

/* ── DOWNLOAD BUTTON ── */
.stDownloadButton > button {
    background: linear-gradient(135deg, var(--accent), var(--gold)) !important;
    color: #000 !important;
    font-weight: 700 !important;
    border: none !important;
    border-radius: 8px !important;
    padding: 0.5rem 1.5rem !important;
    font-family: 'Syne', sans-serif !important;
    letter-spacing: 0.03em !important;
}
.stDownloadButton > button:hover { opacity: 0.88 !important; }

/* plotly chart bg match */
.js-plotly-plot .plotly { border-radius: 12px; }
</style>
""", unsafe_allow_html=True)

# ── Tesseract path (Windows) ────────────────────────────────────────────────────
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ── Validate & load LLM ────────────────────────────────────────────────────────
gemini_api_key = os.getenv("GEMINI_API_KEY")
if not gemini_api_key:
    st.error("⚠️  `GEMINI_API_KEY` not found in your `.env` file. Please add it and restart.")
    st.stop()

llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    google_api_key=gemini_api_key,
    temperature=0,
)

# ── Plotly theme helper ─────────────────────────────────────────────────────────
PLOTLY_LAYOUT = dict(
    paper_bgcolor="#13161e",
    plot_bgcolor="#13161e",
    font=dict(family="DM Sans", color="#e8eaf0"),
    colorway=["#f97316","#fb923c","#fbbf24","#34d399","#60a5fa","#a78bfa","#f472b6"],
    margin=dict(l=10, r=10, t=40, b=10),
    xaxis=dict(gridcolor="#242836", linecolor="#242836"),
    yaxis=dict(gridcolor="#242836", linecolor="#242836"),
    legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor="#242836"),
)

def apply_theme(fig):
    fig.update_layout(**PLOTLY_LAYOUT)
    return fig

# ── Prompts ─────────────────────────────────────────────────────────────────────
financial_prompt = ChatPromptTemplate.from_template("""
You are analyzing a bank statement and structuring each transaction into strict JSON.

**JSON format:**
{{
    "transactions":[{{
        "date": "YYYY-MM-DD",
        "amount": 0.0,
        "balance_remaining": 0.0,
        "transaction_type": "Credit|Debit",
        "description": "one or two word description",
        "category": "str"
    }}]
}}

**Rules:**
- "date": YYYY-MM-DD. Infer format by observing multiple dates in the document.
- "amount": absolute positive number, no commas.
- "balance_remaining": balance after transaction.
- "transaction_type": exactly "Credit" or "Debit".
- "description": short label present in the document.
- "category": one of — Travel, Groceries, Food&Dining, Shopping, Rent, Medical, Utilities,
  Movies&Entertainment, Fuel&Transportation, Credit Card Payment, Investment, Salary, Refund, Others.
  Never leave blank.

Do NOT merge, skip, or summarise transactions.
Return ONLY a valid JSON object — no markdown fences, no extra text.

<context>{context}</context>
""")

analysis_prompt = ChatPromptTemplate.from_template("""
You are a senior financial advisor reviewing Indian bank transactions. Avoid mentioning any currency symbol.

# Financial Behaviour Analysis
1. Identify income sources (Salary, freelance credits, etc.).
2. Classify spending — Essential vs Discretionary.
3. Detect recurring credits/debits.

# Risk Indicators
- Flag high-risk spending (gambling, liquor, tobacco keywords).
- Flag excessive discretionary spending (>50% of inflow).
- Flag suspicious transactions (unusually large or repeated amounts in short windows).

# Loan Eligibility
- Eligible: stable income, discretionary <30% of inflow, no risks.
- Partially Eligible: discretionary 30–50%, manageable expenses.
- Not Eligible: discretionary >50%, unstable income, or risk indicators.

# Financial Health Recommendations
- General savings tips.
- Weekday vs weekend specific advice.
- Tips to improve credit score.

# Suspicious & Recurring Transactions
- List recurring transactions with pattern description.
- List suspicious transactions with reason.

Use markdown formatting with clear headings. Be concise and actionable.

<context>{context}</context>
""")

# ── AML Risk Score ──────────────────────────────────────────────────────────────
def calculate_aml_risk_score(df: pd.DataFrame) -> int:
    if df.empty:
        return 0

    # Ensure flag column exists
    if "flag" not in df.columns:
        df = df.copy()
        df["flag"] = "None"

    weights = {
        "high_amount":          0.15,
        "frequent_transactions":0.12,
        "high_risk_categories": 0.18,
        "weekend_transactions": 0.07,
        "balance_fluctuations": 0.13,
        "rapid_inflow_outflow": 0.13,
        "cash_transactions":    0.08,
        "anomaly_detection":    0.07,
        "recurring_suspicious": 0.07,
    }
    # weights sum = 1.00

    scores = {k: 0 for k in weights}
    high_risk_kw = ["casino", "bet", "gambling", "luxury", "jewelry",
                    "nightclub", "bar", "liquor", "tobacco"]

    # 1. High amounts
    thresh = df["amount"].quantile(0.90)
    scores["high_amount"] = min(100, len(df[df["amount"] > thresh]) * 20)

    # 2. Frequent same-amount transactions on consecutive days
    dfc = df.sort_values("date").copy()
    dfc["date_diff"]   = dfc["date"].diff().dt.days
    dfc["same_amount"] = dfc["amount"].eq(dfc["amount"].shift())
    freq = dfc[(dfc["date_diff"] <= 1) & dfc["same_amount"]]
    scores["frequent_transactions"] = min(100, len(freq) * 20)

    # 3. High-risk categories
    pattern = "|".join(high_risk_kw)
    hr = df[df["category"].str.lower().str.contains(pattern, na=False)]
    scores["high_risk_categories"] = min(100, len(hr) * 20)

    # 4. Weekend transactions
    scores["weekend_transactions"] = min(100, df["is_weekend"].sum() * 10)

    # 5. Balance fluctuations
    mx, mn = df["balance_remaining"].max(), df["balance_remaining"].min()
    if mx > 0:
        scores["balance_fluctuations"] = int(((mx - mn) / mx) * 100)

    # 6. Rapid inflow→outflow within 3 days
    rapid = 0
    rows = dfc.reset_index(drop=True)
    for i in range(len(rows) - 1):
        if (rows.iloc[i]["transaction_type"].lower() == "credit" and
                rows.iloc[i+1]["transaction_type"].lower() == "debit"):
            if abs((rows.iloc[i+1]["date"] - rows.iloc[i]["date"]).days) <= 3:
                rapid += 1
    scores["rapid_inflow_outflow"] = min(100, rapid * 25)

    # 7. Cash transactions
    cash_kw = ["atm", "cash", "withdrawal", "deposit"]
    cash = df[df["description"].str.lower().str.contains("|".join(cash_kw), na=False)]
    scores["cash_transactions"] = min(100, len(cash) * 20)

    # 8. Anomaly detection (z-score > 3)
    std = df["amount"].std()
    if std > 0:
        z = np.abs((df["amount"] - df["amount"].mean()) / std)
        scores["anomaly_detection"] = min(100, len(df[z > 3]) * 20)

    # 9. Recurring + high-risk
    rec_hr = df[
        df["flag"].str.contains("Recurring", na=False) &
        df["category"].str.lower().str.contains(pattern, na=False)
    ]
    scores["recurring_suspicious"] = min(100, len(rec_hr) * 25)

    total = sum(scores[k] * weights[k] for k in weights)
    return min(100, max(0, int(total)))


def aml_label(score: int):
    if score < 35:
        return "low",    "🟢 Low Risk"
    elif score < 65:
        return "medium", "🟡 Moderate Risk"
    else:
        return "high",   "🔴 High Risk"

# ── Transaction helpers ─────────────────────────────────────────────────────────
CATEGORY_KEYWORDS = {
    "Travel":               ["irctc", "uber", "ola", "travel", "makemytrip", "uts", "railway", "metro", "bus", "flight", "ticket"],
    "Food&Dining":          ["swiggy", "zomato", "restaurant", "dining", "eatery", "cafe", "buffet", "dominos", "pizza", "kfc", "mcdonalds", "starbucks", "ccd", "barista", "coffee"],
    "Groceries":            ["grocery", "blinkit", "bigbasket", "fresh", "big bazaar", "dmart", "grofers", "reliance fresh", "spencers", "nilgiris"],
    "Shopping":             ["amazon", "flipkart", "shopping", "myntra", "snapdeal", "pantaloons", "zudio", "westside", "lifestyle", "shoppers stop", "zara", "bata", "h&m"],
    "Movies&Entertainment": ["netflix", "bookmyshow", "entertainment", "hotstar", "prime", "zee5", "sonyliv", "disney", "imagica"],
    "Utilities":            ["electricity", "water", "internet", "utility", "maintenance", "society", "housekeeping"],
    "Fuel&Transportation":  ["petrol", "fuel", "diesel", "cng", "gas station"],
    "Credit Card Payment":  ["cred", "credit card", "emi", "loan", "interest"],
    "Investment":           ["zerodha", "investment", "nps", "mutual fund", "shares", "stock"],
    "Medical":              ["pharmacy", "hospital", "clinic", "doctor", "apollo", "medplus", "1mg", "netmeds"],
    "Rent":                 ["rent", "lease", "landlord", "pg", "hostel"],
}


def refine_tagging(transactions: list) -> list:
    for t in transactions:
        desc = t.get("description", "").lower()
        amt  = float(t.get("amount", 0) or 0)
        ttype = t.get("transaction_type", "Debit").lower()
        # keep LLM category as starting point
        tag = t.get("category", "Others")

        if ttype == "credit" and amt > 0:
            if re.search(r"\b(salary|payroll|wages|employer|paycheck)\b", desc, re.I):
                tag = "Salary"
            elif re.search(r"\b(refund|rev|return)\b", desc, re.I):
                tag = "Refund"
            else:
                for cat, kws in CATEGORY_KEYWORDS.items():
                    if any(k in desc for k in kws):
                        tag = cat
                        break
        elif ttype == "debit" and amt > 0:
            for cat, kws in CATEGORY_KEYWORDS.items():
                if any(k in desc for k in kws):
                    tag = cat
                    break

        t["tag"] = tag
        t["transaction_type"] = ttype.capitalize()
    return transactions


def flag_recurring_transactions(transactions: list) -> list:
    """Flag weekly / monthly recurring transactions with ±5% amount tolerance."""
    for t in transactions:
        t.setdefault("flag", "None")

    dated = []
    for t in transactions:
        ds = t.get("date", "")
        if re.match(r"\d{4}-\d{2}-\d{2}", ds):
            try:
                dated.append((t, datetime.strptime(ds, "%Y-%m-%d")))
            except ValueError:
                pass

    recurring_keys: dict = {}
    for i, (t1, d1) in enumerate(dated):
        for t2, d2 in dated[i+1:]:
            delta = abs((d2 - d1).days)
            a1, a2 = float(t1["amount"]), float(t2["amount"])
            # ±5% tolerance
            if a1 == 0:
                continue
            if abs(a1 - a2) / a1 <= 0.05 and t1["transaction_type"] == t2["transaction_type"]:
                key = (round(a1, -1), t1["transaction_type"])
                if 6 <= delta <= 8:
                    recurring_keys[key] = "Weekly Recurring"
                elif 28 <= delta <= 31:
                    recurring_keys[key] = "Monthly Recurring"

    for t in transactions:
        a = float(t.get("amount", 0))
        key = (round(a, -1), t["transaction_type"])
        label = recurring_keys.get(key)
        if label:
            t["flag"] = label if t["flag"] == "None" else f"{t['flag']}, {label}"
    return transactions


def flag_weekend_spending(transactions: list):
    weekend_spend = weekday_spend = 0.0
    for t in transactions:
        try:
            d = datetime.strptime(t["date"], "%Y-%m-%d")
        except (ValueError, KeyError):
            t["is_weekend"] = False
            continue
        is_w = d.weekday() >= 5
        t["is_weekend"] = is_w
        if t["transaction_type"].lower() == "debit":
            label = "Weekend Spending" if is_w else "Weekday Spending"
            t["flag"] = label if t["flag"] == "None" else f"{t['flag']}, {label}"
            if is_w:
                weekend_spend += float(t.get("amount", 0))
            else:
                weekday_spend += float(t.get("amount", 0))
    return transactions, weekend_spend, weekday_spend


def flag_high_risk(transactions: list) -> list:
    hr_kw = ["casino", "bet", "gambling", "luxury", "jewelry", "nightclub", "bar", "liquor", "tobacco"]
    for t in transactions:
        if any(k in t.get("category", "").lower() for k in hr_kw):
            t["flag"] = "High Risk" if t["flag"] == "None" else f"{t['flag']}, High Risk"
    return transactions

# ── File parsing ────────────────────────────────────────────────────────────────
def parse_file(file, ext: str) -> list:
    with tempfile.NamedTemporaryFile(delete=False, suffix=f".{ext}") as tmp:
        tmp.write(file.read())
        tmp_path = tmp.name

    docs = []
    try:
        if ext == "pdf":
            reader = PdfReader(tmp_path)
            if reader.is_encrypted:
                pw = st.sidebar.text_input("🔒 PDF Password", type="password", key="pdf_pw")
                if not pw:
                    st.warning("Please enter the PDF password in the sidebar.")
                    st.stop()
                if not reader.decrypt(pw):
                    st.sidebar.error("Incorrect password.")
                    st.stop()
            docs = [Document(page_content=p.extract_text() or "") for p in reader.pages]

        elif ext == "txt":
            docs = [Document(page_content=open(tmp_path, encoding="utf-8").read())]

        elif ext == "docx":
            docs = [Document(page_content=docx2txt.process(tmp_path))]

        elif ext in ("jpg", "jpeg", "png"):
            docs = [Document(page_content=pytesseract.image_to_string(Image.open(tmp_path)))]

        elif ext == "xlsx":
            with open(tmp_path, "rb") as f:
                of = msoffcrypto.OfficeFile(f)
                if of.is_encrypted():
                    pw = st.sidebar.text_input("🔒 Excel Password", type="password", key="xl_pw")
                    if not pw:
                        st.warning("Please enter the Excel password in the sidebar.")
                        st.stop()
                    try:
                        buf = io.BytesIO()
                        of.load_key(password=pw)
                        of.decrypt(buf)
                        df = pd.read_excel(buf)
                    except Exception as e:
                        st.sidebar.error(f"Decryption failed: {e}")
                        st.stop()
                else:
                    df = pd.read_excel(tmp_path)
            docs = [Document(page_content=df.to_string())]

        elif ext == "csv":
            df = pd.read_csv(tmp_path)
            docs = [Document(page_content=df.to_string())]

    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass

    return docs

# ── LLM async helpers ───────────────────────────────────────────────────────────
MAX_CONCURRENT = 3   # semaphore — keeps us inside paid-tier RPM safely
INTER_CALL_DELAY = 1  # seconds between calls (politeness)

async def call_llm(sem: asyncio.Semaphore, chunk_text: str) -> dict:
    async with sem:
        prompt = financial_prompt.format(context=chunk_text)
        try:
            resp = await llm.ainvoke(prompt)
        except Exception as e:
            logging.warning(f"LLM call failed: {e}")
            return {}
        await asyncio.sleep(INTER_CALL_DELAY)
        raw = resp.content.strip().strip("```json").strip("```").strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logging.warning("JSON decode failed for chunk")
            return {}


async def process_all_chunks(chunks: list) -> dict:
    sem = asyncio.Semaphore(MAX_CONCURRENT)
    tasks = [call_llm(sem, " ".join(c)) for c in chunks]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    combined = {"transactions": []}
    for r in results:
        if isinstance(r, dict) and "transactions" in r:
            combined["transactions"].extend(r["transactions"])
    return combined


async def analyze_with_llm(data: dict) -> str:
    prompt = analysis_prompt.format(context=json.dumps(data, indent=2))
    try:
        resp = await llm.ainvoke(prompt)
        return resp.content
    except Exception as e:
        return f"Analysis failed: {e}"

# ── Chart helpers ───────────────────────────────────────────────────────────────
def pie_chart(df, names, values, title):
    fig = px.pie(df, names=names, values=values, title=title, hole=0.42)
    fig.update_traces(textposition="inside", textinfo="percent+label",
                      marker=dict(line=dict(color="#0d0f14", width=2)))
    return apply_theme(fig)


def bar_chart(df, x, y, color, title, barmode="group"):
    fig = px.bar(df, x=x, y=y, color=color, barmode=barmode, title=title)
    fig.update_traces(marker_line_width=0)
    return apply_theme(fig)

# ═══════════════════════════════════════════════════════════════════════════════
# UI
# ═══════════════════════════════════════════════════════════════════════════════

# Hero header
st.markdown("""
<div class="hero">
  <div class="hero-icon">₹</div>
  <div>
    <p class="hero-title">FinSight</p>
    <p class="hero-sub">Bank Statement Analyzer &nbsp;·&nbsp; AI-powered financial insights for India</p>
  </div>
</div>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.markdown("### 📂 Upload Statement")
    file = st.file_uploader(
        "Supported: PDF, XLSX, CSV, DOCX, JPG, PNG",
        type=["pdf", "txt", "docx", "jpg", "jpeg", "png", "xlsx", "csv"],
    )
    st.markdown("---")
    st.markdown(
        "<small style='color:#6b7280'>Upload last 3 months of statements for best results.</small>",
        unsafe_allow_html=True,
    )

# ── Main flow ───────────────────────────────────────────────────────────────────
if not file:
    st.markdown("""
    <div style="text-align:center; padding: 5rem 2rem; color: #6b7280;">
      <div style="font-size:4rem; margin-bottom:1rem">📄</div>
      <div style="font-family:'Syne',sans-serif; font-size:1.3rem; color:#9ca3af; font-weight:600">
        Upload a bank statement to get started
      </div>
      <div style="margin-top:.5rem; font-size:.9rem">
        Supports PDF · Excel · CSV · Word · Images (OCR)
      </div>
    </div>
    """, unsafe_allow_html=True)
    st.stop()

# ── New file? Clear cache ───────────────────────────────────────────────────────
if st.session_state.get("last_file") != file.name:
    for k in ["last_file", "combined_json", "analysis_result", "document_texts"]:
        st.session_state.pop(k, None)
    st.session_state["last_file"] = file.name

ext = file.name.rsplit(".", 1)[-1].lower()

# ── Parse ───────────────────────────────────────────────────────────────────────
with st.spinner("Reading document…"):
    docs = parse_file(file, ext)

if not docs:
    st.error("No content could be extracted from the file.")
    st.stop()

# ── Chunk ───────────────────────────────────────────────────────────────────────
splitter = RecursiveCharacterTextSplitter(chunk_size=4000, chunk_overlap=200)
split_docs = splitter.split_documents(docs)
texts = [d.page_content for d in split_docs if d.page_content.strip()]
if not texts:
    st.error("No text found after chunking.")
    st.stop()
st.session_state.setdefault("document_texts", texts)

# ── LLM: extract transactions ───────────────────────────────────────────────────
if "combined_json" not in st.session_state:
    chunks = [texts[i:i+1] for i in range(len(texts))]
    with st.spinner("Analyzing your statement… this may take a moment."):
        loop = asyncio.get_event_loop()
        st.session_state["combined_json"] = loop.run_until_complete(process_all_chunks(chunks))

combined_json = st.session_state["combined_json"]
transactions  = combined_json.get("transactions", [])

if not transactions:
    st.warning("No transactions found. The document may be unsupported or empty.")
    st.stop()

# ── Enrich ──────────────────────────────────────────────────────────────────────
transactions = refine_tagging(transactions)
transactions = flag_recurring_transactions(transactions)
transactions, weekend_spend, weekday_spend = flag_weekend_spending(transactions)
transactions = flag_high_risk(transactions)

df = pd.DataFrame(transactions)
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df = df.dropna(subset=["date"])
df["amount"]            = pd.to_numeric(df["amount"], errors="coerce").fillna(0)
df["balance_remaining"] = pd.to_numeric(df["balance_remaining"], errors="coerce").fillna(0)
df["month"]             = df["date"].dt.to_period("M")

# ── KPIs ────────────────────────────────────────────────────────────────────────
aml_score                = calculate_aml_risk_score(df)
aml_cls, aml_lbl         = aml_label(aml_score)
daily_avg_bal            = df["balance_remaining"].mean()
max_bal                  = df["balance_remaining"].max()
min_bal                  = df["balance_remaining"].min()
max_bal_date             = df.loc[df["balance_remaining"].idxmax(), "date"]
min_bal_date             = df.loc[df["balance_remaining"].idxmin(), "date"]
days_gap                 = abs((max_bal_date - min_bal_date).days)
df_sorted                = df.sort_values("date")
date_diffs               = df_sorted["date"].diff().dt.days
max_dormant              = int(date_diffs.max()) if len(date_diffs) > 1 else 0
total_txns               = len(df)
date_range_str           = f"{df['date'].min().strftime('%d %b %Y')} – {df['date'].max().strftime('%d %b %Y')}"

total_credit = df[df["transaction_type"] == "Credit"]["amount"].sum()
total_debit  = df[df["transaction_type"] == "Debit"]["amount"].sum()

# ── Summary cards ───────────────────────────────────────────────────────────────
st.markdown('<div class="section-heading">📊 Financial Summary</div>', unsafe_allow_html=True)
st.markdown(f'<p style="color:#6b7280; font-size:.85rem; margin-top:-.5rem;">{date_range_str}</p>', unsafe_allow_html=True)

cards = [
    ("AML Risk Score",       f'{aml_score}/100',             "accent",  f'<span class="aml-badge aml-{aml_cls}">{aml_lbl}</span>'),
    ("Daily Avg Balance",    f'₹{daily_avg_bal:,.0f}',       "text",    None),
    ("Total Inflow",         f'₹{total_credit:,.0f}',        "green",   None),
    ("Total Outflow",        f'₹{total_debit:,.0f}',         "red",     None),
    ("Max Balance",          f'₹{max_bal:,.0f}',             "gold",    None),
    ("Min Balance",          f'₹{min_bal:,.0f}',             "text",    None),
    ("Days Gap Max↔Min",     f'{days_gap} days',             "text",    None),
    ("Transactions",         total_txns,                      "text",    None),
    ("Max Dormant Days",     f'{max_dormant} days',           "text",    None),
    ("Weekend Spend",        f'₹{weekend_spend:,.0f}',        "text",    None),
]

row1 = st.columns(5)
row2 = st.columns(5)
all_cols = row1 + row2

for i, (label, value, cls, extra) in enumerate(cards):
    with all_cols[i]:
        ex = extra or ""
        st.markdown(f"""
        <div class="metric-card">
          <div class="mc-label">{label}</div>
          <div class="mc-value {cls}">{value}</div>
          {ex}
        </div>""", unsafe_allow_html=True)

# ── Charts ──────────────────────────────────────────────────────────────────────
st.markdown('<div class="section-heading">📈 Trends & Breakdown</div>', unsafe_allow_html=True)

col1, col2 = st.columns(2)

# Monthly balance trend
with col1:
    monthly_last = df.sort_values("date").groupby("month").last().reset_index()
    monthly_last["month_str"] = monthly_last["date"].dt.strftime("%b %Y")
    fig = px.area(monthly_last, x="month_str", y="balance_remaining",
                  title="Monthly Closing Balance",
                  labels={"month_str": "Month", "balance_remaining": "Balance (₹)"})
    fig.update_traces(line_color="#f97316", fillcolor="rgba(249,115,22,.15)")
    st.plotly_chart(apply_theme(fig), use_container_width=True)

# Monthly inflow / outflow
with col2:
    mio = df.groupby([df["date"].dt.strftime("%b %Y"), "transaction_type"])["amount"].sum().reset_index()
    mio.columns = ["month", "type", "amount"]
    fig2 = bar_chart(mio, "month", "amount", "type", "Monthly Inflow vs Outflow")
    fig2.update_layout(xaxis_title="Month", yaxis_title="Amount (₹)")
    st.plotly_chart(fig2, use_container_width=True)

# Weekday vs weekend
col3, col4 = st.columns(2)
with col3:
    ww = df[df["transaction_type"] == "Debit"].groupby("is_weekend")["amount"].sum().reset_index()
    ww["is_weekend"] = ww["is_weekend"].map({True: "Weekend", False: "Weekday"})
    fig3 = pie_chart(ww, "is_weekend", "amount", "Weekday vs Weekend Spend")
    st.plotly_chart(apply_theme(fig3), use_container_width=True)

with col4:
    cat_spend = df[df["transaction_type"] == "Debit"].groupby("tag")["amount"].sum().reset_index()
    fig4 = pie_chart(cat_spend, "tag", "amount", "Spending by Category (All)")
    st.plotly_chart(apply_theme(fig4), use_container_width=True)

# Filter bar chart
st.markdown('<div class="section-heading">🔍 Category Deep-Dive</div>', unsafe_allow_html=True)
filter_opt = st.radio(
    "Filter by day type:",
    ["All Days", "Weekdays Only", "Weekends Only"],
    horizontal=True,
)
df_debits = df[df["transaction_type"] == "Debit"].copy()
if filter_opt == "Weekdays Only":
    df_f = df_debits[~df_debits["is_weekend"]]
elif filter_opt == "Weekends Only":
    df_f = df_debits[df_debits["is_weekend"]]
else:
    df_f = df_debits

monthly_tag = df_f.groupby(["tag", df_f["date"].dt.strftime("%b %Y")])["amount"].sum().reset_index()
monthly_tag.columns = ["tag", "month", "amount"]
fig5 = px.bar(monthly_tag, x="month", y="amount", color="tag",
              title=f"Monthly Spending by Category — {filter_opt}",
              labels={"month": "Month", "amount": "Amount (₹)"})
fig5.update_traces(marker_line_width=0)
st.plotly_chart(apply_theme(fig5), use_container_width=True)

# ── LLM Analysis ────────────────────────────────────────────────────────────────
st.markdown('<div class="section-heading">🤖 AI Financial Analysis</div>', unsafe_allow_html=True)

if "analysis_result" not in st.session_state:
    with st.spinner("Preparing your financial insights…"):
        loop = asyncio.get_event_loop()
        st.session_state["analysis_result"] = loop.run_until_complete(
            analyze_with_llm({"transactions": transactions})
        )

st.markdown(
    f'<div class="analysis-box">{st.session_state["analysis_result"]}</div>',
    unsafe_allow_html=True,
)

# ── Transaction table + download ────────────────────────────────────────────────
st.markdown('<div class="section-heading">🗂️ All Transactions</div>', unsafe_allow_html=True)

display_cols = ["date", "description", "amount", "transaction_type", "tag", "flag", "balance_remaining", "is_weekend"]
display_cols = [c for c in display_cols if c in df.columns]
df_display   = df[display_cols].copy()
df_display["date"] = df_display["date"].dt.strftime("%d %b %Y")

st.dataframe(
    df_display,
    use_container_width=True,
    height=420,
    column_config={
        "amount":            st.column_config.NumberColumn("Amount (₹)", format="₹%.2f"),
        "balance_remaining": st.column_config.NumberColumn("Balance (₹)", format="₹%.2f"),
        "is_weekend":        st.column_config.CheckboxColumn("Weekend?"),
    },
)

# CSV download
csv_bytes = df_display.to_csv(index=False).encode("utf-8")
st.download_button(
    "⬇️  Download Transactions as CSV",
    data=csv_bytes,
    file_name=f"transactions_{file.name.rsplit('.',1)[0]}.csv",
    mime="text/csv",
)