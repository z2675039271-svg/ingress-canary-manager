"""Tests for TrafficController parsing."""
from icm.traffic import TrafficController


def test_parse_kv_with_colon():
    tc = TrafficController.__new__(TrafficController)
    k, v = tc._parse_kv("X-Canary:always")
    assert k == "X-Canary"
    assert v == "always"

def test_parse_kv_none():
    tc = TrafficController.__new__(TrafficController)
    k, v = tc._parse_kv(None)
    assert k is None
    assert v is None

def test_parse_kv_no_colon():
    tc = TrafficController.__new__(TrafficController)
    k, v = tc._parse_kv("X-Debug")
    assert k == "X-Debug"
    assert v == ""
