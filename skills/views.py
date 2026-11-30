from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from profiles.models import StudentProfile
from .forms import CertificationForm, SkillCatalogForm, StudentSkillForm
from .models import Certification, Skill, StudentSkill
from .services import compute_campus_skill_analytics, compute_student_readiness


@role_required("student")
def skill_matrix_view(request):
    """Manage student skills, certifications, and inspect personal skill readiness."""
    student, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={"roll_number": f"TEMP-{request.user.id}"},
    )
    skill_form = StudentSkillForm()
    cert_form = CertificationForm()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_skill":
            skill_form = StudentSkillForm(request.POST)
            if skill_form.is_valid():
                skill_obj = skill_form.cleaned_data.get("skill")
                if not skill_obj:
                    custom_name = skill_form.cleaned_data["resolved_custom_name"]
                    category = skill_form.cleaned_data.get("new_skill_category") or Skill.Category.BACKEND
                    skill_obj, _ = Skill.objects.get_or_create(
                        slug=slugify(custom_name),
                        defaults={
                            "name": custom_name,
                            "category": category,
                            "demand_weight": 3,
                        },
                    )
                _, created = StudentSkill.objects.update_or_create(
                    student=student,
                    skill=skill_obj,
                    defaults={
                        "proficiency": skill_form.cleaned_data["proficiency"],
                        "years_experience": skill_form.cleaned_data["years_experience"],
                    },
                )
                msg = f"Added '{skill_obj.name}' to your skill matrix." if created else f"Updated proficiency for '{skill_obj.name}'."
                messages.success(request, msg)
                return redirect("skills:matrix")
            messages.error(request, "Please fix the skill form errors.")

        elif action == "add_cert":
            cert_form = CertificationForm(request.POST)
            if cert_form.is_valid():
                with transaction.atomic():
                    cert = cert_form.save(commit=False)
                    cert.student = student
                    cert.save()
                    cert_form.save_m2m()
                    for linked_skill in cert.skills.all():
                        link, _ = StudentSkill.objects.get_or_create(
                            student=student,
                            skill=linked_skill,
                            defaults={"proficiency": StudentSkill.Proficiency.INTERMEDIATE},
                        )
                        if not link.is_verified:
                            link.is_verified = True
                            link.save(update_fields=["is_verified"])
                messages.success(
                    request,
                    f"Certification '{cert.title}' saved and linked skills verified.",
                )
                return redirect("skills:matrix")
            messages.error(request, "Please check the certification form details.")

    student_skills = student.student_skills.select_related("skill").all()
    certifications = student.certifications.prefetch_related("skills").all()
    readiness = compute_student_readiness(student)

    return render(
        request,
        "skills/skill_matrix.html",
        {
            "student": student,
            "skill_form": skill_form,
            "cert_form": cert_form,
            "student_skills": student_skills,
            "certifications": certifications,
            "readiness": readiness,
        },
    )


@role_required("student")
@require_POST
def remove_student_skill(request, pk):
    """Remove a skill from the logged-in student's skill matrix."""
    student = request.user.student_profile
    link = get_object_or_404(StudentSkill, pk=pk, student=student)
    skill_name = link.skill.name
    link.delete()
    messages.info(request, f"Removed '{skill_name}' from your skills.")
    return redirect("skills:matrix")


@role_required("student")
@require_POST
def delete_certification(request, pk):
    """Delete a student certification record."""
    student = request.user.student_profile
    cert = get_object_or_404(Certification, pk=pk, student=student)
    title = cert.title
    cert.delete()
    messages.info(request, f"Certification '{title}' deleted.")
    return redirect("skills:matrix")


@role_required("student")
def skill_gap_explorer(request):
    """Interactive Skill Gap Analyzer comparing student skills against all live opportunities."""
    student, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={"roll_number": f"TEMP-{request.user.id}"},
    )
    readiness = compute_student_readiness(student)
    filter_mode = request.GET.get("filter", "all")

    from opportunities.models import Internship, Job
    from django.utils import timezone
    from .services import compute_opportunity_match, _student_skill_map

    today = timezone.localdate()
    skill_map = _student_skill_map(student)
    internships = list(
        Internship.objects.filter(
            is_active=True, is_approved=True, company__is_approved=True, application_deadline__gte=today
        )
        .select_related("company")
        .prefetch_related("required_skills", "preferred_skills")
    )
    jobs = list(
        Job.objects.filter(
            is_active=True, is_approved=True, company__is_approved=True, application_deadline__gte=today
        )
        .select_related("company")
        .prefetch_related("required_skills", "preferred_skills")
    )

    analyzed = []
    for opp in internships + jobs:
        match = compute_opportunity_match(student, opp, skill_map=skill_map)
        if filter_mode == "ready" and match["score"] < 60:
            continue
        if filter_mode == "gap" and not match["missing_required"]:
            continue
        analyzed.append({"opportunity": opp, "match": match})

    analyzed.sort(key=lambda item: item["match"]["score"], reverse=True)

    return render(
        request,
        "skills/skill_gap_explorer.html",
        {
            "student": student,
            "readiness": readiness,
            "analyzed": analyzed,
            "filter_mode": filter_mode,
        },
    )


@login_required
def campus_skill_analytics_view(request):
    """Display industry skill demand vs campus student supply analytics."""
    rows = compute_campus_skill_analytics()
    top_shortages = [r for r in rows if r["status"] == "Skill Shortage"][:5]
    return render(
        request,
        "skills/campus_analytics.html",
        {
            "analytics_rows": rows,
            "top_shortages": top_shortages,
        },
    )


@role_required("admin")
@require_POST
def admin_add_skill(request):
    """Allow University Admins to add new skills to the master catalog."""
    form = SkillCatalogForm(request.POST)
    if form.is_valid():
        skill = form.save()
        messages.success(request, f"Skill '{skill.name}' added to catalog.")
    else:
        messages.error(request, "Could not add skill. Ensure the skill name is unique.")
    return redirect("dashboard:admin_dashboard")
