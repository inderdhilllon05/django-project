import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import User
from opportunities.models import Application, Internship, Job
from profiles.models import CompanyProfile, StudentProfile
from skills.forms import SkillCatalogForm
from skills.models import Skill
from skills.services import compute_campus_skill_analytics, compute_student_readiness


def landing_view(request):
    """Public landing page highlighting portal capabilities, live metrics, and opportunities."""
    today = timezone.localdate()
    featured_internships = (
        Internship.objects.filter(
            is_active=True,
            is_approved=True,
            company__is_approved=True,
            application_deadline__gte=today,
        )
        .select_related("company")
        .prefetch_related("required_skills")[:3]
    )
    featured_jobs = (
        Job.objects.filter(
            is_active=True,
            is_approved=True,
            company__is_approved=True,
            application_deadline__gte=today,
        )
        .select_related("company")
        .prefetch_related("required_skills")[:3]
    )

    skill_analytics = compute_campus_skill_analytics()[:6]

    stats = {
        "students": StudentProfile.objects.count(),
        "companies": CompanyProfile.objects.filter(is_approved=True).count(),
        "internships": Internship.objects.filter(
            is_active=True, is_approved=True, application_deadline__gte=today
        ).count(),
        "jobs": Job.objects.filter(
            is_active=True, is_approved=True, application_deadline__gte=today
        ).count(),
        "skills": Skill.objects.count(),
        "selections": Application.objects.filter(status=Application.Status.SELECTED).count(),
    }

    return render(
        request,
        "dashboard/landing.html",
        {
            "stats": stats,
            "featured_internships": featured_internships,
            "featured_jobs": featured_jobs,
            "skill_analytics": skill_analytics,
        },
    )


@login_required
def home_redirect(request):
    """Route authenticated users to their role-specific dashboard."""
    user = request.user
    if user.is_portal_admin:
        return redirect("dashboard:admin_dashboard")
    if user.is_company:
        return redirect("dashboard:company_dashboard")
    return redirect("dashboard:student_dashboard")


@role_required("student")
def student_dashboard(request):
    """Student workspace with readiness index, skill gaps, matched roles, and application tracker."""
    student, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={"roll_number": f"TEMP-{request.user.id}"},
    )
    readiness = compute_student_readiness(student)
    student_skills = student.student_skills.select_related("skill").all()
    certifications = student.certifications.prefetch_related("skills").all()[:4]
    recent_apps = (
        Application.objects.filter(student=student)
        .select_related("internship__company", "job__company")
        .order_by("-applied_at")[:6]
    )

    app_stats = Application.objects.filter(student=student).aggregate(
        total=Count("id"),
        shortlisted=Count(
            "id",
            filter=Q(
                status__in=[
                    Application.Status.SHORTLISTED,
                    Application.Status.INTERVIEW_SCHEDULED,
                ]
            ),
        ),
        selected=Count("id", filter=Q(status=Application.Status.SELECTED)),
    )

    return render(
        request,
        "dashboard/student_dashboard.html",
        {
            "student": student,
            "readiness": readiness,
            "student_skills": student_skills,
            "certifications": certifications,
            "recent_apps": recent_apps,
            "app_stats": app_stats,
        },
    )


@role_required("company")
def company_dashboard(request):
    """Company recruitment console for postings, hiring funnel metrics, and top applicants."""
    company, _ = CompanyProfile.objects.get_or_create(
        user=request.user,
        defaults={
            "company_name": request.user.full_name or request.user.username,
            "contact_person": request.user.full_name,
            "contact_email": request.user.email,
        },
    )
    internships = (
        company.internship_set.annotate(applicant_count=Count("applications"))
        .prefetch_related("required_skills")
        .order_by("-created_at")
    )
    jobs = (
        company.job_set.annotate(applicant_count=Count("applications"))
        .prefetch_related("required_skills")
        .order_by("-created_at")
    )
    recent_applications = (
        Application.objects.filter(Q(internship__company=company) | Q(job__company=company))
        .select_related("student__user", "internship", "job")
        .order_by("-match_score_snapshot", "-applied_at")[:8]
    )

    funnel = Application.objects.filter(
        Q(internship__company=company) | Q(job__company=company)
    ).aggregate(
        total=Count("id"),
        shortlisted=Count(
            "id",
            filter=Q(
                status__in=[
                    Application.Status.SHORTLISTED,
                    Application.Status.INTERVIEW_SCHEDULED,
                ]
            ),
        ),
        selected=Count("id", filter=Q(status=Application.Status.SELECTED)),
    )

    return render(
        request,
        "dashboard/company_dashboard.html",
        {
            "company": company,
            "internships": internships,
            "jobs": jobs,
            "recent_applications": recent_applications,
            "funnel": funnel,
        },
    )


@role_required("admin")
def admin_dashboard(request):
    """University Admin control center for user/company governance, skill analytics, and reports."""
    today = timezone.localdate()
    total_students = StudentProfile.objects.count()
    placed_students = StudentProfile.objects.filter(
        placement_status=StudentProfile.PlacementStatus.PLACED
    ).count()
    interning_students = StudentProfile.objects.filter(
        placement_status=StudentProfile.PlacementStatus.INTERNING
    ).count()
    placement_rate = int(round((placed_students / total_students) * 100)) if total_students else 0

    branch_summary = (
        StudentProfile.objects.values("branch")
        .annotate(
            total=Count("id"),
            placed=Count("id", filter=Q(placement_status=StudentProfile.PlacementStatus.PLACED)),
            avg_cgpa=Avg("cgpa"),
        )
        .order_by("-total")
    )

    companies = CompanyProfile.objects.select_related("user").order_by("is_approved", "company_name")
    internships = Internship.objects.select_related("company").order_by("-created_at")[:12]
    jobs = Job.objects.select_related("company").order_by("-created_at")[:12]
    users = User.objects.order_by("-date_joined")[:15]
    skill_analytics = compute_campus_skill_analytics()[:10]
    skill_form = SkillCatalogForm()

    kpis = {
        "total_students": total_students,
        "placed_students": placed_students,
        "interning_students": interning_students,
        "placement_rate": placement_rate,
        "total_companies": companies.count(),
        "approved_companies": companies.filter(is_approved=True).count(),
        "open_internships": Internship.objects.filter(
            is_active=True, is_approved=True, application_deadline__gte=today
        ).count(),
        "open_jobs": Job.objects.filter(
            is_active=True, is_approved=True, application_deadline__gte=today
        ).count(),
        "total_applications": Application.objects.count(),
        "selected_applications": Application.objects.filter(
            status=Application.Status.SELECTED
        ).count(),
    }

    return render(
        request,
        "dashboard/admin_dashboard.html",
        {
            "kpis": kpis,
            "branch_summary": branch_summary,
            "companies": companies,
            "internships": internships,
            "jobs": jobs,
            "users": users,
            "skill_analytics": skill_analytics,
            "skill_form": skill_form,
        },
    )


@role_required("admin")
@require_POST
def admin_toggle_company_approval(request, pk):
    company = get_object_or_404(CompanyProfile, pk=pk)
    company.is_approved = not company.is_approved
    company.save(update_fields=["is_approved", "updated_at"])
    status_word = "approved" if company.is_approved else "suspended"
    messages.success(request, f"Company '{company.company_name}' has been {status_word}.")
    return redirect("dashboard:admin_dashboard")


@role_required("admin")
@require_POST
def admin_toggle_opportunity_approval(request, opp_type, pk):
    if opp_type == "internship":
        obj = get_object_or_404(Internship, pk=pk)
    else:
        obj = get_object_or_404(Job, pk=pk)
    obj.is_approved = not obj.is_approved
    obj.save(update_fields=["is_approved", "updated_at"])
    state = "approved" if obj.is_approved else "unapproved"
    messages.info(request, f"{opp_type.title()} '{obj.title}' marked as {state}.")
    return redirect("dashboard:admin_dashboard")


@role_required("admin")
@require_POST
def admin_toggle_user_active(request, pk):
    user_obj = get_object_or_404(User, pk=pk)
    if user_obj == request.user:
        messages.warning(request, "You cannot deactivate your own active admin account.")
        return redirect("dashboard:admin_dashboard")
    user_obj.is_active = not user_obj.is_active
    user_obj.save(update_fields=["is_active"])
    state = "activated" if user_obj.is_active else "deactivated"
    messages.info(request, f"User '{user_obj.username}' {state}.")
    return redirect("dashboard:admin_dashboard")


@role_required("admin")
def export_placements_csv(request):
    """Export placement and student skill summary as a downloadable CSV report."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="academia_placement_report.csv"'

    writer = csv.writer(response)
    writer.writerow(
        [
            "Roll Number",
            "Student Name",
            "Email",
            "Course",
            "Branch",
            "Semester",
            "CGPA",
            "Placement Status",
            "Skills Count",
            "Top Skills",
            "Applications Submitted",
            "Offers / Selections",
        ]
    )

    students = StudentProfile.objects.select_related("user").prefetch_related(
        "student_skills__skill", "applications"
    )
    for student in students:
        skills_list = [link.skill.name for link in student.student_skills.all()]
        apps = student.applications.all()
        offers = sum(1 for a in apps if a.status == Application.Status.SELECTED)
        writer.writerow(
            [
                student.roll_number,
                student.user.full_name,
                student.user.email,
                student.course,
                student.branch,
                student.semester,
                student.cgpa,
                student.get_placement_status_display(),
                len(skills_list),
                ", ".join(skills_list),
                len(apps),
                offers,
            ]
        )
    return response


@role_required("admin")
def export_skill_analytics_csv(request):
    """Export industry skill demand vs student supply analytics as CSV."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="skill_gap_analytics_report.csv"'

    writer = csv.writer(response)
    writer.writerow(
        [
            "Skill",
            "Category",
            "Industry Demand (Open Roles)",
            "Internship Demand",
            "Job Demand",
            "Student Supply",
            "Status",
        ]
    )
    for row in compute_campus_skill_analytics():
        writer.writerow(
            [
                row["skill"].name,
                row["skill"].get_category_display(),
                row["demand_count"],
                row["internship_demand"],
                row["job_demand"],
                row["supply_count"],
                row["status"],
            ]
        )
    return response
