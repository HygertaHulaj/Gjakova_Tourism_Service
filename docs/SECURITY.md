# Security Model

Scope: authentication and authorization of municipal staff (Phase 4). Infrastructure hardening (TLS, security headers, nginx limits, network isolation, rows-only database role, secrets, backups) is in [DEPLOYMENT.md](DEPLOYMENT.md) (Phase 14, ADR-43).

## Who authenticates

- **Visitors never authenticate.** The public API is read-only and serves only published content (ADR-5, ADR-26).
- **Municipal staff** sign in to the admin dashboard with email + password. There is no self-registration: an administrator creates each account, and the first administrator is created with `python -m app.scripts.create_admin`.

## Session strategy (ADR-28)

| Aspect | Choice |
|---|---|
| Session state | **Server-side.** `staff_sessions` rows; the browser holds an opaque 256-bit token |
| Stored secrets | Only SHA-256 hashes of the session and CSRF tokens. A database leak does not yield usable cookies |
| Cookie `sn_session` | `HttpOnly; Secure; SameSite=Strict; Path=/api`. JavaScript can't read it, so XSS can't steal it |
| Cookie `sn_csrf` | Same attributes but readable. The frontend sends it back as `X-CSRF-Token` on POST/PUT/PATCH/DELETE |
| CSRF check | Synchronizer token: the header must match the hash stored **on that session** (not just the cookie). Also covered by `SameSite=Strict` |
| Lifetime | Idle timeout 60 min (`SESSION_IDLE_MINUTES`) + absolute limit 10 h (`SESSION_ABSOLUTE_HOURS`) |
| Revocation | Immediate. Logout, password change (other sessions), admin password reset and deactivation all revoke rows; the next request is rejected |
| Permission changes | Take effect on the next request: permissions are computed from current roles on every request, never cached in a token |

### Why not JWT

JWT access + refresh tokens (the original ADR-4) add refresh rotation, reuse detection and a signing key, and they still can't be revoked before they expire without a server-side denylist. For a handful of staff on one server, a server-side session is simpler and can be revoked instantly. The cost is one indexed primary-key lookup per admin request. The public API is unaffected because it is cookie-less.

### Security implications and residual risks

- **XSS** can't read the session cookie, but injected script could still act within an open admin tab (it could read `sn_csrf`). Mitigations: Vue escapes output by default, there is no `v-html` with user content (to be enforced in review), and a strict Content-Security-Policy is planned at nginx (Phase 14).
- **CSRF** needs both the token (unreadable cross-site) and a same-site request.
- **Session fixation:** a new random token is created on every login. Tokens are never taken from the client.
- **Stolen laptop with an open session:** limited by the idle and absolute timeouts. Changing the password ends all other sessions.
- **Cookies need HTTPS** (`COOKIE_SECURE=true`, enforced in staging and production). Only local HTTP development disables it.

## Passwords

- bcrypt with cost 12 (`BCRYPT_ROUNDS`; values below 12 are refused in staging and production).
- Policy: at least 12 characters, at most 72 bytes (bcrypt's limit; longer passwords are rejected, not truncated), no leading or trailing spaces, must not contain the email's local part, at least 4 distinct characters. Passwords are never echoed in errors or logs.
- **Temporary passwords:** accounts created or reset by an administrator must change the password before doing anything else (`password_change_required`).
- Unknown emails are checked against a dummy hash, so response timing doesn't reveal which accounts exist.
- Wrong password, unknown email and deactivated account all return the same response: `401 invalid_credentials`.

## Login rate limiting

| Limit | Default | Key |
|---|---|---|
| Attempts per client IP | 20 / minute | IP (`X-Forwarded-For` only from `TRUSTED_PROXY_IPS`) |
| Failures per email | 5 / 15 minutes | lower-cased email, **including unknown emails**, so lock-out doesn't reveal accounts |

When exceeded, the API returns `429 rate_limited` with `Retry-After`. Counters live in the API process (one process in the MVP) and reset on restart. nginx `limit_req` adds an outer layer ([DEPLOYMENT.md](DEPLOYMENT.md#limits)).

## Roles and permissions

| Permission | admin | editor | approver |
|---|:-:|:-:|:-:|
| `users.manage` — staff accounts, roles, password resets | ✓ | | |
| `audit.read` | ✓ | | |
| `qr.manage` (Phase 8) | ✓ | | |
| `categories.manage` (Phase 6) | ✓ | | |
| `places.edit` (Phase 6) | | ✓ | |
| `media.manage` (Phase 6) | | ✓ | |
| `places.review` — approve / publish (Phase 6) | | | ✓ |

- Routes check **permissions**, never role names (`require_permission(...)`). The mapping lives in `app/core/permissions.py`.
- Separation of duties: admin does not imply content rights. One person may hold several roles; the Phase 6 workflow will still forbid approving one's own submission.
- Guard rails: an admin cannot deactivate themselves or remove their own admin role, and the last active admin can't be removed.

## Audit log

Written in the same transaction as the change, so it is never missing or orphaned. Current actions: `auth.login`, `auth.login_failed` (reason: wrong_password / unknown_email / inactive), `auth.logout`, `auth.password_change`, `user.create`, `user.update` (changed fields and role diff), `user.password_reset`, `user.bootstrap_admin_created|updated`.

It never records passwords, tokens, session ids or IP addresses. Readable through `GET /api/v1/admin/audit-logs` with `audit.read`.

## Content integrity and uploads (Phase 6)

- **Four eyes:** content reaches the public only through submit → approve by a different person. Published content can be changed only by approvers and every change is audited per field (ADR-33).
- **Uploads:** the format is detected from the content, never from the filename or Content-Type. Only JPEG/PNG/WebP are accepted. Pixel-bomb and size limits apply, the request body is read only up to the limit, and every image is re-encoded, so no uploaded bytes are ever served as received. **EXIF/GPS metadata is removed.** Storage paths are server-generated UUIDs, and path containment is checked as defence in depth (ADR-34).
- **Rights:** photos are public only after a staff member confirms the Municipality may publish them.

## Not yet covered

Two-factor authentication (TOTP) is a candidate for production hardening. The MVP doesn't have it: staff numbers are small, and the brief doesn't require it. Also not yet covered: an "active sessions" list for users, rate-limit counters shared across processes, and security headers and CSP (Phase 14).
