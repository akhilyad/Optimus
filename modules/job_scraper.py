"""
Job scraper module - aggregates jobs from multiple free sources.
No API keys required.
"""
import requests
import feedparser
import hashlib
import logging
from datetime import datetime
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
}


def make_external_id(source, identifier):
    return hashlib.md5(f"{source}:{identifier}".encode()).hexdigest()


def scrape_remoteok(keywords=None, limit=30):
    """Scrape RemoteOK - free public API, no auth needed."""
    jobs = []
    try:
        url = 'https://remoteok.com/api'
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        # First item is a legal notice, skip it
        for item in data[1:limit+1]:
            if not isinstance(item, dict):
                continue

            title = item.get('position', '')
            company = item.get('company', '')
            if not title or not company:
                continue

            # Filter by keywords if provided
            if keywords:
                combined = (title + ' ' + ' '.join(item.get('tags', []))).lower()
                if not any(kw.lower() in combined for kw in keywords):
                    continue

            job = {
                'external_id': make_external_id('remoteok', item.get('id', '')),
                'title': title,
                'company': company,
                'location': 'Remote',
                'remote': True,
                'job_type': 'full-time',
                'salary': f"${item.get('salary_min', '')}-${item.get('salary_max', '')}" if item.get('salary_min') else '',
                'description': BeautifulSoup(item.get('description', ''), 'html.parser').get_text()[:2000],
                'requirements': '',
                'apply_url': item.get('url', ''),
                'source': 'remoteok',
                'company_logo': item.get('company_logo', ''),
                'tags': ','.join(item.get('tags', [])),
                'posted_at': datetime.fromtimestamp(int(item.get('epoch', 0))) if item.get('epoch') else None,
            }
            jobs.append(job)

    except Exception as e:
        logger.error(f"RemoteOK scrape error: {e}")

    return jobs


def scrape_arbeitnow(keywords=None, limit=30):
    """Scrape Arbeitnow - free public API, no auth needed."""
    jobs = []
    try:
        url = 'https://www.arbeitnow.com/api/job-board-api'
        params = {}
        if keywords:
            params['search'] = ' '.join(keywords[:3])

        resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        for item in data.get('data', [])[:limit]:
            if not item.get('title') or not item.get('company_name'):
                continue

            desc_html = item.get('description', '')
            desc_text = BeautifulSoup(desc_html, 'html.parser').get_text()[:2000]

            job = {
                'external_id': make_external_id('arbeitnow', item.get('slug', '')),
                'title': item.get('title', ''),
                'company': item.get('company_name', ''),
                'location': item.get('location', 'Remote'),
                'remote': item.get('remote', False),
                'job_type': 'full-time',
                'salary': '',
                'description': desc_text,
                'requirements': '',
                'apply_url': item.get('url', ''),
                'source': 'arbeitnow',
                'company_logo': item.get('company_logo', ''),
                'tags': ','.join(item.get('tags', [])),
                'posted_at': (datetime.fromisoformat(str(item['created_at']).replace('Z', '+00:00')).replace(tzinfo=None)
                             if item.get('created_at') and isinstance(item['created_at'], str) else
                             datetime.fromtimestamp(int(item['created_at'])) if item.get('created_at') else None),
            }
            jobs.append(job)

    except Exception as e:
        logger.error(f"Arbeitnow scrape error: {e}")

    return jobs


def scrape_weworkremotely(keywords=None, limit=20):
    """Scrape We Work Remotely via RSS feed - completely free."""
    jobs = []
    feeds = [
        'https://weworkremotely.com/categories/remote-programming-jobs.rss',
        'https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss',
        'https://weworkremotely.com/categories/remote-design-jobs.rss',
        'https://weworkremotely.com/categories/remote-product-jobs.rss',
        'https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss',
    ]
    try:
        for feed_url in feeds:
            feed = feedparser.parse(feed_url)
            for entry in feed.entries[:limit // len(feeds) + 1]:
                title = entry.get('title', '')
                # WWR format: "Company: Job Title"
                if ':' in title:
                    parts = title.split(':', 1)
                    company = parts[0].strip()
                    job_title = parts[1].strip()
                else:
                    company = 'Unknown'
                    job_title = title

                if not job_title or not company:
                    continue

                if keywords:
                    combined = (job_title + ' ' + entry.get('summary', '')).lower()
                    if not any(kw.lower() in combined for kw in keywords):
                        continue

                link = entry.get('link', '')
                desc = BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()[:2000]

                job = {
                    'external_id': make_external_id('weworkremotely', link),
                    'title': job_title,
                    'company': company,
                    'location': 'Remote',
                    'remote': True,
                    'job_type': 'full-time',
                    'salary': '',
                    'description': desc,
                    'requirements': '',
                    'apply_url': link,
                    'source': 'weworkremotely',
                    'company_logo': '',
                    'tags': 'remote',
                    'posted_at': datetime(*entry.published_parsed[:6]) if entry.get('published_parsed') else None,
                }
                jobs.append(job)
                if len(jobs) >= limit:
                    break
            if len(jobs) >= limit:
                break

    except Exception as e:
        logger.error(f"WeWorkRemotely scrape error: {e}")

    return jobs


def scrape_himalayas(keywords=None, limit=20):
    """Scrape Himalayas.app - free job board for remote jobs."""
    jobs = []
    try:
        feed_url = 'https://himalayas.app/jobs/rss'
        feed = feedparser.parse(feed_url)

        for entry in feed.entries[:limit]:
            title = entry.get('title', '')
            link = entry.get('link', '')
            summary = BeautifulSoup(entry.get('summary', ''), 'html.parser').get_text()[:2000]

            # Extract company from title or summary
            company = entry.get('author', 'Unknown')

            if keywords:
                combined = (title + ' ' + summary).lower()
                if not any(kw.lower() in combined for kw in keywords):
                    continue

            job = {
                'external_id': make_external_id('himalayas', link),
                'title': title,
                'company': company,
                'location': 'Remote',
                'remote': True,
                'job_type': 'full-time',
                'salary': '',
                'description': summary,
                'requirements': '',
                'apply_url': link,
                'source': 'himalayas',
                'company_logo': '',
                'tags': 'remote',
                'posted_at': datetime(*entry.published_parsed[:6]) if entry.get('published_parsed') else None,
            }
            jobs.append(job)

    except Exception as e:
        logger.error(f"Himalayas scrape error: {e}")

    return jobs


def scrape_all_sources(keywords=None, sources=None):
    """Scrape all enabled job sources and return aggregated list."""
    if sources is None:
        sources = {'remoteok': True, 'arbeitnow': True, 'weworkremotely': True, 'himalayas': True}

    all_jobs = []

    if sources.get('remoteok'):
        logger.info("Scraping RemoteOK...")
        all_jobs.extend(scrape_remoteok(keywords=keywords, limit=30))

    if sources.get('arbeitnow'):
        logger.info("Scraping Arbeitnow...")
        all_jobs.extend(scrape_arbeitnow(keywords=keywords, limit=30))

    if sources.get('weworkremotely'):
        logger.info("Scraping WeWorkRemotely...")
        all_jobs.extend(scrape_weworkremotely(keywords=keywords, limit=20))

    if sources.get('himalayas'):
        logger.info("Scraping Himalayas...")
        all_jobs.extend(scrape_himalayas(keywords=keywords, limit=20))

    logger.info(f"Total jobs scraped: {len(all_jobs)}")
    return all_jobs


def score_job(job_data, user_profile):
    """Score a job against user profile. Returns 0-100."""
    if not user_profile:
        return 50.0

    score = 0.0
    max_score = 100.0

    title = job_data.get('title', '').lower()
    description = job_data.get('description', '').lower()
    tags = job_data.get('tags', '').lower()
    company = job_data.get('company', '').lower()
    combined = f"{title} {description} {tags}"

    # 1. Job title match (30 points)
    desired_titles = user_profile.get_job_titles_list()
    if desired_titles:
        title_score = 0
        for desired in desired_titles:
            desired_lower = desired.lower()
            if desired_lower in title:
                title_score = 30
                break
            # Partial match
            words = desired_lower.split()
            matched = sum(1 for w in words if w in title)
            title_score = max(title_score, (matched / len(words)) * 25)
        score += title_score

    # 2. Skills match (40 points)
    user_skills = user_profile.get_skills_list()
    if user_skills:
        matched_skills = sum(1 for skill in user_skills if skill.lower() in combined)
        skills_score = min(40, (matched_skills / max(len(user_skills), 1)) * 40)
        score += skills_score

    # 3. Remote preference (10 points)
    if job_data.get('remote') or 'remote' in job_data.get('location', '').lower():
        score += 10

    # 4. Not blacklisted (penalty)
    blacklist_companies = user_profile.get_blacklist_companies()
    if any(bl in company for bl in blacklist_companies):
        score = 0
        return score

    blacklist_keywords = user_profile.get_blacklist_keywords()
    if any(bl in combined for bl in blacklist_keywords):
        score = max(0, score - 20)

    # 5. Base score for having content (20 points)
    if len(description) > 100:
        score += 20

    return min(max(score, 0), max_score)
