
import re


def clean_value(value):
    """Clean extracted text without inventing missing information."""

    if not value:
        return None

    value = re.sub(r"\s+", " ", value).strip()
    value = value.strip(" :-–—\t")

    if not value:
        return None

    return value


def find_labeled_value(text, labels):
    """
    Find a value written either on the same line
    or on the next line after a label.
    """

    for label in labels:

        pattern = (
            rf"(?im)^\s*{label}\s*[:\-–—]?\s*"
            rf"(?:\n\s*)?([^\n]+)"
        )

        match = re.search(pattern, text)

        if match:
            value = clean_value(match.group(1))

            if value:
                return value

    return None


def extract_job_details(text):

    if not text:
        text = ""

    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Company
    company = find_labeled_value(
        text,
        [
            r"Company\s+Name",
            r"Company",
            r"Organization\s+Name",
            r"Employer\s+Name"
        ]
    )

    # Role / designation
    # Do not treat "Job Role Requirements" as a job title.
    role = find_labeled_value(
        text,
        [
            r"Position\s+Offered",
            r"Job\s+Title",
            r"Designation",
            r"Position",
            r"Job\s+Role(?!\s+Requirements)",
            r"Role"
        ]
    )

    # Package / salary
    package = find_labeled_value(
        text,
        [
            r"Salary\s+Package",
            r"Annual\s+Package",
            r"CTC",
            r"Package",
            r"Salary"
        ]
    )

    # Location
    location = find_labeled_value(
        text,
        [
            r"Job\s+Location",
            r"Location",
            r"Work\s+Location"
        ]
    )

    # Skills / technologies
    skills = find_labeled_value(
        text,
        [
            r"Required\s+Skills",
            r"Technical\s+Skills",
            r"Technology\s+Discipline",
            r"Technologies\s+Required",
            r"Skills\s+Required"
        ]
    )

    # Minimum CGPA
    cgpa = None

    cgpa_match = re.search(
        r"(?i)(?:Minimum|Current|Required)?\s*CGPA"
        r"\s*[:\-–]?\s*(\d+(?:\.\d+)?)",
        text
    )

    if cgpa_match:
        cgpa = float(cgpa_match.group(1))

    # Backlog requirement
    max_backlogs = None

    backlog_match = re.search(
        r"(?i)(?:Maximum\s+)?(?:Active\s+)?Backlogs?"
        r"\s*[:\-–]?\s*(\d+)",
        text
    )

    if backlog_match:
        max_backlogs = int(backlog_match.group(1))

    elif re.search(
        r"(?i)(?:no\s+backlogs?|without\s+backlogs?|"
        r"zero\s+backlogs?|backlog\s+free)",
        text
    ):
        max_backlogs = 0

    # Handle explicit percentage eligibility separately.
    percentage = None

    percentage_match = re.search(
        r"(?i)(?:minimum\s+)?(?:aggregate\s+)?"
        r"(\d+(?:\.\d+)?)\s*%",
        text
    )

    if percentage_match:
        percentage = float(percentage_match.group(1))

    job = {
        "company": company,
        "role": role,
        "package": package,
        "location": location,
        "skills": skills,
        "required_cgpa": cgpa,
        "max_active_backlogs": max_backlogs,
        "eligibility_percentage": percentage
    }

    return job


def validate_job_details(job):

    errors = []

    # Validate only values that were actually extracted.
    # Missing fields can be completed by the admin in preview.

    cgpa = job.get("required_cgpa")

    if cgpa is not None and not 0 <= cgpa <= 10:
        errors.append("CGPA must be between 0 and 10")

    backlogs = job.get("max_active_backlogs")

    if backlogs is not None and backlogs < 0:
        errors.append("Active backlogs cannot be negative")

    percentage = job.get("eligibility_percentage")

    if percentage is not None and not 0 <= percentage <= 100:
        errors.append("Eligibility percentage must be between 0 and 100")

    return errors


if __name__ == "__main__":

    sample_text = """
    Company Details
    Company Name
    BluePeak Software Labs

    Position Offered
    Python Backend Developer

    Annual Package
    6 LPA

    Job Location
    Ahmedabad, Gujarat

    Minimum CGPA: 7.0
    Active Backlogs: 0

    Required Skills
    Python, FastAPI, SQL, REST APIs, Git
    """

    job = extract_job_details(sample_text)

    print("EXTRACTED JOB DETAILS:")
    print(job)

    print("\nVALIDATION ERRORS:")
    print(validate_job_details(job))
