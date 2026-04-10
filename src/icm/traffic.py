"""Traffic controller -- header/cookie routing and mirroring."""
import logging
from typing import Dict, Any, Optional
from icm.kubernetes_client import K8sClient

logger = logging.getLogger("icm.traffic")


class TrafficController:
    """Control traffic splitting rules (header, cookie, mirroring)."""

    def __init__(self, cfg: Dict[str, Any], namespace: str):
        self.cfg = cfg
        self.namespace = namespace
        self.k8s = K8sClient.get_instance(cfg)
        self.controller = cfg.get("ingress", {}).get("controller", "nginx")

    def set_split(self, name: str, weight: int,
                  header: Optional[str] = None,
                  cookie: Optional[str] = None,
                  mirroring: bool = False,
                  mirror_percent: int = 10) -> None:
        """Set canary traffic split with optional header/cookie rules."""
        weight = max(0, min(100, weight))
        header_name, header_value = self._parse_kv(header)
        cookie_name, _ = self._parse_kv(cookie)
        annotations = self._build_annotations(weight, header_name, header_value, cookie_name, mirroring)
        patch = {"metadata": {"annotations": annotations}}
        self.k8s.create_or_update_ingress(f"{name}-canary", patch)
        self.k8s.patch_deployment(f"{name}-canary", {"spec": {"replicas": 1 if weight > 0 else 0}})
        logger.info(f"Traffic split for {name}: weight={weight}%, header={header_name}, cookie={cookie_name}")

    def set_mirroring(self, name: str, enable: bool = True,
                      mirror_percent: int = 10) -> None:
        """Enable or disable traffic mirroring to canary (shadow testing)."""
        if enable:
            annotations = {
                "nginx.ingress.kubernetes.io/canary": "true",
                "nginx.ingress.kubernetes.io/canary-weight": str(mirror_percent),
                "nginx.ingress.kubernetes.io/canary-mirror-request-body": "true",
            }
        else:
            annotations = {
                "nginx.ingress.kubernetes.io/canary": "true",
                "nginx.ingress.kubernetes.io/canary-weight": "0",
            }
        self.k8s.create_or_update_ingress(f"{name}-canary", {"metadata": {"annotations": annotations}})
        logger.info(f"Mirroring {('enabled' if enable else 'disabled')} for {name}")

    def _build_annotations(self, weight: int,
                           header_name: Optional[str] = None,
                           header_value: Optional[str] = None,
                           cookie_name: Optional[str] = None,
                           mirroring: bool = False) -> Dict[str, str]:
        if self.controller == "nginx":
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
            if mirroring:
                ann["nginx.ingress.kubernetes.io/canary-mirror-request-body"] = "true"
            return ann
        elif self.controller == "ambassador":
            return {"kubernetes.io/ingress.class": "ambassador", "getambassador.io/canary": "true", "getambassador.io/weight": str(weight)}
        elif self.controller == "kong":
            return {"kubernetes.io/ingress.class": "kong", "konghq.com/canary": "true", "konghq.com/canary-weight": str(weight)}
        return {"kubernetes.io/ingress.class": self.controller}

    def _parse_kv(self, kv: Optional[str]) -> tuple:
        """Parse 'Key:Value' string into (key, value) tuple."""
        if not kv:
            return None, None
        if ":" in kv:
            parts = kv.split(":", 1)
            return parts[0].strip(), parts[1].strip()
        return kv, ""
