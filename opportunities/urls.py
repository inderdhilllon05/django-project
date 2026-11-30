from django.urls import path

from . import views

app_name = "opportunities"

urlpatterns = [
    path("", views.opportunity_list, name="list"),
    path("internships/<int:pk>/", views.internship_detail, name="internship_detail"),
    path("jobs/<int:pk>/", views.job_detail, name="job_detail"),
    path("internships/<int:pk>/apply/", views.apply_internship, name="apply_internship"),
    path("jobs/<int:pk>/apply/", views.apply_job, name="apply_job"),
    path("applications/", views.my_applications, name="my_applications"),
    path("applications/<int:pk>/withdraw/", views.withdraw_application, name="withdraw_application"),
    path("company/internships/new/", views.create_internship, name="create_internship"),
    path("company/internships/<int:pk>/edit/", views.edit_internship, name="edit_internship"),
    path("company/internships/<int:pk>/toggle/", views.toggle_internship_status, name="toggle_internship"),
    path("company/jobs/new/", views.create_job, name="create_job"),
    path("company/jobs/<int:pk>/edit/", views.edit_job, name="edit_job"),
    path("company/jobs/<int:pk>/toggle/", views.toggle_job_status, name="toggle_job"),
    path("company/applications/", views.company_applications, name="company_applications"),
    path("company/applications/<int:pk>/review/", views.update_application_status, name="review_application"),
    path("talent/", views.talent_search, name="talent_search"),
]
