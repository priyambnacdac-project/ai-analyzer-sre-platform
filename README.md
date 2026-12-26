# AI Analyzer SRE Platform - local Kubernetes training project (learning edition: everything by hand)

Everything runs inside **one Ubuntu 22.04 virtual machine (VMware)** (no cloud account, no Terraform, no Helm, no Helmsman, no bash scripts):
a local Kubernetes cluster (**Kind**), two **hello** pods and the **Application AI Analyzer Portal** (login, data on a PVC) in one namespace.
Every tool is a plain YAML file in `k8s/` that **you apply by hand with `kubectl`**. Images are **built, scanned, pushed and pulled by you with `docker`**, then the **Jenkins pipeline you create in the web UI** does it automatically
and deploys with `kubectl apply` on every push to the **master** branch of **GitHub**. Credentials are base64 Secrets you write yourself; every connection between tools you make by hand. Images are scanned by **Trivy**, code by **SonarQube**.
Monitoring: **Prometheus + Alertmanager + Grafana**. Logs: **Elasticsearch + Kibana (+ Filebeat)**. Paging: **PagerDuty** (phone call + Gmail).

**Start here -> [docs/STEP-BY-STEP.md](docs/STEP-BY-STEP.md)** (Part 0 creates the VMware VM, then every command is typed by you; 23 mock-up figures show where to click: [docs/screens/index.html](docs/screens/index.html))
VM size: **12 GB RAM, 4 CPUs, 80 GB disk**, Ubuntu 22.04 Desktop.
Other guides: [All URLs](docs/URLS.md) - [Architecture summary](docs/ARCHITECTURE.md) - [Git workflow](docs/GIT-WORKFLOW.md) - [Grafana dashboards](docs/GRAFANA-DASHBOARDS.md) - [PagerDuty](docs/PAGERDUTY.md)

## Which tool lives where?

### A) Install inside the Ubuntu 22.04 VM (once; exact commands in docs/STEP-BY-STEP.md Part 1)
| Tool | Why | Where to get it |
|---|---|---|
| **Git** | version control, push/pull with GitHub | `sudo apt-get install git` |
| **Docker Engine** | builds images; runs the Kind cluster | Docker's apt repository |
| **kind** | local Kubernetes cluster inside Docker | single binary download |
| **kubectl** | the only command you use to install and operate everything in Kubernetes | single binary download |
| **VS Code** (or nano) | write code and YAML | `sudo snap install code --classic` |
| Firefox (preinstalled in Ubuntu Desktop) | every tool has a web UI | - |
| open-vm-tools | copy/paste and screen resize between your computer and the VM | `sudo apt-get install open-vm-tools-desktop` |
| *(optional)* Python 3 | run unit tests locally | preinstalled |
| *(optional)* Trivy | scan images locally | no install: runs as a container (Appendix A of the guide) |

### B) Online accounts (free) - nothing to install
| Service | Why |
|---|---|
| **GitHub** | stores the project; branch `master` is what Jenkins deploys |
| **Docker Hub** | stores the published images (`<you>/hello-app`, `<you>/ai-analyzer-portal`) |
| **PagerDuty** (+ your **Gmail**) | SaaS that sends the e-mail and phone call. It cannot be installed in Kubernetes; you configure it in its web UI (`docs/PAGERDUTY.md`) |

### C) Runs inside Kubernetes (you install it with `kubectl apply -f k8s/...`)
| Namespace | Pods | Web UI (real URL through the ingress; all URLs in `docs/URLS.md`) |
|---|---|---|
| `ingress-nginx` | the ingress controller = the front door that gives every tool its URL | - |
| `sre-demo` | **hello-app x2** (round-robin DNS) + **Application AI Analyzer Portal** x1 | http://portal.sre.local , http://hello.sre.local |
| `monitoring` | Prometheus, Alertmanager, Grafana (empty at start), kube-state-metrics | http://grafana.sre.local , http://prometheus.sre.local , http://alertmanager.sre.local |
| `logging` | ECK operator (in `elastic-system`), Elasticsearch, Kibana, Filebeat (collects logs of the 3 pods) | http://kibana.sre.local |
| `cicd` | Jenkins (+ temporary build pods with Docker-in-Docker, Trivy, SonarScanner), SonarQube + PostgreSQL | http://jenkins.sre.local , http://sonarqube.sre.local |

## How the tools are connected - and who connects them
| From -> To | How you connect it (by hand) | Guide |
|---|---|---|
| You -> GitHub | `git push` of a feature branch, merge into `master` (token = Figure 2) | Parts 3, 14 |
| Laptop -> Docker Hub | `docker login` with an access token (Figure 6), `docker push` / `docker pull` | Part 4 |
| Kubernetes -> Docker Hub | the pods pull `docker.io/<you>/...:<tag>` (public repositories) | Part 7 |
| Prometheus -> pods | discovers pods by label and scrapes `/metrics`; you edit/read `k8s/10-monitoring/02-prometheus-config.yaml` | Part 8 |
| Prometheus -> Alertmanager -> PagerDuty | rules in `03-prometheus-rules.yaml`; PagerDuty key in a base64 Secret you write; service/phone in the PagerDuty UI (Figures 7, 8) | Parts 6, 8, 15 |
| Grafana -> Prometheus | **you** add the data source in the UI (Figure 18) and import the dashboards (Figure 19) | Part 8 |
| Filebeat -> Elasticsearch -> Kibana | automatic through the ECK operator; **you** create the Kibana data view (Figure 21) | Part 9 |
| Portal -> Prometheus | env `PROMETHEUS_URL` in `k8s/50-apps/ai-analyzer-portal.yaml`; discovers the hello pods via the round-robin DNS name | Part 10 |
| SonarQube <- Jenkins | **you** create the project (Figure 10) and the token (Figure 9) | Part 11 |
| Jenkins -> Kubernetes | **you** install the Kubernetes plugin (Figure 12) and add the cloud (Figure 14); ServiceAccount rights in `k8s/40-jenkins/01-rbac.yaml` | Part 12 |
| Jenkins -> SonarQube / Docker Hub | **you** add the credentials `sonar-token` and `dockerhub` (Figure 13) | Part 12 |
| Jenkins -> GitHub | **you** create the pipeline job on branch `*/master` with *Poll SCM* (Figures 15, 17) | Part 13 |
| Jenkins -> Trivy / Docker / kubectl | stages of the `Jenkinsfile` (learn them with the 4 pipelines in `jenkins/`) | Part 13 |
| Clients -> hello pods | `hello-app-headless.sre-demo.svc.cluster.local` (headless Service) = DNS round-robin across exactly the 2 hello pods | Part 7 |

## Repository hierarchy (this is what you push to GitHub)
```
ai-analyzer-sre-platform/
├── README.md
├── Jenkinsfile                          # the FINAL pipeline (job "Pipeline script from SCM"): tests, Sonar, build, Trivy, push, kubectl deploy
├── sonar-project.properties             # SonarQube scan settings
├── .trivyignore                         # reviewed CVE exceptions for the Trivy gate
├── .gitignore                           # blocks filled-in secrets from being committed
├── config/
│   └── pipeline.env                     # you edit: DOCKERHUB_USER (and SONAR_ENFORCE_GATE)
├── docs/
│   ├── STEP-BY-STEP.md                  # the guide, every command typed by hand
│   ├── COMMANDS-BY-TOOL.md              # all commands grouped per tool
│   ├── URLS.md                          # every tool URL (cluster + internet) and what to do if one does not open
│   ├── ARCHITECTURE.md  GIT-WORKFLOW.md  GRAFANA-DASHBOARDS.md  PAGERDUTY.md
│   └── screens/                         # 23 mock-up figures (PNG + SVG), index.html, README.md
├── jenkins/                             # LEARNING pipelines to paste into the Jenkins UI, step by step
│   ├── 01-test-agent.Jenkinsfile        #   does Jenkins start a pod in Kubernetes?
│   ├── 02-git-and-tests.Jenkinsfile     #   + checkout master from GitHub, unit tests
│   ├── 03-sonarqube.Jenkinsfile         #   + SonarQube analysis
│   ├── 04-docker-trivy-push.Jenkinsfile #   + docker build, Trivy gate, push to Docker Hub
│   └── README.md
├── grafana/dashboards/                  # JSON files you import in the Grafana UI
│   ├── hello-app-sli.json
│   └── pods-overview.json
├── kind/
│   └── kind-config.yaml                 # local cluster (1 control-plane + 2 workers, port 8081)
├── k8s/                                 # every Kubernetes object, applied with kubectl
│   ├── 00-namespaces.yaml
│   ├── secrets-templates/               # base64 Secret templates (copy OUT of the repo, fill in, apply)
│   │   ├── 01-ai-analyzer-auth.yaml.template
│   │   ├── 02-grafana-admin.yaml.template
│   │   ├── 03-pagerduty-routing-key.yaml.template
│   │   └── 04-sonarqube-db.yaml.template
│   ├── 10-monitoring/                   # kube-state-metrics, Prometheus (config, rules), Alertmanager, Grafana + 07-ingress.yaml (URLs)
│   ├── 20-logging/                      # Elasticsearch, Kibana, Filebeat + 04-ingress.yaml (needs the ECK operator, see guide)
│   ├── 30-sonarqube/                    # PostgreSQL + SonarQube + 03-ingress.yaml
│   ├── 40-jenkins/                      # RBAC + plain Jenkins server + 03-ingress.yaml
│   └── 50-apps/                         # hello-app (2 pods + headless Service), ai-analyzer-portal (PVC), ingress.yaml
└── apps/                                # application source code + Dockerfiles you build by hand
    ├── hello-app/
    └── ai-analyzer-portal/
```

## Order of work (details: docs/STEP-BY-STEP.md)
| Part | What | Main commands / UI |
|---|---|---|
| 0-1 | Ubuntu VM in VMware, install and verify the tools | apt, docker, kubectl, kind |
| 2-3 | GitHub, Docker Hub, PagerDuty accounts; push the project to `master` | web UIs, `git` |
| 4 | Build, scan, push, pull the images by hand | `docker build / run / push / pull`, Trivy container |
| 5-7 | Cluster + ingress controller (URLs), base64 secrets, deploy the apps by hand | `kind`, `kubectl apply`, `/etc/hosts`, `base64` |
| 8-10 | Monitoring, logging, portal; connect Grafana and Kibana by hand | `kubectl apply`, Grafana/Kibana UI |
| 11-13 | SonarQube, Jenkins, the pipeline built step by step | Sonar/Jenkins UI, `jenkins/*.Jenkinsfile` |
| 14-15 | Feature branch -> master -> automatic deploy; alert -> PagerDuty | `git`, Jenkins, PagerDuty |
| 16 | Pause / delete | `kind delete cluster --name sre-local` |
