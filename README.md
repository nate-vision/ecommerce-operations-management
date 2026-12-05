# E-Commerce Operations Management System

**CityU DSC5003 (SDSC5003) — Track 1: Database Application Development**

An integrated, full-stack relational database application built on the **Olist Brazilian E-Commerce Public Dataset** (September 2016 – October 2018) using **SQLite 3 (3NF)**, **Python**, and **Streamlit**. All five operational modules are integrated under a single multi-page launcher (`app.py`) with strict separation between SQL/business logic (`modules/`) and presentation UI (`pages/`).

- **Video Demonstration (08:36 Screencast)**: [Watch on Google Drive](https://drive.google.com/file/d/1xTmF3gxGTedEvYopv4QUV0V8e5wzA2ha/view?usp=sharing)

---

## Key Highlights

- **Normalized 3NF Relational Database (`database/olist.db`)**: 10 normalized tables (`666,034` rows, `136.48 MB`), `PRAGMA foreign_keys = ON` (`0` orphan rows across all 6 foreign-key paths), domain `CHECK` constraints, 12 analytical B-tree indexes, and 2 reusable SQL views (`v_seller_performance`, `v_order_summary`).
- **5 Integrated Operational Modules**: Seller Analytics, Customer Order History, Product Catalog & Best-Sellers, Transactional Order Management (8-state ACID state machine with rollback), and Payment & Review Analytics.
- **Verified Query Optimization & Testing**: Page-first CTE optimization achieves a **1,694×–2,049× speedup** on Customer listing (`1,715.92 ms → 0.837 ms` locally); single-order lookup completes in **0.034 ms**; automated backend test suites pass **12/12** (`tests/test_customer.py` 7/7 + `tests/test_order.py` 5/5).

---

## Team & Module Implementation Status

| Member | Name & GitHub | Module | Core Deliverables on `main` | Integration |
| :--- | :--- | :--- | :--- | :--- |
| **A** | ZHANG Jiarui (`@mochaluoji`) | Database Design & Seller Analytics | `database/schema.sql`, `database/load_to_sqlite.py`, `docs/ER.drawio.png`, `docs/3NF_Normalization_Explanation.md`, `modules/seller/`, `pages/01_Seller.py`, `results/seller/` (5 charts + 2 CSVs) | Integrated (Init + PR #2) |
| **B** | PENG Zhuoran (`@nate-vision`) | Customer Management & GitHub Setup | `modules/customer/` (Q1–Q6 read-only, 2,049× Q1 speedup), `pages/02_Customer.py`, `tests/test_customer.py`, `tests/test_customer_ui.py`, `results/customer/`, `docs/Customer_Module_Report.docx`, `app.py`, `docs/CONTRIBUTING.md` | Integrated (Init) |
| **C** | MIAO Xuanyi (`@miaoxuanyi1204`) | Product Catalog & Best-Sellers | `modules/product/product_module.sql` & `.py` (CTE Q1–Q4, `@lru_cache`, NULL-safe `IS` join), `pages/03_Product.py` (3-tab Altair UI) | Integrated (PR #3) |
| **D** | YI Fancheng (`@yif7300-hue`) | Order Management & Lifecycle SLA | `modules/order/order_module.sql` & `order_manager.py` (`v_order_summary`, 8-state ACID state machine + rollback), `pages/04_Order.py`, `tests/test_order.py`, `results/order/` (3 charts + 2 CSVs), `docs/Order_Module_Report.docx` | Integrated (PR #1 + commits) |
| **E** | FENG Yuheng (`@tracyfeng071225`) | Payment & Review Analytics | `modules/payment_review/payment_review_module.sql` & `.py` (Q1–Q4), `pages/05_Payment_Review.py` | Integrated (PR #4) |
| **F** | LIU Ledi (`@mijiustar`) | Architecture, UML, Report & Video | System Architecture Diagram, UML Use Case Diagram, Final Integrated Report, Demo Video & Repository Documentation | Documentation & Integration |

All five Streamlit pages (`01_Seller.py` through `05_Payment_Review.py`) are automatically discovered and served by `app.py` via `st.navigation()`.

---

## Project Structure

```text
ecommerce-operations-management/
├── app.py                              # Shared Streamlit multi-page entry point
├── .streamlit/config.toml              # Shared visual theme
├── requirements.txt                    # Python dependencies
├── data/                               # 9 original Olist CSVs (~130 MB) & attribution
├── database/
│   ├── schema.sql                      # 10-table 3NF DDL, CHECK constraints & 12 indexes
│   ├── load_to_sqlite.py               # ETL cleansing, SQLite rebuild & 0-orphan FK audit
│   └── olist.db                        # Generated locally (git-ignored, ~136 MB)
├── modules/
│   ├── seller/                         # seller_module.sql, seller_analysis.py
│   ├── customer/                       # customer_module.sql, customer_module.py
│   ├── product/                        # product_module.sql, product_module.py
│   ├── order/                          # order_module.sql, order_manager.py
│   └── payment_review/                 # payment_review_module.sql, payment_review_module.py
├── pages/
│   ├── 01_Seller.py                    # Seller directory, GMV tiers & regional analytics
│   ├── 02_Customer.py                  # Customer search, order history & delivered spend
│   ├── 03_Product.py                   # 3-tab product catalog, categories & best-sellers
│   ├── 04_Order.py                     # Order search, lifecycle SLA & ACID status updates
│   └── 05_Payment_Review.py            # Payment breakdown, 1–5★ reviews & order lookup
├── tests/
│   ├── test_customer.py                # 7 backend test groups + Q1 benchmark harness
│   ├── test_customer_ui.py             # Streamlit AppTest UI assertions
│   └── test_order.py                   # 5 order tests incl. ACID rollback & lookup bench
├── scripts/
│   ├── customer_app.py                 # Standalone Customer launcher
│   └── generate_customer_results.py    # Reproduces Customer benchmark figures & CSVs
├── results/
│   ├── seller/                         # Seller metrics CSVs & 5 analytical PNG charts
│   ├── customer/                       # Benchmark summaries, query examples & 2 charts
│   └── order/                          # Order status/monthly CSVs & 3 analytical charts
└── docs/
    ├── ER.drawio.png                   # 10-table 3NF Entity-Relationship Diagram
    ├── 3NF_Normalization_Explanation.md
    ├── Customer_Module_Report.docx
    ├── Order_Module_Report.docx
    ├── CONTRIBUTING.md                 # Branching & PR collaboration contract
    └── TEST_RESULTS.md                 # Restructuring & verification log
```

---

## Quick Start (Windows PowerShell / macOS & Linux)

Open a terminal at the repository root (the directory containing `app.py`). **Python 3.11 or 3.12** is recommended.

### 1. Create Virtual Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> Dependencies (`requirements.txt`): `numpy>=1.26,<3`, `pandas>=2,<4`, `matplotlib>=3.8,<4`, `streamlit>=1.40,<2` (`altair`, used by `pages/03_Product.py`, is installed automatically with Streamlit).

### 2. Initialize Local SQLite Database

All 9 original Olist CSV datasets are included under `data/`. The generated SQLite database (`database/olist.db`) is excluded from Git and built locally once (~20 seconds):

```powershell
# Windows (PowerShell)
if (-not (Test-Path .\database\olist.db)) {
    .\.venv\Scripts\python.exe database/load_to_sqlite.py
    if ($LASTEXITCODE -ne 0) { throw "Database initialization failed" }
}
```
```bash
# macOS / Linux (with .venv activated)
python database/load_to_sqlite.py
```

> **Warning:** Running `database/load_to_sqlite.py` deletes and rebuilds an existing `database/olist.db`. Close Streamlit and any SQLite viewer before deliberately rebuilding.

### 3. Launch the Integrated Multi-Page Application

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python.exe -m streamlit run app.py
```
```bash
# macOS / Linux (with .venv activated)
streamlit run app.py
```

Open `http://localhost:8501` in your browser to access all five modules (**Seller**, **Customer**, **Product**, **Order**, **Payment & Review**) from the left navigation sidebar. Press `Ctrl+C` to stop.

---

## Module CLI & Analytical Scripts

From the repository root (with `.venv` activated):

```powershell
python -m modules.seller.seller_analysis      # Regenerates results/seller/ CSVs & 5 PNG charts
python -m modules.customer.customer_module    # Runs Customer CLI demo
python -m modules.order.order_manager         # Runs Order CLI / demo workflow
python scripts/generate_customer_results.py   # Regenerates Customer benchmark summary & charts
```

---

## Testing & Verification

```powershell
# 1. Bytecode compilation check across all Python files
.\.venv\Scripts\python.exe -m compileall -q app.py database modules pages scripts tests

# 2. Customer backend unit tests (7 tests) & optional 9-run SQL benchmark
.\.venv\Scripts\python.exe -m tests.test_customer
.\.venv\Scripts\python.exe -m tests.test_customer --benchmark --runs 9 --output results/customer/customer_benchmark_new.csv

# 3. Order management, ACID state-machine rollback & benchmark tests (5 tests)
.\.venv\Scripts\python.exe tests/test_order.py

# 4. Customer Streamlit UI test (requires Streamlit installed)
.\.venv\Scripts\python.exe -m tests.test_customer_ui
```

---

## Dataset Attribution & Collaboration

- **Dataset**: [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (Kaggle; see `data/README.md` for details).
- **Collaboration Guidelines**: See [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md) for branch naming, pull request checklist, and shared architecture conventions.
