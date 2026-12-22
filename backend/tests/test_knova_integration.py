import time

import pytest
from pydantic import ValidationError

from app.api.v1.endpoints.integration import RedeemRequest, signature_for, signature_is_valid

SECRET = "x" * 40
BODY = b'{"link_ref":"7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11"}'


def good(action="links.revoke", body=BODY, stamp=None):
    stamp = stamp or str(int(time.time()))
    return stamp, signature_for(SECRET, stamp, action, body)


def test_valid_signature_is_accepted():
    stamp, sig = good()
    assert signature_is_valid(SECRET, "links.revoke", stamp, sig, BODY)


def test_changed_body_is_rejected():
    stamp, sig = good()
    assert not signature_is_valid(SECRET, "links.revoke", stamp, sig, BODY + b" ")


def test_signature_cannot_be_reused_for_another_action():
    stamp, sig = good("links.revoke")
    assert not signature_is_valid(SECRET, "links.redeem", stamp, sig, BODY)


def test_old_or_malformed_timestamp_is_rejected():
    old = str(int(time.time()) - 3600)
    assert not signature_is_valid(SECRET, "links.revoke", old, signature_for(SECRET, old, "links.revoke", BODY), BODY)
    assert not signature_is_valid(SECRET, "links.revoke", "abc", "00", BODY)


def test_wrong_secret_is_rejected():
    stamp = str(int(time.time()))
    assert not signature_is_valid(SECRET, "links.revoke", stamp, signature_for("y" * 40, stamp, "links.revoke", BODY), BODY)


def test_redeem_code_must_use_the_allowed_alphabet():
    base = dict(link_ref="7f9c2c1e-9d1c-4f5a-8a54-0c1d0a2e4b11", display_name="Ada", guardian_pending=False, terms_version="2026-12")
    assert RedeemRequest(code="TESTJN23", **base)
    for bad in ["testjn23", "TESTJN2", "TESTJN20", "TESTJNIO"]:
        with pytest.raises(ValidationError):
            RedeemRequest(code=bad, **base)
