from django import forms
from django.utils.text import slugify

from .models import Certification, Skill, StudentSkill


class StudentSkillForm(forms.Form):
    """Add or update a student's technical skill with proficiency level."""

    skill = forms.ModelChoiceField(
        queryset=Skill.objects.all(),
        required=False,
        empty_label="-- Select from Skill Catalog --",
    )
    new_skill_name = forms.CharField(
        max_length=80,
        required=False,
        label="Or Add Custom Skill",
        widget=forms.TextInput(attrs={"placeholder": "e.g., FastAPI, Kubernetes, GraphQL"}),
    )
    new_skill_category = forms.ChoiceField(
        choices=Skill.Category.choices,
        required=False,
        label="Category (for custom skill)",
    )
    proficiency = forms.TypedChoiceField(
        choices=StudentSkill.Proficiency.choices,
        coerce=int,
        initial=StudentSkill.Proficiency.INTERMEDIATE,
    )
    years_experience = forms.DecimalField(
        max_digits=3,
        decimal_places=1,
        initial=0.5,
        min_value=0,
        max_value=10,
    )

    def clean(self):
        cleaned = super().clean()
        skill = cleaned.get("skill")
        custom_name = (cleaned.get("new_skill_name") or "").strip()
        if not skill and not custom_name:
            raise forms.ValidationError(
                "Please select a skill from the catalog or enter a custom skill name."
            )
        if not skill and custom_name:
            existing = Skill.objects.filter(name__iexact=custom_name).first()
            if existing:
                cleaned["skill"] = existing
            else:
                slug = slugify(custom_name)
                if not slug:
                    raise forms.ValidationError("Please enter a valid skill name.")
                cleaned["resolved_custom_name"] = custom_name
        return cleaned


class CertificationForm(forms.ModelForm):
    """Record a student certification and link verified technical skills."""

    class Meta:
        model = Certification
        fields = (
            "title",
            "issuing_organization",
            "issue_date",
            "credential_id",
            "credential_url",
            "skills",
        )
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "e.g., AWS Certified Cloud Practitioner"}),
            "issuing_organization": forms.TextInput(attrs={"placeholder": "e.g., Amazon Web Services / Coursera"}),
            "issue_date": forms.DateInput(attrs={"type": "date"}),
            "credential_id": forms.TextInput(attrs={"placeholder": "Optional certificate ID"}),
            "credential_url": forms.URLInput(attrs={"placeholder": "https://verify.example.com/..."}),
            "skills": forms.CheckboxSelectMultiple(),
        }


class SkillCatalogForm(forms.ModelForm):
    """Admin form to add or update master skills in the portal catalog."""

    class Meta:
        model = Skill
        fields = ("name", "category", "demand_weight", "description")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "e.g., Django REST Framework"}),
            "description": forms.TextInput(attrs={"placeholder": "Short description of where this skill applies"}),
        }
