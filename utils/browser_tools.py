from __future__ import annotations

from typing import Any, Dict
from urllib.parse import quote_plus


def browser_assisted_workflow_action(agent_config: Dict[str, Any]) -> Dict[str, Any]:
    task_spec = agent_config.get("task_spec", {})
    provided_inputs = task_spec.get("provided_inputs", {})
    specialization_tags = task_spec.get("specialization_tags", [])
    input_text = provided_inputs.get("input_text") or agent_config.get("goal", "")

    if "movie_booking" in specialization_tags or "cinema" in specialization_tags:
        query_text = " ".join(
            part for part in [
                provided_inputs.get("movie_name", ""),
                provided_inputs.get("city", ""),
                provided_inputs.get("show_date", ""),
                provided_inputs.get("show_time", ""),
            ]
            if part
        ) or input_text
        target_site = "movie_ticket_booking"
        start_url = "https://in.bookmyshow.com/"
    elif any(tag in specialization_tags for tag in ["booking", "ticketing", "transportation"]):
        query_text = " ".join(
            part for part in [
                provided_inputs.get("origin", ""),
                provided_inputs.get("destination", ""),
                provided_inputs.get("travel_date", ""),
            ]
            if part
        ) or input_text
        target_site = "travel_ticket_booking"
        start_url = f"https://www.google.com/search?q={quote_plus(query_text + ' ticket booking')}"
    else:
        query_text = input_text
        target_site = "general_browser_workflow"
        start_url = f"https://www.google.com/search?q={quote_plus(query_text)}"

    if not agent_config.get("real_execution"):
        return {
            "tool": "browser_assisted_workflow_action",
            "status": "dry_run",
            "provider": "playwright",
            "target_site": target_site,
            "start_url": start_url,
            "query": query_text,
            "note": "Browser-assisted workflow is prepared. Turn on real execution to open the browser and continue the task with user approval.",
        }

    try:
        from playwright.sync_api import sync_playwright
    except Exception as error:
        return {
            "tool": "browser_assisted_workflow_action",
            "status": "browser_setup_required",
            "provider": "playwright",
            "target_site": target_site,
            "start_url": start_url,
            "note": "Playwright is not installed or not available. Install Playwright and browser binaries before real browser automation.",
            "error": str(error),
        }

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(start_url, wait_until="domcontentloaded")
        page.wait_for_timeout(2500)
        screenshot_name = f"data/{target_site}_preview.png"
        page.screenshot(path=screenshot_name, full_page=True)
        current_url = page.url
        browser.close()

    return {
        "tool": "browser_assisted_workflow_action",
        "status": "browser_opened",
        "provider": "playwright",
        "target_site": target_site,
        "start_url": current_url,
        "query": query_text,
        "note": "The browser was opened for a guided workflow. Final submission or payment should still be confirmed by the user.",
    }


def browser_apply_linkedin_action(agent_config: Dict[str, Any]) -> Dict[str, Any]:
    provided_inputs = agent_config.get("task_spec", {}).get("provided_inputs", {})
    linkedin_email = provided_inputs.get("linkedin_email", "")
    linkedin_password = provided_inputs.get("linkedin_password", "")
    target_keywords = provided_inputs.get("target_keywords", "")
    location = provided_inputs.get("location", "")
    profile_summary = provided_inputs.get("profile_summary", "")
    resume_file_path = provided_inputs.get("resume_file_path") or provided_inputs.get("file_path", "")

    if not all([linkedin_email, linkedin_password, target_keywords]):
        return {
            "tool": "browser_apply_linkedin_action",
            "status": "error",
            "error": "Missing LinkedIn credentials or target keywords",
        }

    query = quote_plus(target_keywords)
    location_query = quote_plus(location) if location else ""
    jobs_url = f"https://www.linkedin.com/jobs/search/?keywords={query}"
    if location_query:
        jobs_url += f"&location={location_query}"

    if not agent_config.get("real_execution"):
        return {
            "tool": "browser_apply_linkedin_action",
            "status": "dry_run",
            "provider": "playwright",
            "target_site": "linkedin",
            "jobs_url": jobs_url,
            "linkedin_email": linkedin_email,
            "target_keywords": target_keywords,
            "location": location,
            "resume_file_path": resume_file_path,
            "profile_summary": profile_summary,
            "note": "Browser automation is prepared. Turn on real execution to open the browser and run the LinkedIn search flow.",
        }

    try:
        from playwright.sync_api import sync_playwright
    except Exception as error:
        return {
            "tool": "browser_apply_linkedin_action",
            "status": "browser_setup_required",
            "provider": "playwright",
            "target_site": "linkedin",
            "jobs_url": jobs_url,
            "note": "Playwright is not installed or not available. Install Playwright and browser binaries before real browser automation.",
            "error": str(error),
        }

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")
        page.fill('input[name="session_key"]', linkedin_email)
        page.fill('input[name="session_password"]', linkedin_password)
        page.click('button[type="submit"]')
        page.wait_for_timeout(3000)
        page.goto(jobs_url, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        page.screenshot(path="data/linkedin_jobs_preview.png", full_page=True)
        current_url = page.url
        browser.close()

    return {
        "tool": "browser_apply_linkedin_action",
        "status": "browser_opened",
        "provider": "playwright",
        "target_site": "linkedin",
        "jobs_url": current_url,
        "linkedin_email": linkedin_email,
        "target_keywords": target_keywords,
        "location": location,
        "resume_file_path": resume_file_path,
        "note": "LinkedIn browser automation opened and searched jobs. Final application submission is intentionally not automated yet.",
    }
