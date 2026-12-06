# PostgreSQL Database Security Testing

> **Scope and evidence:** Authorized Mubsir academic environment only. This is sanitized documentation of reported tests, not a new live assessment. Command examples reconstruct the checks when verbatim commands are unavailable. Replace uppercase placeholders locally with authorized values. Never commit addresses, credentials, tokens, keys, raw logs, captures or sensitive configuration. Use disposable accounts and fixtures for state-changing tests. Results apply only to the tested scope.

This guide consolidates database-specific verification without creating additional test IDs. See [VA-14–VA-21](Vulnerability_Assessment.md#postgresql-database-server), [PT-17–PT-22](Penetration_Testing.md#postgresql-database-server), and SR-01, SR-02, SR-05, SR-06, SR-09 and SR-10 in the [requirements file](Security_Requirements_Verification.md).

## Connect to the authorized database

```bash
sudo -u postgres psql -d "$DB_NAME"
```

## Inspect authentication, TLS and roles

```sql
SHOW ssl;
SHOW ssl_min_protocol_version;
SHOW password_encryption;
SELECT line_number,type,auth_method,error FROM pg_hba_file_rules;
SELECT rolname,rolcanlogin,rolsuper,rolcreaterole,rolcreatedb,rolbypassrls
FROM pg_roles WHERE rolname !~ '^pg_';
SELECT grantee,table_name,privilege_type FROM information_schema.role_table_grants
WHERE table_schema='public';
SELECT grantee,table_name,column_name,privilege_type
FROM information_schema.column_privileges WHERE table_schema='public';
```

Review ownership, role memberships, PUBLIC grants, inheritance, functions and effective permissions. The original assessment verified separate application and model accounts and non-login privilege roles. Results are scoped to inspected objects.

## Encrypted vs plaintext connections (PT-19, SR-09)

```bash
psql "host=$DB_HOST port=$DB_PORT dbname=$DB_NAME user=$DB_APP_USER sslmode=verify-full sslrootcert=$DB_CA connect_timeout=5"
psql "host=$DB_HOST port=$DB_PORT dbname=$DB_NAME user=$DB_APP_USER sslmode=disable gssencmode=disable connect_timeout=5"
```

Use an authorized client host and enter credentials through an approved local method. Expected: certificate-validated TLS connection succeeds, plaintext connection rejected. Plaintext attempt was rejected in the reported test; certificate validation separately succeeded after SAN correction.

```sql
SELECT a.pid,s.ssl,s.version,s.cipher
FROM pg_stat_activity a JOIN pg_stat_ssl s USING(pid)
WHERE a.client_addr IS NOT NULL;
```

No active remote sessions means there is no session evidence; generate approved traffic first. Do not export addresses or query contents.

## Privilege escalation (PT-20)

Use the real restricted service login in the lab, or simulate it with an authorized database administrator using psql variable `test_role` set to the local role name.

```sql
SET SESSION AUTHORIZATION :"test_role";
SELECT session_user,current_user;
SET ROLE postgres;
RESET SESSION AUTHORIZATION;
```

Expected and reported: role switch denied for both service accounts. Do not run as an unrestricted administrator without first changing session authorization.

## Audit log protection (PT-22, SR-06)

Inspect effective privileges without exposing records. Set `test_role` in psql to the actual restricted service role. Use an isolated test database and verify the audited table name first.

```sql
SELECT has_table_privilege(:'test_role', 'public.audit_logs', 'UPDATE') AS can_update,
       has_table_privilege(:'test_role', 'public.audit_logs', 'DELETE') AS can_delete;
```

Negative checks with no target rows, using separate transactions; these test statement authorization, not every row-level policy. The original report documents UPDATE/DELETE denial and rollback.

```sql
BEGIN;
SET LOCAL ROLE :"test_role";
DELETE FROM public.audit_logs WHERE FALSE;
ROLLBACK;
```

For UPDATE, choose a real non-sensitive column on a disposable fixture; use `SET column = column WHERE FALSE` and roll back. Never run a broad mutation against live records. Expected: unauthorized statement rejected. Original attempts were denied, with no records changed.

## Integrity triggers (SR-10)

```sql
SELECT n.nspname,c.relname,t.tgname,t.tgenabled
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE NOT t.tgisinternal AND n.nspname='public';
```

Review trigger behavior and grants with authorized fixture records. A trigger inventory does not by itself prove every protected operation is rejected. Database owners and superusers remain part of the trust boundary.

## Backup scope (SR-16)

A manual backup was created during project work, but scheduled backup, secure retention and tested recovery were not fully verified. Do not mark SR-16 as Pass. Future enterprise deployment should include automated encrypted backups, restricted storage, independent restore tests and retention controls.
