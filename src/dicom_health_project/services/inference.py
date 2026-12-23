import base64
import json
from typing import Any

import httpx

from dicom_health_project.core.config import settings
from dicom_health_project.services.dicom_parser import dicom_to_png_bytes

MODALITY_PROMPTS: dict[str, str] = {
    "CT": "Analyze this CT axial slice. Describe visible bony, vascular, and soft-tissue structures.",
    "MR": "Analyze this MRI slice. Comment on signal intensities and visible anatomical structures.",
    "DX": "Analyze this digital radiograph (X-ray). Comment on lung fields, cardiomediastinal silhouette, and osseous structures.",
    "CR": "Analyze this computed radiograph (X-ray). Comment on visible anatomical regions and potential anomalies.",
}

SYSTEM_INSTRUCTION = (
    "You are a clinical radiology AI assistant (MedGemma). "
    "Respond ONLY with a valid JSON object containing these keys: "
    '"summary" (string), "findings" (list of strings), '
    '"impression" (string), "recommendations" (list of strings). '
    "Do not invent clinical history not present in the image."
)


def _parse_model_json(raw_text: str) -> dict[str, Any]:
    """Best-effort parser to extract structured JSON from the LLM text output."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    return {
        "summary": raw_text.strip(),
        "findings": [],
        "impression": "Unstructured model output — manual review required.",
        "recommendations": [],
    }


async def analyze_dicom_with_medgemma(
    dcm_bytes: bytes,
    metadata: dict[str, Any],
    custom_prompt: str | None = None,
) -> dict[str, Any]:
    """Run MedGemma analysis on a DICOM image and return a structured report."""
    modality = (metadata.get("modality") or "UNKNOWN").upper()
    task_prompt = custom_prompt or MODALITY_PROMPTS.get(
        modality, "Analyze this medical image and describe the visible findings."
    )

    if settings.medgemma_mode == "mock":
        return {
            "model": f"{settings.medgemma_model} (mock)",
            "modality": modality,
            "summary": (
                f"Simulated MedGemma report for {modality} image "
                f"({metadata.get('rows', 0)}x{metadata.get('columns', 0)} px)."
            ),
            "findings": [
                f"Image dimensions verified: {metadata.get('rows', 0)}x{metadata.get('columns', 0)}.",
                "Visible anatomical structures appear preserved in this mock preview.",
            ],
            "impression": "Mock analysis completed. No acute finding simulated.",
            "recommendations": [
                "Connect a live MedGemma endpoint (MEDGEMMA_MODE=http) for real inference.",
                "Validate all AI outputs with a qualified radiologist.",
            ],
            "disclaimer": "AI-assisted output — must be validated by a licensed clinician.",
        }

    png_bytes = dicom_to_png_bytes(dcm_bytes)
    image_b64 = base64.b64encode(png_bytes).decode("utf-8")

    payload = {
        "model": settings.medgemma_model,
        "prompt": f"{SYSTEM_INSTRUCTION}\n\nModality: {modality}\nTask: {task_prompt}",
        "images": [image_b64],
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(settings.medgemma_api_url, json=payload)
        response.raise_for_status()
        data = response.json()

    structured = _parse_model_json(data.get("response", ""))

    return {
        "model": settings.medgemma_model,
        "modality": modality,
        "summary": structured.get("summary", ""),
        "findings": structured.get("findings", []),
        "impression": structured.get("impression", ""),
        "recommendations": structured.get("recommendations", []),
        "disclaimer": "AI-assisted output — must be validated by a licensed clinician.",
    }

