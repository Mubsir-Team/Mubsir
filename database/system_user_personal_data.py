"""System Users personal-field encryption helpers."""
from sqlalchemy import text
from database.field_encryption import encrypt_field, decrypt_field

PERSONAL_FIELDS = (
    "first_name", "middle_name", "last_name", "full_name", "email"
)

def encrypt_personal_value(value):
    if value is None or value == "":
        return value
    return encrypt_field(value)

def decrypt_user_row(row):
    if row is None:
        return None
    data = dict(row)
    for field in PERSONAL_FIELDS:
        if field in data:
            data[field] = decrypt_field(data[field])
    return data

def email_exists(conn, email):
    """Check normalized System Users emails under a transaction lock."""
    if not isinstance(email, str) or not email.strip():
        return False

    normalized = email.strip().casefold()
    conn.execute(text("SELECT pg_advisory_xact_lock(734921806114)"))

    stored_values = conn.execute(text("""
        SELECT email
        FROM "system users auth"
        WHERE email IS NOT NULL AND email <> ''
    """)).scalars().all()

    for stored in stored_values:
        plain = decrypt_field(stored)
        if plain is None:
            raise RuntimeError(
                "An existing System Users email could not be decrypted."
            )
        if plain.strip().casefold() == normalized:
            return True

    return False
