# Presence · AI Face Recognition Attendance

![Original purple and pearl branding, not an application screenshot](docs/banner.svg)

[![Functional checks](https://github.com/rafeek0786/AI-Face-Recognition-Attendance/actions/workflows/tests.yml/badge.svg)](https://github.com/rafeek0786/AI-Face-Recognition-Attendance/actions/workflows/tests.yml)
![React](https://img.shields.io/badge/React-19-8B5CF6?logo=react&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-4C1D95?logo=typescript&logoColor=white)
[![MIT](https://img.shields.io/badge/License-MIT-4C1D95)](LICENSE)

**Consent-based local enrollment, face matching and attendance history.** A custom React/TypeScript workplace interface, FastAPI adapter and preserved Python/OpenCV LBPH engine. The legacy Streamlit workspace remains available. CPU only, no cloud biometric API.

> Rebuilt portfolio edition. Safe earlier source was inspected as reference; original private images, attendance files and Git history were **not** imported. This is an educational face-matching application, not identity authentication, liveness detection or a validated security product.

![Actual premium workplace showing labelled synthetic demonstration data](docs/screenshots/premium-desk-desktop.png)

## Quick Start — Windows

> **Machine-specific:** These steps use Mohammed Rafeek’s existing project folder and private Python environment. Other users should follow the general installation instructions below.

1. In VS Code, choose **File → Open Folder…** and open **Desktop → projects → AI-Face-Recognition-Attendance**.
2. Choose **Terminal → New Terminal**. Use a **PowerShell** terminal.
3. Copy this single command, paste it into the terminal, and press **Enter**:

   ```powershell
   & "$env:USERPROFILE\Documents\PortfolioRebuild-Private\envs\AI-Face-Recognition-Attendance\Scripts\python.exe" scripts/start.py
   ```

4. Open **http://127.0.0.1:8603** in your browser.
5. To stop the application, click the same terminal and press **Ctrl+C**.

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

**Python 3.11 and Node.js 22.12+ with npm**, terminal in this source folder:

```powershell
py -3.11 scripts/install.py --dev
& "$env:USERPROFILE/Documents/PortfolioRebuild-Private/envs/AI-Face-Recognition-Attendance/Scripts/python.exe" scripts/start.py
```

Open **http://127.0.0.1:8603**. Setup builds the custom frontend and reuses/creates the separate private Python environment. The supported launcher serves the production UI/API on loopback, with trusted proxy headers disabled. Separate environment and actual data live outside OneDrive/GitHub. Optional private-root override before setup and every run:

```powershell
$env:PORTFOLIO_PRIVATE_ROOT = Join-Path $env:LOCALAPPDATA 'PortfolioRebuild-Private'
```

Private root ACL is checked before the real workspace opens. Only current user, SYSTEM and Administrators are accepted; unexpected grants fail closed. Never bypass a permission failure. The installer uses `requirements-lock.txt` constraints. Direct dependency installation into an existing isolated environment: `python -m pip install -r requirements-dev.txt -c requirements-lock.txt`.

Stop with **Ctrl+C**. No service or LAN listener. The webcam is the camera attached to the computer running this local server, not a remote browser camera. Windows Camera privacy settings and other applications may block it; no synthetic substitute is shown when capture fails.

## Workspaces and local privacy

The custom workplace canvas brings the attendance desk, consent-based profiles, calendar/history and privacy controls into a distinct royal-purple/pearl interface. Demo events remain visibly synthetic and are not camera recognition. No idle preview claims a camera is online. Private work requires an explicit mode choice and strict storage verification; unknown observations never create attendance records. Raw LBPH distance is dissimilarity, not a confidence percentage.

Changing interface technology does not change the original recognition algorithm, schema validation, consent requirements, UTC-day uniqueness or private-folder guard. Uploaded photographs stay bounded in memory; only explicitly enrolled normalized crops are stored in the protected private registry. Model/camera errors are surfaced without a synthetic substitute.

The legacy interface can still be started separately with `python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8503`. Do not run duplicate applications against a physical camera.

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
python -m pip check
cd frontend
npm test
npm run typecheck
npm run build
```

Use your environment's Python. Tests use isolated SQLite and generated non-face texture fixtures, including actual LBPH native matching. They do **not** establish recognition accuracy on people. Physical webcam availability and recognition quality require a consenting local operator and are reported separately in [verification](docs/VERIFICATION.md).

Lighting, pose, occlusion, demographic variation and photographs/screens can produce false matches. There is no liveness/anti-spoofing defense. Review records and provide a non-biometric attendance alternative. Never use this alone for access control, examination enforcement or punitive decisions. Demo rows are explicitly synthetic events without inference.

[Architecture](docs/ARCHITECTURE.md) · [Workflow](docs/WORKFLOW.md) · [Data/privacy card](docs/DATA_CARD.md) · [Interview preparation](docs/INTERVIEW_PREP.md) · [Dependency notices](THIRD_PARTY_NOTICES.md)

MIT source. Dependency/model notices retain their original licenses; no third-party face dataset or private model artifact is bundled.


## Repository map

```text
frontend/              custom React/TypeScript workplace interface
attendance/api.py      loopback session and consent-aware browser adapter
attendance/store.py    preserved private SQLite schema and atomic UTC deduplication
attendance/vision.py   preserved Haar/LBPH, image bounds and bounded camera ownership
attendance/export.py   preserved formula-safe attendance CSV
attendance/storage.py  unchanged strict private-root guard
app.py                 retained legacy Streamlit entry point
scripts/               private setup, production UI startup and verification
tests/                 isolated model/store/legacy/API regressions
docs/                  actual evidence, workflow, architecture and privacy card
```

No public preview uses real biometric data. Branding SVGs are original artwork, not screenshots or recognition output. Hosted CI is represented by the real badge; local/physical checks and their limits are reported separately.


## Actual interface evidence

| Earlier workspace | Premium workplace |
|---|---|
| [Desktop desk](docs/screenshots/desk-desktop.png) | [Desktop desk](docs/screenshots/premium-desk-desktop.png) |
| [Mobile desk](docs/screenshots/desk-mobile.png) | [Mobile desk](docs/screenshots/premium-desk-mobile.png) |

[Full workplace/history](docs/screenshots/premium-history-desktop.png) · [Consent controls](docs/screenshots/premium-consent-desktop.png) · [Synthetic profile privacy controls](docs/screenshots/premium-privacy-desktop.png) · [API contract](docs/API.md)

Local verification: **40 backend tests, 8 frontend tests, TypeScript, production build and actual Demo browser workflow passed**. [Verification](docs/VERIFICATION.md) separates synthetic/native software checks from unperformed physical camera and native Save As checks. Real CI status is shown by the hosted workflow badge.

Optional browser checks:

```powershell
cd frontend
npx playwright install chromium
cd ..
python scripts/check_premium.py
```
