from django.urls import path

from . import views

app_name = "profiles"

urlpatterns = [
    path("student/edit/", views.edit_student_profile, name="edit_student_profile"),
    path("company/edit/", views.edit_company_profile, name="edit_company_profile"),
    path("student/<int:pk>/", views.student_detail, name="student_detail"),
    path("student/<int:pk>/resume/", views.download_resume, name="download_resume"),
    path("companies/", views.company_directory, name="company_directory"),
    path("companies/<int:pk>/", views.company_detail, name="company_detail"),
]
