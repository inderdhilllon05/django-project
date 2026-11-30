from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class BaseOpportunity(models.Model):
    """Shared fields and lifecycle helpers for internships and full-time jobs."""

    class WorkMode(models.TextChoices):
        REMOTE = "remote", "Remote"
        ONSITE = "onsite", "On-Site"
        HYBRID = "hybrid", "Hybrid"

    company = models.ForeignKey(
        "profiles.CompanyProfile",
        on_delete=models.CASCADE,
    )
    title = models.CharField(max_length=160)
    description = models.TextField()
    responsibilities = models.TextField(blank=True)
    work_mode = models.CharField(
        max_length=20,
        choices=WorkMode.choices,
        default=WorkMode.HYBRID,
    )
    location = models.CharField(max_length=120, default="Bengaluru / Hybrid")
    min_cgpa = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=6.50,
        validators=[MinValueValidator(0), MaxValueValidator(10)],
    )
    eligible_branches = models.CharField(
        max_length=250,
        default="All Computing & Engineering Branches",
    )
    required_skills = models.ManyToManyField(
        "skills.Skill",
        related_name="%(class)s_required",
    )
    preferred_skills = models.ManyToManyField(
        "skills.Skill",
        blank=True,
        related_name="%(class)s_preferred",
    )
    openings = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(500)],
    )
    application_deadline = models.DateField(db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_approved = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]

    @property
    def is_expired(self) -> bool:
        return self.application_deadline < timezone.localdate()

    @property
    def is_open(self) -> bool:
        return (
            self.is_active
            and self.is_approved
            and self.company.is_approved
            and not self.is_expired
        )

    @property
    def days_left(self) -> int:
        return (self.application_deadline - timezone.localdate()).days


class Internship(BaseOpportunity):
    """Industry internship listing."""

    duration_months = models.PositiveSmallIntegerField(
        default=6,
        validators=[MinValueValidator(1), MaxValueValidator(24)],
    )
    stipend_per_month = models.PositiveIntegerField(
        default=20000,
        help_text="Monthly stipend in INR (0 for unpaid)",
    )
    ppo_possible = models.BooleanField(
        default=True,
        verbose_name="PPO Opportunity",
    )

    class Meta(BaseOpportunity.Meta):
        verbose_name = "Internship"
        verbose_name_plural = "Internships"

    @property
    def opportunity_type(self) -> str:
        return "internship"

    def __str__(self) -> str:
        return f"{self.title} - {self.company.company_name}"


class Job(BaseOpportunity):
    """Campus placement / full-time job listing."""

    class JobType(models.TextChoices):
        FULL_TIME = "full_time", "Full-Time Role"
        GRADUATE = "graduate", "Graduate Engineer Trainee"
        PPO = "ppo", "Pre-Placement Offer"

    job_type = models.CharField(
        max_length=20,
        choices=JobType.choices,
        default=JobType.FULL_TIME,
    )
    salary_lpa = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=8.00,
        validators=[MinValueValidator(1), MaxValueValidator(200)],
        help_text="Annual CTC in LPA",
    )
    experience_required = models.CharField(
        max_length=60,
        default="0-1 Years (Fresher)",
    )

    class Meta(BaseOpportunity.Meta):
        verbose_name = "Job"
        verbose_name_plural = "Jobs"

    @property
    def opportunity_type(self) -> str:
        return "job"

    def __str__(self) -> str:
        return f"{self.title} - {self.company.company_name}"


class Application(models.Model):
    """Tracks a student's application to either an Internship or a Job."""

    class OpportunityType(models.TextChoices):
        INTERNSHIP = "internship", "Internship"
        JOB = "job", "Job Placement"

    class Status(models.TextChoices):
        APPLIED = "applied", "Applied"
        UNDER_REVIEW = "under_review", "Under Review"
        SHORTLISTED = "shortlisted", "Shortlisted"
        INTERVIEW_SCHEDULED = "interview_scheduled", "Interview Scheduled"
        SELECTED = "selected", "Selected / Offered"
        REJECTED = "rejected", "Not Selected"
        WITHDRAWN = "withdrawn", "Withdrawn"

    student = models.ForeignKey(
        "profiles.StudentProfile",
        on_delete=models.CASCADE,
        related_name="applications",
    )
    opportunity_type = models.CharField(
        max_length=20,
        choices=OpportunityType.choices,
        db_index=True,
    )
    internship = models.ForeignKey(
        Internship,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="applications",
    )
    job = models.ForeignKey(
        Job,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="applications",
    )
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.APPLIED,
        db_index=True,
    )
    match_score_snapshot = models.PositiveSmallIntegerField(default=0)
    cover_note = models.TextField(blank=True)
    interview_date = models.DateTimeField(null=True, blank=True)
    company_remarks = models.TextField(blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-applied_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "internship"],
                condition=Q(internship__isnull=False),
                name="unique_student_internship_application",
            ),
            models.UniqueConstraint(
                fields=["student", "job"],
                condition=Q(job__isnull=False),
                name="unique_student_job_application",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(internship__isnull=False) & Q(job__isnull=True))
                    | (Q(internship__isnull=True) & Q(job__isnull=False))
                ),
                name="application_exactly_one_opportunity",
            ),
        ]

    def clean(self):
        if bool(self.internship_id) == bool(self.job_id):
            raise ValidationError("An application must target either an internship or a job.")

    def save(self, *args, **kwargs):
        if self.internship_id:
            self.opportunity_type = self.OpportunityType.INTERNSHIP
        elif self.job_id:
            self.opportunity_type = self.OpportunityType.JOB
        super().save(*args, **kwargs)

    @property
    def opportunity(self):
        return self.internship or self.job

    def __str__(self) -> str:
        target = self.opportunity
        return f"{self.student.user.full_name} -> {target}"
