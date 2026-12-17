from datetime import timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.forms import model_to_dict
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from api.serializers import SensorReadingSerializer
from .forms import SensorNodeForm
from .models import AlarmLog, SensorNode, SensorReading
from .services import calculate_air_quality_status, create_alarm
class MonitoringTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("viewer", password="StrongPass123!")
        self.node, _ = SensorNode.objects.get_or_create(
            node_id="NODE_001",
            defaults={"node_name": "Classroom", "location": "Room 1"},
        )

    def test_login_required(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_login(self):
        self.assertTrue(self.client.login(username="viewer", password="StrongPass123!"))
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_live_endpoint(self):
        self.assertTrue(self.client.login(username="viewer", password="StrongPass123!"))
        response = self.client.get(reverse("dashboard_live"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("nodes", response.json())
        self.assertIn("chart", response.json())

    def test_reading_validation_and_status(self):
        reading = SensorReading(
            sensor_node=self.node, temperature=25, humidity=50,
            aqi=4, eco2=1600, tvoc=700,
            air_quality_status=calculate_air_quality_status(4, 1600, 700),
        )
        reading.full_clean()
        reading.save()
        self.assertEqual(reading.air_quality_status, "DANGEROUS")

    def test_duplicate_alarm_prevention(self):
        first = create_alarm(self.node, "High TVOC", "High", "700", "DANGEROUS")
        second = create_alarm(self.node, "High TVOC", "High", "710", "DANGEROUS")
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(AlarmLog.objects.filter(sensor_node=self.node, alarm_type="High TVOC", is_resolved=False).count(), 1)

    def test_api_key_reading_submission(self):
        client = APIClient()
        response = client.post(
            reverse("api_readings"),
            {"node_id": self.node.node_id, "temperature": 24, "humidity": 50, "aqi": 2, "eco2": 700, "tvoc": 150},
            format="json",
            HTTP_X_API_KEY=self.node.api_key,
        )
        self.assertEqual(response.status_code, 201)

    def test_api_rejects_missing_credentials(self):
        client = APIClient()
        response = client.post(
            reverse("api_readings"),
            {"node_id": self.node.node_id, "temperature": 24, "humidity": 50, "aqi": 2, "eco2": 700, "tvoc": 150},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_api_returns_node_specific_configuration(self):
        client = APIClient()
        response = client.get(
            reverse("api_node_config", args=[self.node.node_id]),
            HTTP_X_API_KEY=self.node.api_key,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["thresholds"]["temperature_low"], self.node.temperature_low)
        self.assertEqual(response.data["thresholds"]["eco2_dangerous"], self.node.eco2_dangerous)

    def test_api_configuration_rejects_invalid_key(self):
        response = APIClient().get(
            reverse("api_node_config", args=[self.node.node_id]),
            HTTP_X_API_KEY="wrong-key",
        )
        self.assertEqual(response.status_code, 401)

    def test_air_quality_uses_node_specific_limits(self):
        self.node.eco2_warning = 700
        self.node.eco2_dangerous = 900
        self.node.save()
        status = calculate_air_quality_status(2, 850, 100, node=self.node)
        self.assertEqual(status, "WARNING")
        status = calculate_air_quality_status(2, 901, 100, node=self.node)
        self.assertEqual(status, "DANGEROUS")

    def test_node_form_rejects_inverted_thresholds(self):
        values = model_to_dict(self.node)
        values.update({
            "temperature_low": 30,
            "temperature_high": 20,
            "humidity_low": 30,
            "humidity_high": 70,
            "aqi_warning": 3,
            "aqi_dangerous": 4,
            "eco2_warning": 1000,
            "eco2_dangerous": 1500,
            "tvoc_warning": 300,
            "tvoc_dangerous": 600,
        })
        form = SensorNodeForm(values, instance=self.node)
        self.assertFalse(form.is_valid())
        self.assertIn("temperature_high", form.errors)

    def test_administrator_can_add_a_node_from_settings(self):
        admin = User.objects.create_superuser("admin", password="StrongPass123!")
        self.client.force_login(admin)
        settings_response = self.client.get(reverse("settings"))
        self.assertEqual(settings_response.status_code, 200)
        self.assertContains(settings_response, reverse("node_create"))

        response = self.client.post(reverse("node_create"), {
            "node_id": "NODE_004",
            "node_name": "Storage Room",
            "location": "Storage",
            "description": "",
            "is_active": "on",
            "temperature_low": "14",
            "temperature_high": "28",
            "humidity_low": "25",
            "humidity_high": "65",
            "aqi_warning": "3",
            "aqi_dangerous": "4",
            "eco2_warning": "800",
            "eco2_dangerous": "1200",
            "tvoc_warning": "250",
            "tvoc_dangerous": "500",
        })
        self.assertEqual(response.status_code, 302)
        node = SensorNode.objects.get(node_id="NODE_004")
        self.assertEqual(node.temperature_high, 28)
        self.assertEqual(len(node.api_key), 64)

    def test_administrator_can_delete_a_node_from_settings(self):
        admin = User.objects.create_superuser("nodeadmin", password="StrongPass123!")
        self.client.force_login(admin)
        delete_url = reverse("node_delete", args=[self.node.pk])

        settings_response = self.client.get(reverse("settings"))
        self.assertContains(settings_response, delete_url)

        SensorReading.objects.create(
            sensor_node=self.node, temperature=24, humidity=50, aqi=2,
            eco2=700, tvoc=150, air_quality_status="NORMAL",
        )
        create_alarm(self.node, "Test alarm", "Test", "1")
        confirm_response = self.client.get(delete_url)
        self.assertContains(confirm_response, "sensor readings and alarms")

        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse("node_list"))
        self.assertFalse(SensorNode.objects.filter(pk=self.node.pk).exists())
        self.assertFalse(SensorReading.objects.filter(sensor_node_id=self.node.pk).exists())
        self.assertFalse(AlarmLog.objects.filter(sensor_node_id=self.node.pk).exists())

    def test_styled_admin_is_separate_and_keeps_default_admin_available(self):
        admin = User.objects.create_superuser("styledadmin", password="StrongPass123!")
        self.client.force_login(admin)

        styled_response = self.client.get(reverse("styled_admin:index"))
        self.assertEqual(styled_response.status_code, 200)
        self.assertContains(styled_response, "/static/css/admin-theme.css")
        self.assertContains(styled_response, reverse("styled_admin:monitoring_sensornode_changelist"))

        node_list_response = self.client.get(
            reverse("styled_admin:monitoring_sensornode_changelist")
        )
        self.assertEqual(node_list_response.status_code, 200)
        self.assertContains(node_list_response, "/static/css/admin-theme.css")

        default_response = self.client.get(reverse("admin:index"))
        self.assertEqual(default_response.status_code, 200)
        self.assertNotContains(default_response, "/static/css/admin-theme.css")

    def test_node_reading_submission_uses_node_limits(self):
        self.node.eco2_warning = 700
        self.node.eco2_dangerous = 900
        self.node.save()
        serializer = SensorReadingSerializer(data={
            "node_id": self.node.node_id,
            "temperature": 24,
            "humidity": 50,
            "aqi": 2,
            "eco2": 850,
            "tvoc": 150,
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        reading = serializer.save()
        self.assertEqual(reading.air_quality_status, "WARNING")

    def test_reading_rejects_invalid_values(self):
        reading = SensorReading(
            sensor_node=self.node,
            temperature=100,
            humidity=101,
            aqi=6,
            eco2=-1,
            tvoc=-1,
            air_quality_status="NORMAL",
        )
        with self.assertRaises(ValidationError):
            reading.full_clean()

    def test_node_status_boundaries(self):
        self.node.last_seen = timezone.now()
        self.assertEqual(self.node.communication_status(), "Online")
        self.node.last_seen = timezone.now() - timedelta(seconds=120)
        self.assertEqual(self.node.communication_status(), "Warning")
        self.node.last_seen = timezone.now() - timedelta(seconds=301)
        self.assertEqual(self.node.communication_status(), "Offline")

    def test_csv_export(self):
        SensorReading.objects.create(
            sensor_node=self.node, temperature=25, humidity=50, aqi=2,
            eco2=700, tvoc=150, air_quality_status="NORMAL", is_simulated=True,
        )
        self.client.login(username="viewer", password="StrongPass123!")
        response = self.client.get(reverse("sensor_history"), {"export": "csv"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn(b"NODE_001", response.content)

    def test_pdf_report_export(self):
        self.client.login(username="viewer", password="StrongPass123!")
        response = self.client.get(reverse("reports"), {"export": "pdf"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_simulator_creates_three_nodes_and_readings(self):
        call_command("simulate_sensor_data")
        self.assertEqual(SensorNode.objects.filter(node_id__in=["NODE_001", "NODE_002", "NODE_003"]).count(), 3)
        self.assertTrue(SensorReading.objects.filter(is_simulated=True).count() >= 3)
