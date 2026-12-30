# All URLs in one place

## Tools running in your cluster (reachable after the step that installs them)
They work **inside the Ubuntu VM** (Firefox) because of the ingress controller (guide Part 5) and the `/etc/hosts` line (step 5.3). The names are local: they only exist on machines whose hosts file contains them.

| Tool | URL | Login | Installed in | Ingress file |
|---|---|---|---|---|
| Application AI Analyzer Portal | http://portal.cdac.local (also http://localhost:8081) | user/password you put in `ai-analyzer-auth` | Part 7 | `k8s/50-apps/ingress.yaml` |
| hello-app | http://hello.cdac.local | none | Part 7 | `k8s/50-apps/ingress.yaml` |
| Prometheus | http://prometheus.cdac.local | none | Part 8 | `k8s/10-monitoring/07-ingress.yaml` |
| Alertmanager | http://alertmanager.cdac.local | none | Part 8 | `k8s/10-monitoring/07-ingress.yaml` |
| Grafana | http://grafana.cdac.local | user/password you put in `grafana-admin` | Part 8 | `k8s/10-monitoring/07-ingress.yaml` |
| Kibana | http://kibana.cdac.local | `elastic` / `kubectl -n logging get secret logging-es-es-elastic-user -o go-template='{{.data.elastic \| base64decode}}'` | Part 9 | `k8s/20-logging/04-ingress.yaml` |
| SonarQube | http://sonarqube.cdac.local | `admin` / the password you set at first login | Part 11 | `k8s/30-sonarqube/03-ingress.yaml` |
| Jenkins | http://jenkins.cdac.local | the admin user you create at first login | Part 12 | `k8s/40-jenkins/03-ingress.yaml` |

Check the live list any time: `kubectl get ingress -A`

## Tools on the internet (online accounts)
| Service | URL |
|---|---|
| GitHub (code, pull requests, branch `master`) | https://github.com/YOUR_GITHUB_USER/ai-analyzer-sre-platform |
| Docker Hub (published images) | https://hub.docker.com/u/YOUR_DOCKERHUB_USER |
| PagerDuty (incidents, phone, e-mail) | https://YOUR-ACCOUNT.pagerduty.com |

## Names used *inside* the cluster (pods use these, you do not type them in a browser)
| Purpose | Address |
|---|---|
| Prometheus | `http://prometheus.monitoring.svc.cluster.local:9090` |
| Alertmanager | `http://alertmanager.monitoring.svc.cluster.local:9093` |
| SonarQube (used by the Jenkins pipeline) | `http://sonarqube.cicd.svc.cluster.local:9000` |
| Jenkins (used by the build pods) | `http://jenkins.cicd.svc.cluster.local:8080` |
| **Round-robin DNS across the two hello pods** | `hello-app-headless.sre-demo.svc.cluster.local` (port 8080) |

## Are these "real" URLs?
They are real, stable, permanent URLs **for your local cluster**: they survive pod restarts and need no `port-forward`. They are *not* public internet addresses.
A public URL such as `jenkins.yourcompany.com` would need a cloud load balancer, a public DNS record and a TLS certificate; that is what a cloud cluster (GKE/EKS) adds, and the same `Ingress` files would work there with another host name.
For a quick public test of one tool you could use a tunnel tool, but that is outside this training.

## If a URL does not open
1. `getent hosts jenkins.cdac.local` must print `127.0.0.1` (else redo step 5.3).
2. `kubectl -n ingress-nginx get pods` -> controller Running.
3. `kubectl get ingress -A` -> your tool has a row.
4. `kubectl get pods -A` -> the tool's pod is Running 1/1 (a 503 page means "not ready yet").
5. Fallback: `kubectl -n <namespace> port-forward svc/<service> <local-port>:<port>` (e.g. `kubectl -n cicd port-forward svc/jenkins 8080:8080` -> http://localhost:8080).
