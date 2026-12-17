from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
import secrets


class SensorNode(models.Model):
    STATUS_CHOICES = [
        ("Online", "Online"),
        ("Warning", "Warning"),
        ("Offline", "Offline"),
    ]
    node_id = models.CharField(max_length=50, unique=True)
    node_name = models.CharField(max_length=100)
    location = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    temperature_low = models.FloatField(default=16, validators=[MinValueValidator(-40), MaxValueValidator(85)])
    temperature_high = models.FloatField(default=35, validators=[MinValueValidator(-40), MaxValueValidator(85)])
    humidity_low = models.FloatField(default=30, validators=[MinValueValidator(0), MaxValueValidator(100)])
    humidity_high = models.FloatField(default=70, validators=[MinValueValidator(0), MaxValueValidator(100)])
    aqi_warning = models.IntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(5)])
    aqi_dangerous = models.IntegerField(default=4, validators=[MinValueValidator(1), MaxValueValidator(5)])
    eco2_warning = models.IntegerField(default=1000, validators=[MinValueValidator(0)])
    eco2_dangerous = models.IntegerField(default=1500, validators=[MinValueValidator(0)])
    tvoc_warning = models.IntegerField(default=300, validators=[MinValueValidator(0)])
    tvoc_dangerous = models.IntegerField(default=600, validators=[MinValueValidator(0)])
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="Offline")
    is_active = models.BooleanField(default=True)
    api_key = models.CharField(max_length=64, unique=True, editable=False)
    last_seen = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["node_id"]

    def clean(self):
        super().clean()
        if self.temperature_low >= self.temperature_high:
            raise ValidationError({"temperature_high": "High temperature must be greater than low temperature."})
        if self.humidity_low >= self.humidity_high:
            raise ValidationError({"humidity_high": "High humidity must be greater than low humidity."})
        for warning_field, dangerous_field, label in (
            ("aqi_warning", "aqi_dangerous", "AQI"),
            ("eco2_warning", "eco2_dangerous", "eCO2"),
            ("tvoc_warning", "tvoc_dangerous", "TVOC"),
        ):
            if getattr(self, warning_field) >= getattr(self, dangerous_field):
                raise ValidationError({dangerous_field: f"Dangerous {label} threshold must be greater than its warning threshold."})

    def save(self, *args, **kwargs):
        if not self.api_key:
            self.api_key = secrets.token_hex(32)
        super().save(*args, **kwargs)

    def communication_status(self):
        if not self.last_seen:
            return "Offline"
        seconds = (timezone.now() - self.last_seen).total_seconds()
        settings = SystemSetting.objects.first()
        offline_timeout = settings.offline_timeout if settings else 300
        if seconds <= 60:
            return "Online"
        if seconds <= offline_timeout:
            return "Warning"
        return "Offline"

    def __str__(self):
        return f"{self.node_name} ({self.node_id})"


class SensorReading(models.Model):
    STATUS_CHOICES = [
        ("NORMAL", "Normal"),
        ("WARNING", "Warning"),
        ("DANGEROUS", "Dangerous"),
    ]
    sensor_node = models.ForeignKey(SensorNode, on_delete=models.CASCADE, related_name="readings")
    temperature = models.FloatField(validators=[MinValueValidator(-40), MaxValueValidator(85)])
    humidity = models.FloatField(validators=[MinValueValidator(0), MaxValueValidator(100)])
    aqi = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    eco2 = models.IntegerField(validators=[MinValueValidator(0)])
    tvoc = models.IntegerField(validators=[MinValueValidator(0)])
    air_quality_status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)
    is_simulated = models.BooleanField(default=False)

    class Meta:
        ordering = ["-recorded_at"]

    def __str__(self):
        return f"{self.sensor_node.node_id} @ {self.recorded_at}"


class AlarmLog(models.Model):
    SEVERITY_CHOICES = [
        ("INFO", "Info"),
        ("WARNING", "Warning"),
        ("DANGEROUS", "Dangerous"),
    ]
    sensor_node = models.ForeignKey(SensorNode, on_delete=models.CASCADE, related_name="alarms")
    alarm_type = models.CharField(max_length=100)
    message = models.TextField()
    sensor_value = models.CharField(max_length=100, blank=True)
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["is_resolved", "-created_at"]


class SystemSetting(models.Model):
    aqi_warning = models.IntegerField(default=3)
    eco2_warning = models.IntegerField(default=1000)
    eco2_dangerous = models.IntegerField(default=1500)
    tvoc_warning = models.IntegerField(default=300)
    tvoc_dangerous = models.IntegerField(default=600)
    temperature_high = models.FloatField(default=35)
    temperature_low = models.FloatField(default=16)
    humidity_high = models.FloatField(default=70)
    humidity_low = models.FloatField(default=30)
    offline_timeout = models.IntegerField(default=300)
    dashboard_refresh_interval = models.IntegerField(default=5)

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


# Create your models here.
