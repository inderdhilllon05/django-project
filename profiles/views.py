from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import role_required
from skills.services import compute_student_readiness
from .forms import CompanyProfileForm, StudentProfileForm
from .models import CompanyProfile, StudentProfile


@role_required("student")
def edit_student_profile(request):
    """Allow a student to edit academic details, links, and upload a PDF resume."""
    profile, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={"roll_number": f"TEMP-{request.user.id}"},
    )
    if request.method == "POST":
        had_new_resume = "resume" in request.FILES
        form = StudentProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            updated = form.save(commit=False)
            if had_new_resume:
                updated.resume_updated_at = timezone.now()
            updated.save()
            # Persist user full_name/phone via form.save() logic
            form.save()
            messages.success(request, "Student profile and resume updated successfully.")
            return redirect("profiles:edit_student_profile")
        messages.error(request, "Could not save profile. Please check the errors below.")
    else:
        form = StudentProfileForm(instance=profile)

    return render(
        request,
        "profiles/student_profile_form.html",
        {"form": form, "profile": profile},
    )


@role_required("company")
def edit_company_profile(request):
    """Allow an industry partner to update their company profile."""
    profile, _ = CompanyProfile.objects.get_or_create(
        user=request.user,
        defaults={
            "company_name": request.user.full_name or request.user.username,
            "contact_person": request.user.full_name,
            "contact_email": request.user.email,
        },
    )
    if request.method == "POST":
        form = CompanyProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Company profile updated successfully.")
            return redirect("profiles:edit_company_profile")
        messages.error(request, "Please correct the highlighted errors.")
    else:
        form = CompanyProfileForm(instance=profile)

    return render(
        request,
        "profiles/company_profile_form.html",
        {"form": form, "profile": profile},
    )


@login_required
def student_detail(request, pk):
    """View a student's academic portfolio, verified skills, and readiness breakdown."""
    student = get_object_or_404(
        StudentProfile.objects.select_related("user").prefetch_related(
            "student_skills__skill", "certifications__skills"
        ),
        pk=pk,
    )
    is_owner = request.user.is_student and getattr(request.user, "student_profile", None) == student
    if not (is_owner or request.user.is_company or request.user.is_portal_admin):
        messages.error(request, "You are not authorized to view another student's private profile.")
        return redirect("dashboard:home")

    readiness = compute_student_readiness(student)
    return render(
        request,
        "profiles/student_detail.html",
        {
            "student": student,
            "readiness": readiness,
            "is_owner": is_owner,
        },
    )


@login_required
def download_resume(request, pk):
    """Serve a student's PDF resume only to the student, verified companies, or admins."""
    student = get_object_or_404(StudentProfile, pk=pk)
    is_owner = request.user.is_student and getattr(request.user, "student_profile", None) == student
    if not (is_owner or request.user.is_company or request.user.is_portal_admin):
        messages.error(request, "Unauthorized resume access.")
        return redirect("dashboard:home")

    if not student.resume:
        raise Http404("No resume uploaded for this student.")

    try:
        file_handle = student.resume.open("rb")
    except FileNotFoundError as exc:
        raise Http404("Resume file not found on server.") from exc

    safe_name = f"{student.roll_number}_Resume.pdf"
    return FileResponse(
        file_handle,
        as_attachment=False,
        filename=safe_name,
        content_type="application/pdf",
    )


@login_required
def company_directory(request):
    """List verified industry partners collaborating with the university."""
    companies = CompanyProfile.objects.filter(is_approved=True).order_by("company_name")
    query = (request.GET.get("q") or "").strip()
    industry = (request.GET.get("industry") or "").strip()
    if query:
        companies = companies.filter(company_name__icontains=query)
    if industry:
        companies = companies.filter(industry_type=industry)

    return render(
        request,
        "profiles/company_directory.html",
        {
            "companies": companies,
            "industries": CompanyProfile.IndustryChoices.choices,
            "query": query,
            "selected_industry": industry,
        },
    )


@login_required
def company_detail(request, pk):
    """Display a company's profile and its open internships and placement jobs."""
    company = get_object_or_404(CompanyProfile, pk=pk)
    today = timezone.localdate()
    internships = company.internship_set.filter(
        is_active=True, is_approved=True, application_deadline__gte=today
    ).prefetch_related("required_skills")
    jobs = company.job_set.filter(
        is_active=True, is_approved=True, application_deadline__gte=today
    ).prefetch_related("required_skills")

    return render(
        request,
        "profiles/company_detail.html",
        {
            "company": company,
            "internships": internships,
            "jobs": jobs,
        },
    )
