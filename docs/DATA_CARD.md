# Biometric and demonstration data card

No real person's face, embedding, name or attendance history is distributed. Public screenshots use fictional Demo profiles A/B. In-memory demo templates are random grayscale texture fixtures, seed42, not human faces. Synthetic attendance is an explicitly requested example event, not a model prediction or camera measurement.

Actual enrollment requires consent. Raw full photos are not saved; normalized face crop PNGs are stored inside the private SQLite database, together with code/name/consent timestamp. Attendance includes UTC timestamp, source and native LBPH distance. Unknown detections are not persisted as images or identities. No default automatic retention/deletion; explicit forgetting removes one profile and cascades its associated private samples/history.

There is no real-world accuracy, fairness or liveness evaluation. A texture self-match tests code, not identity recognition. A consenting local evaluation set is needed to measure false accepts/rejects under representative conditions. ACLs protect against unrelated local users, not malware/administrators. Keep source-controlled directories free of all real biometric and attendance files, including screenshots that expose actual names/faces.
