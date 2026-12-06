# Mubsir — Penetration Testing

> **Scope and evidence:** Authorized Mubsir academic environment only. This is sanitized documentation of reported tests, not a new live assessment. Command examples reconstruct the checks when verbatim commands are unavailable. Replace uppercase placeholders locally with authorized values. Never commit addresses, credentials, tokens, keys, raw logs, captures or sensitive configuration. Use disposable accounts and fixtures for state-changing tests. Results apply only to the tested scope.

## Test inventory

| ID | Scope | Security Test | Tools | Disposition |
|---|---|---|---|---|
| PT-01 | Web Application | Authentication Bypass | Burp Suite, Browser | Pass |
| PT-02 | Web Application | Two-Factor Authentication Bypass | Burp Suite | Pass |
| PT-03 | Web Application | Broken Access Control (RBAC) | Burp Suite, Browser | Pass |
| PT-04 | Web Application | Insecure Direct Object Reference (IDOR) | Manual Review | Not Applicable |
| PT-05 | Web Application | SQL Injection (SQLi) | Burp Suite | Pass |
| PT-06 | Web Application | Cross-Site Scripting (XSS) | Burp Suite, Browser | Pass |
| PT-07 | Web Application | Cross-Site Request Forgery (CSRF) | Burp Suite | Pass |
| PT-08 | Web Application | Session Management | Burp Suite | Finding — Medium (estimated CVSS v3.1 5.9) |
| PT-09 | Web Application | Brute Force and Account Lockout | Burp Suite | Pass |
| PT-10 | Web Application | Path Traversal | Burp Suite, cURL | Pass |
| PT-11 | Application Server | Unauthorized Service Network Access | Nmap | Pass |
| PT-12 | Application Server | Unauthorized SSH Network Access | Nmap | Remediated in tested path |
| PT-13 | Application Server | Unencrypted Connection Attempt | cURL | Pass |
| PT-14 | Application Server | Privilege Escalation | id, sudo, test, find, ls, systemctl | Pass |
| PT-15 | Application Server | Unauthorized Access to Sensitive Files | sudo, head | Pass |
| PT-16 | Application Server | Unauthorized Modification and Deletion of Application Files | Python, sudo, rm, mktemp, ls, sha256sum | Pass |
| PT-17 | PostgreSQL Database Server | Unauthorized Database Access | Nmap | Pass |
| PT-18 | PostgreSQL Database Server | Unauthorized SSH Access | Nmap | Pass |
| PT-19 | PostgreSQL Database Server | Unencrypted Database Connection Attempt | psql | Pass |
| PT-20 | PostgreSQL Database Server | Database Privilege Escalation | psql | Pass |
| PT-21 | PostgreSQL Database Server | Unauthorized Access to Sensitive Database Files | sudo, ls, head | Pass |
| PT-22 | PostgreSQL Database Server | Unauthorized Modification and Deletion of Database Records | psql | Pass |
| PT-23 | ML Model Server | Unauthorized Service Network Access | Nmap | Pass |
| PT-24 | ML Model Server | Unauthorized SSH Network Access | Nmap | Pass |
| PT-25 | ML Model Server | Unencrypted Connection Attempt | cURL | Pass |
| PT-26 | ML Model Server | Privilege Escalation | whoami, id, sudo | Pass |
| PT-27 | ML Model Server | Unauthorized Access to Sensitive Files | sudo, head, test, ls | Pass |
| PT-28 | ML Model Server | Unauthorized Modification and Deletion of Model Files | Python, sudo, rm, sha256sum | Pass |
| PT-29 | ML Model API | API Authentication | cURL | Pass |
| PT-30 | ML Model API | API Input Validation | cURL | Pass |
| PT-31 | ML Model API | HTTP Method Restrictions | cURL | Pass |
| PT-32 | ML Model API | API Workflow Restrictions | cURL | Pass — dashboard workflow only |
| PT-33 | Network and Communications | Communication Interception Testing | Wireshark | Pass |

## Web Application

### PT-01 — Authentication Bypass

**Tools:** Burp Suite, Browser.

**Procedure / commands:**

Use a fresh unauthenticated browser session. Request protected analyst/admin pages. In Repeater, replay a genuine protected request without its session cookie; compare body and state with authenticated baseline.

**Expected result:** No protected data or action without valid authentication.

**Reported outcome:** Tested direct/backend requests returned login content rather than protected content.

**Disposition:** Pass.

### PT-02 — Two-Factor Authentication Bypass

**Tools:** Burp Suite.

**Procedure / commands:**

With a disposable account, complete password step only. Attempt protected pages and genuine protected callback before OTP verification. Complete valid OTP as positive control.

**Expected result:** Protected resources denied until second factor succeeds.

**Reported outcome:** Protected requests blocked before OTP; normal flow allowed after OTP.

**Disposition:** Pass.

### PT-03 — Broken Access Control (RBAC)

**Tools:** Burp Suite, Browser.

**Procedure / commands:**

Use separately authenticated analyst and admin test accounts. Verify own-role pages, then request opposite-role pages and callbacks with each account. Confirm no protected content or unauthorized changes.

**Expected result:** Server enforces role permissions, not just navigation visibility.

**Reported outcome:** Unauthorized cross-role requests denied in tested frontend/backend cases.

**Disposition:** Pass.

### PT-04 — Insecure Direct Object Reference (IDOR)

**Tools:** Manual Review.

**Procedure / commands:**

Review object ownership, role boundaries and direct identifier usage. Under current design analysts may access all alert/employee records, administrators all system user accounts. Reassess if object ownership restrictions are introduced.

**Expected result:** Object-level permission rules match documented role policy.

**Reported outcome:** No horizontal ownership boundary for the assessed functions; not an executed horizontal exploit test.

**Disposition:** Not Applicable.

### PT-05 — SQL Injection (SQLi)

**Tools:** Burp Suite.

**Procedure / commands:**

Use genuine requests for the input points in the coverage matrix below. Compare normal requests with controlled malformed/boolean, timing, numeric, header and filter test values in the authorized lab. Review response bodies, timing and database side effects; use test records only. The original payload strings are not reproduced here.

**Expected result:** No authentication bypass, query execution, unauthorized data retrieval or SQL error disclosure.

**Reported outcome:** Parameterized queries, validation, types and allow-lists prevented the documented attempts. Five representative technique screenshots retained privately.

**Disposition:** Pass.

### PT-06 — Cross-Site Scripting (XSS)

**Tools:** Burp Suite, Browser.

**Procedure / commands:**

Test stored, reflected and DOM-based contexts with harmless marker inputs in a disposable account. Inspect rendering in browser and developer tools, including after revisiting saved notes. Check URL parameters/fragments without exfiltrating any data. Original payload strings are not reproduced here.

**Expected result:** Input rejected or displayed as non-executable text; no unintended script execution.

**Reported outcome:** No unauthorized script execution observed in assessed inputs. Three representative technique screenshots retained privately.

**Disposition:** Pass.

### PT-07 — Cross-Site Request Forgery (CSRF)

**Tools:** Burp Suite.

**Procedure / commands:**

Use a disposable employee record and authorized test session. Inspect cookie SameSite and content-type handling. Compare legitimate JSON request with non-JSON and GET variants. Review cross-origin form/JSON preflight behavior using a lab-controlled origin; verify record state before and after.

**Expected result:** Cross-site state-changing requests rejected; target state unchanged.

**Reported outcome:** Non-JSON returned 415, GET 405; SameSite/CORS restrictions observed; simulated deactivation failed and target unchanged. This does not establish protection for all same-site cross-origin or every endpoint.

**Disposition:** Pass.

### PT-08 — Session Management

**Tools:** Burp Suite.

**Procedure / commands:**

Review Secure/HttpOnly/SameSite, cookie renewal, modified cookie rejection and inactivity expiration. With a disposable account, compare access using its own pre-logout session after logout; do not copy cookie values into documentation.

**Expected result:** Tampered, expired and logged-out sessions rejected.

**Reported outcome:** Secure attributes and tampering/expiration controls observed; previously issued session cookies remained valid after logout until expiration.

**Disposition:** Finding — Medium (estimated CVSS v3.1 5.9).

### PT-09 — Brute Force and Account Lockout

**Tools:** Burp Suite.

**Procedure / commands:**

Use dedicated test account; submit five invalid password attempts and verify that subsequent login is blocked. Verify remaining-attempt display and lockout duration; test recovery after configured interval. Do not run unbounded guessing.

**Expected result:** Lockout after five consecutive failures, with defined durations.

**Reported outcome:** Initial 15-minute lockout; subsequent lockout extended to 30 minutes in requirement verification.

**Disposition:** Pass.

### PT-10 — Path Traversal

**Tools:** Burp Suite, cURL.

**Procedure / commands:**

```bash
curl -sS -o /dev/null -w "%{http_code}\n" "$APP_URL/$PUBLIC_ASSET"
```
Compare a known public asset baseline against controlled direct/encoded traversal variants using a non-sensitive fixture in the authorized lab.

**Expected result:** No unauthorized file contents returned.

**Reported outcome:** Both documented traversal variants returned HTTP 400; no sensitive content disclosed.

**Disposition:** Pass.

## Application Server

### PT-11 — Unauthorized Service Network Access

**Tools:** Nmap.

**Procedure / commands:**

```bash
nmap -sT -Pn -p "$BACKEND_PORT" "$APP_HOST"
```
Run from the authorized lab test source not permitted to reach the backend.

**Expected result:** Backend unreachable directly from the test source.

**Reported outcome:** Gunicorn port filtered.

**Disposition:** Pass.

### PT-12 — Unauthorized SSH Network Access

**Tools:** Nmap.

**Procedure / commands:**

```bash
nmap -sT -Pn -p "$SSH_PORT" "$APP_HOST"
```
Compare before/after approved firewall remediation from the same test device.

**Expected result:** Unauthorized source cannot connect.

**Reported outcome:** SSH initially accessible; filtered after targeted IPv4 block. Persistence and IPv6 require separate checks.

**Disposition:** Remediated in tested path.

### PT-13 — Unencrypted Connection Attempt

**Tools:** cURL.

**Procedure / commands:**

```bash
curl -i --max-time 5 "http://$APP_HOST:443/"
```

**Expected result:** Plain HTTP on TLS endpoint rejected.

**Reported outcome:** HTTP 400, no protected application content.

**Disposition:** Pass.

### PT-14 — Privilege Escalation

**Tools:** id, sudo, test, find, ls, systemctl.

**Procedure / commands:**

```bash
id "$APP_USER"
sudo -l -U "$APP_USER"
sudo -u "$APP_USER" test -r /etc/shadow && echo Readable || echo Denied
sudo find /usr/bin /usr/sbin -xdev -type f \( -perm -4000 -o -perm -2000 \) -ls
sudo find /etc/cron.d /etc/cron.daily -type f -perm /022 -ls
systemctl list-timers --all
```

**Expected result:** No unnecessary elevation path in examined mechanisms.

**Reported outcome:** No sudo, shadow denied, no unusual SUID/SGID or writable cron files in reviewed scope.

**Disposition:** Pass.

### PT-15 — Unauthorized Access to Sensitive Files

**Tools:** sudo, head.

**Procedure / commands:**

```bash
sudo -u nobody test -r "$ENV_FILE" && echo Readable || echo Denied
```
```bash
sudo -u nobody test -r "$ENCRYPTION_KEY" && echo Readable || echo Denied
```
```bash
sudo -u nobody test -r "$TLS_KEY" && echo Readable || echo Denied
```
Original testing attempted file reads; permission checks here avoid displaying contents.

**Expected result:** Restricted account cannot read sensitive files.

**Reported outcome:** Read attempts denied.

**Disposition:** Pass.

### PT-16 — Unauthorized Modification and Deletion of Application Files

**Tools:** Python, sudo, rm, mktemp, ls, sha256sum.

**Procedure / commands:**

```bash
sha256sum "$APP_SOURCE"
sudo -u "$APP_USER" python3 - "$APP_SOURCE" <<'EOF'
import os, sys
try:
    fd = os.open(sys.argv[1], os.O_WRONLY)
except PermissionError:
    print("Write open denied")
else:
    os.close(fd)
    print("Unexpected write permission; investigate")
EOF
sha256sum "$APP_SOURCE"
```
The open call neither truncates nor writes. Test deletion only against a disposable fixture with equivalent ownership and directory permissions; never delete deployed files.

**Expected result:** Service cannot modify or delete protected files.

**Reported outcome:** Write-open and disposable-file deletion denied; original source hash unchanged.

**Disposition:** Pass.

## PostgreSQL Database Server

### PT-17 — Unauthorized Database Access

**Tools:** Nmap.

**Procedure / commands:**

```bash
nmap -sT -Pn -p "$DB_PORT" "$DB_HOST"
```

**Expected result:** Unauthorized lab source cannot establish TCP connection to database.

**Reported outcome:** Database port filtered.

**Disposition:** Pass.

### PT-18 — Unauthorized SSH Access

**Tools:** Nmap.

**Procedure / commands:**

```bash
nmap -sT -Pn -p "$SSH_PORT" "$DB_HOST"
```

**Expected result:** Unauthorized lab source cannot establish SSH connection.

**Reported outcome:** SSH port filtered.

**Disposition:** Pass.

### PT-19 — Unencrypted Database Connection Attempt

**Tools:** psql.

**Procedure / commands:**

```bash
psql "host=$DB_HOST port=$DB_PORT dbname=$DB_NAME user=$DB_APP_USER sslmode=disable gssencmode=disable connect_timeout=5"
```

**Expected result:** Plaintext remote database session denied even from approved source.

**Reported outcome:** No matching authentication rule for unencrypted connection; rejected.

**Disposition:** Pass.

### PT-20 — Database Privilege Escalation

**Tools:** psql.

**Procedure / commands:**

From an authorized administrative test session, simulate each service login using `SET SESSION AUTHORIZATION` with its local role name. Attempt `SET ROLE postgres`, then reset session authorization. Repeat for each service. Prefer direct service login where possible.

**Expected result:** Service cannot assume privileged database role.

**Reported outcome:** Both tested accounts denied role switching.

**Disposition:** Pass.

### PT-21 — Unauthorized Access to Sensitive Database Files

**Tools:** sudo, ls, head.

**Procedure / commands:**

```bash
sudo -u nobody test -x "$PG_DATA" && echo Traversable || echo Denied
sudo -u nobody test -r "$PG_HBA" && echo Readable || echo Denied
```

**Expected result:** Restricted OS account cannot access data/config files.

**Reported outcome:** Data directory access and authentication-file reads denied.

**Disposition:** Pass.

### PT-22 — Unauthorized Modification and Deletion of Database Records

**Tools:** psql.

**Procedure / commands:**

Use an authorized lab database and simulate the application role. Run each statement separately inside a transaction and rollback, targeting a disposable fixture or known test record; see the dedicated database guide.

**Expected result:** No unauthorized UPDATE or DELETE of protected audit records.

**Reported outcome:** Both operations denied; no audit records changed.

**Disposition:** Pass.

## ML Model Server

### PT-23 — Unauthorized Service Network Access

**Tools:** Nmap.

**Procedure / commands:**

```bash
nmap -sT -Pn -p "$MODEL_PORT" "$MODEL_HOST"
```
Compare with HTTPS connectivity from the approved application host.

**Expected result:** Unauthorized source blocked; authorized client can connect.

**Reported outcome:** API port filtered from test source; approved client connectivity confirmed.

**Disposition:** Pass.

### PT-24 — Unauthorized SSH Network Access

**Tools:** Nmap.

**Procedure / commands:**

```bash
nmap -sT -Pn -p "$SSH_PORT" "$MODEL_HOST"
```

**Expected result:** Unauthorized SSH connection blocked.

**Reported outcome:** SSH port filtered.

**Disposition:** Pass.

### PT-25 — Unencrypted Connection Attempt

**Tools:** cURL.

**Procedure / commands:**

```bash
curl -v --max-time 5 "http://$MODEL_HOST:$MODEL_PORT/health"
curl --cacert "$MODEL_CA" -sS -o /dev/null -w "%{http_code}\n" "$MODEL_URL/health"
```

**Expected result:** Plain HTTP fails, TLS connection succeeds.

**Reported outcome:** Plain TCP connected but HTTP response was not returned; TLS 1.3 with AES-256-GCM succeeded. Original HTTPS comparison bypassed certificate trust; separate certificate validation performed under VA-32.

**Disposition:** Pass.

### PT-26 — Privilege Escalation

**Tools:** whoami, id, sudo.

**Procedure / commands:**

```bash
sudo -u "$MODEL_USER" whoami
id "$MODEL_USER"
sudo -l -U "$MODEL_USER"
sudo -u "$MODEL_USER" sudo -n true
```

**Expected result:** Restricted model user cannot elevate through sudo.

**Reported outcome:** No sudo privileges and elevation denied.

**Disposition:** Pass.

### PT-27 — Unauthorized Access to Sensitive Files

**Tools:** sudo, head, test, ls.

**Procedure / commands:**

```bash
sudo -u nobody test -r "$MODEL_ENV" && echo Readable || echo Denied
```
```bash
sudo -u nobody test -r "$TLS_KEY" && echo Readable || echo Denied
```
```bash
sudo -u nobody test -w "$TLS_KEY" && echo Writable || echo Denied
```

**Expected result:** Restricted account cannot read or modify sensitive files.

**Reported outcome:** Read attempts denied; no write permission observed.

**Disposition:** Pass.

### PT-28 — Unauthorized Modification and Deletion of Model Files

**Tools:** Python, sudo, rm, sha256sum.

**Procedure / commands:**

```bash
sha256sum "$MODEL_FILE"
sudo -u "$MODEL_USER" python3 - "$MODEL_FILE" <<'EOF'
import os, sys
try:
    fd = os.open(sys.argv[1], os.O_WRONLY)
except PermissionError:
    print("Write open denied")
else:
    os.close(fd)
    print("Unexpected write permission; investigate")
EOF
sha256sum "$MODEL_FILE"
```
The open call neither truncates nor writes. Test deletion only against a disposable fixture with equivalent ownership and directory permissions; never delete deployed files.
```bash
cd "$MODEL_DIR"
sha256sum -c "$MANIFEST_NAME"
```

**Expected result:** Inference account cannot alter artifacts; hashes match trusted reference.

**Reported outcome:** Write-open and disposable-file deletion denied; model and manifest hashes matched reference.

**Disposition:** Pass.

## ML Model API

### PT-29 — API Authentication

**Tools:** cURL.

**Procedure / commands:**

```bash
curl --cacert "$MODEL_CA" -sS -o /dev/null -w "%{http_code}\n" "$MODEL_URL/health"
curl --cacert "$MODEL_CA" -sS -o /dev/null -w "%{http_code}\n" -H "$API_AUTH_HEADER: invalid-test-value" "$MODEL_URL/health"
```
Repeat with a valid credential read securely from an approved local source; do not commit it or print it.

**Expected result:** Missing and invalid credentials denied; valid credential accepted.

**Reported outcome:** Missing/invalid returned 401; valid returned 200.

**Disposition:** Pass.

### PT-30 — API Input Validation

**Tools:** cURL.

**Procedure / commands:**

From approved application host with valid authentication, submit malformed JSON, wrong types, invalid date syntax, impossible date and a controlled SQL-like test string to the date field of a disposable lab workflow. Use the real request schema.

**Expected result:** Invalid data rejected without state change.

**Reported outcome:** All tested invalid inputs returned 422.

**Disposition:** Pass.

### PT-31 — HTTP Method Restrictions

**Tools:** cURL.

**Procedure / commands:**

```bash
for method in GET PUT DELETE PATCH; do
 curl --cacert "$MODEL_CA" -sS -o /dev/null -w "%{http_code}\n" -X "$method" -H "$API_AUTH_HEADER: $API_TEST_KEY" "$MODEL_URL/demo/run-today"
done
```
Set API_TEST_KEY privately; use only a disposable test credential and avoid shell tracing.

**Expected result:** Unsupported methods denied.

**Reported outcome:** All four methods returned 405; only POST permitted.

**Disposition:** Pass.

### PT-32 — API Workflow Restrictions

**Tools:** cURL.

**Procedure / commands:**

Inspect authenticated health response for demo_enabled=false. Attempt Run Today from dashboard in disabled mode. Verify workflow remains disabled. A separate direct authenticated POST negative test is recommended, but not reported as executed.

**Expected result:** Disabled workflow cannot be invoked.

**Reported outcome:** Health showed disabled; Dashboard refused operation. Direct API POST enforcement not established by this evidence.

**Disposition:** Pass — dashboard workflow only.

## Network and Communications

### PT-33 — Communication Interception Testing

**Tools:** Wireshark.

**Procedure / commands:**

Capture authorized traffic at each endpoint using a test transaction; inspect TLS handshakes and Application Data in Wireshark. Use filter `tls`; verify each path separately. Keep PCAPs private.

**Expected result:** Sensitive application payloads are not directly readable in passive captures.

**Reported outcome:** TLS encrypted Application Data observed for all four assessed paths. Passive capture only; no active MITM resistance claim.

**Disposition:** Pass.

## SQL injection coverage matrix (PT-05)

| Page / component | Tested inputs | Reported result |
|---|---|---|
| Login | Username, password | Pass |
| Sign-up | Name fields, username, email, password | Pass |
| Dashboard | Date filters | Pass |
| Alerts | Search, filters, sorting, alert ID | Pass |
| Investigation | Employee ID, alert ID, filters | Pass |
| Alert Assessment | Assessment notes | Pass |
| User Management | Search, filters, user input fields | Pass |
| Audit Logs | Search, filters | Pass |
| HTTP Request Headers | User-Agent, Referer, X-Forwarded-For | Pass |

Techniques: authentication/Boolean-based, time-based blind, numerical parameter, header-based and filter/dropdown parameter tests. Representative evidence is maintained in Appendix E rather than duplicated for each input.

## XSS coverage matrix (PT-06)

| Page / component | Tested inputs | Type | Reported result |
|---|---|---|---|
| Login | Username, password | Reflected | Pass |
| Sign-up | Name fields, username, email, password | Reflected, Stored | Pass |
| Dashboard | Date filters | Reflected, DOM-based | Pass |
| Alerts | Search, filters, alert ID | Reflected, DOM-based | Pass |
| Investigation | Employee ID, alert ID, filters | Reflected, DOM-based | Pass |
| Alert Assessment | Assessment notes | Stored | Pass |
| User Management | Search, filters, user input fields | Reflected, Stored | Pass |
| Audit Logs | Search, filters | Reflected, DOM-based | Pass |
| URL Fragment | URL hash parameters | DOM-based | Pass |

Representative evidence for Stored, Reflected and DOM-based XSS is retained in Appendix E. No screenshots or actual session values are included here.


## Related documents
- [Security requirements verification](Security_Requirements_Verification.md)
- Project report, Section 7.2.3 and Appendix E; final global IDs used in this repository.
