from database import SessionLocal
from models import Job

db = SessionLocal()

try:
    jobs = db.query(Job).all()

    for job in jobs:
        if job.required_cgpa is None and job.eligibility:

            required = float(job.eligibility.split()[0])

            job.required_cgpa = required

        if job.is_active is None:
          job.is_active = True    

    db.commit()

    print("Existing jobs updated successfully!")

except Exception as e:
    db.rollback()
    print("Error:", e)

finally:
    db.close()