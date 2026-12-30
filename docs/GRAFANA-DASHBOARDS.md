# Grafana: connect it, import dashboards and build your own for the application pods

Open Grafana at **http://grafana.cdac.local** (ingress, see `docs/URLS.md`; user and password = the ones you encoded in `~/secrets/02-grafana-admin.yaml`).
In this learning edition Grafana starts **empty**: you connect and fill it by hand.

## 1. Connect Grafana to Prometheus (Figure 18)
*Connections -> Data sources -> Add data source -> Prometheus*. Name `Prometheus`, URL `http://prometheus.monitoring.svc.cluster.local:9090`, **Save & test** (green).
(That URL is the Kubernetes Service name `prometheus` in namespace `monitoring`: Grafana runs inside the cluster and uses cluster DNS.)

## 2. Import the two ready dashboards (Figure 19)
*Dashboards -> New -> Import -> Upload dashboard JSON file*: `grafana/dashboards/hello-app-sli.json`, choose your Prometheus data source, *Import*; repeat for `pods-overview.json`.
* **Hello App - SLIs per pod** - request rate, availability (non-5xx ratio), p95 latency per hello pod, and the remaining error budget.
* **Pods overview (hello x2 + portal)** - CPU, memory, restarts, ready replicas, reports made in the portal and firing alerts for **all three pods**.

Generate traffic (guide Part 8.7), set the time range top right to *Last 15 minutes* and refresh `5s`: the lines move.

## 3. Build your own dashboard by clicking (Figure 20)
1. *Dashboards -> New -> New dashboard -> Add visualization*. Pick the data source **Prometheus**.
2. In the query area switch **Builder** to **Code**, paste a query from the table, press *Run queries*.
3. Right side: **Title**, visualization **Time series**, *Standard options -> Unit* (e.g. `Percent (0.0-1.0)` or `seconds`).
   In the query row set **Legend = Custom** and type `{{pod}}` so every line is named after its pod.
4. **Save dashboard** (top right). Add more panels with **Add -> Visualization**.

| Panel | PromQL query | Unit |
|---|---|---|
| Requests per second per hello pod | `sum by (pod) (rate(http_requests_total{job="hello-app"}[5m]))` | req/s |
| Error ratio per pod | `sum by (pod) (rate(http_requests_total{job="hello-app",code=~"5.."}[5m])) / sum by (pod) (rate(http_requests_total{job="hello-app"}[5m]))` | Percent (0.0-1.0) |
| Availability SLI per pod | `1 - (sum by (pod) (rate(http_requests_total{job="hello-app",code=~"5.."}[5m])) / sum by (pod) (rate(http_requests_total{job="hello-app"}[5m])))` | Percent (0.0-1.0) |
| p95 latency per pod | `histogram_quantile(0.95, sum by (le, pod) (rate(http_request_duration_seconds_bucket{job="hello-app"}[5m])))` | seconds |
| Fast-request ratio (< 0.3 s) | `sum by (pod) (rate(http_request_duration_seconds_bucket{job="hello-app",le="0.3"}[5m])) / sum by (pod) (rate(http_request_duration_seconds_count{job="hello-app"}[5m]))` | Percent (0.0-1.0) |
| CPU per pod (all 3 pods) | `sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="sre-demo",container!=""}[5m]))` | cores |
| Memory per pod (all 3 pods) | `sum by (pod) (container_memory_working_set_bytes{namespace="sre-demo",container!=""})` | bytes (IEC) |
| Pod restarts | `sum by (pod) (kube_pod_container_status_restarts_total{namespace="sre-demo"})` | *Stat* panel |
| Ready pods per deployment | `kube_deployment_status_replicas_available{namespace="sre-demo"}` | *Stat* panel |
| Reports made in the portal (1 h) | `sum(increase(sla_reports_generated_total[1h]))` | *Stat* panel |
| Firing alerts | `ALERTS{namespace="sre-demo",alertstate="firing"}` | *Stat* / table |

**Let the dashboard choose the pod:** *Dashboard settings (gear) -> Variables -> Add variable*: Type **Query**, Name `pod`, Data source Prometheus,
Query `label_values(kube_pod_info{namespace="sre-demo"}, pod)` (if that returns nothing use `label_values(kube_pod_container_status_restarts_total{namespace="sre-demo"}, pod)`), tick *Multi-value* and *Include All*.
Then use `pod=~"$pod"` in the queries, e.g. `sum by (pod) (container_memory_working_set_bytes{namespace="sre-demo",pod=~"$pod",container!=""})`.

## 4. Import a dashboard someone else made
*Dashboards -> New -> Import* -> type a dashboard ID from https://grafana.com/grafana/dashboards/ (search "kubernetes pods") -> choose data source **Prometheus** -> *Import*.
(If panels are empty, compare their queries with the table above: other setups use other label names.)

## 5. Keep your dashboard as code (so it survives deleting the cluster)
Dashboards you click together live on Grafana's disk (PVC): they survive a pod restart but **not** `kind delete cluster`. To keep one: open it -> **Share -> Export -> Save to file**,
copy the file into `grafana/dashboards/` in the project, commit it on a feature branch (`docs/GIT-WORKFLOW.md`) and import it again after a rebuild.
