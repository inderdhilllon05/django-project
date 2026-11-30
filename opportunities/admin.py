from django.contrib import admin

from .models import Application, Internship, Job


@admin.register(Internship)
class InternshipAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "company",
        "work_mode",
        "duration_months",
        "stipend_per_month",
        "application_deadline",
        "is_active",
        "is_approved",
    )
    list_filter = ("work_mode", "is_active", "is_approved", "ppo_possible")
    search_fields = ("title", "company__company_name", "location")
    filter_horizontal = ("required_skills", "preferred_skills")


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "company",
        "job_type",
        "salary_lpa",
        "application_deadline",
        "is_active",
        "is_approved",
    )
    list_filter = ("job_type", "work_mode", "is_active", "is_approved")
    search_fields = ("title", "company__company_name", "location")
    filter_horizontal = ("required_skills", "preferred_skills")


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "opportunity_type",
        "internship",
        "job",
        "status",
        "match_score_snapshot",
        "applied_at",
    )
    list_filter = ("opportunity_type", "status")
    search_fields = (
        "student__user__full_name",
        "student__roll_number",
        "internship__title",
        "job__title",
    )
