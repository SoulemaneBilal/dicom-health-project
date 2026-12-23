import base64
from typing import Any

import httpx

from dicom_health_project.core.config import settings
from dicom_health_project.services.dicom_parser import dicom_to_png_bytes

DEFAULT_PROMPT = (
    "You are a clinical radiology assistant. Analyze this medical image "
    "and provide a concise, structured summary of visible findings and "
    "suggested follow-up if needed. Remind that this is AI-assisted and "
    "requires validation by a licensed radiologist."
)


async def analyze_dicom_with_medgemma(
    dcm_bytes: bytes,
    metadata: dict[str, Any],
    prompt: str = DEFAULT_PROMPT,
) -> dict[str, Any]:
    """Run MedGemma inference on a DICOM image and return a structured result."""
    modality = metadata.get("modality") or "UNKNOWN"

    if settings.medgemma_mode == "mock":
        return {
            "model": f"{settings.medgemma_model} (mock)",
            "modality": modality,
            "summary": (
                f"Mock AI analysis for {modality} study "
                f"({metadata.get('rows', 0)}x{metadata.get('columns', 0)} px). "
                "No acute abnormality simulated."
            ),
            "findings": [],
            "disclaimer": "AI-generated output — must be reviewed by a qualified clinician.",
        }

    # Convert DICOM pixels to normalized PNG and encode as base64
    png_bytes = dicom_to_png_bytes(dcm_bytes)
    image_b64 = base64.b64encode(png_bytes).decode("utf-8")

    payload = {
        "model": settings.medgemma_model,
        "prompt": f"Modality: {modality}. {prompt}",
        "images": [image_b64],
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(settings.medgemma_api_url, json=payload)
        response.raise_for_status()
        data = response.json()

    return {
        "model": settings.medgemma_model,
        "modality": modality,
        "summary": data.get("response", "").strip(),
        "findings": data.get("findings", []),
        "disclaimer": "AI-generated output — must be reviewed by a qualified clinician.",
    }
