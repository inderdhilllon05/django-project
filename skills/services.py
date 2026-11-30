from collections import Counter
from decimal import Decimal

from django.db.models import Count
from django.utils import timezone

from opportunities.models import Internship, Job
from skills.models import Skill, StudentSkill


def _student_skill_map(student_profile) -> dict[int, StudentSkill]:
    """Return {skill_id: StudentSkill} for quick matching without N+1 queries."""
    if not student_profile:
        return {}
    links = student_profile.student_skills.select_related("skill").all()
    return {link.skill_id: link for link in links}


def compute_opportunity_match(student_profile, opportunity, skill_map=None) -> dict:
    """
    Compute weighted skill match %, eligibility, and skill gap breakdown
    between a student profile and an Internship or Job.
    """
    if skill_map is None:
        skill_map = _student_skill_map(student_profile)

    required = list(opportunity.required_skills.all())
    preferred = list(opportunity.preferred_skills.all())

    matched_required = []
    missing_required = []
    req_points = 0.0
    req_max = 0.0

    for skill in required:
        weight = float(skill.demand_weight or 3)
        req_max += weight
        link = skill_map.get(skill.id)
        if link:
            # Proficiency 1..4 scales from 0.70 to 1.00; certification adds verification bonus.
            prof_factor = 0.65 + (0.0875 * link.proficiency)
            if link.is_verified:
                prof_factor = min(1.0, prof_factor + 0.10)
            req_points += weight * min(1.0, prof_factor)
            matched_required.append(
                {
                    "skill": skill,
                    "proficiency": link.proficiency,
                    "proficiency_label": link.get_proficiency_display(),
                    "verified": link.is_verified,
                }
            )
        else:
            missing_required.append(skill)

    matched_preferred = []
    missing_preferred = []
    pref_points = 0.0
    pref_max = float(len(preferred))

    for skill in preferred:
        link = skill_map.get(skill.id)
        if link:
            pref_points += 0.75 + (0.0625 * link.proficiency)
            matched_preferred.append(skill)
        else:
            missing_preferred.append(skill)

    if req_max > 0 and pref_max > 0:
        raw_score = ((req_points / req_max) * 0.80 + (pref_points / pref_max) * 0.20) * 100
    elif req_max > 0:
        raw_score = (req_points / req_max) * 100
    elif pref_max > 0:
        raw_score = (pref_points / pref_max) * 100
    else:
        raw_score = 100.0

    score = max(0, min(100, int(round(raw_score))))
    cgpa_eligible = bool(
        student_profile
        and Decimal(str(student_profile.cgpa)) >= Decimal(str(opportunity.min_cgpa))
    )

    if score >= 80:
        label, tone = "Excellent Match", "emerald"
    elif score >= 60:
        label, tone = "Strong Match", "indigo"
    elif score >= 35:
        label, tone = "Moderate Match", "amber"
    else:
        label, tone = "Skill Gap", "rose"

    return {
        "score": score,
        "label": label,
        "tone": tone,
        "matched_required": matched_required,
        "missing_required": missing_required,
        "matched_preferred": matched_preferred,
        "missing_preferred": missing_preferred,
        "cgpa_eligible": cgpa_eligible,
        "total_required": len(required),
        "matched_required_count": len(matched_required),
    }


def compute_student_readiness(student_profile) -> dict:
    """
    Calculate overall Industry Readiness Score and prioritized skill-gap recommendations
    against all currently open internships and placement jobs.
    """
    skill_map = _student_skill_map(student_profile)
    today = timezone.localdate()

    open_internships = list(
        Internship.objects.filter(
            is_active=True,
            is_approved=True,
            company__is_approved=True,
            application_deadline__gte=today,
        )
        .select_related("company")
        .prefetch_related("required_skills", "preferred_skills")
    )
    open_jobs = list(
        Job.objects.filter(
            is_active=True,
            is_approved=True,
            company__is_approved=True,
            application_deadline__gte=today,
        )
        .select_related("company")
        .prefetch_related("required_skills", "preferred_skills")
    )
    all_opportunities = open_internships + open_jobs

    opportunity_matches = []
    missing_counter = Counter()
    skill_lookup = {}

    for opp in all_opportunities:
        match = compute_opportunity_match(student_profile, opp, skill_map=skill_map)
        opportunity_matches.append({"opportunity": opp, "match": match})
        for skill in match["missing_required"]:
            missing_counter[skill.id] += 1
            skill_lookup[skill.id] = skill

    opportunity_matches.sort(key=lambda item: item["match"]["score"], reverse=True)

    avg_top_match = 0
    if opportunity_matches:
        top_slice = opportunity_matches[:5]
        avg_top_match = sum(item["match"]["score"] for item in top_slice) / len(top_slice)
    elif skill_map:
        avg_top_match = min(100, len(skill_map) * 15)

    profile_pct = student_profile.profile_completeness
    cgpa_pct = min(100.0, float(student_profile.cgpa) * 10.0)
    cert_pct = min(100.0, student_profile.certifications.count() * 35.0)

    readiness_score = int(
        round(
            profile_pct * 0.25
            + avg_top_match * 0.45
            + cgpa_pct * 0.15
            + cert_pct * 0.15
        )
    )
    readiness_score = max(0, min(100, readiness_score))

    recommended_skills = []
    for skill_id, unlock_count in missing_counter.most_common(6):
        recommended_skills.append(
            {
                "skill": skill_lookup[skill_id],
                "unlock_count": unlock_count,
            }
        )

    return {
        "readiness_score": readiness_score,
        "profile_pct": profile_pct,
        "avg_top_match": int(round(avg_top_match)),
        "top_matches": opportunity_matches[:6],
        "recommended_skills": recommended_skills,
        "total_open_opportunities": len(all_opportunities),
    }


def compute_campus_skill_analytics() -> list[dict]:
    """
    Compare industry skill demand (active internships & jobs) against student skill supply.
    Used by University Admins and Industry Partners for curriculum & hiring insights.
    """
    today = timezone.localdate()
    skills = list(
        Skill.objects.annotate(
            student_count=Count("student_links", distinct=True),
        ).order_by("-demand_weight", "name")
    )

    internship_counts = Counter()
    for skill_id in (
        Internship.objects.filter(
            is_active=True,
            is_approved=True,
            application_deadline__gte=today,
        )
        .values_list("required_skills__id", flat=True)
    ):
        if skill_id:
            internship_counts[skill_id] += 1

    job_counts = Counter()
    for skill_id in (
        Job.objects.filter(
            is_active=True,
            is_approved=True,
            application_deadline__gte=today,
        )
        .values_list("required_skills__id", flat=True)
    ):
        if skill_id:
            job_counts[skill_id] += 1

    rows = []
    for skill in skills:
        demand = internship_counts[skill.id] + job_counts[skill.id]
        supply = skill.student_count
        if demand == 0 and supply == 0:
            continue
        if demand > supply:
            status, tone = "Skill Shortage", "rose"
        elif demand > 0 and supply >= demand * 2:
            status, tone = "Talent Surplus", "emerald"
        else:
            status, tone = "Balanced", "indigo"

        rows.append(
            {
                "skill": skill,
                "demand_count": demand,
                "supply_count": supply,
                "internship_demand": internship_counts[skill.id],
                "job_demand": job_counts[skill.id],
                "status": status,
                "tone": tone,
            }
        )

    rows.sort(key=lambda r: (r["demand_count"], r["supply_count"]), reverse=True)
    return rows
