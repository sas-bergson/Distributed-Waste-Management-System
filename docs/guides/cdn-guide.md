# CDN & Cache Headers Guide

> **Feature 7 — DOC role** · Objective: `chore` · Implementation: `feat/chore/<name>/cdn-config` · Tests: `test/chore/cdn-cache`
>
> This guide explains how DWMS tells browsers and CDNs what to cache and for how long, how to change that policy safely, and how to check that it works. It documents the files in `infrastructure/cdn/` and the contract tests in `tests/integration/cdn/`.

---

## 1. Why this exists

The two DWMS frontends (`frontend/dashboard` and `frontend/reporter`) are static single-page apps served from a CDN or a plain web server. Two things go wrong without an explicit cache policy:

- **Stale app after a deploy.** If the HTML shell is cached for too long, users keep loading old JavaScript. For field agents who work offline, a stale service worker can pin them to an old version of the reporting form.
- **Wasted bandwidth.** Build output with a content hash in its filename never changes, so re-downloading it on every visit is pointless, especially on mobile connections.

The policy resolves this by caching each kind of file according to how often it changes.

---

## 2. What is in `infrastructure/cdn/`

| File | Purpose |
|------|---------|
| `cache-policy.json` | **Single source of truth.** Lists every cache rule, the reason for it, and the security headers. |
| `_headers` | The policy in Cloudflare Pages / Netlify `_headers` format, for CDN deployment. |
| `nginx.conf` | The same policy as an nginx `server` block, for local Docker or self-hosted origins. |
| `security-headers.conf` | The security headers as an nginx snippet, included by every `location` in `nginx.conf`. |

`_headers` and `nginx.conf` must always match `cache-policy.json`. Contract tests enforce this (section 6).

---

## 3. The cache policy

| Rule | Paths | `Cache-Control` | Why |
|------|-------|-----------------|-----|
| `html-shell` | `/`, `/index.html` | `public, max-age=0, must-revalidate` | The shell references the hashed bundles, so it must revalidate for new deploys to appear immediately. |
| `service-worker` | `/sw.js`, `/service-worker.js` | `public, max-age=0, must-revalidate` | A stale service worker can pin users, including offline field agents, to an old app version. |
| `manifest` | `/manifest.webmanifest` | `public, max-age=3600` | The PWA manifest rarely changes; 1 hour is a safe default. |
| `hashed-assets` | `/assets/*` | `public, max-age=31536000, immutable` | Filenames contain a content hash, so a changed file always gets a new URL. Cached for 1 year. |
| `static-media` | `/icons/*`, `/fonts/*` | `public, max-age=2592000` | Unhashed but rarely changing: 30 days. |
| `locales` | `/locales/*` | `public, max-age=3600` | Translation files are unhashed and edited by people; they should refresh within an hour.

### API responses — private data must not be cached


The static frontend cache rules above do not apply to API responses. Responses from `/v1/api/*` may contain user-specific or tenant-specific information and must not be stored by shared caches or browsers.

The API server must return:

`Cache-Control: private, no-store`

This prevents sensitive API responses from being stored in browser caches or shared CDN caches. Do not apply the public caching rules used for static frontend assets to API responses.


### How to read a `Cache-Control` value

- `max-age=N` — the file may be reused for `N` seconds without asking the server.
- `max-age=0, must-revalidate` — always ask the server whether the file changed. If not, the server answers with a small "not modified" response and the cached copy is used.
- `immutable` — the file will never change at this URL, so the browser does not even revalidate on reload.
- `public` — shared caches (the CDN) may store the file.

### The one rule that matters most

**Only files whose names contain a content hash may be `immutable`.** If you mark an unhashed file such as `/locales/en.json` as immutable, users can never receive an update to it. The tests enforce this.

---

## 4. Security headers

The same four headers are sent on every response:

| Header | Value | Effect |
|--------|-------|--------|
| `X-Content-Type-Options` | `nosniff` | The browser trusts the declared content type and does not guess. |
| `X-Frame-Options` | `DENY` | The app cannot be embedded in a frame on another site. |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Other sites only receive the origin, never the full URL. |
| `Permissions-Policy` | `geolocation=(self), camera=(self), microphone=()` | Same-origin pages may use location and camera; the microphone is disabled. |

`geolocation=(self)` is deliberate: the reporter app captures GPS for waste reports (Objective 1), and a policy that blocked geolocation would break it. A test guards this.

---

## 5. Deploying the policy

### Option A — Cloudflare Pages or Netlify (`_headers`)

1. Put `infrastructure/cdn/_headers` in the **root of the published build output** (for example, copy it into the Vite `dist/` folder as part of the build).
2. Deploy as usual. The platform reads the file and applies the rules.

> **Important:** Cloudflare Pages **merges** the headers from *every* rule that matches a path. That is why:
> - the catch-all `/*` rule sets only security headers and **never** `Cache-Control`;
> - no two `Cache-Control` rules may match the same path.
>
> If two rules matched `/assets/app.js`, the response would carry conflicting `Cache-Control` values.

### Option B — nginx (local Docker or self-hosted)

`nginx.conf` contains only a `server { ... }` block, so it belongs in nginx's `conf.d/` directory, **not** in place of the main `nginx.conf`. It expects the security snippet at `/etc/nginx/snippets/security-headers.conf`.

Example (adapt paths to your layout; not yet run in CI):

```bash
docker run --rm -p 8080:80 \
  -v "$PWD/infrastructure/cdn/nginx.conf:/etc/nginx/conf.d/default.conf:ro" \
  -v "$PWD/infrastructure/cdn/security-headers.conf:/etc/nginx/snippets/security-headers.conf:ro" \
  -v "$PWD/<your-build-output>:/usr/share/nginx/html:ro" \
  nginx:<pinned-tag>
```

Per the contributing guide, pin the image tag rather than using `latest`. When the Compose scaffold (Feature 1) lands, this should become a Compose service.

> **nginx pitfall:** `add_header` directives are not inherited into a `location` that defines its own `add_header`. That is why every `location` in `nginx.conf` includes `security-headers.conf` explicitly. If you add a new `location`, include the snippet in it too.

### Differences between the two options

The two files implement the same rules, with one difference:

- **Unlisted paths** such as a client-side route like `/dashboard/map`:
  - `_headers` sends **no** `Cache-Control`, so the CDN's default applies.
  - `nginx.conf` falls back to the HTML shell (SPA fallback) and sends `public, max-age=0, must-revalidate`.

If you need identical behaviour across both, raise it with the implementer before changing either file.

---

## 6. Verifying the policy

### Run the contract tests (offline)

From the repository root:

```bash
python3 -m unittest discover -s tests/integration/cdn -v
```

Python 3 only; there are no extra dependencies. All 14 tests should pass. They parse `_headers`, `nginx.conf` and `security-headers.conf` and check them against `cache-policy.json`. They check that:

- every policy path is declared in `_headers` with the right value;
- exactly one `Cache-Control` applies to each example path;
- the catch-all rule never sets `Cache-Control`;
- HTML and service workers are never immutable or long-lived;
- only hashed assets are immutable (for one year);
- every rule is `public`;
- no two rules share a path;
- the security headers match the policy and appear in every nginx `location`;
- geolocation stays allowed for the reporter app.

These tests read the config files. They do **not** make real HTTP requests, so they cannot catch a platform that ignores or rewrites your headers.

### Check a live deployment

```bash
curl -sI https://<your-host>/                         # expect: max-age=0, must-revalidate
curl -sI https://<your-host>/assets/<hashed-file>.js  # expect: max-age=31536000, immutable
curl -sI https://<your-host>/locales/en.json          # expect: max-age=3600
```

Each response should contain exactly **one** `Cache-Control` header plus the four security headers. In the browser, the Network tab in DevTools shows the same headers per request.

---

## 7. Changing the policy

1. Edit `infrastructure/cdn/cache-policy.json` **first**, including a `why` and `examples` for any new rule.
2. Update `_headers` and `nginx.conf` to match.
3. Run the tests (section 6). Fix any failure before opening a PR.
4. In the PR, mark the objective as `chore` and describe the impact on cached users.

Adding a new cached path? Check it does not overlap an existing pattern. `/assets/*` already covers everything under `/assets/`.

---

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Users see the old app after a deploy | HTML shell or service worker served with a long `max-age` | Confirm both return `max-age=0, must-revalidate` (section 6). |
| Two `Cache-Control` values on one response | Overlapping rules in `_headers` | Make the patterns disjoint; the test `test_no_two_rules_share_a_path` helps. |
| An updated translation does not appear | Browser or CDN cache still within the 1-hour window | Wait, or purge the CDN cache for `/locales/*`. |
| An asset update is never picked up | The file was served as `immutable` without a hashed name | Add a content hash to the filename, or move it out of `/assets/`. |
| Security headers missing on some nginx paths | A new `location` lacks the `include` | Add `include /etc/nginx/snippets/security-headers.conf;` to it. |
| Location or camera blocked in the reporter app | `Permissions-Policy` changed | Restore `geolocation=(self)` and `camera=(self)`. |

---

## 9. Related

- `SUB_MODULES.md` — Feature 7, "CDN & cache headers" (IMP, TEST and DOC branches)
- `CONTRIBUTING.md` — Infrastructure section and Definition of Done
- [infrastructure/cdn/cache-policy.json](https://github.com/tembuckuslar/Distributed-Waste-Management-System/blob/feat/chore/tembuck_uslar/cdn-config/infrastructure/cdn/cache-policy.json) — the CDN cache policy implementation

**Objective:** `chore`
