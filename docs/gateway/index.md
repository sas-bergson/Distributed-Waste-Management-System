# Gateway Service Documentation

The **Gateway** (`services/gateway`) is the single entry point for the Distributed Waste Management System (DWMS), running on port **`8080`** and enforcing authentication and security policies defined in **ADR-0001**.

## Technical References

- [Citizen Authentication & RS256 JWT Reference](reference/jwt-auth.md) — Stateless RS256 token issuance, refresh token rotation, logout revocation, and public JWKS discovery (Feature 12).
