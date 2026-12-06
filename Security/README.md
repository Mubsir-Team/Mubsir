# Mubsir — Security Documentation

Mubsir is an AI-based user behavior analytics system for detecting channel-rotating, low-and-slow insider data exfiltration. This directory documents its security architecture and verification activities.

## Assessment methodology

Authorized white-box testing combined manual checks and automated tools. Unit-level checks covered cryptographic and model-integrity mechanisms; integration testing covered communications, authentication and service permissions; system testing covered application controls and infrastructure exposure. Relevant web application and API checks were guided by OWASP WSTG v4.2.

## Scope

Web application, application server, PostgreSQL database server, ML model server, ML model API, and network communications. Adversarial ML was outside the security assessment scope.

## Outcomes

| Scope | VA cases | PT cases |
|---|---:|---:|
| Web application | 5 | 10 |
| Application server | 8 | 6 |
| Database server | 8 | 6 |
| ML model server | 8 | 6 |
| ML model API | 1 | 4 |
| Network communications | 5 | 1 |
| **Total** | **35** | **33** |

The 68 listed cases include an IDOR applicability review (not applicable for the assessed horizontal access model). They are not 68 successful exploits or 68 passed tests. Of the 18 defined security requirements, 13 were reported as Pass and five as Not Implemented. The remaining five security requirements were deferred due to the current project scope and are intended to be implemented during deployment in a real-world enterprise environment.

## Contents

- [Architecture](Architecture/README.md)
- [Vulnerability assessment](Testing/Vulnerability_Assessment.md)
- [Penetration testing](Testing/Penetration_Testing.md)
- [Security requirements verification](Testing/Security_Requirements_Verification.md)
- [Database security testing](Testing/PostgreSQL_Database_Security_Testing.md)

## Confidentiality and responsible testing

Only sanitized text, code and reproducible procedures are provided. Internal addresses, credentials, sensitive file contents, screenshots and raw captures are excluded. Supporting evidence is maintained in Appendix E of the project report. All testing was restricted to the authorized Mubsir environment. No production-readiness guarantee is implied.

## References

- Mubsir project report, Chapters 4–7 and Appendix E; updated final test numbering and requirements table.
- [OWASP WSTG v4.2](https://owasp.org/www-project-web-security-testing-guide/v42/)
