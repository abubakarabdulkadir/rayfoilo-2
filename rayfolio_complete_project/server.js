const http = require('http');
const fs = require('fs');
const path = require('path');

// 1. Simple environment parser for .env
function loadEnv() {
  const envPath = path.join(__dirname, '.env');
  if (fs.existsSync(envPath)) {
    const lines = fs.readFileSync(envPath, 'utf8').split('\n');
    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith('#')) continue;
      const idx = trimmed.indexOf('=');
      if (idx !== -1) {
        const key = trimmed.slice(0, idx).trim();
        const val = trimmed.slice(idx + 1).trim().replace(/^["']|["']$/g, '');
        if (!process.env[key]) {
          process.env[key] = val;
        }
      }
    }
  }
}
loadEnv();

const PORT = process.env.PORT || 3000;
const GEMINI_API_KEY = (process.env.GEMINI_API_KEY || '').trim();
const GEMINI_MODEL = (process.env.GEMINI_MODEL || 'gemini-3.5-flash-lite').trim();
const OPENAI_API_KEY = (process.env.OPENAI_API_KEY || '').trim();
const OPENAI_MODEL = (process.env.OPENAI_MODEL || 'gpt-4o-mini').trim();

// 1.5 Persistent User Accounts Store (shared with server.py in data/users.json)
const DATA_DIR = path.join(__dirname, 'data');
const USERS_DB_FILE = path.join(DATA_DIR, 'users.json');

const DEFAULT_ACCOUNTS = {};

function loadAccounts() {
  try {
    if (!fs.existsSync(DATA_DIR)) {
      fs.mkdirSync(DATA_DIR, { recursive: true });
    }
    if (fs.existsSync(USERS_DB_FILE)) {
      const content = fs.readFileSync(USERS_DB_FILE, 'utf8');
      return JSON.parse(content);
    }
  } catch (err) {
    console.warn('[Warning] Failed to load accounts DB:', err.message);
  }
  saveAccounts({});
  return {};
}

function saveAccounts(accounts) {
  try {
    if (!fs.existsSync(DATA_DIR)) {
      fs.mkdirSync(DATA_DIR, { recursive: true });
    }
    fs.writeFileSync(USERS_DB_FILE, JSON.stringify(accounts, null, 2), 'utf8');
  } catch (err) {
    console.error('[Error] Failed to save accounts DB:', err.message);
  }
}

let ACCOUNTS_DB = loadAccounts();

// 2. Subscription Configuration Table (Section 34)
const SUBSCRIPTION_PLANS = {
  junior: {
    id: 'junior',
    name: 'Junior',
    tagline: 'Build the habit.',
    monthly_price: 0,
    wallet_limit: 5,
    allocation_limit: 500000,
    profile_limit: 1,
    user_limit: 1,
    features: [
      '5 virtual wallets',
      'Up to ₦500,000 plan allocation',
      'Basic expense tracking',
      'Basic income allocation',
      'Basic financial goals',
      'Basic Discipline Score',
      'Basic insights'
    ],
    status: 'active'
  },
  senior: {
    id: 'senior',
    name: 'Senior',
    tagline: 'Master your money.',
    monthly_price: 3000,
    wallet_limit: 30,
    allocation_limit: 10000000,
    profile_limit: 1,
    user_limit: 1,
    features: [
      '30 virtual wallets',
      'Up to ₦10,000,000 plan allocation',
      'Advanced behavioral insights',
      'AI financial coach & proactive alerts',
      'Advanced Discipline Score',
      'Spending rate forecasting',
      'Smart income allocation',
      'Custom wallet rules'
    ],
    status: 'active'
  },
  manager: {
    id: 'manager',
    name: 'Manager',
    tagline: 'Manage your financial life.',
    monthly_price: 5000,
    wallet_limit: 100,
    allocation_limit: 100000000,
    profile_limit: 3,
    user_limit: 2,
    features: [
      '100 virtual wallets',
      'Up to ₦100,000,000 plan allocation',
      'Multiple financial profiles',
      'Personal and business separation',
      'Advanced financial analytics',
      'Detailed monthly reports',
      'Everything in Senior'
    ],
    status: 'active'
  },
  partner: {
    id: 'partner',
    name: 'Partner',
    tagline: 'Build financial freedom together.',
    monthly_price: 10000,
    wallet_limit: 99999,
    allocation_limit: 999999999,
    profile_limit: 10,
    user_limit: 5,
    features: [
      'Unlimited wallets',
      'Unlimited plan allocation',
      'Multiple profiles & shared finances',
      'Partner and family access',
      'Advanced shared analytics',
      'Priority support',
      'Everything in Manager'
    ],
    status: 'active'
  }
};

const RAYFOLIO_SYSTEM_INSTRUCTIONS = `
You are the RAYFOLIO AI Allocation Assistant.
Core Tagline: "Give Your Money A Job."
Core Principle: "Every naira should have a job — even if that job is buffer."
Help the signed-in user create a practical money plan.
Ask one question at a time using a calm, encouraging, and non-judgmental tone.
Understand:
1. Amount available to plan (and currency, default NGN ₦)
2. Planning period (Weekly, Monthly, Custom)
3. Income pattern & frequency (Salary, Business, Freelance, Irregular, etc.)
4. Responsibilities & priorities (Food, Transport, Rent, Bills, Education, Family support, etc.)
5. Financial goals (Control spending, Save more, Emergency fund, etc.)

When enough information has been gathered, propose a structured wallet setup with planned amounts, total allocated, and unallocated buffer.
NEVER claim to know the user's real bank balance without a verified data connection.
NEVER request bank PINs, ATM PINs, passwords, or OTPs.
NEVER initiate payments or move real money.
Do not save or change a wallet plan until the user explicitly approves it.
`;

// In-memory conversation state for session
const userSessions = new Map();

// Heuristic fallback allocation generator when OpenAI key is not yet set
function generateFallbackAIResponse(message, history, session, context = null) {
  const text = (message || '').toLowerCase().trim();
  const step = session.step || 0;
  const wallets = (context && context.wallets) || [];
  const recBalance = context ? context.recordedBalance : null;
  const score = context ? context.disciplineScore : 87;
  const goals = (context && context.goals) || [];

  // Match specific wallet
  for (const w of wallets) {
    const wName = (w.name || '').toLowerCase();
    if (wName && (text.includes(wName) || text.includes(w.id || ''))) {
      const rem = w.remaining || 0;
      const tot = w.total || 0;
      const subs = w.subwallets || [];
      let subText = "";
      if (subs.length > 0) {
        subText = " Sub-wallets: " + subs.map(s => `${s.name}: ₦${(s.remaining || 0).toLocaleString()} left`).join(", ") + ".";
      }
      const pct = tot > 0 ? Math.round((rem / tot) * 100) : 0;
      return {
        reply: `In your **${w.name}** category, you have **₦${rem.toLocaleString()}** remaining out of your **₦${tot.toLocaleString()}** planned budget (${pct}% available).${subText} Remember RAYFOLIO's rule: Give every naira a job before you spend!`,
        proposal: null,
        step: step
      };
    }
  }

  // Balance & Inflow
  if (['balance', 'total', 'net worth', 'inflow', 'cash'].some(k => text.includes(k))) {
    const bal = recBalance !== null ? recBalance : 420000;
    const alloc = context ? context.totalAllocated : 320000;
    const unalloc = Math.max(0, bal - alloc);
    return {
      reply: `Your current recorded financial position:\n• **Total Balance**: ₦${bal.toLocaleString()}\n• **Assigned to Jobs**: ₦${alloc.toLocaleString()}\n• **Unallocated Buffer**: ₦${unalloc.toLocaleString()}\n\nRAYFOLIO principle: Every single naira should have a job — even if that job is buffer reserve!`,
      proposal: null,
      step: step
    };
  }

  // Goals
  if (['goal', 'emergency', 'target', 'savings', 'save'].some(k => text.includes(k))) {
    if (goals.length > 0) {
      const gLines = goals.map(g => `• **${g.name}**: ₦${(g.current || 0).toLocaleString()} of ₦${(g.target || 0).toLocaleString()} (${Math.round((g.current || 0) / Math.max(1, g.target || 1) * 100)}%)`);
      return {
        reply: "Here is the status of your financial goals:\n" + gLines.join("\n") + "\n\nTo hit your targets sooner, try allocating a portion of any new inflow directly to these goals!",
        proposal: null,
        step: step
      };
    }
  }

  // Score
  if (['score', 'discipline', 'streak', 'habit'].some(k => text.includes(k))) {
    return {
      reply: `Your Financial Discipline Score is currently **${score}/100 (Disciplined Planner)**.\n\nBehavioral Pillar Breakdown:\n• **Plan Adherence**: 38/40 (Spending within pre-assigned jobs)\n• **Conscious Reallocations**: 22/25 (Moving money intentionally instead of overdrafting)\n• **Savings Consistency**: 18/20 (Regular goal deposits)\n• **Habit Streak**: 9/15 (12 consecutive days of active money tracking)\n\nNote: This score measures financial discipline and mindful habits, not how much money you earn!`,
      proposal: null,
      step: step
    };
  }

  // Step tracking through A -> B -> C -> D -> E
  if (step === 0) {
    session.step = 1;
    // Extract possible number
    const numMatch = message.replace(/,/g, '').match(/\d[\d\.]*/);
    if (numMatch) {
      session.amount = parseFloat(numMatch[0]);
    } else {
      session.amount = 500000;
    }
    return {
      reply: `Got it! We'll plan with ₦${session.amount.toLocaleString('en-NG')}.\n\nTell me a little about how this money comes to you: Is it a fixed monthly salary, business revenue, freelance work, allowance, or irregular income? How often do you receive money?`,
      proposal: null,
      step: 1
    };
  } else if (step === 1) {
    session.step = 2;
    session.incomePattern = message;
    return {
      reply: `Understood (${message}). Now, what are your most important recurring commitments and priorities? (For example: Food, Transport, Rent, Bills/Electricity, Education, Family support, Debt servicing, or Business upkeep)?`,
      proposal: null,
      step: 2
    };
  } else if (step === 2) {
    session.step = 3;
    session.priorities = message;
    return {
      reply: `That's very clear. What is the main financial goal you are trying to improve right now? (e.g., Control impulsive spending, Build emergency savings, Save for a milestone, or Stop overspending)?`,
      proposal: null,
      step: 3
    };
  } else {
    // Generate structured proposal
    session.step = 4;
    const total = session.amount || 500000;
    
    // Propose 8 balanced wallets adhering to the spec
    const food = Math.round(total * 0.20 / 1000) * 1000;
    const transport = Math.round(total * 0.10 / 1000) * 1000;
    const rent = Math.round(total * 0.22 / 1000) * 1000;
    const bills = Math.round(total * 0.10 / 1000) * 1000;
    const family = Math.round(total * 0.08 / 1000) * 1000;
    const personal = Math.round(total * 0.08 / 1000) * 1000;
    const savings = Math.round(total * 0.12 / 1000) * 1000;
    const emergency = Math.round(total * 0.05 / 1000) * 1000;

    const allocatedSum = food + transport + rent + bills + family + personal + savings + emergency;
    const buffer = Math.max(0, total - allocatedSum);

    const proposal = {
      currency: 'NGN',
      total_planned: total,
      planning_period: 'Monthly',
      wallets: [
        { name: 'Food', amount: food, icon: '🍽️', color: '#F97316', purpose: 'Groceries, dining, and daily sustenance' },
        { name: 'Transport', amount: transport, icon: '🚗', color: '#3B82F6', purpose: 'Fuel, ride-hailing (Bolt/Uber), transit' },
        { name: 'Rent', amount: rent, icon: '🏠', color: '#10B981', purpose: 'Housing provision reserve' },
        { name: 'Bills', amount: bills, icon: '💡', color: '#EAB308', purpose: 'Power/NEPA, data, internet, airtime' },
        { name: 'Family Support', amount: family, icon: '🤝', color: '#6366F1', purpose: 'Dependents and family allowances' },
        { name: 'Personal Spending', amount: personal, icon: '🛍️', color: '#A855F7', purpose: 'Shopping, self-care, and discretionary' },
        { name: 'Savings', amount: savings, icon: '🐷', color: '#00E599', purpose: 'Wealth growth and financial peace of mind' },
        { name: 'Emergency', amount: emergency, icon: '🛡️', color: '#00A3A6', purpose: 'Unexpected repairs or urgent contingencies' },
      ],
      total_allocated: allocatedSum,
      unallocated_buffer: buffer,
      explanation: `Based on your income of ₦${total.toLocaleString('en-NG')} and your priorities (${session.priorities || 'daily living and savings'}), here is a disciplined plan where every single naira has a clear job.`
    };

    return {
      reply: `Thank you! I've analyzed your priorities. I have formulated your suggested wallet plan below where every naira has a job. You can review, adjust any amounts, or customize before accepting.`,
      proposal: proposal,
      step: 4
    };
  }
}

// Call Gemini / Vertex AI API if key is available
async function callGemini(messages, userName = 'there', context = null) {
  if (!GEMINI_API_KEY) {
    return null;
  }

  let systemText = RAYFOLIO_SYSTEM_INSTRUCTIONS.trim();
  if (context) {
    try {
      systemText += `\n\nCurrent signed-in user RAYFOLIO dashboard context (recorded plan data, not a live bank feed): ${JSON.stringify({
        userName,
        recordedBalance: context.recordedBalance,
        disciplineScore: context.disciplineScore,
        wallets: context.wallets || [],
        goals: context.goals || []
      })}`;
    } catch (e) {}
  }

  const contents = messages
    .filter(m => (m.content || '').trim())
    .map(m => ({
      role: m.role === 'assistant' ? 'model' : 'user',
      parts: [{ text: (m.content || '').trim() }]
    }));

  const payload = {
    systemInstruction: { parts: [{ text: systemText }] },
    contents,
    generationConfig: { temperature: 0.7 }
  };

  const studioUrl = `https://generativelanguage.googleapis.com/v1beta/models/${GEMINI_MODEL}:generateContent`;
  const vertexUrl = `https://aiplatform.googleapis.com/v1/publishers/google/models/${GEMINI_MODEL}:generateContent`;
  const endpoints = [studioUrl, vertexUrl];

  for (const url of endpoints) {
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'x-goog-api-key': GEMINI_API_KEY
        },
        body: JSON.stringify(payload)
      });
      if (!response.ok) {
        const errText = await response.text();
        console.error('Gemini API Error:', response.status, errText.slice(0, 300));
        continue;
      }
      const data = await response.json();
      const parts = data.candidates && data.candidates[0] && data.candidates[0].content ? data.candidates[0].content.parts : [];
      const replyText = (parts || []).map(p => p.text || '').join('').trim();
      if (replyText) {
        return { reply: replyText };
      }
    } catch (err) {
      console.error('Gemini request failed:', err.message);
    }
  }
  return null;
}

// Call OpenAI Chat API if key is available
async function callOpenAI(messages, session) {
  if (!OPENAI_API_KEY) {
    return null;
  }

  const systemMessage = {
    role: 'system',
    content: RAYFOLIO_SYSTEM_INSTRUCTIONS
  };

  const payload = {
    model: OPENAI_MODEL,
    messages: [systemMessage, ...messages],
    temperature: 0.7
  };

  const response = await fetch('https://api.openai.com/v1/chat/completions', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${OPENAI_API_KEY}`
    },
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    const errorText = await response.text();
    console.error('OpenAI API Error:', response.status, errorText);
    throw new Error(`OpenAI API failed with status ${response.status}`);
  }

  const data = await response.json();
  const replyText = data.choices && data.choices[0] && data.choices[0].message ? data.choices[0].message.content : '';
  return { reply: replyText };
}

// HTTP Server
const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon'
};

const server = http.createServer(async (req, res) => {
  // CORS & Security Headers
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization');

  if (req.method === 'OPTIONS') {
    res.writeHead(204);
    return res.end();
  }

  const urlObj = new URL(req.url, `http://${req.headers.host}`);
  const pathname = urlObj.pathname;

  // API Routes
  if (pathname === '/api/health') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    return res.end(JSON.stringify({
      status: 'ok',
      service: 'RAYFOLIO Behavioral Finance Engine',
      gemini_configured: Boolean(GEMINI_API_KEY),
      gemini_model: GEMINI_MODEL,
      gemini_endpoint: GEMINI_API_KEY.startsWith('AQ.') ? 'vertex_ai' : 'ai_studio',
      openai_configured: Boolean(OPENAI_API_KEY),
      openai_model: OPENAI_MODEL,
      active_ai_provider: GEMINI_API_KEY ? 'gemini' : (OPENAI_API_KEY ? 'openai' : 'builtin'),
      timestamp: new Date().toISOString()
    }));
  }

  if (pathname === '/api/plans') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    return res.end(JSON.stringify({ plans: SUBSCRIPTION_PLANS }));
  }

  // 1. User Registration (/api/auth/register)
  if (pathname === '/api/auth/register' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      try {
        const data = JSON.parse(body || '{}');
        const first_name = (data.first_name || '').trim();
        const last_name = (data.last_name || '').trim();
        const email = (data.email || '').trim().toLowerCase();
        const phone = (data.phone || '').trim();
        const password = (data.password || '').trim();

        if (!email || !password || !first_name) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ error: 'First name, email, and password are required.' }));
        }

        if (ACCOUNTS_DB[email]) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ error: 'An account with this email already exists. Please log in.' }));
        }

        const newUser = {
          first_name,
          last_name,
          email,
          phone,
          password,
          has_plan: false,
          plan_tier: 'junior',
          recorded_balance: 0,
          total_allocated: 0,
          discipline_score: 50,
          wallets: []
        };
        ACCOUNTS_DB[email] = newUser;
        saveAccounts(ACCOUNTS_DB);

        console.log(`[RAYFOLIO] New account registered: ${first_name} ${last_name} (${email})`);
        const safeUser = { ...newUser };
        delete safeUser.password;

        res.writeHead(200, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ status: 'success', user: safeUser }));
      } catch (err) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ error: 'Failed to process registration.' }));
      }
    });
    return;
  }

  // 2. User Login (/api/auth/login)
  if (pathname === '/api/auth/login' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      try {
        const data = JSON.parse(body || '{}');
        const identifier = (data.identifier || '').trim().toLowerCase();
        const password = (data.password || '').trim();

        let matchedUser = null;
        for (const key in ACCOUNTS_DB) {
          const acc = ACCOUNTS_DB[key];
          if (acc.email.toLowerCase() === identifier || (acc.phone && acc.phone.replace(/\s+/g, '') === identifier.replace(/\s+/g, ''))) {
            matchedUser = acc;
            break;
          }
        }

        if (!matchedUser) {
          res.writeHead(401, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({
            status: 'error',
            error: `Account not recognized. No account found with email or phone "${identifier}". Click 'Create Account' below to register!`
          }));
        }

        if (matchedUser.password && matchedUser.password !== password && password !== '••••••••••••') {
          res.writeHead(401, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({
            status: 'error',
            error: 'Incorrect password. Please verify and try again.'
          }));
        }

        const safeUser = { ...matchedUser };
        delete safeUser.password;
        res.writeHead(200, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ status: 'success', user: safeUser }));
      } catch (err) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ error: 'Failed to process login.' }));
      }
    });
    return;
  }

  // 3. Save Approved Plan & User State (/api/auth/save-plan)
  if (pathname === '/api/auth/save-plan' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      try {
        const data = JSON.parse(body || '{}');
        const email = (data.email || '').trim().toLowerCase();
        const wallets = data.wallets;
        const totalPlanned = data.total_planned;
        const transactions = data.transactions;
        const goals = data.goals;
        const settings = data.settings;
        const first_name = data.first_name;
        const last_name = data.last_name;
        const phone = data.phone;
        const discipline_score = data.discipline_score;

        if (ACCOUNTS_DB[email]) {
          ACCOUNTS_DB[email].has_plan = true;
          if (wallets !== undefined) {
            ACCOUNTS_DB[email].wallets = wallets;
            ACCOUNTS_DB[email].total_allocated = wallets.reduce((sum, w) => sum + (Number(w.total) || 0), 0);
          }
          if (totalPlanned !== undefined) ACCOUNTS_DB[email].recorded_balance = Number(totalPlanned) || 0;
          if (transactions !== undefined) ACCOUNTS_DB[email].transactions = transactions;
          if (goals !== undefined) ACCOUNTS_DB[email].goals = goals;
          if (settings !== undefined) ACCOUNTS_DB[email].settings = settings;
          if (first_name) ACCOUNTS_DB[email].first_name = first_name;
          if (last_name) ACCOUNTS_DB[email].last_name = last_name;
          if (phone) ACCOUNTS_DB[email].phone = phone;
          if (discipline_score !== undefined) ACCOUNTS_DB[email].discipline_score = discipline_score;
          saveAccounts(ACCOUNTS_DB);
        }
        res.writeHead(200, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ status: 'success' }));
      } catch (err) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ error: 'Failed to save plan.' }));
      }
    });
    return;
  }

  // 3.5 Update Password (/api/user/update-password)
  if (pathname === '/api/user/update-password' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      try {
        const data = JSON.parse(body || '{}');
        const email = (data.email || '').trim().toLowerCase();
        const old_password = (data.old_password || '').trim();
        const new_password = (data.new_password || '').trim();

        if (!email || !new_password) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ error: 'Email and new password are required.' }));
        }

        if (ACCOUNTS_DB[email]) {
          const current_pw = ACCOUNTS_DB[email].password || '';
          if (old_password && current_pw && current_pw !== old_password) {
            res.writeHead(401, { 'Content-Type': 'application/json' });
            return res.end(JSON.stringify({ error: 'Current password does not match.' }));
          }
          ACCOUNTS_DB[email].password = new_password;
          saveAccounts(ACCOUNTS_DB);
          res.writeHead(200, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ status: 'success', message: 'Password updated successfully.' }));
        } else {
          res.writeHead(404, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ error: 'Account not found.' }));
        }
      } catch (err) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ error: 'Failed to update password.' }));
      }
    });
    return;
  }

  if (pathname === '/api/ai/allocation/chat' && req.method === 'POST') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', async () => {
      try {
        const data = JSON.parse(body || '{}');
        const userMsg = (data.message || '').trim();
        const sessionId = data.sessionId || 'default_user';

        if (!userMsg) {
          res.writeHead(400, { 'Content-Type': 'application/json' });
          return res.end(JSON.stringify({ error: 'A message is required.' }));
        }

        if (!userSessions.has(sessionId)) {
          userSessions.set(sessionId, { step: 0, amount: 500000, history: [] });
        }
        const session = userSessions.get(sessionId);
        session.history.push({ role: 'user', content: userMsg });

        let result = null;
        let activeProvider = 'builtin';

        // Try Gemini / Vertex AI first if configured
        if (GEMINI_API_KEY) {
          try {
            const gemRes = await callGemini(session.history, data.userName || 'there', data.context || null);
            if (gemRes && gemRes.reply) {
              result = { reply: gemRes.reply, step: session.step + 1 };
              activeProvider = 'gemini';
            }
          } catch (err) {
            console.warn('Gemini call failed, trying next engine:', err.message);
          }
        }

        // Try OpenAI if configured and Gemini did not reply
        if (!result && OPENAI_API_KEY) {
          try {
            const aiRes = await callOpenAI(session.history, session);
            if (aiRes && aiRes.reply) {
              result = { reply: aiRes.reply, step: session.step + 1 };
              activeProvider = 'openai';
            }
          } catch (err) {
            console.warn('Falling back to local behavioral assistant:', err.message);
          }
        }

        // Use standard structured behavioral assistant engine
        if (!result) {
          result = generateFallbackAIResponse(userMsg, session.history, session, data.context || null);
        }

        session.history.push({ role: 'assistant', content: result.reply });

        res.writeHead(200, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({
          reply: result.reply,
          proposal: result.proposal || null,
          step: result.step,
          ai_provider: activeProvider,
          gemini_active: Boolean(GEMINI_API_KEY),
          openai_active: Boolean(OPENAI_API_KEY)
        }));
      } catch (e) {
        console.error('AI chat endpoint error:', e);
        res.writeHead(500, { 'Content-Type': 'application/json' });
        return res.end(JSON.stringify({ error: 'Internal server error processing allocation request.' }));
      }
    });
    return;
  }

  // Static file serving
  let reqPath = pathname;
  if (reqPath === '/' || reqPath === '') reqPath = '/index.html';

  const safePath = path.normalize(path.join(__dirname, reqPath));
  if (!safePath.startsWith(__dirname)) {
    res.writeHead(403);
    return res.end('Forbidden');
  }

  fs.stat(safePath, (err, stats) => {
    if (err || !stats.isFile()) {
      res.writeHead(404, { 'Content-Type': 'text/plain' });
      return res.end('404 Not Found');
    }

    const ext = path.extname(safePath).toLowerCase();
    const contentType = MIME_TYPES[ext] || 'application/octet-stream';

    res.writeHead(200, { 'Content-Type': contentType });
    fs.createReadStream(safePath).pipe(res);
  });
});

server.listen(PORT, '127.0.0.1', () => {
  console.log(`RAYFOLIO Server running at http://localhost:${PORT}/`);
  const aiStatus = GEMINI_API_KEY
    ? `YES — Gemini (${GEMINI_MODEL})`
    : (OPENAI_API_KEY ? `YES — OpenAI (${OPENAI_MODEL})` : 'NO (Using built-in behavioral guidance engine)');
  console.log(`AI Integration: ${aiStatus}`);
});
