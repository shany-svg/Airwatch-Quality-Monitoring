from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("live/dashboard/", views.dashboard_live, name="dashboard_live"),
    path("nodes/", views.node_list, name="node_list"),
    path("nodes/add/", views.node_create, name="node_create"),
    path("nodes/<int:pk>/edit/", views.node_edit, name="node_edit"),
    path("nodes/<int:pk>/delete/", views.node_delete, name="node_delete"),
    path("nodes/<int:pk>/", views.node_detail, name="node_detail"),
    path("history/", views.sensor_history, name="sensor_history"),
    path("alarms/", views.alarm_list, name="alarm_list"),
    path("alarms/<int:pk>/resolve/", views.resolve_alarm, name="resolve_alarm"),
    path("reports/", views.reports, name="reports"),
    path("settings/", views.settings, name="settings"),
]
