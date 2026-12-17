from django.contrib import admin
from .models import AlarmLog, SensorNode, SensorReading, SystemSetting


@admin.register(SensorNode)
class SensorNodeAdmin(admin.ModelAdmin):
    list_display = ("node_id", "node_name", "location", "status", "is_active", "last_seen", "temperature_low", "temperature_high")
    list_filter = ("status", "is_active")
    search_fields = ("node_id", "node_name", "location")
    readonly_fields = ("api_key", "created_at", "updated_at")
    fieldsets = (
        ("Node details", {"fields": ("node_id", "node_name", "location", "description", "status", "is_active", "api_key")}),
        ("Temperature and humidity", {"fields": ("temperature_low", "temperature_high", "humidity_low", "humidity_high")}),
        ("Air quality thresholds", {"fields": ("aqi_warning", "aqi_dangerous", "eco2_warning", "eco2_dangerous", "tvoc_warning", "tvoc_dangerous")}),
        ("Timestamps", {"fields": ("last_seen", "created_at", "updated_at")}),
    )


@admin.register(SensorReading)
class SensorReadingAdmin(admin.ModelAdmin):
    list_display = ("sensor_node", "temperature", "humidity", "aqi", "eco2", "tvoc", "air_quality_status", "recorded_at")
    list_filter = ("air_quality_status", "is_simulated", "sensor_node")
    search_fields = ("sensor_node__node_id", "sensor_node__location")
    date_hierarchy = "recorded_at"
    readonly_fields = ("recorded_at",)


@admin.register(AlarmLog)
class AlarmLogAdmin(admin.ModelAdmin):
    list_display = ("sensor_node", "alarm_type", "severity", "is_resolved", "created_at")
    list_filter = ("severity", "is_resolved", "alarm_type")
    search_fields = ("sensor_node__node_id", "message")
    date_hierarchy = "created_at"


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = ("aqi_warning", "eco2_warning", "tvoc_warning", "offline_timeout")

# Register your models here.
