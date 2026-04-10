"""Tests for AnalysisRunner."""
from icm.analysis import AnalysisResult


def test_analysis_result_pass():
    r = AnalysisResult("success_rate", True, 99.5, 95.0)
    assert r.passed is True
    assert "PASS" in repr(r)

def test_analysis_result_fail():
    r = AnalysisResult("error_rate", False, 5.0, 1.0)
    assert r.passed is False
    assert "FAIL" in repr(r)
