# Fixtures — Feature 13 (password reset)

Used by `tests/e2e/pw-reset/`.

| File | Used by | Content |
|---|---|---|
| `invalid-request-bodies.json` | `01-request.e2e.test.ts` | Bodies the request endpoint must reject with `400` |
| `invalid-confirm-bodies.json` | `02-confirm.e2e.test.ts` | Bodies the confirm endpoint must reject with `400` |

Placeholders replaced at run time:

- `<VALID_TOKEN>`: a real, unexpired reset token for a test citizen.
- `<129_CHARS>`: a string one character above the spec's `maxLength` of 128.

Test accounts are created by the suite through Feature 11 registration, with
addresses under the reserved `example.test` domain. No real person's data is
used anywhere.
