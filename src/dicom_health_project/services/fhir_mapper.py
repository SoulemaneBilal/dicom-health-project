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


def map_ai_analysis_to_diagnostic_report(
    ai_analysis: dict[str, Any],
    metadata: dict[str, Any],
    imaging_study_ref: str | None = None,
    patient_fhir_ref: str | None = None,
) -> dict[str, Any]:
    """Convert a MedGemma structured analysis into an HL7 FHIR R4 DiagnosticReport."""
    conclusion_parts = [ai_analysis.get("impression", "").strip()]
    if ai_analysis.get("disclaimer"):
        conclusion_parts.append(f"[{ai_analysis['disclaimer']}]")

    report: dict[str, Any] = {
        "resourceType": "DiagnosticReport",
        "status": "preliminary",  # AI output must stay preliminary until clinician review
        "category": [
            {
                "coding": [
                    {
                        "system": "[http://terminology.hl7.org/CodeSystem/v2-0074](http://terminology.hl7.org/CodeSystem/v2-0074)",
                        "code": "RAD",
                        "display": "Radiology",
                    }
                ]
            }
        ],
        "code": {
            "text": f"AI-assisted Radiology Analysis ({metadata.get('modality', 'IMG')})",
        },
        "conclusion": " ".join(p for p in conclusion_parts if p),
    }

    if patient_fhir_ref:
        report["subject"] = {"reference": patient_fhir_ref}
    elif metadata.get("patient_id"):
        report["subject"] = {
            "type": "Patient",
            "identifier": {"value": metadata["patient_id"]},
        }

    if imaging_study_ref:
        report["imagingStudy"] = [{"reference": imaging_study_ref}]

    return report
