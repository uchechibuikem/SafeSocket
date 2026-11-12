
import requests
import random
import time

# FastAPI endpoint
API_URL = "http://127.0.0.1:8000/readings"

print("SafeSocket simulator started!")

while True:
    # Generate random sensor measurements
    voltage = round(random.uniform(4.8, 5.1), 2)
    current = round(random.uniform(0.15, 0.45), 3)

    reading = {
        "voltage": voltage,
        "current": current
    }

    try:
        # Send measurements to FastAPI
        response = requests.post(
            API_URL,
            json=reading,
            timeout=5
        )

        response.raise_for_status()

        print("Reading sent:", reading)
        print("API response:", response.json())

    except requests.RequestException as error:
        print("Connection error:", error)

    # Wait 2 seconds before sending another reading
    time.sleep(2)
