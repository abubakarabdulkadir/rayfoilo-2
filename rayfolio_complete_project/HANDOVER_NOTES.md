# RAYFOLIO — Developer & Editor Handover Documentation

**Project Version:** 2.4.0 (Production-Ready Client & Python Backend)  
**Date Filed:** November 23, 2026  
**Platform Concept:** Behavioral Money Discipline & Multi-Currency Portfolio Management  
**Motto:** *"Give Your Money A Job."*

---

## 📋 Executive Overview for Next Editors / Developers

This project is a fully responsive, self-contained Single-Page Application (SPA) paired with a lightweight zero-dependency Python backend server. It implements comprehensive personal and business financial management with strict multi-account isolation, dynamic multi-currency conversions, behavioral envelopes/wallets, and behavioral AI discipline tracking.

All date fields have been intentionally removed across the entire UI and data models in accordance with the project specification (replaced by **Transaction Status** and **Contribution Frequency**).

---

## 🗂️ Project File Structure

```text
rayfolio/
├── server.py                 # Core Python backend (HTTP REST API, static file server, AI engine)
├── app.py                    # Entry point wrapper (alias to server.py)
├── main.py                   # Alternative entry point wrapper
├── index.html                # Compiled, production-ready standalone client app (Tailwind CDN + SPA)
├── template.html             # Source master template (used by compile_app.ps1)
├── compile_app.ps1           # Build script: compiles template.html -> index.html & artifact
├── rayfolio-theme.css        # Brand color variables, emerald theme tokens, typography
├── run.bat                   # 1-click Windows batch launcher (starts python server.py)
├── requirements.txt          # Python requirements (standard library only; optional packages listed)
├── .env.example              # Template for environment configuration
├── .env                      # Local environment configuration (e.g., OPENAI_API_KEY)
├── .gitignore                # Git exclusions
├── README.md                 # Quickstart guide
├── HANDOVER_NOTES.md         # This comprehensive documentation file
├── assets/
│   ├── rayfolio-logo.jpg     # Master high-resolution brand logo image
│   └── logo_b64.js           # Base64 encoded logo payload for offline embedding
└── data/
    └── users.json            # Persistent JSON database (user profiles, multi-accounts, transactions)
```

---

## 🚀 How to Run and Test

### 1. Start the Server
From the project folder, open a terminal or command prompt:
```bash
python server.py
```
*(Or on Windows, simply double-click `run.bat`)*

The server starts locally at:
👉 **`http://localhost:3000/`**

### 2. Zero Setup Required
- Uses Python standard library (`http.server`, `urllib`, `json`, `os`, `hashlib`).
- No virtualenv or `pip install` required for standard operation.
- If an OpenAI API key is provided in `.env` (`OPENAI_API_KEY=...`), the RF AI chatbot uses GPT-4o-mini; otherwise, it automatically runs on its built-in offline behavioral heuristic engine.

### 3. Build & Recompile Process
If you make changes to `template.html`:
```powershell
powershell -ExecutionPolicy Bypass -File compile_app.ps1
```
This updates `index.html` and the brain artifact copy automatically. (Alternatively, you can edit `index.html` directly if making one-off edits).

---

## 🌟 Core Features & Modules Implemented

### 1. Multi-Account Management Under One User Profile
- **Account Creation & Customization**: Users can add, edit, or remove multiple accounts (e.g. *Personal Account*, *Business & Freelance*, *Investment Trust*).
- **Per-Account Currency**: Each account has an independent currency with its own currency symbol. Changing one account's currency does not alter any other account.
- **Strict Data Isolation**: Each account maintains its own balances, wallets/envelopes, transactions ledger, and savings goals.
- **Seamless Account Switching**: Instant switching dropdown in the top navigation bar and dashboard header.
- **Combined Overview (`#modal-combined-overview`)**: Multi-currency breakdown grouping total balances by currency, listing cross-account transactions, and offering unified CSV export.

### 2. Dedicated Currency Exchange Page (`#view-exchange`)
- **Main Menu Links**: Accessible from the desktop sidebar (`#tab-nav-exchange`) and mobile drawer (`#mob-nav-exchange`).
- **Live Mid-Market Exchange Rates Ticker**: Real-time display for major pairs (USD, EUR, GBP, CAD, NGN, KES, GHS, ZAR).
- **Inter-Account Currency Transfer Engine**:
  - Source account selection (auto-populated with available balance).
  - Destination account selection.
  - Live FX conversion preview showing exact rate, source debit, destination credit, and zero fees.
  - Percentage quick buttons (`25%`, `50%`, `75%`, `Max`).
  - Atomic transfer execution: debits source, converts at mid-market rate, credits destination, and logs balanced double-entry transactions.
- **Multi-Currency Calculator & Converter**: Real-time two-way FX calculator with swap functionality and inverse rate calculation.
- **Exchange Activity Ledger**: Dedicated audit table tracking all internal exchange transfers.

### 3. Complete Date-Free Experience (Application Requirement)
- **Zero Date Input Fields**: No `<input type="date">` exists in the application.
- **Transactions**: Displays **Status** (`Completed` / `Pending`) instead of date and time stamps.
- **Savings Goals**: Target dates are replaced with **Contribution Frequency** (`Monthly`, `Weekly`, `Bi-Weekly`, `Milestone Pace`) with custom contribution pace tracking.
- **CSV Exports**: Formatted cleanly with Status and Frequency instead of dates.

### 4. Behavioral Money Discipline & Wallets
- **Primary Wallets & Sub-Wallets**: Category envelopes (Food, Transport, Bills, Lifestyle, etc.) with custom limits and live remaining balance indicators.
- **Quick Deduct & Inflow**: Rapid modal spend recording with overspend alerts.
- **30-Day Money Discipline Journey**: Daily behavioral habit tracking, streak counters, and discipline ratings.

### 5. RAYFOLIO Subscription Tiers
Fully integrated across UI and user state:
1. **Junior — The Rising Star** (`Free`): Unlimited wallets, ₦500,000 active allocation, personal tracking, basic RF AI.
2. **Senior — The Money Achiever** (`₦3,000/mo`): ₦10,000,000 active allocation, advanced spending insights, Achievement Vault, digital trophies.
3. **Manager — The Wealth Strategist** (`₦5,000/mo`): ₦100,000,000 allocation, dedicated business profiles, separate personal/business reports, Financial Mastermind Challenge.
4. **Partner — The Legacy Circle** (`₦10,000/mo`): Unlimited allocation, multiple business profiles, collaborative family management, private leaderboards, priority support.

### 6. AI Financial Chatbot (RF)
- Allocation advice, spending behavior analysis, and discipline reviews.
- Embedded conversational drawer and full-view assistant.

---

## 🔌 API Endpoints Summary (`server.py`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` or `/index.html` | Serves main single-page application |
| `POST` | `/api/auth/register` | Registers new user, seeds initial accounts & wallets |
| `POST` | `/api/auth/login` | Authenticates user and returns state |
| `GET` | `/api/auth/user` | Fetches active user profile and account data |
| `POST` | `/api/auth/save-plan` | Persists entire user state (accounts, wallets, txs, goals) |
| `POST` | `/api/ai/chat` | AI chatbot advisor endpoint (OpenAI or built-in engine) |
| `GET` | `/api/fx/rates` | Returns base currency mid-market exchange rates |

---

## 🎨 Theme & Styling
- Primary Brand Color: `#00E599` (Electric Emerald)
- Dark Slate Accent: `#072B24` (Deep Forest)
- Secondary Teal: `#00A3A6`
- Card Surfaces: `#F4FBF7` with borders `#D5EFE3`
- Framework: Tailwind CSS (via CDN) + custom tokens in `rayfolio-theme.css`.

---

## 💡 Notes for Future Enhancements / Edits
1. **Database Migration**: Currently `data/users.json` acts as an embedded document store. If deploying to production cloud infrastructure (e.g. PostgreSQL or MongoDB), the handlers in `server.py` can be mapped directly to ORM models.
2. **Live Forex WebSocket**: The FX rates engine in `server.py` and client `FX_RATES_BASE_USD` can be connected to external APIs (such as Open Exchange Rates or Fixer.io) simply by updating `getFXRate()` in JavaScript.
3. **Authentication Token**: Session management currently uses cookie-friendly session identifiers / local state; standard JWT tokens can be plugged into `server.py`.
