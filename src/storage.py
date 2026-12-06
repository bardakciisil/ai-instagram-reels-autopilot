"""Faz 3: short-lived signed HTTPS URL for a gs:// object, so Instagram can fetch the video."""
from datetime import timedelta

import google.auth
import google.auth.transport.requests
import requests
from google.cloud import storage

from . import config


def signed_url(gs_uri: str, hours: int = 3) -> str:
    bucket_name, blob_name = gs_uri.removeprefix("gs://").split("/", 1)
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    blob = storage.Client(project=config.PROJECT_ID, credentials=creds).bucket(bucket_name).blob(blob_name)
    # Cloud Run credentials have no private key, so sign through the IAM signBlob API.
    sa_email = getattr(creds, "service_account_email", None)
    if not sa_email or sa_email == "default":
        sa_email = config.RUNNER_SA
    kwargs = {
        "version": "v4", "expiration": timedelta(hours=hours), "method": "GET",
        "service_account_email": sa_email, "access_token": creds.token,
    }
    url = blob.generate_signed_url(**kwargs)
    r = requests.head(url, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"Signed URL not reachable (HTTP {r.status_code})")
    return url
