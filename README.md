# Presence · AI Face Recognition Attendance

**Consent-based local enrollment, face matching and attendance history.** Python, OpenCV LBPH, Pandas and Streamlit. CPU only, no cloud biometric API.

> Rebuilt portfolio edition. Safe earlier source was inspected as reference; original private images, attendance files and Git history were **not** imported. This is an educational face-matching application, not identity authentication, liveness detection or a validated security product.

![Actual dashboard showing labelled synthetic demonstration data](docs/screenshots/desk-desktop.png)

## Features

- Explicit informed consent before saving normalized face crops.
- Register a unique student code/name using 5–20 distinct photographs or a bounded local webcam capture.
- OpenCV Haar face localization and actual LBPH matching; raw distance shown as dissimilarity, not confidence probability.
- Bounded real-time webcam scans, annotated observations and automatic known-profile attendance.
- Unknown detections remain unmarked; images of unknown people are not retained.
- Atomic one-entry-per-profile-per-UTC-day constraint, timestamp/source history and bounded CSV export.
- Consent revocation/forgetting with an exact-code confirmation.
- A separate in-memory synthetic demonstration for UI/history/duplicate behavior. Demo fixtures are not real faces and are never claimed as recognition accuracy.

## Windows installation and run

Python 3.11+, terminal in this source folder:

```powershell
py -3.11 scripts/install.py --dev
& "$env:USERPROFILE/Documents/PortfolioRebuild-Private/envs/AI-Face-Recognition-Attendance/Scripts/python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503
```

Separate environment and actual data live outside OneDrive/GitHub. Optional private-root override before setup and every run:

```powershell
$env:PORTFOLIO_PRIVATE_ROOT = Join-Path $env:LOCALAPPDATA 'PortfolioRebuild-Private'
```

Private root ACL is checked before the real workspace opens. Only current user, SYSTEM and Administrators are accepted; unexpected grants fail closed. Never bypass a permission failure. The installer uses `requirements-lock.txt` constraints. Direct dependency installation into an existing isolated environment: `python -m pip install -r requirements-dev.txt -c requirements-lock.txt`.

Stop with **Ctrl+C**. No service or LAN listener. The webcam is the camera attached to the computer running this local server, not a remote browser camera. Windows Camera privacy settings and other applications may block it; no synthetic substitute is shown when capture fails.

## Actual private workflow

1. Select **Private workspace** after verifying storage permissions.
2. Register with consent: unique code, display name, checkbox and at least five distinct clear views of the same person. Each uploaded registration photo must have exactly one detected face. Images ≤8 MB/12 MP each, 5–20 totaling ≤50 MB.
3. Attendance desk: confirm everyone being scanned consents. Select camera 0–2 and start the **10-second** scan; the camera is released in `finally`, including errors. Alternatively recognize a consented photograph.
4. LBPH distance must be ≤selected threshold. Default55 is an **unvalidated educational heuristic**, not an established false-accept/false-reject rate. Lower is stricter; validate locally before any operational use.
5. Inspect UTC/source-labelled history; export at most1,000 entries by narrowing dates. The preview is bounded500 and never silently presented as the full export.
6. To revoke consent, Privacy → select code, type it exactly and confirm Forget. This permanently removes that profile's local crops and associated attendance records. No automatic deletion runs.

Private DB: `AI-Face-Recognition-Attendance/attendance.sqlite` under the verified private root. Raw full photographs are processed in memory; normalized grayscale crop PNGs and attendance records are private SQLite data. Filesystem ACLs are not encryption against an administrator/malware. No external API, uploaded pickle/model, remote execution or original biometric recovery.

## Tests and limitations

```powershell
python -m pytest -q
```

Use your environment's Python. Tests use isolated SQLite and generated non-face texture fixtures, including actual LBPH native matching. They do **not** establish recognition accuracy on people. Physical webcam availability and recognition quality require a consenting local operator and are reported separately in [verification](docs/VERIFICATION.md).

Lighting, pose, occlusion, demographic variation and photographs/screens can produce false matches. There is no liveness/anti-spoofing defense. Review records and provide a non-biometric attendance alternative. Never use this alone for access control, examination enforcement or punitive decisions. Demo rows are explicitly synthetic events without inference.

[Architecture](docs/ARCHITECTURE.md) · [Workflow](docs/WORKFLOW.md) · [Data/privacy card](docs/DATA_CARD.md) · [Interview preparation](docs/INTERVIEW_PREP.md) · [Dependency notices](THIRD_PARTY_NOTICES.md)

MIT source. Dependency/model notices retain their original licenses; no third-party face dataset or private model artifact is bundled.
