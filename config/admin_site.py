from django.contrib.admin import AdminSite
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group, User

from monitoring.admin import AlarmLogAdmin, SensorNodeAdmin, SensorReadingAdmin, SystemSettingAdmin
from monitoring.models import AlarmLog, SensorNode, SensorReading, SystemSetting


class AirWatchAdminSite(AdminSite):
    site_header = "AirWatch Administration"
    site_title = "AirWatch Admin"
    index_title = "Control Center"

    def each_context(self, request):
        context = super().each_context(request)
        context["airwatch_admin_theme"] = True
        return context


styled_admin_site = AirWatchAdminSite(name="styled_admin")
styled_admin_site.register(User, UserAdmin)
styled_admin_site.register(Group, GroupAdmin)
styled_admin_site.register(SensorNode, SensorNodeAdmin)
styled_admin_site.register(SensorReading, SensorReadingAdmin)
styled_admin_site.register(AlarmLog, AlarmLogAdmin)
styled_admin_site.register(SystemSetting, SystemSettingAdmin)
