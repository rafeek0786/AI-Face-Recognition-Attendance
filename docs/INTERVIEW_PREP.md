# Interview preparation

1. **How does LBPH work?** It compares local binary-pattern histograms of normalized grayscale face crops; smaller native distance suggests greater similarity.
2. **Is distance a probability?** No. Default55 is a heuristic requiring local validation. It is not a claimed identity-confidence percentage.
3. **What is the detector?** OpenCV's bundled frontal-face Haar cascade localizes candidates; LBPH performs matching separately.
4. **How do you prevent duplicate attendance?** Composite primary key(profile, UTC day) plus atomic insert-or-ignore, not a UI-only condition.
5. **How is consent enforced?** Registration rejects absent consent; only registered profiles can be marked. UI requires scan consent. Forgetting is explicit and cascades one profile's private records.
6. **Where are biometrics?** Private unsynchronized local SQLite, never the source repository/OneDrive. Full source photos are not retained.
7. **Does this prevent spoofing?** No. It lacks liveness and must not be used as sole authentication or punitive evidence.
8. **What did tests prove?** Persistence, constraints, consent, failures, actual native matching on generated texture fixtures and UI state. No human-recognition accuracy claim.
9. **How do you control resource use?** Crop128×128, at most200profiles/20samples, capped10faces/frame, bounded webcam duration/frame count and bounded exports.
10. **What would production need?** Reviewed consent/retention/access policy, encryption/key management, representative fairness/error evaluation, liveness if justified, human appeals and an alternative attendance process.
