"""Build Kubernetes Ingress resources for canary traffic splitting."""
from typing import Dict, Any, Optional
import yaml


class IngressBuilder:
    """Build canary Ingress resources for nginx, ambassador, and kong."""

    def __init__(self, controller: str = "nginx"):
        self.controller = controller.lower()

    def build_stable_ingress(self, name: str, namespace: str, host: str,
                             service_name: str, service_port: int,
                             labels: Optional[Dict] = None) -> Dict[str, Any]:
        """Build the stable (main) Ingress."""
        return {
            "apiVersion": "networking.k8s.io/v1",
            "kind": "Ingress",
            "metadata": {
                "name": name,
                "namespace": namespace,
                "labels": labels or {"app": name, "role": "stable"},
                "annotations": {"kubernetes.io/ingress.class": self.controller},
            },
            "spec": {
                "rules": [{
                    "host": host,
                    "http": {
                        "paths": [{
                            "path": "/",
                            "pathType": "Prefix",
                            "backend": {
                                "service": {
                                    "name": service_name,
                                    "port": {"number": service_port},
                                }
                            }
                        }]
                    }
                }]
            }
        }

    def build_canary_ingress(self, name: str, namespace: str, host: str,
                             service_name: str, service_port: int,
                             weight: int = 0,
                             header_name: Optional[str] = None,
                             header_value: Optional[str] = None,
                             cookie_name: Optional[str] = None,
                             labels: Optional[Dict] = None) -> Dict[str, Any]:
        """Build the canary Ingress with traffic annotations."""
        annotations = self._build_annotations(weight, header_name, header_value, cookie_name)
        return {
            "apiVersion": "networking.k8s.io/v1",
            "kind": "Ingress",
            "metadata": {
                "name": f"{name}-canary",
                "namespace": namespace,
                "labels": labels or {"app": name, "role": "canary"},
                "annotations": annotations,
            },
            "spec": {
                "rules": [{
                    "host": host,
                    "http": {
                        "paths": [{
                            "path": "/",
                            "pathType": "Prefix",
                            "backend": {
                                "service": {
                                    "name": service_name,
                                    "port": {"number": service_port},
                                }
                            }
                        }]
                    }
                }]
            }
        }

    def _build_annotations(self, weight: int,
                           header_name: Optional[str] = None,
                           header_value: Optional[str] = None,
                           cookie_name: Optional[str] = None) -> Dict[str, str]:
        if self.controller == "nginx":
            return self._nginx_annotations(weight, header_name, header_value, cookie_name)
        elif self.controller == "ambassador":
            return self._ambassador_annotations(weight)
        elif self.controller == "kong":
            return self._kong_annotations(weight)
        return {"kubernetes.io/ingress.class": self.controller}

    def _nginx_annotations(self, weight: int,
                           header_name: Optional[str] = None,
                           header_value: Optional[str] = None,
                           cookie_name: Optional[str] = None) -> Dict[str, str]:
        ann = {
            "kubernetes.io/ingress.class": "nginx",
            "nginx.ingress.kubernetes.io/canary": "true",
            "nginx.ingress.kubernetes.io/canary-weight": str(weight),
            "nginx.ingress.kubernetes.io/canary-weight-total": "100",
        }
        if header_name:
            ann["nginx.ingress.kubernetes.io/canary-by-header"] = header_name
            if header_value:
                ann["nginx.ingress.kubernetes.io/canary-by-header-value"] = header_value
        if cookie_name:
            ann["nginx.ingress.kubernetes.io/canary-by-cookie"] = cookie_name
        return ann

    def _ambassador_annotations(self, weight: int) -> Dict[str, str]:
        return {
            "kubernetes.io/ingress.class": "ambassador",
            "getambassador.io/canary": "true",
            "getambassador.io/weight": str(weight),
        }

    def _kong_annotations(self, weight: int) -> Dict[str, str]:
        return {
            "kubernetes.io/ingress.class": "kong",
            "konghq.com/canary": "true",
            "konghq.com/canary-weight": str(weight),
        }

    def render_canary_ingress_yaml(self, name: str, namespace: str,
                                   host: str, service_name: str,
                                   service_port: int, weight: int = 0,
                                   header_name: Optional[str] = None,
                                   header_value: Optional[str] = None,
                                   cookie_name: Optional[str] = None) -> str:
        """Render the full canary release YAML (stable + canary Ingress)."""
        stable = self.build_stable_ingress(name, namespace, host, service_name, service_port)
        canary = self.build_canary_ingress(
            name, namespace, host, service_name, service_port,
            weight=weight, header_name=header_name, header_value=header_value, cookie_name=cookie_name)
        docs = [stable, canary]
        return yaml.dump_all(docs, default_flow_style=False, allow_unicode=True, sort_keys=False)
