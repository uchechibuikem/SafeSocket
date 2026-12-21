# SafeSocket

**Cloud-hosted IoT electrical monitoring and safety prototype**

SafeSocket is an IoT software system that monitors simulated electrical readings, calculates power and energy consumption, detects overcurrent conditions and presents safety information through a secure web dashboard.

**Live application:** https://safesocket-project.duckdns.org

**Developer:** Uche Chibuikem

## Features

- Live voltage and current monitoring
- Power and energy calculations
- Configurable current limits
- Overcurrent fault detection and software fault latching
- Manual fault reset with safety validation
- Reading history and monitoring dashboard
- Safety, settings and diagnostics screens
- Administrator authentication
- MQTT publish-subscribe integration
- AWS EC2 deployment with HTTPS

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | HTML, CSS, JavaScript |
| Web server | Nginx |
| Backend | Python, FastAPI |
| Database | SQLite |
| Messaging | Eclipse Mosquitto, Paho MQTT |
| Containerisation | Docker and Docker Compose |
| Cloud | AWS EC2, Ubuntu |
| HTTPS proxy | Caddy |
| DNS | DuckDNS |
| Testing | pytest |

## System Architecture

SafeSocket uses six Docker services in its cloud deployment.

1. The Python simulator generates voltage and current measurements.
2. The MQTT publisher sends readings to Mosquitto.
3. The MQTT consumer receives readings and forwards them to FastAPI.
4. FastAPI validates and stores the readings in SQLite.
5. The frontend retrieves data through authenticated API requests.
6. Caddy provides public HTTPS access and routes requests to the frontend and backend.

**[View the full architecture diagram and explanation](docs/ARCHITECTURE.md)**

## Running Locally

### Prerequisites

- Docker Desktop with Docker Compose
- Git
- Required local environment variables and MQTT credentials

### Setup

Clone the project:

\`\`\`bash
git clone https://github.com/uchechibuikem/SafeSocket.git
cd SafeSocket
\`\`\`

Create a local \`.env\` file with the required credentials.

The project requires administrator credentials, an Argon2 password hash,
a session signing secret, a device API key and MQTT consumer credentials.

The Mosquitto password file must also be generated separately.

**Do not copy production credentials or commit secrets to GitHub.**

After configuration, start the services:

\`\`\`bash
docker compose up -d --build
\`\`\`

Local URLs:

- Frontend: http://127.0.0.1:5500
- Backend: http://127.0.0.1:8000

The default configuration requires authentication for protected API
endpoints. Local HTTPS-only cookies must be disabled explicitly for
HTTP development; production keeps them enabled.

## AWS Deployment

The production system runs on an Ubuntu EC2 instance using:

- \`compose.yaml\` for the base application
- \`compose.prod.yaml\` for production overrides and the simulator
- \`deploy/Caddyfile\` for HTTPS and reverse-proxy routing

The deployment uses:

\`\`\`bash
sudo docker compose -f compose.yaml -f compose.prod.yaml up -d --build
\`\`\`

Production configuration and secret files must be prepared before
running this command.

The HTTPS endpoint is:

https://safesocket-project.duckdns.org

Backend, frontend and MQTT service ports are bound to the server's
loopback interface. Public access is provided through Caddy on HTTPS.

## Security

Implemented controls include:

- Argon2 administrator password hashing
- Signed HttpOnly browser session cookies
- Secure cookies in production
- Administrator authentication for monitoring endpoints
- Device API-key authentication for sensor ingestion
- MQTT username/password authentication
- MQTT topic access control lists
- Restricted EC2 network ports
- Trusted browser Origin checks on sensitive actions
- Secrets excluded from version control

These controls support prototype security but do not constitute a
complete security audit or production penetration test.

## Testing

The recorded validation results include:

| Test category | Result |
| --- | --- |
| Automated backend tests | 27 passed |
| Cloud HTTPS/security endpoint checks | 4 passed |
| MQTT publish-subscribe | Successful |
| MQTT-to-FastAPI ingestion | HTTP 200 observed |
| HTTPS certificate | Successfully issued |

**[View recorded testing evidence](docs/evidence/FINAL_TEST_RESULTS.md)**

## Project Structure

\`\`\`text
SafeSocket/
  backend/             FastAPI, MQTT scripts and automated tests
  frontend/            Web dashboard and authentication pages
  mqtt/                Mosquitto configuration and topic ACL
  deploy/              Caddy reverse-proxy configuration
  docs/                Architecture and test documentation
  compose.yaml         Local/base Docker Compose configuration
  compose.prod.yaml    Cloud deployment override
\`\`\`

## Limitations

SafeSocket currently uses simulated electrical measurements rather
than physical sensors. Its fault detection and reset functionality are
software-based and do not physically disconnect an electrical supply.

The deployment uses a free DuckDNS subdomain. Further improvements
could include physical sensor integration, hardware power isolation,
database backup automation, monitoring, and a stable cloud IP address.

## Academic Documentation

The repository includes architecture and testing evidence demonstrating
the design decisions, security measures and cloud integration.

Any AI-assisted work should be declared according to the assignment
requirements.

## Author

**Uche Chibuikem**

GitHub: https://github.com/uchechibuikem
