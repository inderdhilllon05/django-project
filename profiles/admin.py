from django.contrib import admin

from .models import CompanyProfile, StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = (
        "roll_number",
        "user",
        "course",
        "branch",
        "semester",
        "cgpa",
        "placement_status",
    )
    list_filter = ("course", "branch", "placement_status", "graduation_year")
    search_fields = ("roll_number", "user__full_name", "user__email", "branch")


@admin.register(CompanyProfile)
class CompanyProfileAdmin(admin.ModelAdmin):
    list_display = ("company_name", "industry_type", "headquarters", "is_approved", "created_at")
    list_filter = ("industry_type", "is_approved")
    search_fields = ("company_name", "headquarters", "contact_email")
