# SafeSocket - AI Chat Log and Usage Declaration

**Project:** SafeSocket IoT Electrical Monitoring System  
**Developer:** Uche Chibuikem  
**Academic year:** 2026/2027

## AI Usage Declaration

AI assistance was used during the development and documentation of SafeSocket.

The assistance included explaining technical concepts, suggesting implementation approaches,
generating example code and terminal commands, troubleshooting errors, preparing documentation,
and supporting testing and AWS deployment.

The developer executed commands, integrated the code into the project, tested functionality,
reviewed outputs, and maintained the GitHub repository.

AI-generated suggestions were not assumed to be correct without testing.

## Summary of AI-Assisted Development

| Area | AI assistance | Developer activity |
| --- | --- | --- |
| FastAPI backend | API design, authentication and validation suggestions | Implemented and tested application functionality |
| MQTT integration | Broker, publisher, subscriber and credential configuration guidance | Configured Docker services and verified message ingestion |
| Frontend | Authentication, navigation and refresh troubleshooting | Updated the UI and tested browser interactions |
| Security | Password hashing, API keys, cookie security and ACL guidance | Configured security controls and ran tests |
| AWS deployment | EC2, SSH, Docker, DNS and HTTPS instructions | Created and configured the cloud deployment |
| Testing | pytest and cloud endpoint test commands | Executed tests and recorded actual results |
| Documentation | README and architecture drafting assistance | Created, reviewed and committed project documentation |

## Recorded Testing Results

- Automated backend suite: 27 passed, 1 warning.
- Unauthenticated HTTPS endpoint checks: 4 passed.
- MQTT publisher/consumer integration: observed successful ingestion.
- FastAPI returned HTTP 200 when storing MQTT readings.
- Caddy successfully obtained a public HTTPS certificate.

## Limitations and Responsible Use

- The project uses simulated sensor inputs rather than physical electrical hardware.
- AI assistance does not replace developer verification or independent security review.
- Credentials, tokens and passwords must not be included in submitted chat transcripts.
- The full AI interaction history should be exported or otherwise supplied separately
  if required by the assessment specification.

## Chat Transcript Evidence

This document is a summary and declaration, not a verbatim transcript.

The development conversations covered:
1. SafeSocket application design and implementation.
2. Docker Compose and MQTT troubleshooting.
3. Authentication and secure session configuration.
4. Frontend navigation and data-loading fixes.
5. AWS EC2, SSH and HTTPS deployment.
6. MQTT simulation and end-to-end testing.
7. GitHub synchronisation and documentation.

Actual transcript exports should be attached separately where required.
