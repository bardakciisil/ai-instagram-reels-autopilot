"""Central settings. Secrets come from environment variables (Cloud Run injects them from Secret Manager)."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent

PROJECT_ID = os.environ.get("GCP_PROJECT", "")
REGION = os.environ.get("GCP_REGION", "us-central1")
BUCKET = os.environ.get("GCS_BUCKET", "")
RUNNER_SA = f"pinkworld-runner@{PROJECT_ID}.iam.gserviceaccount.com"
TZ = ZoneInfo("Europe/Istanbul")

CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
VEO_MODEL = os.environ.get("VEO_MODEL", "veo-3.1-lite-generate-001")
VEO_RESOLUTION = os.environ.get("VEO_RESOLUTION", "1080p")
VEO_DURATION = int(os.environ.get("VEO_DURATION", "8"))

GRAPH_VERSION = os.environ.get("GRAPH_VERSION", "v23.0")

STYLE_FILE = ROOT / "data" / "reference_prompts.md"
TOPICS_FILE = ROOT / "data" / "topics.yaml"

# Secret names in Secret Manager (also the env var names).
SECRET_IG_TOKEN = "IG_ACCESS_TOKEN"


def env(name: str, required: bool = True) -> str:
    value = os.environ.get(name, "").strip()
    if required and not value:
        raise RuntimeError(f"Missing environment variable: {name}")
    return value
