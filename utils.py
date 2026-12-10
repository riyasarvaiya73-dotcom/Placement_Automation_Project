def calculate_skill_match(student_skills, job_skills):

    if not student_skills:
     return 0

    # Convert student skills into a clean set
    student_skills = {
        skill.strip().lower()
        for skill in student_skills
        if skill.strip()
    }

    # Convert job skills into a clean set
    job_skills = {
        skill.strip().lower()
        for skill in job_skills.split(",")
    }

    # Find common skills
    matched_skills = student_skills.intersection(job_skills)

    # Count matching and required skills
    matched_count = len(matched_skills)
    total_required_skills = len(job_skills)

    # Avoid division by zero
    if total_required_skills == 0:
        return 0

    # Calculate percentage
    percentage = (matched_count / total_required_skills) * 100

    return round(percentage, 2)
def get_match_category(percentage):

    if percentage >= 80:
        return "Excellent Match"

    elif percentage >= 50:
        return "Good Match"

    else:
        return "Low Match"

def get_recommendation(category):

    if category == "Excellent Match":
        return "Strongly Recommended"

    elif category == "Good Match":
        return "Recommended"

    else:
        return "Consider Upskilling"
        