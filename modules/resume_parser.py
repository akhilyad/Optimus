"""
Resume parser module - extracts structured information from PDF/DOCX resumes.
No external API needed.
"""
import re
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Common tech skills for extraction
TECH_SKILLS = [
    'python', 'javascript', 'typescript', 'java', 'c++', 'c#', 'ruby', 'go', 'rust',
    'react', 'vue', 'angular', 'node.js', 'django', 'flask', 'fastapi', 'spring',
    'sql', 'postgresql', 'mysql', 'mongodb', 'redis', 'elasticsearch',
    'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform', 'ansible',
    'git', 'linux', 'bash', 'rest api', 'graphql', 'microservices',
    'machine learning', 'deep learning', 'tensorflow', 'pytorch', 'scikit-learn',
    'pandas', 'numpy', 'spark', 'hadoop', 'tableau', 'power bi',
    'html', 'css', 'sass', 'webpack', 'vite', 'next.js', 'nuxt',
    'php', 'laravel', 'wordpress', 'shopify',
    'ios', 'android', 'swift', 'kotlin', 'flutter', 'react native',
    'jenkins', 'ci/cd', 'github actions', 'devops', 'agile', 'scrum',
    'figma', 'photoshop', 'illustrator',
    'excel', 'data analysis', 'data science', 'nlp', 'computer vision',
]


def extract_text_from_pdf(file_path):
    """Extract text from PDF using pdfminer."""
    try:
        from pdfminer.high_level import extract_text
        text = extract_text(str(file_path))
        return text or ''
    except ImportError:
        logger.error("pdfminer.six not installed")
        return ''
    except Exception as e:
        logger.error(f"PDF extraction error: {e}")
        return ''


def extract_text_from_docx(file_path):
    """Extract text from DOCX using python-docx."""
    try:
        from docx import Document
        doc = Document(str(file_path))
        paragraphs = [para.text for para in doc.paragraphs]
        # Also extract from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    paragraphs.append(cell.text)
        return '\n'.join(paragraphs)
    except ImportError:
        logger.error("python-docx not installed")
        return ''
    except Exception as e:
        logger.error(f"DOCX extraction error: {e}")
        return ''


def extract_text(file_path):
    """Extract text from resume file (PDF or DOCX)."""
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext == '.pdf':
        return extract_text_from_pdf(path)
    elif ext in ['.docx', '.doc']:
        return extract_text_from_docx(path)
    else:
        logger.error(f"Unsupported file format: {ext}")
        return ''


def extract_email(text):
    """Extract email address from text."""
    pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    matches = re.findall(pattern, text)
    return matches[0] if matches else ''


def extract_phone(text):
    """Extract phone number from text."""
    patterns = [
        r'\+?1?\s*\(?([0-9]{3})\)?[\s.-]?([0-9]{3})[\s.-]?([0-9]{4})',
        r'\+?([0-9]{1,3})[\s.-]?([0-9]{3,4})[\s.-]?([0-9]{3,4})[\s.-]?([0-9]{3,4})',
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(0).strip()
    return ''


def extract_skills(text):
    """Extract technical skills from resume text."""
    text_lower = text.lower()
    found_skills = []
    for skill in TECH_SKILLS:
        # Word boundary check
        pattern = r'\b' + re.escape(skill) + r'\b'
        if re.search(pattern, text_lower):
            found_skills.append(skill.title() if not any(c.isupper() for c in skill) else skill)

    # Also try to find skills from skills section
    skills_section_match = re.search(
        r'(?:skills|technologies|tech stack|proficient in)[:\s]+(.*?)(?:\n\n|\Z)',
        text, re.IGNORECASE | re.DOTALL
    )
    if skills_section_match:
        skills_text = skills_section_match.group(1)
        # Extract comma or newline separated items
        items = re.split(r'[,\n|•]', skills_text)
        for item in items[:30]:
            item = item.strip().strip('•').strip('-').strip()
            if 2 < len(item) < 50 and item not in found_skills:
                found_skills.append(item)

    return list(dict.fromkeys(found_skills))  # deduplicate preserving order


def extract_experience_years(text):
    """Estimate years of experience from text."""
    # Look for explicit mentions
    patterns = [
        r'(\d+)\+?\s*years?\s*(?:of\s*)?(?:experience|exp)',
        r'(\d+)\+?\s*yrs?\s*(?:of\s*)?(?:experience|exp)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return int(match.group(1))

    # Count work experience entries by year ranges
    year_ranges = re.findall(r'20[0-1][0-9]\s*[-–]\s*(?:20[0-2][0-9]|present|current)', text, re.IGNORECASE)
    if year_ranges:
        return max(1, len(year_ranges))

    return 0


def extract_education(text):
    """Extract education information."""
    edu_keywords = ['bachelor', 'master', 'phd', 'doctorate', 'b.s.', 'm.s.', 'b.e.', 'm.e.',
                    'b.tech', 'm.tech', 'b.sc', 'm.sc', 'university', 'college', 'institute',
                    'degree', 'diploma']
    lines = text.split('\n')
    edu_lines = []

    edu_section = False
    for line in lines:
        line_lower = line.lower()
        if 'education' in line_lower or 'academic' in line_lower:
            edu_section = True
        elif edu_section and any(kw in line_lower for kw in ['experience', 'skills', 'projects', 'work']):
            edu_section = False

        if edu_section or any(kw in line_lower for kw in edu_keywords):
            stripped = line.strip()
            if stripped and len(stripped) > 5:
                edu_lines.append(stripped)

    return '\n'.join(edu_lines[:10])


def parse_resume(file_path):
    """
    Parse resume and return structured data.
    Returns dict with: text, email, phone, skills, experience_years, education
    """
    text = extract_text(file_path)
    if not text:
        return {
            'text': '',
            'email': '',
            'phone': '',
            'skills': [],
            'experience_years': 0,
            'education': '',
            'error': 'Could not extract text from resume',
        }

    result = {
        'text': text,
        'email': extract_email(text),
        'phone': extract_phone(text),
        'skills': extract_skills(text),
        'experience_years': extract_experience_years(text),
        'education': extract_education(text),
        'error': None,
    }

    logger.info(f"Parsed resume: {len(result['skills'])} skills, {result['experience_years']} years exp")
    return result
