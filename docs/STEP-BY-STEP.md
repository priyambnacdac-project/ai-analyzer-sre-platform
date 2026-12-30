# Step-by-step guide - learning edition: everything by hand
### Environment: Ubuntu 22.04 inside a VMware virtual machine

**How this edition works.** Nothing is automated for you. You will
* type every command yourself (no bash scripts, no Helm, no Helmsman, no Terraform),
* build, scan, push and pull the Docker images by hand,
* write the secrets by hand as **base64**,
* connect the tools **by hand**, half with commands and half in their web UIs,
* write/paste the Jenkins pipeline by hand, first in small learning versions, then the final one from GitHub.

Figures (**Figure 1 ... 23**) are *schematic mock-ups* (not real screenshots) that show **exactly which option to choose**. They are in `docs/screens/`; open `docs/screens/index.html` in Firefox to see them all.
Menu names in real tools move a little between versions: look for the same words.

> **Sizing:** the VM needs **12 GB RAM or more**, **4+ CPUs**, **80 GB disk**; the real computer 16 GB RAM or more (24-32 GB is comfortable). With less RAM skip **Part 9 (logging)** first.
>
> * **All commands are typed inside the Ubuntu VM** in a terminal (Ctrl+Alt+T). Web UIs are opened with **Firefox inside the VM** at their own URLs such as `http://jenkins.cdac.local` (set up in Part 5; the complete list is in `docs/URLS.md`).
> * Lines starting with `#` are comments. Run commands from the project folder (`~/ai-analyzer-sre-platform`) unless told otherwise.
> * Replace `YOUR_...`, `CHOOSE-A-PASSWORD`, `PASTE_...` with your own values. Keep a text file with all your passwords and tokens.
> * Where each tool lives (VM / online account / inside Kubernetes): `README.md`.

## Guide map - which part covers which tool

| Stage | Part | Tool(s) | What you do by hand |
|---|---|---|---|
| Prepare | 0 | VMware, Ubuntu 22.04 | create the VM |
| Prepare | 1 | git, Docker, kubectl, kind | install and verify (13 checks) |
| Accounts | 2 | GitHub, Docker Hub, PagerDuty | sign up, repositories, tokens, service, phone (Figures 1, 2, 5-8) |
| Code | 3 | git, GitHub | `git init -b master`, commit, push, default branch (Figure 3) |
| Images | 4 | Docker, Trivy, Docker Hub | `docker build / run / push / pull`, Trivy scan |
| Cluster | 5 | kind, kubectl, ingress-nginx | create cluster, install the front door, `/etc/hosts` names |
| Credentials | 6 | base64, kubectl | write the Secrets by hand |
| Apps | 7 | kubectl | deploy hello x2 + portal, test DNS round-robin |
| Monitoring | 8 | Prometheus, Alertmanager, Grafana | apply, check targets, connect Grafana, import dashboards (Figures 18-20, 23) |
| Logging | 9 | Elasticsearch, Kibana, Filebeat | ECK operator, apply, create data view (Figures 21, 22) |
| Portal | 10 | Application AI Analyzer Portal | SLI/SLO/SLA report, PVC test |
| Code quality | 11 | SonarQube | project and token (Figures 9, 10) |
| CI/CD | 12 | Jenkins | unlock, plugin, credentials, Kubernetes cloud, job (Figures 11-15) |
| CI/CD | 13 | Jenkins pipelines, Trivy, Docker Hub | 4 learning pipelines, then the final one from GitHub (Figures 16, 17) |
| Automation | 14 | git, GitHub, Jenkins | feature branch -> master -> auto deploy (Figure 4) |
| Alerts | 15 | Prometheus, Alertmanager, PagerDuty | break the app on purpose, get the call |
| Clean up | 16 | kind | pause or delete |

The same commands grouped **per tool** (quick reference): `docs/COMMANDS-BY-TOOL.md`. All URLs: `docs/URLS.md`.

---
## Part 0 - Create the Ubuntu 22.04 virtual machine in VMware (once)
1. Download **Ubuntu 22.04 LTS Desktop** (`ubuntu-22.04.x-desktop-amd64.iso`) from https://releases.ubuntu.com/22.04/ (Desktop gives you a browser inside the VM, which you need for the web UIs).
2. VMware (Workstation Pro/Player on Windows/Linux, or Fusion on Mac Intel) -> **Create a New Virtual Machine** -> *Installer disc image file (iso)* -> select the ISO -> guest OS **Linux / Ubuntu 64-bit**.
3. Hardware: **Memory 12288 MB (12 GB) or more**, **Processors 4** (6 if you can), **Disk 80 GB** (store as a single file or split, *thin provisioned* is fine), **Network: NAT** (gives the VM internet access).
4. Start the VM and install Ubuntu (normal install, "Erase disk" refers to the *virtual* disk only). Create your user and remember the password. Reboot when asked.
5. You do **not** need to enable nested virtualization ("Virtualize Intel VT-x"): Kind runs its nodes as Docker containers, not as virtual machines.
6. Take a snapshot (*VM -> Snapshot -> Take Snapshot*) called `fresh-ubuntu` so you can go back if something breaks.

Apple Silicon Macs: VMware Fusion runs the **ARM64** Ubuntu image there; all the tools below also work on ARM, but replace `amd64` with `arm64` in the download URLs of Part 1.

## Part 1 - Install and verify every tool inside Ubuntu (once)
Work **inside the Ubuntu VM**, in a terminal (Ctrl+Alt+T). Run the steps **in this order**. After each tool there is a **Verify** block: do not continue until it shows the expected result.
`sudo` asks for your Ubuntu password the first time (nothing is shown while you type it).

| Step | Tool | Used for |
|---|---|---|
| 1.1 | System update | security fixes, fresh package lists |
| 1.2 | Base packages + open-vm-tools | curl, unzip, openssl, nano, jq; copy/paste with your real computer |
| 1.3 | Git | version control, push/pull with GitHub |
| 1.4 | Docker Engine | builds images, runs the Kind cluster |
| 1.5 | kubectl | the one command that installs and operates everything in Kubernetes |
| 1.6 | kind | the local Kubernetes cluster (runs inside Docker) |
| 1.7 | Kernel limits | needed so Kind can start 3 nodes |
| 1.8 | Python 3 (optional) | run the unit tests of the apps locally |
| 1.9 | VS Code (optional) | edit code and YAML |
| 1.10 | Firefox, clock, disk, RAM | the browser for all web UIs; VM sanity checks |
| 1.11 | Internet access check | every site the project downloads from |
| 1.12 | Test cluster (optional) | proves Docker + kind + kubectl work together |
| 1.13 | Final checklist | green light for Part 2 |

Not installed here on purpose: Helm, Helmsman, Terraform, gcloud (not used). **Trivy, Jenkins, SonarQube, Prometheus, Grafana, Alertmanager, Elasticsearch, Kibana and Filebeat are not installed on Ubuntu**: they run as containers/pods in Kubernetes (Parts 6-9; Trivy runs as a container).
PagerDuty is an online service (Part 2).

### 1.1 Update Ubuntu
```bash
sudo apt-get update
sudo apt-get upgrade -y
```
**Verify:** `lsb_release -d` prints `Ubuntu 22.04.x LTS`.
```bash
lsb_release -d
```

### 1.2 Base packages and VMware tools
```bash
sudo apt-get install -y open-vm-tools open-vm-tools-desktop curl wget unzip openssl ca-certificates gnupg lsb-release nano jq apt-transport-https
```
Reboot the VM once (so VMware copy/paste and screen resize work), then open a terminal again:
```bash
sudo reboot
```
**Verify** (each command prints a path or version, no "command not found"):
```bash
curl --version | head -1
wget --version | head -1
unzip -v | head -1
openssl version
jq --version
nano --version | head -1
systemctl is-active open-vm-tools          # active
```

### 1.3 Git
```bash
sudo apt-get install -y git
git config --global user.name  "Your Name"
git config --global user.email "you@gmail.com"
git config --global init.defaultBranch master
git config --global credential.helper 'cache --timeout=28800'
```
(`init.defaultBranch master` makes every new repository start on the branch **master**, as the project requires. `credential.helper cache` remembers your GitHub token for 8 hours so you do not retype it at every push.)

**Verify:**
```bash
git --version                                # git version 2.34 or newer
git config --global --list                   # shows user.name, user.email, init.defaultbranch=master
```

### 1.4 Docker Engine
Remove any old Docker packages (it is normal if it says "not installed"), add Docker's official repository for Ubuntu 22.04 and install:
```bash
for pkg in docker.io docker-doc docker-compose podman-docker containerd runc; do sudo apt-get remove -y $pkg; done
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
```
Allow your user to run Docker without `sudo`, and make the new group active in this terminal:
```bash
sudo usermod -aG docker $USER
newgrp docker
```
(In terminals you open later, the group is active after you **log out of Ubuntu and log in again** once - do that at the end of Part 1.)

**Verify:**
```bash
docker --version                             # Docker version 2x.x or newer
docker buildx version
docker compose version
systemctl is-active docker                   # active
docker run --rm hello-world                  # prints "Hello from Docker!" (downloads a tiny image from Docker Hub)
docker info --format 'Docker memory: {{.MemTotal}} bytes, CPUs: {{.NCPU}}, storage: {{.Driver}}'
```
Expected last line: memory about 12 000 000 000 bytes or more, CPUs 4 or more, storage `overlay2`. If you see `permission denied ... docker.sock`, run `newgrp docker` (or log out and in) and try again.

### 1.5 kubectl
Download the version that matches the cluster of Part 5 (Kubernetes 1.30):
```bash
curl -fsSLo kubectl https://dl.k8s.io/release/v1.30.8/bin/linux/amd64/kubectl
curl -fsSLo kubectl.sha256 https://dl.k8s.io/release/v1.30.8/bin/linux/amd64/kubectl.sha256
echo "$(cat kubectl.sha256)  kubectl" | sha256sum --check
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
rm kubectl kubectl.sha256
```
Tab-completion and the short name `k` (optional but handy):
```bash
echo 'source <(kubectl completion bash)' >> ~/.bashrc
echo 'alias k=kubectl' >> ~/.bashrc
echo 'complete -o default -F __start_kubectl k' >> ~/.bashrc
source ~/.bashrc
```
**Verify:**
```bash
kubectl version --client                     # Client Version: v1.30.8   (the "no server" message is normal now)
```
The checksum line must print `kubectl: OK`.

### 1.6 kind (Kubernetes in Docker)
```bash
curl -fsSLo kind https://kind.sigs.k8s.io/dl/v0.26.0/kind-linux-amd64
sudo install -o root -g root -m 0755 kind /usr/local/bin/kind
rm kind
```
**Verify:**
```bash
kind version                                 # kind v0.26.0 go1.23.x linux/amd64
```

### 1.7 Kernel limits that Kind needs
```bash
printf 'fs.inotify.max_user_watches=524288\nfs.inotify.max_user_instances=512\n' | sudo tee /etc/sysctl.d/99-kind.conf
sudo sysctl --system
```
**Verify:**
```bash
sysctl fs.inotify.max_user_watches fs.inotify.max_user_instances
# fs.inotify.max_user_watches = 524288
# fs.inotify.max_user_instances = 512
```

### 1.8 Python 3 (optional - only to run the unit tests on your own, Jenkins runs them anyway)
```bash
sudo apt-get install -y python3 python3-pip python3-venv
```
**Verify:** `python3 --version` (3.10 on Ubuntu 22.04 is fine for local tests) and `pip3 --version`.

### 1.9 VS Code (optional)
```bash
sudo snap install code --classic
```
**Verify:** `code --version`. Later you open the project with `code .` from the project folder. (Prefer no VS Code? `nano file` works for every edit in this guide.)

### 1.10 Browser, clock, disk and memory
```bash
firefox --version                            # Firefox is preinstalled with Ubuntu Desktop; if missing: sudo snap install firefox
timedatectl | grep -E "System clock synchronized|NTP service"    # both must say: yes / active
df -h / | tail -1                            # at least 40G in the "Avail" column
free -h | grep Mem                           # "total" 11Gi or more
nproc                                        # 4 or more
```
A wrong VM clock breaks image downloads (TLS errors) and metrics. If the clock is not synchronized: `sudo timedatectl set-ntp true`, wait a minute, check again.

### 1.11 Internet access check
The VM must reach every site the project downloads from. Run this one command:
```bash
for u in https://github.com https://hub.docker.com https://registry-1.docker.io/v2/ https://registry.k8s.io/v2/ https://ghcr.io/v2/ https://docker.elastic.co/v2/ https://download.elastic.co https://huggingface.co https://pypi.org https://download.pytorch.org https://events.pagerduty.com https://updates.jenkins.io; do printf '%-45s ' "$u"; curl -s -o /dev/null -m 20 -w '%{http_code}\n' "$u"; done
```
**Verify:** every line ends with a number such as `200`, `301`, `302`, `401` or `404` - all of these mean "reachable". A `000` means blocked: fix your VM network (VMware *Network Adapter* = **NAT**) or ask your network admin to allow that site.

### 1.12 Test cluster (optional but recommended - 4 to 6 minutes)
This proves that Docker + kind + kubectl work together, and pre-downloads the Kubernetes node image (about 1 GB) that Part 5 reuses.
```bash
kind create cluster --name test --image kindest/node:v1.30.8
kubectl get nodes                            # one node "test-control-plane", STATUS Ready
kubectl run hello --image=busybox:1.36 --restart=Never -- echo "kubernetes works"
sleep 20
kubectl logs hello                           # prints: kubernetes works
kind delete cluster --name test              # remove the test cluster again
```
(If `kind create cluster` stops with "too many open files", repeat step 1.7. If the image is not found, run it without `--image ...`.)

### 1.13 Final checklist - go to Part 2 only when every line is OK
First **log out of Ubuntu and log in again** (so the docker group is active in every new terminal), open a terminal and run:
```bash
echo "--- OS";        lsb_release -ds
echo "--- git";       git --version
echo "--- docker";    docker --version && docker ps >/dev/null && echo "docker without sudo: OK"
echo "--- kubectl";   kubectl version --client | head -1
echo "--- kind";      kind version
echo "--- resources"; echo "RAM: $(free -g | awk '/Mem/{print $2}') GB  CPUs: $(nproc)  free disk: $(df -h / | awk 'NR==2{print $4}')"
```
| Line | Expected |
|---|---|
| OS | `Ubuntu 22.04.x LTS` |
| git | `git version 2.34` or newer |
| docker | `Docker version 2x...` and `docker without sudo: OK` |
| kubectl | `Client Version: v1.30.8` |
| kind | `kind v0.26.0 ...` |
| resources | RAM **11 GB or more** (shown as 11 or 12+), CPUs **4 or more**, free disk **40G or more** |

Everything OK? Continue with **Part 2**. (Tip: take a VMware snapshot now, name it `tools-installed`.)

## Part 2 - Create the three online accounts (by hand)
### 2.1 GitHub
Sign up at https://github.com/signup and turn on 2-factor authentication. Then create the empty repository (**Figure 1**) and a push token (**Figure 2**).

![Figure 1](screens/01-github-new-repository.png)
![Figure 2](screens/02-github-token.png)

### 2.2 Docker Hub
Sign up at https://hub.docker.com/signup (remember your **username**). Create the two **public** repositories `hello-app` and `ai-analyzer-portal` (**Figure 5**) and an access token with Read, Write, Delete (**Figure 6**).

![Figure 5](screens/05-dockerhub-create-repo.png)
![Figure 6](screens/06-dockerhub-token.png)

### 2.3 PagerDuty
Sign up at https://www.pagerduty.com with your **Gmail**. Create the service with the Prometheus integration (**Figure 7**), add and verify your phone, and add the call/e-mail notification rules (**Figure 8**). Keep the **Integration Key**. Details: `docs/PAGERDUTY.md`.

![Figure 7](screens/07-pagerduty-service.png)
![Figure 8](screens/08-pagerduty-phone-rules.png)

## Part 3 - Create the project folder and push it to GitHub (branch `master`)
Get the zip into the VM (download it with Firefox inside the VM into `~/Downloads`, or drag and drop it into the VM window), then:
```bash
cd ~
cp ~/Downloads/ai-analyzer-sre-platform.zip ~/        # skip if the zip is already in your home folder
unzip ai-analyzer-sre-platform.zip
cd ai-analyzer-sre-platform
ls                                                    # README.md  Jenkinsfile  apps  config  docs  grafana  jenkins  k8s  kind ...
nano config/pipeline.env                              # change DOCKERHUB_USER=... to your Docker Hub user name, save with Ctrl+O Enter, exit Ctrl+X
```
Create the local repository and push it (branch name **master**):
```bash
git init -b master
git add .
git status                                            # check: NO secret files are listed
git commit -m "Initial commit: AI Analyzer SRE platform"
git remote add origin https://github.com/YOUR_GITHUB_USER/ai-analyzer-sre-platform.git
git push -u origin master
# Username = your GitHub user name   Password = the TOKEN from Figure 2 (not your GitHub password)
```
Reload the repository page in Firefox: all folders are there. Then open **Settings -> Branches** and make sure the default branch is `master` (**Figure 3**).

![Figure 3](screens/03-github-default-branch.png)

## Part 4 - Docker by hand: build, run, scan, push and pull an image
Everything in this part uses only `docker`. Set a shortcut for your Docker Hub name:
```bash
export DH=YOUR_DOCKERHUB_USER
cd ~/ai-analyzer-sre-platform
```
**4.1 Read the Dockerfile** (every line is explained in a comment):
```bash
cat apps/hello-app/Dockerfile
cat apps/hello-app/app.py | head -40
```
**4.2 Build the image** from the Dockerfile (`-t` = name:tag, last argument = folder with the Dockerfile):
```bash
docker build -t $DH/hello-app:v1 apps/hello-app
docker images | grep hello-app                       # the new image with tag v1
docker history $DH/hello-app:v1 | head               # the layers of the image
```
**4.3 Run it and test it** (container port 8080 is published on your VM port 8090):
```bash
docker run -d --name hello-test -p 8090:8080 $DH/hello-app:v1
docker ps                                            # hello-test is Up
curl -s http://localhost:8090/                       # {"message":"Hello from the SRE training app","pod":"..."}
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8090/fail    # 500 (on purpose)
curl -s http://localhost:8090/metrics | grep http_requests_total       # the counters Prometheus will read
docker logs hello-test | tail -5
docker stop hello-test && docker rm hello-test
```
**4.4 Scan it with Trivy** (Trivy runs as a container; it reads the image through the Docker socket):
```bash
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v trivy-cache:/root/.cache -v "$PWD/.trivyignore:/.trivyignore:ro" \
  aquasec/trivy:0.57.1 image --severity CRITICAL,HIGH --ignore-unfixed --exit-code 1 --ignorefile /.trivyignore $DH/hello-app:v1
echo "Trivy exit code: $?"                           # 0 = passed, 1 = vulnerabilities found
```
Rule of this project: **only push an image after the scan passed** (exit code 0). The first run downloads the vulnerability database (a minute).

**4.5 Log in to Docker Hub and push** (the password is the access token of Figure 6, not your account password):
```bash
docker login -u $DH
docker push $DH/hello-app:v1
```
Open `https://hub.docker.com/r/YOUR_DOCKERHUB_USER/hello-app/tags` in Firefox: the tag `v1` is there. (`docker login` stores your token base64-encoded in `~/.docker/config.json`: protect that file, `docker logout` removes it.)

**4.6 Pull it back - prove it works from the registry:**
```bash
docker rmi $DH/hello-app:v1                          # delete the local copy
docker images | grep hello-app                       # gone
docker pull $DH/hello-app:v1                         # downloads it from Docker Hub again
docker run --rm -d --name pull-test -p 8090:8080 $DH/hello-app:v1 && sleep 3 && curl -s http://localhost:8090/ ; docker stop pull-test
```
**4.7 The same for the portal image** (the first build takes 15-30 minutes: it downloads PyTorch and a small language model; the image is about 2 GB):
```bash
docker build -t $DH/ai-analyzer-portal:v1 apps/ai-analyzer-portal
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v trivy-cache:/root/.cache -v "$PWD/.trivyignore:/.trivyignore:ro" \
  aquasec/trivy:0.57.1 image --severity CRITICAL,HIGH --ignore-unfixed --exit-code 1 --ignorefile /.trivyignore $DH/ai-analyzer-portal:v1
echo "Trivy exit code: $?"
docker push $DH/ai-analyzer-portal:v1                # only if the exit code was 0
```
If Trivy reports a vulnerability **with a fix**: raise the version in `apps/.../requirements.txt` (or use a newer base image in the Dockerfile), build again, scan again. After reviewing a finding you may add its CVE id to `.trivyignore` (with a comment saying why).

## Part 5 - Create the local Kubernetes cluster
```bash
kind create cluster --name cdac.local --config kind/kind-config.yaml --image kindest/node:v1.30.8
```
(If it says the image is not found, run it without `--image kindest/node:v1.30.8`.) Check:
```bash
kubectl cluster-info --context kind-cdac.local
kubectl get nodes                                    # 3 nodes, all Ready (1 control-plane + 2 workers)
kubectl config current-context                       # kind-cdac.local
docker ps --format '{{.Names}}'                      # the 3 nodes are Docker containers: cdac.local-control-plane, cdac.local-worker, cdac.local-worker2
```
`kind/kind-config.yaml` maps the VM's ports **80 and 443** to the cluster (for the URLs below) and NodePort 30080 to **http://localhost:8081** (a second way to open the portal).

### 5.2 Give every tool a real URL: install the ingress controller
Until now a tool would only be reachable with a temporary `kubectl port-forward`. An **ingress controller** is a permanent front door: it receives every browser request on port 80 and sends it, by **host name**, to the right Service. Each tool has a small `Ingress` file (`k8s/*/..-ingress.yaml`) that says "this name -> that Service".
```bash
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.11.3/deploy/static/provider/kind/deploy.yaml
kubectl -n ingress-nginx wait --for=condition=ready pod --selector=app.kubernetes.io/component=controller --timeout=180s
kubectl -n ingress-nginx get pods                    # ingress-nginx-controller-... Running 1/1
kubectl get ingressclass                             # nginx
```
(Note: the community *ingress-nginx* project announced its retirement in 2026. The pinned release above stays downloadable and works for this training. Newer clusters would use the Gateway API.)

### 5.3 Teach the VM the names
These are **local names** (not internet domains): you tell Ubuntu that they all mean "this VM" by adding one line to `/etc/hosts`:
```bash
echo "127.0.0.1 jenkins.cdac.local sonarqube.cdac.local grafana.cdac.local prometheus.cdac.local alertmanager.cdac.local kibana.cdac.local portal.cdac.local hello.cdac.local" | sudo tee -a /etc/hosts
getent hosts jenkins.cdac.local                       # 127.0.0.1  jenkins.cdac.local
curl -s -o /dev/null -w 'ingress answers with HTTP %{http_code}\n' http://jenkins.cdac.local       # 404 now = the front door works; no tool is behind it yet
```
After you install each tool (Parts 7-12) its URL starts working. **All URLs:** `docs/URLS.md`.

*Want to use the URLs from your real computer (outside the VM)?* In `kind/kind-config.yaml` change the three `listenAddress: "127.0.0.1"` to `"0.0.0.0"` **before** creating the cluster, find the VM's address with `hostname -I`, and add the same names with the **VM address** to the hosts file of your real computer (Windows: `C:\Windows\System32\drivers\etc\hosts` edited as Administrator; macOS/Linux: `/etc/hosts`). Prometheus and Alertmanager have no login, so do this only on a private network.

## Part 6 - Namespaces and secrets (base64 by hand)
**6.1 Namespaces:**
```bash
kubectl apply -f k8s/00-namespaces.yaml
kubectl get namespaces                               # sre-demo, monitoring, logging, cicd
```
**6.2 What base64 is - and is not.** Kubernetes Secrets store values as base64 text. Base64 is an **encoding, not encryption**: anyone can decode it. Practice:
```bash
echo -n 'analyzer' | base64                          # YW5hbHl6ZXI=      (-n = no trailing newline: very important!)
echo 'YW5hbHl6ZXI=' | base64 -d; echo                # analyzer
```
Therefore: **never commit filled-in secret files to GitHub** (`.gitignore` already blocks `secrets/`). Real clusters add encryption at rest or an external vault; for learning, base64 + care is enough.

**6.3 Create your secret files outside the repository:**
```bash
mkdir -p ~/secrets
for f in 01-ai-analyzer-auth 02-grafana-admin 03-pagerduty-routing-key 04-sonarqube-db; do cp k8s/secrets-templates/$f.yaml.template ~/secrets/$f.yaml; done
```
Encode your values (replace the texts in quotes with your own; write them down) and copy the output of each command:
```bash
echo -n 'analyzer'                      | base64 -w0; echo      # portal user name
echo -n 'CHOOSE-A-PASSWORD'             | base64 -w0; echo      # portal password
openssl rand -hex 24 | tr -d '\n'       | base64 -w0; echo      # random key that signs the portal's login cookies
echo -n 'admin'                         | base64 -w0; echo      # Grafana user
echo -n 'CHOOSE-A-PASSWORD'             | base64 -w0; echo      # Grafana password
echo -n 'PASTE_PAGERDUTY_INTEGRATION_KEY' | base64 -w0; echo    # PagerDuty key (no key yet? encode the text  not-configured-yet )
echo -n 'CHOOSE-A-PASSWORD'             | base64 -w0; echo      # SonarQube database password
```
Open each file with `nano ~/secrets/01-ai-analyzer-auth.yaml` (and `02`, `03`, `04`) and replace every `BASE64_OF_...` by the matching output. Then apply them:
```bash
kubectl apply -f ~/secrets/01-ai-analyzer-auth.yaml
kubectl apply -f ~/secrets/02-grafana-admin.yaml
kubectl apply -f ~/secrets/03-pagerduty-routing-key.yaml
kubectl apply -f ~/secrets/04-sonarqube-db.yaml
```
**6.4 Verify and decode one by hand:**
```bash
kubectl get secrets -A | grep -E "ai-analyzer-auth|grafana-admin|pagerduty|sonarqube-db"      # 4 lines
kubectl -n sre-demo get secret ai-analyzer-auth -o yaml                                      # you see the base64 text
kubectl -n sre-demo get secret ai-analyzer-auth -o jsonpath='{.data.username}' | base64 -d; echo    # analyzer
```
(Jenkins credentials are **not** Kubernetes secrets: you type them into the Jenkins UI in Part 12, where Jenkins stores them encrypted.)

## Part 7 - Deploy the two applications by hand
The files in `k8s/50-apps/` contain the placeholders `__DOCKERHUB_USER__` and `__IMAGE_TAG__`. First read them:
```bash
less k8s/50-apps/hello-app.yaml          # q quits. Find: replicas: 2, the two Services, the headless Service (clusterIP: None)
```
`sed` fills in the placeholders and pipes the result to `kubectl apply` (use the tag `v1` you pushed in Part 4):
```bash
sed -e "s|__DOCKERHUB_USER__|$DH|g" -e "s|__IMAGE_TAG__|v1|g" k8s/50-apps/hello-app.yaml          | kubectl apply -f -
sed -e "s|__DOCKERHUB_USER__|$DH|g" -e "s|__IMAGE_TAG__|v1|g" k8s/50-apps/ai-analyzer-portal.yaml | kubectl apply -f -
kubectl apply -f k8s/50-apps/ingress.yaml                 # the URLs portal.cdac.local and hello.cdac.local (needs the ingress controller of Part 5)
kubectl -n sre-demo get pods -o wide -w              # hello-app x2 and ai-analyzer-portal x1 become Running 1/1 (portal ~1 min), then Ctrl+C
kubectl -n sre-demo get svc,pvc                      # Services and the PVC ai-analyzer-data = Bound
```
Look inside (learn these commands, you will use them all the time):
```bash
kubectl -n sre-demo describe pod -l app.kubernetes.io/name=hello-app | head -40
kubectl -n sre-demo logs -l app.kubernetes.io/name=hello-app --tail=3 --prefix
kubectl -n sre-demo exec deploy/hello-app -- wget -qO- http://localhost:8080/
```
**Prove DNS round-robin across exactly the two hello pods:**
```bash
kubectl -n sre-demo get pods -l app.kubernetes.io/name=hello-app -o wide          # note the two pod IPs
kubectl -n sre-demo run dns-test --rm -i --restart=Never --image=busybox:1.36 -- sh -c 'for i in 1 2 3 4; do nslookup hello-app-headless.sre-demo.svc.cluster.local | grep ^Address | tail -n +2 | tr "\n" " "; echo; done; for i in 1 2 3 4 5 6 7 8; do wget -qO- http://hello-app-headless.sre-demo.svc.cluster.local:8080/; echo; done'
```
You see both IPs in changing order and replies alternating between the two pod names. The *headless* Service (`clusterIP: None`) makes cluster DNS answer with all ready hello pods and rotate the order. Only hello pods are behind that name.

**Portal:** open **http://portal.cdac.local** in Firefox (the ingress file `k8s/50-apps/ingress.yaml` was applied together with the apps; `http://localhost:8081` works too) and log in with the portal user/password of Part 6. (Reports need Prometheus: next part.) The hello app answers at **http://hello.cdac.local** (through its normal Service).

## Part 8 - Monitoring: Prometheus, Alertmanager, Grafana (and connect them by hand)
**8.1 Install** (plain YAML files; read them: `02` what to scrape, `03` alert rules, `05` the PagerDuty receiver):
```bash
kubectl apply -f k8s/10-monitoring/
kubectl -n monitoring get pods -w                    # all Running 1/1, then Ctrl+C
```
**8.2 Open the UIs** - the Ingress file `k8s/10-monitoring/07-ingress.yaml` you just applied created these URLs:

| Tool | URL | Login |
|---|---|---|
| Prometheus | http://prometheus.cdac.local | none |
| Alertmanager | http://alertmanager.cdac.local | none |
| Grafana | http://grafana.cdac.local | your Grafana user/password (Part 6) |

```bash
kubectl -n monitoring get ingress                    # lists the three hosts
```
(`kubectl port-forward` is only a fallback if an ingress does not work, e.g. `kubectl -n monitoring port-forward svc/prometheus 9090:9090`.)

**8.3 Check Prometheus is connected to everything:** *Status -> Targets* (**Figure 23**): `hello-app` (2 targets), `ai-analyzer-portal`, `kubernetes-cadvisor`, `kube-state-metrics`, `prometheus` are **UP**. *Alerts* lists 10 rules (green = inactive). *Status -> Configuration* shows the Alertmanager address.

![Figure 23](screens/23-prometheus-targets.png)

**8.4 Connect Grafana to Prometheus (by hand):** Grafana starts empty. Add the data source (**Figure 18**): URL `http://prometheus.monitoring.svc.cluster.local:9090`, *Save & test* must be green.

![Figure 18](screens/18-grafana-datasource.png)

**8.5 Import the two dashboards (by hand)** (**Figure 19**): upload `grafana/dashboards/hello-app-sli.json` and then `grafana/dashboards/pods-overview.json` (in the VM: the file dialog of Firefox, folder `~/ai-analyzer-sre-platform/grafana/dashboards`).

![Figure 19](screens/19-grafana-import.png)

**8.6 Build one panel yourself** (**Figure 20**; queries in `docs/GRAFANA-DASHBOARDS.md`).

![Figure 20](screens/20-grafana-panel.png)

**8.7 Generate traffic and look at the numbers:**
```bash
kubectl -n sre-demo run traffic --rm -i --restart=Never --image=busybox:1.36 -- sh -c 'end=$(( $(date +%s) + 180 )); while [ $(date +%s) -lt $end ]; do wget -qO- -T 5 http://hello-app-headless.sre-demo.svc.cluster.local:8080/ >/dev/null 2>&1; sleep 0.2; done; echo done'
```
While it runs (3 minutes) watch the Grafana dashboard *Hello App - SLIs per pod* (time range *Last 15 minutes*): both pods get traffic.

## Part 9 - Logging: Elasticsearch, Kibana, Filebeat
Elasticsearch and Kibana are managed by Elastic's official operator (ECK). Install the operator with Elastic's own manifests, then our three files:
```bash
kubectl create -f https://download.elastic.co/downloads/eck/2.14.0/crds.yaml
kubectl apply  -f https://download.elastic.co/downloads/eck/2.14.0/operator.yaml
kubectl -n elastic-system get pods -w                # elastic-operator-0 Running 1/1, Ctrl+C
kubectl apply -f k8s/20-logging/
kubectl -n logging get elasticsearch,kibana,beat     # repeat every minute until HEALTH is green (about 5 minutes)
```
Password of the user `elastic`. Kibana is at **http://kibana.cdac.local** (user `elastic`; file `k8s/20-logging/04-ingress.yaml`):
```bash
kubectl -n logging get secret logging-es-es-elastic-user -o go-template='{{.data.elastic | base64decode}}'; echo
```
Create the Data View (**Figure 21**), then read the logs of the three pods in Discover (**Figure 22**).

![Figure 21](screens/21-kibana-data-view.png)
![Figure 22](screens/22-kibana-discover.png)

## Part 10 - Use the Application AI Analyzer Portal
Open **http://portal.cdac.local**, log in, choose window `15m`, press **Generate report**. You get SLI, SLO and SLA status, error budget (allowed, consumed, remaining, burn rate) per pod and overall, p95 latency, restarts, memory, the pod IPs behind the DNS name and a short narrative from a small local language model (flan-t5-small). The numbers are calculated by normal code from Prometheus data; the model only writes the sentence (it is tiny: treat it as a hint). The first report is slower (model loading).

**Prove the data lives in the PVC:**
```bash
kubectl -n sre-demo delete pod -l app.kubernetes.io/name=ai-analyzer-portal      # the pod is recreated
kubectl -n sre-demo get pods -w                                                  # wait for 1/1, Ctrl+C
```
Log in again: the History table still lists your reports (they are in `/data` on the PVC).

## Part 11 - SonarQube (code scanning) - connect it by hand
```bash
kubectl apply -f k8s/30-sonarqube/
kubectl -n cicd get pods -w                          # sonarqube-db-0 Running, then sonarqube-... 1/1 (3-8 minutes), Ctrl+C
kubectl -n cicd logs deploy/sonarqube --tail=5       # "SonarQube is operational"
```
Open **http://sonarqube.cdac.local** (Ingress `k8s/30-sonarqube/03-ingress.yaml`).
1. Log in `admin` / `admin`, set a **new password** (write it down).
2. Create the project (**Figure 10**): display name `Application AI Analyzer Platform`, **key `ai-analyzer-sre-platform`**, main branch `master`.
3. Generate the token for Jenkins (**Figure 9**) and copy it.

![Figure 10](screens/10-sonarqube-create-project.png)
![Figure 9](screens/09-sonarqube-token.png)

## Part 12 - Jenkins: install it and connect it by hand
**12.1 Install the server** (a plain Jenkins, nothing pre-configured):
```bash
kubectl apply -f k8s/40-jenkins/
kubectl -n cicd get pods -w                          # jenkins-... 1/1 (about 2 minutes), Ctrl+C
kubectl -n cicd exec deploy/jenkins -c jenkins -- cat /var/jenkins_home/secrets/initialAdminPassword      # the unlock password
```
**12.2 Open Jenkins at http://jenkins.cdac.local**, unlock it, install the suggested plugins and create your admin user (**Figure 11**). In the last step *Instance Configuration* set the Jenkins URL to `http://jenkins.cdac.local/`.

![Figure 11](screens/11-jenkins-unlock.png)

**12.3 Install the Kubernetes plugin** (**Figure 12**) - it lets Jenkins start build pods. Wait for the restart and log in again.

![Figure 12](screens/12-jenkins-plugins.png)

**12.4 Add the two credentials** (**Figure 13**): `sonar-token` (Secret text = the SonarQube token) and `dockerhub` (Username with password = Docker Hub user + access token).

![Figure 13](screens/13-jenkins-credentials.png)

**12.5 Connect Jenkins to Kubernetes** (**Figure 14**): cloud `kubernetes`, namespace `cicd`, WebSocket, URL `http://jenkins.cicd.svc.cluster.local:8080`, *Test Connection* must say *Connected to Kubernetes*.

![Figure 14](screens/14-jenkins-cloud.png)

**12.6 Create the pipeline job** (**Figure 15**), name `ai-analyzer-platform`, type **Pipeline**.

![Figure 15](screens/15-jenkins-new-item.png)

## Part 13 - Build the pipeline step by step
In the job -> **Configure -> Pipeline -> Definition "Pipeline script"** (**Figure 16**) paste one learning pipeline at a time (files in `jenkins/`), **Save**, **Build Now**, read **Console Output**. Print a file to copy it: `cat jenkins/01-test-agent.Jenkinsfile` (select the text in the terminal, copy with Ctrl+Shift+C, paste into Jenkins with Ctrl+V), or open it with `code jenkins/01-test-agent.Jenkinsfile`.

![Figure 16](screens/16-jenkins-pipeline-script.png)

| Step | File | What you learn / what must happen |
|---|---|---|
| 1 | `jenkins/01-test-agent.Jenkinsfile` | Jenkins starts a build pod (`kubectl -n cicd get pods -w` in another terminal) and prints the pods of `sre-demo`. Green build = Jenkins <-> Kubernetes works. |
| 2 | `jenkins/02-git-and-tests.Jenkinsfile` | edit the GitHub URL. Jenkins clones branch `master` and runs the unit tests. Green = Jenkins <-> GitHub works. |
| 3 | `jenkins/03-sonarqube.Jenkinsfile` | edit the URL. Adds the SonarQube scan. Open http://sonarqube.cdac.local: the project now shows an analysis. Green = Jenkins <-> SonarQube works. |
| 4 | `jenkins/04-docker-trivy-push.Jenkinsfile` | edit the URL. Builds both images in the pod (Docker-in-Docker), Trivy scans them, then pushes `manual-<build>` to Docker Hub. About 30-40 minutes the first time. Green = Jenkins <-> Docker <-> Trivy <-> Docker Hub works. |

Check on Docker Hub (Tags tab) that `manual-<n>` appeared. If Trivy fails, the push stage is skipped - that is the security gate working.

**Final step - the real pipeline from GitHub on every push to master** (**Figure 17**): open the job -> **Configure**, change *Definition* to **Pipeline script from SCM**, SCM **Git**, your repository URL, branch **`*/master`**, script path **`Jenkinsfile`**, and under *Triggers* tick **Poll SCM** with `* * * * *`. **Save**, **Build Now**.
The root `Jenkinsfile` does: Unit tests -> SonarQube -> Validate manifests -> Docker build -> Trivy -> Push to Docker Hub (`<build>-<commit>` and `latest`) -> **Deploy with kubectl** (it fills the placeholders with `sed` exactly like Part 7, applies `k8s/50-apps/` and waits for the rollout).

![Figure 17](screens/17-jenkins-pipeline-scm.png)

After the green build: `kubectl -n sre-demo get pods` shows the pods restarted with the new image tag (`kubectl -n sre-demo get deploy hello-app -o jsonpath='{.spec.template.spec.containers[0].image}'; echo`).

## Part 14 - Change code the professional way: feature branch -> master -> automatic deploy
Full guide with a worked example: **`docs/GIT-WORKFLOW.md`**. In short:
```bash
git switch -c feature/hello-v2         # edit apps/hello-app/app.py, then:
git add -A && git commit -m "hello: v2" && git push -u origin feature/hello-v2
```
Merge it into `master` on GitHub (**Figure 4**) or locally (`git switch master && git merge feature/hello-v2 && git push origin master`). Within a minute Jenkins notices the new commit on `master`, runs the whole pipeline and rolls out the new version. Pushes to other branches do **not** deploy.

![Figure 4](screens/04-github-pull-request.png)

## Part 15 - Trigger an alert and receive the PagerDuty call + Gmail
First test PagerDuty alone (the curl test at the end of `docs/PAGERDUTY.md`). Then a real alert - 15 minutes of traffic where 40% of the requests fail:
```bash
kubectl -n sre-demo run badtraffic --rm -i --restart=Never --image=busybox:1.36 -- sh -c 'end=$(( $(date +%s) + 900 )); i=0; while [ $(date +%s) -lt $end ]; do i=$((i+1)); if [ $((i%10)) -lt 4 ]; then p=/fail; else p=/; fi; wget -qO- -T 5 "http://hello-app-headless.sre-demo.svc.cluster.local:8080$p" >/dev/null 2>&1; sleep 0.2; done; echo done'
```
After 2-3 minutes: Prometheus -> *Alerts*: `HelloAppHighErrorRate` and `HelloAppErrorBudgetFastBurn` turn **Firing** -> Alertmanager (http://alertmanager.cdac.local) lists them -> PagerDuty incident -> your **phone rings** and **Gmail** receives a mail. Make a new portal report: the availability SLO is **BREACHED** and the error budget negative. More experiments:
```bash
kubectl -n sre-demo scale deployment/hello-app --replicas=1       # alert HelloAppReplicasUnavailable
kubectl -n sre-demo scale deployment/hello-app --replicas=2       # back to normal
kubectl -n sre-demo set env deployment/hello-app EXTRA_LATENCY_MS=900   # latency alert after 5 min (the next deploy resets it)
```

## Part 16 - Pause or delete
* **Pause** (keep data): *Suspend* the VM in VMware (or shut Ubuntu down). Later start it, wait ~5 minutes for the pods (`kubectl get pods -A`) and open the URLs again (nothing else to start). (A node `NotReady` after a hard power-off: `docker restart cdac.local-control-plane cdac.local-worker cdac.local-worker2`.)
* **Delete everything:** `kind delete cluster --name cdac.local`. Images on Docker Hub and code on GitHub stay. Rebuild with Parts 5-12 (the secrets files are still in `~/secrets`).

---
## Appendix A - Changing a configuration file
After editing a ConfigMap-based file (alert rules, Prometheus config, Alertmanager) apply it and restart the pod that reads it:
```bash
kubectl apply -f k8s/10-monitoring/03-prometheus-rules.yaml
kubectl -n monitoring rollout restart deployment/prometheus
# 02-prometheus-config.yaml -> prometheus | 05-alertmanager.yaml -> alertmanager
```
Roll back a deployment: `kubectl -n sre-demo rollout undo deployment/hello-app`.
Everyday commands: `kubectl get pods -A` - `kubectl -n <ns> describe pod <pod>` - `kubectl -n <ns> logs <pod> --tail=50` - `kubectl -n <ns> get events --sort-by=.lastTimestamp | tail`

## Troubleshooting
| Symptom | Fix |
|---|---|
| URL says *Server not found* | The name is missing in `/etc/hosts` (step 5.3): `getent hosts jenkins.cdac.local` must print an address. |
| URL shows **404 Not Found** (nginx page) | The tool is not installed yet, or its Ingress is missing: `kubectl get ingress -A`. |
| URL shows **503** | The pod behind it is not Ready yet: `kubectl get pods -A`; wait and refresh. |
| `kind create cluster`: port 80 already in use | Something on the VM uses port 80: `sudo ss -ltnp \| grep ':80 '`, stop it (e.g. `sudo systemctl stop apache2`). |
| Pods `Pending` / `OOMKilled`, VM freezes | Give the VM more RAM (shut it down first), close programs, skip logging (Part 9). |
| `permission denied ... docker.sock` | `sudo usermod -aG docker $USER`, then log out and in (or `newgrp docker`). |
| `kind create cluster`: `too many open files` | Redo step 1.7 (inotify limits), delete and create the cluster again. |
| `docker build` of the portal fails on download | Check internet (step 1.11); run the build again (layers are cached). |
| `docker push` `denied` / `repository does not exist` | Create both **public** repos on Docker Hub (Figure 5); `DH`/`DOCKERHUB_USER` must equal your Docker Hub user name exactly. |
| Trivy exit code 1 | Update the vulnerable package/base image, build and scan again; or review and add the CVE to `.trivyignore`. |
| Pod `CreateContainerConfigError` | A Secret from Part 6 is missing or a key name is wrong: `kubectl -n <ns> describe pod <pod>` names it. Create it; the pod retries. |
| Secret value wrong (login fails) | Encoded with a newline: always `echo -n ... \| base64 -w0`. Decode to check: `kubectl ... -o jsonpath='{.data.password}' \| base64 -d`. |
| `ImagePullBackOff` in `sre-demo` | The tag is not on Docker Hub or the repo is private: `kubectl -n sre-demo describe pod <pod>`; check the tag you used in the `sed` command. |
| Prometheus target `hello-app` missing | Apps not deployed yet (Part 7), or check labels: `kubectl -n sre-demo get pods --show-labels`. |
| Grafana panels show "datasource not found" | When importing, choose your Prometheus data source in the dropdown (Figure 19). |
| Grafana `Save & test` red | Prometheus pod not Running, or URL typo (Figure 18). |
| Alertmanager pod `ContainerCreating` | Secret `pagerduty-routing-key` missing (Part 6). |
| Alertmanager `CrashLoopBackOff` | `kubectl -n monitoring logs deploy/alertmanager`; if it complains about `routing_key_file` use a newer image tag (e.g. `prom/alertmanager:v0.28.0`) in `05-alertmanager.yaml`. |
| SonarQube pod CrashLoop | `kubectl -n cicd logs deploy/sonarqube`; `sonarqube-db-0` must be Ready; give the VM more memory. |
| Jenkins: no build pod appears | Figure 14 settings (namespace `cicd`, WebSocket, URL); `kubectl -n cicd logs deploy/jenkins --tail=30`. |
| Jenkins build: `credentials not found` | The credential IDs must be exactly `sonar-token` and `dockerhub` (Figure 13). |
| Stage `Docker build` hangs on "waiting for the Docker daemon" | `kubectl -n cicd logs <agent-pod> -c dind`; the pod must be allowed privileged (it is in Kind); free RAM and rebuild. |
| Stage `Deploy with kubectl` Forbidden | The job must run as ServiceAccount `jenkins-agent` (in the Jenkinsfile) and `k8s/40-jenkins/01-rbac.yaml` must be applied. |
| Kibana Discover empty | `kubectl -n logging get beat,kibana,elasticsearch` must be green; generate traffic; widen the time range. |
| No PagerDuty call | Phone verified? Real key in the Secret? `kubectl -n monitoring logs deploy/alertmanager`. See `docs/PAGERDUTY.md`. |
| Portal: "cannot reach Prometheus" | `kubectl -n monitoring get svc prometheus`; URL is in `k8s/50-apps/ai-analyzer-portal.yaml` (`PROMETHEUS_URL`). |
| Portal: "no data" | Run the traffic command (Part 8.7) first and use a short window (15m). |

## Not production-ready (on purpose)
Secrets are only base64, Jenkins build pods are privileged (Docker-in-Docker), no HTTPS, one Elasticsearch node, no backups, one portal user, SCM polling instead of webhooks.
