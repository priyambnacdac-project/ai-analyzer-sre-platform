# Commands per tool (quick reference)

Everything here is also in `docs/STEP-BY-STEP.md` in the right order. Use this page when you want "all commands of one tool" together.
`$DH` = your Docker Hub user name (`export DH=YOUR_DOCKERHUB_USER`). Project folder = `~/ai-analyzer-sre-platform`.

## Git / GitHub (Parts 2, 3, 14)
```bash
git config --global user.name "Your Name"; git config --global user.email "you@gmail.com"; git config --global init.defaultBranch master
git init -b master                                    # new repository, branch master
git add .  &&  git status                             # stage, and check that no secret file is listed
git commit -m "message"
git remote add origin https://github.com/YOUR_GITHUB_USER/ai-analyzer-sre-platform.git
git push -u origin master                             # user name + TOKEN as password
git switch -c feature/hello-v2                        # new feature branch
git push -u origin feature/hello-v2                   # then merge with a Pull Request on GitHub (Figure 4)
git switch master && git pull                         # after the merge
git merge --no-ff feature/hello-v2 && git push origin master      # alternative: merge on the command line
git log --oneline -5      git branch -a      git revert <sha>
```
## Docker / Docker Hub (Part 4)
```bash
docker build -t $DH/hello-app:v1 apps/hello-app        # build from the Dockerfile
docker images        docker history $DH/hello-app:v1
docker run -d --name hello-test -p 8090:8080 $DH/hello-app:v1
docker ps            docker logs hello-test            docker exec -it hello-test sh
docker stop hello-test && docker rm hello-test
docker login -u $DH                                    # password = access token
docker push $DH/hello-app:v1
docker rmi $DH/hello-app:v1                            # delete local copy
docker pull $DH/hello-app:v1                           # download it again from Docker Hub
docker logout
docker system df      docker system prune -a           # disk usage / clean up (careful)
```
## Trivy (Part 4, and inside Jenkins)
```bash
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v trivy-cache:/root/.cache -v "$PWD/.trivyignore:/.trivyignore:ro" \
  aquasec/trivy:0.57.1 image --severity CRITICAL,HIGH --ignore-unfixed --exit-code 1 --ignorefile /.trivyignore $DH/hello-app:v1
echo $?          # 0 = passed (you may push), 1 = vulnerabilities found (do NOT push)
```
## kind and kubectl basics (Part 5)
```bash
kind create cluster --name cdac.local --config kind/kind-config.yaml --image kindest/node:v1.30.8
kind get clusters      kind delete cluster --name cdac.local
kubectl cluster-info   kubectl get nodes -o wide   kubectl config current-context
kubectl get pods -A    kubectl get svc,ingress,pvc -A
kubectl -n <ns> describe pod <pod>      kubectl -n <ns> logs <pod> --tail=50 [-f]      kubectl -n <ns> exec -it <pod> -- sh
kubectl -n <ns> get events --sort-by=.lastTimestamp | tail
kubectl apply -f <file-or-folder>       kubectl delete -f <file>        kubectl -n <ns> rollout restart deployment/<name>
kubectl -n <ns> rollout status deployment/<name>      kubectl -n <ns> rollout undo deployment/<name>
kubectl -n <ns> scale deployment/<name> --replicas=2
kubectl -n <ns> port-forward svc/<service> <local>:<port>      # temporary fallback if a URL does not work
```
## Ingress controller and URLs (Part 5)
```bash
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.11.3/deploy/static/provider/kind/deploy.yaml
kubectl -n ingress-nginx wait --for=condition=ready pod --selector=app.kubernetes.io/component=controller --timeout=180s
echo "127.0.0.1 jenkins.cdac.local sonarqube.cdac.local grafana.cdac.local prometheus.cdac.local alertmanager.cdac.local kibana.cdac.local portal.cdac.local hello.cdac.local" | sudo tee -a /etc/hosts
kubectl get ingress -A
```
## Secrets with base64 (Part 6)
```bash
echo -n 'value' | base64 -w0; echo                     # encode (-n: no newline!)
echo 'dmFsdWU=' | base64 -d; echo                      # decode
mkdir -p ~/secrets && cp k8s/secrets-templates/01-ai-analyzer-auth.yaml.template ~/secrets/01-ai-analyzer-auth.yaml   # (02, 03, 04 the same)
nano ~/secrets/01-ai-analyzer-auth.yaml                # paste the base64 values
kubectl apply -f ~/secrets/01-ai-analyzer-auth.yaml
kubectl -n sre-demo get secret ai-analyzer-auth -o jsonpath='{.data.password}' | base64 -d; echo
```
## The applications: hello-app x2, portal, DNS round-robin (Parts 7, 10)
```bash
kubectl apply -f k8s/00-namespaces.yaml
sed -e "s|__DOCKERHUB_USER__|$DH|g" -e "s|__IMAGE_TAG__|v1|g" k8s/50-apps/hello-app.yaml          | kubectl apply -f -
sed -e "s|__DOCKERHUB_USER__|$DH|g" -e "s|__IMAGE_TAG__|v1|g" k8s/50-apps/ai-analyzer-portal.yaml | kubectl apply -f -
kubectl apply -f k8s/50-apps/ingress.yaml
kubectl -n sre-demo get pods -o wide       kubectl -n sre-demo get svc,pvc
kubectl -n sre-demo run dns-test --rm -i --restart=Never --image=busybox:1.36 -- sh -c 'for i in 1 2 3 4; do nslookup hello-app-headless.sre-demo.svc.cluster.local | grep ^Address | tail -n +2 | tr "\n" " "; echo; done'
kubectl -n sre-demo delete pod -l app.kubernetes.io/name=ai-analyzer-portal        # PVC test: data survives
```
Traffic generator (healthy): `kubectl -n sre-demo run traffic --rm -i --restart=Never --image=busybox:1.36 -- sh -c 'end=$(( $(date +%s) + 180 )); while [ $(date +%s) -lt $end ]; do wget -qO- -T 5 http://hello-app-headless.sre-demo.svc.cluster.local:8080/ >/dev/null 2>&1; sleep 0.2; done; echo done'`
## Prometheus + Alertmanager (Part 8)
```bash
kubectl apply -f k8s/10-monitoring/
kubectl -n monitoring get pods
# edit rules or config, then:
kubectl apply -f k8s/10-monitoring/03-prometheus-rules.yaml && kubectl -n monitoring rollout restart deployment/prometheus
kubectl apply -f k8s/10-monitoring/05-alertmanager.yaml     && kubectl -n monitoring rollout restart deployment/alertmanager
kubectl -n monitoring logs deploy/prometheus --tail=20      kubectl -n monitoring logs deploy/alertmanager --tail=20
```
UI: http://prometheus.cdac.local (Status -> Targets, Alerts, Graph), http://alertmanager.cdac.local
## Grafana (Part 8) - in the web UI (Figures 18-20)
Data source URL: `http://prometheus.monitoring.svc.cluster.local:9090` - import `grafana/dashboards/*.json` - UI: http://grafana.cdac.local
## Elasticsearch / Kibana / Filebeat (Part 9)
```bash
kubectl create -f https://download.elastic.co/downloads/eck/2.14.0/crds.yaml
kubectl apply  -f https://download.elastic.co/downloads/eck/2.14.0/operator.yaml
kubectl apply -f k8s/20-logging/
kubectl -n logging get elasticsearch,kibana,beat
kubectl -n logging get secret logging-es-es-elastic-user -o go-template='{{.data.elastic | base64decode}}'; echo
```
UI: http://kibana.cdac.local (user `elastic`) - create the Data View `filebeat-*` (Figure 21), read logs in Discover (Figure 22)
## SonarQube (Part 11)
```bash
kubectl apply -f k8s/30-sonarqube/
kubectl -n cicd get pods -w        kubectl -n cicd logs deploy/sonarqube --tail=5
```
UI: http://sonarqube.cdac.local - `admin/admin` -> new password -> create project `ai-analyzer-sre-platform` (Figure 10) -> token (Figure 9)
## Jenkins (Parts 12, 13)
```bash
kubectl apply -f k8s/40-jenkins/
kubectl -n cicd get pods -w
kubectl -n cicd exec deploy/jenkins -c jenkins -- cat /var/jenkins_home/secrets/initialAdminPassword
kubectl -n cicd get pods                                        # while a build runs: the temporary agent pod
cat jenkins/01-test-agent.Jenkinsfile                           # (02, 03, 04, and ../Jenkinsfile) copy into the job
```
UI: http://jenkins.cdac.local - unlock (Fig. 11) - Kubernetes plugin (Fig. 12) - credentials `sonar-token`, `dockerhub` (Fig. 13) - cloud (Fig. 14) - job (Fig. 15) - script (Fig. 16) - from SCM + Poll SCM `* * * * *` (Fig. 17)
## PagerDuty (Parts 2, 6, 15)
UI: service + Prometheus integration key, phone, notification rules (Figures 7, 8). Then:
```bash
echo -n 'INTEGRATION_KEY' | base64 -w0; echo                   # paste into ~/secrets/03-pagerduty-routing-key.yaml
kubectl apply -f ~/secrets/03-pagerduty-routing-key.yaml && kubectl -n monitoring rollout restart deployment/alertmanager
KEY=$(kubectl -n monitoring get secret pagerduty-routing-key -o jsonpath='{.data.routing-key}' | base64 -d)
curl -s -X POST https://events.pagerduty.com/v2/enqueue -H 'Content-Type: application/json' -d '{"routing_key":"'"$KEY"'","event_action":"trigger","payload":{"summary":"Test page","source":"laptop","severity":"critical"}}'
```
Real alert test: the 40%-failures traffic command of Part 15.
## Clean up (Part 16)
```bash
kind delete cluster --name cdac.local                   # removes the whole cluster and all its data
docker system prune -a                                  # frees disk space (optional)
```
