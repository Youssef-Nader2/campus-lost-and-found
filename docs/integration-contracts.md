# Integration contracts — Phase 04

The local JSON API, server-rendered UI, PostgreSQL repository and local photo adapter are implemented. These interfaces are proposed for team integration; AWS, S3, EBS, IAM and production deployment remain pending. The original JSON create remains unchanged. A separate multipart endpoint implements the former optional-photo proposal without breaking the JSON contract.

| Mode / route | Input and success | Errors / access |
|---|---|---|
| Public `GET /health` | 200 `{"status":"ready"}` after `SELECT 1` | 503 if DB unavailable; no S3/EBS readiness claim |
| Public `GET /reports` | `q`, `kind`, `category`, `status`, `limit`, `offset`; 200 `{items,total,limit,offset}` | 422 invalid filters |
| Public `GET /reports/{id}` | UUID; 200 report with `photo_url` or null | 404 absent, 422 malformed |
| Public `POST /reports` | JSON six metadata fields; 201 report, Location | 422 invalid/extra fields; no upload in JSON |
| Public `POST /reports/with-photo` | Multipart six fields plus optional `photo`; 201 report, Location | 400 malformed/too many parts; 413 size; 415 type; 422 metadata/image; 503 unavailable |
| Public `GET /reports/{id}/photo` | Resolve the report's key and return local PNG/JPEG | 404 missing/unsafe; `nosniff`, `Cache-Control: no-store`; never arbitrary key access |
| Public `/`, `GET /ui/new`, `POST /ui/reports`, `GET /ui/reports/{id}` | Browse/filter/page, multipart create form with CSRF, detail; successful form POST redirects 303 | Safe validation/error states; no admin controls |
| Isolated admin `GET /admin`, `POST /admin/reports/{id}/status` | Basic auth and signed CSRF browser form; 303 on success | 401 missing/invalid credentials; 403 wrong peer, host, origin or token; 404 missing |
| Isolated admin `PATCH /reports/{id}/status` | Existing Basic-auth JSON `open`/`resolved`; 200 | 401/403/404/422/503; browser Origin denied, public app never registers route |

Report metadata contains UUID, title, description, kind, category, location, event_date, status and timezone-aware created_at. It contains `photo_url` only when the local adapter finds a photo with a recognized PNG/JPEG header; otherwise null. Internal `photo_key` is never returned. UTF-8 strings are trimmed and checked; six metadata fields are required and extra fields are rejected. Search `q` is a literal case-insensitive 1–200 character substring over title/description, with wildcard escaping. Filter category is at most 80, limit 1–100 (default 50), offset 0–9223372036854775807 (default 0). Ordering is `created_at DESC, id DESC`; count/page statements can diverge during concurrent writes. Team confirmation remains pending. Errors are sanitized `{"error":{"code":"...","message":"..."}}`.

## Local photo adapter and consistency

`PhotoStorage` provides `put(bytes)->key`, `read(key)->bytes|None`, `delete(key)` and `exists(key)`. Keys are server-generated `reports/<32 lowercase UUID hex>/photo`; original filenames are not stored. The local implementation restricts keys and paths, rejects links/junctions and uses exclusive temporary files plus atomic hard-link creation. A local storage root must be private to the application account: Windows lacks `O_NOFOLLOW`, so local attackers able to modify the storage tree can race path checks. The app never broadly mounts this root. Future S3 integration must use the private versioned bucket, instance role, correct image Content-Type and short-lived authorized URLs; it must not silently fall back to local storage.

Metadata is validated before any file write. The application bounds actual multipart body bytes to 5 MiB + 64 KiB (not just Content-Length), with one file, eight text fields and 24,576 bytes per text part; nonmultipart POST/PATCH bodies are bounded at 64 KiB. PNG/JPEG content, MIME and extension must match; 5 MiB input and output, maximum 6000 pixels per side and 16 million pixels, no animated images. Pillow verifies, decodes, applies EXIF orientation, copies pixels to a fresh image and re-encodes without EXIF/embedded metadata. Multipart body is buffered within the bound before parsing. Member 4 must add an ingress limit; this does not mitigate all abuse or network buffering.

File and DB commits cannot be atomic. A storage failure creates no report. If DB/session creation or an insert/flush fails before commit, rollback and best-effort deletion target only the newly generated object; cleanup failure logs a sanitized inventory-reconciliation warning without keys or paths. If commit raises, its outcome may be ambiguous: the service attempts a separate DB readback, retains the object even if no row is immediately visible, logs a sanitized reconciliation warning and rethrows the original error. Reconciliation must compare DB keys with private storage inventory; no claim of atomicity or automatic orphan repair is made. Tested failures are injected and are not AWS evidence.

## Runtime configuration and security

`DATABASE_URL`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `S3_BUCKET`, `AWS_REGION`, `STORAGE_MODE`, `DB_DATA_DIR`, `ADMIN_PASSWORD`, `ADMIN_ENABLED` retain their meanings. `LOCAL_STORAGE_DIR` defaults to ignored `.local-data/photos`; `PUBLIC_ORIGIN` defaults to `http://127.0.0.1:8000`; `ADMIN_ORIGIN` defaults to `http://127.0.0.1:8001`. `.env.example` is not automatically loaded. Only `STORAGE_MODE=local` is implemented; S3/unknown modes fail clearly at startup.

Both browser mutation flows use random signed, expiring double-submit tokens in hidden form fields and HttpOnly, SameSite=Strict cookies. Admin signatures bind to the authenticated shared admin secret; every admin page/action requires Basic auth, and the loopback peer guard remains. Configured origin and Host must match exactly; when Origin is absent a same-origin Referer is required. Cookies are Secure for configured HTTPS and not Secure for local HTTP. Tokens are per-process and invalidate on restart; a multiworker deployment needs a reviewed shared-key/session design. No arbitrary forwarding headers are trusted. Public anonymous report creation still needs anti-abuse controls for real use. No real admin credential may traverse public unencrypted HTTP. M4 must validate actual SSH/TLS and container/network boundaries, and M6 must independently test CSRF and access controls.

## Phase 06 compatibility note

Runtime dependencies were updated, including FastAPI and Starlette, after advisory review; the public/admin routes and payload contracts above are unchanged and were retested locally. Nonblocking Linux file open rejects non-regular photo objects without waiting on a FIFO. This does not make concurrent filesystem path swaps safe. M3/M4 must review adapter and deployment integration; see [Phase 06 handoff](handoffs/member-1-phase-06.md).
