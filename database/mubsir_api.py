"""
Connection to the MUBSIR detection API (Run Today button and API health checks) — HTTPS only.

Configure MUBSIR_API_URL, MUBSIR_API_KEY, and MUBSIR_API_CA in the deployment environment.
The API certificate is verified against MUBSIR_API_CA before the X-API-Key header is sent.
A plain http:// URL is refused, so the API key is never sent without TLS.
"""
import os

import requests


class InsecureApiConfig(RuntimeError):
    pass


def api_config():
    url = os.environ.get("MUBSIR_API_URL", "").strip().rstrip("/")
    if not url:
        raise InsecureApiConfig("MUBSIR_API_URL must be configured")
    if not url.lower().startswith("https://"):
        raise InsecureApiConfig("MUBSIR_API_URL must use https:// (the API key is never sent unencrypted)")
    api_key = os.environ.get("MUBSIR_API_KEY", "").strip()
    if not api_key:
        raise InsecureApiConfig("MUBSIR_API_KEY must be configured")
    ca = os.environ.get("MUBSIR_API_CA", "")
    if not ca or not os.path.isfile(ca):
        raise InsecureApiConfig("MUBSIR_API_CA must point to the MUBSIR API CA certificate")
    return url, {"X-API-Key": api_key}, ca


def api_get(path, timeout=5):
    url, headers, ca = api_config()
    return requests.get(f"{url}{path}", headers=headers, timeout=timeout, verify=ca)


def api_post(path, json=None, timeout=15):
    url, headers, ca = api_config()
    return requests.post(f"{url}{path}", headers=headers, json=json or {}, timeout=timeout, verify=ca)
