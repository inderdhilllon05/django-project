from django.contrib import admin

from .models import Certification, Skill, StudentSkill


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "demand_weight", "slug")
    list_filter = ("category", "demand_weight")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(StudentSkill)
class StudentSkillAdmin(admin.ModelAdmin):
    list_display = ("student", "skill", "proficiency", "years_experience", "is_verified")
    list_filter = ("proficiency", "is_verified", "skill__category")
    search_fields = ("student__user__full_name", "student__roll_number", "skill__name")


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ("title", "student", "issuing_organization", "issue_date")
    list_filter = ("issuing_organization",)
    search_fields = ("title", "student__user__full_name", "issuing_organization")
    filter_horizontal = ("skills",)
