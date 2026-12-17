from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_roles(sender, **kwargs):
    if sender.name != "accounts":
        return
    from django.contrib.auth.models import Group, Permission
    administrator, _ = Group.objects.get_or_create(name="Administrator")
    staff, _ = Group.objects.get_or_create(name="Staff")
    viewer, _ = Group.objects.get_or_create(name="Viewer")

    all_app_permissions = Permission.objects.filter(
        content_type__app_label__in=["monitoring", "accounts", "auth"]
    )
    administrator.permissions.set(all_app_permissions)

    staff.permissions.set(
        Permission.objects.filter(
            content_type__app_label="monitoring",
            codename__in=[
                "view_sensornode", "view_sensorreading", "view_alarmlog",
                "change_alarmlog",
            ],
        )
    )
    viewer.permissions.set(
        Permission.objects.filter(
            content_type__app_label="monitoring",
            codename__in=["view_sensornode", "view_sensorreading", "view_alarmlog"],
        )
    )


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self):
        post_migrate.connect(create_roles)
