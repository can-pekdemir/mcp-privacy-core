# Copyright 2026 Pekventures B.V.
# SPDX-License-Identifier: Apache-2.0
import itertools

import pytest

from mcp_privacy_core import Label, Registry, classify
from mcp_privacy_core.canon import canonical_json
from mcp_privacy_core.detect import bsn_valid, iban_valid, luhn_valid, tckn_valid, classify_text
from mcp_privacy_core.hookio import map_strings
from mcp_privacy_core.labels import BOTTOM, TOP, all_labels, join_all
from mcp_privacy_core.registry import split_tool_name


# --- checksums --------------------------------------------------------------

@pytest.mark.parametrize("iban", ["NL91ABNA0417164300", "NL91 ABNA 0417 1643 00", "GB82WEST12345698765432", "DE89370400440532013000"])
def test_iban_valid(iban):
    assert iban_valid(iban)


@pytest.mark.parametrize("iban", ["NL91ABNA0417164301", "NL91ABNA041716430", "XX00"])
def test_iban_invalid(iban):
    assert not iban_valid(iban)


def test_luhn():
    assert luhn_valid("4111111111111111")
    assert not luhn_valid("4111111111111112")


def test_bsn():
    assert bsn_valid("111222333")
    assert not bsn_valid("111222334")
    assert not bsn_valid("000000000")


def test_tckn():
    assert tckn_valid("10000000146")
    assert not tckn_valid("10000000147")
    assert not tckn_valid("00000000146")


# --- detection --------------------------------------------------------------

def test_detects_common_types():
    text = (
        "Mail jan.jansen@example.nl or call +31 6 12345678. "
        "IBAN NL91 ABNA 0417 1643 00, card 4111 1111 1111 1111, "
        "BSN 111222333, server 192.168.10.4, postcode 1012 AB."
    )
    c = classify_text(text)
    kinds = c.kinds
    for k in ("email", "phone", "iban", "card", "bsn", "ipv4", "nl_postcode"):
        assert kinds.get(k) == 1, (k, kinds)
    assert c.counts == {"contact": 2, "financial": 2, "identity": 1, "location": 1, "online_identifier": 1}


def test_national_ids_need_context_by_default():
    assert classify_text("order 111222333").kinds == {}
    assert classify_text("bsn: 111222333").kinds == {"bsn": 1}
    assert classify_text("order 111222333", {"national_id_requires_context": False}).kinds == {"bsn": 1}
    assert classify_text("T.C. Kimlik No: 10000000146").kinds == {"tckn": 1}


def test_sentence_final_punctuation():
    assert classify_text("My bsn is 111222333.").kinds == {"bsn": 1}
    assert classify_text("Host was 10.0.0.12.").kinds == {"ipv4": 1}
    assert classify_text("version 1.2.3.4.5").kinds == {}


def test_no_false_positive_on_plain_text():
    assert classify_text("The meeting is at 10:30 on 12 March, room 4.").findings == []


def test_special_category_keywords():
    c = classify_text("Patient diagnosed with diabetes", {"special_category_keywords": {"health": ["diabetes"]}})
    assert c.special_categories == ["health"]


def test_structured_payload_and_binary():
    payload = {"content": [{"type": "text", "text": "a@b.com"}, {"type": "image", "data": "A" * 1000}]}
    c = classify(payload)
    assert c.counts == {"contact": 1}
    assert c.unclassified_bytes == 1000


def test_distinct_values():
    c = classify_text("A@x.com, a@x.com, b@x.com")
    assert len(c.findings) == 3 and c.distinct_values() == 2


def test_classification_label():
    assert classify_text("nothing here").label() == BOTTOM
    assert classify_text("a@b.com").label() == Label("low", True, False)
    assert classify_text("NL91ABNA0417164300").label() == Label("medium", True, False)


# --- labels -----------------------------------------------------------------

def test_lattice_laws():
    L = all_labels()
    assert len(L) == 16
    for a, b in itertools.product(L, L):
        j = a.join(b)
        assert a.leq(j) and b.leq(j)                   # upper bound
        assert j == b.join(a)                          # commutative
        for c in L:
            if a.leq(c) and b.leq(c):
                assert j.leq(c)                        # least
    assert join_all(L) == TOP


def test_hints_cannot_lower_label():
    """Proposition 1 of the SPE paper, checked exhaustively."""
    hint_values = [
        {}, {"sensitiveHint": "low"}, {"sensitiveHint": "high"}, {"privateHint": True},
        {"privateHint": False}, {"sensitive": True}, {"untrusted": True}, {"sensitiveHint": "bogus"},
        "not a dict", None,
    ]
    for floor in all_labels():
        for h in hint_values:
            assert floor.leq(floor.join(Label.from_hints(h)))


def test_label_from_dict_rejects_unknown():
    with pytest.raises(ValueError):
        Label.from_dict({"levle": "high"})


# --- registry ---------------------------------------------------------------

REG = {
    "servers": {
        "Microsoft_365": {
            "processor": "Microsoft Ireland Operations Ltd", "region": "EU",
            "label": {"level": "medium", "private": True},
            "tools": {
                "outlook_.*": {"label": {"untrusted": True}},
                "outlook_send_.*": {"sends_external": True, "open_world": True},
            },
        }
    },
    "builtin": {"WebFetch": {"open_world": True, "sends_external": True, "label": {"untrusted": True}}},
    "unknown": {"label": {"level": "medium", "private": True, "untrusted": True}, "sends_external": True},
}


def test_split_tool_name():
    assert split_tool_name("mcp__Microsoft_365__outlook_email_search") == ("Microsoft_365", "outlook_email_search")
    assert split_tool_name("WebFetch") == (None, "WebFetch")


def test_registry_lookup_joins_patterns():
    r = Registry.from_dict(REG)
    t = r.lookup("mcp__Microsoft_365__outlook_send_mail")
    assert t.known and t.processor.startswith("Microsoft")
    assert t.label == Label("medium", True, True)
    assert t.sends_external and t.open_world
    s = r.lookup("mcp__Microsoft_365__sharepoint_search")
    assert s.label == Label("medium", True, False) and not s.sends_external


def test_registry_unknown_and_builtin():
    r = Registry.from_dict(REG)
    u = r.lookup("mcp__Somewhere__tool")
    assert not u.known and u.sends_external and u.label == Label("medium", True, True)
    w = r.lookup("WebFetch")
    assert w.known and w.open_world


def test_registry_rejects_typos():
    with pytest.raises(ValueError):
        Registry.from_dict({"servers": {"x": {"procesor": "y"}}})


# --- helpers ----------------------------------------------------------------

def test_map_strings_preserves_shape():
    obj = {"content": [{"type": "text", "text": "abc"}], "n": 1}
    assert map_strings(obj, str.upper) == {"content": [{"type": "TEXT", "text": "ABC"}], "n": 1}


def test_canonical_json():
    assert canonical_json({"b": 1, "a": [True, None, "é"]}) == '{"a":[true,null,"é"],"b":1}'.encode()
    with pytest.raises(TypeError):
        canonical_json({"x": 0.5})
