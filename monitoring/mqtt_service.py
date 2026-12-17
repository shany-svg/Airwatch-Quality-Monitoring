"""MQTT integration placeholder for future ESP32 communication."""


def subscribe_topics(client, node_ids):
    for node_id in node_ids:
        client.subscribe(f"wsn/nodes/{node_id}/readings")
