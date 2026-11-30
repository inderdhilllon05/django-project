from django import forms
from django.utils import timezone

from skills.models import Skill
from .models import Application, Internship, Job


class BaseOpportunityForm(forms.ModelForm):
    """Shared validation and clean skill selection widgets for Internships and Jobs."""

    required_skills = forms.ModelMultipleChoiceField(
        queryset=Skill.objects.all(),
        widget=forms.CheckboxSelectMultiple(),
        help_text="Select core required technical skills.",
    )
    preferred_skills = forms.ModelMultipleChoiceField(
        queryset=Skill.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
        help_text="Optional bonus skills.",
    )

    def clean_application_deadline(self):
        deadline = self.cleaned_data["application_deadline"]
        if not self.instance.pk and deadline < timezone.localdate():
            raise forms.ValidationError("Application deadline cannot be in the past.")
        return deadline


class InternshipForm(BaseOpportunityForm):
    """Form for companies to create or edit an internship posting."""

    class Meta:
        model = Internship
        fields = (
            "title",
            "work_mode",
            "location",
            "duration_months",
            "stipend_per_month",
            "ppo_possible",
            "min_cgpa",
            "eligible_branches",
            "openings",
            "application_deadline",
            "description",
            "responsibilities",
            "required_skills",
            "preferred_skills",
            "is_active",
        )
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g., Django Backend Engineering Intern"}),
            "application_deadline": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 4}),
            "responsibilities": forms.Textarea(attrs={"rows": 3}),
        }


class JobForm(BaseOpportunityForm):
    """Form for companies to create or edit a full-time placement job posting."""

    class Meta:
        model = Job
        fields = (
            "title",
            "job_type",
            "work_mode",
            "location",
            "salary_lpa",
            "experience_required",
            "min_cgpa",
            "eligible_branches",
            "openings",
            "application_deadline",
            "description",
            "responsibilities",
            "required_skills",
            "preferred_skills",
            "is_active",
        )
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g., Junior Python & Cloud Engineer"}),
            "application_deadline": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 4}),
            "responsibilities": forms.Textarea(attrs={"rows": 3}),
        }


class ApplicationForm(forms.ModelForm):
    """Form for students to submit an application with an optional cover note."""

    class Meta:
        model = Application
        fields = ("cover_note",)
        widgets = {
            "cover_note": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Briefly highlight relevant projects, skills, and why you fit this role...",
                }
            )
        }


class ApplicationReviewForm(forms.ModelForm):
    """Form for companies to shortlist, schedule interviews, and record remarks."""

    class Meta:
        model = Application
        fields = ("status", "interview_date", "company_remarks")
        widgets = {
            "interview_date": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "company_remarks": forms.Textarea(
                attrs={"rows": 2, "placeholder": "Optional feedback or interview link/room..."}
            ),
        }
