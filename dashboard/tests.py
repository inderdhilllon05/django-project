from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from opportunities.models import Application, Internship, Job
from profiles.models import CompanyProfile, StudentProfile
from skills.models import Certification, Skill, StudentSkill
from skills.services import compute_opportunity_match, compute_student_readiness


class PortalIntegrationTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.python = Skill.objects.create(name="Python", category=Skill.Category.BACKEND, demand_weight=5)
        self.django = Skill.objects.create(name="Django", category=Skill.Category.BACKEND, demand_weight=5)
        self.docker = Skill.objects.create(name="Docker", category=Skill.Category.CLOUD_DEVOPS, demand_weight=4)

        self.student_user = User.objects.create_user(
            username="stu1",
            email="stu1@lpu.in",
            password="StrongPass@123",
            full_name="Test Student",
            role=User.Role.STUDENT,
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user,
            roll_number="12399901",
            cgpa="8.50",
        )
        StudentSkill.objects.create(student=self.student, skill=self.python, proficiency=4, is_verified=True)
        StudentSkill.objects.create(student=self.student, skill=self.django, proficiency=3, is_verified=False)

        self.company_user = User.objects.create_user(
            username="comp1",
            email="hr@acme.io",
            password="StrongPass@123",
            full_name="Acme HR",
            role=User.Role.COMPANY,
        )
        self.company = CompanyProfile.objects.create(
            user=self.company_user,
            company_name="Acme Cloud",
            is_approved=True,
        )

        self.admin_user = User.objects.create_user(
            username="admin1",
            email="admin@lpu.in",
            password="StrongPass@123",
            full_name="Placement Admin",
            role=User.Role.ADMIN,
            is_staff=True,
        )

        self.internship = Internship.objects.create(
            company=self.company,
            title="Django Intern",
            description="Build Django apps",
            min_cgpa="7.50",
            application_deadline=self.today + timedelta(days=10),
        )
        self.internship.required_skills.set([self.python, self.django, self.docker])

        self.job = Job.objects.create(
            company=self.company,
            title="Backend Engineer",
            description="Full-time Python engineer",
            min_cgpa="9.00",
            salary_lpa="12.00",
            application_deadline=self.today + timedelta(days=10),
        )
        self.job.required_skills.set([self.python, self.django])

    def test_landing_and_opportunity_list_render(self):
        res = self.client.get(reverse("dashboard:landing"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "SkillBridge")

        list_res = self.client.get(reverse("opportunities:list"))
        self.assertEqual(list_res.status_code, 200)
        self.assertContains(list_res, "Django Intern")

    def test_skill_matching_and_readiness_calculation(self):
        match = compute_opportunity_match(self.student, self.internship)
        self.assertGreater(match["score"], 50)
        self.assertLess(match["score"], 100)
        self.assertEqual([s.name for s in match["missing_required"]], ["Docker"])

        readiness = compute_student_readiness(self.student)
        self.assertGreater(readiness["readiness_score"], 0)
        self.assertEqual(readiness["recommended_skills"][0]["skill"].name, "Docker")

    def test_role_based_access_control(self):
        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get(reverse("dashboard:student_dashboard")).status_code, 200)
        # Student redirected away from company and admin dashboards
        res_comp = self.client.get(reverse("dashboard:company_dashboard"))
        self.assertEqual(res_comp.status_code, 302)
        res_adm = self.client.get(reverse("dashboard:admin_dashboard"))
        self.assertEqual(res_adm.status_code, 302)

    def test_application_eligibility_duplicate_and_review_workflow(self):
        self.client.force_login(self.student_user)

        # Below min CGPA (8.50 < 9.00) should not create application
        self.client.post(reverse("opportunities:apply_job", args=[self.job.pk]), {"cover_note": "Try"})
        self.assertEqual(Application.objects.filter(student=self.student, job=self.job).count(), 0)

        # Eligible internship apply succeeds
        self.client.post(
            reverse("opportunities:apply_internship", args=[self.internship.pk]),
            {"cover_note": "Excited to contribute"},
        )
        self.assertEqual(Application.objects.filter(student=self.student, internship=self.internship).count(), 1)

        # Duplicate application prevented
        self.client.post(
            reverse("opportunities:apply_internship", args=[self.internship.pk]),
            {"cover_note": "Duplicate"},
        )
        self.assertEqual(Application.objects.filter(student=self.student, internship=self.internship).count(), 1)

        # Company updates status to Selected -> updates student status to Interning
        app = Application.objects.get(student=self.student, internship=self.internship)
        self.client.force_login(self.company_user)
        self.client.post(
            reverse("opportunities:review_application", args=[app.pk]),
            {"status": Application.Status.SELECTED, "company_remarks": "Welcome aboard!"},
        )
        self.student.refresh_from_db()
        self.assertEqual(self.student.placement_status, StudentProfile.PlacementStatus.INTERNING)

    def test_resume_pdf_validation(self):
        from profiles.models import validate_resume_pdf

        bad_file = SimpleUploadedFile("notes.txt", b"hello world", content_type="text/plain")
        with self.assertRaises(ValidationError):
            validate_resume_pdf(bad_file)

        fake_pdf = SimpleUploadedFile("bad.pdf", b"NOTAPDF", content_type="application/pdf")
        with self.assertRaises(ValidationError):
            validate_resume_pdf(fake_pdf)

        good_pdf = SimpleUploadedFile("cv.pdf", b"%PDF-1.4 sample", content_type="application/pdf")
        validate_resume_pdf(good_pdf)

    def test_admin_dashboard_and_csv_exports(self):
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get(reverse("dashboard:admin_dashboard")).status_code, 200)

        csv1 = self.client.get(reverse("dashboard:export_placements_csv"))
        self.assertEqual(csv1.status_code, 200)
        self.assertIn("text/csv", csv1["Content-Type"])
        self.assertIn(b"12399901", csv1.content)

        csv2 = self.client.get(reverse("dashboard:export_skills_csv"))
        self.assertEqual(csv2.status_code, 200)
        self.assertIn(b"Python", csv2.content)
