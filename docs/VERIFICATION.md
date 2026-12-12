# Premium workplace verification

Executed on Windows, Python 3.11.9, OpenCV 4.14.0.94, Node 24.22.0 and npm 11.19.1. All API/DB fixtures were isolated synthetic data. **No real private registry or physical camera was opened by this audit.**

## Actual results

- Complete backend suite: **40 passed in 15.92 seconds**, including the 11 preserved core/legacy cases and 29 adapter cases. One upstream Starlette/httpx test-client deprecation warning remained, not hidden.
- Frontend: **8 passed in 11.86 seconds**. Controlled fixtures cover consent/CSRF boundaries, no automatic camera start, UTC month/date handling, source/search filter encoding, camera cancellation awaiting actual release, complete previous-month queries and duplicate feedback from the returned flag.
- TypeScript and production build passed. Final build: **4.31 seconds**, 1,702 modules; JS 255.32 kB (80.12 kB gzip), CSS 24.47 kB (5.86 kB gzip). These are host-specific measured build times/sizes.
- `pip check` passed. npm audited 165 packages and reported zero known vulnerabilities at installation; not a security certification.
- Original `store.py`, `vision.py`, `storage.py`, `export.py` and legacy `app.py`: unchanged against the previous release, verified using Git diff.

## Real Demo browser workflow

`python scripts/check_premium.py` passed against the actual production build/local API, without mocked API responses. Verified synthetic check-in and UTC duplicate prevention with actual stored Demo state; calendar navigation/day filters; source/search filtering and empty results; CSV event/filename plus actual authenticated response bytes; disabled pagination for the current small dataset; registration-to-private-consent controls without opening the real registry; exact-code-gated deletion of one synthetic profile while preserving the other profile/check-in; responsive section navigation and dialogs; and skip-link keyboard focus. Browser page errors: **none**. All mutations were restricted to Demo check-in and deletion of DEMO-B in RAM.

Captures: desktop 1440×1000 and mobile 390×844. Narrow navigation/reflow also checked at 720×450 (equivalent CSS width to 200% desktop reflow). This is not a claim of physical-phone testing or actual browser/OS zoom verification.

Five genuine screenshots show Demo data only: desktop desk, full workplace/history, private-mode consent dialog, synthetic profile privacy dialog, and mobile desk. Earlier screenshots are retained. SVG branding is original artwork, not a screenshot or face-recognition output.

Sampled computed text contrast: welcome description/eyebrow **5.10:1**, supporting copy/rail text **5.80:1** against actual backgrounds. These sampled pairs pass AA normal-text contrast; no comprehensive accessibility certification is claimed.

**Download limitation:** actual download event/name and CSV response contents passed. Native Save As was not tested; the UI correctly says that the browser controls saving.

## Confirmed integration corrections

- Busy photo requests acquired locks after invalidating the camera. Corrected ordering preserves an active scan when a competing photo request is refused. Regressions exercise cancellation/forget/clear/expiry and rejected competing photo requests.
- Native photo preparation was initially evaluated on the async event-loop thread. Snapshot/training/decode/detection/annotation now run off that thread, with ownership/revision checks before writes. A thread-ID regression verifies the boundary.
- State calendar preview contains the latest 366 recorded days. An isolated 400-day fixture reproduced missing old-month data. A complete authenticated month endpoint now queries at most 31 actual day groups; the UI uses it, with loading/error states. Old-month, leap-day, strict month validation and year-boundary cases pass.
- Camera cancellation stays busy until `camera_released=true`; the UI does not announce unconfirmed release or substitute generic success for failure. Preview is requested only after actual frames exist, and polling is bounded to one in-flight request.
- Forgetting clears cached observation identifiers/preview as well as the selected profile's existing DB records. Core deletion safeguards remain unchanged.
- The first session is initialized before history/calendar fetches. This prevents initialization cookie/CSRF races. Consent remains explicit before opening private records, enrollment or capture.
- Duplicate feedback now follows the actual created flag even when API detail text is generic. Idle camera state no longer appears as a completed camera session.
- Skip-link target is focusable and browser-verified. Short-window rail navigation is independently scrollable; modal dialogs use the native top layer.

Early browser failures included incorrect text/label locators and an unhandled response-wait promise. The test now uses the actual source combobox and coordinated response/action wait. An actual skip-link focus failure was corrected, then the full workflow passed. Assertions, consent and model thresholds were not weakened.

The initial dependency install hit an EPERM mkdir denial. A specific generated-dependency-folder permission was granted, an ordinary mkdir/write/rename probe passed, and one retry installed successfully. No Windows ACL, private-storage policy or administrator elevation changed. Child TestClient execution was blocked before app startup by its Windows socket context; it was stopped. The root context executed the complete suite successfully.

## Limits and preservation

- No actual face photographs, human matching accuracy, demographic/lighting evaluation, liveness or anti-spoofing verification. Native LBPH tests use generated non-face textures; they prove software execution, not human recognition quality.
- Actual physical camera availability/driver stop behavior requires a consenting local operator. The bounded callback/cancellation/release paths were tested using controlled capture fixtures.
- Default Demo storage is isolated in RAM. Private operation uses the existing strict storage guard and SQLite schema; no reset, migration, reseed or credential change was performed.
- Raw LBPH distance is dissimilarity, not calibrated confidence. Default threshold 55 remains the original unvalidated educational heuristic.
- Exports retain the existing 1,000-row server limit, exact filters and explicit source/UTC fields. No truncation or unknown-person attendance is fabricated.
- Clean Windows private-storage installation was not performed; the existing isolated environment was reused. Hosted CI/publication must be verified after push.

---

## Preserved previous-release evidence

# Executed verification

11 December 2026, Windows, Python3.11.9, OpenCV4.14.0.94, separate local environment. Exact dependencies are in `requirements-lock.txt`.

## Regression results

`python -m pytest -q`: **11 passed in 13.06 seconds**, no skipped tests or warnings. Disposable isolated SQLite state only; no original face images/attendance/INFRIX runtime read or changed.

- Consent required; at least five distinct samples; existing profiles not overwritten.
- SQL-bound names, real-record distance requirement, unknown-profile refusal and UTC-day uniqueness.
- Two concurrent connections cannot duplicate a daily entry.
- SQLite close/reopen preserves profiles, samples and records; integrity and foreign keys checked.
- Explicit forgetting removes only the selected profile and its associated private data.
- Unknown/unrelated schema is refused without altering its bytes.
- Native OpenCV LBPH self-match and unknown threshold decision executed on generated **non-face texture fixtures**. This tests software/native matching, not human face accuracy or production threshold55.
- Actual bundled Haar detector returns no faces on a blank image; invalid images rejected; real image encode/decode tested.
- Injected camera-callback failure releases the owned capture object. This is a controlled test, not a physical camera pass.
- Formula-safe CSV retains explicit synthetic source/time fields.
- Streamlit AppTest records an explicitly synthetic event, rerenders actual count/history and prevents the duplicate.

`python -m pip check`: passed. Python source compilation passed before the final small hardening/style updates; full tests passed after store/identity changes. No clean-machine setup claim.

## Browser evidence

**Six check groups passed in the final actual loopback browser run**, including the sidebar contrast correction: clear synthetic provenance, event/duplicate behavior, genuine enrollment disabled in demo, real source-labelled CSV response, narrow reflow and absence of page errors. Desktop1440×1000, narrow390×844. Three actual screenshots were captured and visually inspected:

- [Attendance desk](screenshots/desk-desktop.png)
- [Source-labelled history](screenshots/history-desktop.png)
- [Narrow-screen desk](screenshots/desk-mobile.png)

Only fictional profiles/generated fixture data appear in public screenshots. No actual person, image or attendance record was recovered/published.

## Explicit remaining limitations

- **Physical webcam and consented-human recognition were not tested.** No accuracy, false-accept/reject rate, fairness or liveness claim. A consenting operator must validate these separately; a generated texture self-match is not genuine face evaluation.
- Private workspace fails closed if its root has an unexpected ACL principal. The automation host's temporary grant was not added to the allowed policy. Actual private-runtime activation awaits strict local ACL verification; unit tests use isolated fixture databases.
- Browser export test verifies download event and actual HTTP CSV response bytes. Native Save As remains manual because this host previously canceled temporary download file saving.
- Webcam scans are bounded1–15seconds/150frames, default10seconds. Driver availability/blocking remains hardware-dependent; camera failure is reported without synthetic substitution.
- LBPH default threshold55 is an educational heuristic. No anti-spoofing, remote browser camera, encrypted-at-rest database, multi-user server or LAN deployment.
- Hosted CI is not claimed until its actual run finishes. Remote publication must match the reviewed commit/file inventory.
