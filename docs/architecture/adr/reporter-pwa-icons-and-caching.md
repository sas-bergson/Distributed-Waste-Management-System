# ADR: Reporter PWA icons and caching

**Status:** Proposed · **Feature:** 44 · **Objective:** 1

!!! note "Needs confirmation"
    The reasons and consequences below are not yet confirmed by the implementer.

This record describes three choices made in
[PR #126](https://github.com/sas-bergson/Distributed-Waste-Management-System/pull/126)
(commit `6fa5054`). The reasons and consequences are the DOC author's analysis.

## 1. SVG data-URI icons

**Context.** An installable app needs icons in its manifest.

**Decision.** Embed SVG icons in the manifest as `data:` URIs.

**Consequences.** No separate image files or requests are needed, and SVG scales to any
size. The manifest is harder to read and edit, and support for SVG icons differs between
browsers and platforms, so installation must be tested on the target devices.

**Alternative.** PNG files at 192x192 and 512x512.

## 2. Network-first loading, including translations

**Context.** Labels should be current when online and still available offline.

**Decision.** For every intercepted `GET` request, including the locale files, try the
network first and fall back to the cache.

**Consequences.** Online users get the latest labels. On a slow network the app waits for
the network before using the cache.

**Alternative.** Cache-first or stale-while-revalidate: faster, but labels can be out of date.

## 3. No caching of report traffic

**Context.** Report requests carry user data and must reach the server.

**Decision.** The service worker does not intercept non-`GET` requests, paths containing
`/reports`, or paths starting with `/v1/api/`.

**Consequences.** Reports are never answered from the cache. The service worker does not
save failed reports, so the app needs its own offline queue, which is not implemented yet.

**Alternative.** Background Sync in the service worker, which is not available in all browsers.
