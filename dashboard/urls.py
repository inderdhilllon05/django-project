from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("dashboard/", views.home_redirect, name="home"),
    path("dashboard/student/", views.student_dashboard, name="student_dashboard"),
    path("dashboard/company/", views.company_dashboard, name="company_dashboard"),
    path("dashboard/admin/", views.admin_dashboard, name="admin_dashboard"),
    path(
        "dashboard/admin/company/<int:pk>/toggle/",
        views.admin_toggle_company_approval,
        name="admin_toggle_company",
    ),
    path(
        "dashboard/admin/opportunity/<str:opp_type>/<int:pk>/toggle/",
        views.admin_toggle_opportunity_approval,
        name="admin_toggle_opportunity",
    ),
    path(
        "dashboard/admin/user/<int:pk>/toggle/",
        views.admin_toggle_user_active,
        name="admin_toggle_user",
    ),
    path(
        "dashboard/admin/reports/placements.csv",
        views.export_placements_csv,
        name="export_placements_csv",
    ),
    path(
        "dashboard/admin/reports/skills.csv",
        views.export_skill_analytics_csv,
        name="export_skills_csv",
    ),
]
