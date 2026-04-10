"""Release manager -- orchestrate canary releases lifecycle."""
import logging
from typing import Dict, Any, List, Optional
from icm.kubernetes_client import K8sClient
from icm.ingress_builder import IngressBuilder

logger = logging.getLogger("icm.release")


class ReleaseManager:
    """Manage canary release lifecycle."""

    def __init__(self, cfg: Dict[str, Any], namespace: str):
        self.cfg = cfg
        self.namespace = namespace
        self.k8s = K8sClient.get_instance(cfg)
        self.builder = IngressBuilder(cfg.get("ingress", {}).get("controller", "nginx"))

    def create_release(self, name: str, stable_image: str, canary_image: str,
                      initial_weight: int = 0, strategy: str = "canary") -> Dict:
        """Create a new canary release with all required K8s resources."""
        host = f"{name}.example.com"
        stable_deploy = self._build_deployment(name, f"{name}-stable", stable_image)
        self.k8s.create_deployment(stable_deploy)
        canary_replicas = 1 if initial_weight > 0 else 0
        canary_deploy = self._build_deployment(name, f"{name}-canary", canary_image, replicas=canary_replicas)
        self.k8s.create_deployment(canary_deploy)
        self.k8s.create_service(self._build_service(f"{name}-stable", name))
        self.k8s.create_service(self._build_service(f"{name}-canary", name))
        canary_ingress = self.builder.build_canary_ingress(
            name=name, namespace=self.namespace, host=host,
            service_name=f"{name}-canary", service_port=80, weight=initial_weight)
        self.k8s.create_or_update_ingress(f"{name}-canary", canary_ingress)
        logger.info(f"Canary release {name} created: {initial_weight}% canary")
        return {"name": name, "namespace": self.namespace, "strategy": strategy}

    def set_weight(self, name: str, weight: int) -> None:
        """Set canary traffic weight (0-100)."""
        weight = max(0, min(100, weight))
        patch = {"metadata": {"annotations": {
            "nginx.ingress.kubernetes.io/canary-weight": str(weight)
        }}}
        self.k8s.create_or_update_ingress(f"{name}-canary", patch)
        self.k8s.patch_deployment(f"{name}-canary", {"spec": {"replicas": 1 if weight > 0 else 0}})
        logger.info(f"Canary release {name}: weight set to {weight}%")

    def get_weight(self, name: str) -> int:
        """Get current canary weight from Ingress annotation."""
        ingress = self.k8s.get_ingress(f"{name}-canary")
        if ingress:
            ann = ingress.get("metadata", {}).get("annotations", {})
            return int(ann.get("nginx.ingress.kubernetes.io/canary-weight", 0))
        return 0

    def list_releases(self) -> List[Dict]:
        """List all canary releases in namespace."""
        ingresses = self.k8s.networking_v1.list_namespaced_ingress(self.namespace)
        releases = []
        for ing in ingresses.items:
            nm = ing.metadata.name
            if nm.endswith("-canary"):
                releases.append({"name": nm.replace("-canary", ""), "namespace": self.namespace})
        return releases

    def get_release_info(self, name: str) -> Dict[str, Any]:
        """Get detailed info about a canary release."""
        stable = self.k8s.get_deployment(f"{name}-stable")
        canary = self.k8s.get_deployment(f"{name}-canary")
        ing = self.k8s.get_ingress(f"{name}-canary")
        weight = 0
        header_rule = ""
        cookie_rule = ""
        if ing:
            ann = ing.get("metadata", {}).get("annotations", {})
            weight = int(ann.get("nginx.ingress.kubernetes.io/canary-weight", 0))
            header_rule = ann.get("nginx.ingress.kubernetes.io/canary-by-header", "")
            cookie_rule = ann.get("nginx.ingress.kubernetes.io/canary-by-cookie", "")
        get_img = lambda d: (d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [{}])[0].get("image") if d else "")
        return {
            "name": name, "namespace": self.namespace, "weight": weight,
            "stable_replicas": (stable.get("spec", {}).get("replicas", 0) if stable else 0),
            "canary_replicas": (canary.get("spec", {}).get("replicas", 0) if canary else 0),
            "stable_image": get_img(stable),
            "canary_image": get_img(canary),
            "traffic_rules": {"header": header_rule, "cookie": cookie_rule},
        }

    def delete_release(self, name: str) -> None:
        """Delete all resources for a canary release."""
        self.k8s.delete_deployment(f"{name}-stable")
        self.k8s.delete_deployment(f"{name}-canary")
        self.k8s.delete_service(f"{name}-stable")
        self.k8s.delete_service(f"{name}-canary")
        self.k8s.delete_ingress(f"{name}-canary")
        logger.info(f"Canary release {name} deleted")

    def render_ingress(self, name: str, weight: int) -> str:
        """Render canary Ingress YAML for GitOps mode."""
        host = f"{name}.example.com"
        return self.builder.render_canary_ingress_yaml(
            name=name, namespace=self.namespace, host=host,
            service_name=f"{name}-canary", service_port=80, weight=weight)

    def _build_deployment(self, app: str, name: str, image: str,
                         replicas: int = 1, port: int = 80) -> Dict:
        return {
            "apiVersion": "apps/v1", "kind": "Deployment",
            "metadata": {"name": name, "namespace": self.namespace, "labels": {"app": app}},
            "spec": {
                "replicas": replicas,
                "selector": {"matchLabels": {"app": name}},
                "template": {
                    "metadata": {"labels": {"app": name}},
                    "spec": {
                        "containers": [{
                            "name": "app", "image": image,
                            "ports": [{"containerPort": port}],
                            "resources": {
                                "limits": {"cpu": "500m", "memory": "256Mi"},
                                "requests": {"cpu": "100m", "memory": "64Mi"},
                            },
                            "livenessProbe": {"httpGet": {"path": "/healthz", "port": port}, "initialDelaySeconds": 10},
                            "readinessProbe": {"httpGet": {"path": "/ready", "port": port}, "initialDelaySeconds": 5},
                        }]
                    }
                }
            }
        }

    def _build_service(self, name: str, app: str, port: int = 80) -> Dict:
        return {
            "apiVersion": "v1", "kind": "Service",
            "metadata": {"name": name, "namespace": self.namespace, "labels": {"app": app}},
            "spec": {
                "selector": {"app": name},
                "ports": [{"port": port, "targetPort": port}],
            }
        }
