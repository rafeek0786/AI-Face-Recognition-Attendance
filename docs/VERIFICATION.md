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
