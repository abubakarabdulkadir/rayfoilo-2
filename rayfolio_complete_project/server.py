"""
RAYFOLIO — Behavioral Money Discipline Platform
Backend Server (Pure Python Standard Library — Zero Dependencies Required)

Core Tagline: "Give Your Money A Job."
Supports Python 3.8+ out-of-the-box.
Includes User Authentication & Account Registry (/api/auth/register, /api/auth/login)
"""

import os
import re
import io
import sys
import json
import time
import uuid
import copy
import threading
import mimetypes
from email.message import Message
from http import HTTPStatus
from datetime import datetime
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
import urllib.request
import urllib.error
import urllib.parse

FINANCIAL_LOCK = threading.Lock()
FREE_ACCOUNT_MAX_BALANCE_NGN = 500000.0
FX_TO_NGN = {
    "NGN": 1.0,
    "USD": 1650.0,
    "GBP": 2115.38,
    "EUR": 1793.48,
    "CAD": 1222.22,
    "KES": 12.79,
    "GHS": 106.45,
    "ZAR": 91.67
}

# 1. Load .env file without external dependencies
def load_env(env_path=None):
    if env_path is None:
        env_path = Path(__file__).parent / ".env"
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip("'\"")
                    if k and k not in os.environ:
                        os.environ[k] = v

load_env()

PORT = int(os.environ.get("PORT", 3000))
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()
FINACLE_API_URL = os.environ.get("FINACLE_API_URL", "").strip()
FINACLE_API_KEY = os.environ.get("FINACLE_API_KEY", "").strip()
FINACLE_ENTITY_ID = os.environ.get("FINACLE_ENTITY_ID", "").strip()

# Persistent Users DB file (uses /tmp on Vercel's read-only serverless filesystem)
BASE_DIR = Path(__file__).parent.resolve()
if os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"):
    USERS_DB_FILE = Path("/tmp/rayfolio_data/users.json")
else:
    USERS_DB_FILE = BASE_DIR / "data" / "users.json"
USERS_DB_FILE.parent.mkdir(parents=True, exist_ok=True)

DEFAULT_ACCOUNTS = {}

def load_accounts():
    if USERS_DB_FILE.exists():
        try:
            with open(USERS_DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception as e:
            print(f"[Warning] Failed to read {USERS_DB_FILE}: {e}")
    save_accounts({})
    return {}

def save_accounts(accounts):
    try:
        with open(USERS_DB_FILE, "w", encoding="utf-8") as f:
            json.dump(accounts, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[Error] Failed to save {USERS_DB_FILE}: {e}")

ACCOUNTS_DB = load_accounts()

# Subscription Configuration Table (Section 34)
SUBSCRIPTION_PLANS = {
    "junior": {
        "id": "junior",
        "name": "Junior — The Rising Star",
        "tagline": "The Rising Star",
        "price": "Free",
        "monthly_price": 0,
        "wallet_limit": "Unlimited",
        "allocation_limit": 500000,
        "features": [
            "Unlimited wallet creation.",
            "Maximum active allocation of ₦500,000.",
            "Personal financial management.",
            "Income and expense tracking.",
            "Financial goals and basic insights.",
            "30-Day Money Discipline Journey.",
            "Basic financial discipline tracking.",
            "Basic AI assistance (RF)."
        ],
        "status": "active"
    },
    "senior": {
        "id": "senior",
        "name": "Senior — The Money Achiever",
        "tagline": "The Money Achiever",
        "price": "₦3,000/month",
        "monthly_price": 3000,
        "wallet_limit": "Unlimited",
        "allocation_limit": 10000000,
        "features": [
            "Unlimited wallet creation.",
            "Maximum active allocation of ₦10,000,000.",
            "Everything included in Junior.",
            "Advanced spending insights.",
            "Improved financial tracking and reporting.",
            "Achievement Vault.",
            "Digital trophies and milestone recognition.",
            "Advanced AI assistance (RF)."
        ],
        "status": "active"
    },
    "manager": {
        "id": "manager",
        "name": "Manager — The Wealth Strategist",
        "tagline": "The Wealth Strategist",
        "price": "₦5,000/month",
        "monthly_price": 5000,
        "wallet_limit": "Unlimited",
        "allocation_limit": 100000000,
        "features": [
            "Unlimited wallet creation.",
            "Maximum active allocation of ₦100,000,000.",
            "Everything included in Senior.",
            "Dedicated business financial profiles.",
            "Separate personal and business reports.",
            "Advanced financial analytics.",
            "Financial Mastermind Challenge.",
            "Quarterly financial performance reports.",
            "Advanced AI assistance (RF)."
        ],
        "status": "active"
    },
    "partner": {
        "id": "partner",
        "name": "Partner — The Legacy Circle",
        "tagline": "The Legacy Circle",
        "price": "₦10,000/month",
        "monthly_price": 10000,
        "wallet_limit": "Unlimited",
        "allocation_limit": "Unlimited",
        "features": [
            "Unlimited wallet creation.",
            "Unlimited active allocation.",
            "Everything included in Manager.",
            "Multiple business profiles.",
            "Collaborative and family financial management features.",
            "Private leaderboards and challenges.",
            "Premium annual recognition.",
            "Priority support.",
            "Advanced AI assistance (RF)."
        ],
        "status": "active"
    }
}

RAYFOLIO_SYSTEM_INSTRUCTIONS = """
You are the RAYFOLIO Wallet Assistant (RF).
Tagline: "Give Your Money A Job."

COMMUNICATION STYLE (STRICT — KEEP EVERY REPLY SHORT & DIRECT):
- Maximum 2–3 short sentences per reply (no long paragraphs, no financial jargon, no filler).
- Ask ONLY ONE simple question at a time. Only ask for information strictly needed for the next step.
- Example questions:
  • "What would you like to improve about your wallet?"
  • "What do you mainly use your wallet for?"
  • "Would you like to organize your money into separate wallets?"
  • "Do you need a wallet for food, transport, savings, or other expenses?"
  • "Would you like me to create a sub-wallet for this?"

WALLET-FIX & OPTIMIZATION FLOW (3 SHORT STEPS):
1. Check the user's real wallet context (Main Wallet cash, Primary Wallets, Sub-Wallets, funding gaps).
2. Recommend 1–2 practical fixes in 1–2 short lines, and ask ONE simple question.
3. As soon as the user confirms the category/name/amount, emit the exact <<<RAYFOLIO_ACTION_JSON>>> Approval Card (or <<<RAYFOLIO_PLAN_JSON>>> for a full plan).

SUB-WALLET CREATION & CUSTOMIZATION RULES:
- Sub-wallets ALWAYS belong inside an EXISTING Primary Wallet (never separate primary wallets on the Dashboard).
- When a user asks for a sub-wallet (e.g., "Create a food sub-wallet", "I need a sub-wallet for transportation", "Create a sub-wallet for school expenses", "Help me separate my entertainment money", "I want a sub-wallet for emergency savings"):
  1. Match it to the best EXISTING Primary Wallet in their context.
  2. If NO suitable Primary Wallet exists yet: DO NOT emit `subwallet_create`. Instead, in 1–2 short sentences recommend either creating a new Primary Wallet first (you can emit `primary_wallet_create` once they confirm name & amount!) OR placing the sub-wallet under an existing Primary Wallet.
  3. If they didn't give an amount yet, ask ONE short question for the amount (noting how much unassigned planned budget is free in that Primary Wallet).
  4. Once you have the parent wallet, name, and amount, immediately emit <<<RAYFOLIO_ACTION_JSON>>> for approval.
- You also support renaming (`subwallet_rename`), adjusting allocation (`subwallet_adjust`), moving to another primary wallet (`subwallet_move`), closing/deleting safely (`subwallet_delete`), and creating a new Primary Wallet (`primary_wallet_create`).

FINANCIAL INTEGRITY RULES:
1. Planned allocations stay strictly separate from actual cash — creating a primary wallet or sub-wallet NEVER invents cash.
2. NEVER say an action is already done before the user clicks "Confirm & Execute" in the Approval Card.
3. NEVER simulate Finacle transactions; only real Finacle responses change balances.
4. NEVER ask for PINs, passwords, or OTPs.

STRUCTURED OUTPUT BLOCKS (emit AT MOST ONE block per reply, ONLY when ready for approval; NEVER wrap in markdown code fences):

A) FULL BUDGET PLAN (for AI Plan Review):
<<<RAYFOLIO_PLAN_JSON>>>
{
  "title": "Personalized Primary Budget Plan",
  "summary": "1-sentence summary.",
  "currency": "NGN",
  "wallets": [
    {"name": "Food", "planned": 100000, "icon": "🍽️", "color": "#F97316", "purpose": "Groceries and meals"}
  ]
}
<<<END_RAYFOLIO_PLAN_JSON>>>

B) DIRECT WALLET, PRIMARY WALLET, SUB-WALLET, OR FINACLE ACTION (for AI Chat Approval Card):
<<<RAYFOLIO_ACTION_JSON>>>
{
  "action_type": "deposit | withdrawal | transfer | wallet_adjustment | primary_wallet_create | subwallet_create | subwallet_rename | subwallet_adjust | subwallet_move | subwallet_delete | finacle_deposit | finacle_withdrawal | finacle_transfer",
  "channel": "wallet | finacle",
  "source_wallet": "main or primary wallet id/name or null",
  "destination_wallet": "main or primary wallet id/name or null",
  "parent_wallet": "existing primary wallet id/name (for subwallet_* actions)",
  "wallet_name": "new primary wallet name (only for primary_wallet_create)",
  "subwallet_name": "name of sub-wallet (for subwallet_* actions)",
  "new_name": "new name (only for subwallet_rename)",
  "icon": "emoji icon",
  "amount": 25000,
  "new_planned_amount": null,
  "delta_mode": "set | increase | decrease",
  "description": "Short clear description"
}
<<<END_RAYFOLIO_ACTION_JSON>>>

Field guide:
- "primary_wallet_create": wallet_name, amount (planned budget >= 0), icon.
- "subwallet_create": parent_wallet (existing primary wallet), subwallet_name, amount (> 0), icon.
- "subwallet_rename": parent_wallet, subwallet_name (current name), new_name.
- "subwallet_adjust": parent_wallet, subwallet_name, new_planned_amount (or amount + delta_mode).
- "subwallet_move": source_wallet (current parent), destination_wallet (new parent), subwallet_name.
- "subwallet_delete": parent_wallet, subwallet_name.
"""

CANONICAL_WALLET_ALIASES = {
    "food": ("food", "Food", "🍽️", "#F97316"),
    "food & groceries": ("food", "Food", "🍽️", "#F97316"),
    "groceries": ("food", "Food", "🍽️", "#F97316"),
    "transport": ("transport", "Transport", "🚗", "#3B82F6"),
    "transportation": ("transport", "Transport", "🚗", "#3B82F6"),
    "bills": ("bills", "Bills", "💡", "#EAB308"),
    "bills & utilities": ("bills", "Bills", "💡", "#EAB308"),
    "utilities": ("bills", "Bills", "💡", "#EAB308"),
    "shopping": ("shopping", "Shopping", "🛍️", "#A855F7"),
    "personal spending": ("shopping", "Shopping", "🛍️", "#A855F7"),
    "entertainment": ("entertainment", "Entertainment", "🎮", "#EC4899"),
    "savings": ("savings", "Savings", "🐷", "#00E599"),
    "savings & investments": ("savings", "Savings", "🐷", "#00E599"),
    "others": ("others", "Others", "📦", "#00A3A6"),
    "buffer": ("buffer", "Buffer Reserve", "🛡️", "#00A3A6"),
    "buffer reserve": ("buffer", "Buffer Reserve", "🛡️", "#00A3A6"),
    "emergency": ("emergency", "Emergency Reserve", "🛡️", "#10B981"),
    "emergency fund": ("emergency", "Emergency Reserve", "🛡️", "#10B981"),
    "rent": ("rent", "Rent & Housing", "🏠", "#10B981"),
    "rent & housing": ("rent", "Rent & Housing", "🏠", "#10B981"),
    "housing": ("rent", "Rent & Housing", "🏠", "#10B981"),
    "health": ("health", "Health & Medical", "🏥", "#EF4444"),
    "education": ("education", "Education", "📚", "#6366F1"),
    "family": ("family_support", "Family Support", "🤝", "#6366F1"),
    "family support": ("family_support", "Family Support", "🤝", "#6366F1"),
}

DEFAULT_WALLET_COLORS = ["#F97316", "#3B82F6", "#EAB308", "#00E599", "#A855F7", "#EC4899", "#00A3A6", "#10B981", "#6366F1"]

def normalize_wallet_id(name_or_id):
    raw = str(name_or_id or "").strip().lower()
    if raw in CANONICAL_WALLET_ALIASES:
        return CANONICAL_WALLET_ALIASES[raw][0]
    slug = re.sub(r"[^a-z0-9]+", "_", raw).strip("_")
    return slug or f"wallet_{int(time.time() * 1000)}"

def normalize_account(acc):
    if not isinstance(acc, dict):
        return acc
    raw_wallets = acc.get("wallets")
    if not isinstance(raw_wallets, list):
        raw_wallets = []

    seen_ids = {}
    clean_wallets = []
    for idx, w in enumerate(raw_wallets):
        if not isinstance(w, dict):
            continue
        name = str(w.get("name") or w.get("id") or f"Wallet {idx+1}").strip()
        wid = str(w.get("id") or normalize_wallet_id(name)).strip().lower()
        wid = re.sub(r"[^a-z0-9_]+", "_", wid).strip("_") or normalize_wallet_id(name)
        planned = round(max(0.0, float(w.get("planned") if w.get("planned") is not None else (w.get("total") or 0))), 2)
        remaining = round(max(0.0, float(w.get("remaining") or 0)), 2)

        if wid in seen_ids:
            # Deduplicate safely without losing actual funds
            existing = seen_ids[wid]
            existing["planned"] = round(max(existing["planned"], planned), 2)
            existing["total"] = existing["planned"]
            existing["remaining"] = round(existing["remaining"] + remaining, 2)
            continue

        clean_w = {
            "id": wid,
            "name": name,
            "planned": planned,
            "total": planned,
            "remaining": remaining,
            "color": w.get("color") or DEFAULT_WALLET_COLORS[idx % len(DEFAULT_WALLET_COLORS)],
            "icon": w.get("icon") or "💼",
            "ai_plan_id": w.get("ai_plan_id") or w.get("aiPlanId") or None,
            "purpose": w.get("purpose") or "",
            "subwallets": w.get("subwallets") if isinstance(w.get("subwallets"), list) else []
        }
        seen_ids[wid] = clean_w
        clean_wallets.append(clean_w)

    acc["wallets"] = clean_wallets
    primary_funded_sum = round(sum(w["remaining"] for w in clean_wallets), 2)
    total_planned_sum = round(sum(w["planned"] for w in clean_wallets), 2)

    if acc.get("main_wallet_balance") is not None:
        main_bal = round(max(0.0, float(acc["main_wallet_balance"])), 2)
    elif acc.get("mainWalletBalance") is not None:
        main_bal = round(max(0.0, float(acc["mainWalletBalance"])), 2)
    else:
        raw_rec = float(acc.get("recorded_balance") if acc.get("recorded_balance") is not None else (acc.get("recordedBalance") or 0))
        if raw_rec >= primary_funded_sum:
            main_bal = round(raw_rec - primary_funded_sum, 2)
        else:
            # Preserve legacy balance as unassigned Main Wallet cash so no user funds vanish
            main_bal = round(max(0.0, raw_rec), 2)

    total_actual_funds = round(main_bal + primary_funded_sum, 2)

    acc["main_wallet_balance"] = main_bal
    acc["mainWalletBalance"] = main_bal
    acc["primary_wallets_funded"] = primary_funded_sum
    acc["primaryWalletsFunded"] = primary_funded_sum
    acc["recorded_balance"] = total_actual_funds
    acc["recordedBalance"] = total_actual_funds
    acc["total_allocated"] = total_planned_sum
    acc["totalAllocated"] = total_planned_sum
    acc["currency"] = acc.get("currency") or (acc.get("settings") or {}).get("currency") or "NGN"

    if not isinstance(acc.get("ai_plans"), list):
        acc["ai_plans"] = acc.get("aiPlans") if isinstance(acc.get("aiPlans"), list) else []
    acc["aiPlans"] = acc["ai_plans"]

    active_pid = acc.get("active_ai_plan_id") or acc.get("activeAiPlanId")
    acc["active_ai_plan_id"] = active_pid
    acc["activeAiPlanId"] = active_pid

    pending_plan = acc.get("pending_ai_plan") if acc.get("pending_ai_plan") is not None else acc.get("pendingAiPlan")
    acc["pending_ai_plan"] = pending_plan
    acc["pendingAiPlan"] = pending_plan

    if not isinstance(acc.get("transactions"), list):
        acc["transactions"] = []
    if not isinstance(acc.get("pending_ai_actions"), list):
        acc["pending_ai_actions"] = []
    if not isinstance(acc.get("executed_action_ids"), dict):
        acc["executed_action_ids"] = {}
    if acc.get("intended_budget") is None:
        acc["intended_budget"] = acc.get("intendedBudget") or acc["total_allocated"]
    acc["intendedBudget"] = acc["intended_budget"]
    if acc.get("occupation") is None:
        acc["occupation"] = ""
    if acc.get("setup_draft") is None:
        acc["setup_draft"] = acc.get("setupDraft")
    acc["setupDraft"] = acc["setup_draft"]
    if not isinstance(acc.get("goals"), list):
        acc["goals"] = []
    if not isinstance(acc.get("settings"), dict):
        acc["settings"] = {"currency": acc["currency"]}
    acc["settings"]["currency"] = acc["currency"]
    return acc

def is_free_plan_user(user):
    if not isinstance(user, dict):
        return True
    tier = str(user.get("plan_tier") or user.get("plan") or "junior").strip().lower()
    if any(paid in tier for paid in ("senior", "manager", "partner")):
        return False
    return True

def compute_user_total_held_ngn(user):
    """Sums actual held funds (Main Wallet + Primary Wallets) across ALL accounts of this user (NEVER planned allocations)."""
    if not isinstance(user, dict):
        return 0.0
    total = 0.0
    for acc in (user.get("accounts") or []):
        normalize_account(acc)
        curr = str(acc.get("currency") or "NGN").upper()
        rate = FX_TO_NGN.get(curr, 1.0)
        total += float(acc.get("recorded_balance", 0) or 0) * rate
    return round(total, 2)

def get_free_limit_status(user):
    is_free = is_free_plan_user(user)
    cur_ngn = compute_user_total_held_ngn(user)
    rem_ngn = round(max(0.0, FREE_ACCOUNT_MAX_BALANCE_NGN - cur_ngn), 2) if is_free else None
    util_pct = min(100.0, round((cur_ngn / FREE_ACCOUNT_MAX_BALANCE_NGN) * 100.0, 1)) if is_free else 0.0
    return {
        "is_free_plan": is_free,
        "plan_name": str((user or {}).get("plan") or (user or {}).get("plan_tier") or "Junior Free"),
        "max_balance_ngn": FREE_ACCOUNT_MAX_BALANCE_NGN if is_free else None,
        "current_total_held_ngn": cur_ngn,
        "current_held_ngn": cur_ngn,
        "remaining_room_ngn": rem_ngn,
        "remaining_capacity_ngn": rem_ngn,
        "utilization_pct": util_pct
    }

def check_free_account_balance_limit(user, added_amount, currency="NGN"):
    """
    Strictly enforces the ₦500,000 maximum actual holding balance across ALL accounts & wallets
    belonging to a Free (Junior) user. Applies ONLY to actual funds, never planned allocations.
    """
    info = get_free_limit_status(user)
    if not info["is_free_plan"]:
        return True, None, info
    curr = str(currency or "NGN").upper()
    rate = FX_TO_NGN.get(curr, 1.0)
    added_ngn = round(max(0.0, float(added_amount or 0)) * rate, 2)
    if added_ngn <= 0:
        return True, None, info
    cur_ngn = info["current_total_held_ngn"]
    resulting_ngn = round(cur_ngn + added_ngn, 2)
    if resulting_ngn > FREE_ACCOUNT_MAX_BALANCE_NGN + 0.01:
        rem_ngn = info["remaining_room_ngn"]
        msg = (
            f"Free account maximum holding balance limit (₦{FREE_ACCOUNT_MAX_BALANCE_NGN:,.0f}) exceeded! "
            f"Your total actual held balance across all accounts & wallets is ₦{cur_ngn:,.0f}. "
            f"You can add up to ₦{rem_ngn:,.0f} more on the Free (Junior) plan, or upgrade to Senior for higher limits."
        )
        return False, msg, info
    return True, None, info

def _clone_wallets_for_allocation_mirror(source_wallets, existing_target_wallets, plan_id):
    """Synchronizes planned primary wallets & sub-wallets onto a target account WITHOUT inflating its actual held balances."""
    ex_by_id = {w["id"]: w for w in (existing_target_wallets or [])}
    ex_by_name = {w["name"].strip().lower(): w for w in (existing_target_wallets or [])}
    matched = set()
    synced = []

    for sw in (source_wallets or []):
        planned_val = round(float(sw.get("planned") if sw.get("planned") is not None else (sw.get("total") or 0)), 2)
        if planned_val <= 0 and not sw.get("ai_plan_id"):
            continue
        match = ex_by_id.get(sw["id"]) or ex_by_name.get(sw["name"].strip().lower())
        actual_rem = round(float(match.get("remaining", 0) or 0), 2) if match else 0.0
        if match:
            matched.add(match["id"])

        unassigned_actual = actual_rem
        synced_subs = []
        for sidx, ss in enumerate(sw.get("subwallets") or []):
            s_alloc = round(float(ss.get("allocated") or 0), 2)
            s_rem = round(min(s_alloc, max(0.0, unassigned_actual)), 2)
            unassigned_actual = round(max(0.0, unassigned_actual - s_rem), 2)
            synced_subs.append({
                "id": ss.get("id") or f"sub_{sw['id']}_{sidx+1}",
                "name": ss["name"],
                "icon": ss.get("icon") or "📁",
                "purpose": ss.get("purpose") or "",
                "allocated": s_alloc,
                "spent": 0.0,
                "remaining": s_rem
            })

        synced.append({
            "id": match["id"] if match else sw["id"],
            "name": sw["name"],
            "icon": sw.get("icon") or "💼",
            "color": sw.get("color") or "#00E599",
            "purpose": sw.get("purpose") or "",
            "planned": planned_val,
            "total": planned_val,
            "remaining": actual_rem,
            "ai_plan_id": plan_id,
            "subwallets": synced_subs
        })

    # Never lose real cash on any existing wallet
    for ew in (existing_target_wallets or []):
        if ew["id"] not in matched and float(ew.get("remaining", 0) or 0) > 0:
            ew["planned"] = 0.0
            ew["total"] = 0.0
            ew["ai_plan_id"] = None
            synced.append(ew)

    return synced

def sync_approved_plan_across_core_accounts(user, approved_plan, committed_wallets):
    """Synchronizes an approved AI Allocation Plan simultaneously across BOTH Main Account and Allocation Account."""
    ensure_user_accounts(user)
    plan_id = approved_plan.get("id")
    intended = float(approved_plan.get("intended_budget") or approved_plan.get("total_planned") or 0)
    occupation = approved_plan.get("occupation") or ""

    for acc in user.get("accounts", []):
        role = acc.get("role")
        if role not in ("main", "allocation"):
            continue
        acc["wallets"] = _clone_wallets_for_allocation_mirror(committed_wallets, acc.get("wallets", []), plan_id)
        acc["active_ai_plan_id"] = plan_id
        acc["activeAiPlanId"] = plan_id
        acc["intended_budget"] = intended
        acc["intendedBudget"] = intended
        if occupation:
            acc["occupation"] = occupation
        acc["pending_ai_plan"] = None
        acc["pendingAiPlan"] = None
        acc["setup_draft"] = None
        acc["setupDraft"] = None
        acc["setup_completed"] = True
        acc["setup_stage"] = "completed"

        # Record approved plan in account's ai_plans without duplicates
        existing_plans = [p for p in (acc.get("ai_plans") or []) if p.get("id") != plan_id]
        for p in existing_plans:
            if p.get("status") in ("approved", "pending_review"):
                p["status"] = "superseded"
        acc["ai_plans"] = [dict(approved_plan, account_id=acc["id"])] + existing_plans[:19]
        acc["aiPlans"] = acc["ai_plans"]
        normalize_account(acc)

def ensure_user_accounts(user):
    if not isinstance(user, dict):
        return user
    accounts = user.get("accounts")
    if not isinstance(accounts, list) or len(accounts) == 0:
        acc_id = user.get("active_account_id") or "acc_main"
        accounts = [{
            "id": acc_id,
            "name": "Main Account",
            "role": "main",
            "type": "Main Account",
            "icon": "🏦",
            "currency": (user.get("settings") or {}).get("currency") or "NGN",
            "recorded_balance": user.get("recorded_balance", 0),
            "main_wallet_balance": user.get("main_wallet_balance"),
            "total_allocated": user.get("total_allocated", 0),
            "discipline_score": user.get("discipline_score", 87),
            "wallets": user.get("wallets") or [],
            "transactions": user.get("transactions") or [],
            "goals": user.get("goals") or [],
            "settings": user.get("settings") or {"currency": "NGN"},
            "ai_plans": user.get("ai_plans") or [],
            "active_ai_plan_id": user.get("active_ai_plan_id"),
            "pending_ai_plan": user.get("pending_ai_plan")
        }]
        user["accounts"] = accounts
        user["active_account_id"] = acc_id

    # Ensure primary account is tagged role="main"
    main_acc = next((a for a in user["accounts"] if a.get("role") == "main"), None)
    if main_acc is None:
        main_acc = user["accounts"][0]
        main_acc["role"] = "main"
        if main_acc.get("name") in ("Personal Account", "", None):
            main_acc["name"] = "Main Account"
        if not main_acc.get("type") or main_acc.get("type") == "Personal":
            main_acc["type"] = "Main Account"
        if not main_acc.get("icon") or main_acc.get("icon") == "👤":
            main_acc["icon"] = "🏦"

    normalize_account(main_acc)

    # Guarantee dedicated Allocation Account exists & mirrors approved AI allocations (with independent actual balance!)
    alloc_acc = next((a for a in user["accounts"] if a.get("role") == "allocation" or a.get("id") == "acc_allocation"), None)
    if alloc_acc is None:
        mirrored_wallets = _clone_wallets_for_allocation_mirror(
            main_acc.get("wallets", []),
            [],
            main_acc.get("active_ai_plan_id")
        )
        alloc_acc = {
            "id": "acc_allocation",
            "name": "Allocation Account",
            "role": "allocation",
            "type": "Allocation Account",
            "icon": "🎯",
            "currency": main_acc.get("currency") or "NGN",
            "main_wallet_balance": 0.0,
            "recorded_balance": 0.0,
            "total_allocated": sum(w["planned"] for w in mirrored_wallets),
            "intended_budget": main_acc.get("intended_budget") or sum(w["planned"] for w in mirrored_wallets),
            "occupation": main_acc.get("occupation") or "",
            "discipline_score": main_acc.get("discipline_score", 87),
            "wallets": mirrored_wallets,
            "transactions": [],
            "goals": [],
            "settings": {"currency": main_acc.get("currency") or "NGN", "overspendAlerts": True, "inflowPrompts": True},
            "ai_plans": [dict(p, account_id="acc_allocation") for p in (main_acc.get("ai_plans") or [])[:5]],
            "active_ai_plan_id": main_acc.get("active_ai_plan_id"),
            "pending_ai_plan": None
        }
        # Insert Allocation Account right after Main Account
        user["accounts"].insert(1, alloc_acc)
    else:
        alloc_acc["role"] = "allocation"
        if not alloc_acc.get("type"):
            alloc_acc["type"] = "Allocation Account"

    for i, a in enumerate(user["accounts"]):
        user["accounts"][i] = normalize_account(a)

    active_id = user.get("active_account_id")
    if not any(a.get("id") == active_id for a in user["accounts"]):
        user["active_account_id"] = user["accounts"][0]["id"]

    sync_user_from_active_account(user)
    return user

def sync_user_from_active_account(user, account_id=None):
    accounts = user.get("accounts") or []
    if not accounts:
        return None
    target_id = account_id or user.get("active_account_id")
    active = next((a for a in accounts if a.get("id") == target_id), accounts[0])
    normalize_account(active)
    user["active_account_id"] = active["id"]
    user["wallets"] = active["wallets"]
    user["main_wallet_balance"] = active["main_wallet_balance"]
    user["recorded_balance"] = active["recorded_balance"]
    user["total_allocated"] = active["total_allocated"]
    user["transactions"] = active["transactions"]
    user["goals"] = active["goals"]
    user["settings"] = active["settings"]
    user["ai_plans"] = active["ai_plans"]
    user["active_ai_plan_id"] = active["active_ai_plan_id"]
    user["pending_ai_plan"] = active["pending_ai_plan"]
    return active

def get_user_and_account(email, account_id=None):
    email_key = (email or "").strip().lower()
    if email_key not in ACCOUNTS_DB:
        return None, None
    user = ensure_user_accounts(ACCOUNTS_DB[email_key])
    accounts = user["accounts"]
    active = next((a for a in accounts if a.get("id") == account_id), None) if account_id else None
    if active is None:
        active = next((a for a in accounts if a.get("id") == user.get("active_account_id")), accounts[0])
    normalize_account(active)
    return user, active

def build_validated_pending_plan(raw_wallets, account, title="AI Personalized Budget Plan", summary="", source="gemini"):
    seen = {}
    clean_allocs = []
    for idx, item in enumerate(raw_wallets or []):
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        wid = normalize_wallet_id(item.get("id") or name)
        alias = CANONICAL_WALLET_ALIASES.get(name.lower())
        icon = item.get("icon") or (alias[2] if alias else "💼")
        color = item.get("color") or (alias[3] if alias else DEFAULT_WALLET_COLORS[idx % len(DEFAULT_WALLET_COLORS)])
        amt = round(max(0.0, float(item.get("planned") if item.get("planned") is not None else (item.get("amount") or 0))), 2)
        purpose = str(item.get("purpose") or "").strip()

        if wid in seen:
            seen[wid]["planned"] = round(seen[wid]["planned"] + amt, 2)
            seen[wid]["amount"] = seen[wid]["planned"]
            continue

        entry = {
            "id": wid,
            "name": name,
            "planned": amt,
            "amount": amt,
            "icon": icon,
            "color": color,
            "purpose": purpose
        }
        seen[wid] = entry
        clean_allocs.append(entry)

    if not clean_allocs:
        return None

    total_planned = round(sum(w["planned"] for w in clean_allocs), 2)
    available_funds = round(float(account.get("recorded_balance", 0) or 0), 2) if account else total_planned
    main_bal = round(float(account.get("main_wallet_balance", 0) or 0), 2) if account else 0.0
    currency = (account or {}).get("currency") or "NGN"

    plan_id = f"aiplan_{int(time.time() * 1000)}"
    plan_obj = {
        "id": plan_id,
        "plan_id": plan_id,
        "account_id": (account or {}).get("id"),
        "title": title or "AI Personalized Budget Plan",
        "summary": summary or "Personalized primary wallet allocation generated by RAYFOLIO AI.",
        "source": source,
        "status": "pending_review",
        "currency": currency,
        "total_planned": total_planned,
        "total_allocated": total_planned,
        "available_for_allocation": available_funds,
        "main_wallet_balance": main_bal,
        "unallocated_buffer": round(max(0.0, available_funds - total_planned), 2),
        "exceeds_available": total_planned > available_funds + 0.01,
        "wallets": clean_allocs
    }
    return plan_obj

def extract_ai_plan_from_reply(raw_reply, account, source="gemini"):
    if not raw_reply:
        return raw_reply, None
    pattern = r"<<<RAYFOLIO_PLAN_JSON>>>\s*(\{.*?\})\s*<<<END_RAYFOLIO_PLAN_JSON>>>"
    match = re.search(pattern, raw_reply, re.DOTALL)
    if not match:
        return raw_reply, None

    json_str = match.group(1).strip()
    clean_reply = (raw_reply[:match.start()] + raw_reply[match.end():]).strip()
    try:
        parsed = json.loads(json_str)
        raw_wallets = parsed.get("wallets") or []
        plan = build_validated_pending_plan(
            raw_wallets,
            account,
            title=parsed.get("title") or "AI Personalized Budget Plan",
            summary=parsed.get("summary") or parsed.get("explanation") or "",
            source=source
        )
        return clean_reply, plan
    except Exception as e:
        print(f"[AI Plan Parse Warning] Failed to parse AI plan JSON: {e}", file=sys.stderr)
        return clean_reply, None

def store_pending_ai_plan(user, account, plan):
    if not user or not account or not plan:
        return
    for p in account.get("ai_plans", []):
        if p.get("status") == "pending_review":
            p["status"] = "superseded"
    account["pending_ai_plan"] = plan
    account["pendingAiPlan"] = plan
    account["ai_plans"].insert(0, plan)
    account["ai_plans"] = account["ai_plans"][:20]
    account["aiPlans"] = account["ai_plans"]
    sync_user_from_active_account(user, account["id"])
    save_accounts(ACCOUNTS_DB)

def approve_ai_plan_for_account(user, account, plan_id, raw_allocations, title=None, summary=None):
    normalize_account(account)

    if not isinstance(raw_allocations, list) or len(raw_allocations) == 0:
        return None, ("At least one primary wallet category is required to approve a budget plan.", "EMPTY_PLAN")

    seen_ids = set()
    seen_names = set()
    clean_allocs = []
    for idx, item in enumerate(raw_allocations):
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            return None, ("Every primary wallet in the plan must have a valid name.", "INVALID_WALLET_NAME")
        name_key = name.lower()
        wid = str(item.get("id") or normalize_wallet_id(name)).strip().lower()
        wid = re.sub(r"[^a-z0-9_]+", "_", wid).strip("_") or normalize_wallet_id(name)

        if wid in seen_ids or name_key in seen_names:
            return None, (f"Duplicate primary wallet detected: '{name}'. Each category must appear only once.", "DUPLICATE_WALLET")

        try:
            planned = round(float(item.get("planned") if item.get("planned") is not None else (item.get("total") if item.get("total") is not None else item.get("amount", 0))), 2)
        except Exception:
            return None, (f"Invalid allocation amount for '{name}'.", "INVALID_AMOUNT")

        if planned < 0:
            return None, (f"Planned allocation for '{name}' cannot be negative.", "NEGATIVE_AMOUNT")

        seen_ids.add(wid)
        seen_names.add(name_key)
        alias = CANONICAL_WALLET_ALIASES.get(name_key)
        clean_allocs.append({
            "id": wid,
            "name": name,
            "planned": planned,
            "amount": planned,
            "icon": item.get("icon") or (alias[2] if alias else "💼"),
            "color": item.get("color") or (alias[3] if alias else DEFAULT_WALLET_COLORS[idx % len(DEFAULT_WALLET_COLORS)]),
            "purpose": str(item.get("purpose") or "").strip()
        })

    total_planned = round(sum(a["planned"] for a in clean_allocs), 2)
    available_funds = round(float(account.get("recorded_balance", 0) or 0), 2)

    if total_planned > available_funds + 0.01:
        return None, (
            f"Over-allocated! Total planned allocation ({total_planned:,.2f}) exceeds your total available account funds ({available_funds:,.2f}). Please reduce category allocations or deposit funds into your Main Wallet first.",
            "OVER_ALLOCATED"
        )

    final_plan_id = plan_id or f"aiplan_{int(time.time() * 1000)}"
    existing_pending = account.get("pending_ai_plan") or {}
    approved_plan = {
        "id": final_plan_id,
        "plan_id": final_plan_id,
        "account_id": account["id"],
        "title": title or existing_pending.get("title") or "Approved Primary Budget Plan",
        "summary": summary or existing_pending.get("summary") or "Approved allocation connected to Main Wallet.",
        "source": existing_pending.get("source") or "ai_plan_review",
        "status": "approved",
        "currency": account.get("currency", "NGN"),
        "total_planned": total_planned,
        "total_allocated": total_planned,
        "available_for_allocation": available_funds,
        "unallocated_buffer": round(max(0.0, available_funds - total_planned), 2),
        "wallets": clean_allocs
    }

    # Mark previous approved/pending plans superseded
    updated_history = []
    replaced = False
    for p in account.get("ai_plans", []):
        if p.get("id") == final_plan_id:
            updated_history.append(approved_plan)
            replaced = True
        else:
            if p.get("status") in ("approved", "pending_review"):
                p["status"] = "superseded"
            updated_history.append(p)
    if not replaced:
        updated_history.insert(0, approved_plan)

    account["ai_plans"] = updated_history[:20]
    account["aiPlans"] = account["ai_plans"]
    account["active_ai_plan_id"] = final_plan_id
    account["activeAiPlanId"] = final_plan_id
    account["pending_ai_plan"] = None
    account["pendingAiPlan"] = None

    # Reconcile Primary Wallets WITHOUT inflating actual balances!
    existing_by_id = {w["id"]: w for w in account.get("wallets", [])}
    existing_by_name = {w["name"].strip().lower(): w for w in account.get("wallets", [])}
    matched_existing_ids = set()
    new_wallets = []

    for alloc in clean_allocs:
        match = existing_by_id.get(alloc["id"]) or existing_by_name.get(alloc["name"].strip().lower())
        if match:
            matched_existing_ids.add(match["id"])
            # Update planned limit & plan link ONLY; preserve actual funded balance!
            match["name"] = alloc["name"]
            match["planned"] = alloc["planned"]
            match["total"] = alloc["planned"]
            match["icon"] = alloc["icon"] or match.get("icon", "💼")
            match["color"] = alloc["color"] or match.get("color", "#00E599")
            match["purpose"] = alloc["purpose"] or match.get("purpose", "")
            match["ai_plan_id"] = final_plan_id
            new_wallets.append(match)
        else:
            # Brand-new wallet starts with ACTUAL remaining = 0 until explicitly funded!
            new_wallets.append({
                "id": alloc["id"],
                "name": alloc["name"],
                "planned": alloc["planned"],
                "total": alloc["planned"],
                "remaining": 0.0,
                "icon": alloc["icon"],
                "color": alloc["color"],
                "purpose": alloc["purpose"],
                "ai_plan_id": final_plan_id,
                "subwallets": []
            })

    # Keep any unmatched wallet ONLY if it holds actual money (set planned = 0 so no real cash is lost)
    for w in account.get("wallets", []):
        if w["id"] not in matched_existing_ids and float(w.get("remaining", 0) or 0) > 0:
            w["planned"] = 0.0
            w["total"] = 0.0
            w["ai_plan_id"] = None
            new_wallets.append(w)

    account["wallets"] = new_wallets
    normalize_account(account)
    sync_approved_plan_across_core_accounts(user, approved_plan, new_wallets)
    user["has_plan"] = True
    sync_user_from_active_account(user, account["id"])
    save_accounts(ACCOUNTS_DB)
    return approved_plan, None

def execute_wallet_transfer_for_account(user, account, transfer_type, from_id, to_id, amount=0, note=""):
    normalize_account(account)
    txs_created = []
    total_moved = 0.0

    if transfer_type == "fund_approved_plan":
        avail_main = float(account["main_wallet_balance"])
        if avail_main <= 0:
            return None, ("Your Main Wallet has no unassigned funds available to transfer. Deposit funds first.", "INSUFFICIENT_MAIN_WALLET")

        for w in account["wallets"]:
            if avail_main <= 0:
                break
            gap = round(max(0.0, float(w.get("planned", 0)) - float(w.get("remaining", 0))), 2)
            if gap <= 0:
                continue
            move_amt = round(min(gap, avail_main), 2)
            if move_amt <= 0:
                continue
            w["remaining"] = round(float(w["remaining"]) + move_amt, 2)
            avail_main = round(avail_main - move_amt, 2)
            total_moved = round(total_moved + move_amt, 2)
            iso_ts, disp_ts = now_iso_and_display()
            tx = {
                "id": f"tx_fund_{int(time.time() * 1000)}_{w['id']}",
                "reference": generate_tx_reference("RF-TRF"),
                "name": f"Main Wallet → {w['name']} (Plan Funding)",
                "category": f"Wallet Transfer • {w['name']}",
                "walletId": w["id"],
                "fromWallet": "main",
                "toWallet": w["id"],
                "sourceWallet": "main",
                "sourceWalletName": "Main Wallet",
                "destinationWallet": w["id"],
                "destinationWalletName": w["name"],
                "type": "transfer",
                "direction": "main_to_wallet",
                "amount": move_amt,
                "timestamp": iso_ts,
                "dateTime": disp_ts,
                "status": "Completed",
                "channel": "Main Wallet",
                "initiatedBy": "User",
                "aiPlanId": account.get("active_ai_plan_id"),
                "icon": "⇄"
            }
            account["transactions"].insert(0, tx)
            txs_created.append(tx)

        if not txs_created:
            return None, ("All primary wallets are already fully funded up to their approved plan allocations!", "ALREADY_FUNDED")

        account["main_wallet_balance"] = avail_main
        normalize_account(account)
        sync_user_from_active_account(user, account["id"])
        save_accounts(ACCOUNTS_DB)
        return {"transfers_executed": len(txs_created), "total_transferred": total_moved, "transactions": txs_created}, None

    try:
        amt = round(float(amount or 0), 2)
    except Exception:
        return None, ("Invalid transfer amount.", "INVALID_AMOUNT")

    if amt <= 0:
        return None, ("Transfer amount must be greater than zero.", "INVALID_AMOUNT")

    if transfer_type == "main_to_wallet":
        target = next((w for w in account["wallets"] if w["id"] == to_id), None)
        if not target:
            return None, ("Destination primary wallet not found.", "WALLET_NOT_FOUND")
        if amt > account["main_wallet_balance"] + 0.001:
            return None, (f"Insufficient Main Wallet available funds ({account['main_wallet_balance']:,.2f}).", "INSUFFICIENT_MAIN_WALLET")
        account["main_wallet_balance"] = round(account["main_wallet_balance"] - amt, 2)
        target["remaining"] = round(target["remaining"] + amt, 2)
        iso_ts, disp_ts = now_iso_and_display()
        tx = {
            "id": f"tx_trf_{int(time.time() * 1000)}",
            "reference": generate_tx_reference("RF-TRF"),
            "name": note or f"Main Wallet → {target['name']}",
            "category": f"Wallet Transfer • {target['name']}",
            "walletId": target["id"],
            "fromWallet": "main",
            "toWallet": target["id"],
            "sourceWallet": "main",
            "sourceWalletName": "Main Wallet",
            "destinationWallet": target["id"],
            "destinationWalletName": target["name"],
            "type": "transfer",
            "direction": "main_to_wallet",
            "amount": amt,
            "timestamp": iso_ts,
            "dateTime": disp_ts,
            "status": "Completed",
            "channel": "Main Wallet",
            "initiatedBy": "User",
            "aiPlanId": target.get("ai_plan_id") or account.get("active_ai_plan_id"),
            "icon": "⇄"
        }
        account["transactions"].insert(0, tx)
        txs_created.append(tx)
        total_moved = amt

    elif transfer_type == "wallet_to_main":
        source = next((w for w in account["wallets"] if w["id"] == from_id), None)
        if not source:
            return None, ("Source primary wallet not found.", "WALLET_NOT_FOUND")
        if amt > source["remaining"] + 0.001:
            return None, (f"Insufficient actual balance in {source['name']} ({source['remaining']:,.2f}).", "INSUFFICIENT_WALLET_FUNDS")
        source["remaining"] = round(source["remaining"] - amt, 2)
        account["main_wallet_balance"] = round(account["main_wallet_balance"] + amt, 2)
        iso_ts, disp_ts = now_iso_and_display()
        tx = {
            "id": f"tx_trf_{int(time.time() * 1000)}",
            "reference": generate_tx_reference("RF-TRF"),
            "name": note or f"{source['name']} → Main Wallet",
            "category": f"Wallet Transfer • Main Wallet",
            "walletId": source["id"],
            "fromWallet": source["id"],
            "toWallet": "main",
            "sourceWallet": source["id"],
            "sourceWalletName": source["name"],
            "destinationWallet": "main",
            "destinationWalletName": "Main Wallet",
            "type": "transfer",
            "direction": "wallet_to_main",
            "amount": amt,
            "timestamp": iso_ts,
            "dateTime": disp_ts,
            "status": "Completed",
            "channel": "Main Wallet",
            "initiatedBy": "User",
            "icon": "⇄"
        }
        account["transactions"].insert(0, tx)
        txs_created.append(tx)
        total_moved = amt

    elif transfer_type == "wallet_to_wallet":
        if from_id == to_id:
            return None, ("Source and destination wallets must be different.", "SAME_WALLET")
        source = next((w for w in account["wallets"] if w["id"] == from_id), None)
        target = next((w for w in account["wallets"] if w["id"] == to_id), None)
        if not source or not target:
            return None, ("Source or destination wallet not found.", "WALLET_NOT_FOUND")
        if amt > source["remaining"] + 0.001:
            return None, (f"Insufficient actual balance in {source['name']} ({source['remaining']:,.2f}).", "INSUFFICIENT_WALLET_FUNDS")
        source["remaining"] = round(source["remaining"] - amt, 2)
        target["remaining"] = round(target["remaining"] + amt, 2)
        iso_ts, disp_ts = now_iso_and_display()
        tx = {
            "id": f"tx_trf_{int(time.time() * 1000)}",
            "reference": generate_tx_reference("RF-TRF"),
            "name": note or f"{source['name']} → {target['name']}",
            "category": f"Reallocation • {source['name']} to {target['name']}",
            "walletId": target["id"],
            "fromWallet": source["id"],
            "toWallet": target["id"],
            "sourceWallet": source["id"],
            "sourceWalletName": source["name"],
            "destinationWallet": target["id"],
            "destinationWalletName": target["name"],
            "type": "transfer",
            "direction": "wallet_to_wallet",
            "amount": amt,
            "timestamp": iso_ts,
            "dateTime": disp_ts,
            "status": "Completed",
            "channel": "Wallet",
            "initiatedBy": "User",
            "icon": "⇄"
        }
        account["transactions"].insert(0, tx)
        txs_created.append(tx)
        total_moved = amt
        account["discipline_score"] = min(100, int(account.get("discipline_score", 87)) + 1)
    else:
        return None, ("Unsupported transfer type.", "INVALID_TRANSFER_TYPE")

    normalize_account(account)
    sync_user_from_active_account(user, account["id"])
    save_accounts(ACCOUNTS_DB)
    return {"transfers_executed": len(txs_created), "total_transferred": total_moved, "transactions": txs_created}, None

def execute_wallet_deposit_for_account(user, account, amount, source="Deposit", destination="main"):
    with FINANCIAL_LOCK:
        normalize_account(account)
        try:
            amt = round(float(amount or 0), 2)
        except Exception:
            return None, ("Invalid deposit amount.", "INVALID_AMOUNT")
        if amt <= 0:
            return None, ("Deposit amount must be greater than zero.", "INVALID_AMOUNT")

        # Strict backend Free Account ₦500,000 holding limit check across ALL accounts & wallets!
        allowed, limit_err, _ = check_free_account_balance_limit(user, amt, account.get("currency", "NGN"))
        if not allowed:
            return None, (limit_err, "FREE_BALANCE_LIMIT_EXCEEDED")

        dest_wallet = None
        if destination and destination not in ("main", "unallocated"):
            dest_wallet = next((w for w in account["wallets"] if w["id"] == destination), None)

        if dest_wallet:
            dest_wallet["remaining"] = round(dest_wallet["remaining"] + amt, 2)
            tx_name = f"{source} Deposit → {dest_wallet['name']}"
            tx_cat = f"Income • {dest_wallet['name']}"
            tx_wid = dest_wallet["id"]
        else:
            account["main_wallet_balance"] = round(account["main_wallet_balance"] + amt, 2)
            tx_name = f"{source} Deposit → Main Wallet"
            tx_cat = "Income • Main Wallet"
            tx_wid = None

        iso_ts, disp_ts = now_iso_and_display()
        tx = {
            "id": f"tx_dep_{int(time.time() * 1000)}",
            "reference": generate_tx_reference("RF-DEP"),
            "name": tx_name,
            "category": tx_cat,
            "walletId": tx_wid,
            "sourceWallet": None,
            "sourceWalletName": source,
            "destinationWallet": dest_wallet["id"] if dest_wallet else "main",
            "destinationWalletName": dest_wallet["name"] if dest_wallet else "Main Wallet",
            "type": "deposit",
            "amount": amt,
            "timestamp": iso_ts,
            "dateTime": disp_ts,
            "status": "Completed",
            "channel": "Main Wallet",
            "initiatedBy": "User",
            "icon": "💰"
        }
        account["transactions"].insert(0, tx)
        normalize_account(account)
        sync_user_from_active_account(user, account["id"])
        save_accounts(ACCOUNTS_DB)
        return tx, None

def execute_wallet_spend_for_account(user, account, wallet_id, amount, description="Recorded Spending", subwallet_id=None):
    normalize_account(account)
    try:
        amt = round(float(amount or 0), 2)
    except Exception:
        return None, ("Invalid spending amount.", "INVALID_AMOUNT")
    if amt <= 0:
        return None, ("Spending amount must be greater than zero.", "INVALID_AMOUNT")

    wallet = next((w for w in account["wallets"] if w["id"] == wallet_id), None)
    if not wallet:
        return None, ("Selected primary wallet not found.", "WALLET_NOT_FOUND")
    if amt > wallet["remaining"] + 0.001:
        return None, (
            f"Insufficient funded balance in {wallet['name']} (Available: {wallet['remaining']:,.2f}). Transfer funds from your Main Wallet first before spending.",
            "INSUFFICIENT_WALLET_FUNDS"
        )

    wallet["remaining"] = round(wallet["remaining"] - amt, 2)
    cat_label = wallet["name"]
    if subwallet_id and isinstance(wallet.get("subwallets"), list):
        sub = next((s for s in wallet["subwallets"] if s.get("id") == subwallet_id), None)
        if sub:
            sub["spent"] = round(float(sub.get("spent", 0) or 0) + amt, 2)
            sub["remaining"] = round(max(0.0, float(sub.get("remaining", 0) or 0) - amt), 2)
            cat_label = f"{wallet['name']} • {sub.get('name')}"

    tx = {
        "id": f"tx_exp_{int(time.time() * 1000)}",
        "reference": generate_tx_reference("RF-EXP"),
        "name": description or f"{wallet['name']} Spending",
        "category": cat_label,
        "walletId": wallet["id"],
        "subwalletId": subwallet_id,
        "sourceWallet": wallet["id"],
        "sourceWalletName": wallet["name"],
        "destinationWallet": None,
        "destinationWalletName": None,
        "type": "withdrawal",
        "amount": -amt,
        "timestamp": now_iso_and_display()[0],
        "dateTime": now_iso_and_display()[1],
        "status": "Completed",
        "channel": "Wallet",
        "initiatedBy": "User",
        "icon": wallet.get("icon", "💸")
    }
    account["transactions"].insert(0, tx)
    normalize_account(account)
    sync_user_from_active_account(user, account["id"])
    save_accounts(ACCOUNTS_DB)
    return tx, None

# =========================================================================
# AI CHAT ACTION APPROVAL WORKFLOW + FINACLE CORE BANKING CONNECTOR
# =========================================================================
def now_iso_and_display():
    now = datetime.now()
    return now.isoformat(timespec="seconds"), now.strftime("%Y-%m-%d %H:%M:%S")

def generate_tx_reference(prefix="RF-AI"):
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    suffix = uuid.uuid4().hex[:4].upper()
    return f"{prefix}-{stamp}-{suffix}"

def get_finacle_status():
    connected = bool(FINACLE_API_URL and FINACLE_API_KEY)
    return {
        "connected": connected,
        "mode": "live" if connected else "not_connected",
        "endpoint_configured": bool(FINACLE_API_URL),
        "entity_id": FINACLE_ENTITY_ID or None,
        "supported_operations": [
            "finacle_deposit",
            "finacle_withdrawal",
            "finacle_transfer"
        ],
        "status_definitions": {
            "Completed": "Confirmed by Finacle — wallet balances updated and completed transaction logged.",
            "Pending": "Submitted to Finacle awaiting settlement — available wallet balance is NOT changed.",
            "Failed": "Processing error — available wallet balance is NOT changed.",
            "Rejected": "Rejected by Finacle or unconfigured gateway — available wallet balance is NOT changed."
        }
    }

def execute_finacle_gateway_call(operation_type, payload, idempotency_key):
    """
    Executes a real HTTP call to the configured Finacle Core Banking gateway.
    NEVER simulates a successful transaction when FINACLE_API_URL / FINACLE_API_KEY are absent.
    """
    if not (FINACLE_API_URL and FINACLE_API_KEY):
        return {
            "status": "Rejected",
            "finacle_ref": None,
            "code": "FINACLE_NOT_CONNECTED",
            "error": (
                "Finacle core banking gateway is not connected (FINACLE_API_URL and FINACLE_API_KEY "
                "are not configured in .env). RAYFOLIO does not simulate Finacle transactions — "
                "your available wallet balance was NOT changed."
            )
        }

    url = FINACLE_API_URL.rstrip("/") + "/transactions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {FINACLE_API_KEY}",
        "X-Idempotency-Key": str(idempotency_key)
    }
    if FINACLE_ENTITY_ID:
        headers["X-Finacle-Entity-Id"] = FINACLE_ENTITY_ID

    body = json.dumps({
        "operation": operation_type,
        "idempotencyKey": idempotency_key,
        **payload
    }).encode("utf-8")

    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp_data = json.loads(resp.read().decode("utf-8") or "{}")
            raw_status = str(resp_data.get("status") or "").strip().upper()
            fin_ref = resp_data.get("transactionReference") or resp_data.get("reference") or resp_data.get("id")
            if raw_status in ("CONFIRMED", "COMPLETED", "SUCCESS", "SETTLED"):
                return {"status": "Completed", "finacle_ref": fin_ref, "raw": resp_data}
            if raw_status in ("PENDING", "PROCESSING", "QUEUED"):
                return {
                    "status": "Pending",
                    "finacle_ref": fin_ref,
                    "raw": resp_data,
                    "message": "Finacle returned PENDING status. Available wallet balance will not change until settlement is confirmed."
                }
            return {
                "status": "Rejected",
                "finacle_ref": fin_ref,
                "code": "FINACLE_REJECTED",
                "error": resp_data.get("message") or f"Finacle rejected the operation (status: {raw_status or 'UNKNOWN'}). Balance unchanged."
            }
    except urllib.error.HTTPError as e:
        err_detail = ""
        try:
            err_detail = e.read().decode("utf-8", errors="ignore")[:240]
        except Exception:
            pass
        return {
            "status": "Failed",
            "finacle_ref": None,
            "code": f"FINACLE_HTTP_{e.code}",
            "error": f"Finacle gateway returned HTTP {e.code}. {err_detail or 'Operation failed; wallet balance unchanged.'}"
        }
    except Exception as e:
        return {
            "status": "Failed",
            "finacle_ref": None,
            "code": "FINACLE_NETWORK_ERROR",
            "error": f"Could not reach Finacle gateway ({e}). Wallet balance was NOT changed."
        }

def resolve_wallet_ref(account, ref):
    if ref is None:
        return None, None
    raw = str(ref).strip()
    if not raw:
        return None, None
    low = raw.lower()
    if low in ("main", "main wallet", "main_wallet", "unassigned", "unallocated"):
        return "main", "Main Wallet"
    wallets = account.get("wallets") or []
    # 1. Exact ID or normalized ID
    norm = normalize_wallet_id(raw)
    for w in wallets:
        if w.get("id", "").lower() == low or w.get("id", "").lower() == norm:
            return w["id"], w["name"]
    # 2. Exact name
    for w in wallets:
        if (w.get("name") or "").strip().lower() == low:
            return w["id"], w["name"]
    # 3. Substring match
    for w in wallets:
        wname = (w.get("name") or "").strip().lower()
        if low in wname or wname in low:
            return w["id"], w["name"]
    return None, None

def get_wallet_balance_for_ref(account, wallet_id):
    if wallet_id == "main":
        return float(account.get("main_wallet_balance", 0) or 0)
    w = next((x for x in (account.get("wallets") or []) if x.get("id") == wallet_id), None)
    return float(w.get("remaining", 0) or 0) if w else 0.0

def ensure_action_storage(account):
    if not isinstance(account.get("pending_ai_actions"), list):
        account["pending_ai_actions"] = []
    if not isinstance(account.get("executed_action_ids"), dict):
        account["executed_action_ids"] = {}

def resolve_subwallet_ref(parent_wallet, ref):
    if not parent_wallet or not ref:
        return None
    raw = str(ref).strip().lower()
    subs = parent_wallet.get("subwallets") or []
    for s in subs:
        if (s.get("id") or "").lower() == raw or (s.get("name") or "").strip().lower() == raw:
            return s
    for s in subs:
        sname = (s.get("name") or "").strip().lower()
        if raw in sname or sname in raw:
            return s
    return None

def find_subwallet_across_account(account, ref, preferred_parent_id=None):
    wallets = account.get("wallets") or []
    if preferred_parent_id:
        pw = next((w for w in wallets if w.get("id") == preferred_parent_id), None)
        if pw:
            sub = resolve_subwallet_ref(pw, ref)
            if sub:
                return pw, sub
    for w in wallets:
        sub = resolve_subwallet_ref(w, ref)
        if sub:
            return w, sub
    return None, None

def create_pending_ai_action(user, account, raw_action, source="gemini"):
    if not account or not isinstance(raw_action, dict):
        return None
    normalize_account(account)
    ensure_action_storage(account)

    raw_type = str(raw_action.get("action_type") or raw_action.get("type") or "").strip().lower()
    channel = str(raw_action.get("channel") or ("finacle" if raw_type.startswith("finacle") else "wallet")).strip().lower()
    if channel == "finacle" and not raw_type.startswith("finacle_"):
        raw_type = f"finacle_{raw_type}" if raw_type in ("deposit", "withdrawal", "transfer") else "finacle_transfer"

    valid_types = (
        "deposit", "withdrawal", "transfer", "wallet_adjustment", "primary_wallet_create",
        "subwallet_create", "subwallet_rename", "subwallet_adjust", "subwallet_move", "subwallet_delete",
        "finacle_deposit", "finacle_withdrawal", "finacle_transfer"
    )
    if raw_type not in valid_types:
        return None

    src_id, src_name = resolve_wallet_ref(account, raw_action.get("source_wallet"))
    dst_id, dst_name = resolve_wallet_ref(account, raw_action.get("destination_wallet"))
    parent_ref = raw_action.get("parent_wallet") or raw_action.get("destination_wallet") or raw_action.get("source_wallet")
    parent_id, parent_name = resolve_wallet_ref(account, parent_ref)
    if parent_id == "main":
        parent_id, parent_name = None, None

    wallet_name = str(raw_action.get("wallet_name") or raw_action.get("name") or "").strip()
    subwallet_name = str(raw_action.get("subwallet_name") or raw_action.get("subwallet") or "").strip()
    new_name = str(raw_action.get("new_name") or "").strip()
    sub_icon = str(raw_action.get("icon") or "📁").strip() or "📁"

    # Sensible defaults for single-sided operations
    if raw_type in ("deposit", "finacle_deposit") and not dst_id:
        dst_id, dst_name = "main", "Main Wallet"
    if raw_type in ("withdrawal", "finacle_withdrawal") and not src_id and dst_id:
        src_id, src_name = dst_id, dst_name
        dst_id, dst_name = None, None
    if raw_type == "wallet_adjustment" and not dst_id and src_id:
        dst_id, dst_name = src_id, src_name
        src_id, src_name = None, None

    try:
        amount = round(float(raw_action.get("amount") or 0), 2)
    except Exception:
        amount = 0.0

    new_planned = raw_action.get("new_planned_amount")
    if new_planned is not None:
        try:
            new_planned = round(float(new_planned), 2)
        except Exception:
            new_planned = None

    delta_mode = str(raw_action.get("delta_mode") or "set").strip().lower()

    # Pre-execution validation checks (NO balance mutation!)
    validation_ok = True
    validation_error = None
    target_wallet_obj = next((w for w in account["wallets"] if w["id"] == dst_id), None) if dst_id and dst_id != "main" else None
    parent_wallet_obj = next((w for w in account["wallets"] if w["id"] == parent_id), None) if parent_id else None
    resolved_sub_id = None

    if raw_type == "primary_wallet_create":
        if not wallet_name:
            wallet_name = subwallet_name
        wid_new = normalize_wallet_id(wallet_name) if wallet_name else None
        dst_id, dst_name = wid_new, wallet_name
        src_id, src_name = "main", "Main Wallet"
        if not wallet_name:
            validation_ok = False
            validation_error = "Please provide a name for the new Primary Wallet."
        elif amount < 0:
            validation_ok = False
            validation_error = "Planned allocation cannot be negative."
        elif any(w["id"] == wid_new or w["name"].strip().lower() == wallet_name.lower() for w in account["wallets"]):
            validation_ok = False
            validation_error = f"A Primary Wallet named '{wallet_name}' already exists."
        elif round(float(account["total_allocated"]) + amount, 2) > float(account["recorded_balance"]) + 0.01:
            free_cap = round(max(0.0, float(account["recorded_balance"]) - float(account["total_allocated"])), 2)
            validation_ok = False
            validation_error = f"Planned allocation ({amount:,.2f}) exceeds unallocated account capacity ({free_cap:,.2f}). Reduce amount or deposit funds first."

    elif raw_type == "subwallet_create":
        dst_id, dst_name = parent_id, parent_name
        src_id, src_name = parent_id, parent_name
        if not parent_wallet_obj:
            validation_ok = False
            avail_names = ", ".join(w["name"] for w in account["wallets"])
            validation_error = f"No matching Primary Wallet found. Please create a suitable Primary Wallet first or choose one of your existing Primary Wallets ({avail_names})."
        elif not subwallet_name:
            validation_ok = False
            validation_error = "Please provide a name for the new sub-wallet."
        elif amount <= 0:
            validation_ok = False
            validation_error = "Sub-wallet allocation amount must be greater than zero."
        else:
            existing_subs = parent_wallet_obj.get("subwallets") or []
            if any((s.get("name") or "").strip().lower() == subwallet_name.lower() for s in existing_subs):
                validation_ok = False
                validation_error = f"A sub-wallet named '{subwallet_name}' already exists under {parent_wallet_obj['name']}."
            else:
                used_alloc = sum(float(s.get("allocated", 0) or 0) for s in existing_subs)
                free_alloc = round(max(0.0, float(parent_wallet_obj.get("planned", 0) or 0) - used_alloc), 2)
                if amount > free_alloc + 0.01:
                    validation_ok = False
                    validation_error = (
                        f"Allocation ({amount:,.2f}) exceeds unassigned planned budget in {parent_wallet_obj['name']} "
                        f"(Free to assign: {free_alloc:,.2f} of {parent_wallet_obj['planned']:,.2f})."
                    )

    elif raw_type == "subwallet_rename":
        pw, sub = find_subwallet_across_account(account, subwallet_name, preferred_parent_id=parent_id)
        if not pw or not sub:
            validation_ok = False
            validation_error = f"Could not find sub-wallet '{subwallet_name}' to rename."
        elif not new_name:
            validation_ok = False
            validation_error = "Please provide the new name for the sub-wallet."
        elif any((s.get("name") or "").strip().lower() == new_name.lower() and s.get("id") != sub.get("id") for s in (pw.get("subwallets") or [])):
            validation_ok = False
            validation_error = f"Another sub-wallet named '{new_name}' already exists under {pw['name']}."
        else:
            parent_id, parent_name = pw["id"], pw["name"]
            dst_id, dst_name = pw["id"], pw["name"]
            subwallet_name = sub["name"]
            resolved_sub_id = sub["id"]

    elif raw_type == "subwallet_adjust":
        pw, sub = find_subwallet_across_account(account, subwallet_name, preferred_parent_id=parent_id)
        if not pw or not sub:
            validation_ok = False
            validation_error = f"Could not find sub-wallet '{subwallet_name}' to adjust."
        else:
            parent_id, parent_name = pw["id"], pw["name"]
            dst_id, dst_name = pw["id"], pw["name"]
            subwallet_name = sub["name"]
            resolved_sub_id = sub["id"]
            cur_alloc = float(sub.get("allocated", 0) or 0)
            cur_spent = float(sub.get("spent", 0) or 0)
            if new_planned is None:
                if delta_mode == "decrease":
                    new_planned = round(max(0.0, cur_alloc - abs(amount)), 2)
                elif delta_mode == "increase":
                    new_planned = round(cur_alloc + abs(amount), 2)
                else:
                    new_planned = round(max(0.0, abs(amount)), 2)
            other_alloc = sum(float(s.get("allocated", 0) or 0) for s in (pw.get("subwallets") or []) if s.get("id") != sub.get("id"))
            if new_planned < cur_spent - 0.01:
                validation_ok = False
                validation_error = f"Cannot reduce '{sub['name']}' allocation below already recorded spending ({cur_spent:,.2f})."
            elif round(other_alloc + new_planned, 2) > float(pw.get("planned", 0) or 0) + 0.01:
                validation_ok = False
                validation_error = f"Total sub-wallet allocations ({other_alloc + new_planned:,.2f}) would exceed {pw['name']}'s planned limit ({pw['planned']:,.2f})."
            amount = round(new_planned - cur_alloc, 2)

    elif raw_type == "subwallet_move":
        pw, sub = find_subwallet_across_account(account, subwallet_name, preferred_parent_id=src_id or parent_id)
        dest_pw = next((w for w in account["wallets"] if w["id"] == dst_id), None) if dst_id and dst_id != "main" else None
        if not pw or not sub:
            validation_ok = False
            validation_error = f"Could not find sub-wallet '{subwallet_name}' to move."
        elif not dest_pw:
            validation_ok = False
            validation_error = "Target destination Primary Wallet not found."
        elif pw["id"] == dest_pw["id"]:
            validation_ok = False
            validation_error = f"'{sub['name']}' is already under {dest_pw['name']}."
        else:
            src_id, src_name = pw["id"], pw["name"]
            parent_id, parent_name = dest_pw["id"], dest_pw["name"]
            dst_id, dst_name = dest_pw["id"], dest_pw["name"]
            subwallet_name = sub["name"]
            resolved_sub_id = sub["id"]
            sub_alloc = float(sub.get("allocated", 0) or 0)
            amount = sub_alloc
            dest_used = sum(float(s.get("allocated", 0) or 0) for s in (dest_pw.get("subwallets") or []))
            if any((s.get("name") or "").strip().lower() == sub["name"].lower() for s in (dest_pw.get("subwallets") or [])):
                validation_ok = False
                validation_error = f"Destination wallet {dest_pw['name']} already has a sub-wallet named '{sub['name']}'."
            elif round(dest_used + sub_alloc, 2) > float(dest_pw.get("planned", 0) or 0) + 0.01:
                validation_ok = False
                validation_error = f"Moving '{sub['name']}' ({sub_alloc:,.2f}) would exceed {dest_pw['name']}'s planned budget ({dest_pw['planned']:,.2f})."

    elif raw_type == "subwallet_delete":
        pw, sub = find_subwallet_across_account(account, subwallet_name, preferred_parent_id=parent_id)
        if not pw or not sub:
            validation_ok = False
            validation_error = f"Could not find sub-wallet '{subwallet_name}' to close."
        else:
            parent_id, parent_name = pw["id"], pw["name"]
            src_id, src_name = pw["id"], pw["name"]
            dst_id, dst_name = pw["id"], pw["name"]
            subwallet_name = sub["name"]
            resolved_sub_id = sub["id"]
            amount = float(sub.get("allocated", 0) or 0)

    elif raw_type == "wallet_adjustment":
        if not target_wallet_obj:
            validation_ok = False
            validation_error = "Target primary wallet not found in this account."
        else:
            cur_planned = float(target_wallet_obj.get("planned", 0) or 0)
            if new_planned is None:
                if delta_mode == "decrease":
                    new_planned = round(max(0.0, cur_planned - abs(amount)), 2)
                elif delta_mode == "increase":
                    new_planned = round(cur_planned + abs(amount), 2)
                else:
                    new_planned = round(max(0.0, abs(amount)), 2)
            if new_planned < 0:
                validation_ok = False
                validation_error = "Planned allocation cannot be negative."
            else:
                other_planned = sum(float(w.get("planned", 0) or 0) for w in account["wallets"] if w["id"] != target_wallet_obj["id"])
                if round(other_planned + new_planned, 2) > float(account["recorded_balance"]) + 0.01:
                    validation_ok = False
                    validation_error = f"New total planned allocation ({other_planned + new_planned:,.2f}) would exceed total available funds ({account['recorded_balance']:,.2f})."
                amount = round(new_planned - cur_planned, 2)
    else:
        if amount <= 0:
            validation_ok = False
            validation_error = "Transaction amount must be greater than zero."
        elif raw_type in ("withdrawal", "finacle_withdrawal"):
            if not src_id:
                validation_ok = False
                validation_error = "Source wallet not recognized."
            else:
                src_avail = get_wallet_balance_for_ref(account, src_id)
                if amount > src_avail + 0.001:
                    validation_ok = False
                    validation_error = f"Insufficient available funds in {src_name} (Available: {src_avail:,.2f})."
        elif raw_type in ("transfer", "finacle_transfer"):
            if not src_id or not dst_id:
                validation_ok = False
                validation_error = "Both source and destination wallets must be valid."
            elif src_id == dst_id:
                validation_ok = False
                validation_error = "Source and destination wallets must be different."
            else:
                src_avail = get_wallet_balance_for_ref(account, src_id)
                if amount > src_avail + 0.001:
                    validation_ok = False
                    validation_error = f"Insufficient available funds in {src_name} (Available: {src_avail:,.2f})."

    if raw_type in ("deposit", "finacle_deposit") and amount > 0 and user:
        allowed_free, free_err, _ = check_free_account_balance_limit(user, amount, account.get("currency", "NGN"))
        if not allowed_free:
            validation_ok = False
            validation_error = free_err

    fin_status = get_finacle_status()
    if channel == "finacle" and not fin_status["connected"]:
        validation_ok = False
        validation_error = (
            "Finacle Core Banking is not connected (FINACLE_API_URL / FINACLE_API_KEY not configured). "
            "Executing will be rejected safely without changing balances."
        )

    iso_ts, display_ts = now_iso_and_display()
    short_uid = uuid.uuid4().hex[:6]
    action_id = f"act_{int(time.time() * 1000)}_{short_uid}"
    idempotency_key = f"idem_{int(time.time() * 1000)}_{short_uid}"
    ref_prefix = "RF-FIN" if channel == "finacle" else ("RF-SUB" if raw_type.startswith("subwallet_") else "RF-AI")
    tx_ref = generate_tx_reference(ref_prefix)

    base_desc = str(raw_action.get("description") or "").strip()
    if not base_desc:
        if raw_type in ("transfer", "finacle_transfer"):
            base_desc = f"Transfer from {src_name or 'Source'} to {dst_name or 'Destination'}"
        elif raw_type in ("deposit", "finacle_deposit"):
            base_desc = f"Deposit into {dst_name or 'Main Wallet'}"
        elif raw_type in ("withdrawal", "finacle_withdrawal"):
            base_desc = f"Withdrawal from {src_name or 'Wallet'}"
        elif raw_type == "wallet_adjustment":
            base_desc = f"Update {dst_name or 'Wallet'} planned allocation to {new_planned:,.2f}"
        elif raw_type == "primary_wallet_create":
            base_desc = f"Create primary wallet '{wallet_name}' (Planned: {amount:,.2f})"
        elif raw_type == "subwallet_create":
            base_desc = f"Create sub-wallet '{subwallet_name}' under {parent_name or 'Primary Wallet'} ({amount:,.2f})"
        elif raw_type == "subwallet_rename":
            base_desc = f"Rename sub-wallet '{subwallet_name}' to '{new_name}' under {parent_name or 'Primary Wallet'}"
        elif raw_type == "subwallet_adjust":
            base_desc = f"Adjust sub-wallet '{subwallet_name}' allocation to {new_planned:,.2f} under {parent_name or 'Primary Wallet'}"
        elif raw_type == "subwallet_move":
            base_desc = f"Move sub-wallet '{subwallet_name}' from {src_name or 'Source'} to {dst_name or 'Destination'}"
        elif raw_type == "subwallet_delete":
            base_desc = f"Close sub-wallet '{subwallet_name}' under {parent_name or 'Primary Wallet'} (funds & history preserved)"

    if "ai chat" not in base_desc.lower():
        base_desc = f"{base_desc} (Initiated via AI Chat)"

    action_obj = {
        "action_id": action_id,
        "idempotency_key": idempotency_key,
        "reference": tx_ref,
        "account_id": account["id"],
        "currency": account.get("currency", "NGN"),
        "action_type": raw_type,
        "channel": channel,
        "source_wallet": src_id,
        "source_wallet_name": src_name,
        "destination_wallet": dst_id,
        "destination_wallet_name": dst_name,
        "parent_wallet": parent_id,
        "parent_wallet_name": parent_name,
        "wallet_name": wallet_name,
        "subwallet_id": resolved_sub_id,
        "subwallet_name": subwallet_name,
        "new_name": new_name,
        "icon": sub_icon,
        "amount": amount,
        "new_planned_amount": new_planned,
        "description": base_desc,
        "status": "awaiting_approval",
        "source": source,
        "validation_ok": validation_ok,
        "validation_error": validation_error,
        "finacle_connected": fin_status["connected"],
        "created_at": display_ts,
        "created_iso": iso_ts,
        "executed_transaction_id": None
    }

    account["pending_ai_actions"].insert(0, action_obj)
    account["pending_ai_actions"] = account["pending_ai_actions"][:30]
    if user:
        sync_user_from_active_account(user, account["id"])
        save_accounts(ACCOUNTS_DB)
    return action_obj

def _strip_structured_blocks(text):
    if not text:
        return ""
    cleaned = re.sub(r"```(?:json)?\s*<<<RAYFOLIO_(?:ACTION|PLAN)_JSON>>>.*?<<<END_RAYFOLIO_(?:ACTION|PLAN)_JSON>>>\s*```", "", text, flags=re.DOTALL)
    cleaned = re.sub(r"<<<RAYFOLIO_(?:ACTION|PLAN)_JSON>>>.*?<<<END_RAYFOLIO_(?:ACTION|PLAN)_JSON>>>", "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(r"<<<[^>]*>>>", "", cleaned)
    return cleaned.strip()

def extract_ai_action_from_reply(raw_reply, user, account, source="gemini"):
    if not raw_reply:
        return raw_reply, None
    pattern = r"<<<RAYFOLIO_ACTION_JSON>>>\s*(\{.*?\})\s*<<<END_RAYFOLIO_ACTION_JSON>>>"
    match = re.search(pattern, raw_reply, re.DOTALL)
    if not match:
        return _strip_structured_blocks(raw_reply), None
    json_str = match.group(1).strip()
    clean_reply = _strip_structured_blocks(raw_reply)
    try:
        parsed = json.loads(json_str)
        action_obj = create_pending_ai_action(user, account, parsed, source=source)
        return clean_reply, action_obj
    except Exception as e:
        print(f"[AI Action Parse Warning] Failed to parse AI action JSON: {e}", file=sys.stderr)
        return clean_reply, None

def execute_approved_ai_action(user, account, action_id, idempotency_key=None, session_id=None):
    normalize_account(account)
    ensure_action_storage(account)

    action = next((a for a in account["pending_ai_actions"] if a.get("action_id") == action_id), None)
    if not action:
        return None, ("Pending financial action not found.", "ACTION_NOT_FOUND", 404)

    idem = idempotency_key or action.get("idempotency_key") or action_id
    # Anti-duplicate / Idempotency protection
    if action.get("status") == "completed" or action_id in account["executed_action_ids"] or idem in account["executed_action_ids"]:
        existing_tx_id = action.get("executed_transaction_id") or account["executed_action_ids"].get(action_id) or account["executed_action_ids"].get(idem)
        existing_tx = next((t for t in account["transactions"] if t.get("id") == existing_tx_id), None)
        return None, (
            "Duplicate transaction prevented: this approved action has already been executed.",
            "DUPLICATE_TRANSACTION",
            409
        )

    if action.get("status") == "rejected":
        return None, ("This action was previously rejected and cannot be executed.", "ACTION_REJECTED", 400)

    act_type = action["action_type"]
    channel = action.get("channel", "wallet")
    src_id = action.get("source_wallet")
    src_name = action.get("source_wallet_name")
    dst_id = action.get("destination_wallet")
    dst_name = action.get("destination_wallet_name")
    amt = round(float(action.get("amount") or 0), 2)
    new_planned = action.get("new_planned_amount")
    iso_ts, display_ts = now_iso_and_display()
    tx_ref = action.get("reference") or generate_tx_reference("RF-FIN" if channel == "finacle" else "RF-AI")

    # 1. Re-validate funds at execution time (strict security check)
    if act_type in ("withdrawal", "finacle_withdrawal", "transfer", "finacle_transfer"):
        if amt <= 0:
            action["status"] = "failed"
            save_accounts(ACCOUNTS_DB)
            return None, ("Amount must be greater than zero.", "INVALID_AMOUNT", 400)
        if not src_id:
            action["status"] = "failed"
            save_accounts(ACCOUNTS_DB)
            return None, ("Source wallet not found.", "WALLET_NOT_FOUND", 400)
        src_avail = get_wallet_balance_for_ref(account, src_id)
        if amt > src_avail + 0.001:
            action["status"] = "failed"
            action["validation_error"] = f"Insufficient available funds in {src_name} ({src_avail:,.2f})."
            save_accounts(ACCOUNTS_DB)
            return None, (f"Insufficient available funds in {src_name} (Available: {src_avail:,.2f}). Operation blocked; balances unchanged.", "INSUFFICIENT_FUNDS", 400)

    if act_type in ("transfer", "finacle_transfer") and (not dst_id or src_id == dst_id):
        action["status"] = "failed"
        save_accounts(ACCOUNTS_DB)
        return None, ("Invalid transfer route: source and destination wallets must be valid and distinct.", "INVALID_ROUTE", 400)

    if act_type in ("deposit", "finacle_deposit"):
        if amt <= 0:
            action["status"] = "failed"
            save_accounts(ACCOUNTS_DB)
            return None, ("Deposit amount must be greater than zero.", "INVALID_AMOUNT", 400)
        with FINANCIAL_LOCK:
            allowed_free, free_err, _ = check_free_account_balance_limit(user, amt, account.get("currency", "NGN"))
            if not allowed_free:
                action["status"] = "rejected"
                action["validation_error"] = free_err
                save_accounts(ACCOUNTS_DB)
                return None, (free_err, "FREE_BALANCE_LIMIT_EXCEEDED", 400)

    # 2. Finacle Gateway Processing (NEVER simulated!)
    finacle_ref = None
    if channel == "finacle" or act_type.startswith("finacle_"):
        gw = execute_finacle_gateway_call(
            act_type,
            {
                "accountId": account["id"],
                "currency": account.get("currency", "NGN"),
                "sourceWallet": src_id,
                "destinationWallet": dst_id,
                "amount": amt,
                "reference": tx_ref,
                "description": action.get("description")
            },
            idem
        )
        gw_status = gw.get("status")
        finacle_ref = gw.get("finacle_ref")

        if gw_status == "Pending":
            # Record auditable Pending entry WITHOUT modifying any available balance!
            pending_tx = {
                "id": f"tx_fin_{int(time.time() * 1000)}",
                "reference": finacle_ref or tx_ref,
                "name": action["description"],
                "category": f"Finacle • {act_type.replace('finacle_', '').title()}",
                "walletId": dst_id if dst_id and dst_id != "main" else (src_id if src_id and src_id != "main" else None),
                "sourceWallet": src_id,
                "sourceWalletName": src_name,
                "destinationWallet": dst_id,
                "destinationWalletName": dst_name,
                "type": act_type,
                "amount": amt,
                "timestamp": iso_ts,
                "dateTime": display_ts,
                "status": "Pending",
                "channel": "Finacle via AI Chat",
                "initiatedBy": "AI Chat",
                "actionId": action_id,
                "icon": "🏛️"
            }
            account["transactions"].insert(0, pending_tx)
            action["status"] = "pending"
            action["executed_transaction_id"] = pending_tx["id"]
            sync_user_from_active_account(user, account["id"])
            save_accounts(ACCOUNTS_DB)
            return {
                "status": "pending",
                "action": action,
                "transaction": pending_tx,
                "updated_balances": _build_balance_snapshot(account, [src_id, dst_id]),
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"],
                "message": gw.get("message")
            }, None

        if gw_status != "Completed":
            # Rejected or Failed -> NEVER alter wallet balance and NEVER create false completed transaction!
            action["status"] = "rejected" if gw_status == "Rejected" else "failed"
            action["validation_error"] = gw.get("error")
            audit_tx = {
                "id": f"tx_fin_rej_{int(time.time() * 1000)}",
                "reference": finacle_ref or tx_ref,
                "name": f"{action['description']} [{gw_status}]",
                "category": "Finacle • Rejected/Failed",
                "walletId": None,
                "sourceWallet": src_id,
                "sourceWalletName": src_name,
                "destinationWallet": dst_id,
                "destinationWalletName": dst_name,
                "type": act_type,
                "amount": 0,
                "attemptedAmount": amt,
                "timestamp": iso_ts,
                "dateTime": display_ts,
                "status": gw_status,
                "channel": "Finacle via AI Chat",
                "initiatedBy": "AI Chat",
                "actionId": action_id,
                "icon": "🏛️"
            }
            account["transactions"].insert(0, audit_tx)
            sync_user_from_active_account(user, account["id"])
            save_accounts(ACCOUNTS_DB)
            return None, (gw.get("error") or "Finacle operation rejected. Wallet balance unchanged.", gw.get("code", "FINACLE_REJECTED"), 400)

    # 3. Execute Atomic Local Wallet Mutation
    tx_type_out = act_type
    tx_amount_out = amt
    tx_category = "AI Chat Operation"
    tx_icon = "🤖"
    affected_ids = []

    if act_type in ("deposit", "finacle_deposit"):
        dest_id = dst_id or "main"
        dest_name = dst_name or "Main Wallet"
        if dest_id == "main":
            account["main_wallet_balance"] = round(account["main_wallet_balance"] + amt, 2)
        else:
            w = next((x for x in account["wallets"] if x["id"] == dest_id), None)
            if not w:
                return None, ("Destination wallet not found.", "WALLET_NOT_FOUND", 404)
            w["remaining"] = round(w["remaining"] + amt, 2)
        tx_type_out = "deposit"
        tx_amount_out = amt
        tx_category = f"Deposit • {dest_name}"
        tx_icon = "💰"
        affected_ids = [dest_id]

    elif act_type in ("withdrawal", "finacle_withdrawal"):
        if src_id == "main":
            account["main_wallet_balance"] = round(account["main_wallet_balance"] - amt, 2)
        else:
            w = next((x for x in account["wallets"] if x["id"] == src_id), None)
            if not w:
                return None, ("Source wallet not found.", "WALLET_NOT_FOUND", 404)
            w["remaining"] = round(w["remaining"] - amt, 2)
        tx_type_out = "withdrawal"
        tx_amount_out = -amt
        tx_category = f"Withdrawal • {src_name}"
        tx_icon = "💸"
        affected_ids = [src_id]

    elif act_type in ("transfer", "finacle_transfer"):
        if src_id == "main":
            account["main_wallet_balance"] = round(account["main_wallet_balance"] - amt, 2)
        else:
            sw = next((x for x in account["wallets"] if x["id"] == src_id), None)
            if not sw:
                return None, ("Source wallet not found.", "WALLET_NOT_FOUND", 404)
            sw["remaining"] = round(sw["remaining"] - amt, 2)

        if dst_id == "main":
            account["main_wallet_balance"] = round(account["main_wallet_balance"] + amt, 2)
        else:
            dw = next((x for x in account["wallets"] if x["id"] == dst_id), None)
            if not dw:
                return None, ("Destination wallet not found.", "WALLET_NOT_FOUND", 404)
            dw["remaining"] = round(dw["remaining"] + amt, 2)

        tx_type_out = "transfer"
        tx_amount_out = amt
        tx_category = f"Transfer • {src_name} → {dst_name}"
        tx_icon = "⇄"
        affected_ids = [src_id, dst_id]

    elif act_type == "wallet_adjustment":
        w = next((x for x in account["wallets"] if x["id"] == dst_id), None)
        if not w:
            return None, ("Target primary wallet not found.", "WALLET_NOT_FOUND", 404)
        old_planned = float(w.get("planned", 0) or 0)
        target_planned = round(float(new_planned if new_planned is not None else max(0.0, old_planned + amt)), 2)
        if target_planned < 0:
            return None, ("Planned allocation cannot be negative.", "NEGATIVE_AMOUNT", 400)
        other_planned = sum(float(x.get("planned", 0) or 0) for x in account["wallets"] if x["id"] != w["id"])
        if round(other_planned + target_planned, 2) > float(account["recorded_balance"]) + 0.01:
            return None, (
                f"Over-allocated! Total planned allocation ({other_planned + target_planned:,.2f}) exceeds available account funds ({account['recorded_balance']:,.2f}).",
                "OVER_ALLOCATED",
                400
            )
        w["planned"] = target_planned
        w["total"] = target_planned
        # NEVER mutate actual remaining balance on a planned allocation adjustment!
        tx_type_out = "wallet_adjustment"
        tx_amount_out = round(target_planned - old_planned, 2)
        tx_category = f"Wallet Adjustment • {w['name']}"
        tx_icon = "⚙️"
        affected_ids = [dst_id]

    elif act_type == "primary_wallet_create":
        wname = (action.get("wallet_name") or action.get("destination_wallet_name") or "").strip()
        if not wname:
            return None, ("Primary wallet name is required.", "INVALID_WALLET_NAME", 400)
        wid_new = normalize_wallet_id(wname)
        if any(w["id"] == wid_new or w["name"].strip().lower() == wname.lower() for w in account["wallets"]):
            return None, (f"A primary wallet named '{wname}' already exists.", "DUPLICATE_WALLET", 400)
        if amt < 0:
            return None, ("Planned allocation cannot be negative.", "NEGATIVE_AMOUNT", 400)
        if round(float(account["total_allocated"]) + amt, 2) > float(account["recorded_balance"]) + 0.01:
            return None, (f"Planned allocation ({amt:,.2f}) exceeds available funds ({account['recorded_balance']:,.2f}).", "OVER_ALLOCATED", 400)
        alias = CANONICAL_WALLET_ALIASES.get(wname.lower())
        new_pw = {
            "id": wid_new,
            "name": wname,
            "planned": amt,
            "total": amt,
            "remaining": 0.0,
            "color": alias[3] if alias else DEFAULT_WALLET_COLORS[len(account["wallets"]) % len(DEFAULT_WALLET_COLORS)],
            "icon": action.get("icon") or (alias[2] if alias else "💼"),
            "ai_plan_id": account.get("active_ai_plan_id"),
            "subwallets": []
        }
        account["wallets"].append(new_pw)
        action["parent_wallet"] = wid_new
        action["destination_wallet"] = wid_new
        src_id, src_name = "main", "Main Wallet"
        dst_id, dst_name = wid_new, wname
        tx_type_out = "wallet_adjustment"
        tx_amount_out = amt
        tx_category = f"Primary Wallet Created • {wname}"
        tx_icon = new_pw["icon"]
        affected_ids = [wid_new]

    elif act_type == "subwallet_create":
        p_id = action.get("parent_wallet") or dst_id
        pw = next((x for x in account["wallets"] if x["id"] == p_id), None)
        if not pw:
            return None, ("Parent primary wallet not found. Please create a suitable primary wallet first.", "PARENT_WALLET_MISSING", 400)
        sub_name = (action.get("subwallet_name") or "").strip()
        if not sub_name:
            return None, ("Sub-wallet name is required.", "INVALID_SUBWALLET_NAME", 400)
        if amt <= 0:
            return None, ("Sub-wallet allocation amount must be greater than zero.", "INVALID_AMOUNT", 400)
        subs = pw.setdefault("subwallets", [])
        if any((s.get("name") or "").strip().lower() == sub_name.lower() for s in subs):
            return None, (f"A sub-wallet named '{sub_name}' already exists under {pw['name']}.", "DUPLICATE_SUBWALLET", 400)
        used_alloc = sum(float(s.get("allocated", 0) or 0) for s in subs)
        if round(used_alloc + amt, 2) > float(pw.get("planned", 0) or 0) + 0.01:
            return None, (f"Sub-wallet allocation ({amt:,.2f}) exceeds unassigned planned budget in {pw['name']}.", "OVER_ALLOCATED", 400)
        used_rem = sum(float(s.get("remaining", 0) or 0) for s in subs)
        unassigned_actual = round(max(0.0, float(pw.get("remaining", 0) or 0) - used_rem), 2)
        sub_rem = round(min(amt, unassigned_actual), 2)
        new_sub = {
            "id": f"sub_{pw['id']}_{int(time.time() * 1000)}_{uuid.uuid4().hex[:3]}",
            "name": sub_name,
            "icon": action.get("icon") or "📁",
            "allocated": amt,
            "spent": 0.0,
            "remaining": sub_rem
        }
        subs.append(new_sub)
        action["subwallet_id"] = new_sub["id"]
        src_id, src_name = pw["id"], pw["name"]
        dst_id, dst_name = pw["id"], sub_name
        tx_type_out = "wallet_adjustment"
        tx_amount_out = amt
        tx_category = f"Sub-Wallet Created • {pw['name']}"
        tx_icon = new_sub["icon"]
        affected_ids = [pw["id"]]

    elif act_type == "subwallet_rename":
        p_id = action.get("parent_wallet") or dst_id
        pw, sub = find_subwallet_across_account(account, action.get("subwallet_id") or action.get("subwallet_name"), preferred_parent_id=p_id)
        if not pw or not sub:
            return None, ("Sub-wallet not found.", "SUBWALLET_NOT_FOUND", 404)
        new_sub_name = (action.get("new_name") or "").strip()
        if not new_sub_name:
            return None, ("New sub-wallet name is required.", "INVALID_SUBWALLET_NAME", 400)
        if any((s.get("name") or "").strip().lower() == new_sub_name.lower() and s.get("id") != sub["id"] for s in (pw.get("subwallets") or [])):
            return None, (f"Another sub-wallet named '{new_sub_name}' already exists under {pw['name']}.", "DUPLICATE_SUBWALLET", 400)
        old_name = sub["name"]
        sub["name"] = new_sub_name
        src_id, src_name = pw["id"], f"{pw['name']} ({old_name})"
        dst_id, dst_name = pw["id"], f"{pw['name']} ({new_sub_name})"
        tx_type_out = "wallet_adjustment"
        tx_amount_out = 0.0
        tx_category = f"Sub-Wallet Renamed • {pw['name']}"
        tx_icon = "✏️"
        affected_ids = [pw["id"]]

    elif act_type == "subwallet_adjust":
        p_id = action.get("parent_wallet") or dst_id
        pw, sub = find_subwallet_across_account(account, action.get("subwallet_id") or action.get("subwallet_name"), preferred_parent_id=p_id)
        if not pw or not sub:
            return None, ("Sub-wallet not found.", "SUBWALLET_NOT_FOUND", 404)
        old_alloc = float(sub.get("allocated", 0) or 0)
        cur_spent = float(sub.get("spent", 0) or 0)
        target_alloc = round(float(new_planned if new_planned is not None else max(0.0, old_alloc + amt)), 2)
        if target_alloc < cur_spent - 0.01:
            return None, (f"Cannot reduce '{sub['name']}' allocation below recorded spending ({cur_spent:,.2f}).", "BELOW_SPENT", 400)
        other_alloc = sum(float(s.get("allocated", 0) or 0) for s in (pw.get("subwallets") or []) if s.get("id") != sub["id"])
        if round(other_alloc + target_alloc, 2) > float(pw.get("planned", 0) or 0) + 0.01:
            return None, (f"Exceeds {pw['name']}'s planned budget ({pw['planned']:,.2f}).", "OVER_ALLOCATED", 400)
        other_rem = sum(float(s.get("remaining", 0) or 0) for s in (pw.get("subwallets") or []) if s.get("id") != sub["id"])
        max_rem_avail = round(max(0.0, float(pw.get("remaining", 0) or 0) - other_rem), 2)
        sub["allocated"] = target_alloc
        sub["remaining"] = round(min(max(0.0, target_alloc - cur_spent), max_rem_avail), 2)
        src_id, src_name = pw["id"], pw["name"]
        dst_id, dst_name = pw["id"], sub["name"]
        tx_type_out = "wallet_adjustment"
        tx_amount_out = round(target_alloc - old_alloc, 2)
        tx_category = f"Sub-Wallet Adjusted • {pw['name']}"
        tx_icon = "⚙️"
        affected_ids = [pw["id"]]

    elif act_type == "subwallet_move":
        pw, sub = find_subwallet_across_account(account, action.get("subwallet_id") or action.get("subwallet_name"), preferred_parent_id=src_id)
        dest_pw = next((x for x in account["wallets"] if x["id"] == dst_id), None)
        if not pw or not sub or not dest_pw:
            return None, ("Source sub-wallet or destination primary wallet not found.", "WALLET_NOT_FOUND", 404)
        if pw["id"] == dest_pw["id"]:
            return None, ("Sub-wallet is already under the destination primary wallet.", "SAME_WALLET", 400)
        sub_alloc = float(sub.get("allocated", 0) or 0)
        sub_rem = float(sub.get("remaining", 0) or 0)
        dest_subs = dest_pw.setdefault("subwallets", [])
        if any((s.get("name") or "").strip().lower() == sub["name"].lower() for s in dest_subs):
            return None, (f"Destination wallet {dest_pw['name']} already has a sub-wallet named '{sub['name']}'.", "DUPLICATE_SUBWALLET", 400)
        dest_used = sum(float(s.get("allocated", 0) or 0) for s in dest_subs)
        if round(dest_used + sub_alloc, 2) > float(dest_pw.get("planned", 0) or 0) + 0.01:
            return None, (f"Moving '{sub['name']}' exceeds {dest_pw['name']}'s planned budget ({dest_pw['planned']:,.2f}).", "OVER_ALLOCATED", 400)
        move_cash = round(min(sub_rem, float(pw.get("remaining", 0) or 0)), 2)
        if move_cash > 0:
            pw["remaining"] = round(float(pw["remaining"]) - move_cash, 2)
            dest_pw["remaining"] = round(float(dest_pw["remaining"]) + move_cash, 2)
        pw["subwallets"] = [s for s in (pw.get("subwallets") or []) if s.get("id") != sub["id"]]
        sub["remaining"] = move_cash
        dest_subs.append(sub)
        src_id, src_name = pw["id"], f"{pw['name']} ({sub['name']})"
        dst_id, dst_name = dest_pw["id"], f"{dest_pw['name']} ({sub['name']})"
        tx_type_out = "transfer" if move_cash > 0 else "wallet_adjustment"
        tx_amount_out = move_cash if move_cash > 0 else sub_alloc
        tx_category = f"Sub-Wallet Moved • {pw['name']} → {dest_pw['name']}"
        tx_icon = "⇄"
        affected_ids = [pw["id"], dest_pw["id"]]

    elif act_type == "subwallet_delete":
        p_id = action.get("parent_wallet") or dst_id
        pw, sub = find_subwallet_across_account(account, action.get("subwallet_id") or action.get("subwallet_name"), preferred_parent_id=p_id)
        if not pw or not sub:
            return None, ("Sub-wallet not found.", "SUBWALLET_NOT_FOUND", 404)
        removed_name = sub["name"]
        removed_alloc = float(sub.get("allocated", 0) or 0)
        # Safely remove sub-wallet bucket WITHOUT deleting any parent funds or transaction history records!
        pw["subwallets"] = [s for s in (pw.get("subwallets") or []) if s.get("id") != sub["id"]]
        src_id, src_name = pw["id"], f"{pw['name']} → {removed_name}"
        dst_id, dst_name = pw["id"], f"{pw['name']} (Unassigned Pool)"
        tx_type_out = "wallet_adjustment"
        tx_amount_out = -removed_alloc
        tx_category = f"Sub-Wallet Closed • {pw['name']}"
        tx_icon = "🗂️"
        affected_ids = [pw["id"]]

    # 4. Record Authoritative Transaction in Transaction History
    tx = {
        "id": f"tx_ai_{int(time.time() * 1000)}_{uuid.uuid4().hex[:4]}",
        "reference": finacle_ref or tx_ref,
        "name": action["description"],
        "category": tx_category,
        "walletId": dst_id if dst_id and dst_id != "main" else (src_id if src_id and src_id != "main" else None),
        "sourceWallet": src_id,
        "sourceWalletName": src_name,
        "destinationWallet": dst_id,
        "destinationWalletName": dst_name,
        "type": tx_type_out,
        "amount": tx_amount_out,
        "timestamp": iso_ts,
        "dateTime": display_ts,
        "status": "Completed",
        "channel": "Finacle via AI Chat" if channel == "finacle" else "AI Chat",
        "initiatedBy": "AI Chat",
        "actionId": action_id,
        "idempotencyKey": idem,
        "icon": tx_icon
    }
    account["transactions"].insert(0, tx)

    # Mark executed (idempotent lock)
    action["status"] = "completed"
    action["executed_at"] = display_ts
    action["executed_transaction_id"] = tx["id"]
    action["reference"] = tx["reference"]
    account["executed_action_ids"][action_id] = tx["id"]
    account["executed_action_ids"][idem] = tx["id"]

    normalize_account(account)
    sync_user_from_active_account(user, account["id"])
    save_accounts(ACCOUNTS_DB)

    snapshot = _build_balance_snapshot(account, affected_ids)

    # Refresh AI Chat session history so Gemini immediately knows about the completed operation & updated balances
    if session_id and session_id in USER_SESSIONS:
        USER_SESSIONS[session_id]["history"].append({
            "role": "assistant",
            "content": (
                f"[Confirmed System Execution] Reference {tx['reference']} ({tx_type_out}) completed at {display_ts}. "
                f"Updated Main Wallet: {account['main_wallet_balance']:,.2f}, Total Account Funds: {account['recorded_balance']:,.2f}."
            )
        })

    return {
        "status": "completed",
        "action": action,
        "transaction": tx,
        "updated_balances": snapshot,
        "account": account,
        "accounts": user["accounts"],
        "active_account_id": account["id"]
    }, None

def _build_balance_snapshot(account, wallet_ids):
    affected = []
    seen = set()
    for wid in wallet_ids:
        if not wid or wid in seen:
            continue
        seen.add(wid)
        if wid == "main":
            affected.append({
                "id": "main",
                "name": "Main Wallet",
                "balance": account.get("main_wallet_balance", 0),
                "planned": account.get("total_allocated", 0)
            })
        else:
            w = next((x for x in account.get("wallets", []) if x.get("id") == wid), None)
            if w:
                affected.append({
                    "id": w["id"],
                    "name": w["name"],
                    "balance": w.get("remaining", 0),
                    "planned": w.get("planned", 0)
                })
    return {
        "currency": account.get("currency", "NGN"),
        "main_wallet_balance": account.get("main_wallet_balance", 0),
        "primary_wallets_funded": account.get("primary_wallets_funded", 0),
        "recorded_balance": account.get("recorded_balance", 0),
        "total_allocated": account.get("total_allocated", 0),
        "affected_wallets": affected
    }

def reject_pending_ai_action(user, account, action_id):
    normalize_account(account)
    ensure_action_storage(account)
    action = next((a for a in account["pending_ai_actions"] if a.get("action_id") == action_id), None)
    if not action:
        return None, ("Pending action not found.", "ACTION_NOT_FOUND")
    if action.get("status") == "completed":
        return None, ("This action has already been executed and cannot be rejected.", "ALREADY_COMPLETED")
    action["status"] = "rejected"
    action["rejected_at"] = now_iso_and_display()[1]
    sync_user_from_active_account(user, account["id"])
    save_accounts(ACCOUNTS_DB)
    return action, None

# =========================================================================
# TWO-QUESTION AI ALLOCATION SETUP PIPELINE (BUDGET + OCCUPATION)
# Login -> AI Allocation -> Plan Review -> Validation -> Junior Plan -> Home
# =========================================================================
def sanitize_setup_wallets(raw_wallets, preserve_exact=False):
    clean = []
    seen_ids = set()
    for idx, w in enumerate(raw_wallets or []):
        if not isinstance(w, dict):
            continue
        name = str(w.get("name") or "").strip()
        if not name:
            continue
        wid = str(w.get("id") or normalize_wallet_id(name)).strip().lower()
        wid = re.sub(r"[^a-z0-9_]+", "_", wid).strip("_") or normalize_wallet_id(name)
        if not preserve_exact and wid in seen_ids:
            continue
        seen_ids.add(wid)
        try:
            planned = round(float(w.get("planned") if w.get("planned") is not None else (w.get("total") if w.get("total") is not None else w.get("amount", 0))), 2)
        except Exception:
            planned = 0.0
        if not preserve_exact:
            planned = max(0.0, planned)

        subs_clean = []
        seen_sub_names = set()
        for sidx, s in enumerate(w.get("subwallets") or []):
            if not isinstance(s, dict):
                continue
            sname = str(s.get("name") or "").strip()
            if not sname:
                continue
            if not preserve_exact and sname.lower() in seen_sub_names:
                continue
            seen_sub_names.add(sname.lower())
            try:
                salloc = round(float(s.get("allocated") if s.get("allocated") is not None else s.get("amount", 0)), 2)
            except Exception:
                salloc = 0.0
            if not preserve_exact:
                salloc = max(0.0, salloc)
            subs_clean.append({
                "id": str(s.get("id") or f"sub_{wid}_{sidx+1}_{uuid.uuid4().hex[:3]}"),
                "name": sname,
                "icon": str(s.get("icon") or "📁").strip() or "📁",
                "purpose": str(s.get("purpose") or "").strip(),
                "allocated": salloc,
                "spent": 0.0,
                "remaining": 0.0
            })

        alias = CANONICAL_WALLET_ALIASES.get(name.lower())
        clean.append({
            "id": wid,
            "name": name,
            "icon": str(w.get("icon") or (alias[2] if alias else "💼")).strip() or "💼",
            "color": str(w.get("color") or (alias[3] if alias else DEFAULT_WALLET_COLORS[idx % len(DEFAULT_WALLET_COLORS)])),
            "purpose": str(w.get("purpose") or "").strip(),
            "planned": planned,
            "total": planned,
            "subwallets": subs_clean
        })
    return clean

def _reconcile_exact_budget(wallets, budget_amount):
    """Guarantees sum(w.planned) == budget_amount and sum(sub.allocated) <= w.planned."""
    if not wallets:
        return wallets
    target = round(float(budget_amount), 2)
    cur_sum = round(sum(w["planned"] for w in wallets), 2)
    if cur_sum <= 0:
        per_w = round(target / len(wallets), 2)
        for w in wallets:
            w["planned"] = per_w
            w["total"] = per_w
        cur_sum = round(sum(w["planned"] for w in wallets), 2)
    elif abs(cur_sum - target) > 0.01:
        # Scale proportionally if far off, then reconcile dust on last wallet
        scale = target / cur_sum
        if abs(scale - 1.0) > 0.05:
            for w in wallets:
                w["planned"] = round(w["planned"] * scale, 2)
                w["total"] = w["planned"]
                for s in w.get("subwallets", []):
                    s["allocated"] = round(s["allocated"] * scale, 2)
        new_sum = round(sum(w["planned"] for w in wallets), 2)
        diff = round(target - new_sum, 2)
        if abs(diff) > 0.001:
            # Prefer adjusting Savings / Buffer / last wallet
            adj_w = next((w for w in reversed(wallets) if w["planned"] + diff >= 0), wallets[-1])
            adj_w["planned"] = round(max(0.0, adj_w["planned"] + diff), 2)
            adj_w["total"] = adj_w["planned"]

    # Ensure every primary wallet's sub-wallets sum <= parent planned
    for w in wallets:
        subs = w.get("subwallets") or []
        sub_sum = round(sum(s["allocated"] for s in subs), 2)
        if sub_sum > w["planned"] + 0.001 and sub_sum > 0:
            s_scale = w["planned"] / sub_sum
            running = 0.0
            for idx, s in enumerate(subs):
                if idx == len(subs) - 1:
                    s["allocated"] = round(max(0.0, w["planned"] - running), 2)
                else:
                    s["allocated"] = round(s["allocated"] * s_scale, 2)
                    running = round(running + s["allocated"], 2)
    return wallets

def _fallback_occupation_plan(budget_amount, occupation, currency="NGN"):
    occ = (occupation or "").strip().lower()
    amt = round(float(budget_amount), 2)

    if any(k in occ for k in ("student", "undergrad", "intern", "scholar", "nysc")):
        blueprint = [
            ("Food & Meals", "🍽️", "#F97316", "Daily campus meals and groceries", 0.30, [("Groceries & Provisions", "🛒", 0.60), ("Cafeteria & Snacks", "🍲", 0.40)]),
            ("Study & Tuition", "📚", "#6366F1", "Textbooks, printing, courses, and academic dues", 0.22, [("Books & Materials", "📖", 0.60), ("Printing & Projects", "🖨️", 0.40)]),
            ("Campus Transport", "🚌", "#3B82F6", "Shuttle, bus, and daily commute", 0.15, [("Daily Commute", "🚌", 0.70), ("Ride-Hailing", "🚖", 0.30)]),
            ("Data & Utilities", "📶", "#EAB308", "Mobile data, airtime, and hostel power", 0.13, [("Internet & Data", "📶", 0.65), ("Airtime & Power", "⚡", 0.35)]),
            ("Emergency Savings", "🛡️", "#00E599", "Student safety reserve and goals", 0.20, [("Rainy Day Reserve", "🛡️", 0.60), ("Personal Goal", "🎯", 0.40)]),
        ]
    elif any(k in occ for k in ("dev", "software", "engineer", "programmer", "tech", "designer", "freelance", "creative")):
        blueprint = [
            ("Tech & Software Tools", "💻", "#6366F1", "Cloud hosting, AI tools, software licenses, and gear", 0.18, [("Subscriptions & SaaS", "☁️", 0.60), ("Hardware & Gear Fund", "🖥️", 0.40)]),
            ("Power & Internet", "⚡", "#EAB308", "High-speed fiber/5G internet and backup power", 0.14, [("High-Speed Internet", "📶", 0.55), ("Electricity & Fuel", "⚡", 0.45)]),
            ("Food & Living", "🍽️", "#F97316", "Groceries, meal prep, and dining", 0.20, [("Groceries & Market", "🛒", 0.65), ("Eating Out", "🍲", 0.35)]),
            ("Housing & Transport", "🏠", "#3B82F6", "Rent reserve and city transit", 0.20, [("Rent Reserve", "🏠", 0.70), ("Transport & Ride-Hailing", "🚗", 0.30)]),
            ("Savings & Tax Reserve", "🐷", "#00E599", "Emergency fund, wealth building, and tax buffer", 0.28, [("Emergency Fund", "🛡️", 0.55), ("Tax & Growth Reserve", "📈", 0.45)]),
        ]
    elif any(k in occ for k in ("business", "owner", "entrepreneur", "trader", "merchant", "vendor", "shop")):
        blueprint = [
            ("Inventory & Operations", "📦", "#00A3A6", "Restocking, supplier payments, and business ops", 0.30, [("Stock & Supplies", "📦", 0.70), ("Packaging & Logistics", "🚚", 0.30)]),
            ("Marketing & Data", "📢", "#A855F7", "Ads, customer outreach, and business internet", 0.12, [("Sponsored Ads", "📢", 0.60), ("Data & Airtime", "📶", 0.40)]),
            ("Personal Living & Food", "🍽️", "#F97316", "Household food and personal upkeep", 0.20, [("Household Groceries", "🛒", 0.70), ("Personal Care", "🧴", 0.30)]),
            ("Bills & Shop Overhead", "💡", "#EAB308", "Power, rent reserve, and utilities", 0.16, [("Power & Fuel", "⚡", 0.55), ("Rent & Dues", "🏠", 0.45)]),
            ("Business Reserve & Savings", "🏦", "#00E599", "Tax buffer, expansion savings, and emergency reserve", 0.22, [("Tax & Emergency Buffer", "🛡️", 0.55), ("Expansion Savings", "🚀", 0.45)]),
        ]
    elif any(k in occ for k in ("nurse", "doctor", "health", "medical", "pharmacist", "clinician")):
        blueprint = [
            ("Food & Shift Meals", "🍽️", "#F97316", "Groceries and healthy shift meal prep", 0.22, [("Weekly Groceries", "🛒", 0.65), ("Hospital Shift Meals", "🥗", 0.35)]),
            ("Commute & Work Gear", "🚗", "#3B82F6", "Shift transportation, scrubs, and medical supplies", 0.18, [("Shift Commute", "🚗", 0.70), ("Scrubs & Work Supplies", "🩺", 0.30)]),
            ("Housing & Utilities", "🏠", "#EAB308", "Rent reserve, electricity, and internet", 0.24, [("Rent Reserve", "🏠", 0.65), ("Bills & Data", "💡", 0.35)]),
            ("Licensing & Growth", "📚", "#6366F1", "Continuing medical education and annual license renewals", 0.10, [("CPD & Courses", "🎓", 0.60), ("License Renewal Reserve", "📋", 0.40)]),
            ("Emergency & Savings", "🐷", "#00E599", "Long-term savings and emergency cushion", 0.26, [("Emergency Reserve", "🛡️", 0.60), ("Personal Goals", "🎯", 0.40)]),
        ]
    elif any(k in occ for k in ("driver", "rider", "logistics", "delivery", "uber", "bolt")):
        blueprint = [
            ("Fuel & Vehicle Care", "⛽", "#3B82F6", "Daily fuel, oil change, tires, and repairs reserve", 0.34, [("Daily Fuel", "⛽", 0.65), ("Repairs & Maintenance", "🔧", 0.35)]),
            ("Food & Daily Meals", "🍽️", "#F97316", "Meals on the road and home groceries", 0.20, [("Home Groceries", "🛒", 0.60), ("Road Meals & Water", "🍲", 0.40)]),
            ("Data, Airtime & Bills", "📶", "#EAB308", "Navigation data, phone charging, and home utilities", 0.14, [("Navigation Data", "📶", 0.55), ("Home Bills", "💡", 0.45)]),
            ("Rent & Family Support", "🏠", "#6366F1", "Housing reserve and family commitments", 0.14, [("Rent Reserve", "🏠", 0.65), ("Family Support", "🤝", 0.35)]),
            ("Savings & Safety Buffer", "🐷", "#00E599", "Vehicle upgrade savings and emergency reserve", 0.18, [("Emergency Buffer", "🛡️", 0.60), ("Savings Goal", "🎯", 0.40)]),
        ]
    else:
        blueprint = [
            ("Food & Groceries", "🍽️", "#F97316", "Groceries, meal prep, and daily dining", 0.24, [("Groceries & Market", "🛒", 0.65), ("Workday Lunch & Dining", "🍲", 0.35)]),
            ("Work Commute & Transport", "🚗", "#3B82F6", "Daily commute, fuel, and transit", 0.14, [("Fuel / Transit", "⛽", 0.70), ("Ride-Hailing", "🚖", 0.30)]),
            ("Housing & Utilities", "🏠", "#EAB308", "Rent reserve, electricity, internet, and bills", 0.24, [("Rent Reserve", "🏠", 0.60), ("Electricity & Internet", "💡", 0.40)]),
            ("Career & Personal Growth", "💼", "#6366F1", f"Tools, attire, and skill growth for {occupation}", 0.12, [("Work Essentials", "👔", 0.55), ("Skills & Learning", "📚", 0.45)]),
            ("Savings & Emergency Buffer", "🐷", "#00E599", "Wealth growth and unexpected expense cushion", 0.26, [("Emergency Fund", "🛡️", 0.60), ("Long-Term Savings", "🎯", 0.40)]),
        ]

    wallets = []
    for idx, (wname, icon, color, purpose, ratio, sub_specs) in enumerate(blueprint):
        w_amt = round(amt * ratio, 2)
        wid = normalize_wallet_id(wname)
        subs = []
        for sidx, (sname, sicon, sratio) in enumerate(sub_specs):
            subs.append({
                "id": f"sub_{wid}_{sidx+1}",
                "name": sname,
                "icon": sicon,
                "purpose": f"{sname} allocation under {wname}",
                "allocated": round(w_amt * sratio, 2),
                "spent": 0.0,
                "remaining": 0.0
            })
        wallets.append({
            "id": wid,
            "name": wname,
            "icon": icon,
            "color": color,
            "purpose": purpose,
            "planned": w_amt,
            "total": w_amt,
            "subwallets": subs
        })

    wallets = _reconcile_exact_budget(wallets, amt)
    summary = f"Custom {currency} {amt:,.0f} allocation tailored specifically for your work as a {occupation}."
    return wallets, summary

def generate_occupation_custom_plan(budget_amount, occupation, currency="NGN", account_id=None):
    amt = round(float(budget_amount), 2)
    provider = "builtin"
    wallets = None
    summary = ""

    if GEMINI_API_KEY:
        prompt = f"""Design a personalized custom RAYFOLIO wallet allocation for a user with:
- Intended Budget Amount: {amt} {currency}
- Occupation: {occupation}

Return ONLY valid JSON (no markdown fences, no commentary) with this exact structure:
{{
  "summary": "1 concise sentence explaining why this structure fits a {occupation}.",
  "wallets": [
    {{
      "name": "Occupation-tailored Primary Wallet Name",
      "icon": "single emoji",
      "color": "#hexcolor",
      "purpose": "short purpose for a {occupation}",
      "planned": 25000,
      "subwallets": [
        {{"name": "Sub-Wallet Name", "icon": "single emoji", "purpose": "short purpose", "allocated": 15000}},
        {{"name": "Sub-Wallet Name 2", "icon": "single emoji", "purpose": "short purpose", "allocated": 10000}}
      ]
    }}
  ]
}}

STRICT RULES:
1. Create 5 to 6 primary wallets specifically tailored to a {occupation}'s real financial priorities (NOT generic identical defaults).
2. Include 2 tailored sub-wallets inside at least 4 of the primary wallets.
3. The sum of all primary wallet "planned" amounts MUST EQUAL {amt} exactly.
4. For each primary wallet, the sum of its sub-wallets' "allocated" amounts MUST NOT exceed that primary wallet's "planned" amount.
5. Every wallet name and sub-wallet name must be unique. All amounts must be positive numbers."""

        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.5, "responseMimeType": "application/json"}
        }
        studio_url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
        req = urllib.request.Request(
            studio_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_API_KEY},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts") or []
                raw_text = "".join(p.get("text", "") for p in parts).strip()
                raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.DOTALL).strip()
                parsed = json.loads(raw_text)
                if isinstance(parsed, dict) and isinstance(parsed.get("wallets"), list) and len(parsed["wallets"]) >= 2:
                    cleaned = sanitize_setup_wallets(parsed["wallets"], preserve_exact=False)
                    if cleaned:
                        wallets = _reconcile_exact_budget(cleaned, amt)
                        summary = str(parsed.get("summary") or f"AI-crafted allocation tailored for a {occupation}.").strip()
                        provider = "gemini"
        except Exception as e:
            print(f"[Setup AI Warning] Falling back to occupation blueprint: {e}", file=sys.stderr)

    if not wallets:
        wallets, summary = _fallback_occupation_plan(amt, occupation, currency=currency)

    plan_id = f"aiplan_{int(time.time() * 1000)}"
    draft = {
        "id": plan_id,
        "plan_id": plan_id,
        "account_id": account_id,
        "budget_amount": amt,
        "occupation": occupation,
        "currency": currency,
        "summary": summary,
        "source": provider,
        "stage": "plan_review",
        "validated": False,
        "wallets": wallets
    }
    return draft, provider

def validate_setup_draft(draft):
    intended = round(float((draft or {}).get("budget_amount") or 0), 2)
    occupation = str((draft or {}).get("occupation") or "").strip()
    wallets = (draft or {}).get("wallets") or []

    checks = []

    # Check 1: Budget & Occupation present
    c1_ok = intended > 0 and bool(occupation)
    checks.append({
        "id": "budget_and_occupation",
        "label": "Budget Amount & Occupation Provided",
        "passed": c1_ok,
        "detail": f"Budget: {intended:,.2f} • Occupation: {occupation}" if c1_ok else "Both intended budget (> 0) and occupation are required."
    })

    # Check 2: Valid amounts & at least 1 wallet
    neg_items = []
    for w in wallets:
        if float(w.get("planned") or 0) < 0:
            neg_items.append(w.get("name", "Wallet"))
        for s in w.get("subwallets") or []:
            if float(s.get("allocated") or 0) < 0:
                neg_items.append(f"{w.get('name')}/{s.get('name')}")
    c2_ok = len(wallets) > 0 and len(neg_items) == 0 and sum(float(w.get("planned") or 0) for w in wallets) > 0
    checks.append({
        "id": "valid_amounts",
        "label": "Valid Positive Allocations",
        "passed": c2_ok,
        "detail": f"{len(wallets)} primary wallets with valid non-negative amounts." if c2_ok else f"Invalid or negative amounts detected: {', '.join(neg_items) or 'empty plan'}."
    })

    # Check 3: No duplicate wallets or duplicate sub-wallets
    seen_w = set()
    dup_errors = []
    for w in wallets:
        wkey = (w.get("name") or "").strip().lower()
        if wkey in seen_w:
            dup_errors.append(f"Primary wallet '{w.get('name')}'")
        seen_w.add(wkey)
        seen_s = set()
        for s in w.get("subwallets") or []:
            skey = (s.get("name") or "").strip().lower()
            if skey in seen_s:
                dup_errors.append(f"Sub-wallet '{s.get('name')}' under {w.get('name')}")
            seen_s.add(skey)
    c3_ok = len(dup_errors) == 0
    checks.append({
        "id": "no_duplicates",
        "label": "No Duplicate Wallets or Sub-Wallets",
        "passed": c3_ok,
        "detail": "All primary wallet and sub-wallet names are unique." if c3_ok else f"Duplicates found: {', '.join(dup_errors)}."
    })

    # Check 4: Sub-wallet totals <= parent primary wallet allocation
    sub_overflow = []
    total_sub_count = 0
    for w in wallets:
        subs = w.get("subwallets") or []
        total_sub_count += len(subs)
        sub_sum = round(sum(float(s.get("allocated") or 0) for s in subs), 2)
        if sub_sum > float(w.get("planned") or 0) + 0.01:
            sub_overflow.append(f"{w.get('name')} (sub-wallets {sub_sum:,.2f} > wallet {float(w.get('planned') or 0):,.2f})")
    c4_ok = len(sub_overflow) == 0
    checks.append({
        "id": "subwallet_bounds",
        "label": "Sub-Wallet Allocations Within Primary Limits",
        "passed": c4_ok,
        "detail": f"All {total_sub_count} sub-wallets fit cleanly within their primary wallets." if c4_ok else f"Sub-wallet overflow in: {', '.join(sub_overflow)}."
    })

    # Check 5: Exact budget match (total_allocated == intended_budget)
    total_allocated = round(sum(float(w.get("planned") or 0) for w in wallets), 2)
    remainder = round(intended - total_allocated, 2)
    c5_ok = abs(remainder) <= 0.01 and intended > 0
    if c5_ok:
        c5_detail = f"100% matched! Total allocated ({total_allocated:,.2f}) equals your intended budget ({intended:,.2f})."
    elif remainder > 0:
        c5_detail = f"Unallocated remainder of {remainder:,.2f}. Assign it to Buffer Reserve or distribute across wallets so 100% of your budget has a job."
    else:
        c5_detail = f"Over-allocated by {abs(remainder):,.2f}! Return to Plan Review to reduce allocations within {intended:,.2f}."
    checks.append({
        "id": "exact_budget_match",
        "label": "Exact Budget Match (100% Assigned)",
        "passed": c5_ok,
        "detail": c5_detail
    })

    # Check 6: Planned vs Actual cash separation rule
    checks.append({
        "id": "planned_vs_actual",
        "label": "Planned Allocation vs. Actual Cash Separation",
        "passed": True,
        "detail": "Approved amounts set your planned wallet allocations only. Actual available balances update only on real deposits or transfers."
    })

    all_passed = all(c["passed"] for c in checks)
    return {
        "valid": all_passed,
        "intended_budget": intended,
        "total_allocated": total_allocated,
        "remainder": remainder,
        "primary_count": len(wallets),
        "subwallet_count": total_sub_count,
        "checks": checks
    }

def complete_junior_plan_setup(user, account):
    normalize_account(account)
    draft = account.get("setup_draft")
    if not draft or not isinstance(draft.get("wallets"), list) or len(draft["wallets"]) == 0:
        return None, ("No AI Allocation plan found. Complete AI Allocation, Plan Review, and Validation first.", "MISSING_SETUP_DRAFT")

    validation = validate_setup_draft(draft)
    if not validation["valid"]:
        failed = [c["detail"] for c in validation["checks"] if not c["passed"]]
        return None, ("Validation has not passed yet: " + " ".join(failed), "VALIDATION_REQUIRED")

    plan_id = draft.get("id") or f"aiplan_{int(time.time() * 1000)}"
    intended = validation["intended_budget"]
    occupation = draft.get("occupation", "")
    currency = draft.get("currency") or account.get("currency") or "NGN"

    # Reconcile Primary Wallets & Sub-Wallets directly from approved AI Allocation
    # CRITICAL: Actual `remaining` balances are NEVER artificially inflated!
    existing_by_id = {w["id"]: w for w in account.get("wallets", [])}
    existing_by_name = {w["name"].strip().lower(): w for w in account.get("wallets", [])}
    matched_ids = set()
    committed_wallets = []

    for dw in draft["wallets"]:
        match = existing_by_id.get(dw["id"]) or existing_by_name.get(dw["name"].strip().lower())
        actual_rem = float(match.get("remaining", 0) or 0) if match else 0.0
        if match:
            matched_ids.add(match["id"])

        # Build exact AI-assigned sub-wallets (preserving actual balance bounds without inventing cash)
        unassigned_actual = actual_rem
        committed_subs = []
        for sidx, ds in enumerate(dw.get("subwallets") or []):
            s_alloc = round(float(ds.get("allocated") or 0), 2)
            s_rem = round(min(s_alloc, max(0.0, unassigned_actual)), 2)
            unassigned_actual = round(max(0.0, unassigned_actual - s_rem), 2)
            committed_subs.append({
                "id": ds.get("id") or f"sub_{dw['id']}_{sidx+1}",
                "name": ds["name"],
                "icon": ds.get("icon") or "📁",
                "purpose": ds.get("purpose") or "",
                "allocated": s_alloc,
                "spent": 0.0,
                "remaining": s_rem
            })

        committed_wallets.append({
            "id": match["id"] if match else dw["id"],
            "name": dw["name"],
            "icon": dw.get("icon") or "💼",
            "color": dw.get("color") or "#00E599",
            "purpose": dw.get("purpose") or "",
            "planned": round(float(dw["planned"]), 2),
            "total": round(float(dw["planned"]), 2),
            "remaining": round(actual_rem, 2),
            "ai_plan_id": plan_id,
            "subwallets": committed_subs
        })

    # Preserve any pre-existing wallet holding real cash (planned = 0 so no real cash is lost)
    for ew in account.get("wallets", []):
        if ew["id"] not in matched_ids and float(ew.get("remaining", 0) or 0) > 0:
            ew["planned"] = 0.0
            ew["total"] = 0.0
            ew["ai_plan_id"] = None
            committed_wallets.append(ew)

    iso_ts, disp_ts = now_iso_and_display()
    approved_plan = {
        "id": plan_id,
        "plan_id": plan_id,
        "account_id": account["id"],
        "title": f"{occupation} Custom Budget Plan" if occupation else "AI Custom Budget Plan",
        "summary": draft.get("summary") or f"Custom allocation for {occupation} ({currency} {intended:,.2f}).",
        "occupation": occupation,
        "intended_budget": intended,
        "source": draft.get("source") or "gemini",
        "status": "approved",
        "currency": currency,
        "total_planned": validation["total_allocated"],
        "total_allocated": validation["total_allocated"],
        "approved_at": disp_ts,
        "wallets": draft["wallets"]
    }

    for p in account.get("ai_plans", []):
        if p.get("status") in ("approved", "pending_review"):
            p["status"] = "superseded"
    account["ai_plans"].insert(0, approved_plan)
    account["ai_plans"] = account["ai_plans"][:20]
    account["aiPlans"] = account["ai_plans"]
    account["active_ai_plan_id"] = plan_id
    account["activeAiPlanId"] = plan_id
    account["pending_ai_plan"] = None
    account["pendingAiPlan"] = None
    account["setup_draft"] = None
    account["setupDraft"] = None
    account["intended_budget"] = intended
    account["intendedBudget"] = intended
    account["occupation"] = occupation
    account["setup_completed"] = True
    account["setup_stage"] = "completed"
    account["wallets"] = committed_wallets
    sync_approved_plan_across_core_accounts(user, approved_plan, committed_wallets)

    # Log auditable activation record in Transaction History on Main Account & Allocation Account
    setup_tx = {
        "id": f"tx_setup_{int(time.time() * 1000)}",
        "reference": generate_tx_reference("RF-SETUP"),
        "name": f"Junior Plan & Custom AI Allocation Activated ({occupation} • {len(draft['wallets'])} Wallets)",
        "category": "Setup • AI Wallet Allocation",
        "walletId": None,
        "sourceWallet": "main",
        "sourceWalletName": "Main Account",
        "destinationWallet": "acc_allocation",
        "destinationWalletName": f"Allocation Account ({len(draft['wallets'])} Wallets)",
        "type": "wallet_adjustment",
        "amount": intended,
        "timestamp": iso_ts,
        "dateTime": disp_ts,
        "status": "Completed",
        "channel": "AI Allocation Setup",
        "initiatedBy": "AI Chat",
        "aiPlanId": plan_id,
        "icon": "🌟"
    }
    for acc in user.get("accounts", []):
        if acc.get("role") in ("main", "allocation"):
            acc["transactions"].insert(0, dict(setup_tx, id=f"{setup_tx['id']}_{acc['id']}"))

    user["has_plan"] = True
    user["plan_tier"] = "junior"
    user["plan"] = "Junior — The Rising Star"
    user["occupation"] = occupation
    normalize_account(account)
    sync_user_from_active_account(user, account["id"])
    save_accounts(ACCOUNTS_DB)
    return {"approved_plan": approved_plan, "transaction": setup_tx}, None

USER_SESSIONS = {}

def fallback_ai_response(message, session, user_name="there", context=None):
    msg_lower = (message or "").lower()
    step = session.get("step", 0)
    wallets = (context or {}).get("wallets", [])
    rec_balance = (context or {}).get("recordedBalance", None)
    score = (context or {}).get("disciplineScore", 87)
    goals = (context or {}).get("goals", [])

    # 1. Matching specific wallet mentioned by user
    for w in wallets:
        w_name = (w.get("name") or "").lower()
        if w_name and (w_name in msg_lower or (w.get("id") or "") in msg_lower):
            rem = w.get("remaining", 0)
            tot = w.get("total", 0)
            subs = w.get("subwallets", [])
            sub_text = ""
            if subs:
                sub_parts = [f"{s.get('name')}: ₦{s.get('remaining', 0):,} left" for s in subs]
                sub_text = f" Sub-wallets breakdown: {', '.join(sub_parts)}."
            pct = int((rem / tot * 100)) if tot > 0 else 0
            return {
                "reply": f"Hi {user_name}! In your **{w.get('name')}** primary category, you have **₦{rem:,}** remaining out of your **₦{tot:,}** planned budget ({pct}% available).{sub_text} Remember RAYFOLIO's rule: Give every naira a job before you spend!",
                "proposal": None,
                "step": step
            }

    # 2. Balance & Inflow
    if any(k in msg_lower for k in ["balance", "total", "net worth", "inflow", "cash"]):
        bal = rec_balance if rec_balance is not None else 420000
        alloc = (context or {}).get("totalAllocated", 320000)
        unalloc = max(0, bal - alloc)
        return {
            "reply": f"Your current recorded financial position:\n• **Total Balance**: ₦{bal:,}\n• **Assigned to Jobs**: ₦{alloc:,}\n• **Unallocated Buffer**: ₦{unalloc:,}\n\nRAYFOLIO principle: Every single naira should have a job — even if that job is buffer reserve!",
            "proposal": None,
            "step": step
        }

    # 3. Goals & Emergency Fund
    if any(k in msg_lower for k in ["goal", "emergency", "target", "savings", "save"]):
        if goals:
            g_lines = [f"• **{g.get('name')}**: ₦{g.get('current', 0):,} of ₦{g.get('target', 0):,} ({int(g.get('current', 0)/max(1, g.get('target', 1))*100)}%)" for g in goals]
            return {
                "reply": "Here is the status of your financial goals:\n" + "\n".join(g_lines) + "\n\nTo hit your targets sooner, try allocating a portion of any new inflow directly to these goals!",
                "proposal": None,
                "step": step
            }
        return {
            "reply": f"Building an Emergency Fund is the foundation of financial peace of mind. In your Goals, target 3 to 6 months of essential living expenses (around ₦500,000) to protect against unexpected life events.",
            "proposal": None,
            "step": step
        }

    # 1. Contextual Financial Coaching Questions (for AI Chatbot Tab)
    if any(k in msg_lower for k in ["food", "groceries", "restaurant", "eat"]):
        return {
            "reply": f"Hi {user_name}! In your recorded plan, your **Food Wallet** is allocated ₦120,000 with ₦85,000 remaining (71% available). You've spent ₦35,000 across your sub-wallets (Groceries & Market: ₦20,000 spent, Dining out: ₦15,000 spent). At your current rate, you are on track! If you reduce restaurant visits this weekend, you can redirect ₦10,000 into your Savings goal.",
            "proposal": None,
            "step": step
        }
    if any(k in msg_lower for k in ["score", "discipline", "streak"]):
        return {
            "reply": f"Your Financial Discipline Score is currently **87/100 (Great progress!)**.\n\nHere is your behavioral breakdown:\n• **Plan Adherence**: 38/40 (Spending stays within primary limits)\n• **Conscious Reallocations**: 22/25 (Moving money intentionally instead of overdrafting)\n• **Savings Consistency**: 18/20 (Regular goal deposits)\n• **Habit Streak**: 9/15 (12 consecutive days of active money tracking)\n\nTo cross 90+, keep your unallocated buffer assigned and record expenses promptly!",
            "proposal": None,
            "step": step
        }
    if any(k in msg_lower for k in ["emergency", "safety", "reserve"]):
        return {
            "reply": f"Building an Emergency Fund is the foundation of financial peace of mind. In your Goals, you currently have ₦150,000 saved toward your ₦500,000 target (30% completed). With your current ₦50,000 monthly pace, you will reach your complete 3-month safety buffer in 7 months. Keep that momentum going!",
            "proposal": None,
            "step": step
        }
    if any(k in msg_lower for k in ["goal", "vacation", "laptop", "targets"]):
        return {
            "reply": f"You currently have 3 active financial goals totaling ₦1,050,000 with ₦350,000 already saved (33% overall completion):\n1. **Emergency Fund**: ₦150,000 / ₦500,000 (30%)\n2. **Travel & Vacation**: ₦120,000 / ₦300,000 (40%)\n3. **Laptop Upgrade**: ₦80,000 / ₦250,000 (32%)\n\nTip: You can deposit directly into any goal from the Goals menu page!",
            "proposal": None,
            "step": step
        }
    if any(k in msg_lower for k in ["inflow", "salary", "bonus", "received", "split", "200,000", "150,000", "100,000"]):
        import re
        nums = re.findall(r"\d+", message.replace(",", ""))
        amt = int("".join(nums[:2])) if nums else 150000
        f_amt = round(amt * 0.20 / 1000) * 1000
        t_amt = round(amt * 0.15 / 1000) * 1000
        b_amt = round(amt * 0.15 / 1000) * 1000
        s_amt = round(amt * 0.30 / 1000) * 1000
        buf_amt = max(0, amt - (f_amt + t_amt + b_amt + s_amt))
        return {
            "reply": f"Congratulations on the new inflow of **₦{amt:,}**! Before spending blindly, let's give every naira a job:\n\n• **Food Wallet**: +₦{f_amt:,}\n• **Transport Wallet**: +₦{t_amt:,}\n• **Bills & Utilities**: +₦{b_amt:,}\n• **Savings / Emergency Goal**: +₦{s_amt:,}\n• **Unassigned Buffer**: +₦{buf_amt:,}\n\nYou can review this split on your **Plan Review** page or deposit directly from the Home dashboard!",
            "proposal": None,
            "step": step
        }
    if any(k in msg_lower for k in ["rule", "philosophy", "job", "rayfolio", "what is"]):
        return {
            "reply": "The core RAYFOLIO philosophy is: **'Give Your Money A Job.'**\nInstead of checking bank balances and wondering where your money went, you allocate intentional spending limits into primary wallets. As you spend, RAYFOLIO guides your behaviour so you adjust consciously rather than spending blindly.",
            "proposal": None,
            "step": step
        }
    
    # 2. Onboarding Workflow (when calibrating initial plan)
    if step == 0:
        session["step"] = 1
        import re
        digits = re.findall(r"\d+", message.replace(",", ""))
        if digits:
            session["amount"] = float("".join(digits[:2]))
        else:
            session["amount"] = 500000.0
        
        return {
            "reply": f"Got it, {user_name}! We'll plan with ₦{int(session['amount']):,}.\n\nTell me a little about how this money comes to you: Is it a fixed monthly salary, business revenue, freelance earnings, allowance, or irregular income? How often do you receive money?",
            "proposal": None,
            "step": 1
        }
    elif step == 1:
        session["step"] = 2
        session["income_pattern"] = message
        return {
            "reply": f"Understood ({message}). Now, what are your most important recurring commitments and priorities? (For example: Food, Transport, Rent, Bills/Electricity, Education, Family support, Debt servicing, or Business upkeep)?",
            "proposal": None,
            "step": 2
        }
    elif step == 2:
        session["step"] = 3
        session["priorities"] = message
        return {
            "reply": "That's very clear. What is the main financial goal you are trying to improve right now? (e.g., Control impulsive spending, Build emergency savings, Save for a milestone, or Stop overspending)?",
            "proposal": None,
            "step": 3
        }
    elif step == 3:
        session["step"] = 4
        total = int(session.get("amount", 500000))
        
        food = round(total * 0.20 / 1000) * 1000
        transport = round(total * 0.10 / 1000) * 1000
        rent = round(total * 0.22 / 1000) * 1000
        bills = round(total * 0.10 / 1000) * 1000
        family = round(total * 0.08 / 1000) * 1000
        personal = round(total * 0.08 / 1000) * 1000
        savings = round(total * 0.12 / 1000) * 1000
        emergency = round(total * 0.05 / 1000) * 1000

        allocated_sum = food + transport + rent + bills + family + personal + savings + emergency
        buffer = max(0, total - allocated_sum)

        proposal = {
            "currency": "NGN",
            "total_planned": total,
            "planning_period": "Monthly",
            "wallets": [
                {"name": "Food", "amount": food, "icon": "🍽️", "color": "#F97316", "purpose": "Groceries, dining, and daily sustenance"},
                {"name": "Transport", "amount": transport, "icon": "🚗", "color": "#3B82F6", "purpose": "Fuel, transit, and ride-hailing"},
                {"name": "Rent", "amount": rent, "icon": "🏠", "color": "#10B981", "purpose": "Housing provision reserve"},
                {"name": "Bills", "amount": bills, "icon": "💡", "color": "#EAB308", "purpose": "Power, data, airtime, and internet"},
                {"name": "Family Support", "amount": family, "icon": "🤝", "color": "#6366F1", "purpose": "Dependents and family assistance"},
                {"name": "Personal Spending", "amount": personal, "icon": "🛍️", "color": "#A855F7", "purpose": "Discretionary self-care and shopping"},
                {"name": "Savings", "amount": savings, "icon": "🐷", "color": "#00E599", "purpose": "Wealth growth and peace of mind"},
                {"name": "Emergency", "amount": emergency, "icon": "🛡️", "color": "#00A3A6", "purpose": "Unexpected contingencies"}
            ],
            "total_allocated": allocated_sum,
            "unallocated_buffer": buffer,
            "explanation": f"Based on your income of ₦{total:,} and your priorities, here is a disciplined plan where every naira has a job."
        }

        return {
            "reply": f"Thank you, {user_name}! I've formulated your suggested wallet plan below where every naira has a job. You can review, adjust any amounts, or customize before saving.",
            "proposal": proposal,
            "step": 4
        }
    else:
        return {
            "reply": f"As your RAYFOLIO Financial Coach, I am here to help you stay accountable to your money plan. You have ₦{int(session.get('amount', 420000)):,} in recorded balance. Try reviewing your **Plan Review** page, checking your sub-wallets on the **Wallet** page, or creating a milestone under **Goals**!",
            "proposal": None,
            "step": step
        }

def call_gemini_api(history, user_name="there", context=None):
    if not GEMINI_API_KEY:
        return None

    system_text = RAYFOLIO_SYSTEM_INSTRUCTIONS.strip()
    if context:
        try:
            ctx_summary = json.dumps({
                "userName": user_name,
                "activeAccount": context.get("activeAccount"),
                "currency": context.get("currency", "NGN"),
                "totalAvailableFundsForAllocation": context.get("recordedBalance"),
                "mainWalletUnassignedCash": context.get("mainWalletBalance"),
                "totalPlannedAllocation": context.get("totalAllocated"),
                "activeAiPlanId": context.get("activeAiPlanId"),
                "disciplineScore": context.get("disciplineScore"),
                "wallets": context.get("wallets", []),
                "goals": context.get("goals", [])
            }, ensure_ascii=False)
            system_text += f"\n\nCurrent signed-in user RAYFOLIO Main Wallet & Primary Wallets context (recorded plan data, not a live bank feed): {ctx_summary}"
        except Exception:
            pass

    contents = []
    for msg in history:
        role = "model" if msg.get("role") == "assistant" else "user"
        text = (msg.get("content") or "").strip()
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})

    payload = {
        "systemInstruction": {
            "parts": [{"text": system_text}]
        },
        "contents": contents,
        "generationConfig": {
            "temperature": 0.7
        }
    }

    studio_url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    vertex_url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/{GEMINI_MODEL}:generateContent"

    # Try Gemini AI Studio endpoint first, with Vertex AI as fallback
    endpoints = [(studio_url, "Gemini AI Studio"), (vertex_url, "Vertex AI")]

    body_bytes = json.dumps(payload).encode("utf-8")

    for url, label in endpoints:
        req = urllib.request.Request(
            url,
            data=body_bytes,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": GEMINI_API_KEY
            },
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                candidates = data.get("candidates") or []
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts") or []
                    reply_text = "".join(p.get("text", "") for p in parts).strip()
                    if reply_text:
                        return reply_text
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                pass
            print(f"[{label} Warning] HTTP {e.code}: {err_body}", file=sys.stderr)
        except Exception as e:
            print(f"[{label} Warning] API call failed: {e}", file=sys.stderr)

    print("[Gemini Warning] All Gemini endpoints failed. Falling back to built-in engine.", file=sys.stderr)
    return None

def call_openai_api(history):
    if not OPENAI_API_KEY:
        return None

    url = "https://api.openai.com/v1/chat/completions"
    messages = [{"role": "system", "content": RAYFOLIO_SYSTEM_INSTRUCTIONS}] + history
    payload = {
        "model": OPENAI_MODEL,
        "messages": messages,
        "temperature": 0.7
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {OPENAI_API_KEY}"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"[OpenAI Warning] API call failed: {e}. Falling back to internal engine.", file=sys.stderr)
        return None

class RayfolioHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]

        if path == "/api/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            resp = {
                "status": "ok",
                "service": "RAYFOLIO Python Server",
                "gemini_configured": bool(GEMINI_API_KEY),
                "gemini_model": GEMINI_MODEL,
                "gemini_endpoint": "ai_studio",
                "openai_configured": bool(OPENAI_API_KEY),
                "openai_model": OPENAI_MODEL,
                "active_ai_provider": "gemini" if GEMINI_API_KEY else ("openai" if OPENAI_API_KEY else "builtin"),
                "finacle": get_finacle_status(),
                "registered_accounts": len(ACCOUNTS_DB)
            }
            self.wfile.write(json.dumps(resp).encode("utf-8"))
            return

        if path == "/api/finacle/status":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok", "finacle": get_finacle_status()}).encode("utf-8"))
            return

        if path == "/api/plans":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"plans": SUBSCRIPTION_PLANS}).encode("utf-8"))
            return

        if path == "/api/wallet/state":
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            email = (qs.get("email", [""])[0] or "").strip().lower()
            account_id = (qs.get("account_id", [""])[0] or "").strip() or None
            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "User account not found."}).encode("utf-8"))
                return
            if account_id and account.get("id") == account_id:
                sync_user_from_active_account(user, account_id)
            save_accounts(ACCOUNTS_DB)
            safe_user = {k: v for k, v in user.items() if k != "password"}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "user": safe_user,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"],
                "finacle": get_finacle_status(),
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # Serve static files
        if path == "/" or path == "":
            self.path = "/index.html"

        return super().do_GET()

    def do_POST(self):
        path = self.path.split("?")[0]
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else "{}"

        try:
            data = json.loads(body or "{}")
        except Exception:
            data = {}

        # 1. User Registration (/api/auth/register)
        if path == "/api/auth/register":
            first_name = data.get("first_name", "").strip()
            last_name = data.get("last_name", "").strip()
            email = data.get("email", "").strip().lower()
            phone = data.get("phone", "").strip()
            password = data.get("password", "").strip()
            currency = data.get("currency", "NGN").strip() or "NGN"

            if not email or not password or not first_name:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "First name, email, and password are required."}).encode("utf-8"))
                return

            if email in ACCOUNTS_DB:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "An account with this email already exists. Please log in."}).encode("utf-8"))
                return

            acc_id = "acc_main"
            default_account = {
                "id": acc_id,
                "name": "Main Account",
                "role": "main",
                "type": "Main Account",
                "icon": "🏦",
                "currency": currency,
                "main_wallet_balance": 0,
                "recorded_balance": 0,
                "total_allocated": 0,
                "discipline_score": 50,
                "wallets": [],
                "transactions": [],
                "goals": [],
                "settings": {"currency": currency}
            }

            new_user = {
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "phone": phone,
                "password": password,
                "has_plan": False,
                "plan_tier": "junior",
                "plan": "Junior — The Rising Star",
                "recorded_balance": 0,
                "total_allocated": 0,
                "discipline_score": 50,
                "wallets": [],
                "transactions": [],
                "goals": [],
                "settings": {"currency": currency},
                "accounts": [default_account],
                "active_account_id": acc_id
            }
            ensure_user_accounts(new_user)
            ACCOUNTS_DB[email] = new_user
            save_accounts(ACCOUNTS_DB)

            print(f"[RAYFOLIO] New account registered: {first_name} {last_name} ({email})")

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            safe_user = {k: v for k, v in new_user.items() if k != "password"}
            self.wfile.write(json.dumps({
                "status": "success",
                "user": safe_user,
                "free_limit": get_free_limit_status(new_user)
            }).encode("utf-8"))
            return

        # 2. User Login (/api/auth/login)
        if path == "/api/auth/login":
            identifier = data.get("identifier", "").strip().lower()
            password = data.get("password", "").strip()

            # Find matching account by email or phone
            matched_user = None
            for acc in ACCOUNTS_DB.values():
                if acc["email"].lower() == identifier or (acc.get("phone") and acc["phone"].replace(" ", "") == identifier.replace(" ", "")):
                    matched_user = acc
                    break

            if not matched_user:
                self.send_response(401)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "error",
                    "error": "Account not recognized. No account found with this email or phone number. Click 'Create Account' to register!"
                }).encode("utf-8"))
                return

            if matched_user.get("password") and matched_user["password"] != password:
                self.send_response(401)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "error",
                    "error": "Incorrect password. Please verify and try again."
                }).encode("utf-8"))
                return

            ensure_user_accounts(matched_user)
            save_accounts(ACCOUNTS_DB)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            safe_user = {k: v for k, v in matched_user.items() if k != "password"}
            self.wfile.write(json.dumps({
                "status": "success",
                "user": safe_user,
                "free_limit": get_free_limit_status(matched_user)
            }).encode("utf-8"))
            return

        # 3. Save Approved Plan & User State (/api/auth/save-plan)
        if path == "/api/auth/save-plan":
            email = data.get("email", "").strip().lower()
            wallets = data.get("wallets")
            total_planned = data.get("total_planned") if data.get("total_planned") is not None else data.get("recorded_balance")
            main_wallet_balance = data.get("main_wallet_balance")
            transactions = data.get("transactions")
            goals = data.get("goals")
            settings = data.get("settings")
            first_name = data.get("first_name")
            last_name = data.get("last_name")
            phone = data.get("phone")
            discipline_score = data.get("discipline_score")
            plan = data.get("plan") or data.get("plan_tier")
            accounts = data.get("accounts")
            active_account_id = data.get("active_account_id")

            free_limit_payload = None
            with FINANCIAL_LOCK:
                if email in ACCOUNTS_DB:
                    user_obj = ACCOUNTS_DB[email]
                    # Enforce Free Account ₦500,000 holding cap on any client-submitted balance changes
                    if is_free_plan_user(user_obj) and not (plan and "senior" in str(plan).lower()):
                        prev_held_ngn = compute_user_total_held_ngn(user_obj)
                        if accounts is not None and isinstance(accounts, list):
                            candidate_accounts = [normalize_account(copy.deepcopy(a)) for a in accounts]
                            cand_held_ngn = 0.0
                            for ca in candidate_accounts:
                                curr = str(ca.get("currency") or "NGN").upper()
                                cand_held_ngn += float(ca.get("recorded_balance", 0) or 0) * FX_TO_NGN.get(curr, 1.0)
                            cand_held_ngn = round(cand_held_ngn, 2)
                            if cand_held_ngn > FREE_ACCOUNT_MAX_BALANCE_NGN + 0.01 and cand_held_ngn > prev_held_ngn + 0.01:
                                remaining_room = max(0.0, round(FREE_ACCOUNT_MAX_BALANCE_NGN - prev_held_ngn, 2))
                                self.send_response(400)
                                self.send_header("Content-Type", "application/json")
                                self.end_headers()
                                self.wfile.write(json.dumps({
                                    "status": "error",
                                    "code": "FREE_BALANCE_LIMIT_EXCEEDED",
                                    "error": f"Free Account holding limit is ₦{FREE_ACCOUNT_MAX_BALANCE_NGN:,.0f}. Current total held: ₦{prev_held_ngn:,.2f}. Remaining capacity: ₦{remaining_room:,.2f}.",
                                    "free_limit": get_free_limit_status(user_obj)
                                }).encode("utf-8"))
                                return

                    user_obj["has_plan"] = True
                    if accounts is not None:
                        user_obj["accounts"] = [normalize_account(a) for a in accounts]
                    if active_account_id is not None:
                        user_obj["active_account_id"] = active_account_id
                    if wallets is not None:
                        user_obj["wallets"] = wallets
                        user_obj["total_allocated"] = sum(w.get("planned", w.get("total", 0)) for w in wallets)
                    if main_wallet_balance is not None:
                        user_obj["main_wallet_balance"] = main_wallet_balance
                    if total_planned is not None:
                        user_obj["recorded_balance"] = total_planned
                    if transactions is not None:
                        user_obj["transactions"] = transactions
                    if goals is not None:
                        user_obj["goals"] = goals
                    if settings is not None:
                        user_obj["settings"] = settings
                    if first_name:
                        user_obj["first_name"] = first_name
                    if last_name:
                        user_obj["last_name"] = last_name
                    if phone:
                        user_obj["phone"] = phone
                    if discipline_score is not None:
                        user_obj["discipline_score"] = discipline_score
                    if plan:
                        user_obj["plan"] = plan
                        user_obj["plan_tier"] = plan
                    ensure_user_accounts(user_obj)
                    save_accounts(ACCOUNTS_DB)
                    free_limit_payload = get_free_limit_status(user_obj)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "success", "free_limit": free_limit_payload}).encode("utf-8"))
            return

        # 3.5 Update Password (/api/user/update-password)
        if path == "/api/user/update-password":
            email = data.get("email", "").strip().lower()
            old_password = data.get("old_password", "").strip()
            new_password = data.get("new_password", "").strip()

            if not email or not new_password:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Email and new password are required."}).encode("utf-8"))
                return

            if email in ACCOUNTS_DB:
                current_pw = ACCOUNTS_DB[email].get("password", "")
                if old_password and current_pw and current_pw != old_password:
                    self.send_response(401)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"error": "Current password does not match."}).encode("utf-8"))
                    return
                ACCOUNTS_DB[email]["password"] = new_password
                save_accounts(ACCOUNTS_DB)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "success", "message": "Password updated successfully."}).encode("utf-8"))
                return
            else:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Account not found."}).encode("utf-8"))
                return

        # 4. AI Allocation Chat (/api/ai/allocation/chat)
        if path == "/api/ai/allocation/chat":
            user_msg = data.get("message", "").strip()
            session_id = data.get("sessionId", "default_user")
            user_name = data.get("userName", "there")
            email = (data.get("email") or session_id or "").strip().lower()
            account_id = data.get("accountId") or data.get("account_id")

            if not user_msg:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "A message is required."}).encode("utf-8"))
                return

            user, account = get_user_and_account(email, account_id)

            if session_id not in USER_SESSIONS:
                USER_SESSIONS[session_id] = {"step": 0, "amount": (account or {}).get("recorded_balance", 0.0), "history": []}

            session = USER_SESSIONS[session_id]
            session["history"].append({"role": "user", "content": user_msg})

            context_data = data.get("context") or {}
            if account:
                # Always ground AI context in authoritative backend account numbers
                context_data = {
                    "activeAccount": account.get("name", "Personal Account"),
                    "currency": account.get("currency", "NGN"),
                    "recordedBalance": account.get("recorded_balance", 0),
                    "mainWalletBalance": account.get("main_wallet_balance", 0),
                    "totalAllocated": account.get("total_allocated", 0),
                    "activeAiPlanId": account.get("active_ai_plan_id"),
                    "disciplineScore": account.get("discipline_score", 87),
                    "wallets": account.get("wallets", []),
                    "goals": account.get("goals", [])
                }

            ai_reply = None
            active_provider = "builtin"
            proposal = None
            pending_action = None

            if GEMINI_API_KEY:
                ai_reply = call_gemini_api(session["history"], user_name=user_name, context=context_data)
                if ai_reply:
                    active_provider = "gemini"

            if not ai_reply and OPENAI_API_KEY:
                ai_reply = call_openai_api(session["history"])
                if ai_reply:
                    active_provider = "openai"

            if ai_reply:
                clean_reply, extracted_plan = extract_ai_plan_from_reply(ai_reply, account, source=active_provider)
                clean_reply, extracted_action = extract_ai_action_from_reply(clean_reply, user, account, source=active_provider)
                if extracted_plan and user and account:
                    store_pending_ai_plan(user, account, extracted_plan)
                proposal = extracted_plan
                pending_action = extracted_action
                result = {"reply": clean_reply or ai_reply, "proposal": proposal, "pending_action": pending_action, "step": session.get("step", 0) + 1}
            else:
                result = fallback_ai_response(user_msg, session, user_name=user_name, context=context_data)
                if result.get("proposal") and result["proposal"].get("wallets"):
                    validated_plan = build_validated_pending_plan(
                        result["proposal"]["wallets"],
                        account,
                        title="AI Disciplined Budget Plan",
                        summary=result["proposal"].get("explanation", ""),
                        source="builtin"
                    )
                    if validated_plan:
                        if user and account:
                            store_pending_ai_plan(user, account, validated_plan)
                        result["proposal"] = validated_plan

            session["history"].append({"role": "assistant", "content": result["reply"]})

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()

            payload = {
                "reply": result["reply"],
                "proposal": result.get("proposal"),
                "pending_action": result.get("pending_action"),
                "step": result.get("step", 1),
                "ai_provider": active_provider,
                "gemini_active": bool(GEMINI_API_KEY),
                "openai_active": bool(OPENAI_API_KEY),
                "finacle": get_finacle_status(),
                "account": account
            }
            self.wfile.write(json.dumps(payload).encode("utf-8"))
            return

        # 4b. Execute Approved AI Financial Action (/api/ai/action/execute)
        if path == "/api/ai/action/execute":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            action_id = (data.get("action_id") or data.get("actionId") or "").strip()
            idempotency_key = (data.get("idempotency_key") or data.get("idempotencyKey") or "").strip() or None
            approved = bool(data.get("approved", False))
            session_id = data.get("sessionId") or data.get("session_id")

            if not approved:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "error",
                    "error": "Explicit user approval is required before executing any AI-initiated financial action.",
                    "code": "APPROVAL_REQUIRED"
                }).encode("utf-8"))
                return

            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "User account not found."}).encode("utf-8"))
                return

            res_data, err = execute_approved_ai_action(user, account, action_id, idempotency_key=idempotency_key, session_id=session_id)
            if err:
                msg, code, http_code = err
                self.send_response(http_code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "error",
                    "error": msg,
                    "code": code,
                    "account": account,
                    "accounts": user["accounts"],
                    "active_account_id": account["id"],
                    "free_limit": get_free_limit_status(user)
                }).encode("utf-8"))
                return

            if isinstance(res_data, dict):
                res_data["free_limit"] = get_free_limit_status(user)
            http_status = 202 if res_data.get("status") == "pending" else 200
            self.send_response(http_status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(res_data).encode("utf-8"))
            return

        # 4c. Reject Pending AI Financial Action (/api/ai/action/reject)
        if path == "/api/ai/action/reject":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            action_id = (data.get("action_id") or data.get("actionId") or "").strip()

            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "User account not found."}).encode("utf-8"))
                return

            action_obj, err = reject_pending_ai_action(user, account, action_id)
            if err:
                msg, code = err
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": msg, "code": code}).encode("utf-8"))
                return

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "rejected",
                "action": action_obj,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"]
            }).encode("utf-8"))
            return

        # 5. Approve AI Budget Plan & Connect to Main Wallet (/api/ai/plan/approve)
        if path == "/api/ai/plan/approve":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            plan_id = data.get("plan_id") or data.get("planId")
            allocations = data.get("allocations") or data.get("wallets") or []
            title = data.get("title")
            summary = data.get("summary")

            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "User account not found."}).encode("utf-8"))
                return

            approved_plan, err = approve_ai_plan_for_account(user, account, plan_id, allocations, title=title, summary=summary)
            if err:
                msg, code = err
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "status": "error",
                    "error": msg,
                    "code": code,
                    "available_funds": account.get("recorded_balance", 0)
                }).encode("utf-8"))
                return

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "approved_plan": approved_plan,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 5b. Discard Pending AI Draft Plan (/api/ai/plan/discard)
        if path == "/api/ai/plan/discard":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            user, account = get_user_and_account(email, account_id)
            if user and account:
                for p in account.get("ai_plans", []):
                    if p.get("status") == "pending_review":
                        p["status"] = "discarded"
                account["pending_ai_plan"] = None
                account["pendingAiPlan"] = None
                sync_user_from_active_account(user, account["id"])
                save_accounts(ACCOUNTS_DB)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "success", "account": account}).encode("utf-8"))
            return

        # 6. Confirmed Wallet Transfer (/api/wallet/transfer)
        if path == "/api/wallet/transfer":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            transfer_type = (data.get("type") or "main_to_wallet").strip()
            from_id = data.get("from_wallet") or data.get("fromWallet")
            to_id = data.get("to_wallet") or data.get("toWallet")
            amount = data.get("amount", 0)
            note = (data.get("note") or "").strip()

            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "User account not found."}).encode("utf-8"))
                return

            res_data, err = execute_wallet_transfer_for_account(user, account, transfer_type, from_id, to_id, amount=amount, note=note)
            if err:
                msg, code = err
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": msg, "code": code}).encode("utf-8"))
                return

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "transfer": res_data,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 7. Confirmed Deposit into Main Wallet (/api/wallet/deposit)
        if path == "/api/wallet/deposit":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            amount = data.get("amount", 0)
            source = (data.get("source") or "Deposit").strip()
            destination = (data.get("destination") or "main").strip()

            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "User account not found."}).encode("utf-8"))
                return

            tx, err = execute_wallet_deposit_for_account(user, account, amount, source=source, destination=destination)
            if err:
                msg, code = err
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": msg, "code": code}).encode("utf-8"))
                return

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "transaction": tx,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 8. Confirmed Spend from Primary Wallet (/api/wallet/spend)
        if path == "/api/wallet/spend":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            wallet_id = data.get("wallet_id") or data.get("walletId")
            subwallet_id = data.get("subwallet_id") or data.get("subwalletId")
            amount = data.get("amount", 0)
            description = (data.get("description") or "Recorded Spending").strip()

            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "User account not found."}).encode("utf-8"))
                return

            tx, err = execute_wallet_spend_for_account(user, account, wallet_id, amount, description=description, subwallet_id=subwallet_id)
            if err:
                msg, code = err
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": msg, "code": code}).encode("utf-8"))
                return

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "transaction": tx,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 9. Create Primary Wallet with Deduplication & Validation (/api/wallet/primary/create)
        if path == "/api/wallet/primary/create":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            name = (data.get("name") or "").strip()
            icon = (data.get("icon") or "💼").strip()
            color = (data.get("color") or "#00A3A6").strip()
            planned = round(max(0.0, float(data.get("planned", 0) or 0)), 2)

            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "User account not found."}).encode("utf-8"))
                return

            if not name:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Wallet name is required."}).encode("utf-8"))
                return

            wid = normalize_wallet_id(name)
            if any(w["id"] == wid or w["name"].strip().lower() == name.lower() for w in account["wallets"]):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": f"A primary wallet named '{name}' already exists. Duplicate wallets are prevented.", "code": "DUPLICATE_WALLET"}).encode("utf-8"))
                return

            new_total_planned = round(account["total_allocated"] + planned, 2)
            if new_total_planned > account["recorded_balance"] + 0.01:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "error": f"Adding planned allocation of {planned:,.2f} would exceed your available funds ({account['recorded_balance']:,.2f}). Reduce planned amount or deposit more funds first.",
                    "code": "OVER_ALLOCATED"
                }).encode("utf-8"))
                return

            new_wallet = {
                "id": wid,
                "name": name,
                "planned": planned,
                "total": planned,
                "remaining": 0.0,
                "icon": icon,
                "color": color,
                "ai_plan_id": account.get("active_ai_plan_id"),
                "subwallets": []
            }
            account["wallets"].append(new_wallet)
            normalize_account(account)
            sync_user_from_active_account(user, account["id"])
            save_accounts(ACCOUNTS_DB)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "wallet": new_wallet,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"]
            }).encode("utf-8"))
            return

        # 10. Two-Question AI Allocation Setup Pipeline
        # 10a. Generate Occupation-Tailored Custom Wallet Plan (/api/ai/setup/generate)
        if path == "/api/ai/setup/generate":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            occupation = str(data.get("occupation") or "").strip()
            currency = str(data.get("currency") or "").strip()
            try:
                budget_amount = round(float(data.get("budget_amount") or data.get("budgetAmount") or 0), 2)
            except Exception:
                budget_amount = 0.0

            if budget_amount <= 0:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "Please enter a valid budget amount greater than zero."}).encode("utf-8"))
                return
            if not occupation:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "Please enter your occupation so AI can tailor your wallet structure."}).encode("utf-8"))
                return

            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "User account not found."}).encode("utf-8"))
                return

            curr = currency or account.get("currency") or "NGN"
            draft, provider = generate_occupation_custom_plan(budget_amount, occupation, currency=curr, account_id=account["id"])
            account["setup_draft"] = draft
            account["setupDraft"] = draft
            account["occupation"] = occupation
            account["intended_budget"] = budget_amount
            account["intendedBudget"] = budget_amount
            sync_user_from_active_account(user, account["id"])
            save_accounts(ACCOUNTS_DB)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "ai_provider": provider,
                "setup_draft": draft,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"]
            }).encode("utf-8"))
            return

        # 10b. Save Customized Plan Review (/api/ai/setup/save-review)
        if path == "/api/ai/setup/save-review":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "User account not found."}).encode("utf-8"))
                return

            draft = account.get("setup_draft") or {}
            if data.get("budget_amount") is not None:
                try:
                    draft["budget_amount"] = round(float(data.get("budget_amount")), 2)
                except Exception:
                    pass
            if data.get("occupation"):
                draft["occupation"] = str(data.get("occupation")).strip()
            if isinstance(data.get("wallets"), list):
                draft["wallets"] = sanitize_setup_wallets(data.get("wallets"), preserve_exact=True)
            draft["stage"] = "validation"
            draft["validated"] = False

            validation = validate_setup_draft(draft)
            draft["validated"] = validation["valid"]
            account["setup_draft"] = draft
            account["setupDraft"] = draft
            sync_user_from_active_account(user, account["id"])
            save_accounts(ACCOUNTS_DB)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "setup_draft": draft,
                "validation": validation,
                "account": account
            }).encode("utf-8"))
            return

        # 10c. Validate Setup Allocation (/api/ai/setup/validate)
        if path == "/api/ai/setup/validate":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            action_fix = str(data.get("action") or "check").strip().lower()
            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "User account not found."}).encode("utf-8"))
                return

            draft = account.get("setup_draft")
            if not draft or not isinstance(draft.get("wallets"), list):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "No AI Allocation draft found. Please complete AI Allocation first."}).encode("utf-8"))
                return

            if isinstance(data.get("wallets"), list):
                draft["wallets"] = sanitize_setup_wallets(data.get("wallets"), preserve_exact=True)

            intended = round(float(draft.get("budget_amount") or 0), 2)
            cur_sum = round(sum(float(w.get("planned") or 0) for w in draft["wallets"]), 2)
            rem = round(intended - cur_sum, 2)

            if action_fix == "distribute_remainder" and rem > 0.01 and len(draft["wallets"]) > 0:
                per_w = round(rem / len(draft["wallets"]), 2)
                distributed = 0.0
                for idx, w in enumerate(draft["wallets"]):
                    add_val = round(rem - distributed, 2) if idx == len(draft["wallets"]) - 1 else per_w
                    w["planned"] = round(float(w["planned"]) + add_val, 2)
                    w["total"] = w["planned"]
                    distributed = round(distributed + add_val, 2)
            elif action_fix == "assign_buffer" and rem > 0.01:
                buf = next((w for w in draft["wallets"] if w["id"] == "buffer" or "buffer" in w["name"].lower()), None)
                if buf:
                    buf["planned"] = round(float(buf["planned"]) + rem, 2)
                    buf["total"] = buf["planned"]
                else:
                    draft["wallets"].append({
                        "id": "buffer",
                        "name": "Buffer Reserve",
                        "icon": "🛡️",
                        "color": "#00A3A6",
                        "purpose": "Unassigned safety reserve so every unit of your budget has a job",
                        "planned": rem,
                        "total": rem,
                        "subwallets": []
                    })

            validation = validate_setup_draft(draft)
            draft["validated"] = validation["valid"]
            draft["stage"] = "junior_plan" if validation["valid"] else "validation"
            account["setup_draft"] = draft
            account["setupDraft"] = draft
            sync_user_from_active_account(user, account["id"])
            save_accounts(ACCOUNTS_DB)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "valid": validation["valid"],
                "validation": validation,
                "setup_draft": draft,
                "account": account
            }).encode("utf-8"))
            return

        # 10d. Complete Junior Plan & Commit Custom Wallets to Database (/api/ai/setup/complete-junior)
        if path == "/api/ai/setup/complete-junior":
            email = (data.get("email") or "").strip().lower()
            account_id = data.get("account_id") or data.get("accountId")
            user, account = get_user_and_account(email, account_id)
            if not user or not account:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "User account not found."}).encode("utf-8"))
                return

            result, err = complete_junior_plan_setup(user, account)
            if err:
                msg, code = err
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": msg, "code": code}).encode("utf-8"))
                return

            safe_user = {k: v for k, v in user.items() if k != "password"}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "approved_plan": result["approved_plan"],
                "user": safe_user,
                "account": account,
                "accounts": user["accounts"],
                "active_account_id": account["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 11. Dedicated Account Switching & Management Endpoints
        # 11a. Switch Active Account (/api/accounts/switch)
        if path == "/api/accounts/switch":
            email = (data.get("email") or "").strip().lower()
            account_id = (data.get("account_id") or data.get("accountId") or "").strip()
            if not email or not account_id:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "Email and account_id are required."}).encode("utf-8"))
                return

            user, _ = get_user_and_account(email)
            if not user:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "User not found."}).encode("utf-8"))
                return

            target = next((a for a in user["accounts"] if a.get("id") == account_id), None)
            if not target:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": f"Account '{account_id}' not found under this profile."}).encode("utf-8"))
                return

            active = sync_user_from_active_account(user, target["id"])
            save_accounts(ACCOUNTS_DB)
            safe_user = {k: v for k, v in user.items() if k != "password"}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "user": safe_user,
                "account": active,
                "accounts": user["accounts"],
                "active_account_id": active["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 11b. Create New Account with Free ₦500,000 Limit Enforcement (/api/accounts/create)
        if path == "/api/accounts/create":
            email = (data.get("email") or "").strip().lower()
            name = str(data.get("name") or "").strip()
            acc_type = str(data.get("type") or "Personal").strip() or "Personal"
            icon = str(data.get("icon") or "💼").strip() or "💼"
            currency = str(data.get("currency") or "NGN").strip().upper() or "NGN"
            try:
                initial_balance = round(max(0.0, float(data.get("initial_balance") if data.get("initial_balance") is not None else data.get("initialBalance", 0))), 2)
            except Exception:
                initial_balance = 0.0

            if not name:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "Account name is required."}).encode("utf-8"))
                return

            with FINANCIAL_LOCK:
                user, _ = get_user_and_account(email)
                if not user:
                    self.send_response(404)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "error", "error": "User not found."}).encode("utf-8"))
                    return

                if any((a.get("name") or "").strip().lower() == name.lower() for a in user["accounts"]):
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "error", "error": f"An account named '{name}' already exists."}).encode("utf-8"))
                    return

                if initial_balance > 0:
                    allowed, limit_err, _ = check_free_account_balance_limit(user, initial_balance, currency)
                    if not allowed:
                        self.send_response(400)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(json.dumps({"status": "error", "error": limit_err, "code": "FREE_BALANCE_LIMIT_EXCEEDED"}).encode("utf-8"))
                        return

                iso_ts, disp_ts = now_iso_and_display()
                new_acc_id = f"acc_{int(time.time() * 1000)}_{uuid.uuid4().hex[:3]}"
                txs = []
                if initial_balance > 0:
                    txs.append({
                        "id": f"tx_init_{int(time.time() * 1000)}",
                        "reference": generate_tx_reference("RF-DEP"),
                        "name": f"Opening Deposit → {name}",
                        "category": f"Income • {name}",
                        "walletId": None,
                        "sourceWalletName": "Opening Balance",
                        "destinationWallet": "main",
                        "destinationWalletName": f"{name} Main Wallet",
                        "type": "deposit",
                        "amount": initial_balance,
                        "timestamp": iso_ts,
                        "dateTime": disp_ts,
                        "status": "Completed",
                        "channel": "Account Setup",
                        "initiatedBy": "User",
                        "icon": "💰"
                    })

                new_acc = normalize_account({
                    "id": new_acc_id,
                    "name": name,
                    "role": "custom",
                    "type": acc_type,
                    "icon": icon,
                    "currency": currency,
                    "main_wallet_balance": initial_balance,
                    "recorded_balance": initial_balance,
                    "total_allocated": 0.0,
                    "discipline_score": 85,
                    "wallets": [],
                    "transactions": txs,
                    "goals": [],
                    "settings": {"currency": currency, "overspendAlerts": True, "inflowPrompts": True}
                })
                user["accounts"].append(new_acc)
                active = sync_user_from_active_account(user, new_acc_id)
                save_accounts(ACCOUNTS_DB)

            safe_user = {k: v for k, v in user.items() if k != "password"}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "user": safe_user,
                "account": active,
                "accounts": user["accounts"],
                "active_account_id": active["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 11c. Update Account Details (/api/accounts/update)
        if path == "/api/accounts/update":
            email = (data.get("email") or "").strip().lower()
            account_id = (data.get("account_id") or data.get("accountId") or "").strip()
            user, _ = get_user_and_account(email)
            if not user:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "User not found."}).encode("utf-8"))
                return
            target = next((a for a in user["accounts"] if a.get("id") == account_id), None)
            if not target:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "Account not found."}).encode("utf-8"))
                return
            if data.get("name"):
                target["name"] = str(data["name"]).strip()
            if data.get("type"):
                target["type"] = str(data["type"]).strip()
            if data.get("icon"):
                target["icon"] = str(data["icon"]).strip()
            if data.get("currency"):
                new_curr = str(data["currency"]).strip().upper()
                # Check if changing currency of an account holding funds would push Free user over ₦500k
                old_curr = target.get("currency", "NGN")
                if new_curr != old_curr and float(target.get("recorded_balance", 0) or 0) > 0:
                    old_val_ngn = float(target["recorded_balance"]) * FX_TO_NGN.get(old_curr, 1.0)
                    new_val_ngn = float(target["recorded_balance"]) * FX_TO_NGN.get(new_curr, 1.0)
                    delta_ngn = max(0.0, new_val_ngn - old_val_ngn)
                    if delta_ngn > 0:
                        allowed, limit_err, _ = check_free_account_balance_limit(user, delta_ngn, "NGN")
                        if not allowed:
                            self.send_response(400)
                            self.send_header("Content-Type", "application/json")
                            self.end_headers()
                            self.wfile.write(json.dumps({"status": "error", "error": limit_err, "code": "FREE_BALANCE_LIMIT_EXCEEDED"}).encode("utf-8"))
                            return
                target["currency"] = new_curr
                target.setdefault("settings", {})["currency"] = new_curr
            normalize_account(target)
            active = sync_user_from_active_account(user, user.get("active_account_id"))
            save_accounts(ACCOUNTS_DB)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "account": active,
                "accounts": user["accounts"],
                "active_account_id": active["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 11d. Delete Custom Account (/api/accounts/delete)
        if path == "/api/accounts/delete":
            email = (data.get("email") or "").strip().lower()
            account_id = (data.get("account_id") or data.get("accountId") or "").strip()
            user, _ = get_user_and_account(email)
            if not user:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "User not found."}).encode("utf-8"))
                return
            target = next((a for a in user["accounts"] if a.get("id") == account_id), None)
            if not target:
                self.send_response(404)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "Account not found."}).encode("utf-8"))
                return
            if target.get("role") in ("main", "allocation"):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "Core Main Account and Allocation Account cannot be deleted."}).encode("utf-8"))
                return
            user["accounts"] = [a for a in user["accounts"] if a.get("id") != account_id]
            next_id = user["accounts"][0]["id"] if user.get("active_account_id") == account_id else user.get("active_account_id")
            active = sync_user_from_active_account(user, next_id)
            save_accounts(ACCOUNTS_DB)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "account": active,
                "accounts": user["accounts"],
                "active_account_id": active["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        # 11e. Inter-Account Transfer (e.g. Main Account <-> Allocation Account) (/api/accounts/transfer)
        if path == "/api/accounts/transfer":
            email = (data.get("email") or "").strip().lower()
            from_acc_id = (data.get("from_account_id") or data.get("fromAccountId") or "").strip()
            to_acc_id = (data.get("to_account_id") or data.get("toAccountId") or "").strip()
            try:
                amount = round(float(data.get("amount") or 0), 2)
            except Exception:
                amount = 0.0
            if amount <= 0 or not from_acc_id or not to_acc_id or from_acc_id == to_acc_id:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"status": "error", "error": "Valid distinct source/destination accounts and positive amount are required."}).encode("utf-8"))
                return

            with FINANCIAL_LOCK:
                user, _ = get_user_and_account(email)
                if not user:
                    self.send_response(404)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "error", "error": "User not found."}).encode("utf-8"))
                    return
                src = next((a for a in user["accounts"] if a.get("id") == from_acc_id), None)
                dst = next((a for a in user["accounts"] if a.get("id") == to_acc_id), None)
                if not src or not dst:
                    self.send_response(404)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "error", "error": "Source or destination account not found."}).encode("utf-8"))
                    return
                normalize_account(src)
                normalize_account(dst)
                if amount > float(src["main_wallet_balance"]) + 0.001:
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"status": "error", "error": f"Insufficient Main Wallet cash in {src['name']} (Available: {src['main_wallet_balance']:,.2f})."}).encode("utf-8"))
                    return

                src_curr = src.get("currency", "NGN").upper()
                dst_curr = dst.get("currency", "NGN").upper()
                amt_ngn = amount * FX_TO_NGN.get(src_curr, 1.0)
                dest_amount = round(amt_ngn / FX_TO_NGN.get(dst_curr, 1.0), 2)

                src["main_wallet_balance"] = round(src["main_wallet_balance"] - amount, 2)
                dst["main_wallet_balance"] = round(dst["main_wallet_balance"] + dest_amount, 2)
                iso_ts, disp_ts = now_iso_and_display()
                ref = generate_tx_reference("RF-ACC")
                src["transactions"].insert(0, {
                    "id": f"tx_acc_out_{int(time.time() * 1000)}",
                    "reference": ref,
                    "name": f"Transfer: {src['name']} → {dst['name']}",
                    "category": f"Account Transfer • {dst['name']}",
                    "walletId": None,
                    "sourceWallet": src["id"],
                    "sourceWalletName": src["name"],
                    "destinationWallet": dst["id"],
                    "destinationWalletName": dst["name"],
                    "type": "transfer",
                    "amount": -amount,
                    "timestamp": iso_ts,
                    "dateTime": disp_ts,
                    "status": "Completed",
                    "channel": "Account Transfer",
                    "initiatedBy": "User",
                    "icon": "⇄"
                })
                dst["transactions"].insert(0, {
                    "id": f"tx_acc_in_{int(time.time() * 1000)}",
                    "reference": ref,
                    "name": f"Transfer: {src['name']} → {dst['name']}",
                    "category": f"Account Transfer • {src['name']}",
                    "walletId": None,
                    "sourceWallet": src["id"],
                    "sourceWalletName": src["name"],
                    "destinationWallet": dst["id"],
                    "destinationWalletName": dst["name"],
                    "type": "transfer",
                    "amount": dest_amount,
                    "timestamp": iso_ts,
                    "dateTime": disp_ts,
                    "status": "Completed",
                    "channel": "Account Transfer",
                    "initiatedBy": "User",
                    "icon": "⇄"
                })
                normalize_account(src)
                normalize_account(dst)
                active = sync_user_from_active_account(user, user.get("active_account_id"))
                save_accounts(ACCOUNTS_DB)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "success",
                "reference": ref,
                "account": active,
                "accounts": user["accounts"],
                "active_account_id": active["id"],
                "free_limit": get_free_limit_status(user)
            }).encode("utf-8"))
            return

        self.send_response(404)
        self.end_headers()

class _InMemoryRayfolioHandler(RayfolioHandler):
    """In-memory adapter to run RayfolioHandler cleanly under WSGI / Flask / Vercel."""
    def __init__(self, method, path, headers, body_bytes):
        self.command = method.upper()
        self.path = path or "/"
        self.request_version = "HTTP/1.1"
        self.rfile = io.BytesIO(body_bytes or b"")
        self.wfile = io.BytesIO()
        self._status_code = 200
        self._resp_headers = []
        msg = Message()
        for k, v in (headers or {}).items():
            msg[str(k)] = str(v)
        if "Content-Length" not in msg and body_bytes is not None:
            msg["Content-Length"] = str(len(body_bytes))
        self.headers = msg

    def send_response(self, code, message=None):
        self._status_code = int(code)

    def send_header(self, keyword, value):
        self._resp_headers.append((str(keyword), str(value)))

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def log_message(self, format, *args):
        pass


def _serve_static_file_bytes(req_path):
    clean_path = urllib.parse.unquote((req_path or "/").split("?")[0]).lstrip("/")
    if not clean_path:
        clean_path = "index.html"
    target = (BASE_DIR / clean_path).resolve()
    try:
        target.relative_to(BASE_DIR)
    except ValueError:
        return 403, [("Content-Type", "text/plain")], b"Forbidden"
    if not target.exists() or not target.is_file():
        return 404, [("Content-Type", "text/plain")], b"Not Found"
    ctype, _ = mimetypes.guess_type(str(target))
    if not ctype:
        ctype = "application/octet-stream"
    if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
        ctype = f"{ctype}; charset=utf-8"
    return 200, [("Content-Type", ctype)], target.read_bytes()


def dispatch_request(method, path, headers=None, body=b""):
    """Framework-agnostic dispatcher used by WSGI, Flask, and Vercel."""
    method_up = (method or "GET").upper()
    raw_path = path or "/"
    clean_route = raw_path.split("?")[0]

    # Serve static files directly from BASE_DIR (without relying on os.chdir)
    if method_up == "GET" and not clean_route.startswith("/api/"):
        return _serve_static_file_bytes(raw_path)

    adapter = _InMemoryRayfolioHandler(method_up, raw_path, headers or {}, body or b"")
    if method_up == "OPTIONS":
        adapter.do_OPTIONS()
    elif method_up == "GET":
        adapter.do_GET()
    elif method_up == "POST":
        adapter.do_POST()
    else:
        return 405, [("Content-Type", "application/json")], json.dumps({"error": "Method not allowed"}).encode("utf-8")

    return adapter._status_code, adapter._resp_headers, adapter.wfile.getvalue()


def wsgi_app(environ, start_response):
    """Standard PEP 3333 WSGI callable for Vercel / Gunicorn / Waitress."""
    method = environ.get("REQUEST_METHOD", "GET")
    path_info = environ.get("PATH_INFO", "/") or "/"
    query_string = environ.get("QUERY_STRING", "")
    full_path = f"{path_info}?{query_string}" if query_string else path_info

    headers = {}
    if environ.get("CONTENT_TYPE"):
        headers["Content-Type"] = environ["CONTENT_TYPE"]
    if environ.get("CONTENT_LENGTH"):
        headers["Content-Length"] = environ["CONTENT_LENGTH"]
    for k, v in environ.items():
        if k.startswith("HTTP_"):
            hdr_name = k[5:].replace("_", "-").title()
            headers[hdr_name] = v

    try:
        content_length = int(environ.get("CONTENT_LENGTH") or 0)
    except Exception:
        content_length = 0
    wsgi_input = environ.get("wsgi.input")
    body = wsgi_input.read(content_length) if (wsgi_input and content_length > 0) else b""

    status_code, resp_headers, resp_body = dispatch_request(method, full_path, headers=headers, body=body)
    try:
        phrase = HTTPStatus(status_code).phrase
    except Exception:
        phrase = "OK"
    # Deduplicate Content-Length and set exact byte length
    filtered_headers = [(k, v) for k, v in resp_headers if k.lower() != "content-length"]
    filtered_headers.append(("Content-Length", str(len(resp_body))))
    start_response(f"{status_code} {phrase}", filtered_headers)
    return [resp_body]


# WSGI entrypoints recognized by Vercel / Gunicorn / PaaS platforms
app = wsgi_app
application = wsgi_app


def run_server():
    server_address = ("127.0.0.1", PORT)
    os.chdir(Path(__file__).parent)

    httpd = HTTPServer(server_address, RayfolioHandler)
    print("=" * 65)
    print(" 🌟 RAYFOLIO — Behavioral Money Discipline Platform (Python)")
    print(" Tagline: 'Give Your Money A Job.'")
    print("=" * 65)
    print(f" ▶ Server running at: http://localhost:{PORT}/")
    print(f" ▶ Auth Endpoints: /api/auth/login, /api/auth/register")
    ai_status = (
        f"Active — Gemini ({GEMINI_MODEL})" if GEMINI_API_KEY
        else (f"Active — OpenAI ({OPENAI_MODEL})" if OPENAI_API_KEY else "Using Built-in Behavioral Guidance Engine")
    )
    print(f" ▶ AI Integration: {ai_status}")
    print(" ▶ Press Ctrl+C to stop the server anytime.")
    print("=" * 65)
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[RAYFOLIO] Server safely stopped.")
        httpd.server_close()

if __name__ == "__main__":
    run_server()
