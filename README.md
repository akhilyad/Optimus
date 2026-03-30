<div align="center">

<img src="https://raw.githubusercontent.com/akhilyad/Optimus/main/static/img/banner.svg" alt="Optimus Banner" width="100%">

<br/>

<h1>
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=700&size=32&pause=1000&color=7C3AED&center=true&vCenter=true&width=600&lines=Optimus+%F0%9F%A4%96;AI+Job+Application+Autopilot;Apply+Smarter%2C+Not+Harder" alt="Optimus">
</h1>

<p align="center">
  <strong>A free, local, open-source AI-powered job application platform — no API keys, no subscriptions.</strong><br/>
  Aggregates jobs from multiple boards, scores them against your resume, and auto-applies using browser automation.
</p>

<p align="center">
  <a href="#-features"><img src="https://img.shields.io/badge/Features-7+-7c3aed?style=for-the-badge&logo=sparkles&logoColor=white" alt="Features"></a>
  <a href="#-quick-start"><img src="https://img.shields.io/badge/Setup-5 minutes-10b981?style=for-the-badge&logo=clock&logoColor=white" alt="Setup"></a>
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/Selenium-4.0-43B02A?style=for-the-badge&logo=selenium&logoColor=white" alt="Selenium">
  <img src="https://img.shields.io/badge/Ollama-Local AI-FF6B35?style=for-the-badge&logo=ollama&logoColor=white" alt="Ollama">
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge" alt="License">
</p>

<br/>

```
 ██████╗ ██████╗ ████████╗██╗███╗   ███╗██╗   ██╗███████╗
██╔═══██╗██╔══██╗╚══██╔══╝██║████╗ ████║██║   ██║██╔════╝
██║   ██║██████╔╝   ██║   ██║██╔████╔██║██║   ██║███████╗
██║   ██║██╔═══╝    ██║   ██║██║╚██╔╝██║██║   ██║╚════██║
╚██████╔╝██║        ██║   ██║██║ ╚═╝ ██║╚██████╔╝███████║
 ╚═════╝ ╚═╝        ╚═╝   ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚══════╝
         AI Job Application Autopilot  •  100% Free
```

</div>

---

## ✨ Features

<table>
<tr>
<td width="50%">

### 🔍 Multi-Source Job Aggregation
Scrapes jobs from **4+ free sources** simultaneously with no API keys:
- **RemoteOK** — 1000s of remote tech jobs
- **Arbeitnow** — Global job listings
- **WeWorkRemotely** — Curated remote jobs
- **Himalayas** — Remote-first companies

</td>
<td width="50%">

### 🤖 AI-Powered Matching
Every job is scored **0–100%** against your resume:
- Extracts skills, titles, experience from your resume
- Keyword overlap + semantic matching
- **Ollama local LLM** for deep analysis
- Zero cost — runs entirely on your machine

</td>
</tr>
<tr>
<td width="50%">

### ⚡ Auto Apply Autopilot
Set it and forget it — Optimus applies for you:
- **LinkedIn Easy Apply** automation
- **Indeed Apply** form filler
- **Generic apply** — smart form detection
- Daily application limits to stay human-like
- Headless or visible browser mode

</td>
<td width="50%">

### 📝 AI Cover Letter Generator
Personalized cover letters in seconds:
- Uses **Ollama** (local LLM) for natural language
- Template fallback — always works offline
- Regenerate with one click
- Auto-fills application forms

</td>
</tr>
<tr>
<td width="50%">

### 📄 Smart Resume Parser
Upload PDF or DOCX — Optimus extracts:
- Skills and technologies
- Years of experience
- Education details
- Contact info (auto-fills your profile)

</td>
<td width="50%">

### 📊 Application Tracker
Full Kanban-style pipeline:
- Applied → Interview → Offer → Rejected
- Notes per application
- Real-time status updates via WebSocket
- 14-day application activity chart

</td>
</tr>
</table>

---

## 🖥️ UI Preview

<div align="center">

| Dashboard | Job Board | Application Tracker |
|:---------:|:---------:|:-------------------:|
| Stats, charts, activity feed | AI-scored job cards | Kanban status pipeline |

| Resume Manager | Settings | Activity Logs |
|:--------------:|:--------:|:-------------:|
| Upload & parse resume | Profile + autopilot config | Real-time terminal |

> **Dark theme** throughout with real-time WebSocket updates, animated match-score rings, and a responsive sidebar layout.

</div>

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Google Chrome (for auto-apply)
- [Ollama](https://ollama.com) *(optional, for AI cover letters)*

### 1. Clone & Install

```bash
git clone https://github.com/akhilyad/Optimus.git
cd Optimus
```

**Windows (recommended):**
```bash
run.bat
```

**Manual:**
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

pip install -r requirements.txt
python app.py
```

### 2. Open in Browser

```
http://localhost:5000
```

### 3. (Optional) Set up Ollama AI

```bash
# Install Ollama from https://ollama.com
ollama pull llama3.2
# Optimus auto-detects it — no config needed
```

---

## ⚙️ Configuration

Everything is configured through the **Settings UI** — no `.env` files needed.

| Setting | Description |
|---------|-------------|
| **Full Name / Email / Phone** | Used to auto-fill application forms |
| **Target Job Titles** | E.g. `Software Engineer, Backend Developer` |
| **Skills** | Comma-separated; auto-extracted from resume |
| **Blacklist Companies** | Never apply to these |
| **Blacklist Keywords** | Skip jobs containing these words |
| **Daily Apply Limit** | Max applications per day in autopilot mode |
| **Auto Apply Toggle** | Enable/disable the autopilot agent |

---

## 🗂️ Project Structure

```
Optimus/
├── app.py                  # Flask app — all routes & background workers
├── config.py               # Configuration
├── database.py             # SQLAlchemy models
├── requirements.txt        # Python dependencies
├── run.bat                 # Windows one-click launcher
│
├── modules/
│   ├── job_scraper.py      # Multi-source job scraper (4 free APIs)
│   ├── auto_apply.py       # Selenium automation (LinkedIn, Indeed, Generic)
│   ├── ai_engine.py        # Ollama LLM + template cover letter engine
│   └── resume_parser.py    # PDF/DOCX resume parser
│
├── templates/
│   ├── base.html           # Sidebar layout with WebSocket connection
│   ├── dashboard.html      # Stats, charts, activity feed
│   ├── jobs.html           # Filterable job board grid
│   ├── job_detail.html     # Job details + apply panel + cover letter
│   ├── applications.html   # Application tracker with status control
│   ├── resume.html         # Resume upload with drag & drop
│   ├── settings.html       # Full settings panel
│   └── logs.html           # Real-time terminal log view
│
└── static/
    ├── css/style.css       # Full dark theme (600+ lines)
    └── js/main.js          # WebSocket, charts, toasts, UI logic
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Dashboard |
| `GET` | `/jobs` | Job board with filters |
| `GET` | `/jobs/<id>` | Job detail + cover letter |
| `GET` | `/applications` | Application tracker |
| `POST` | `/api/scrape` | Trigger job scrape (background) |
| `POST` | `/api/apply/<id>` | Auto-apply to a job |
| `POST` | `/api/autopilot/start` | Start autopilot agent |
| `POST` | `/api/autopilot/stop` | Stop autopilot |
| `GET` | `/api/stats` | Dashboard statistics |
| `POST` | `/api/generate-cover-letter` | AI cover letter |
| `GET` | `/api/ollama/status` | Check local AI status |

---

## 🧠 How the AI Works

Optimus uses **no paid AI APIs**. All AI runs locally:

```
Resume Upload
     │
     ▼
Resume Parser ──► Extract skills, experience, education
     │
     ▼
Job Score Engine ──► Title match (30pts) + Skills match (40pts)
                      + Remote pref (10pts) + Content quality (20pts)
                                   │
                                   ▼
                          Score: 0–100% Match
                                   │
                    ┌──────────────┴──────────────┐
                    ▼                             ▼
              Ollama Online              Ollama Offline
          (llama3.2, qwen3, etc.)    (Template engine)
                    │                             │
                    └──────────────┬──────────────┘
                                   ▼
                          Cover Letter Generated
```

---

## 🔒 Privacy

- **100% local** — all data stays on your machine
- **SQLite database** — `data/optimus.db` — no cloud sync
- **No telemetry** — zero external data collection
- **No accounts** — no sign-up, no login, no SaaS

---

## 🤝 Contributing

Contributions are welcome!

```bash
git checkout -b feature/your-feature
# make changes
git commit -m "feat: add your feature"
git push origin feature/your-feature
# open a pull request
```

**Ideas for contributions:**
- Add more job board scrapers (Glassdoor, Dice, Wellfound)
- Improve LinkedIn/Indeed Selenium flows
- Add email notifications
- Add export to CSV/Excel
- Mobile-responsive improvements

---

## 📄 License

MIT License — free to use, modify, and distribute.

---

<div align="center">

**Built with ❤️ — A free, open-source alternative to JobCopilot**

⭐ **Star this repo** if Optimus helps your job search!

</div>
