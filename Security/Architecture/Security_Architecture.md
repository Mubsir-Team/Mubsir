# Mubsir — Security Architecture

## Deployment and trust boundaries

```text
User browser
    | HTTPS
Application host: Nginx -> Gunicorn (loopback) -> Dash / Flask
    | TLS to PostgreSQL                 | TLS to model API
Database host: PostgreSQL <--- TLS --- ML model host: FastAPI / Uvicorn
```

The three server hosts are separated. Tailscale provides private connectivity between the server components; host-level access restrictions supplement it. The diagram intentionally omits actual addresses, credentials and private topology details. Nginx terminates the web TLS connection and proxies to the loopback backend; it is not claimed that the same TLS session extends to Gunicorn.

## Defense-in-Depth layers

| Layer | Implemented or assessed controls | Deferred or limited controls |
|---|---|---|
| Identity and Access | Password authentication, mandatory TOTP 2FA, analyst/admin RBAC, temporary lockout, dedicated service identities | Stronger centralized identity management is a future option |
| Data Ingestion | Controlled dataset pipeline and offline validation | Enterprise source authentication, ingestion schema enforcement, failure reporting and controlled recovery (SR-11, 13, 14) |
| Application and Processing | Input checks, parameterized SQL, restricted services, Nginx rate limiting, secure cookie attributes | Server-side logout revocation, narrower rate-limit identity handling and CSP improvements |
| Data and Communication | Selective sensitive-field encryption, password hashing, TLS 1.2/1.3, PostgreSQL permissions and integrity triggers | Enterprise data retention and regular tested backup/recovery (SR-12, 16); narrower network policy |
| ML Model | SHA-256 manifest verification and read-only artifact access for inference service | Stronger external trust anchor and release governance as production recommendations |
| Monitoring and Auditing | Authentication and administrative event logging, protected audit records, host service logs | Central monitoring and operational retention policy as future deployment work |

## Access model

- Security Analyst: authorized alert review and employee investigation workflows.
- Administrator: authorized user and administrative management workflows.
- Application and ML model services: separate OS and database identities with limited privileges.
- PostgreSQL privilege-distribution roles: no direct login for the inspected roles.

The assessed analyst role may access all alerts and employee investigation records. The admin role may manage all system user accounts. This is a design choice; object-level restrictions must be reconsidered if ownership boundaries are added.

## Data protection

Selected sensitive fields are protected by application-level Fernet authenticated encryption, as verified in Appendix E; no claim of full database or disk encryption is made. Passwords are stored as hashes, not recoverable ciphertext. TLS protects the four tested network paths: browser–application, application–database, application–model API, and model–database. Certificate validation and passive traffic inspection were separately assessed.

## Model protection

The inference process reads protected model artifacts; hashes are verified against a trusted release reference before use. A hash manifest alone is not a sufficient trust anchor if an attacker can replace the manifest and model together. Deployment should preserve a trusted independent reference and restrict write access.

## Residual risks

The assessment identified residual CSP and session invalidation weaknesses, broad private-network policy, an application-host firewall rule-order concern and deferred package updates. Nginx rate limiting was verified in the tested proxy path; per-client isolation and full ingestion/API coverage are not established. See [Vulnerability Assessment](../Testing/Vulnerability_Assessment.md) and [Penetration Testing](../Testing/Penetration_Testing.md) for findings and remediation details.

## Traceability

[Security requirements verification](../Testing/Security_Requirements_Verification.md) contains the detailed requirement-level assessment. The architecture is an academic implementation, not a certification or complete enterprise deployment.
