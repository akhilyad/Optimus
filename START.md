# Optimus - AI Job Application Autopilot

## Quick Start

### Option 1: Double-click `run.bat`
This handles everything automatically.

### Option 2: Manual start
```bash
cd C:\Users\akhil\optimus
venv\Scripts\activate
python app.py
```

Then open: **http://localhost:5000**

---

## Setup Steps (first time)
1. Go to **Settings** → fill your name, email, target job titles, skills
2. Go to **Resume** → upload your PDF/DOCX resume
3. Click **Find Jobs** (top right) to scrape job boards
4. Browse **Jobs** tab → AI-scored matches
5. Click **Apply** on any job for Auto Apply, or enable **Autopilot**

---

## Features
- **Free job sources**: RemoteOK, Arbeitnow, WeWorkRemotely, Himalayas
- **AI cover letters**: Uses your local Ollama (qwen3:1.7b detected!) 
- **Auto Apply**: Selenium-powered for LinkedIn Easy Apply, Indeed
- **Autopilot**: Set daily limit, runs in background
- **Application tracker**: Kanban-style status tracking
- **Resume parsing**: Auto-extracts skills and experience

---

## AI (Ollama)
Ollama is already running with `qwen3:1.7b`. Cover letters are generated using it.
To add a better model: `ollama pull llama3.2`
