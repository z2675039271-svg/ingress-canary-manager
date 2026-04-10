# Ingress Canary Manager

![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)
![Kubernetes 1.24+](https://img.shields.io/badge/k8s-1.24+-326ce5.svg)

**Ingress Canary Manager** is a lightweight, GitOps-ready canary release management system built on Kubernetes Ingress annotations. Precisely control traffic weight splitting, header/cookie-based routing, and integrate with **Flagger** and **Argo Rollouts** as backends.

## Features

- **Precise Weight Control** -- Split traffic at 1% granularity via Ingress annotations
- **Header & Cookie Routing** -- Canary specific user segments via request headers or cookies
- **Flagger Integration** -- Native Flagger CRD: create, pause, promote, rollback canary releases
- **Argo Rollouts Integration** -- Full Argo Rollouts lifecycle control via CLI
- **Traffic Mirroring** -- Shadow testing: mirror live traffic to canary without affecting users
- **Web Dashboard** -- Optional Streamlit UI for visual canary management
- **GitOps Ready** -- Argo CD / Flux compatible; manage canary config via YAML in your git repo
- **Multi-Controller** -- Works with NGINX Ingress / Ambassador / Kong

## Architecture

```
CLI / Dashboard --> ICM Controller --> K8s API Server
                                        |
                      +-----------------+-----------------+
                      |                                 |
                Flagger CRD                    Argo Rollouts
                                        |
                      +-----------------+-----------------+
                      |                                 |
                    Stable (100-N)%             Canary (N)%
                         K8s Ingress-NGINX / Ambassador
```

## Quick Start

```bash
pip install -r requirements.txt
kubectl apply -f manifests/
cp config.example.yaml config.yaml

# Create a canary release
icm release create myapp \
  --stable-image nginx:1.25 \
  --canary-image nginx:1.26 \
  --weight 10

# Promote by 10%
icm release promote myapp --step 10

# Rollback to 0%
icm release rollback myapp

# Check status
icm release status myapp

# Dashboard
icm dashboard --port 8501
```

## CLI Reference

| Command | Description |
|---------|-------------|
| icm release create | Create a new canary release |
| icm release promote | Increase canary weight |
| icm release rollback | Revert canary to 0% |
| icm release status | Show current weight and health |
| icm release render | Render canary Ingress YAML (GitOps) |
| icm release delete | Delete a canary release |
| icm traffic split | Split traffic by header/cookie |
| icm traffic mirror | Enable/disable traffic mirroring |
| icm analysis run | Trigger manual canary analysis |
| icm dashboard | Start the web management UI |

## Traffic Control Modes

### Weight-Based (default)
Traffic split via Ingress annotations:

    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "20"

### Header-Based
Route users with specific header to canary:

    icm traffic split myapp --header "X-Canary:always" --weight 10

### Cookie-Based
Route users with specific cookie to canary:

    icm traffic split myapp --cookie "canary=user1" --weight 20

### Traffic Mirroring (Shadow Testing)
Mirror live traffic to canary without affecting real users:

    icm traffic mirror myapp --enable --mirror-percent 10

## Configuration

```yaml
# config.yaml
cluster:
  context: "prod-cluster"
  namespace: "default"

ingress:
  controller: "nginx"

canary:
  default_weight_step: 10
  auto_promote: false
  analysis_threshold: 3
  rollback_on_failure: true

flagger:
  enabled: true
  prometheus_url: "http://prometheus:9090"

dashboard:
  host: "0.0.0.0"
  port: 8501
```

## Requirements

- Python 3.10+
- kubernetes>=28.0.0, pyyaml>=6.0, click>=8.1.0, rich>=13.0.0
- streamlit>=1.28.0 (optional, for dashboard)
- kubectl configured with cluster access
