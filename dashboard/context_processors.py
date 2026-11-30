def portal_context(request):
    """Provide global portal metadata and unread/pending badge counts across templates."""
    context = {
        "portal_title": "SkillBridge | Academia–Industry Collaboration Portal",
        "portal_course": "INT253 — Web Development in Python Using Django",
    }
    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        if user.is_portal_admin:
            from opportunities.models import Internship, Job
            from profiles.models import CompanyProfile

            context["pending_approvals_count"] = (
                CompanyProfile.objects.filter(is_approved=False).count()
                + Internship.objects.filter(is_approved=False).count()
                + Job.objects.filter(is_approved=False).count()
            )
    return context
