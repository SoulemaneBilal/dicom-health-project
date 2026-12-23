import httpx
from fastapi import APIRouter, File, HTTPException, Query, Response, UploadFile

from dicom_health_project.services.inference import analyze_dicom_with_medgemma
from dicom_health_project.services.anonymizer import anonymize_dicom

from dicom_health_project.services.dicom_parser import (
    dicom_to_png_bytes,
    extract_metadata,
)
from dicom_health_project.services.fhir_mapper import (
    map_ai_analysis_to_diagnostic_report,
    map_metadata_to_imaging_study,
)

from dicom_health_project.services.fhir_client import create_imaging_study
from dicom_health_project.services.orthanc_client import settings, upload_instance

router = APIRouter(prefix="/dicom", tags=["DICOM"])


@router.post("/metadata")
async def get_dicom_metadata(file: UploadFile = File(...)) -> dict:
    """Upload a DICOM file and return key metadata tags."""
    try:
        content = await file.read()
        return extract_metadata(content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid DICOM file: {exc}") from exc


@router.post("/preview")
async def preview_dicom(file: UploadFile = File(...)) -> Response:
    """Upload a DICOM file and return a PNG preview image."""
    try:
        content = await file.read()
        png_bytes = dicom_to_png_bytes(content)
        return Response(content=png_bytes, media_type="image/png")
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Preview generation failed: {exc}"
        ) from exc


@router.post("/anonymize")
async def anonymize_dicom_file(file: UploadFile = File(...)) -> Response:
    """Upload a DICOM file and return an anonymized .dcm file."""
    try:
        content = await file.read()
        anon_bytes = anonymize_dicom(content)
        return Response(
            content=anon_bytes,
            media_type="application/dicom",
            headers={"Content-Disposition": "attachment; filename=anonymized.dcm"},
        )
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Anonymization failed: {exc}"
        ) from exc


@router.post("/upload-to-pacs")
async def upload_to_pacs(
    file: UploadFile = File(...),
    anonymize: bool = Query(
        default=True, description="Anonymize PHI tags before uploading"
    ),
) -> dict:
    """Anonymize (optional) and push a DICOM file to the Orthanc PACS server."""
    try:
        content = await file.read()
        payload = anonymize_dicom(content) if anonymize else content
        result = await upload_instance(payload)
        return {
            "status": "uploaded",
            "anonymized": anonymize,
            "orthanc": result,
        }
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502, detail=f"Orthanc communication error: {exc}"
        ) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Upload failed: {exc}") from exc


@router.post("/to-fhir")
async def convert_dicom_to_fhir(
    file: UploadFile = File(...),
    patient_ref: str | None = Query(
        default=None,
        description="Optional FHIR Patient reference (e.g. Patient/123)",
    ),
) -> dict:
    """Upload a DICOM file and return an HL7 FHIR R4 ImagingStudy resource."""
    try:
        content = await file.read()
        metadata = extract_metadata(content)
        return map_metadata_to_imaging_study(metadata, patient_fhir_ref=patient_ref)
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"FHIR conversion failed: {exc}"
        ) from exc


@router.post("/publish-to-fhir")
async def publish_dicom_to_fhir(
    file: UploadFile = File(...),
    patient_ref: str | None = Query(
        default=None,
        description="Optional FHIR Patient reference (e.g. Patient/123)",
    ),
) -> dict:
    """Extract DICOM metadata, map to FHIR ImagingStudy, and POST it to HAPI FHIR."""
    try:
        content = await file.read()
        metadata = extract_metadata(content)
        imaging_study = map_metadata_to_imaging_study(
            metadata, patient_fhir_ref=patient_ref
        )
        return await create_imaging_study(imaging_study)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502, detail=f"HAPI FHIR communication error: {exc}"
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"FHIR publish failed: {exc}"
        ) from exc


@router.post("/ingest")
async def ingest_dicom_pipeline(
    file: UploadFile = File(...),
    anonymize: bool = Query(
        default=True,
        description="Anonymize PHI tags before uploading to Orthanc and FHIR",
    ),
    patient_ref: str | None = Query(
        default=None,
        description="Optional FHIR Patient reference (e.g. Patient/123)",
    ),
) -> dict:
    """Full ingestion pipeline: anonymize -> Orthanc PACS -> HAPI FHIR ImagingStudy."""
    try:
        raw_bytes = await file.read()
        processed_bytes = anonymize_dicom(raw_bytes) if anonymize else raw_bytes
        metadata = extract_metadata(processed_bytes)
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"DICOM processing failed: {exc}"
        ) from exc

    try:
        orthanc_result = await upload_instance(processed_bytes)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Orthanc upload failed: {exc}",
        ) from exc

    imaging_study = map_metadata_to_imaging_study(
        metadata, patient_fhir_ref=patient_ref
    )
    try:
        fhir_result = await create_imaging_study(imaging_study)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "error": f"HAPI FHIR publish failed: {exc}",
                "note": "DICOM instance was uploaded to Orthanc successfully.",
                "orthanc": orthanc_result,
            },
        ) from exc

    return {
        "status": "ingested",
        "anonymized": anonymize,
        "patient_id_used": metadata.get("patient_id"),
        "orthanc": orthanc_result,
        "fhir": {
            "fhir_id": fhir_result.get("fhir_id"),
            "location": fhir_result.get("location"),
        },
    }

@router.post("/ingest")
async def ingest_dicom_pipeline(
    file: UploadFile = File(...),
    anonymize: bool = Query(
        default=True,
        description="Anonymize PHI tags before uploading to Orthanc and FHIR",
    ),
    patient_ref: str | None = Query(
        default=None,
        description="Optional FHIR Patient reference (e.g. Patient/123)",
    ),
    run_ai: bool = Query(
        default=False,
        description="Run MedGemma analysis on the ingested image",
    ),
) -> dict:
    """Full ingestion pipeline: anonymize -> Orthanc -> HAPI FHIR -> optional MedGemma AI."""
    try:
        raw_bytes = await file.read()
        processed_bytes = anonymize_dicom(raw_bytes) if anonymize else raw_bytes
        metadata = extract_metadata(processed_bytes)
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"DICOM processing failed: {exc}"
        ) from exc

    try:
        orthanc_result = await upload_instance(processed_bytes)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Orthanc upload failed: {exc}",
        ) from exc

    imaging_study = map_metadata_to_imaging_study(
        metadata, patient_fhir_ref=patient_ref
    )
    try:
        fhir_result = await create_imaging_study(imaging_study)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "error": f"HAPI FHIR publish failed: {exc}",
                "note": "DICOM instance was uploaded to Orthanc successfully.",
                "orthanc": orthanc_result,
            },
        ) from exc

    ai_result: dict | None = None
    if run_ai or settings.medgemma_enabled:
        try:
            ai_result = await analyze_dicom_with_medgemma(processed_bytes, metadata)
        except httpx.HTTPError as exc:
            ai_result = {
                "error": f"MedGemma inference failed: {exc}",
                "status": "skipped",
            }

    return {
        "status": "ingested",
        "anonymized": anonymize,
        "patient_id_used": metadata.get("patient_id"),
        "orthanc": orthanc_result,
        "fhir": {
            "fhir_id": fhir_result.get("fhir_id"),
            "location": fhir_result.get("location"),
        },
        "ai_analysis": ai_result,
    }

@router.post("/analyze")
async def analyze_dicom(
    file: UploadFile = File(...),
    prompt: str | None = Query(
        default=None,
        description="Optional custom prompt to send to MedGemma",
    ),
    patient_ref: str | None = Query(
        default=None,
        description="Optional FHIR Patient reference (e.g. Patient/123)",
    ),
) -> dict:
    """Analyze a DICOM image with MedGemma and return both structured output and FHIR DiagnosticReport."""
    try:
        content = await file.read()
        metadata = extract_metadata(content)
        ai_result = await analyze_dicom_with_medgemma(
            content, metadata, custom_prompt=prompt
        )
        diagnostic_report = map_ai_analysis_to_diagnostic_report(
            ai_result, metadata, patient_fhir_ref=patient_ref
        )
        return {
            "metadata": metadata,
            "ai_analysis": ai_result,
            "fhir_diagnostic_report": diagnostic_report,
        }
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502, detail=f"MedGemma endpoint error: {exc}"
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"DICOM analysis failed: {exc}"
        ) from exc

