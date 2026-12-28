# VisionGuard AI security and privacy

## Supported use

VisionGuard AI is a single-user, local PPE decision-support prototype. Operators must review detections. Tracking identifiers are temporary. Lost tracks and session shutdown do not establish recovery.

Run on a trusted Windows account. Bind explicitly to IPv4 loopback and keep one backend worker. Use the [Windows launcher with an explicit demo file](DEPLOYMENT.md#build-and-run). Starting the backend with no database override can select the original database.

Do not expose the backend, dev server, camera stream or API documentation over LAN, a tunnel or the public internet. No application login, role enforcement or TLS is provided. Other local programs and users with access to the machine may be able to read records, change reviews or control monitoring. Public use requires authentication, authorization for each operation, TLS, abuse controls and a privacy review.

## Controls and limits

- The local browser middleware accepts loopback hosts, same-origin requests and explicitly configured local dashboard origins on ports 5173 or 8000. It rejects unapproved browser origins before routing and restricts cross-site embedding. Local clients lacking browser headers can still call the API. CORS and browser headers do not authenticate clients.
- Successful API and handled API responses use no-store caching. The server can retain the latest annotated JPEG in memory after a session for the last-frame display. Stop monitoring explicitly, confirm session persistence and shut down the backend when done. Navigating away does not release the camera.
- Image analysis accepts single-frame JPEG or PNG content with matching declared type. The file limit is 8 MiB, with a 64 KiB request allowance for multipart overhead. Maximum dimensions are 4096 by 4096 pixels. Both file content and size are checked. Do not rely on upload limits for protection against sustained load.
- Local video selection is restricted to supported files under assets/video_test. Keep this directory controlled by the operator. Use trusted model weights only and check the selected model hash against the approved local baseline.
- The inference lock is process-local. Running multiple backend workers would permit competing GPU and camera operations.
- Debug mode is off. Internal exceptions can still appear in terminal logs. Treat raw logs, session IDs, review notes, evidence, screenshots and QA reports as private.

## Data handling

Use only authorized test footage and inform anyone who might appear in camera view. Stop capture when testing ends. Restrict Windows file access to authorized users. SQLite stores sessions, statistics, incident and review data locally. No automated retention schedule or application-level database encryption was established in this review. Define who may access the data and when it will be removed before any operational trial. Do not publish raw sessions, datasets, weights, private configuration, media, SQLite files, sidecars or credentials.

Use a separate QA database for tests. Preserve original data and backups. Do not delete evidence or operational records as part of a test. Review staged changes before every push. If credentials are exposed, revoke or rotate them and review repository history separately.

Keep Windows protections in place. If Smart App Control blocks an executable, check its publisher and official distribution source. Do not disable security controls to run an unverified binary.

## Verification and reporting

Run the backend regression suite with a disposable database, including tests/test_local_security.py. Verify actual listeners after startup. Treat device configuration, dependency audits, license review and deployment validation as separate release checks. Report concerns privately to the project maintainer with the version, affected feature and sanitized observations. Do not include secrets, raw logs, footage or personal data in public issues.

## Day 9 release decision

The [Day 8 security report](../reports/day8_security_report.md) records outstanding Python dependency findings. The published summary does not list affected versions, advisory identifiers or remediation status per package. Its npm result describes the audit at that time only. The [retest](../reports/day8_qa_retest_results.json) covers local application behavior.

Before a broader trial, the maintainer should complete the following checks.

1. Reconcile the private audit with the two Python requirement files. Record advisory IDs, dependency paths, exposure, proposed fixes and ownership in a private register.
2. Evaluate changes in an isolated copy. Recheck dependency compatibility, CUDA inference, upload handling, stream shutdown, persistence and review. Keep the validated GPU environment intact.
3. Define access, consent, retention, deletion and recovery procedures. Introduce authenticated access, per-operation authorization, TLS and abuse controls before moving beyond loopback.
4. Independently review the exact frames, identifiers, source filenames, audio and distribution rights before sharing new media. Anyone with the [demo link](https://youtu.be/fn5oBB4Hs-s) can reshare it. The public README makes it discoverable.

If an unexpected stop occurs, verify the saved outcome in History. Preserve sanitized diagnostics privately and investigate the request initiator. After an image analysis error, disregard any previous annotations until a successful response for the current image. See the [QA register](../reports/day7_bug_register.md).

## Reference guidance

- [Starlette middleware](https://www.starlette.io/middleware/)
- [OWASP file upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP REST security guidance](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Microsoft Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview)
