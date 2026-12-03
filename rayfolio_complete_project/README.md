# RAYFOLIO — Behavioral Money Discipline & Multi-Currency Platform

> **"Give Your Money A Job."**  
> Plan your money. Understand your behaviour. Make better financial decisions.

---

## 📌 Complete Handover & Architecture Documentation
For comprehensive technical details, data structures, multi-account isolation rules, currency exchange engine, and developer instructions, see:
👉 **[HANDOVER_NOTES.md](file:///C:/Users/USER%20PC/.gemini/antigravity/scratch/rayfolio/HANDOVER_NOTES.md)**

---

## 🚀 Running on Python

The backend server is built with standard library Python (supports **Python 3.8+**) and requires **zero external pip dependencies** to get started.

### 1. Run with Python Command
Open terminal / command prompt in this directory and run:

```bash
python server.py
```
*(You can also run `python app.py` or double-click `run.bat` on Windows)*

### 2. Open in Browser
Visit:
👉 **[http://localhost:3000/](http://localhost:3000/)**

---

## 🔑 Optional OpenAI API Key Integration

1. Open `.env` (or copy from `.env.example`).
2. Add your OpenAI API key:
   ```env
   OPENAI_API_KEY=sk-your-openai-api-key
   OPENAI_MODEL=gpt-4o-mini
   ```
3. Restart `python server.py`.  
   *Note: If no API key is set, RAYFOLIO automatically uses its built-in behavioral guidance engine to test all flows offline.*

---

## 📁 Project Structure

```
rayfolio/
├── server.py             # Main Python backend (REST API, static server, AI endpoint)
├── app.py                # Python entry point alias
├── main.py               # Python entry point alias
├── index.html            # Compiled, production-ready standalone client app
├── template.html         # Master template source
├── compile_app.ps1       # Compiler script (template.html -> index.html & artifacts)
├── rayfolio-theme.css    # Official brand design tokens & CSS variables
├── HANDOVER_NOTES.md     # Full technical handover notes for developers & editors
├── run.bat               # Windows 1-click launcher
├── requirements.txt      # Optional Python packages
├── .env                  # Private environment variables (API keys)
├── .env.example          # Environment template
├── assets/               # Brand assets & 3D ribbon logo
└── data/                 # Local JSON database storage
```
