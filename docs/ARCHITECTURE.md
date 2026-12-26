# Workflow and architecture summary

## In one paragraph
You write code on your laptop on a **feature branch** and push it to **GitHub**. After you merge it into **master**, **Jenkins** (running in a local Kind Kubernetes cluster) notices the change within a minute,
runs the unit tests, lets **SonarQube** scan the code, builds both images with **Docker**, lets **Trivy** scan them (a fixable HIGH/CRITICAL finding stops everything), publishes the passed images to **Docker Hub**
and deploys them with plain **`kubectl apply`** into namespace `sre-demo`: **two hello pods** (reachable through a round-robin DNS name) and the **Application AI Analyzer Portal** (login, data on a PVC).
**Prometheus** scrapes all pods; **Grafana** shows dashboards; alert rules go to **Alertmanager**, which pages you through **PagerDuty** (phone call + Gmail).
**Filebeat** ships the pod logs to **Elasticsearch**, and you read them in **Kibana**. The portal reads Prometheus and calculates SLI, SLO, SLA and error budget of the two hello pods.
All platform tools (monitoring, logging, SonarQube, Jenkins) are plain YAML files in `k8s/` that you apply yourself with `kubectl`; the connections between the tools (Jenkins credentials and cloud, Grafana data source, SonarQube token, PagerDuty key) you make by hand.

## The seven steps
1. **Code** - feature branch on your laptop (`git switch -c feature/...`), optional local `docker build` + Trivy (Appendix A).
2. **Merge** - pull request into `master` on GitHub (or local merge + push).
3. **Trigger** - Jenkins job `ai-analyzer-platform` polls `master` every minute.
4. **Quality and security gates** - unit tests -> SonarQube analysis -> manifest validation -> Docker build -> Trivy scan. Any failure stops the pipeline; nothing is published.
5. **Publish and deploy** - push to Docker Hub (tag `<build>-<commit>` and `latest`) -> `kubectl apply -f k8s/50-apps/` -> pods pull the new image.
6. **Observe** - metrics (Prometheus/Grafana), logs (Filebeat/Elasticsearch/Kibana), SLI/SLO/SLA reports (portal).
7. **Alert** - rule fires -> Alertmanager (namespace `sre-demo`) -> PagerDuty -> your phone and Gmail.

## Diagram (renders on GitHub)
```mermaid
flowchart TB
  DEV["Laptop: code, Git, Docker, kubectl"] -->|push feature branch| GH["GitHub (merge into master)"]
  GH -->|Jenkins polls master| JK
  subgraph K["Kind cluster on your laptop"]
    subgraph CICD["Namespace cicd"]
      JK["Jenkins"] --> BP["Build pod: Docker + Trivy gate"]
      BP --> SQ["SonarQube"]
    end
    subgraph APP["Namespace sre-demo"]
      H1["Hello pod 1"]
      H2["Hello pod 2"]
      AI["AI Analyzer Portal (login, PVC)"]
    end
    subgraph MON["Namespace monitoring"]
      PR["Prometheus"] --> GF["Grafana"]
      PR --> AM["Alertmanager"]
    end
    subgraph LOG["Namespace logging"]
      FB["Filebeat"] --> ES["Elasticsearch"] --> KB["Kibana"]
    end
    JK -->|kubectl apply| APP
    APP -->|metrics| PR
    APP -->|logs| FB
    AI -.->|reads SLI data| PR
  end
  BP -->|push scanned images| DH["Docker Hub"]
  DH -.->|pods pull images| APP
  AM -->|alerts| PD["PagerDuty: phone call + Gmail"]
```
Clients reach the hello pods through the headless Service `hello-app-headless.sre-demo.svc.cluster.local`: DNS returns both pod IPs in rotating order (round-robin).
