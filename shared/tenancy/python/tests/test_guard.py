"""Unit tests for the service-side tenant guard (contract cases noted as T#, rules as G#)."""

import pytest
from dwms_tenancy import (
    TenantGuardError,
    authenticate,
    require_tenant,
    tenant_key,
    tenant_scope,
)
from lab.mock_issuer import forged_token_other_key, unsigned_token
from lab.mock_tenants import TENANT_A, TENANT_B, TENANT_SUSPENDED


def _auth(verifier, directory, token, tenant_header=None):
    return authenticate(
        authorization=f"Bearer {token}" if token is not None else None,
        tenant_header=tenant_header,
        verifier=verifier,
        directory=directory,
    )


def _refused(status, code, fn, *args, **kwargs):
    with pytest.raises(TenantGuardError) as exc:
        fn(*args, **kwargs)
    assert (exc.value.status, exc.value.code) == (status, code)
    return exc.value


def test_valid_token_gives_the_callers_own_tenant(issuer, verifier, directory):
    principal = _auth(verifier, directory, issuer.token(sub="u-a", role="field_agent", tenant_id=TENANT_A))
    assert (principal.sub, principal.role, principal.tenant_id) == ("u-a", "field_agent", TENANT_A)
    assert tenant_scope(principal) == TENANT_A


# --- T6: missing, expired, forged tokens -> 401 ---------------------------------

def test_t6_no_token_is_401(verifier, directory):
    _refused(401, "unauthorized", _auth, verifier, directory, None)


def test_t6_non_bearer_scheme_is_401(verifier, directory):
    _refused(401, "unauthorized", authenticate, authorization="Basic abc", tenant_header=None,
             verifier=verifier, directory=directory)


def test_t6_expired_token_is_401(issuer, verifier, directory):
    token = issuer.token(sub="u-a", role="citizen", tenant_id=TENANT_A, ttl_seconds=-3600)
    _refused(401, "unauthorized", _auth, verifier, directory, token)


def test_t6_token_signed_by_another_key_is_401(verifier, directory):
    token = forged_token_other_key(sub="u-a", role="admin", tenant_id=TENANT_B)
    _refused(401, "unauthorized", _auth, verifier, directory, token)


def test_t6_forged_token_reusing_the_real_key_id_is_401(issuer, verifier, directory):
    token = forged_token_other_key(sub="u-a", role="admin", tenant_id=TENANT_B, kid=issuer.kid)
    _refused(401, "unauthorized", _auth, verifier, directory, token)


def test_t6_unsigned_alg_none_token_is_401(verifier, directory):
    token = unsigned_token(sub="u-a", role="admin", tenant_id=TENANT_B)
    _refused(401, "unauthorized", _auth, verifier, directory, token)


@pytest.mark.parametrize("claim", ["tenant_id", "sub", "role"])
def test_t6_token_without_identity_claim_is_401(issuer, verifier, directory, claim):
    token = issuer.token(sub="u-a", role="citizen", tenant_id=TENANT_A, drop=(claim,))
    _refused(401, "unauthorized", _auth, verifier, directory, token)


def test_t6_empty_tenant_claim_is_401_not_a_wider_scope(issuer, verifier, directory):
    token = issuer.token(sub="u-a", role="citizen", tenant_id="   ")
    _refused(401, "unauthorized", _auth, verifier, directory, token)


def test_t6_wrong_audience_is_401(issuer, verifier, directory):
    token = issuer.token(sub="u-a", role="citizen", tenant_id=TENANT_A, aud="another-system")
    _refused(401, "unauthorized", _auth, verifier, directory, token)


# --- T4 / T5 / G3: the token is the only source of truth for the tenant ---------

def test_t4_matching_trusted_header_is_accepted(issuer, verifier, directory):
    token = issuer.token(sub="u-a", role="citizen", tenant_id=TENANT_A)
    assert _auth(verifier, directory, token, tenant_header=TENANT_A).tenant_id == TENANT_A


def test_t5_header_naming_another_tenant_is_403_mismatch(issuer, verifier, directory):
    token = issuer.token(sub="u-a", role="citizen", tenant_id=TENANT_A)
    _refused(403, "tenant_mismatch", _auth, verifier, directory, token, tenant_header=TENANT_B)


def test_t5_even_admin_cannot_send_a_mismatching_header(issuer, verifier, directory):
    token = issuer.token(sub="root", role="admin", tenant_id=TENANT_A)
    _refused(403, "tenant_mismatch", _auth, verifier, directory, token, tenant_header=TENANT_B)


# --- T11: suspended and unknown tenants ------------------------------------------

def test_t11_suspended_tenant_is_403(issuer, verifier, directory):
    token = issuer.token(sub="u-s", role="supervisor", tenant_id=TENANT_SUSPENDED)
    _refused(403, "tenant_suspended", _auth, verifier, directory, token)


def test_t11_suspension_applies_to_tokens_issued_before_it(issuer, verifier, directory):
    token = issuer.token(sub="u-b", role="citizen", tenant_id=TENANT_B)
    assert _auth(verifier, directory, token).tenant_id == TENANT_B
    directory.suspend(TENANT_B)
    _refused(403, "tenant_suspended", _auth, verifier, directory, token)


def test_unknown_tenant_is_403(issuer, verifier, directory):
    token = issuer.token(sub="u-x", role="citizen", tenant_id="district-does-not-exist")
    _refused(403, "tenant_forbidden", _auth, verifier, directory, token)


# --- T10 / G5: admin is the only, explicit cross-tenant exception -----------------

def test_t10_admin_scope_is_all_tenants(issuer, verifier, directory):
    principal = _auth(verifier, directory, issuer.token(sub="root", role="admin", tenant_id=TENANT_A))
    assert tenant_scope(principal) is None


def test_non_admin_scope_is_never_none(issuer, verifier, directory):
    for role in ("citizen", "field_agent", "supervisor", "operator"):
        principal = _auth(verifier, directory, issuer.token(sub="u", role=role, tenant_id=TENANT_A))
        assert tenant_scope(principal) == TENANT_A


def test_role_name_must_match_exactly(issuer, verifier, directory):
    principal = _auth(verifier, directory, issuer.token(sub="u", role="ADMIN", tenant_id=TENANT_A))
    assert tenant_scope(principal) == TENANT_A  # "ADMIN" is not "admin"


def test_naming_another_tenant_is_403_forbidden(issuer, verifier, directory):
    principal = _auth(verifier, directory, issuer.token(sub="u-a", role="supervisor", tenant_id=TENANT_A))
    require_tenant(principal, TENANT_A)
    _refused(403, "tenant_forbidden", require_tenant, principal, TENANT_B)


def test_admin_may_name_another_tenant(issuer, verifier, directory):
    principal = _auth(verifier, directory, issuer.token(sub="root", role="admin", tenant_id=TENANT_A))
    require_tenant(principal, TENANT_B)


# --- T7 / T8 / G6: shared state is keyed by tenant --------------------------------

def test_t7_t8_same_parameters_give_different_keys_per_tenant():
    assert tenant_key(TENANT_A, "viewport", "9.7,4.0,9.8,4.1", "13") != tenant_key(
        TENANT_B, "viewport", "9.7,4.0,9.8,4.1", "13"
    )
    assert tenant_key(TENANT_A, "idem", "key-1").startswith(f"tenant:{TENANT_A}:")


@pytest.mark.parametrize("bad", ["", "   "])
def test_key_refuses_a_missing_tenant(bad):
    with pytest.raises(ValueError):
        tenant_key(bad, "viewport")


def test_key_accepts_any_opaque_tenant_id_including_colons():
    # The contract leaves the tenant id format open, so the key must not restrict it.
    assert tenant_key("a:b", "viewport") == "tenant:a%3Ab:viewport"
    assert tenant_key("urn:uuid:7c2f", "idem", "k").startswith("tenant:urn%3Auuid%3A7c2f:")


@pytest.mark.parametrize(
    "first, second",
    [
        (("a:b", "x"), ("a", "b:x")),          # separator moved between tenant and part
        (("a", "b", "c"), ("a", "b:c")),       # separator moved between parts
        (("a%3Ab", "x"), ("a:b", "x")),        # an id that already looks encoded
        (("a", ""), ("a",)),                   # empty part vs no part
    ],
)
def test_key_encoding_is_collision_free(first, second):
    assert tenant_key(*first) != tenant_key(*second)


def test_duplicate_tenant_headers_must_all_match_the_token(issuer, verifier, directory):
    token = f"Bearer {issuer.token(sub='u-a', role='citizen', tenant_id=TENANT_A)}"
    # A matching first copy must not hide a different second one.
    _refused(403, "tenant_mismatch", authenticate, authorization=token,
             tenant_header=[TENANT_A, TENANT_B], verifier=verifier, directory=directory)
    principal = authenticate(authorization=token, tenant_header=[TENANT_A, TENANT_A],
                             verifier=verifier, directory=directory)
    assert principal.tenant_id == TENANT_A


def test_registry_outage_fails_closed_with_503(issuer, verifier):
    class DownDirectory:
        def status(self, tenant_id):
            raise TimeoutError("tenancy service did not answer")

    token = f"Bearer {issuer.token(sub='u-a', role='citizen', tenant_id=TENANT_A)}"
    _refused(503, "tenancy_unavailable", authenticate, authorization=token, tenant_header=None,
             verifier=verifier, directory=DownDirectory())


def test_error_envelope_matches_the_contract():
    err = TenantGuardError(403, "tenant_forbidden", "You do not have access to this tenant.")
    assert err.envelope("req-1") == {
        "error": {"code": "tenant_forbidden", "message": "You do not have access to this tenant.",
                  "request_id": "req-1"}
    }
