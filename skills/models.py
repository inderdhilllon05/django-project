from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify


class Skill(models.Model):
    """Master catalog of technical and professional skills mapped across academia and industry."""

    class Category(models.TextChoices):
        BACKEND = "backend", "Backend & Frameworks"
        FRONTEND = "frontend", "Frontend & UI"
        DATA_AI = "data_ai", "Data Science & AI"
        CLOUD_DEVOPS = "cloud_devops", "Cloud & DevOps"
        DATABASE = "database", "Databases"
        MOBILE = "mobile", "Mobile Development"
        CORE_CS = "core_cs", "Core CS & Security"
        SOFT_SKILLS = "soft_skills", "Professional & Soft Skills"

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=95, unique=True, blank=True)
    category = models.CharField(
        max_length=25,
        choices=Category.choices,
        default=Category.BACKEND,
        db_index=True,
    )
    description = models.CharField(max_length=240, blank=True)
    demand_weight = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Industry demand weight from 1 (standard) to 5 (high priority).",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class StudentSkill(models.Model):
    """Maps a student to a technical skill with proficiency and experience metadata."""

    class Proficiency(models.IntegerChoices):
        BEGINNER = 1, "Beginner"
        INTERMEDIATE = 2, "Intermediate"
        ADVANCED = 3, "Advanced"
        EXPERT = 4, "Expert"

    student = models.ForeignKey(
        "profiles.StudentProfile",
        on_delete=models.CASCADE,
        related_name="student_skills",
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name="student_links",
    )
    proficiency = models.PositiveSmallIntegerField(
        choices=Proficiency.choices,
        default=Proficiency.INTERMEDIATE,
    )
    years_experience = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=0.5,
        validators=[MinValueValidator(0), MaxValueValidator(10)],
    )
    is_verified = models.BooleanField(default=False)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-proficiency", "skill__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "skill"],
                name="unique_student_skill",
            )
        ]

    @property
    def proficiency_percent(self) -> int:
        return int((self.proficiency / 4) * 100)

    def __str__(self) -> str:
        return f"{self.student.user.full_name} - {self.skill.name} ({self.get_proficiency_display()})"


class Certification(models.Model):
    """Academic or industry certifications earned by a student."""

    student = models.ForeignKey(
        "profiles.StudentProfile",
        on_delete=models.CASCADE,
        related_name="certifications",
    )
    title = models.CharField(max_length=150)
    issuing_organization = models.CharField(max_length=120)
    issue_date = models.DateField(null=True, blank=True)
    credential_id = models.CharField(max_length=100, blank=True)
    credential_url = models.URLField(blank=True)
    skills = models.ManyToManyField(Skill, blank=True, related_name="certifications")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-issue_date", "-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.issuing_organization})"
