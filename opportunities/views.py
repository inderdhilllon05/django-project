import logging
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from profiles.models import CompanyProfile, StudentProfile
from skills.models import Skill
from skills.services import _student_skill_map, compute_opportunity_match
from .forms import ApplicationForm, ApplicationReviewForm, InternshipForm, JobForm
from .models import Application, Internship, Job

logger = logging.getLogger("academia_portal")


def opportunity_list(request):
    """Unified searchable & filterable portal for Internships and Placement Jobs."""
    today = timezone.localdate()
    opp_type = request.GET.get("type", "all")
    query = (request.GET.get("q") or "").strip()
    work_mode = (request.GET.get("mode") or "").strip()
    skill_id = (request.GET.get("skill") or "").strip()
    sort_by = request.GET.get("sort", "match" if request.user.is_authenticated and request.user.is_student else "newest")

    internship_qs = (
        Internship.objects.filter(
            is_active=True,
            is_approved=True,
            company__is_approved=True,
            application_deadline__gte=today,
        )
        .select_related("company")
        .prefetch_related("required_skills", "preferred_skills")
    )
    job_qs = (
        Job.objects.filter(
            is_active=True,
            is_approved=True,
            company__is_approved=True,
            application_deadline__gte=today,
        )
        .select_related("company")
        .prefetch_related("required_skills", "preferred_skills")
    )

    if query:
        filter_q = (
            Q(title__icontains=query)
            | Q(company__company_name__icontains=query)
            | Q(location__icontains=query)
            | Q(required_skills__name__icontains=query)
        )
        internship_qs = internship_qs.filter(filter_q).distinct()
        job_qs = job_qs.filter(filter_q).distinct()

    if work_mode:
        internship_qs = internship_qs.filter(work_mode=work_mode)
        job_qs = job_qs.filter(work_mode=work_mode)

    if skill_id.isdigit():
        internship_qs = internship_qs.filter(required_skills__id=int(skill_id)).distinct()
        job_qs = job_qs.filter(required_skills__id=int(skill_id)).distinct()

    items = []
    if opp_type in ("all", "internship"):
        items.extend(list(internship_qs))
    if opp_type in ("all", "job"):
        items.extend(list(job_qs))

    student = None
    skill_map = {}
    applied_internships = set()
    applied_jobs = set()

    if request.user.is_authenticated and request.user.is_student:
        student = getattr(request.user, "student_profile", None)
        if student:
            skill_map = _student_skill_map(student)
            applied_internships = set(
                Application.objects.filter(student=student, internship__isnull=False).values_list(
                    "internship_id", flat=True
                )
            )
            applied_jobs = set(
                Application.objects.filter(student=student, job__isnull=False).values_list(
                    "job_id", flat=True
                )
            )

    cards = []
    for opp in items:
        match = compute_opportunity_match(student, opp, skill_map=skill_map) if student else None
        is_applied = (
            opp.id in applied_internships
            if opp.opportunity_type == "internship"
            else opp.id in applied_jobs
        )
        cards.append(
            {
                "opportunity": opp,
                "match": match,
                "is_applied": is_applied,
            }
        )

    if sort_by == "match" and student:
        cards.sort(key=lambda c: c["match"]["score"], reverse=True)
    elif sort_by == "deadline":
        cards.sort(key=lambda c: c["opportunity"].application_deadline)
    else:
        cards.sort(key=lambda c: c["opportunity"].created_at, reverse=True)

    return render(
        request,
        "opportunities/opportunity_list.html",
        {
            "cards": cards,
            "skills": Skill.objects.all(),
            "opp_type": opp_type,
            "query": query,
            "selected_mode": work_mode,
            "selected_skill": skill_id,
            "sort_by": sort_by,
            "work_modes": Internship.WorkMode.choices,
        },
    )


def _opportunity_detail_context(request, opp, opp_kind):
    """Build shared detail context with skill match analysis and application state."""
    student = None
    match = None
    existing_app = None
    if request.user.is_authenticated and request.user.is_student:
        student = getattr(request.user, "student_profile", None)
        if student:
            match = compute_opportunity_match(student, opp)
            lookup = {"student": student, opp_kind: opp}
            existing_app = Application.objects.filter(**lookup).first()

    return {
        "opportunity": opp,
        "opp_kind": opp_kind,
        "student": student,
        "match": match,
        "existing_app": existing_app,
        "apply_form": ApplicationForm(),
    }


def internship_detail(request, pk):
    """View full internship specification, skill match breakdown, and apply form."""
    internship = get_object_or_404(
        Internship.objects.select_related("company").prefetch_related(
            "required_skills", "preferred_skills"
        ),
        pk=pk,
    )
    context = _opportunity_detail_context(request, internship, "internship")
    return render(request, "opportunities/opportunity_detail.html", context)


def job_detail(request, pk):
    """View full job specification, skill match breakdown, and apply form."""
    job = get_object_or_404(
        Job.objects.select_related("company").prefetch_related(
            "required_skills", "preferred_skills"
        ),
        pk=pk,
    )
    context = _opportunity_detail_context(request, job, "job")
    return render(request, "opportunities/opportunity_detail.html", context)


def _submit_application(request, opp, opp_kind):
    """Validate eligibility/deadline and create an application with match snapshot."""
    student, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={"roll_number": f"TEMP-{request.user.id}"},
    )
    detail_url_name = f"opportunities:{opp_kind}_detail"

    if not opp.is_open:
        messages.error(request, "This opportunity is closed or its deadline has passed.")
        return redirect(detail_url_name, pk=opp.pk)

    if Decimal(str(student.cgpa)) < Decimal(str(opp.min_cgpa)):
        messages.error(
            request,
            f"Minimum CGPA required is {opp.min_cgpa}, while your profile CGPA is {student.cgpa}.",
        )
        return redirect(detail_url_name, pk=opp.pk)

    if Application.objects.filter(student=student, **{opp_kind: opp}).exists():
        messages.warning(request, "You have already applied for this opportunity.")
        return redirect(detail_url_name, pk=opp.pk)

    form = ApplicationForm(request.POST)
    cover_note = form.cleaned_data["cover_note"] if form.is_valid() else ""
    match = compute_opportunity_match(student, opp)

    kwargs = {
        "student": student,
        opp_kind: opp,
        "opportunity_type": opp_kind,
        "match_score_snapshot": match["score"],
        "cover_note": cover_note,
    }
    try:
        with transaction.atomic():
            Application.objects.create(**kwargs)
        logger.info("Student %s applied to %s #%s", student.roll_number, opp_kind, opp.pk)
        messages.success(
            request,
            f"Application submitted for '{opp.title}' with {match['score']}% skill match!",
        )
    except IntegrityError:
        messages.warning(request, "You have already applied for this opportunity.")

    return redirect(detail_url_name, pk=opp.pk)


@role_required("student")
@require_POST
def apply_internship(request, pk):
    internship = get_object_or_404(Internship.objects.select_related("company"), pk=pk)
    return _submit_application(request, internship, "internship")


@role_required("student")
@require_POST
def apply_job(request, pk):
    job = get_object_or_404(Job.objects.select_related("company"), pk=pk)
    return _submit_application(request, job, "job")


@role_required("student")
@require_POST
def withdraw_application(request, pk):
    """Allow a student to withdraw an active application."""
    student = request.user.student_profile
    app = get_object_or_404(Application, pk=pk, student=student)
    if app.status in (Application.Status.SELECTED, Application.Status.REJECTED):
        messages.warning(request, "Finalized applications cannot be withdrawn.")
    else:
        app.status = Application.Status.WITHDRAWN
        app.save(update_fields=["status", "updated_at"])
        messages.info(request, f"Withdrew application for '{app.opportunity.title}'.")
    return redirect("opportunities:my_applications")


@role_required("student")
def my_applications(request):
    """Display and filter a student's internship and job applications."""
    student, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={"roll_number": f"TEMP-{request.user.id}"},
    )
    status_filter = request.GET.get("status", "")
    apps = (
        Application.objects.filter(student=student)
        .select_related("internship__company", "job__company")
        .order_by("-applied_at")
    )
    if status_filter:
        apps = apps.filter(status=status_filter)

    return render(
        request,
        "opportunities/my_applications.html",
        {
            "applications": apps,
            "status_choices": Application.Status.choices,
            "selected_status": status_filter,
        },
    )


def _get_company_for_user(user) -> CompanyProfile:
    company, _ = CompanyProfile.objects.get_or_create(
        user=user,
        defaults={
            "company_name": user.full_name or user.username,
            "contact_person": user.full_name,
            "contact_email": user.email,
        },
    )
    return company


@role_required("company")
def create_internship(request):
    company = _get_company_for_user(request.user)
    if request.method == "POST":
        form = InternshipForm(request.POST)
        if form.is_valid():
            internship = form.save(commit=False)
            internship.company = company
            internship.save()
            form.save_m2m()
            messages.success(request, f"Internship '{internship.title}' published!")
            return redirect("dashboard:company_dashboard")
        messages.error(request, "Please fix the errors in the internship form.")
    else:
        form = InternshipForm()
    return render(
        request,
        "opportunities/opportunity_form.html",
        {"form": form, "title": "Post New Internship", "kind": "Internship"},
    )


@role_required("company")
def edit_internship(request, pk):
    company = _get_company_for_user(request.user)
    internship = get_object_or_404(Internship, pk=pk, company=company)
    if request.method == "POST":
        form = InternshipForm(request.POST, instance=internship)
        if form.is_valid():
            form.save()
            messages.success(request, f"Updated internship '{internship.title}'.")
            return redirect("dashboard:company_dashboard")
    else:
        form = InternshipForm(instance=internship)
    return render(
        request,
        "opportunities/opportunity_form.html",
        {"form": form, "title": f"Edit Internship: {internship.title}", "kind": "Internship"},
    )


@role_required("company")
@require_POST
def toggle_internship_status(request, pk):
    company = _get_company_for_user(request.user)
    internship = get_object_or_404(Internship, pk=pk, company=company)
    internship.is_active = not internship.is_active
    internship.save(update_fields=["is_active", "updated_at"])
    state = "activated" if internship.is_active else "paused"
    messages.info(request, f"Internship '{internship.title}' {state}.")
    return redirect("dashboard:company_dashboard")


@role_required("company")
def create_job(request):
    company = _get_company_for_user(request.user)
    if request.method == "POST":
        form = JobForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.company = company
            job.save()
            form.save_m2m()
            messages.success(request, f"Placement job '{job.title}' published!")
            return redirect("dashboard:company_dashboard")
        messages.error(request, "Please fix the errors in the job posting form.")
    else:
        form = JobForm()
    return render(
        request,
        "opportunities/opportunity_form.html",
        {"form": form, "title": "Post Placement Job", "kind": "Job"},
    )


@role_required("company")
def edit_job(request, pk):
    company = _get_company_for_user(request.user)
    job = get_object_or_404(Job, pk=pk, company=company)
    if request.method == "POST":
        form = JobForm(request.POST, instance=job)
        if form.is_valid():
            form.save()
            messages.success(request, f"Updated job '{job.title}'.")
            return redirect("dashboard:company_dashboard")
    else:
        form = JobForm(instance=job)
    return render(
        request,
        "opportunities/opportunity_form.html",
        {"form": form, "title": f"Edit Job: {job.title}", "kind": "Job"},
    )


@role_required("company")
@require_POST
def toggle_job_status(request, pk):
    company = _get_company_for_user(request.user)
    job = get_object_or_404(Job, pk=pk, company=company)
    job.is_active = not job.is_active
    job.save(update_fields=["is_active", "updated_at"])
    state = "activated" if job.is_active else "paused"
    messages.info(request, f"Job '{job.title}' {state}.")
    return redirect("dashboard:company_dashboard")


@role_required("company")
def company_applications(request):
    """Smart ATS view for companies to rank, shortlist, and review applicants by Skill Match %."""
    company = _get_company_for_user(request.user)
    status_filter = request.GET.get("status", "")
    posting_filter = request.GET.get("posting", "")

    apps = (
        Application.objects.filter(Q(internship__company=company) | Q(job__company=company))
        .select_related("student__user", "internship", "job")
        .prefetch_related(
            "student__student_skills__skill",
            "internship__required_skills",
            "internship__preferred_skills",
            "job__required_skills",
            "job__preferred_skills",
        )
    )

    if status_filter:
        apps = apps.filter(status=status_filter)

    if posting_filter.startswith("internship-"):
        apps = apps.filter(internship_id=int(posting_filter.split("-")[1]))
    elif posting_filter.startswith("job-"):
        apps = apps.filter(job_id=int(posting_filter.split("-")[1]))

    ranked_rows = []
    for app in apps:
        match = compute_opportunity_match(app.student, app.opportunity)
        review_form = ApplicationReviewForm(instance=app)
        ranked_rows.append(
            {
                "application": app,
                "match": match,
                "review_form": review_form,
            }
        )

    ranked_rows.sort(
        key=lambda row: (row["match"]["score"], float(row["application"].student.cgpa)),
        reverse=True,
    )

    company_internships = company.internship_set.all()
    company_jobs = company.job_set.all()

    return render(
        request,
        "opportunities/company_applications.html",
        {
            "company": company,
            "ranked_rows": ranked_rows,
            "status_choices": Application.Status.choices,
            "selected_status": status_filter,
            "selected_posting": posting_filter,
            "company_internships": company_internships,
            "company_jobs": company_jobs,
        },
    )


@role_required("company")
@require_POST
def update_application_status(request, pk):
    """Update an applicant's review status, interview schedule, and remarks."""
    company = _get_company_for_user(request.user)
    app = get_object_or_404(
        Application.objects.filter(Q(internship__company=company) | Q(job__company=company)),
        pk=pk,
    )
    form = ApplicationReviewForm(request.POST, instance=app)
    if form.is_valid():
        updated = form.save()
        if updated.status == Application.Status.SELECTED:
            student = updated.student
            if updated.opportunity_type == Application.OpportunityType.JOB:
                student.placement_status = StudentProfile.PlacementStatus.PLACED
                student.save(update_fields=["placement_status"])
            elif student.placement_status == StudentProfile.PlacementStatus.SEEKING:
                student.placement_status = StudentProfile.PlacementStatus.INTERNING
                student.save(update_fields=["placement_status"])
        messages.success(
            request,
            f"Updated {updated.student.user.full_name}'s status to '{updated.get_status_display()}'.",
        )
    else:
        messages.error(request, "Invalid application update details.")

    next_url = request.POST.get("next")
    if next_url:
        return redirect(next_url)
    return redirect("opportunities:company_applications")


@login_required
def talent_search(request):
    """Allow Companies and Admins to discover students filtered by technical skills and CGPA."""
    if not (request.user.is_company or request.user.is_portal_admin):
        messages.error(request, "Talent discovery is available to Industry Partners and University Admins.")
        return redirect("dashboard:home")

    query = (request.GET.get("q") or "").strip()
    branch = (request.GET.get("branch") or "").strip()
    skill_id = (request.GET.get("skill") or "").strip()
    min_cgpa = (request.GET.get("min_cgpa") or "").strip()

    students = (
        StudentProfile.objects.select_related("user")
        .prefetch_related("student_skills__skill", "certifications")
        .all()
    )
    if query:
        students = students.filter(
            Q(user__full_name__icontains=query)
            | Q(roll_number__icontains=query)
            | Q(headline__icontains=query)
            | Q(student_skills__skill__name__icontains=query)
        ).distinct()
    if branch:
        students = students.filter(branch=branch)
    if skill_id.isdigit():
        students = students.filter(student_skills__skill_id=int(skill_id)).distinct()
    if min_cgpa:
        try:
            students = students.filter(cgpa__gte=float(min_cgpa))
        except ValueError:
            pass

    return render(
        request,
        "opportunities/talent_search.html",
        {
            "students": students,
            "skills": Skill.objects.all(),
            "branches": StudentProfile.BranchChoices.choices,
            "query": query,
            "selected_branch": branch,
            "selected_skill": skill_id,
            "min_cgpa": min_cgpa,
        },
    )
