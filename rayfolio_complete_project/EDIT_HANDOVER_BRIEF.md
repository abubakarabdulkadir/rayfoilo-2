# RAYFOLIO — Complete Handover Dossier & Edit Brief

**Project Name:** RAYFOLIO — Behavioral Money Discipline & Multi-Currency Platform  
**Current Version:** v2.4.0 (Stable & Tested)  
**Handover Date:** November 24, 2026  
**Status:** All core requirements implemented; zero console errors; date-free interface verified.  
**Platform Motto:** *"Give Your Money A Job."*

---

## 📌 How to Send This Project for Further Editing

If you are sending this project to another developer, agency, or AI agent to perform more edits, you can provide:
1. **The Complete Archive:** `rayfolio_complete_project.zip` (contains all code, database, assets, and documentation).
2. **The Standalone Browser App:** `index.html` (or `rayfolio_app.html`) — can be opened directly in Chrome/Edge/Firefox with zero installation.
3. **The Handover Prompt:** Copy and paste the [Ready-to-Send Prompt for Next Editor](#-copy-paste-prompt-for-the-next-developer--ai-editor) below.

---

## 📋 Executive Summary of Current Build

RAYFOLIO is a behavioral financial management application designed to help individuals and businesses allocate funds with discipline. It combines envelope budgeting, multi-account portfolio management with per-account currencies, an inter-account currency exchange desk, behavioral discipline journeys, and an AI financial advisor (RF).

### 🎯 Key Design & Architectural Rule
> [!IMPORTANT]
> **Complete Date-Free Design**: All date inputs (`type="date"`) and date-based displays have been completely removed across the entire UI and data models.
> - **Transactions** display **Transaction Status** (`Completed` / `Pending`).
> - **Savings Goals** track **Contribution Frequency** (`Monthly`, `Weekly`, `Bi-Weekly`, `Milestone Pace`) rather than calendar deadlines.
> - Any new feature added by subsequent editors **must follow this date-free convention**.

---

## 🌟 Full Feature Inventory

### 1. Multi-Account Management Under One User Profile
- **Account Profiles**: Supports multiple accounts (e.g. *Personal Account*, *Business & Freelance*, *Investment Reserve*).
- **Per-Account Independent Currency**: Each account has its own currency (NGN `₦`, USD `$`, GBP `£`, EUR `€`, CAD `CA$`, KES `KSh`, GHS `GH₵`, ZAR `R`).
- **Data Isolation**: Balances, transactions, wallets, and savings goals are strictly isolated per account.
- **Switching**: Dropdowns in the top header and dashboard header switch active accounts instantaneously.
- **Combined Overview (`modal-combined-overview`)**: Aggregates all accounts, groups total balances by currency, displays all transactions labeled by account and currency, and exports unified CSVs.

### 2. Dedicated Currency Exchange Page (`#view-exchange`)
- **Navigation**: Integrated in desktop sidebar (`#tab-nav-exchange`) and mobile menu (`#mob-nav-exchange`).
- **Live Mid-Market FX Ticker**: Displays live rates for 8 global currency pairs.
- **Inter-Account Currency Transfer Engine**:
  - Source and destination account selectors.
  - Live calculation preview: shows exact rate, amount debited, amount credited, and zero transfer fees.
  - Quick percentage shortcuts (`25%`, `50%`, `75%`, `Max`).
  - Atomic transfer execution with double-entry transaction ledger logging.
- **Multi-Currency Calculator & Converter**: Instant two-way converter with currency swap and inverse rates.
- **Exchange Activity Ledger**: Dedicated audit table tracking cross-account conversions.

### 3. Finance Dashboard & Navigation
- **Savings Goals**: Shows goal name, target amount, current amount, progress bar, and contribution frequency with pace. Includes deposit modal and create/edit modal.
- **Transactions**: Complete history table with search, type filter, status badge, amount, and CSV export.
- **AI Chatbot (RF)**: Behavioral allocation assistant connected to backend `/api/ai/chat`.
- **Plan Review**: Dedicated visual breakdown of fund allocations and discipline status.
- **Settings**: App preferences, notification toggles, privacy mode, and profile settings.

### 4. RAYFOLIO Subscription Tiers
Fully integrated across UI and account state:
1. **Junior — The Rising Star** (`Free`): Unlimited wallets, ₦500k allocation limit, basic RF AI.
2. **Senior — The Money Achiever** (`₦3,000/mo`): ₦10M allocation limit, advanced insights, Achievement Vault.
3. **Manager — The Wealth Strategist** (`₦5,000/mo`): ₦100M allocation limit, dedicated business profiles, separate reporting, Mastermind Challenge.
4. **Partner — The Legacy Circle** (`₦10,000/mo`): Unlimited allocation, multiple business profiles, collaborative family management, priority support.

---

## 🛠️ Tech Stack & Architecture

- **Client**: Vanilla JavaScript SPA, Tailwind CSS (via CDN), custom CSS tokens (`rayfolio-theme.css`), Lucide-style SVG icons.
- **Backend**: Zero-dependency Python 3 standard library server (`server.py` using `http.server`, `urllib`, `json`).
- **Storage**: Local JSON document store (`data/users.json`).
- **AI Engine**: `/api/ai/chat` integrates with OpenAI API (`gpt-4o-mini`) via `.env`, or falls back automatically to the built-in offline behavioral heuristic engine.

---

## 📁 Repository File Map

```text
rayfolio/
├── rayfolio_complete_project.zip # Compressed full project archive
├── EDIT_HANDOVER_BRIEF.md        # Handover documentation (this file)
├── HANDOVER_NOTES.md             # Developer technical specification
├── README.md                     # Running guide
├── server.py                     # Primary Python backend & REST API (port 3000)
├── app.py / main.py              # Entry point aliases
├── index.html                    # Production-ready client single-page application
├── template.html                 # Source template for compile script
├── compile_app.ps1               # Recompilation script: template.html -> index.html
├── rayfolio-theme.css            # Brand theme tokens, colors, typography
├── run.bat                       # Windows 1-click startup batch script
├── requirements.txt              # Python requirements
├── .env / .env.example           # Environment variables (OPENAI_API_KEY)
├── assets/                       # High-res 3D ribbon logo & base64 embeds
└── data/users.json               # Persistent user data, accounts, wallets, transactions
```

---

## 🚀 How to Run Locally

1. **Start Server**:
   ```bash
   python server.py
   ```
   *(Or double-click `run.bat` on Windows)*
2. **Access in Browser**:
   Open **`http://localhost:3000/`**.
3. **If You Modify `template.html`**:
   Recompile `index.html` by running:
   ```powershell
   powershell -ExecutionPolicy Bypass -File compile_app.ps1
   ```

---

## 💬 Copy-Paste Prompt for the Next Developer / AI Editor

When handing off this project to another AI agent or software engineer for new features or modifications, copy and paste the block below:

```markdown
Hello! I am continuing development on the RAYFOLIO platform (v2.4.0).
Attached/provided are the project files (rayfolio_complete_project.zip) and documentation (EDIT_HANDOVER_BRIEF.md).

### PROJECT CONTEXT
RAYFOLIO is a Behavioral Money Discipline & Multi-Currency Platform built with a Vanilla JS Single-Page Application (index.html) and a zero-dependency Python backend (server.py on port 3000).

### KEY ARCHITECTURAL RULES
1. DATE-FREE UI: The application strictly removes all date fields (`type="date"`) and date displays. Transactions use Status (`Completed`), and Savings Goals use Contribution Frequency (`Monthly`, `Weekly`, `Bi-Weekly`, `Milestone Pace`). Any new feature must follow this date-free pattern.
2. MULTI-ACCOUNT ISOLATION: The user can have multiple accounts (e.g. Personal, Business, USD Consulting). Each account has its own independent currency and balance. Changing one account never mutates another.
3. CURRENCY EXCHANGE: A dedicated page (`#view-exchange`) handles inter-account transfers, currency calculations, and exchange ledger records.
4. SERVER & STORAGE: Runs with standard Python `python server.py`. Data is stored in `data/users.json`. If modifying `template.html`, run `compile_app.ps1` to update `index.html`.

### WHAT I WANT TO EDIT / ADD NEXT:
[Insert your specific edit request, new page, or feature requirement here]
```
