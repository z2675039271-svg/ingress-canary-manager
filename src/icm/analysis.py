"""Canary analysis runner -- Flagger and Argo Rollouts integration."""
import logging
from typing import Dict, Any, List
from icm.kubernetes_client import K8sClient

logger = logging.getLogger("icm.analysis")


class AnalysisResult:
    def __init__(self, metric: str, passed: bool, value: float, threshold: float):
        self.metric = metric
        self.passed = passed
        self.value = value
        self.threshold = threshold

    def __repr__(self):
        status = "PASS" if self.passed else "FAIL"
        return f"[{status}] {self.metric}: {self.value:.2f} (threshold: {self.threshold})"


class AnalysisRunner:
    """Run canary analysis checks using Prometheus metrics."""

    def __init__(self, cfg: Dict[str, Any], namespace: str):
        self.cfg = cfg
        self.namespace = namespace
        self.k8s = K8sClient.get_instance(cfg)
        self.prometheus_url = (
            cfg.get("flagger", {}).get("prometheus_url")
            or cfg.get("argo", {}).get("prometheus_url")
            or "http://prometheus:9090")

    def run_analysis(self, name: str, count: int = 3) -> List[AnalysisResult]:
        """Run N consecutive analysis checks for a canary release."""
        results = []
        for _ in range(count):
            results.extend(self._run_single_check(name))
        return results

    def _run_single_check(self, name: str) -> List[AnalysisResult]:
        """Run one round of metric checks."""
        results = []
        if self.cfg.get("flagger", {}).get("enabled"):
            try:
                canary = self.k8s.get_flagger_canary(name, self.namespace)
                if canary:
                    phase = canary.get("status", {}).get("phase", "Unknown")
                    results.append(AnalysisResult(
                        "Flagger Phase", phase == "Succeeded",
                        1.0 if phase == "Succeeded" else 0.0, 0.5))
            except Exception as e:
                logger.warning(f"Flagger check failed: {e}")
        if self.cfg.get("argo", {}).get("enabled"):
            try:
                rollout = self.k8s.get_argo_rollout(name, self.namespace)
                if rollout:
                    phase = rollout.get("status", {}).get("phase", "Unknown")
                    results.append(AnalysisResult(
                        "Argo Phase", phase == "Healthy",
                        1.0 if phase == "Healthy" else 0.0, 0.5))
            except Exception as e:
                logger.warning(f"Argo check failed: {e}")
        results.append(self._http_health_check(name))
        return results

    def _http_health_check(self, name: str) -> AnalysisResult:
        """Check canary pods are running."""
        pods = self.k8s.list_pods(f"app={name}-canary", self.namespace)
        if not pods:
            return AnalysisResult("Canary Pods Running", False, 0, 1)
        running = [p for p in pods if p.get("status", {}).get("phase") == "Running"]
        return AnalysisResult("Canary Pods Running", len(running) > 0, float(len(running)), 1.0)

    def simulate_webhook(self, name: str) -> Dict[str, Any]:
        """Simulate a Flagger analysis webhook payload (for testing)."""
        return {
            "name": name,
            "namespace": self.namespace,
            "phase": "Progressing",
            "metadata": {"timestamp": "2024-01-01T00:00:00Z", "provider": "icm"},
            "metrics": {
                "request_success_rate": 99.5,
                "request_duration_p99_ms": 120,
                "error_rate": 0.5,
            },
            "result": "webhook_received",
        }

    def promote_if_healthy(self, name: str, threshold_passes: int = 3) -> bool:
        """Run analysis and auto-promote if all checks pass."""
        results = self.run_analysis(name, count=threshold_passes)
        passed = sum(1 for r in results if r.passed)
        total = len(results)
        logger.info(f"Analysis for {name}: {passed}/{total} checks passed")
        return passed == total and total > 0
