
import json
import os

import paho.mqtt.client as mqtt
import requests


BROKER = os.getenv("MQTT_BROKER", "127.0.0.1")
PORT = int(os.getenv("MQTT_PORT", "1883"))
TOPIC = "safesocket/device1/readings"

API_URL = os.getenv(
    "API_URL",
    "http://127.0.0.1:8000/readings"
)


USERNAME = os.environ["MQTT_USERNAME"]
PASSWORD = os.environ["MQTT_PASSWORD"]
DEVICE_API_KEY = os.environ["DEVICE_API_KEY"]

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        print("MQTT connection failed:", reason_code)
        return

    print("Connected to MQTT broker")

    client.subscribe(TOPIC, qos=1)
    print("Subscribed to:", TOPIC)


def on_message(client, userdata, message):
    try:
        payload = json.loads(
            message.payload.decode("utf-8")
        )

        if not isinstance(payload, dict):
            raise ValueError("Reading must be an object")

        reading = {
            "voltage": payload["voltage"],
            "current": payload["current"]
        }

        response = requests.post(
    API_URL,
    json=reading,
    headers={
        "X-Device-Key": DEVICE_API_KEY
    },
    timeout=5
)

        response.raise_for_status()

        print(
            "MQTT reading stored:",
            reading,
            "API response:",
            response.status_code
        )

    except (
        ValueError,
        KeyError,
        requests.RequestException
    ) as error:
        print("Failed to process reading:", error)


def main():
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="safesocket-api-consumer"
    )

    client.username_pw_set(USERNAME, PASSWORD)

    client.on_connect = on_connect
    client.on_message = on_message

    client.connect(BROKER, PORT, keepalive=60)

    print("SafeSocket MQTT consumer starting...")

    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("Consumer stopped")
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
