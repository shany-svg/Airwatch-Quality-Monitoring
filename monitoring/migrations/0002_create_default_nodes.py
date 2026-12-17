from django.db import migrations
import secrets


def create_default_nodes(apps, schema_editor):
    SensorNode = apps.get_model("monitoring", "SensorNode")
    defaults = [
        ("NODE_001", "Classroom", "Classroom"),
        ("NODE_002", "Laboratory", "Laboratory"),
        ("NODE_003", "Office", "Office"),
    ]
    for node_id, node_name, location in defaults:
        SensorNode.objects.get_or_create(
            node_id=node_id,
            defaults={
                "node_name": node_name,
                "location": location,
                "description": "Default indoor air-quality sensor node.",
                "api_key": secrets.token_hex(32),
                "status": "Offline",
                "is_active": True,
            },
        )


def remove_default_nodes(apps, schema_editor):
    SensorNode = apps.get_model("monitoring", "SensorNode")
    SensorNode.objects.filter(node_id__in=["NODE_001", "NODE_002", "NODE_003"]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("monitoring", "0001_initial"),
    ]
    operations = [
        migrations.RunPython(create_default_nodes, remove_default_nodes),
    ]
