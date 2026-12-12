# Architecture

```mermaid
flowchart LR
  Consent[Explicit informed consent] --> Input[Local camera or consented photo]
  Input --> Detect[Haar face localization]
  Detect --> Crop[128x128 grayscale face crops]
  Crop --> Private[(Private local SQLite)]
  Private --> LBPH[In-memory LBPH model]
  Input --> LBPH
  LBPH --> Decision[Native distance threshold]
  Decision -->|unknown| Discard[No attendance, no retained unknown image]
  Decision -->|known + consented| Attendance[Atomic UTC-day attendance]
  Attendance --> History[Filtered history and bounded CSV]
```

`attendance/store.py`: consent, bounded registration, atomic deduplication, persistence, deletion and schema guard. `vision.py`: image/header limits, actual detector/LBPH, bounded webcam ownership/release. `export.py`: formula-safe CSV. `storage.py`: fail-closed private location/ACL checks. `attendance/api.py`: local session/consent-aware FastAPI adapter and background camera jobs; `frontend/`: custom React workplace; `app.py`: retained single-user legacy Streamlit interface.

Synthetic demonstration uses an isolated in-memory registry and generated texture fixtures, disables genuine biometric enrollment/capture and labels synthetic event recording explicitly. It never writes to the private real registry. No original source history or personal data is imported.

The new API must preserve early session/CSRF checks, loopback Host/Origin restrictions, bounded memory-only image upload and camera job ownership. Private registry access remains behind explicit mode choice and the existing fail-closed guard. No LAN listener, remote face service or public model endpoint is provided. See API.md for the exact verified endpoint contract and VERIFICATION.md for executed checks.
