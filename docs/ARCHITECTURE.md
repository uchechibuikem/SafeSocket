# SafeSocket - System Architecture

**Project:** SafeSocket IoT Electrical Monitoring System  
**Deployment:** AWS EC2, Ubuntu, Docker Compose  
**Website:** https://safesocket-project.duckdns.org  
**Architecture:** MQTT publish-subscribe, REST API and HTTPS web interface

## 1. Architecture Overview

SafeSocket is an IoT electrical monitoring prototype that receives simulated
voltage and current measurements, calculates power and energy consumption,
detects unsafe current levels, and presents monitoring information through
a secured web dashboard.

The production application runs on an AWS EC2 Ubuntu server using Docker
Compose. The prototype uses a software simulator rather than physical
electrical sensing and switching hardware.

## 2. System Architecture Diagram

```mermaid
flowchart TB
    USER["Web browser"]

    subgraph AWS["AWS EC2 - Ubuntu Server"]
        direction TB

        subgraph WEB["Public web access"]
            CADDY["Caddy - HTTPS reverse proxy"]
            NGINX["Nginx - HTML, CSS and JavaScript"]
        end

        subgraph API["Application layer"]
            FASTAPI["FastAPI - authentication, readings and safety logic"]
            DB[("SQLite - readings, alerts, settings and device state")]
        end

        subgraph MQTT["Private MQTT messaging"]
            SIM["Python sensor simulator"]
            BROKER["Mosquitto MQTT broker"]
            CONSUMER["Python MQTT consumer"]
        end

        SIM -->|"Publish readings - MQTT QoS 1"| BROKER
        BROKER -->|"Subscribe to readings topic"| CONSUMER
        CONSUMER -->|"POST /readings with device API key"| FASTAPI
        FASTAPI <-->|"Read and write"| DB
        CADDY -->|"Web pages"| NGINX
        CADDY -->|"API requests - /api/*"| FASTAPI
    end

    USER <-->|"HTTPS port 443"| CADDY
```

All six application services run inside the Docker Compose deployment.
SQLite is a database file used by FastAPI rather than a separate container.

## 3. Component Responsibilities

| Component | Technology | Responsibility |
| --- | --- | --- |
| Sensor simulator | Python, Paho MQTT | Generates simulated voltage and current readings |
| MQTT broker | Eclipse Mosquitto | Routes messages between the publisher and consumer |
| MQTT consumer | Python | Subscribes to readings and forwards them to FastAPI |
| Backend | FastAPI | Validates readings, calculates power/energy, manages faults, and provides REST endpoints |
| Database | SQLite | Stores sensor readings, alerts, settings and device state |
| Frontend | HTML, CSS, JavaScript, Nginx | Displays monitoring data and administrator controls |
| Reverse proxy | Caddy | Handles public HTTPS and routes frontend/API requests |
| Cloud host | AWS EC2, Ubuntu | Hosts the Docker Compose deployment |

## 4. Sensor Data Flow

1. The Python simulator generates voltage and current readings.
2. The publisher authenticates with Mosquitto.
3. Readings are published to safesocket/device1/readings.
4. The MQTT consumer receives messages using its own credentials.
5. The consumer sends HTTP POST requests to the internal FastAPI backend.
6. FastAPI verifies the X-Device-Key header and validates the reading.
7. The backend calculates power and cumulative energy consumption.
8. Readings, fault alerts and device state are persisted in SQLite.
9. An authenticated browser retrieves monitoring information using HTTPS.

The simulation uses software-generated measurements. It does not claim
to measure live mains electricity or physically disconnect power.

## 5. Browser and API Routing

Caddy serves the public HTTPS endpoint:

https://safesocket-project.duckdns.org

Requests are routed as follows:

| Request | Destination |
| --- | --- |
| /login.html | Nginx frontend |
| /index.html | Nginx frontend |
| /history.html | Nginx frontend |
| /safety.html | Nginx frontend |
| /settings.html | Nginx frontend |
| /diagnostics.html | Nginx frontend |
| /api/readings | FastAPI /readings |
| /api/settings | FastAPI /settings |
| /api/auth/login | FastAPI /auth/login |

Caddy strips the /api prefix before forwarding API requests.
The browser uses HTTPS while the internal Docker services communicate
over their private network.

## 6. Security Architecture

### Administrator authentication

- The administrator password is verified against an Argon2 hash.
- Successful login creates a signed session cookie.
- Production session cookies use Secure, HttpOnly and SameSite=Lax.
- Protected monitoring endpoints require a valid administrator session.
- Settings updates and fault resets also check the request Origin.

### Device authentication

- The MQTT consumer authenticates to FastAPI using X-Device-Key.
- A missing or invalid device key is rejected.
- The API key is supplied through environment configuration.

### MQTT authentication and access control

- Mosquitto uses separate publisher and consumer accounts.
- The publisher can write to safesocket/device1/readings.
- The consumer can read from safesocket/device1/readings.
- MQTT credentials are stored outside version control.
- The broker is not publicly exposed through the EC2 security group.

### Network boundaries

- Ports 80 and 443 are intended for public HTTP/HTTPS access.
- SSH port 22 should be restricted to the administrator's IP.
- Backend port 8000, frontend port 5500 and MQTT port 1883 are bound
  to the EC2 loopback interface and are not intended for public access.
- Caddy and application containers communicate through Docker networking.

## 7. Fault Detection and Recovery

FastAPI compares current measurements with the configured current limit.

If current exceeds the limit, the backend records an overcurrent event
and latches a software fault.

The application provides a manual fault reset function. A reset is
rejected if the latest sensor reading is stale or remains above the
configured current limit.

This is software-based monitoring and fault state management.
It is not a physical circuit breaker or hardware relay controller.

## 8. Deployment Files

| File | Purpose |
| --- | --- |
| compose.yaml | Base Docker Compose services |
| compose.prod.yaml | Production HTTPS configuration and MQTT simulator |
| deploy/Caddyfile | HTTPS routing rules |
| backend/Dockerfile | Backend and Python service image |
| backend/main.py | REST API and safety logic |
| backend/mqtt_publisher.py | Simulated sensor publisher |
| backend/mqtt_consumer.py | MQTT-to-REST integration |
| mqtt/mosquitto.conf | MQTT broker configuration |
| mqtt/acl.txt | MQTT topic access control rules |
| frontend/ | Web interface |
| docs/evidence/FINAL_TEST_RESULTS.md | Automated and cloud security test evidence |

Production secrets are stored in the ignored .env file.
MQTT password data and SQLite runtime databases are also ignored.

## 9. Testing Evidence

The final recorded testing results include:

- 27 successful automated backend tests.
- 4 successful unauthenticated HTTPS endpoint checks.
- Successful MQTT publisher-to-consumer communication.
- HTTP 200 responses when MQTT readings are stored by FastAPI.
- Successful issuance of an HTTPS certificate using Caddy.

See docs/evidence/FINAL_TEST_RESULTS.md for the documented results.

## 10. Limitations and Future Improvements

- Sensor inputs are simulated; physical hardware integration remains future work.
- The application does not provide certified electrical protection.
- A DuckDNS subdomain is used instead of a separately registered domain.
- MQTT is currently restricted to the local Docker/EC2 environment rather
  than exposed as a remote TLS-enabled device connection.
- An AWS Elastic IP or automated DNS update would improve address stability.
- Additional production hardening, monitoring and backup procedures remain desirable.
- The simulator runs continuously unless stopped by the operator.

## 11. Conclusion

SafeSocket demonstrates an integrated cloud IoT software architecture
using MQTT messaging, authenticated REST APIs, persistent data storage,
fault monitoring and HTTPS dashboard access.

The system separates message ingestion, backend processing, persistence
and user interaction into independently managed Docker services.
