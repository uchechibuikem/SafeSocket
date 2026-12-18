# SafeSocket — MQTT Integration Test

**Date:** 18 December 2026  
**Branch:** `feat/mqtt-integration`  
**Test Type:** Local MQTT integration verification

## Objective

Verify that SafeSocket can transmit simulated electrical readings using MQTT and process them through the FastAPI backend.

## Test Environment

- Python MQTT publisher using Paho MQTT
- Eclipse Mosquitto MQTT broker running in Docker
- Python MQTT consumer running in Docker
- FastAPI backend
- SQLite database

## Test Procedure

1. Started SafeSocket services using Docker Compose.
2. Verified that the backend, frontend, Mosquitto broker and MQTT consumer were running.
3. Confirmed that the consumer authenticated with Mosquitto and subscribed to `safesocket/device1/readings`.
4. Started the Python MQTT publisher.
5. Generated simulated voltage and current readings every two seconds.
6. Inspected MQTT consumer logs to confirm successful forwarding to FastAPI.

## Results

| Test | Result |
|---|---|
| Docker services running | Pass |
| MQTT consumer authentication | Pass |
| Subscription to readings topic | Pass |
| Publisher transmitting readings | Pass |
| Consumer receiving readings | Pass |
| FastAPI returning HTTP 200 | Pass |
| Independent SQLite data verification | Pending |
| Frontend displaying updated readings | Pending |

## Evidence

The MQTT consumer logs reported successful processing of incoming readings, including:

```text
MQTT reading stored: {'voltage': 4.91, 'current': 0.218} API response: 200
MQTT reading stored: {'voltage': 4.88, 'current': 0.167} API response: 200
MQTT reading stored: {'voltage': 5.08, 'current': 0.162} API response: 200
```

## Known Issues

- Mosquitto reports file permission and ownership warnings for the password and ACL files.
- MQTT communication does not yet use TLS encryption.
- Authentication and access controls for the web API still require implementation.
- Full browser-based dashboard verification is pending.

## Conclusion

The local MQTT publish-subscribe integration was successfully demonstrated. The Python publisher transmitted simulated readings to Mosquitto, and the authenticated consumer forwarded them to FastAPI, receiving successful HTTP 200 responses.

Additional testing is required to independently verify database persistence and frontend display.
