"""One module per applicant tracking system. Milestone 1: detect the system and read job details."""
from __future__ import annotations

from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from . import (
    adp,
    amazon,
    ashby,
    generic,
    greenhouse,
    icims,
    lever,
    oracle,
    rippling,
    smartrecruiters,
    successfactors,
    ukg,
    workable,
    workday,
)
from .common import JobDetails

FETCHERS = {
    "greenhouse": greenhouse.fetch_details,
    "ashby": ashby.fetch_details,
    "lever": lever.fetch_details,
    "workday": workday.fetch_details,
    "icims": icims.fetch_details,
    "oracle": oracle.fetch_details,
    "rippling": rippling.fetch_details,
    "smartrecruiters": smartrecruiters.fetch_details,
    "ukg": ukg.fetch_details,
    "adp": adp.fetch_details,
    "amazon": amazon.fetch_details,
    "workable": workable.fetch_details,
    "successfactors": successfactors.fetch_details,
    "other": generic.fetch_details,
}


def detect_system(url: str) -> str:
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    if host in ("job-boards.greenhouse.io", "boards.greenhouse.io") or "gh_jid" in parse_qs(parts.query):
        return "greenhouse"
    if host == "jobs.ashbyhq.com":
        return "ashby"
    if host == "jobs.lever.co":
        return "lever"
    if host == "ats.rippling.com":
        return "rippling"
    if host.endswith(".myworkdayjobs.com"):
        return "workday"
    if host.endswith(".icims.com"):
        return "icims"
    if host.endswith(".oraclecloud.com") and "/candidateexperience/" in parts.path.lower():
        return "oracle"
    if host in ("jobs.smartrecruiters.com", "careers.smartrecruiters.com"):
        return "smartrecruiters"
    if ukg.parse_url(url)[0]:
        return "ukg"
    if adp.parse_url(url)[0]:
        return "adp"
    if amazon.parse_url(url):
        return "amazon"
    if workable.parse_url(url)[0]:
        return "workable"
    if successfactors.is_job_link(url):
        return "successfactors"
    return "other"


def fetch_details(url: str, render=None) -> JobDetails:
    """Board API first, then the page's JSON-LD, then (with `render`) the page as Chrome shows it.

    `render(url, ready=...)` returns the rendered page and frame HTML (see browser.render_page).
    Network errors are printed and swallowed: whatever is missing gets asked in the terminal.
    """
    system = detect_system(url)
    details = JobDetails()
    rate_limited = False
    try:
        details = FETCHERS[system](url)
    except Exception as exc:  # noqa: BLE001 - any failure just means "ask me"
        rate_limited = isinstance(exc, HTTPError) and exc.code == 429
        if not (rate_limited and render is not None):
            print(f"  Could not read {'job page' if system == 'other' else system + ' API'}: {exc}")
    if not rate_limited and not (details.complete() and details.description) and system != "other":
        try:
            details = details.merge(generic.fetch_details(url))
        except Exception as exc:  # noqa: BLE001
            print(f"  Could not read job page: {exc}")
    if not (details.complete() and details.description) and render is not None:
        print("  Loading the page in Chrome to read the rest...")
        try:
            pages = render(url, ready=lambda pages: details.merge(generic.parse_pages(pages)).complete())
            rendered = generic.parse_pages(pages)
            details = details.merge(rendered)
            # The rendered page's tags beat the plain download's (often an empty app shell).
            details.company_guess = rendered.company_guess or details.company_guess
            details.position_guess = rendered.position_guess or details.position_guess
            if pages and generic.is_challenge(pages[0]):
                # Never worked around: I open the link myself and type what's missing.
                print("  Careers site showed a security check. Open the link in your own browser"
                      " and type the details below.")
        except Exception as exc:  # noqa: BLE001
            print(f"  Could not load the page in Chrome: {exc}")
    if system == "workday" and not (details.position or details.position_guess):
        details.position_guess = workday.title_from_url(url)
    return details
