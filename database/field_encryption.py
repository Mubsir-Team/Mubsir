"""
Encryption of personal information stored in PostgreSQL.

Reuses the application's existing Fernet key and loader (auth.tfa.tfa_service).
No key is generated, stored or logged here.

Fernet ciphertext is randomised, so it cannot be searched with SQL. Searching
uses HMAC-SHA256 "blind index" values. Their key is derived from the existing
key with HKDF, so the encryption key itself is never used for two purposes and
no additional secret has to be managed.
"""

import base64
import hashlib
import hmac
import logging
import unicodedata
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from auth.tfa.tfa_service import _get_encryption_key


logger = logging.getLogger(__name__)

# Every Fernet token starts with these characters (version byte 0x80 followed by
# a 64-bit timestamp). The shortest possible token has 100 characters.
TOKEN_PREFIX = "gAAAAA"
MIN_TOKEN_LENGTH = 100


class FieldEncryptionError(Exception):
    """Encryption is unavailable. Never carries key material or plaintext."""


@lru_cache(maxsize=1)
def _keys():
    """Load the existing key once per process: (cipher, blind index key)."""
    key = _get_encryption_key().strip()
    index_key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"mubsir/insider-blind-index/v1",
    ).derive(base64.urlsafe_b64decode(key))
    return Fernet(key), index_key


def _load_keys():
    try:
        return _keys()
    except Exception as exc:
        # Only the exception type is logged: paths and contents stay private.
        logger.error("Encryption key could not be loaded (%s).", type(exc).__name__)
        raise FieldEncryptionError("Encryption is unavailable.") from None


def is_encrypted(value):
    """True when a stored value has the shape of a Fernet token."""
    return (
        isinstance(value, str)
        and value.startswith(TOKEN_PREFIX)
        and len(value) >= MIN_TOKEN_LENGTH
    )


def encrypt_field(value):
    """Encrypt one value. Already encrypted values are returned unchanged."""
    if not isinstance(value, str) or not value:
        raise FieldEncryptionError("Nothing to encrypt.")
    if is_encrypted(value):
        return value
    cipher, _ = _load_keys()
    return cipher.encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_field(value):
    """
    Return readable text for a stored value.

    Plaintext values (records not migrated yet) are returned unchanged. A value
    that cannot be decrypted returns None: ciphertext is never returned.
    """
    if not is_encrypted(value):
        return value
    try:
        cipher, _ = _load_keys()
        return cipher.decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeError, FieldEncryptionError) as exc:
        logger.error("A stored value could not be decrypted (%s).", type(exc).__name__)
        return None


# --------------------------------------------------------------------------
# BLIND INDEX
# --------------------------------------------------------------------------

def name_words(full_name):
    """Distinct normalised words of a name."""
    normalised = unicodedata.normalize("NFKC", full_name).lower()
    return sorted(set(normalised.split()))


def normalise_email(email):
    return email.strip().lower()


def _blind_index(purpose, value):
    _, index_key = _load_keys()
    message = f"{purpose}:{value}".encode("utf-8")
    return hmac.new(index_key, message, hashlib.sha256).digest()


def name_index(full_name):
    """One keyed hash per word, so names can be searched by whole words."""
    return [_blind_index("name", word) for word in name_words(full_name)]


def email_index(email):
    """Keyed hash of the complete email address."""
    return _blind_index("email", normalise_email(email))
