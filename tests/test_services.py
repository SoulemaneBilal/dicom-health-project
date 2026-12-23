import io

import pydicom
from PIL import Image

from dicom_health_project.services.anonymizer import anonymize_dicom
from dicom_health_project.services.dicom_parser import (
    dicom_to_png_bytes,
    extract_metadata,
)
from dicom_health_project.services.fhir_mapper import map_metadata_to_imaging_study


def test_extract_metadata_returns_expected_keys(sample_dicom_bytes: bytes) -> None:
    meta = extract_metadata(sample_dicom_bytes)

    assert meta["modality"] == "CT"
    assert meta["rows"] > 0
    assert meta["columns"] > 0
    assert meta["study_instance_uid"] != ""
    assert meta["series_instance_uid"] != ""
    assert meta["sop_instance_uid"] != ""


def test_dicom_to_png_bytes_produces_valid_png(sample_dicom_bytes: bytes) -> None:
    png_bytes = dicom_to_png_bytes(sample_dicom_bytes)

    image = Image.open(io.BytesIO(png_bytes))
    assert image.format == "PNG"
    assert image.size[0] > 0 and image.size[1] > 0


def test_anonymize_dicom_clears_phi_and_sets_pseudo_id(
    sample_dicom_bytes: bytes,
) -> None:
    pseudo_id = "ANON-TEST-001"
    anon_bytes = anonymize_dicom(sample_dicom_bytes, pseudo_id=pseudo_id)

    ds = pydicom.dcmread(io.BytesIO(anon_bytes))
    assert ds.PatientID == pseudo_id
    assert getattr(ds, "PatientName", "") == ""
    assert getattr(ds, "PatientBirthDate", "") == ""
    assert getattr(ds, "InstitutionName", "") == ""


def test_map_metadata_to_imaging_study_with_patient_ref() -> None:
    metadata = {
        "patient_id": "ANON-123",
        "study_instance_uid": "1.2.3.4",
        "series_instance_uid": "1.2.3.4.5",
        "sop_instance_uid": "1.2.3.4.5.6",
        "modality": "CT",
        "study_date": "20261223",
    }

    resource = map_metadata_to_imaging_study(
        metadata, patient_fhir_ref="Patient/demo-01"
    )

    assert resource["resourceType"] == "ImagingStudy"
    assert resource["status"] == "available"
    assert resource["started"] == "2026-12-23"
    assert resource["subject"] == {"reference": "Patient/demo-01"}
    assert resource["identifier"][0]["value"] == "urn:oid:1.2.3.4"
    assert resource["series"][0]["uid"] == "1.2.3.4.5"
    assert resource["series"][0]["instance"][0]["uid"] == "1.2.3.4.5.6"
