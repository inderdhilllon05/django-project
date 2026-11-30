from datetime import date, timedelta

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import User
from opportunities.models import Application, Internship, Job
from profiles.models import CompanyProfile, StudentProfile
from skills.models import Certification, Skill, StudentSkill
from skills.services import compute_opportunity_match


def _build_minimal_pdf(student_name: str, roll_number: str) -> bytes:
    """Create a valid minimal PDF document for seeded student demo resumes."""
    text = f"SkillBridge Resume - {student_name} ({roll_number})"
    content_stream = f"BT /F1 14 Tf 50 750 Td ({text}) Tj ET".encode("latin-1", "replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        b"4 0 obj << /Length " + str(len(content_stream)).encode() + b" >> stream\n" + content_stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_start = len(pdf)
    pdf.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode()
    )
    return bytes(pdf)


class Command(BaseCommand):
    help = "Populate SkillBridge Portal with realistic academic, skill, company, internship, and placement data."

    @transaction.atomic
    def handle(self, *args, **options):
        today = timezone.localdate()

        # 1. Master Skills Catalog
        skill_specs = [
            ("Python", Skill.Category.BACKEND, 5, "Core language for backend APIs, automation, and AI."),
            ("Django", Skill.Category.BACKEND, 5, "Python MVT web framework for rapid secure web apps."),
            ("Django REST Framework", Skill.Category.BACKEND, 4, "Toolkit for building RESTful APIs in Django."),
            ("FastAPI", Skill.Category.BACKEND, 4, "Modern async Python web API framework."),
            ("Java", Skill.Category.BACKEND, 4, "Enterprise object-oriented programming."),
            ("HTML & CSS", Skill.Category.FRONTEND, 4, "Semantic markup and responsive UI styling."),
            ("JavaScript", Skill.Category.FRONTEND, 5, "Interactive browser programming."),
            ("React", Skill.Category.FRONTEND, 5, "Component-based frontend UI library."),
            ("SQL & PostgreSQL", Skill.Category.DATABASE, 5, "Relational data modeling and query optimization."),
            ("SQLite", Skill.Category.DATABASE, 3, "Embedded relational database engine."),
            ("Redis", Skill.Category.DATABASE, 3, "In-memory caching and message brokering."),
            ("Machine Learning", Skill.Category.DATA_AI, 5, "Supervised & unsupervised predictive modeling."),
            ("Data Analysis (Pandas)", Skill.Category.DATA_AI, 4, "Data wrangling and exploratory analytics."),
            ("Generative AI & LLMs", Skill.Category.DATA_AI, 5, "Prompting, RAG pipelines, and AI integration."),
            ("Docker", Skill.Category.CLOUD_DEVOPS, 5, "Containerization for portable deployments."),
            ("AWS Cloud", Skill.Category.CLOUD_DEVOPS, 5, "Cloud compute, storage, and serverless infrastructure."),
            ("Git & GitHub", Skill.Category.CLOUD_DEVOPS, 4, "Distributed version control and CI workflows."),
            ("Linux", Skill.Category.CORE_CS, 4, "Shell operations and server administration."),
            ("Data Structures & Algorithms", Skill.Category.CORE_CS, 5, "Problem solving and algorithmic efficiency."),
            ("Cyber Security Basics", Skill.Category.CORE_CS, 3, "OWASP, auth hardening, and secure coding."),
            ("Technical Communication", Skill.Category.SOFT_SKILLS, 4, "Clear documentation and stakeholder collaboration."),
        ]
        skills = {}
        for name, cat, weight, desc in skill_specs:
            obj, _ = Skill.objects.get_or_create(
                slug=slugify(name),
                defaults={
                    "name": name,
                    "category": cat,
                    "demand_weight": weight,
                    "description": desc,
                },
            )
            skills[name] = obj

        # 2. University Admin Account
        admin_user, created = User.objects.get_or_create(
            username="placement_admin",
            defaults={
                "email": "placement.cell@lpu.edu.in",
                "full_name": "Dr. Rajesh Verma (Placement Cell)",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
                "phone": "+91 98140 11223",
            },
        )
        if created:
            admin_user.set_password("Admin@123")
            admin_user.save()

        # 3. Companies
        company_specs = [
            {
                "username": "techvista_hr",
                "email": "careers@techvista.io",
                "full_name": "Ananya Kapoor",
                "company_name": "TechVista Cloud Labs",
                "industry_type": CompanyProfile.IndustryChoices.CLOUD,
                "headquarters": "Bengaluru, Karnataka",
                "company_size": "250-500 employees",
                "website": "https://techvista.example.com",
                "description": "Cloud-native SaaS engineering company building developer automation and scalable Python/Django microservices.",
                "approved": True,
            },
            {
                "username": "finpulse_hr",
                "email": "talent@finpulse.in",
                "full_name": "Vikram Malhotra",
                "company_name": "FinPulse Analytics",
                "industry_type": CompanyProfile.IndustryChoices.FINTECH,
                "headquarters": "Gurugram, Haryana",
                "company_size": "100-250 employees",
                "website": "https://finpulse.example.com",
                "description": "Data-driven FinTech platform delivering real-time credit scoring, fraud detection, and wealth APIs.",
                "approved": True,
            },
            {
                "username": "novastack_hr",
                "email": "campus@novastack.dev",
                "full_name": "Meera Nair",
                "company_name": "NovaStack Systems",
                "industry_type": CompanyProfile.IndustryChoices.AI_DATA,
                "headquarters": "Hyderabad, Telangana",
                "company_size": "500+ employees",
                "website": "https://novastack.example.com",
                "description": "Enterprise AI and full-stack product engineering partner collaborating with top Indian universities.",
                "approved": True,
            },
        ]
        companies = {}
        for spec in company_specs:
            u, u_created = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "full_name": spec["full_name"],
                    "role": User.Role.COMPANY,
                    "phone": "+91 98765 00100",
                },
            )
            if u_created:
                u.set_password("Portal@123")
                u.save()
            cp, _ = CompanyProfile.objects.get_or_create(
                user=u,
                defaults={
                    "company_name": spec["company_name"],
                    "industry_type": spec["industry_type"],
                    "headquarters": spec["headquarters"],
                    "company_size": spec["company_size"],
                    "website": spec["website"],
                    "contact_person": spec["full_name"],
                    "contact_email": spec["email"],
                    "description": spec["description"],
                    "is_approved": spec["approved"],
                },
            )
            companies[spec["username"]] = cp

        # 4. Students (including SRS authors!)
        student_specs = [
            {
                "username": "sanjeet_student",
                "email": "sanjeet.mandal@lpu.in",
                "full_name": "Sanjeet Mandal",
                "roll_number": "12300693",
                "branch": StudentProfile.BranchChoices.CSE,
                "cgpa": "8.75",
                "semester": 6,
                "placement_status": StudentProfile.PlacementStatus.SEEKING,
                "headline": "Python & Django Full-Stack Developer | Cloud Enthusiast",
                "bio": "Building scalable web platforms with Django, REST APIs, PostgreSQL, and Docker.",
                "skills": [
                    ("Python", 4, 2.0, True),
                    ("Django", 4, 1.5, True),
                    ("HTML & CSS", 3, 2.0, False),
                    ("JavaScript", 3, 1.5, False),
                    ("SQL & PostgreSQL", 3, 1.5, True),
                    ("Git & GitHub", 3, 2.0, False),
                    ("Data Structures & Algorithms", 3, 2.0, False),
                ],
                "cert": ("Django Web Architecture Specialization", "Coursera / Meta", ["Python", "Django", "SQL & PostgreSQL"]),
            },
            {
                "username": "inderjit_student",
                "email": "inderjit.singh@lpu.in",
                "full_name": "Inderjit Singh",
                "roll_number": "12326155",
                "branch": StudentProfile.BranchChoices.CLOUD,
                "cgpa": "8.40",
                "semester": 6,
                "placement_status": StudentProfile.PlacementStatus.INTERNING,
                "headline": "Backend & DevOps Engineer | AWS & Containerization",
                "bio": "Focused on resilient backend deployments, CI/CD pipelines, and Linux systems.",
                "skills": [
                    ("Python", 3, 1.5, False),
                    ("Django", 3, 1.0, False),
                    ("Docker", 4, 1.5, True),
                    ("AWS Cloud", 3, 1.0, True),
                    ("Linux", 4, 2.0, False),
                    ("SQL & PostgreSQL", 3, 1.0, False),
                ],
                "cert": ("AWS Certified Cloud Practitioner", "Amazon Web Services", ["AWS Cloud", "Docker"]),
            },
            {
                "username": "akansha_student",
                "email": "akansha.singh@lpu.in",
                "full_name": "Akansha Singh",
                "roll_number": "12301349",
                "branch": StudentProfile.BranchChoices.AI_ML,
                "cgpa": "9.10",
                "semester": 6,
                "placement_status": StudentProfile.PlacementStatus.SEEKING,
                "headline": "AI/ML & Data Engineering Student | Python & GenAI",
                "bio": "Passionate about predictive analytics, NLP pipelines, and deploying ML models via FastAPI and Django.",
                "skills": [
                    ("Python", 4, 2.5, True),
                    ("Machine Learning", 4, 1.5, True),
                    ("Data Analysis (Pandas)", 4, 2.0, False),
                    ("Generative AI & LLMs", 3, 1.0, False),
                    ("SQL & PostgreSQL", 3, 1.5, False),
                    ("Django", 2, 0.5, False),
                ],
                "cert": ("Machine Learning Engineering", "DeepLearning.AI", ["Python", "Machine Learning"]),
            },
            {
                "username": "rohan_student",
                "email": "rohan.verma@lpu.in",
                "full_name": "Rohan Verma",
                "roll_number": "12304512",
                "branch": StudentProfile.BranchChoices.IT,
                "cgpa": "8.15",
                "semester": 8,
                "placement_status": StudentProfile.PlacementStatus.PLACED,
                "headline": "Full-Stack React & Django Engineer",
                "bio": "Frontend & API developer experienced with React, TypeScript, and Django REST Framework.",
                "skills": [
                    ("React", 4, 2.0, True),
                    ("JavaScript", 4, 2.0, False),
                    ("HTML & CSS", 4, 2.5, False),
                    ("Python", 3, 1.5, False),
                    ("Django REST Framework", 3, 1.0, False),
                    ("Git & GitHub", 4, 2.0, False),
                ],
                "cert": ("Meta Front-End Developer", "Meta", ["React"]),
            },
        ]

        students = {}
        for spec in student_specs:
            u, u_created = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "full_name": spec["full_name"],
                    "role": User.Role.STUDENT,
                    "phone": "+91 98765 12345",
                },
            )
            if u_created:
                u.set_password("Portal@123")
                u.save()

            sp, sp_created = StudentProfile.objects.get_or_create(
                user=u,
                defaults={
                    "roll_number": spec["roll_number"],
                    "course": StudentProfile.CourseChoices.BTECH,
                    "branch": spec["branch"],
                    "semester": spec["semester"],
                    "graduation_year": 2027,
                    "cgpa": spec["cgpa"],
                    "placement_status": spec["placement_status"],
                    "headline": spec["headline"],
                    "bio": spec["bio"],
                    "github_url": f"https://github.com/{spec['username']}",
                    "linkedin_url": f"https://linkedin.com/in/{spec['username']}",
                },
            )
            if sp_created or not sp.resume:
                pdf_bytes = _build_minimal_pdf(spec["full_name"], spec["roll_number"])
                sp.resume.save(f"{spec['roll_number']}_resume.pdf", ContentFile(pdf_bytes), save=True)
                sp.resume_updated_at = timezone.now()
                sp.save(update_fields=["resume_updated_at"])

            for s_name, prof, yrs, verified in spec["skills"]:
                StudentSkill.objects.get_or_create(
                    student=sp,
                    skill=skills[s_name],
                    defaults={
                        "proficiency": prof,
                        "years_experience": yrs,
                        "is_verified": verified,
                    },
                )

            cert_title, cert_org, cert_skill_names = spec["cert"]
            cert_obj, cert_created = Certification.objects.get_or_create(
                student=sp,
                title=cert_title,
                defaults={
                    "issuing_organization": cert_org,
                    "issue_date": date(2026, 2, 15),
                    "credential_id": f"SB-{spec['roll_number']}",
                },
            )
            if cert_created:
                cert_obj.skills.set([skills[n] for n in cert_skill_names])

            students[spec["username"]] = sp

        # 5. Internships
        internship_specs = [
            {
                "company": companies["techvista_hr"],
                "title": "Django Backend Engineering Intern",
                "work_mode": Internship.WorkMode.HYBRID,
                "location": "Bengaluru / Hybrid",
                "duration_months": 6,
                "stipend_per_month": 28000,
                "ppo_possible": True,
                "min_cgpa": "7.50",
                "openings": 5,
                "deadline": today + timedelta(days=30),
                "description": "Work directly with our core platform team to build multi-tenant Django APIs, optimize ORM queries, and deploy containerized services.",
                "responsibilities": "Develop Django views and REST endpoints, write unit tests, participate in code reviews.",
                "req": ["Python", "Django", "SQL & PostgreSQL", "Git & GitHub"],
                "pref": ["Docker", "Redis"],
            },
            {
                "company": companies["novastack_hr"],
                "title": "AI & Generative Systems Intern",
                "work_mode": Internship.WorkMode.REMOTE,
                "location": "Remote (India)",
                "duration_months": 4,
                "stipend_per_month": 32000,
                "ppo_possible": True,
                "min_cgpa": "8.00",
                "openings": 3,
                "deadline": today + timedelta(days=25),
                "description": "Collaborate with applied AI engineers on RAG pipelines, evaluation benchmarks, and Python inference services.",
                "responsibilities": "Build data preprocessing scripts, evaluate LLM prompts, integrate FastAPI endpoints.",
                "req": ["Python", "Machine Learning", "Generative AI & LLMs", "Data Analysis (Pandas)"],
                "pref": ["FastAPI", "Docker"],
            },
            {
                "company": companies["finpulse_hr"],
                "title": "Full-Stack Product Intern (React + Django)",
                "work_mode": Internship.WorkMode.ONSITE,
                "location": "Gurugram, Haryana",
                "duration_months": 6,
                "stipend_per_month": 25000,
                "ppo_possible": True,
                "min_cgpa": "7.00",
                "openings": 4,
                "deadline": today + timedelta(days=20),
                "description": "Ship customer-facing FinTech dashboards backed by secure Django REST services.",
                "responsibilities": "Build responsive React views, integrate REST APIs, write clean accessible CSS.",
                "req": ["JavaScript", "React", "HTML & CSS", "Python", "Django REST Framework"],
                "pref": ["SQL & PostgreSQL"],
            },
        ]
        internships = []
        for spec in internship_specs:
            obj, created = Internship.objects.get_or_create(
                company=spec["company"],
                title=spec["title"],
                defaults={
                    "work_mode": spec["work_mode"],
                    "location": spec["location"],
                    "duration_months": spec["duration_months"],
                    "stipend_per_month": spec["stipend_per_month"],
                    "ppo_possible": spec["ppo_possible"],
                    "min_cgpa": spec["min_cgpa"],
                    "openings": spec["openings"],
                    "application_deadline": spec["deadline"],
                    "description": spec["description"],
                    "responsibilities": spec["responsibilities"],
                },
            )
            if created:
                obj.required_skills.set([skills[n] for n in spec["req"]])
                obj.preferred_skills.set([skills[n] for n in spec["pref"]])
            internships.append(obj)

        # 6. Placement Jobs
        job_specs = [
            {
                "company": companies["techvista_hr"],
                "title": "Associate Software Engineer (Python / Django)",
                "job_type": Job.JobType.FULL_TIME,
                "work_mode": Job.WorkMode.HYBRID,
                "location": "Bengaluru",
                "salary_lpa": "10.50",
                "min_cgpa": "7.50",
                "openings": 6,
                "deadline": today + timedelta(days=40),
                "description": "Join TechVista's core SaaS backend division building high-reliability Python & Django web services.",
                "responsibilities": "Design database schemas, build backend features, monitor production telemetry.",
                "req": ["Python", "Django", "Django REST Framework", "SQL & PostgreSQL", "Data Structures & Algorithms"],
                "pref": ["Docker", "AWS Cloud", "Redis"],
            },
            {
                "company": companies["finpulse_hr"],
                "title": "Data & ML Engineer (Campus Graduate)",
                "job_type": Job.JobType.GRADUATE,
                "work_mode": Job.WorkMode.HYBRID,
                "location": "Gurugram",
                "salary_lpa": "12.00",
                "min_cgpa": "8.00",
                "openings": 3,
                "deadline": today + timedelta(days=35),
                "description": "Develop risk-scoring ML models and automated feature pipelines for real-time financial analytics.",
                "responsibilities": "Train and validate models, maintain SQL feature stores, collaborate with product teams.",
                "req": ["Python", "Machine Learning", "Data Analysis (Pandas)", "SQL & PostgreSQL"],
                "pref": ["Docker", "AWS Cloud"],
            },
            {
                "company": companies["novastack_hr"],
                "title": "Cloud & DevOps Engineer",
                "job_type": Job.JobType.FULL_TIME,
                "work_mode": Job.WorkMode.REMOTE,
                "location": "Hyderabad / Remote",
                "salary_lpa": "11.00",
                "min_cgpa": "7.20",
                "openings": 4,
                "deadline": today + timedelta(days=45),
                "description": "Automate cloud infrastructure, container orchestration, and secure CI/CD pipelines across multi-region clusters.",
                "responsibilities": "Manage AWS workloads, write Dockerfiles and automation scripts, harden Linux hosts.",
                "req": ["Docker", "AWS Cloud", "Linux", "Git & GitHub", "Python"],
                "pref": ["Cyber Security Basics"],
            },
        ]
        jobs = []
        for spec in job_specs:
            obj, created = Job.objects.get_or_create(
                company=spec["company"],
                title=spec["title"],
                defaults={
                    "job_type": spec["job_type"],
                    "work_mode": spec["work_mode"],
                    "location": spec["location"],
                    "salary_lpa": spec["salary_lpa"],
                    "min_cgpa": spec["min_cgpa"],
                    "openings": spec["openings"],
                    "application_deadline": spec["deadline"],
                    "description": spec["description"],
                    "responsibilities": spec["responsibilities"],
                },
            )
            if created:
                obj.required_skills.set([skills[n] for n in spec["req"]])
                obj.preferred_skills.set([skills[n] for n in spec["pref"]])
            jobs.append(obj)

        # 7. Seed Realistic Applications
        sanjeet = students["sanjeet_student"]
        inderjit = students["inderjit_student"]
        akansha = students["akansha_student"]
        rohan = students["rohan_student"]

        sample_apps = [
            (
                sanjeet,
                "internship",
                internships[0],
                Application.Status.SHORTLISTED,
                "Built multiple Django MVT & REST projects including a full academia-industry skill portal.",
                "Strong Django & PostgreSQL fundamentals; shortlisted for technical interview.",
            ),
            (
                inderjit,
                "job",
                jobs[2],
                Application.Status.INTERVIEW_SCHEDULED,
                "AWS certified with hands-on Docker and Linux server automation experience.",
                "Technical round scheduled via Google Meet.",
            ),
            (
                akansha,
                "internship",
                internships[1],
                Application.Status.UNDER_REVIEW,
                "Completed DeepLearning.AI ML specialization and built RAG prototypes in Python.",
                "Profile under review by AI Engineering lead.",
            ),
            (
                rohan,
                "job",
                jobs[0],
                Application.Status.SELECTED,
                "Full-stack experience across React and Django REST Framework.",
                "Offer letter issued for 2027 Graduate cohort.",
            ),
        ]

        for stud, kind, opp, status, note, remarks in sample_apps:
            match = compute_opportunity_match(stud, opp)
            lookup = {"student": stud, kind: opp}
            Application.objects.get_or_create(
                **lookup,
                defaults={
                    "opportunity_type": kind,
                    "status": status,
                    "match_score_snapshot": match["score"],
                    "cover_note": note,
                    "company_remarks": remarks,
                    "interview_date": timezone.now() + timedelta(days=3)
                    if status == Application.Status.INTERVIEW_SCHEDULED
                    else None,
                },
            )

        self.stdout.write(self.style.SUCCESS("Successfully seeded SkillBridge Portal demo data!"))
