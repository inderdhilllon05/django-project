# SkillBridge — Portal for Academia–Industry Collaboration for Skill Mapping, Internships and Placement

**Course:** INT253 — Web Development in Python Using Django  
**Architecture:** Django Model–View–Template (MVT) with SQLite

## Key Features Implemented (Aligned with SRS)
- **Role-Based Authentication (`accounts`)**: Student, Company / Industry Partner, and University Admin roles with username or email login, hashed passwords, and `@role_required` access control.
- **Academic & Company Profiles (`profiles`)**: Student academic records (Roll No, Course, Branch, Semester, CGPA), PDF-validated resume uploads (`.pdf` + magic header + 5 MB limit), secure authorized resume viewing, and verified Company profiles.
- **Smart Skill Mapping & Gap Analysis (`skills`)**:
  - Technical Skill Matrix with proficiency levels (Beginner to Expert) and experience years.
  - Certifications management that automatically verifies linked skills.
  - Weighted **Skill Match %** scoring, **Industry Readiness Index**, and **Skill Gap Analyzer** showing which skills unlock the most open roles.
  - **Campus Skill Analytics** comparing industry demand vs. student supply.
- **Internships, Placements & Ranked Shortlisting (`opportunities`)**:
  - Searchable & filterable catalog sorted by best Skill Match %, deadline, or newest.
  - Eligibility enforcement (minimum CGPA, deadline expiry check, duplicate prevention).
  - Company ATS ranking applicants automatically by Skill Match % and CGPA, interview scheduling, and talent discovery search.
- **University Admin Control Center (`dashboard`)**:
  - Placement KPIs, branch-wise academic/placement breakdown, company/listing verification, master skill catalog management, and **CSV report exports**.

## Quick Start
```powershell
# 1. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Apply migrations (already applied)
python manage.py migrate

# 3. Seed realistic demo data (already seeded, safe to re-run)
python manage.py seed_portal

# 4. Start the development server
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

## Demo Accounts
- **Student (Sanjeet Mandal):** `sanjeet_student` / `Portal@123`
- **Company (TechVista Cloud Labs):** `techvista_hr` / `Portal@123`
- **University Admin:** `placement_admin` / `Admin@123`
