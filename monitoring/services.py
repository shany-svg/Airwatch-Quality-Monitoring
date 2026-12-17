from django.utils import timezone
from .models import AlarmLog, SystemSetting


def calculate_air_quality_status(aqi, eco2, tvoc, settings=None, node=None):
    settings = settings or SystemSetting.objects.first() or SystemSetting()
    aqi_dangerous = node.aqi_dangerous if node else 4
    aqi_warning = node.aqi_warning if node else settings.aqi_warning
    eco2_warning = node.eco2_warning if node else settings.eco2_warning
    eco2_dangerous = node.eco2_dangerous if node else settings.eco2_dangerous
    tvoc_warning = node.tvoc_warning if node else settings.tvoc_warning
    tvoc_dangerous = node.tvoc_dangerous if node else settings.tvoc_dangerous
    if aqi >= aqi_dangerous or eco2 > eco2_dangerous or tvoc > tvoc_dangerous:
        return "DANGEROUS"
    if aqi >= aqi_warning or eco2 >= eco2_warning or tvoc >= tvoc_warning:
        return "WARNING"
    return "NORMAL"


def create_alarm(sensor_node, alarm_type, message, sensor_value, severity="WARNING"):
    existing = AlarmLog.objects.filter(
        sensor_node=sensor_node,
        alarm_type=alarm_type,
        is_resolved=False,
    ).first()
    if existing:
        return existing
    return AlarmLog.objects.create(
        sensor_node=sensor_node,
        alarm_type=alarm_type,
        message=message,
        sensor_value=str(sensor_value),
        severity=severity,
    )


def process_reading_alarms(reading):
    node = reading.sensor_node
    thresholds = node

    if reading.aqi >= thresholds.aqi_dangerous:
        create_alarm(node, "Dangerous AQI", "The air-quality reading is in the dangerous range.", reading.aqi, "DANGEROUS")
    if reading.eco2 > thresholds.eco2_dangerous:
        create_alarm(node, "High eCO2", "eCO2 exceeded the dangerous threshold.", reading.eco2, "DANGEROUS")
    if reading.tvoc > thresholds.tvoc_dangerous:
        create_alarm(node, "High TVOC", "TVOC exceeded the dangerous threshold.", reading.tvoc, "DANGEROUS")
    if reading.temperature > thresholds.temperature_high:
        create_alarm(node, "High temperature", "Temperature exceeded the configured limit.", reading.temperature, "WARNING")
    if reading.temperature < thresholds.temperature_low:
        create_alarm(node, "Low temperature", "Temperature fell below the configured limit.", reading.temperature, "WARNING")
    if reading.humidity > thresholds.humidity_high:
        create_alarm(node, "High humidity", "Humidity exceeded the configured limit.", reading.humidity, "WARNING")
    if reading.humidity < thresholds.humidity_low:
        create_alarm(node, "Low humidity", "Humidity fell below the configured limit.", reading.humidity, "WARNING")


def process_heartbeat(node):
    node.last_seen = timezone.now()
    node.status = "Online"
    node.save(update_fields=["last_seen", "status", "updated_at"])
