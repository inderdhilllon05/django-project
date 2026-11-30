from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom user supporting Student, Company, and University Administrator roles."""

    class Role(models.TextChoices):
        STUDENT = "student", "Student"
        COMPANY = "company", "Company / Industry"
        ADMIN = "admin", "Administrator / University"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.STUDENT,
        db_index=True,
    )
    full_name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["-date_joined"]

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        if not self.full_name:
            combined = f"{self.first_name} {self.last_name}".strip()
            self.full_name = combined or self.username
        super().save(*args, **kwargs)

    @property
    def is_student(self) -> bool:
        return self.role == self.Role.STUDENT

    @property
    def is_company(self) -> bool:
        return self.role == self.Role.COMPANY

    @property
    def is_portal_admin(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser or self.is_staff

    def __str__(self) -> str:
        return f"{self.full_name} ({self.get_role_display()})"
