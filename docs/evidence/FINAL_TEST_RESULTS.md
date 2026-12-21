# SafeSocket - Final Testing Evidence

Date: 21 December 2026

## Automated Backend Tests

Framework: pytest

Results:
- Tests executed: 27
- Passed: 27
- Failed: 0
- Warnings: 1 (Starlette deprecation warning)

Verified:
- Sensor reading validation and energy calculation
- Current limit configuration
- Fault detection and manual reset
- Unsafe reset rejection
- Offline detection
- Device API key security
- Administrator authentication
- Unauthorised dashboard API access
- Rejection of untrusted browser origins

## Cloud Security Tests

Deployment: AWS EC2
Domain: https://safesocket-project.duckdns.org

| Endpoint | Expected | Actual | Result |
| --- | --- | --- | --- |
| / | 200 | 200 | PASS |
| /api/readings | 401 | 401 | PASS |
| /api/settings | 401 | 401 | PASS |
| /api/auth/me | 401 | 401 | PASS |

All tests were performed without administrator authentication.

## MQTT Cloud Integration

The AWS MQTT publisher successfully transmitted simulated voltage
and current readings to the Mosquitto broker.

The MQTT consumer subscribed to safesocket/device1/readings and
forwarded sensor readings to the FastAPI backend.

Observed backend response: HTTP 200.

## Limitations

- Sensor readings are simulated rather than captured from physical hardware.
- The DuckDNS address is a free subdomain.
- HTTPS and endpoint testing do not constitute a complete penetration test.
