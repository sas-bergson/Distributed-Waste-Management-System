# Gateway and Auth (Groups 2 and 3, Objective 3)

The `gateway` service is the single entry point of DWMS: it authenticates
callers, applies rate limits and routes requests to the other services. The
Auth features (11–13) and the Tenancy features (15–16) live in it; Feature 14
stores photos in its own `photo-svc`.

| Feature | Guide |
|---|---|
| 13 — Password reset | [Reset a forgotten password](guides/pw-reset-guide.md) |

The other gateway features add their pages to `reference/` (IMP) and
`guides/` (DOC) in this folder.
