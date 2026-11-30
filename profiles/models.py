from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def validate_resume_pdf(file):
    """Validate that uploaded resumes are valid PDF files within the configured size limit."""
    max_size = getattr(settings, "MAX_RESUME_SIZE_BYTES", 5 * 1024 * 1024)
    ext = Path(file.name).suffix.lower()
    if ext != ".pdf":
        raise ValidationError("Only PDF resumes (.pdf) are supported.")
    if file.size > max_size:
        max_mb = max_size // (1024 * 1024)
        raise ValidationError(f"Resume file size must not exceed {max_mb} MB.")

    # Verify PDF magic header when reading newly uploaded streams.
    pos = file.tell() if hasattr(file, "tell") else None
    try:
        header = file.read(5)
        if header and not header.startswith(b"%PDF"):
            raise ValidationError("Uploaded file is not a valid PDF document.")
    finally:
        if pos is not None and hasattr(file, "seek"):
            file.seek(pos)


class StudentProfile(models.Model):
    """Academic, resume, and placement profile for a student user."""

    class CourseChoices(models.TextChoices):
        BTECH = "B.Tech", "B.Tech"
        MTECH = "M.Tech", "M.Tech"
        BCA = "BCA", "BCA"
        MCA = "MCA", "MCA"
        BSC = "B.Sc", "B.Sc"
        MBA = "MBA", "MBA"

    class BranchChoices(models.TextChoices):
        CSE = "Computer Science & Engineering", "Computer Science & Engineering"
        AI_ML = "AI & Machine Learning", "AI & Machine Learning"
        DATA_SCIENCE = "Data Science & Analytics", "Data Science & Analytics"
        IT = "Information Technology", "Information Technology"
        CLOUD = "Cloud Computing & DevOps", "Cloud Computing & DevOps"
        CYBER = "Cyber Security", "Cyber Security"
        ECE = "Electronics & Communication", "Electronics & Communication"

    class PlacementStatus(models.TextChoices):
        SEEKING = "seeking", "Actively Seeking"
        INTERNING = "interning", "Currently Interning"
        PLACED = "placed", "Placed"
        HIGHER_STUDIES = "higher_studies", "Higher Studies"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="student_profile",
    )
    roll_number = models.CharField(max_length=30, unique=True)
    course = models.CharField(
        max_length=30,
        choices=CourseChoices.choices,
        default=CourseChoices.BTECH,
    )
    branch = models.CharField(
        max_length=60,
        choices=BranchChoices.choices,
        default=BranchChoices.CSE,
    )
    semester = models.PositiveSmallIntegerField(
        default=6,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
    )
    graduation_year = models.PositiveSmallIntegerField(
        default=2027,
        validators=[MinValueValidator(2020), MaxValueValidator(2035)],
    )
    cgpa = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=7.50,
        validators=[MinValueValidator(0), MaxValueValidator(10)],
    )
    headline = models.CharField(max_length=160, blank=True)
    bio = models.TextField(blank=True)
    github_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    portfolio_url = models.URLField(blank=True)
    resume = models.FileField(
        upload_to="resumes/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_resume_pdf],
    )
    resume_updated_at = models.DateTimeField(null=True, blank=True)
    placement_status = models.CharField(
        max_length=20,
        choices=PlacementStatus.choices,
        default=PlacementStatus.SEEKING,
        db_index=True,
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-cgpa", "roll_number"]

    @property
    def resume_filename(self) -> str:
        return Path(self.resume.name).name if self.resume else ""

    @property
    def profile_completeness(self) -> int:
        checks = [
            bool(self.roll_number and not self.roll_number.startswith("TEMP-")),
            bool(self.headline),
            bool(self.bio),
            bool(self.cgpa and self.cgpa > 0),
            self.student_skills.count() >= 3,
            bool(self.resume),
            bool(self.github_url or self.linkedin_url),
            self.certifications.exists(),
        ]
        return int(round((sum(checks) / len(checks)) * 100))

    def __str__(self) -> str:
        return f"{self.user.full_name} ({self.roll_number})"


class CompanyProfile(models.Model):
    """Organization profile for industry partners posting internships and jobs."""

    class IndustryChoices(models.TextChoices):
        SOFTWARE = "Software & SaaS", "Software & SaaS"
        AI_DATA = "AI & Data Science", "AI & Data Science"
        FINTECH = "FinTech & Banking", "FinTech & Banking"
        CLOUD = "Cloud & Infrastructure", "Cloud & Infrastructure"
        ECOMMERCE = "E-Commerce & Retail", "E-Commerce & Retail"
        CONSULTING = "IT Consulting & Services", "IT Consulting & Services"
        CORE_ENG = "Core Engineering", "Core Engineering"
        EDTECH = "EdTech", "EdTech"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company_profile",
    )
    company_name = models.CharField(max_length=150, unique=True)
    industry_type = models.CharField(
        max_length=40,
        choices=IndustryChoices.choices,
        default=IndustryChoices.SOFTWARE,
    )
    website = models.URLField(blank=True)
    headquarters = models.CharField(max_length=120, blank=True)
    company_size = models.CharField(
        max_length=40,
        blank=True,
        help_text="e.g., 50-200 employees",
    )
    contact_person = models.CharField(max_length=120, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)
    is_approved = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["company_name"]

    def __str__(self) -> str:
        return self.company_name
