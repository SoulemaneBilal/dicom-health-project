from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient


def test_ingest_success_with_anonymization(
    client: TestClient, sample_dicom_bytes: bytes
) -> None:
    fake_orthanc = {"ID": "orthanc-123", "Status": "Success"}
    fake_fhir = {
        "fhir_id": "fhir-456",
        "location": "http://localhost:8080/fhir/ImagingStudy/fhir-456/_history/1",
        "resource": {"resourceType": "ImagingStudy", "id": "fhir-456"},
    }

    with (
        patch(
            "dicom_health_project.api.routes_dicom.upload_instance",
            new=AsyncMock(return_value=fake_orthanc),
        ) as mock_orthanc,
        patch(
            "dicom_health_project.api.routes_dicom.create_imaging_study",
            new=AsyncMock(return_value=fake_fhir),
        ) as mock_fhir,
    ):
        response = client.post(
            "/dicom/ingest?anonymize=true&patient_ref=Patient/demo-01",
            files={"file": ("ct_small.dcm", sample_dicom_bytes, "application/dicom")},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ingested"
    assert body["anonymized"] is True
    assert body["patient_id_used"].startswith("ANON-")
    assert body["orthanc"] == fake_orthanc
    assert body["fhir"]["fhir_id"] == "fhir-456"
    mock_orthanc.assert_awaited_once()
    mock_fhir.assert_awaited_once()


def test_ingest_returns_502_when_fhir_fails(
    client: TestClient, sample_dicom_bytes: bytes
) -> None:
    fake_orthanc = {"ID": "orthanc-123", "Status": "Success"}

    with (
            patch(
                "dicom_health_project.api.routes_dicom.upload_instance",
                new=AsyncMock(return_value=fake_orthanc),
            ),
            patch(
                "dicom_health_project.api.routes_dicom.create_imaging_study",
                new=AsyncMock(side_effect=httpx.ConnectError("Connection refused")),
            ),
        ):
        response = client.post(
            "/dicom/ingest?anonymize=true",
            files={"file": ("ct_small.dcm", sample_dicom_bytes, "application/dicom")},
        )

    assert response.status_code == 502
    detail = response.json()["detail"]
    assert "HAPI FHIR publish failed" in detail["error"]
    assert detail["orthanc"] == fake_orthanc


def test_ingest_returns_400_on_invalid_file(client: TestClient) -> None:
    response = client.post(
        "/dicom/ingest",
        files={"file": ("bad.dcm", b"not-a-valid-dicom", "application/dicom")},
    )
    assert response.status_code == 400
