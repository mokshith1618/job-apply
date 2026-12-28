"""Workday: Candidate Experience Site (CXS) JSON API, then the page's JSON-LD.

GET https://{host}/wday/cxs/{tenant}/{site}/job/{path}
Returns jobPostingInfo with title, jobDescription, startDate, etc.
The company name is not in the API; it comes from companies.yaml or is asked.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from .common import JobDetails, clean, get_json, html_text, parse_date

# Optional locale prefix (en-US, fr-FR, …), then /{site}/job/{rest…}
_PATH_RE = re.compile(r"^(?:/[a-zA-Z]{2}(?:-[a-zA-Z]{2})?)?/([^/]+)(/job/.+)")


def parse_url(url: str) -> tuple[str | None, str | None, str | None]:
    """(tenant, site, job_path) from a Workday career-site URL.

    tenant:   hostname prefix, e.g. 'hpe' from hpe.wd5.myworkdayjobs.com
    site:     career site name, e.g. 'jobsathpe'
    job_path: '/job/…' portion of the path
    """
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if not host.endswith(".myworkdayjobs.com"):
        return None, None, None
    tenant = host.split(".")[0]
    m = _PATH_RE.match(parts.path)
    if not m:
        return None, None, None
    return tenant, m.group(1), m.group(2)


def api_url(host: str, tenant: str, site: str, job_path: str) -> str:
    """Build the CXS API URL for a specific job posting."""
    return f"https://{host}/wday/cxs/{tenant}/{site}{job_path}"


def parse_api(data: dict) -> JobDetails:
    """Parse the CXS /job/… JSON response."""
    info = data.get("jobPostingInfo") or {}
    return JobDetails(
        position=clean(info.get("title")),
        posted_date=parse_date(info.get("startDate")),
        description=html_text(info.get("jobDescription")),
        posted_raw=clean(info.get("startDate") or info.get("postedOn")),
    )


def title_from_url(url: str) -> str | None:
    """Derive a position guess from the Workday URL slug.

    E.g. '.../careers/job/ssc-7next-irving/platform-engineer_r26_6523' -> 'Platform Engineer'
    '.../jobsathpe/job/Spring-Texas/AI-Automation-Engineer-Graduate_1213068-1' -> 'AI Automation Engineer Graduate'
    """
    _, _, job_path = parse_url(url)
    if not job_path:
        return None
    slug = job_path.rstrip("/").split("/")[-1].split("?")[0]
    title_part = slug.split("_")[0]
    words = title_part.replace("-", " ").replace("_", " ").split()
    if not words:
        return None
    formatted = []
    for w in words:
        if w.isupper() and len(w) <= 4:
            formatted.append(w)
        else:
            formatted.append(w.capitalize())
    return " ".join(formatted) or None


def fetch_details(url: str) -> JobDetails:
    tenant, site, job_path = parse_url(url)
    slug_title = title_from_url(url)
    if not (tenant and site and job_path):
        return JobDetails(position_guess=slug_title)
    host = urlsplit(url).hostname
    cxs = api_url(host, tenant, site, job_path)
    details = parse_api(get_json(cxs, headers={"Accept": "application/json"}))
    if not (details.position or details.position_guess):
        details.position_guess = slug_title
    return details
