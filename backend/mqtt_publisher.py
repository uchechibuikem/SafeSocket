
import json
import os
import random
import time

import paho.mqtt.client as mqtt


BROKER = os.getenv("MQTT_BROKER", "127.0.0.1")
PORT = 1883
TOPIC = "safesocket/device1/readings"

USERNAME = os.environ["MQTT_USERNAME"]
PASSWORD = os.environ["MQTT_PASSWORD"]


def main():
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="safesocket-simulator"
    )

    client.username_pw_set(USERNAME, PASSWORD)

    client.connect(BROKER, PORT, keepalive=60)
    client.loop_start()

    print("SafeSocket MQTT publisher started")

    try:
        while True:
            reading = {
                "voltage": round(
                    random.uniform(4.8, 5.1), 2
                ),
                "current": round(
                    random.uniform(0.15, 0.45), 3
                )
            }

            message = json.dumps(reading)

            result = client.publish(
                TOPIC,
                payload=message,
                qos=1,
                retain=False
            )

            result.wait_for_publish()

            if result.rc != mqtt.MQTT_ERR_SUCCESS:
                raise RuntimeError(
                    f"MQTT publish failed: {result.rc}"
                )

            print("Published:", reading)
            time.sleep(2)

    except KeyboardInterrupt:
        print("Publisher stopped")

    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
