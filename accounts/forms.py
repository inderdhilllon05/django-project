from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import transaction

from profiles.models import CompanyProfile, StudentProfile
from .models import User


class PortalRegistrationForm(UserCreationForm):
    """Role-aware registration form for Students and Industry Partners."""

    ROLE_CHOICES = (
        (User.Role.STUDENT, "Student"),
        (User.Role.COMPANY, "Company / Industry Partner"),
    )

    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        widget=forms.RadioSelect(attrs={"class": "role-radio"}),
        initial=User.Role.STUDENT,
    )
    full_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"placeholder": "e.g., Sanjeet Mandal or Priya Sharma"}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"placeholder": "you@university.edu or hr@company.com"}),
    )
    phone = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "+91 98765 43210"}),
    )
    roll_number = forms.CharField(
        max_length=30,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "e.g., 12300693 (for Students)"}),
    )
    branch = forms.ChoiceField(
        choices=StudentProfile.BranchChoices.choices,
        required=False,
    )
    company_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "e.g., Acme Cloud Labs Pvt. Ltd."}),
    )
    industry_type = forms.ChoiceField(
        choices=CompanyProfile.IndustryChoices.choices,
        required=False,
    )

    class Meta:
        model = User
        fields = ("role", "full_name", "username", "email", "phone", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        if role == User.Role.STUDENT:
            roll = (cleaned.get("roll_number") or "").strip()
            if not roll:
                self.add_error("roll_number", "University roll/registration number is required for students.")
            elif StudentProfile.objects.filter(roll_number__iexact=roll).exists():
                self.add_error("roll_number", "A student with this roll number is already registered.")
        elif role == User.Role.COMPANY:
            cname = (cleaned.get("company_name") or "").strip()
            if not cname:
                self.add_error("company_name", "Company name is required for industry accounts.")
            elif CompanyProfile.objects.filter(company_name__iexact=cname).exists():
                self.add_error("company_name", "This company name is already registered.")
        return cleaned

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.full_name = self.cleaned_data["full_name"].strip()
        user.phone = self.cleaned_data.get("phone", "").strip()
        user.role = self.cleaned_data["role"]
        parts = user.full_name.split(None, 1)
        user.first_name = parts[0]
        user.last_name = parts[1] if len(parts) > 1 else ""

        if commit:
            user.save()
            if user.role == User.Role.STUDENT:
                StudentProfile.objects.create(
                    user=user,
                    roll_number=self.cleaned_data["roll_number"].strip(),
                    branch=self.cleaned_data.get("branch") or StudentProfile.BranchChoices.CSE,
                )
            elif user.role == User.Role.COMPANY:
                CompanyProfile.objects.create(
                    user=user,
                    company_name=self.cleaned_data["company_name"].strip(),
                    industry_type=self.cleaned_data.get("industry_type")
                    or CompanyProfile.IndustryChoices.SOFTWARE,
                    contact_person=user.full_name,
                    contact_email=user.email,
                    contact_phone=user.phone,
                )
        return user


class PortalLoginForm(AuthenticationForm):
    """Allows signing in with either username or email address."""

    username = forms.CharField(
        label="Username or Email",
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "placeholder": "Enter your username or email",
            }
        ),
    )

    def clean(self):
        identifier = (self.cleaned_data.get("username") or "").strip()
        password = self.cleaned_data.get("password")

        if identifier and password:
            lookup_username = identifier
            if "@" in identifier:
                matched_user = User.objects.filter(email__iexact=identifier).first()
                if matched_user:
                    lookup_username = matched_user.username

            self.user_cache = authenticate(
                self.request,
                username=lookup_username,
                password=password,
            )
            if self.user_cache is None:
                raise self.get_invalid_login_error()
            self.confirm_login_allowed(self.user_cache)

        return self.cleaned_data
