"""Faz 2: Veo 3.1 Lite on Vertex AI. Writes the video straight into Cloud Storage."""
import time

from google import genai
from google.genai import types

from . import config


class VideoBlocked(Exception):
    """Veo refused the prompt (safety filter). The caller should try a new prompt."""


class VideoTransient(Exception):
    """Temporary Veo/Vertex problem. The caller should wait and retry the same prompt."""


def generate(prompt: str, day: str, attempt: int) -> str:
    client = genai.Client(vertexai=True, project=config.PROJECT_ID, location=config.REGION)
    op = client.models.generate_videos(
        model=config.VEO_MODEL,
        prompt=prompt,
        config=types.GenerateVideosConfig(
            aspect_ratio="9:16",
            resolution=config.VEO_RESOLUTION,
            duration_seconds=config.VEO_DURATION,
            number_of_videos=1,
            generate_audio=True,
            person_generation="allow_adult",
            output_gcs_uri=f"gs://{config.BUCKET}/videos/{day}/try{attempt}/",
        ),
    )
    deadline = time.time() + 15 * 60
    while not op.done:
        if time.time() > deadline:
            raise TimeoutError("Veo did not finish within 15 minutes")
        time.sleep(15)
        op = client.operations.get(op)

    if op.error:
        # 8 RESOURCE_EXHAUSTED, 9 FAILED_PRECONDITION ("try again in a few minutes"), 13 INTERNAL, 14 UNAVAILABLE
        if op.error.get("code") in (8, 9, 13, 14):
            raise VideoTransient(f"Veo temporary error: {op.error}")
        raise RuntimeError(f"Veo error: {op.error}")
    resp = op.response
    videos = (resp.generated_videos if resp else None) or []
    if not videos:
        reasons = getattr(resp, "rai_media_filtered_reasons", None) if resp else None
        raise VideoBlocked(f"Veo returned no video (filtered: {reasons})")
    return videos[0].video.uri  # gs://bucket/videos/<day>/tryN/....mp4
