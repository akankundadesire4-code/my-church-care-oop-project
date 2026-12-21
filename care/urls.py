from django.urls import path

from . import views

app_name = "care"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("cases/", views.case_list, name="case_list"),
    path("cases/new/", views.case_create, name="case_create"),
    path("cases/<int:pk>/", views.case_detail, name="case_detail"),
    path("reports/", views.report, name="report"),
    path("units/", views.unit_structure, name="unit_structure"),
    path("notifications/", views.notification_log, name="notification_log"),
]
