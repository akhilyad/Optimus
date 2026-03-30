import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'optimus-secret-key-2024-change-in-production')
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{BASE_DIR / 'data' / 'optimus.db'}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = str(BASE_DIR / 'data' / 'resumes')
    ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc'}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB

    # Ollama local AI (completely free, no API key needed)
    OLLAMA_BASE_URL = 'http://localhost:11434'
    OLLAMA_DEFAULT_MODEL = 'llama3.2'

    # Job scraping settings
    SCRAPE_INTERVAL_MINUTES = 30
    MAX_JOBS_PER_FETCH = 50

    # Auto-apply settings
    APPLY_DELAY_SECONDS = 3   # Delay between actions to avoid detection
    HEADLESS_BROWSER = False   # Set True for background operation

    # Job sources
    JOB_SOURCES = {
        'remoteok': True,
        'arbeitnow': True,
        'weworkremotely': True,
        'himalayas': True,
        'linkedin': False,   # Requires Selenium + logged-in session
        'indeed': False,     # Requires Selenium
    }
