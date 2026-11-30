from django.urls import path

from . import views

app_name = "skills"

urlpatterns = [
    path("matrix/", views.skill_matrix_view, name="matrix"),
    path("matrix/remove/<int:pk>/", views.remove_student_skill, name="remove_skill"),
    path("certifications/delete/<int:pk>/", views.delete_certification, name="delete_certification"),
    path("gap-analyzer/", views.skill_gap_explorer, name="gap_explorer"),
    path("analytics/", views.campus_skill_analytics_view, name="campus_analytics"),
    path("catalog/add/", views.admin_add_skill, name="admin_add_skill"),
]
