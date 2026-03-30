from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()


class UserProfile(db.Model):
    __tablename__ = 'user_profile'
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(200), default='')
    email = db.Column(db.String(200), default='')
    phone = db.Column(db.String(50), default='')
    location = db.Column(db.String(200), default='')
    linkedin_url = db.Column(db.String(500), default='')
    github_url = db.Column(db.String(500), default='')
    portfolio_url = db.Column(db.String(500), default='')
    job_titles = db.Column(db.Text, default='')          # comma-separated
    skills = db.Column(db.Text, default='')              # comma-separated
    experience_years = db.Column(db.Integer, default=0)
    desired_salary_min = db.Column(db.Integer, default=0)
    desired_salary_max = db.Column(db.Integer, default=0)
    desired_location = db.Column(db.String(200), default='Remote')
    blacklist_companies = db.Column(db.Text, default='') # comma-separated
    blacklist_keywords = db.Column(db.Text, default='')  # comma-separated
    auto_apply_enabled = db.Column(db.Boolean, default=False)
    daily_apply_limit = db.Column(db.Integer, default=10)
    cover_letter_template = db.Column(db.Text, default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def get_job_titles_list(self):
        return [t.strip() for t in self.job_titles.split(',') if t.strip()]

    def get_skills_list(self):
        return [s.strip() for s in self.skills.split(',') if s.strip()]

    def get_blacklist_companies(self):
        return [c.strip().lower() for c in self.blacklist_companies.split(',') if c.strip()]

    def get_blacklist_keywords(self):
        return [k.strip().lower() for k in self.blacklist_keywords.split(',') if k.strip()]


class Resume(db.Model):
    __tablename__ = 'resume'
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(500), nullable=False)
    original_name = db.Column(db.String(500), nullable=False)
    file_path = db.Column(db.String(1000), nullable=False)
    file_size = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    parsed_text = db.Column(db.Text, default='')
    extracted_skills = db.Column(db.Text, default='')
    extracted_experience = db.Column(db.Text, default='')
    extracted_education = db.Column(db.Text, default='')
    upload_date = db.Column(db.DateTime, default=datetime.utcnow)

    def get_skills_list(self):
        return [s.strip() for s in self.extracted_skills.split(',') if s.strip()]


class Job(db.Model):
    __tablename__ = 'job'
    id = db.Column(db.Integer, primary_key=True)
    external_id = db.Column(db.String(500), unique=True, nullable=False)
    title = db.Column(db.String(500), nullable=False)
    company = db.Column(db.String(500), nullable=False)
    location = db.Column(db.String(500), default='Remote')
    job_type = db.Column(db.String(100), default='')       # full-time, part-time, contract
    remote = db.Column(db.Boolean, default=False)
    salary = db.Column(db.String(200), default='')
    description = db.Column(db.Text, default='')
    requirements = db.Column(db.Text, default='')
    apply_url = db.Column(db.String(2000), nullable=False)
    source = db.Column(db.String(100), nullable=False)     # remoteok, linkedin, indeed, etc.
    source_logo = db.Column(db.String(500), default='')
    company_logo = db.Column(db.String(500), default='')
    tags = db.Column(db.Text, default='')                  # comma-separated
    match_score = db.Column(db.Float, default=0.0)         # 0-100 match with resume
    status = db.Column(db.String(50), default='new')       # new, saved, applied, rejected, hidden
    scraped_at = db.Column(db.DateTime, default=datetime.utcnow)
    posted_at = db.Column(db.DateTime, nullable=True)

    def get_tags_list(self):
        return [t.strip() for t in self.tags.split(',') if t.strip()]

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'company': self.company,
            'location': self.location,
            'remote': self.remote,
            'salary': self.salary,
            'source': self.source,
            'apply_url': self.apply_url,
            'tags': self.get_tags_list(),
            'match_score': round(self.match_score, 1),
            'status': self.status,
            'scraped_at': self.scraped_at.isoformat() if self.scraped_at else None,
            'description': self.description[:500] + '...' if len(self.description) > 500 else self.description,
        }


class Application(db.Model):
    __tablename__ = 'application'
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('job.id'), nullable=False)
    job = db.relationship('Job', backref='applications')
    status = db.Column(db.String(50), default='applied')   # applied, interview, offer, rejected, withdrawn
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    cover_letter = db.Column(db.Text, default='')
    resume_used = db.Column(db.String(500), default='')
    notes = db.Column(db.Text, default='')
    auto_applied = db.Column(db.Boolean, default=False)
    apply_method = db.Column(db.String(100), default='manual')  # manual, linkedin_easy, indeed, generic
    response_received = db.Column(db.Boolean, default=False)
    follow_up_date = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'job': {
                'title': self.job.title,
                'company': self.job.company,
                'location': self.job.location,
                'source': self.job.source,
                'apply_url': self.job.apply_url,
            },
            'status': self.status,
            'applied_at': self.applied_at.isoformat() if self.applied_at else None,
            'auto_applied': self.auto_applied,
            'cover_letter': self.cover_letter[:200] + '...' if len(self.cover_letter) > 200 else self.cover_letter,
        }


class ActivityLog(db.Model):
    __tablename__ = 'activity_log'
    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(100), nullable=False)   # scrape, apply, error, info
    message = db.Column(db.Text, nullable=False)
    details = db.Column(db.Text, default='')
    level = db.Column(db.String(20), default='info')          # info, success, warning, error
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'event_type': self.event_type,
            'message': self.message,
            'level': self.level,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
