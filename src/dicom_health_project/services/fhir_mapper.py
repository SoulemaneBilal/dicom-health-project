from datetime import datetime
from typing import Any


def _format_dicom_date(dicom_date: str) -> str | None:
    """Convert a DICOM DA value (YYYYMMDD) to FHIR dateTime (YYYY-MM-DD)."""
    cleaned = dicom_date.strip()
    if len(cleaned) != 8 or not cleaned.isdigit():
        return None
    try:
        return datetime.strptime(cleaned, "%Y%m%d").strftime("%Y-%m-%d")
    except ValueError:
        return None


def map_metadata_to_imaging_study(
    metadata: dict[str, Any],
    patient_fhir_ref: str | None = None,
) -> dict[str, Any]:
    """Convert extracted DICOM metadata into an HL7 FHIR R4 ImagingStudy resource."""
    study_uid = metadata.get("study_instance_uid", "")
    series_uid = metadata.get("series_instance_uid", "")
    sop_uid = metadata.get("sop_instance_uid", "")
    modality = metadata.get("modality", "")
    patient_id = metadata.get("patient_id", "")

    resource: dict[str, Any] = {
        "resourceType": "ImagingStudy",
        "status": "available",
    }

    if study_uid:
        resource["identifier"] = [
            {
                "system": "urn:dicom:uid",
                "value": f"urn:oid:{study_uid}",
            }
        ]

    # Reference an existing FHIR Patient if provided, otherwise attach a logical identifier
    if patient_fhir_ref:
        resource["subject"] = {"reference": patient_fhir_ref}
    elif patient_id:
        resource["subject"] = {
            "type": "Patient",
            "identifier": {"value": patient_id},
        }
    else:
        resource["subject"] = {"display": "Unknown patient"}

    started = _format_dicom_date(metadata.get("study_date", ""))
    if started:
        resource["started"] = started

    if modality:
        modality_coding = {
            "system": "http://dicom.nema.org/resources/ontology/DCM",
            "code": modality,
        }
        resource["modality"] = [modality_coding]

    if series_uid:
        series_entry: dict[str, Any] = {
            "uid": series_uid,
            "numberOfInstances": 1,
        }
        if modality:
            series_entry["modality"] = {
                "system": "http://dicom.nema.org/resources/ontology/DCM",
                "code": modality,
            }
        if sop_uid:
            series_entry["instance"] = [
                {
                    "uid": sop_uid,
                    "number": 1,
                }
            ]
        resource["numberOfSeries"] = 1
        resource["numberOfInstances"] = 1
        resource["series"] = [series_entry]

    return resource
