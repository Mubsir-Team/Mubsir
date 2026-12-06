# Mubsir — Security Requirements Verification

## 1. Overview

This document records the verification of the 18 security requirements defined for Mubsir. Testing was conducted within the authorized academic environment using a white-box approach, combining manual testing, configuration inspection, code review, and automated technical checks.

The document complements Section 7.3 and Appendix E of the project report. It contains text-based procedures and sanitized commands only. Screenshots, credentials, private addresses, session cookies, MFA secrets, encryption keys, actual employee data, and sensitive configuration contents are intentionally excluded.

### Documentation conventions

- **Reported result** refers to the latest project security requirements traceability table, not a new test performed for this document.
- Command blocks are sanitized reproduction procedures. Where the original command text was unavailable, equivalent examples are provided rather than represented as verbatim execution history.
- Replace placeholders (such as `DB_NAME`, `APP_HOST`, and `MODEL_DIR`) locally with authorized test-environment values. Do not commit resolved secrets or private addresses.
- Use disposable test accounts and fixtures for negative tests. Do not modify live model artifacts or production records.
- `Pass` applies to the verified scope; it is not a guarantee that all possible attacks have been excluded.
- `Not Implemented` indicates a deferred requirement, not a successful test.

## 2. Verification summary

| ID | Security control | Tools | Reported result |
|---|---|---|---|
| SR-01 | Protection of sensitive stored data | PostgreSQL (psql), Python, Code Review | Pass |
| SR-02 | Role-based access control | Web Browser, PostgreSQL (psql) | Pass |
| SR-03 | ML model integrity | sha256sum, Linux CLI, Code Review | Pass |
| SR-04 | Authentication and mandatory 2FA | Web Browser, Authenticator, Burp Suite | Pass |
| SR-05 | Dedicated service identities and least privilege | PostgreSQL (psql), Linux CLI | Pass |
| SR-06 | Protected security audit logging | Web Browser, PostgreSQL (psql) | Pass |
| SR-07 | Rate limiting | cURL, Nginx, Linux CLI | Pass |
| SR-08 | Account lockout | Web Browser | Pass |
| SR-09 | Encryption in transit | Tcpdump, Wireshark | Pass |
| SR-10 | Data and detection-record integrity | PostgreSQL | Pass |
| SR-11 | Ingestion failure detection and controlled recovery | — | Not Implemented |
| SR-12 | Data retention and controlled deletion | — | Not Implemented |
| SR-13 | Enterprise log source authentication and authorization | — | Not Implemented |
| SR-14 | Incoming log validation | — | Not Implemented |
| SR-15 | User input validation | Web Browser, Burp Suite | Pass |
| SR-16 | Regular backups and recovery | — | Not Implemented |
| SR-17 | Real-time password strength feedback | Web Browser | Pass |
| SR-18 | Password policy enforcement | Web Browser, Burp Suite | Pass |

**Total:** 18 requirements; 13 reported Pass; 5 Not Implemented.

## 3. Detailed verification

### SR-01 — Protection of Sensitive Stored Data

**Objective:** Verify protection of sensitive stored data using approved encryption mechanisms.

**Tools:** PostgreSQL (psql), Python, Code Review.

**Procedure:**

1. Review the application encryption/decryption functions and their handling of cryptographic errors. The documented implementation uses Fernet authenticated encryption for the assessed sensitive fields.
2. Inspect encrypted employee information, analyst assessments and notes, 2FA secrets, and system user data without returning any field values.
3. Check the ciphertext format and perform a separate integrity test using synthetic data and an ephemeral key.

Connect locally to PostgreSQL as an authorized database administrator:

```bash
sudo -u postgres psql -d DB_NAME
```

Representative aggregate query for the system-user table (replace schema identifiers if necessary):

```sql
SELECT
    COUNT(*) AS total_users,
    COUNT(*) FILTER (
        WHERE full_name LIKE 'gAAAAA%' AND LENGTH(full_name) >= 100
    ) AS encrypted_names,
    COUNT(*) FILTER (
        WHERE email LIKE 'gAAAAA%' AND LENGTH(email) >= 100
    ) AS encrypted_emails
FROM public."system users auth";
```

```sql
SELECT
    COUNT(*) AS total_users,
    COUNT(*) FILTER (
        WHERE middle_name IS NULL OR BTRIM(middle_name) = ''
    ) AS empty_middle_names,
    COUNT(*) FILTER (
        WHERE middle_name LIKE 'gAAAAA%' AND LENGTH(middle_name) >= 100
    ) AS encrypted_middle_names,
    COUNT(*) FILTER (
        WHERE middle_name IS NOT NULL AND BTRIM(middle_name) <> ''
          AND NOT (middle_name LIKE 'gAAAAA%' AND LENGTH(middle_name) >= 100)
    ) AS potentially_unencrypted_middle_names
FROM public."system users auth";
```

For other sensitive fields, first locate the actual table and column identifiers using metadata, then apply the same aggregate-only checks:

```sql
SELECT table_schema, table_name, column_name
FROM information_schema.columns
WHERE table_schema = 'public'
  AND column_name IN ('mfa_secret', 'pending_mfa_secret', 'full_name', 'email', 'notes', 'assessment');
```

The token prefix and length checks are indicators of the expected Fernet format, not cryptographic proof of encryption. Empty optional fields must be distinguished from plaintext values. Do not print raw tokens, decrypted values, or secrets.

The following isolated Python example demonstrates authenticated encryption and tampering rejection without using any deployed key:

```python
import base64
from cryptography.fernet import Fernet, InvalidToken

cipher = Fernet(Fernet.generate_key())
plaintext = b"synthetic verification data"
token = cipher.encrypt(plaintext)
assert cipher.decrypt(token) == plaintext

modified = bytearray(base64.urlsafe_b64decode(token))
modified[-1] ^= 1
modified_token = base64.urlsafe_b64encode(modified)

try:
    cipher.decrypt(modified_token)
except InvalidToken:
    print("PASS: Modified ciphertext rejected")
else:
    raise AssertionError("FAIL: Modified ciphertext accepted")
```

**Expected result:** Sensitive stored fields use authenticated ciphertext; valid ciphertext can be decrypted by the authorized mechanism, while modified ciphertext is rejected.

**Reported outcome:** Storage checks found the assessed sensitive fields in encrypted form. One recorded system-user query returned 20 users, 20 encrypted names and 20 encrypted emails; the optional middle-name check returned 18 empty, 2 encrypted and 0 potentially unencrypted values. The isolated tampering test demonstrated rejection of modified ciphertext. These checks concern the assessed fields rather than full-disk encryption.

**Result: Pass.**

### SR-02 — Role-Based Access Control (RBAC)

**Objective:** Verify that access to system functionality is restricted according to Security Analyst and Administrator permissions.

**Tools:** Web Browser, PostgreSQL (psql).

**Procedure:**

Use separate authorized test accounts and fresh browser sessions for each role. Complete authentication and 2FA before testing role permissions.

| Test | Expected behavior |
|---|---|
| Analyst opens assigned analyst pages | Allowed |
| Analyst directly requests administrator pages | Denied or redirected without protected content |
| Administrator opens assigned administrator pages | Allowed |
| Administrator directly requests analyst-only pages | Denied or redirected without protected content |
| Unauthenticated user requests protected pages | Authentication required |

Direct requests are important: hiding a navigation item alone does not enforce authorization. Verify that protected content is not returned, even if the application responds with an HTTP 200 login page.

Inspect the application-level role assignments without displaying identities:

```sql
SELECT role, COUNT(*) AS account_count
FROM public."system users auth"
GROUP BY role
ORDER BY role;
```

Inspect PostgreSQL role memberships:

```sql
SELECT member.rolname AS member_role,
       parent.rolname AS granted_role,
       membership.admin_option
FROM pg_auth_members AS membership
JOIN pg_roles AS member ON member.oid = membership.member
JOIN pg_roles AS parent ON parent.oid = membership.roleid
ORDER BY member_role, granted_role;
```

Application RBAC and PostgreSQL roles are separate control layers. Database role inspection supplements but does not replace application authorization testing.

**Expected result:** Each role accesses only its designated functionality; direct requests to another role's restricted pages do not expose data or permit unauthorized actions.

**Reported outcome:** Analyst and Administrator page-access tests demonstrated role restrictions. Database role and service-account assignments were also inspected.

**Result: Pass.**

### SR-03 — ML Model Integrity

**Objective:** Verify that trained model artifacts are protected against unauthorized modification and that integrity is checked before deployment or use.

**Tools:** sha256sum, Linux CLI, Code Review.

**Procedure:** Review artifact ownership and permissions, verify the hash manifest, inspect the verification function's invocation before loading and pipeline execution, and test tampering in an isolated copy.

```bash
MODEL_DIR='/path/to/model_artifacts'
SERVICE_USER='MODEL_SERVICE_USER'

ls -ld "$MODEL_DIR"
find "$MODEL_DIR" -maxdepth 1 -type f -exec stat -c '%A %U:%G %n' {} \;

sudo -u "$SERVICE_USER" test -w "$MODEL_DIR" \
  && echo 'FAIL: Service can write to artifact directory' \
  || echo 'Directory is not writable by the service (verify account and command status)'
```

For a SHA-256 manifest in `sha256sum` format, run the integrity check from the artifact directory. Use the actual manifest filename and the independently trusted release hash:

```bash
cd "$MODEL_DIR" || exit 1
sha256sum -c SHA256_MANIFEST
sha256sum SHA256_MANIFEST
```

Compare the manifest's digest with the pinned release record. A manifest kept alongside artifacts is insufficient on its own if an attacker can replace both.

For a safe negative test, copy the bundle to a disposable directory and modify only a copied artifact:

```bash
LAB_DIR=$(mktemp -d)
cp -a "$MODEL_DIR/." "$LAB_DIR/"
cd "$LAB_DIR" || exit 1
ARTIFACT='COPIED_MODEL_FILENAME'
sha256sum -c SHA256_MANIFEST
# If the copied file is read-only, allow the lab owner to edit the copy only.
chmod u+w "$ARTIFACT"
printf '\nINTEGRITY_TEST\n' >> "$ARTIFACT"
sha256sum -c SHA256_MANIFEST
```

The altered file should fail verification. In a separate test harness, invoke the same application integrity-verification routine on the copied bundle and confirm that model loading is refused. Do not start the production service using a tampered bundle.

**Expected result:** Runtime identities cannot modify or delete protected model artifacts; valid artifacts pass verification; modified artifacts are detected and rejected before use.

**Reported outcome:** Artifact write restrictions, integrity verification before loading and during pipeline execution, tampering detection, and rejection of a modified model were documented. The observed artifact permissions restricted writes to authorized ownership.

**Result: Pass.**

### SR-04 — Authentication and Mandatory Two-Factor Authentication

**Objective:** Verify successful user authentication and mandatory 2FA for Security Analysts and Administrators.

**Tools:** Web Browser, Authenticator, Burp Suite.

**Procedure:**

1. Use an approved test account for each role. On first login, verify that MFA enrollment is required where not yet configured.
2. Enter valid credentials and verify redirection to the OTP verification step rather than the protected dashboard.
3. Before completing 2FA, request a protected page using the browser or Burp Suite Repeater with the same partially authenticated session.
4. Verify that access is refused until a valid OTP is submitted.
5. Submit a valid OTP and verify redirection to the corresponding role's authorized page.
6. For subsequent logins, verify that OTP verification is still required; re-enrollment is not required on every login.

| Test case | Expected behavior |
|---|---|
| Analyst valid password, OTP pending | 2FA required |
| Analyst requests protected alerts before OTP | Access denied |
| Analyst valid OTP | Analyst dashboard allowed |
| Administrator valid password, OTP pending | 2FA required |
| Administrator requests protected page before OTP | Access denied |
| Administrator valid OTP | Administrator page allowed |

Use Burp Suite to inspect the actual captured requests and responses; application-specific callback JSON and session tokens are intentionally omitted. An HTTP success status alone does not establish authenticated access.

**Expected result:** Password authentication alone does not grant access to protected functionality; both roles must complete 2FA.

**Reported outcome:** Both roles were redirected to 2FA after successful password verification. Backend checks denied protected access before OTP completion, and valid OTP verification enabled the corresponding authorized pages.

**Result: Pass.**

### SR-05 — Dedicated Service Identities and Least Privilege

**Objective:** Verify the use of dedicated service identities and enforcement of least-privilege permissions.

**Tools:** PostgreSQL (psql), Linux CLI.

**Procedure:** Inspect service runtime identities and their operating-system permissions on the application and ML servers. Inspect dedicated database accounts, memberships, and privileges.

```bash
SERVICE_UNIT='SERVICE_UNIT_NAME'
SERVICE_USER='SERVICE_ACCOUNT_NAME'

systemctl show "$SERVICE_UNIT" -p User -p Group -p MainPID
ps -o user,group,pid,comm -p "$(systemctl show "$SERVICE_UNIT" -p MainPID --value)"
id "$SERVICE_USER"
sudo -l -U "$SERVICE_USER"
```

Do not publish raw environment variables or command-line arguments that may contain secrets.

```sql
SELECT rolname, rolcanlogin, rolsuper, rolcreatedb,
       rolcreaterole, rolreplication, rolbypassrls
FROM pg_roles
WHERE rolname IN ('mubsir_app', 'mubsir_model', 'integration_process')
ORDER BY rolname;
```

```sql
SELECT grantee, table_schema, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE grantee IN ('mubsir_app', 'mubsir_model', 'integration_process')
ORDER BY grantee, table_schema, table_name, privilege_type;
```

Direct grants are not the complete effective privilege set. Check inherited roles, ownership, and `PUBLIC` permissions as well. The following read-only query checks effective privileges for a selected table:

```sql
SELECT
    has_table_privilege('mubsir_app', 'public.audit_logs', 'SELECT') AS can_read,
    has_table_privilege('mubsir_app', 'public.audit_logs', 'INSERT') AS can_insert,
    has_table_privilege('mubsir_app', 'public.audit_logs', 'UPDATE') AS can_update,
    has_table_privilege('mubsir_app', 'public.audit_logs', 'DELETE') AS can_delete;
```

Verify that service accounts cannot assume the PostgreSQL superuser role. Use a separate local test session for each service identity or an authorized administrator's `SET SESSION AUTHORIZATION` simulation:

```sql
SET SESSION AUTHORIZATION mubsir_app;
SELECT current_user, session_user;
SET ROLE postgres;
-- Expected: permission denied.
RESET SESSION AUTHORIZATION;
```

Repeat for the model identity. A session-authorization simulation checks privileges but does not verify network authentication.

**Expected result:** Services run under dedicated non-root identities, do not possess unnecessary administrative permissions, and have only the database privileges required for their assigned functions.

**Reported outcome:** Dedicated database service accounts and least-privilege assignments were verified. Application and model service identities were inspected; unauthorized elevation to the PostgreSQL superuser role was denied in the assessed tests.

**Result: Pass.**

### SR-06 — Security Audit Logging and Log Protection

**Objective:** Verify security audit logging and protection against unauthorized modification and deletion.

**Tools:** Web Browser, PostgreSQL (psql).

**Procedure:** Generate controlled application actions and verify corresponding audit entries through the authorized audit-log interface. Check the database permissions that protect stored audit records.

Representative observed event categories include successful logins, logouts, and insider-management actions. Check the actual event names, actor, timestamp and outcome in the local environment without exporting identities or sensitive details.

```sql
-- Inspect the schema without printing audit record contents.
\d public.audit_logs
```

```sql
SELECT COUNT(*) AS audit_record_count FROM public.audit_logs;

SELECT role_name,
       has_table_privilege(role_name, 'public.audit_logs', 'UPDATE') AS can_update,
       has_table_privilege(role_name, 'public.audit_logs', 'DELETE') AS can_delete,
       has_table_privilege(role_name, 'public.audit_logs', 'TRUNCATE') AS can_truncate
FROM (VALUES ('mubsir_app'), ('mubsir_model'), ('integration_process')) AS r(role_name);
```

Use the relevant restricted role for the negative test. A rollback-protected, zero-row statement can test authorization without touching actual records. If a statement is accepted, inspect triggers and perform a separate fixture-based test before drawing conclusions.

```sql
BEGIN;
SET LOCAL ROLE mubsir_app;
DELETE FROM public.audit_logs WHERE FALSE;
-- Expected: permission denied for a role without DELETE privileges.
ROLLBACK;

-- For UPDATE, replace TEST_COLUMN with an existing writable-type column name.
BEGIN;
SET LOCAL ROLE mubsir_app;
UPDATE public.audit_logs SET TEST_COLUMN = TEST_COLUMN WHERE FALSE;
-- Expected: permission denied for a role without UPDATE privileges.
ROLLBACK;
```

Run these blocks in an interactive authorized administrator session, separately if an error stops script execution. A zero-row test does not exercise row-level triggers; it tests statement permissions.

**Expected result:** Tested security events are recorded and accessible to authorized viewers. Restricted identities cannot modify or delete existing audit records.

**Reported outcome:** Audit events were visible in the application, and unauthorized modification and deletion of audit records were rejected in the database tests. This does not establish immutability against a database superuser or comprehensive coverage of every possible security event.

**Result: Pass.**

### SR-07 — Rate Limiting

**Objective:** Verify enforcement of rate limiting against excessive requests to protected system services.

**Tools:** cURL, Nginx, Linux CLI.

**Procedure:** Inspect the active reverse-proxy configuration, verify enforcement mode, issue a bounded request burst against the authorized test application, and correlate the responses with Nginx logs.

```bash
sudo nginx -t
sudo nginx -T 2>&1 | grep -E 'limit_req_zone|limit_req |limit_req_status|limit_req_dry_run|limit_conn_zone|limit_conn |limit_conn_status|limit_conn_dry_run'
```

The documented configuration used request zones for page, callback, static and global traffic, along with a connection limit. Request and connection limit rejection status was configured as HTTP 429. The page rate was 2 requests/second with burst allowance; callback and static routes used separate limits.

The following bounded reproduction example is intended only for the team's test instance during an approved testing window:

```bash
export APP_URL='https://APP_HOST/'

curl -sS -o /dev/null -w '%{http_code}\n' --max-time 10 "$APP_URL"

seq 1 40 | xargs -P 8 -I '{}' sh -c '
  curl -sS -o /dev/null -w "%{http_code}\n" --max-time 10 "$APP_URL"
' | sort | uniq -c
```

```bash
sudo grep -E 'limiting requests|limiting connections' /var/log/nginx/error.log | tail -n 10
sudo awk '$9 == 429' /var/log/nginx/access.log | tail -n 10
```

Do not publish raw log lines; summarize status codes and redact client information. A delayed response or client timeout is not proof of a rate-limit rejection.

**Expected result:** Ordinary requests are served, while excessive requests are limited or rejected according to the configured policy. Rejections should be identifiable through HTTP 429 and matching log evidence.

**Reported outcome:** Nginx configuration and HTTP 429 access-log entries confirmed rate-limit enforcement at the reverse proxy. Some client-side burst tests returned successful responses or a timeout; those results alone did not prove 429 enforcement. Log correlation to a specific burst and per-original-client isolation behind the local proxy were not fully established. Coverage of enterprise ingestion and every backend endpoint was not demonstrated.

**Result: Pass (verified Nginx scope; additional end-to-end validation recommended).**

### SR-08 — Account Lockout

**Objective:** Verify account lockout after five consecutive failed login attempts and enforcement of the lockout duration.

**Tools:** Web Browser (Burp Suite used in related brute-force testing).

**Procedure:** Use a disposable test account. Do not test against real employees or lock out administrator accounts needed for recovery.

1. Submit an incorrect password and observe the remaining-attempts feedback.
2. Continue until five consecutive failures have occurred.
3. Verify that the account is temporarily locked and that correct credentials cannot bypass the active lockout.
4. After expiry, verify normal authentication can resume.
5. Repeat the controlled failed-attempt sequence and verify the longer lockout duration.

Optional read-only aggregate check for active lockouts:

```sql
SELECT COUNT(*) FILTER (WHERE locked_until > CURRENT_TIMESTAMP) AS active_lockouts,
       COUNT(*) FILTER (WHERE failed_login_attempts >= 5) AS accounts_at_attempt_threshold
FROM public."system users auth";
```

The optional query is a supplemental reproduction check, not a replacement for the documented browser tests.

**Expected result:** The fifth consecutive failed attempt triggers temporary lockout; active lockout is enforced even if correct credentials are supplied; repeat lockout follows the configured escalation policy.

**Reported outcome:** The remaining-attempt notification, initial 15-minute lockout, and extension to 30 minutes after repeated lockout were documented.

**Result: Pass.**

### SR-09 — Encryption of Data in Transit

**Objective:** Verify protection of sensitive data in transit using TLS 1.3, with TLS 1.2 permitted where compatibility is required.

**Tools:** Tcpdump, Wireshark; OpenSSL and PostgreSQL provide supplemental checks from network security testing.

**Procedure:** Capture authorized traffic while generating a normal application operation across each of the four communication paths.

| Communication path | Service port |
|---|---|
| Client → Application Server | 443 |
| Application Server → Database Server | 5432 |
| ML Model Server → Database Server | 5432 |
| Application Server → ML Model API | 8000 (assessed deployment) |

Use the interface carrying the actual application traffic, such as the authorized overlay interface for inter-server communication. Capture only the relevant test connection, not unrelated users' traffic.

```bash
IFACE='CAPTURE_INTERFACE'
PEER='AUTHORIZED_PEER_ADDRESS'
PORT='SERVICE_PORT'

umask 077
sudo tcpdump -i "$IFACE" -nn -s 0 -c 100 \
  -w sr09-local.pcap "host $PEER and tcp port $PORT"
```

For an interactive inspection, open the local capture in Wireshark:

```text
tls.handshake

tls.record.content_type == 23

tls && tcp.port == 5432

tls && tcp.port == 443

tls && tcp.port == 8000
```

If the protocol is not automatically decoded on a nonstandard port, use Wireshark's Decode As feature where appropriate. Inspect the Server Hello supported version and negotiated cipher suite; TLS 1.3 records may use a legacy record version, so the record-layer version alone is not reliable. Confirm that application traffic is encrypted rather than directly readable as plaintext. Do not export captures to the public repository.

Supplementary certificate and protocol validation examples:

```bash
openssl s_client -connect APP_HOST:443 -servername APP_HOST \
  -verify_hostname APP_HOST -verify_return_error -tls1_3 </dev/null

openssl s_client -starttls postgres -connect DB_IP:5432 \
  -CAfile /path/to/trusted-db-ca.pem -verify_ip DB_IP \
  -verify_return_error -tls1_3 </dev/null

openssl s_client -connect MODEL_IP:8000 \
  -CAfile /path/to/trusted-model-ca.pem -verify_ip MODEL_IP \
  -verify_return_error -tls1_3 </dev/null
```

Use `-verify_hostname` rather than `-verify_ip` if the deployment connects using a certificate DNS identity. Test TLS 1.2 separately when required. Do not disable certificate validation for a trust-verification test.

For PostgreSQL, inspect negotiated encryption on established sessions:

```sql
SELECT a.usename, s.ssl, s.version, s.cipher
FROM pg_stat_activity AS a
JOIN pg_stat_ssl AS s ON a.pid = s.pid
WHERE a.client_addr IS NOT NULL;
```

An empty result means no matching connection was active at the time; it is not evidence of either encryption or plaintext transport.

**Expected result:** All assessed communication paths use permitted TLS versions, with encrypted application data; server identity validation succeeds when checked with the correct trust anchors.

**Reported outcome:** Wireshark evidence documented TLS encryption on all four assessed paths. Related network tests verified TLS 1.2/1.3 support and rejection or absence of TLS 1.0/1.1. A database certificate identity mismatch identified during testing was remediated and certificate validation subsequently succeeded. Passive capture verifies observed confidentiality, not resistance to every active interception scenario.

**Result: Pass.**

### SR-10 — Protection of Activity Logs, Behavioral Data and Detection Results

**Objective:** Verify protection of activity logs, behavioral records, model-development datasets, ground-truth labels, and historical detection results against unauthorized modification or deletion.

**Tools:** PostgreSQL (psql).

**Procedure:** Review effective database privileges and data-integrity triggers. Inspect restrictions for protected tables and verify unauthorized operations using disposable fixtures or a rollback-protected test transaction. Also review the release-integrity controls for model-development datasets where they are stored as files.

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

```sql
SELECT grantee, table_schema, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE grantee IN ('mubsir_app', 'mubsir_model', 'integration_process')
ORDER BY grantee, table_name, privilege_type;
```

```sql
SELECT n.nspname AS schema_name,
       c.relname AS table_name,
       t.tgname AS trigger_name,
       t.tgenabled AS enabled_state,
       pg_get_triggerdef(t.oid) AS trigger_definition
FROM pg_trigger AS t
JOIN pg_class AS c ON c.oid = t.tgrelid
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE NOT t.tgisinternal AND n.nspname = 'public'
ORDER BY table_name, trigger_name;
```

Review output locally; do not publish sensitive trigger definitions. Inspect table ownership and inherited privileges before determining whether an identity can bypass a control.

For example, inspect effective privileges for the behavioral feature table:

```sql
SELECT role_name,
       has_table_privilege(role_name, 'public.behavior_features', 'UPDATE') AS can_update,
       has_table_privilege(role_name, 'public.behavior_features', 'DELETE') AS can_delete
FROM (VALUES ('mubsir_app'), ('mubsir_model'), ('integration_process')) AS r(role_name);
```

Some authorized processing identities may legitimately require write access. Evaluate privileges against the intended workflow, rather than requiring every identity to be read-only. For a guarded historical result, test the actual business rule with an isolated fixture that has reached the protected review state, and confirm the attempted change is rejected and the original record is preserved. Do not run destructive statements against real records.

Supplementary check for a trusted release manifest covering development data and labels:

```bash
# Run from the relevant verified release directory.
sha256sum -c DATASET_SHA256_MANIFEST
```

This is applicable only if the release provides such a manifest in the expected format. A digest check detects alteration; it does not itself prevent deletion or unauthorized writes.

**Expected result:** Unauthorized identities cannot alter or delete protected records, and applicable integrity rules prevent invalid changes to historical detection results. Released datasets and labels are protected by their intended access and integrity controls.

**Reported outcome:** Database permissions and integrity triggers were documented under SR-10. The assessed system included protection for reviewed historical results. The reported Pass is retained; the available Appendix E evidence does not separately establish a negative modification/deletion test for every asset named in the broad requirement. File-integrity controls and database protections should be evaluated separately.

**Result: Pass (reported; coverage limitation noted).**

### SR-11 — Detection of Ingestion or Processing Failures and Controlled Recovery

**Objective:** Verify detection and reporting of log ingestion or processing failures and support for controlled recovery.

**Current status:** A complete enterprise ingestion failure-detection, reporting and recovery workflow was not implemented and verified within the current project scope.

**Future verification:** Introduce a controlled ingestion or processing failure, verify detection and operator notification, restore the dependency, and confirm controlled replay or recovery without duplicate or silently lost records. No successful recovery test is claimed here.

**Tools:** —

**Result: Not Implemented.**

### SR-12 — Data Retention and Controlled Deletion

**Objective:** Verify enforcement of data retention and controlled deletion policies for logs and records.

**Current status:** A complete enterprise retention and deletion policy was deferred. Operating-system log rotation, if configured, does not establish application-wide retention compliance.

**Future verification:** Define approved retention periods, verify access-controlled deletion of expired records using synthetic fixtures, and confirm protection of records subject to investigation or retention holds.

**Tools:** —

**Result: Not Implemented.**

### SR-13 — Enterprise Log Source Authentication and Authorization

**Objective:** Verify authentication and authorization of enterprise log sources before accepting activity records.

**Current status:** Enterprise log-source integration and its source-identity verification workflow were deferred. Authentication of the existing ML API is not equivalent to authentication of enterprise log producers.

**Future verification:** Test an approved source, an unknown source, invalid or revoked credentials, and a source attempting an unauthorized submission. Verify that only approved sources can submit activity data.

**Tools:** —

**Result: Not Implemented.**

### SR-14 — Incoming Log Validation

**Objective:** Verify validation of incoming log data against predefined formats, schema constraints, and size limits.

**Current status:** The complete live enterprise log ingestion validation control was not implemented and verified. Dataset validation and ML API input validation do not by themselves establish this requirement.

**Future verification:** Submit valid and invalid synthetic log records, including missing required fields, invalid data types, malformed timestamps and oversized records. Confirm invalid submissions are rejected or quarantined according to the approved policy.

**Tools:** —

**Result: Not Implemented.**

### SR-15 — User Input Validation

**Objective:** Verify validation of user inputs against predefined formats, allowed values, and input rules.

**Tools:** Web Browser, Burp Suite.

**Procedure:** Test each input using valid and invalid values through the normal UI. Where applicable, inspect the corresponding request in Burp Suite Repeater and change only the tested input to determine whether backend validation remains effective independently of frontend constraints.

The following coverage matrix reflects documented input areas and representative reproduction cases. Exact field-specific payloads are not presented as verbatim historical requests.

| Input area | Representative validation cases |
|---|---|
| Login fields | Missing required values, malformed values |
| 2FA OTP | Non-numeric input, fewer/more than six digits |
| Registration first name | Invalid format or characters under the configured rule |
| Registration middle name | Optional empty value; invalid format when populated |
| Registration last name | Invalid format or characters under the configured rule |
| Registration email | Invalid email format |
| User management search | Unexpected or oversized input under the applicable rule |
| Insider management search | Unexpected or oversized input under the applicable rule |
| Add insider form | Missing or malformed required values |
| Audit logs search | Unexpected input; safe handling of text |
| Alerts search | Unexpected input; safe handling of text |
| Analyst note | Required format/length where applicable; safe text handling |
| Date filters | Invalid dates and values outside allowed ranges |

Illustrative synthetic input values:

```text
OTP (invalid): abc123
OTP (invalid): 12345
OTP (invalid): 1234567
Email (invalid): user-example.test
Date (invalid): 2011-02-30
Date (invalid): 2011-13-01
```

Free-text fields and search fields do not necessarily need to reject every unusual character. They must handle input safely according to the intended functionality, without executing it or changing query semantics. SQL injection and XSS are separately documented in the penetration testing assessment.

For backend checks, capture the genuine request from an authorized test session; substitute the chosen invalid field value and resend. Preserve all other valid request fields. Do not include real session cookies or the full sensitive callback body in this document.

**Expected result:** Valid input is accepted according to the field rules. Invalid constrained input is rejected or safely handled; it cannot cause an unauthorized state change. Frontend checks do not replace backend validation.

**Reported outcome:** The final traceability table marks SR-15 Pass. Appendix E documents representative checks across login, OTP, registration, management, search and analyst-note inputs. This is scoped to the assessed input points.

**Result: Pass.**

### SR-16 — Regular Backups and Data Recovery

**Objective:** Verify regular database backups, secure backup storage, and data recovery.

**Current status:** Manual database backup activity was performed during development, but the complete regular backup schedule, secure backup retention/storage policy and validated recovery workflow were not implemented and verified as a requirement.

**Future verification:** Establish scheduled backups, restrict backup access, verify integrity and encryption of stored copies, perform a restore in an isolated environment, and measure recovery against approved objectives.

**Tools:** — (no completed requirement-level verification).

**Result: Not Implemented.**

### SR-17 — Real-Time Password Strength Assessment

**Objective:** Verify real-time password strength assessment and visual feedback.

**Tools:** Web Browser.

**Procedure:** Open the registration or password-entry interface used for strength assessment. Enter synthetic password samples representing different strength levels and observe feedback while typing, without submitting real credentials.

| Test case | Documented strength indication |
|---|---|
| Weak password | 1/5 |
| Good password | 3/5 |
| Strong password | 5/5 |

The exact sample passwords are intentionally excluded. The strength indicator is a usability control; it does not replace backend password policy enforcement or guarantee resistance to guessing.

**Expected result:** The strength indicator updates in real time and distinguishes weak, good and strong passwords.

**Reported outcome:** Real-time visual feedback was documented at 1/5, 3/5 and 5/5.

**Result: Pass.**

### SR-18 — Password Policy Enforcement

**Objective:** Verify password policy enforcement, including length and complexity requirements.

**Tools:** Web Browser, Burp Suite.

**Procedure:** Test each password constraint independently using a disposable registration account or approved test workflow. Keep unrelated fields valid. Attempt the same invalid input through a captured request where appropriate to verify backend enforcement rather than relying only on UI restrictions.

| Test case | Expected behavior |
|---|---|
| Password below configured minimum length | Rejected |
| Missing uppercase letter | Rejected |
| Missing lowercase letter | Rejected |
| Missing digit | Rejected |
| Missing special character | Rejected |
| Password longer than 64 characters | UI limits entry and backend rejects an oversized submitted value |
| Password satisfying all configured conditions | Accepted by the password policy (subject to other registration rules) |

Generate synthetic boundary samples locally. Set the minimum length to the actual documented configuration; it is not assumed here.

```python

# Synthetic test inputs only; never use these as real account credentials.
base = "Aa1!" + "x" * 60
assert len(base) == 64
oversized = base + "x"
assert len(oversized) == 65

samples = {
    "too_short": "Aa1!",
    "missing_uppercase": "a" * 20 + "1!",
    "missing_lowercase": "A" * 20 + "1!",
    "missing_digit": "Aa!" + "x" * 20,
    "missing_special": "Aa1" + "x" * 20,
    "maximum_length": base,
    "over_maximum": oversized,
}
for name, value in samples.items():
    print(f"{name}: {len(value)} characters")
```

Use the sample values only as local test inputs. Verify backend rejection of the 65-character sample by changing the password field in a genuine captured registration request. Do not publish the request, cookies or resulting credentials. Ensure that a UI truncation is not mistaken for a backend rejection test.

**Expected result:** Passwords violating the configured length or complexity rules are rejected; valid passwords can proceed through the normal registration workflow.

**Reported outcome:** Rejections for insufficient length and each missing complexity category were documented. Both the frontend maximum length of 64 characters and the backend rejection of an oversized password were assessed.

**Result: Pass.**

## 4. Deferred requirements and scope limitations

The remaining five security requirements were deferred due to the current project scope and are intended to be implemented during deployment in a real-world enterprise environment.

The academic implementation and its authorized test environment are not equivalent to a production enterprise deployment. Reported results should be interpreted within the tested scope, including the specific limitations noted for SR-07 and SR-10. The partial manual backup activity under SR-16 does not constitute a verified regular backup and recovery control.

## 5. Supporting documentation

- Mubsir project report, Chapter 4: Security Requirements Specification.
- Mubsir project report, Section 7.3: Security Test Results and Verification.
- Mubsir project report, Appendix E: Security Requirements Testing.
- Latest project traceability table: SR-07 and SR-15 updated to Pass after the earlier report version.
- Related vulnerability assessment, penetration testing and hardening documentation in this security directory.

This public document intentionally omits screenshots and raw evidence. The original evidence remains in the private project documentation. Commands should be reviewed and adapted before reuse in an authorized environment.
