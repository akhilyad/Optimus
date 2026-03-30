"""
AI Engine - uses Ollama (free local LLM) for intelligent features.
Falls back to template-based generation if Ollama is unavailable.
No API keys or paid services needed.
"""
import requests
import logging
import json
import re

logger = logging.getLogger(__name__)

OLLAMA_BASE_URL = 'http://localhost:11434'


def is_ollama_available():
    """Check if Ollama is running locally."""
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2)
        return resp.status_code == 200
    except Exception:
        return False


def get_available_models():
    """Get list of available Ollama models."""
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            return [m['name'] for m in data.get('models', [])]
    except Exception:
        pass
    return []


def get_best_model():
    """Get best available Ollama model."""
    models = get_available_models()
    if not models:
        return None

    # Prefer these models in order
    preferred = ['llama3.2', 'llama3.1', 'llama3', 'llama2', 'mistral', 'gemma2', 'qwen2.5']
    for pref in preferred:
        for model in models:
            if pref in model.lower():
                return model

    return models[0] if models else None


def ollama_generate(prompt, model=None, max_tokens=500):
    """Generate text using Ollama."""
    if model is None:
        model = get_best_model()
    if model is None:
        return None

    try:
        payload = {
            'model': model,
            'prompt': prompt,
            'stream': False,
            'options': {
                'num_predict': max_tokens,
                'temperature': 0.7,
            }
        }
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json=payload,
            timeout=60
        )
        if resp.status_code == 200:
            return resp.json().get('response', '')
    except Exception as e:
        logger.error(f"Ollama generate error: {e}")

    return None


def generate_cover_letter(job_title, company, job_description, user_profile, resume_text=''):
    """
    Generate a personalized cover letter.
    Uses Ollama if available, otherwise uses smart templates.
    """
    user_name = user_profile.get('full_name', 'Applicant')
    user_skills = ', '.join(user_profile.get('skills_list', [])[:8])
    user_exp = user_profile.get('experience_years', 0)

    # Try Ollama first
    if is_ollama_available():
        prompt = f"""Write a professional, concise cover letter for this job application.

Job: {job_title} at {company}
Job Description (excerpt): {job_description[:600]}

Applicant: {user_name}
Skills: {user_skills}
Experience: {user_exp} years

Write a 3-paragraph cover letter that:
1. Opens with enthusiasm and mentions the specific role
2. Highlights 2-3 relevant skills/experiences
3. Closes with a call to action

Keep it under 300 words. Be specific and professional."""

        result = ollama_generate(prompt, max_tokens=400)
        if result and len(result) > 100:
            return result.strip()

    # Template-based fallback
    return generate_cover_letter_template(job_title, company, user_name, user_skills, user_exp, job_description)


def generate_cover_letter_template(job_title, company, name, skills, exp_years, job_desc=''):
    """Template-based cover letter generation."""
    # Extract key requirements from job description
    key_reqs = []
    if job_desc:
        tech_terms = re.findall(r'\b[A-Z][a-zA-Z+#.]+(?:\s+[A-Z][a-zA-Z+#.]+)?\b', job_desc)
        key_reqs = list(dict.fromkeys(tech_terms[:3]))

    skills_list = skills.split(', ')[:3] if skills else ['relevant technologies']
    primary_skill = skills_list[0] if skills_list else 'software development'
    highlighted_skills = ' and '.join(skills_list[:2])

    exp_text = f"{exp_years}+ years of" if exp_years > 0 else "extensive"

    cover = f"""Dear Hiring Manager,

I am writing to express my strong interest in the {job_title} position at {company}. With {exp_text} experience in {primary_skill} and a proven track record of delivering high-quality solutions, I am confident I would be a valuable addition to your team.

Throughout my career, I have developed strong expertise in {highlighted_skills}. I have consistently applied these skills to solve complex problems and drive meaningful results. {"I am particularly drawn to this role because of the opportunity to work with " + ", ".join(key_reqs[:2]) + "." if key_reqs else "I am excited by the challenges this role presents and the opportunity to make a meaningful impact."}

I am enthusiastic about the opportunity to bring my technical skills and passion for innovation to {company}. I would welcome the chance to discuss how my background aligns with your team's needs. Thank you for your time and consideration.

Best regards,
{name}"""

    return cover


def calculate_match_score(job_data, user_profile):
    """
    Calculate how well a job matches the user's profile.
    Returns dict with score (0-100) and reasoning.
    """
    score = 0
    reasons = []

    title = job_data.get('title', '').lower()
    description = (job_data.get('description', '') + ' ' + job_data.get('requirements', '')).lower()
    tags = job_data.get('tags', '').lower()
    combined = f"{title} {description} {tags}"

    # Title match (30 pts)
    desired_titles = user_profile.get('job_titles_list', [])
    if desired_titles:
        best_title_score = 0
        for desired in desired_titles:
            dl = desired.lower()
            if dl in title:
                best_title_score = 30
                reasons.append(f"Title match: {desired}")
                break
            words = dl.split()
            matched = sum(1 for w in words if w in title)
            partial = (matched / len(words)) * 25
            if partial > best_title_score:
                best_title_score = partial
                if partial > 10:
                    reasons.append(f"Partial title match: {desired}")
        score += best_title_score

    # Skills match (40 pts)
    user_skills = user_profile.get('skills_list', [])
    if user_skills:
        matched_skills = [s for s in user_skills if s.lower() in combined]
        skill_score = min(40, (len(matched_skills) / max(len(user_skills), 1)) * 40)
        score += skill_score
        if matched_skills:
            reasons.append(f"Skills match: {', '.join(matched_skills[:4])}")

    # Remote preference (10 pts)
    if job_data.get('remote') or 'remote' in job_data.get('location', '').lower():
        score += 10
        reasons.append("Remote work available")

    # Content quality (20 pts)
    if len(description) > 200:
        score += 20

    # Blacklist check
    blacklist_companies = user_profile.get('blacklist_companies', [])
    company = job_data.get('company', '').lower()
    if any(bl in company for bl in blacklist_companies):
        score = 0
        reasons = ['Company is blacklisted']

    blacklist_keywords = user_profile.get('blacklist_keywords', [])
    if any(bl in combined for bl in blacklist_keywords):
        score = max(0, score - 20)
        reasons.append('Contains blacklisted keyword')

    return {
        'score': round(min(100, max(0, score)), 1),
        'reasons': reasons,
    }


def suggest_resume_improvements(resume_text, job_description):
    """Suggest resume improvements for a specific job."""
    if not is_ollama_available():
        return generate_resume_tips_template(resume_text, job_description)

    prompt = f"""Analyze this resume excerpt against the job description and provide 3 specific, actionable improvement suggestions.

Job Description: {job_description[:400]}

Resume (excerpt): {resume_text[:400]}

Provide exactly 3 bullet points with specific improvements. Be concise."""

    result = ollama_generate(prompt, max_tokens=300)
    if result:
        return result.strip()

    return generate_resume_tips_template(resume_text, job_description)


def generate_resume_tips_template(resume_text, job_description):
    """Template-based resume improvement tips."""
    return """• Quantify your achievements with specific metrics (e.g., "increased performance by 40%")
• Add keywords from the job description to improve ATS matching
• Highlight relevant projects that demonstrate the required technical skills"""


def answer_application_question(question, user_profile, resume_text='', job_context=''):
    """Answer common job application questions using AI."""
    if not is_ollama_available():
        return generate_default_answer(question, user_profile)

    name = user_profile.get('full_name', 'the applicant')
    skills = ', '.join(user_profile.get('skills_list', [])[:5])
    exp = user_profile.get('experience_years', 0)

    prompt = f"""Answer this job application question for {name}.

Question: {question}
Candidate background: {exp} years experience, skills: {skills}
Job context: {job_context[:200]}

Write a professional, concise answer (2-3 sentences max). First person."""

    result = ollama_generate(prompt, max_tokens=150)
    if result:
        return result.strip()

    return generate_default_answer(question, user_profile)


def generate_default_answer(question, user_profile):
    """Generate a default answer for common application questions."""
    q_lower = question.lower()
    name = user_profile.get('full_name', 'I')
    exp = user_profile.get('experience_years', 0)
    skills = user_profile.get('skills_list', [])

    if 'experience' in q_lower or 'background' in q_lower:
        return f"I have {exp}+ years of experience in {', '.join(skills[:3]) if skills else 'software development'}, building scalable solutions and collaborating with cross-functional teams."

    if 'salary' in q_lower or 'compensation' in q_lower:
        return "I am open to discussing compensation based on the full scope of the role and benefits package."

    if 'why' in q_lower and 'company' in q_lower:
        return "I am drawn to this company because of its innovative approach and strong company culture, and I am excited about the opportunity to contribute to your team's success."

    if 'availability' in q_lower or 'start' in q_lower:
        return "I am available to start within 2-4 weeks of receiving an offer, pending standard notice period requirements."

    if 'weakness' in q_lower:
        return "I sometimes take on too much responsibility to ensure quality outcomes. I've been working on better delegating and trusting my team members."

    return "I am highly motivated, detail-oriented, and committed to delivering high-quality work. I thrive in collaborative environments and am always eager to learn and grow."
