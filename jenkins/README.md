# Jenkins pipelines

| File | Purpose | How you use it |
|---|---|---|
| `01-test-agent.Jenkinsfile` | proves Jenkins can start a build pod in Kubernetes | paste into the job as **Pipeline script** |
| `02-git-and-tests.Jenkinsfile` | + checkout of `master` from GitHub, + unit tests | paste, edit the GitHub URL |
| `03-sonarqube.Jenkinsfile` | + SonarQube analysis | paste, edit the GitHub URL |
| `04-docker-trivy-push.Jenkinsfile` | + docker build, Trivy gate, push to Docker Hub | paste, edit the GitHub URL |
| `../Jenkinsfile` (repository root) | the final pipeline incl. deployment with `kubectl`, runs automatically on every push to `master` | job type **Pipeline script from SCM** (Figure 17) |

Learn in this order (docs/STEP-BY-STEP.md Part 13). Read every stage: each one is a few lines of shell inside a container of the build pod.
