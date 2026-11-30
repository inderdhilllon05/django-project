from django import forms

from .models import CompanyProfile, StudentProfile


class StudentProfileForm(forms.ModelForm):
    """Form for students to manage academic details, career links, and PDF resume."""

    full_name = forms.CharField(max_length=150)
    phone = forms.CharField(max_length=20, required=False)

    class Meta:
        model = StudentProfile
        fields = (
            "roll_number",
            "course",
            "branch",
            "semester",
            "graduation_year",
            "cgpa",
            "placement_status",
            "headline",
            "bio",
            "github_url",
            "linkedin_url",
            "portfolio_url",
            "resume",
        )
        widgets = {
            "headline": forms.TextInput(
                attrs={"placeholder": "e.g., Full-Stack Python & Django Developer | AI Enthusiast"}
            ),
            "bio": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Summarize your projects, coursework, and target internship/placement roles...",
                }
            ),
            "github_url": forms.URLInput(attrs={"placeholder": "https://github.com/username"}),
            "linkedin_url": forms.URLInput(attrs={"placeholder": "https://linkedin.com/in/username"}),
            "portfolio_url": forms.URLInput(attrs={"placeholder": "https://yourportfolio.dev"}),
            "resume": forms.ClearableFileInput(attrs={"accept": ".pdf,application/pdf"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user_id:
            self.fields["full_name"].initial = self.instance.user.full_name
            self.fields["phone"].initial = self.instance.user.phone

    def save(self, commit=True):
        profile = super().save(commit=False)
        user = profile.user
        user.full_name = self.cleaned_data["full_name"].strip()
        user.phone = self.cleaned_data.get("phone", "").strip()
        if commit:
            user.save(update_fields=["full_name", "phone"])
            profile.save()
        return profile


class CompanyProfileForm(forms.ModelForm):
    """Form for industry partners to maintain organization & recruitment contact details."""

    class Meta:
        model = CompanyProfile
        fields = (
            "company_name",
            "industry_type",
            "website",
            "headquarters",
            "company_size",
            "contact_person",
            "contact_email",
            "contact_phone",
            "description",
        )
        widgets = {
            "website": forms.URLInput(attrs={"placeholder": "https://company.com"}),
            "headquarters": forms.TextInput(attrs={"placeholder": "e.g., Bengaluru, Karnataka"}),
            "company_size": forms.TextInput(attrs={"placeholder": "e.g., 200-500 employees"}),
            "description": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Describe your engineering culture, tech stack, and campus hiring programs...",
                }
            ),
        }
