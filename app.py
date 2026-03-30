"""
Optimus - AI Job Application Autopilot
A free, local alternative to JobCopilot.com
No API keys required. Runs on your PC with internet access.
"""
import os
import json
import uuid
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, send_from_directory
from flask_socketio import SocketIO, emit
from werkzeug.utils import secure_filename

from config import Config
from database import db, UserProfile, Resume, Job, Application, ActivityLog

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Ensure data directories exist
Path(app.config['UPLOAD_FOLDER']).mkdir(parents=True, exist_ok=True)
Path('data').mkdir(exist_ok=True)
Path('static/img').mkdir(parents=True, exist_ok=True)

# Initialize extensions
db.init_app(app)
socketio = SocketIO(app, async_mode='threading', cors_allowed_origins='*')

# Global state for background operations
_scraping_active = False
_autopilot_active = False
_scraping_thread = None
_autopilot_thread = None


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def log_activity(event_type, message, details='', level='info'):
    """Add an activity log entry."""
    with app.app_context():
        log = ActivityLog(event_type=event_type, message=message, details=details, level=level)
        db.session.add(log)
        db.session.commit()
        socketio.emit('activity_log', log.to_dict())


def get_or_create_profile():
    """Get the user profile or create a default one."""
    profile = UserProfile.query.first()
    if not profile:
        profile = UserProfile()
        db.session.add(profile)
        db.session.commit()
    return profile


# ============================================================
# ROUTES
# ============================================================

@app.route('/')
def dashboard():
    profile = get_or_create_profile()
    total_jobs = Job.query.count()
    new_jobs = Job.query.filter_by(status='new').count()
    total_applications = Application.query.count()
    applied_today = Application.query.filter(
        Application.applied_at >= datetime.utcnow().replace(hour=0, minute=0, second=0)
    ).count()
    interviews = Application.query.filter_by(status='interview').count()
    offers = Application.query.filter_by(status='offer').count()

    recent_applications = Application.query.order_by(Application.applied_at.desc()).limit(5).all()
    recent_logs = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(10).all()

    # Application status breakdown
    status_counts = {
        'applied': Application.query.filter_by(status='applied').count(),
        'interview': interviews,
        'offer': offers,
        'rejected': Application.query.filter_by(status='rejected').count(),
    }

    active_resume = Resume.query.filter_by(is_active=True).first()

    return render_template('dashboard.html',
        profile=profile,
        total_jobs=total_jobs,
        new_jobs=new_jobs,
        total_applications=total_applications,
        applied_today=applied_today,
        interviews=interviews,
        offers=offers,
        recent_applications=recent_applications,
        recent_logs=recent_logs,
        status_counts=status_counts,
        active_resume=active_resume,
        scraping_active=_scraping_active,
        autopilot_active=_autopilot_active,
    )


@app.route('/jobs')
def jobs():
    profile = get_or_create_profile()
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'new')
    source = request.args.get('source', '')
    search = request.args.get('q', '')
    sort = request.args.get('sort', 'match_score')

    query = Job.query

    if status:
        query = query.filter_by(status=status)
    if source:
        query = query.filter_by(source=source)
    if search:
        query = query.filter(
            (Job.title.ilike(f'%{search}%')) |
            (Job.company.ilike(f'%{search}%')) |
            (Job.description.ilike(f'%{search}%'))
        )

    if sort == 'match_score':
        query = query.order_by(Job.match_score.desc())
    elif sort == 'date':
        query = query.order_by(Job.scraped_at.desc())
    elif sort == 'company':
        query = query.order_by(Job.company.asc())

    jobs_paginated = query.paginate(page=page, per_page=20, error_out=False)

    sources = db.session.query(Job.source, db.func.count(Job.id)).group_by(Job.source).all()

    return render_template('jobs.html',
        jobs=jobs_paginated,
        profile=profile,
        current_status=status,
        current_source=source,
        search=search,
        sort=sort,
        sources=sources,
    )


@app.route('/jobs/<int:job_id>')
def job_detail(job_id):
    job = Job.query.get_or_404(job_id)
    profile = get_or_create_profile()
    existing_app = Application.query.filter_by(job_id=job_id).first()

    # Generate cover letter preview
    cover_letter = ''
    if profile.full_name:
        from modules.ai_engine import generate_cover_letter
        cover_letter = generate_cover_letter(
            job.title, job.company, job.description,
            {
                'full_name': profile.full_name,
                'skills_list': profile.get_skills_list(),
                'experience_years': profile.experience_years,
            }
        )

    return render_template('job_detail.html',
        job=job,
        profile=profile,
        existing_app=existing_app,
        cover_letter=cover_letter,
    )


@app.route('/jobs/<int:job_id>/save', methods=['POST'])
def save_job(job_id):
    job = Job.query.get_or_404(job_id)
    job.status = 'saved'
    db.session.commit()
    return jsonify({'success': True, 'status': 'saved'})


@app.route('/jobs/<int:job_id>/hide', methods=['POST'])
def hide_job(job_id):
    job = Job.query.get_or_404(job_id)
    job.status = 'hidden'
    db.session.commit()
    return jsonify({'success': True, 'status': 'hidden'})


@app.route('/applications')
def applications():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    search = request.args.get('q', '')

    query = Application.query.join(Job)

    if status:
        query = query.filter(Application.status == status)
    if search:
        query = query.filter(
            (Job.title.ilike(f'%{search}%')) |
            (Job.company.ilike(f'%{search}%'))
        )

    apps_paginated = query.order_by(Application.applied_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )

    status_counts = {
        'all': Application.query.count(),
        'applied': Application.query.filter_by(status='applied').count(),
        'interview': Application.query.filter_by(status='interview').count(),
        'offer': Application.query.filter_by(status='offer').count(),
        'rejected': Application.query.filter_by(status='rejected').count(),
    }

    return render_template('applications.html',
        applications=apps_paginated,
        current_status=status,
        search=search,
        status_counts=status_counts,
    )


@app.route('/applications/<int:app_id>/status', methods=['POST'])
def update_application_status(app_id):
    application = Application.query.get_or_404(app_id)
    new_status = request.json.get('status')
    valid_statuses = ['applied', 'interview', 'offer', 'rejected', 'withdrawn']
    if new_status in valid_statuses:
        application.status = new_status
        application.updated_at = datetime.utcnow()
        db.session.commit()
        log_activity('status_update', f"Updated {application.job.title} at {application.job.company} to {new_status}", level='info')
        return jsonify({'success': True, 'status': new_status})
    return jsonify({'success': False, 'error': 'Invalid status'}), 400


@app.route('/applications/<int:app_id>/notes', methods=['POST'])
def update_application_notes(app_id):
    application = Application.query.get_or_404(app_id)
    application.notes = request.json.get('notes', '')
    db.session.commit()
    return jsonify({'success': True})


@app.route('/resume')
def resume():
    resumes = Resume.query.order_by(Resume.upload_date.desc()).all()
    active_resume = Resume.query.filter_by(is_active=True).first()
    return render_template('resume.html', resumes=resumes, active_resume=active_resume)


@app.route('/resume/upload', methods=['POST'])
def upload_resume():
    if 'resume' not in request.files:
        flash('No file selected', 'error')
        return redirect(url_for('resume'))

    file = request.files['resume']
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('resume'))

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_name = f"{uuid.uuid4().hex}_{filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
        file.save(file_path)

        # Parse resume
        from modules.resume_parser import parse_resume
        parsed = parse_resume(file_path)

        # Deactivate other resumes
        Resume.query.update({'is_active': False})

        resume_obj = Resume(
            filename=unique_name,
            original_name=filename,
            file_path=file_path,
            file_size=os.path.getsize(file_path),
            is_active=True,
            parsed_text=parsed.get('text', '')[:10000],
            extracted_skills=','.join(parsed.get('skills', [])),
            extracted_experience=str(parsed.get('experience_years', 0)),
            extracted_education=parsed.get('education', ''),
        )
        db.session.add(resume_obj)

        # Auto-update profile with extracted data
        profile = get_or_create_profile()
        if not profile.email and parsed.get('email'):
            profile.email = parsed['email']
        if not profile.phone and parsed.get('phone'):
            profile.phone = parsed['phone']
        if not profile.skills and parsed.get('skills'):
            profile.skills = ','.join(parsed['skills'][:30])
        if not profile.experience_years and parsed.get('experience_years'):
            profile.experience_years = parsed['experience_years']

        db.session.commit()

        log_activity('resume_upload', f"Resume uploaded: {filename}", level='success')
        flash(f'Resume uploaded successfully! Extracted {len(parsed.get("skills", []))} skills.', 'success')
    else:
        flash('Invalid file type. Please upload PDF or DOCX', 'error')

    return redirect(url_for('resume'))


@app.route('/resume/<int:resume_id>/activate', methods=['POST'])
def activate_resume(resume_id):
    Resume.query.update({'is_active': False})
    resume = Resume.query.get_or_404(resume_id)
    resume.is_active = True
    db.session.commit()
    return jsonify({'success': True})


@app.route('/resume/<int:resume_id>/delete', methods=['POST'])
def delete_resume(resume_id):
    resume = Resume.query.get_or_404(resume_id)
    try:
        if os.path.exists(resume.file_path):
            os.remove(resume.file_path)
    except Exception:
        pass
    db.session.delete(resume)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/resume/<filename>')
def serve_resume(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/settings')
def settings():
    profile = get_or_create_profile()
    from modules.ai_engine import is_ollama_available, get_available_models
    ollama_status = is_ollama_available()
    ollama_models = get_available_models() if ollama_status else []
    return render_template('settings.html',
        profile=profile,
        ollama_status=ollama_status,
        ollama_models=ollama_models,
    )


@app.route('/settings/save', methods=['POST'])
def save_settings():
    profile = get_or_create_profile()
    data = request.json or request.form

    fields = ['full_name', 'email', 'phone', 'location', 'linkedin_url', 'github_url',
              'portfolio_url', 'job_titles', 'skills', 'desired_location',
              'blacklist_companies', 'blacklist_keywords', 'cover_letter_template']

    for field in fields:
        if field in data:
            setattr(profile, field, data[field])

    int_fields = ['experience_years', 'desired_salary_min', 'desired_salary_max', 'daily_apply_limit']
    for field in int_fields:
        if field in data:
            try:
                setattr(profile, field, int(data[field]))
            except (ValueError, TypeError):
                pass

    if 'auto_apply_enabled' in data:
        val = data['auto_apply_enabled']
        profile.auto_apply_enabled = val in [True, 'true', '1', 'on']

    profile.updated_at = datetime.utcnow()
    db.session.commit()
    log_activity('settings', 'Profile settings updated', level='info')

    if request.is_json:
        return jsonify({'success': True})
    flash('Settings saved successfully!', 'success')
    return redirect(url_for('settings'))


@app.route('/logs')
def logs():
    page = request.args.get('page', 1, type=int)
    level = request.args.get('level', '')

    query = ActivityLog.query
    if level:
        query = query.filter_by(level=level)

    logs_paginated = query.order_by(ActivityLog.created_at.desc()).paginate(
        page=page, per_page=50, error_out=False
    )
    return render_template('logs.html', logs=logs_paginated, current_level=level)


# ============================================================
# API ENDPOINTS
# ============================================================

@app.route('/api/scrape', methods=['POST'])
def api_scrape():
    """Trigger a job scrape."""
    global _scraping_active, _scraping_thread

    if _scraping_active:
        return jsonify({'success': False, 'message': 'Scraping already in progress'})

    def scrape_worker():
        global _scraping_active
        _scraping_active = True
        try:
            with app.app_context():
                profile = get_or_create_profile()
                keywords = profile.get_job_titles_list() + profile.get_skills_list()[:5]

                log_activity('scrape', f'Started job scraping with keywords: {", ".join(keywords[:5])}', level='info')
                socketio.emit('scrape_status', {'status': 'started', 'message': 'Job scraping started...'})

                from modules.job_scraper import scrape_all_sources, score_job
                jobs_data = scrape_all_sources(
                    keywords=keywords if keywords else None,
                    sources=Config.JOB_SOURCES
                )

                new_count = 0
                updated_count = 0

                for job_data in jobs_data:
                    existing = Job.query.filter_by(external_id=job_data['external_id']).first()
                    if existing:
                        updated_count += 1
                        continue

                    # Score the job
                    score = score_job(job_data, profile)

                    job = Job(
                        external_id=job_data['external_id'],
                        title=job_data['title'],
                        company=job_data['company'],
                        location=job_data.get('location', 'Remote'),
                        remote=job_data.get('remote', False),
                        job_type=job_data.get('job_type', ''),
                        salary=job_data.get('salary', ''),
                        description=job_data.get('description', ''),
                        requirements=job_data.get('requirements', ''),
                        apply_url=job_data.get('apply_url', ''),
                        source=job_data.get('source', ''),
                        company_logo=job_data.get('company_logo', ''),
                        tags=job_data.get('tags', ''),
                        match_score=score,
                        posted_at=job_data.get('posted_at'),
                        status='new',
                    )
                    db.session.add(job)
                    new_count += 1

                    # Real-time update
                    if new_count % 10 == 0:
                        socketio.emit('scrape_progress', {
                            'new': new_count,
                            'total': len(jobs_data),
                        })

                db.session.commit()
                msg = f'Scraping complete: {new_count} new jobs, {updated_count} existing'
                log_activity('scrape', msg, level='success')
                socketio.emit('scrape_status', {'status': 'complete', 'message': msg, 'new_jobs': new_count})

        except Exception as e:
            logger.error(f"Scrape error: {e}", exc_info=True)
            with app.app_context():
                log_activity('scrape', f'Scraping failed: {str(e)}', level='error')
            socketio.emit('scrape_status', {'status': 'error', 'message': str(e)})
        finally:
            _scraping_active = False

    _scraping_thread = threading.Thread(target=scrape_worker, daemon=True)
    _scraping_thread.start()

    return jsonify({'success': True, 'message': 'Scraping started'})


@app.route('/api/apply/<int:job_id>', methods=['POST'])
def api_apply(job_id):
    """Trigger auto-apply for a specific job."""
    job = Job.query.get_or_404(job_id)
    profile = get_or_create_profile()
    data = request.json or {}

    if not profile.full_name or not profile.email:
        return jsonify({'success': False, 'message': 'Please complete your profile (name and email required)'})

    active_resume = Resume.query.filter_by(is_active=True).first()
    resume_path = active_resume.file_path if active_resume else None

    cover_letter = data.get('cover_letter', '')
    if not cover_letter:
        from modules.ai_engine import generate_cover_letter
        cover_letter = generate_cover_letter(
            job.title, job.company, job.description,
            {
                'full_name': profile.full_name,
                'skills_list': profile.get_skills_list(),
                'experience_years': profile.experience_years,
            }
        )

    user_data = {
        'full_name': profile.full_name,
        'email': profile.email,
        'phone': profile.phone,
        'linkedin_url': profile.linkedin_url,
        'github_url': profile.github_url,
        'portfolio_url': profile.portfolio_url,
        'experience_years': profile.experience_years,
        'skills': profile.get_skills_list(),
    }

    def apply_worker():
        with app.app_context():
            try:
                log_activity('apply', f'Auto-applying to {job.title} at {job.company}', level='info')
                socketio.emit('apply_status', {'job_id': job_id, 'status': 'started'})

                from modules.auto_apply import auto_apply
                result = auto_apply(
                    job_url=job.apply_url,
                    user_data=user_data,
                    resume_path=resume_path,
                    cover_letter=cover_letter,
                    headless=Config.HEADLESS_BROWSER,
                    source=job.source,
                )

                # Record application
                app_record = Application(
                    job_id=job_id,
                    status='applied' if result['success'] else 'failed',
                    cover_letter=cover_letter,
                    resume_used=active_resume.original_name if active_resume else '',
                    auto_applied=True,
                    apply_method=result.get('method', 'auto'),
                )
                db.session.add(app_record)
                job.status = 'applied' if result['success'] else job.status
                db.session.commit()

                level = 'success' if result['success'] else 'error'
                log_activity('apply', result['message'], level=level)
                socketio.emit('apply_status', {
                    'job_id': job_id,
                    'status': 'success' if result['success'] else 'failed',
                    'message': result['message'],
                })

            except Exception as e:
                logger.error(f"Apply worker error: {e}", exc_info=True)
                socketio.emit('apply_status', {'job_id': job_id, 'status': 'error', 'message': str(e)})

    thread = threading.Thread(target=apply_worker, daemon=True)
    thread.start()

    return jsonify({'success': True, 'message': 'Application started in background'})


@app.route('/api/apply-manual/<int:job_id>', methods=['POST'])
def api_apply_manual(job_id):
    """Record a manual job application."""
    job = Job.query.get_or_404(job_id)

    existing = Application.query.filter_by(job_id=job_id).first()
    if existing:
        return jsonify({'success': False, 'message': 'Already applied to this job'})

    cover_letter = request.json.get('cover_letter', '') if request.json else ''

    application = Application(
        job_id=job_id,
        status='applied',
        cover_letter=cover_letter,
        auto_applied=False,
        apply_method='manual',
    )
    db.session.add(application)
    job.status = 'applied'
    db.session.commit()

    log_activity('apply', f'Manually applied to {job.title} at {job.company}', level='success')
    return jsonify({'success': True, 'message': 'Application recorded'})


@app.route('/api/autopilot/start', methods=['POST'])
def start_autopilot():
    """Start the autopilot - continuously scrape and apply."""
    global _autopilot_active, _autopilot_thread

    if _autopilot_active:
        return jsonify({'success': False, 'message': 'Autopilot already running'})

    profile = get_or_create_profile()
    if not profile.auto_apply_enabled:
        return jsonify({'success': False, 'message': 'Auto-apply is disabled in settings'})

    def autopilot_worker():
        global _autopilot_active
        _autopilot_active = True
        try:
            with app.app_context():
                log_activity('autopilot', 'Autopilot started', level='success')
                socketio.emit('autopilot_status', {'active': True, 'message': 'Autopilot started'})

                while _autopilot_active:
                    profile = get_or_create_profile()
                    daily_limit = profile.daily_apply_limit or 10

                    # Check today's application count
                    today_count = Application.query.filter(
                        Application.applied_at >= datetime.utcnow().replace(hour=0, minute=0, second=0)
                    ).count()

                    if today_count >= daily_limit:
                        log_activity('autopilot', f'Daily limit reached ({daily_limit})', level='info')
                        import time
                        time.sleep(3600)  # Wait 1 hour
                        continue

                    # Get high-match jobs
                    top_jobs = Job.query.filter_by(status='new').filter(
                        Job.match_score >= 50
                    ).order_by(Job.match_score.desc()).limit(5).all()

                    if not top_jobs:
                        # Trigger a scrape
                        log_activity('autopilot', 'No high-match jobs found, triggering scrape', level='info')
                        import time
                        time.sleep(60)
                        continue

                    for job in top_jobs[:min(3, daily_limit - today_count)]:
                        if not _autopilot_active:
                            break

                        active_resume = Resume.query.filter_by(is_active=True).first()
                        from modules.ai_engine import generate_cover_letter
                        cover_letter = generate_cover_letter(
                            job.title, job.company, job.description,
                            {
                                'full_name': profile.full_name,
                                'skills_list': profile.get_skills_list(),
                                'experience_years': profile.experience_years,
                            }
                        )

                        user_data = {
                            'full_name': profile.full_name,
                            'email': profile.email,
                            'phone': profile.phone,
                            'linkedin_url': profile.linkedin_url,
                            'experience_years': profile.experience_years,
                        }

                        from modules.auto_apply import auto_apply
                        result = auto_apply(
                            job_url=job.apply_url,
                            user_data=user_data,
                            resume_path=active_resume.file_path if active_resume else None,
                            cover_letter=cover_letter,
                            headless=True,
                            source=job.source,
                        )

                        application = Application(
                            job_id=job.id,
                            status='applied' if result['success'] else 'failed',
                            cover_letter=cover_letter,
                            auto_applied=True,
                            apply_method=result.get('method', 'auto'),
                        )
                        db.session.add(application)
                        job.status = 'applied'
                        db.session.commit()

                        level = 'success' if result['success'] else 'warning'
                        log_activity('autopilot', f"{job.title} at {job.company}: {result['message']}", level=level)
                        socketio.emit('autopilot_progress', {
                            'job_title': job.title,
                            'company': job.company,
                            'success': result['success'],
                        })

                        import time
                        time.sleep(Config.APPLY_DELAY_SECONDS * 10)

                    import time
                    time.sleep(300)  # 5 min between batches

        except Exception as e:
            logger.error(f"Autopilot error: {e}", exc_info=True)
            with app.app_context():
                log_activity('autopilot', f'Autopilot error: {str(e)}', level='error')
        finally:
            _autopilot_active = False
            socketio.emit('autopilot_status', {'active': False, 'message': 'Autopilot stopped'})

    _autopilot_thread = threading.Thread(target=autopilot_worker, daemon=True)
    _autopilot_thread.start()

    return jsonify({'success': True, 'message': 'Autopilot started'})


@app.route('/api/autopilot/stop', methods=['POST'])
def stop_autopilot():
    global _autopilot_active
    _autopilot_active = False
    log_activity('autopilot', 'Autopilot stopped by user', level='info')
    return jsonify({'success': True, 'message': 'Autopilot stopping...'})


@app.route('/api/stats')
def api_stats():
    """Get dashboard statistics."""
    # Applications by day (last 14 days)
    now = datetime.utcnow()
    days_data = []
    for i in range(13, -1, -1):
        day = now - timedelta(days=i)
        day_start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        count = Application.query.filter(
            Application.applied_at >= day_start,
            Application.applied_at < day_end,
        ).count()
        days_data.append({'date': day_start.strftime('%m/%d'), 'count': count})

    # Source breakdown
    sources = db.session.query(Job.source, db.func.count(Job.id)).group_by(Job.source).all()
    source_data = [{'source': s[0], 'count': s[1]} for s in sources]

    # Status breakdown
    status_data = []
    for status in ['applied', 'interview', 'offer', 'rejected']:
        count = Application.query.filter_by(status=status).count()
        status_data.append({'status': status, 'count': count})

    # Top matching jobs
    top_jobs = Job.query.filter_by(status='new').order_by(
        Job.match_score.desc()
    ).limit(5).all()

    return jsonify({
        'applications_by_day': days_data,
        'sources': source_data,
        'status_breakdown': status_data,
        'top_jobs': [j.to_dict() for j in top_jobs],
        'total_jobs': Job.query.count(),
        'new_jobs': Job.query.filter_by(status='new').count(),
        'total_applications': Application.query.count(),
        'scraping_active': _scraping_active,
        'autopilot_active': _autopilot_active,
    })


@app.route('/api/jobs/search')
def api_jobs_search():
    """Search jobs via AJAX."""
    q = request.args.get('q', '')
    source = request.args.get('source', '')
    min_score = request.args.get('min_score', 0, type=float)
    limit = request.args.get('limit', 20, type=int)

    query = Job.query.filter_by(status='new')
    if q:
        query = query.filter(
            (Job.title.ilike(f'%{q}%')) | (Job.company.ilike(f'%{q}%'))
        )
    if source:
        query = query.filter_by(source=source)
    if min_score > 0:
        query = query.filter(Job.match_score >= min_score)

    jobs = query.order_by(Job.match_score.desc()).limit(limit).all()
    return jsonify([j.to_dict() for j in jobs])


@app.route('/api/generate-cover-letter', methods=['POST'])
def api_generate_cover_letter():
    """Generate a cover letter for a job."""
    data = request.json or {}
    job_id = data.get('job_id')

    if job_id:
        job = Job.query.get(job_id)
        if not job:
            return jsonify({'success': False, 'error': 'Job not found'}), 404
    else:
        return jsonify({'success': False, 'error': 'job_id required'}), 400

    profile = get_or_create_profile()
    from modules.ai_engine import generate_cover_letter
    cover_letter = generate_cover_letter(
        job.title, job.company, job.description,
        {
            'full_name': profile.full_name or 'Applicant',
            'skills_list': profile.get_skills_list(),
            'experience_years': profile.experience_years,
        }
    )

    return jsonify({'success': True, 'cover_letter': cover_letter})


@app.route('/api/ollama/status')
def api_ollama_status():
    """Check Ollama status."""
    from modules.ai_engine import is_ollama_available, get_available_models
    available = is_ollama_available()
    models = get_available_models() if available else []
    return jsonify({'available': available, 'models': models})


# ============================================================
# WEBSOCKET EVENTS
# ============================================================

@socketio.on('connect')
def on_connect():
    logger.info('Client connected via SocketIO')
    emit('connected', {'message': 'Connected to Optimus'})


@socketio.on('disconnect')
def on_disconnect():
    logger.info('Client disconnected')


# ============================================================
# TEMPLATE FILTERS
# ============================================================

@app.template_filter('timeago')
def timeago_filter(dt):
    if not dt:
        return 'Never'
    now = datetime.utcnow()
    diff = now - dt
    if diff.days > 30:
        return dt.strftime('%b %d, %Y')
    elif diff.days > 0:
        return f"{diff.days}d ago"
    elif diff.seconds > 3600:
        return f"{diff.seconds // 3600}h ago"
    elif diff.seconds > 60:
        return f"{diff.seconds // 60}m ago"
    else:
        return "Just now"


@app.template_filter('score_color')
def score_color_filter(score):
    if score >= 75:
        return 'success'
    elif score >= 50:
        return 'warning'
    else:
        return 'danger'


# ============================================================
# STARTUP
# ============================================================

def init_db():
    """Initialize database and create default profile."""
    with app.app_context():
        db.create_all()
        if not UserProfile.query.first():
            profile = UserProfile(
                full_name='',
                email='',
                job_titles='Software Engineer,Developer',
                skills='Python,JavaScript',
                desired_location='Remote',
                daily_apply_limit=10,
            )
            db.session.add(profile)
            db.session.commit()
            logger.info("Default profile created")


if __name__ == '__main__':
    init_db()
    logger.info("="*50)
    logger.info("  OPTIMUS - AI Job Application Autopilot")
    logger.info("  Open: http://localhost:5000")
    logger.info("="*50)
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)
