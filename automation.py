
from playwright.async_api import async_playwright
from dotenv import load_dotenv
import os
import re

load_dotenv()


async def track_placement_jobs():

    extracted_jobs = []

    email = os.getenv("PLACEMENT_SCANNER_EMAIL")
    password = os.getenv("PLACEMENT_SCANNER_PASSWORD")

    if not email or not password:
        raise ValueError("Scanner email or password is missing from .env")

    async with async_playwright() as p:

        browser = await p.chromium.launch(headless=True)

        try:
            page = await browser.new_page()

            print("Opening PlacementHub login page...")

            
            await page.goto(
                "http://127.0.0.1:8000/login",
                wait_until="domcontentloaded"
            )

            await page.get_by_placeholder(
                "Enter your registered email"
            ).fill(email)

            await page.get_by_placeholder(
                "Enter your password"
            ).fill(password)

            await page.get_by_role(
                "button",
                name="Login to Dashboard"
            ).click()

            # Wait for login and verify the redirect
            await page.wait_for_timeout(2000)

            if "/student/dashboard" not in page.url:
                error_message = await page.locator("body").inner_text()
                raise RuntimeError(
                    f"Student login failed. Current URL: {page.url}. "
                    f"Message: {error_message[:300]}"
                )

            print("Student login successful!")
            print("Current URL:", page.url)


            jobs = page.locator(".placement-job-card")

            total_jobs = await jobs.count()

            print("Jobs found:", total_jobs)

            for i in range(total_jobs):

                job = jobs.nth(i)

                eligibility_text = await job.locator(
                    ".eligibility"
                ).inner_text()

                cgpa_value = await job.get_attribute("data-cgpa")

                required_cgpa = (
                    float(cgpa_value)
                    if cgpa_value and cgpa_value != "Not specified"
                    else None
                )

                backlogs_value = await job.get_attribute("data-backlogs")

                max_active_backlogs = (
                    int(backlogs_value)
                    if backlogs_value and backlogs_value != "Not specified"
                    else None
                )

                job_data = {
                    "company": (await job.locator(".company").inner_text()).strip(),
                    "role": (await job.locator(".role").inner_text()).strip(),
                    "package": (await job.locator(".package").inner_text()).strip(),
                    "location": (await job.locator(".location").inner_text()).strip(),
                    "skills": (await job.locator(".skills").inner_text()).strip(),
                    "eligibility": eligibility_text.strip(),
                    "required_cgpa": required_cgpa,
                    "max_active_backlogs": max_active_backlogs
                }

                extracted_jobs.append(job_data)

            print("Successfully extracted jobs:", len(extracted_jobs))

            for job_data in extracted_jobs:
                print(
                    job_data["company"],
                    "| CGPA:", job_data["required_cgpa"],
                    "| Max Backlogs:", job_data["max_active_backlogs"]
                )

            return extracted_jobs

        finally:
            await browser.close()
