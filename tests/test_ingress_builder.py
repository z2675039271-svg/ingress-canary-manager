"""Tests for IngressBuilder."""
import pytest
from icm.ingress_builder import IngressBuilder


def test_build_canary_ingress_weight_only():
    builder = IngressBuilder("nginx")
    ing = builder.build_canary_ingress(
        name="myapp", namespace="default", host="myapp.example.com",
        service_name="myapp-canary", service_port=80, weight=25)
    ann = ing["metadata"]["annotations"]
    assert ann["nginx.ingress.kubernetes.io/canary"] == "true"
    assert ann["nginx.ingress.kubernetes.io/canary-weight"] == "25"

def test_build_canary_ingress_with_header():
    builder = IngressBuilder("nginx")
    ing = builder.build_canary_ingress(
        name="myapp", namespace="default", host="myapp.example.com",
        service_name="myapp-canary", service_port=80, weight=10,
        header_name="X-Canary", header_value="always")
    ann = ing["metadata"]["annotations"]
    assert ann["nginx.ingress.kubernetes.io/canary-by-header"] == "X-Canary"
    assert ann["nginx.ingress.kubernetes.io/canary-by-header-value"] == "always"

def test_build_canary_ingress_with_cookie():
    builder = IngressBuilder("nginx")
    ing = builder.build_canary_ingress(
        name="myapp", namespace="default", host="myapp.example.com",
        service_name="myapp-canary", service_port=80, weight=10,
        cookie_name="canary-dev")
    ann = ing["metadata"]["annotations"]
    assert ann["nginx.ingress.kubernetes.io/canary-by-cookie"] == "canary-dev"

def test_ambassador_controller():
    builder = IngressBuilder("ambassador")
    ing = builder.build_canary_ingress(
        name="myapp", namespace="default", host="myapp.example.com",
        service_name="myapp-canary", service_port=80, weight=30)
    ann = ing["metadata"]["annotations"]
    assert ann["getambassador.io/canary"] == "true"
    assert ann["getambassador.io/weight"] == "30"

def test_kong_controller():
    builder = IngressBuilder("kong")
    ing = builder.build_canary_ingress(
        name="myapp", namespace="default", host="myapp.example.com",
        service_name="myapp-canary", service_port=80, weight=15)
    ann = ing["metadata"]["annotations"]
    assert ann["konghq.com/canary"] == "true"
    assert ann["konghq.com/canary-weight"] == "15"
