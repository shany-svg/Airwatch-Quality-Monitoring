import random
import time

from django.core.management.base import BaseCommand
from django.utils import timezone

from monitoring.models import SensorNode, SensorReading, SystemSetting
from monitoring.services import calculate_air_quality_status, process_reading_alarms


class Command(BaseCommand):
    help = "Generate simulated indoor air-quality readings"

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=float, default=0)

    def handle(self, *args, **options):
        SystemSetting.objects.get_or_create(pk=1)
        defaults = [
            ("NODE_001", "Classroom", "Classroom"),
            ("NODE_002", "Laboratory", "Laboratory"),
            ("NODE_003", "Office", "Office"),
        ]
        nodes = []
        for node_id, node_name, location in defaults:
            node, _ = SensorNode.objects.get_or_create(
                node_id=node_id,
                defaults={"node_name": node_name, "location": location},
            )
            nodes.append(node)

        interval = options["interval"]
        while True:
            for node in nodes:
                dangerous_event = random.random() < 0.08
                warning_event = random.random() < 0.18
                if dangerous_event:
                    temperature = random.uniform(36, 42)
                    humidity = random.uniform(72, 88)
                    aqi = random.choice([4, 5])
                    eco2 = random.randint(1550, 2100)
                    tvoc = random.randint(610, 900)
                elif warning_event:
                    temperature = random.uniform(31, 35)
                    humidity = random.uniform(68, 74)
                    aqi = random.choice([2, 3])
                    eco2 = random.randint(1000, 1500)
                    tvoc = random.randint(300, 600)
                else:
                    temperature = random.uniform(20, 29)
                    humidity = random.uniform(35, 68)
                    aqi = random.choice([1, 1, 2])
                    eco2 = random.randint(400, 990)
                    tvoc = random.randint(50, 299)
                status = calculate_air_quality_status(aqi, eco2, tvoc, node=node)
                reading = SensorReading.objects.create(
                    sensor_node=node,
                    temperature=round(temperature, 1),
                    humidity=round(humidity, 1),
                    aqi=aqi,
                    eco2=eco2,
                    tvoc=tvoc,
                    air_quality_status=status,
                    is_simulated=True,
                    recorded_at=timezone.now(),
                )
                node.last_seen = timezone.now()
                node.status = "Online"
                node.save(update_fields=["last_seen", "status", "updated_at"])
                process_reading_alarms(reading)
                self.stdout.write(f"{node.node_id}: {status} ({reading.recorded_at})")
            if interval <= 0:
                break
            time.sleep(interval)
