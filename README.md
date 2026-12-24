# DICOM Health Project

API modulaire d'imagerie médicale basée sur **FastAPI**, **Orthanc PACS**, **HL7 FHIR R4** et **MedGemma** (avec mode `mock` et mode `http`).

Le projet permet d'ingérer des fichiers DICOM (`.dcm`), d'extraire les métadonnées, de générer des aperçus PNG, d'anonymiser les tags PHI avec régénération des UIDs, de stocker les examens dans Orthanc (visualisables via Stone Web Viewer), de publier des ressources **FHIR R4 (`ImagingStudy` et `DiagnosticReport`)** et d'exécuter une analyse IA structurée.

---

## Architecture du projet

```text
dicom-health-project/
├── docker-compose.yml          # Orchestration Orthanc PACS + API FastAPI
├── Dockerfile                  # Image multi-stage basée sur uv (Python 3.13)
├── pyproject.toml              # Dépendances gérées par uv
├── src/dicom_health_project/
│   ├── main.py                 # Point d'entrée FastAPI et inclusion des routeurs
│   ├── core/
│   │   └── config.py           # Configuration Pydantic Settings (.env)
│   ├── api/
│   │   ├── routes_dicom.py     # Endpoints /dicom/* (métadonnées, preview, ingest, analyze)
│   │   ├── routes_pacs.py      # Endpoints /pacs/* (liste des études Orthanc)
│   │   └── routes_fhir.py      # Endpoints /fhir/* (lecture ImagingStudy)
│   └── services/
│       ├── dicom_parser.py     # Extraction métadonnées + conversion PNG normalisée
│       ├── anonymizer.py       # Suppression PHI + régénération des UIDs DICOM
│       ├── orthanc_client.py   # Client HTTP async vers l'API REST Orthanc
│       ├── fhir_mapper.py      # Mapping DICOM -> ImagingStudy & IA -> DiagnosticReport
│       ├── fhir_client.py      # Client HTTP async vers HAPI FHIR R4
│       └── inference.py        # Adaptateur MedGemma (mock / http) avec sortie JSON structurée
└── tests/
    ├── conftest.py             # Fixtures DICOM (pydicom CT_small.dcm)
    ├── test_services.py        # Tests unitaires des services
    └── test_ingest_api.py      # Tests d'intégration FastAPI avec mocks
```

---

## Configuration (`.env`)

Crée un fichier `.env` à la racine du projet :

```env
ORTHANC_URL=http://localhost:8042
ORTHANC_USERNAME=orthanc
ORTHANC_PASSWORD=orthanc

FHIR_BASE_URL=https://hapi.fhir.org/baseR4

# Inférence MedGemma
MEDGEMMA_ENABLED=false
MEDGEMMA_MODE=mock
MEDGEMMA_API_URL=http://localhost:11434/api/generate
MEDGEMMA_MODEL=medgemma
```

> **Note :** En mode Docker Compose, `ORTHANC_URL` est automatiquement surchargé vers `http://orthanc:8042` pour la communication inter-conteneurs.

---

## Démarrage rapide

### 1. Avec Docker Compose (recommandé)

```bash
docker compose up --build -d
```

Services exposés :
* **API FastAPI (Swagger UI)** : `http://127.0.0.1:8000/docs`
* **Orthanc Explorer 2** : `http://localhost:8042/ui/app/` (identifiants par défaut : `orthanc` / `orthanc`)
* **Stone Web Viewer** : accessible depuis chaque étude contenant des pixels dans Orthanc Explorer 2

> **Astuce réseau (IPv6) :** Si `docker compose up --build` échoue lors de la récupération de `python:3.13-slim`, utilise le cache local :
> ```bash
> docker buildx build --pull=false -t dicom-health-project-api:latest .
> docker compose up -d api
> ```

### 2. En local avec `uv`

```bash
uv sync
uv run uvicorn dicom_health_project.main:app --reload
```

---

## Principaux endpoints

| Méthode | Route | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Vérification de l'état du service |
| `POST` | `/dicom/metadata` | Extrait les métadonnées clés d'un fichier `.dcm` |
| `POST` | `/dicom/preview` | Retourne un aperçu PNG normalisé de l'image DICOM |
| `POST` | `/dicom/anonymize` | Nettoie les tags PHI, génère un `ANON-*` ID et régénère les UIDs |
| `POST` | `/dicom/upload-to-pacs` | Anonymise (optionnel) et envoie l'instance vers Orthanc |
| `POST` | `/dicom/to-fhir` | Convertit les métadonnées DICOM en ressource FHIR R4 `ImagingStudy` |
| `POST` | `/dicom/publish-to-fhir` | Publie l'`ImagingStudy` généré vers le serveur HAPI FHIR |
| `POST` | `/dicom/ingest` | Pipeline complet : anonymisation → Orthanc → HAPI FHIR → IA (optionnel) |
| `POST` | `/dicom/analyze` | Analyse structurée MedGemma + génération d'un FHIR `DiagnosticReport` (`preliminary`) |
| `GET` | `/pacs/studies` | Liste les études stockées dans Orthanc |
| `GET` | `/fhir/imaging-studies/{fhir_id}` | Récupère un `ImagingStudy` depuis HAPI FHIR |

### Exemples `curl`

**Pipeline complet d'ingestion :**
```bash
curl -X POST "http://127.0.0.1:8000/dicom/ingest?anonymize=true" \
  -F "file=@data/ct_small.dcm"
```

**Analyse MedGemma + `DiagnosticReport` FHIR :**
```bash
curl -X POST "http://127.0.0.1:8000/dicom/analyze?patient_ref=Patient/demo-01" \
  -F "file=@data/ct_small.dcm"
```

---

## Tests automatisés

```bash
uv run pytest -v
```

Les tests couvrent le parsing DICOM, la génération PNG, l'anonymisation, le mapping FHIR et le pipeline `/dicom/ingest` (avec des mocks `AsyncMock` pour Orthanc et HAPI FHIR).

---

## Avertissement clinique

Les sorties générées par **MedGemma** sont marquées avec le statut FHIR `preliminary` et incluent un avertissement explicite. Elles ne constituent pas un diagnostic médical et doivent impérativement être validées par un professionnel de santé qualifié.
