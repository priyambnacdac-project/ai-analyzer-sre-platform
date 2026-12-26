# Git workflow: feature branch -> master -> Jenkins deploys automatically

```
 your laptop                         GitHub                               Jenkins (in Kubernetes)
 feature/xyz  --git push-->   feature/xyz --Pull Request / merge-->  master  <--polls every minute--  job "ai-analyzer-platform"
                                                                                    |
                                          tests -> SonarQube -> validate -> docker build -> Trivy -> Docker Hub -> kubectl deploy
```
* **master** is the only branch Jenkins builds and deploys: the job you created in the Jenkins UI has *Branch Specifier* `*/master` (Figure 17).
* You work on **feature branches**; nothing is deployed until the change is merged into `master`.
* Jenkins *polls* GitHub every minute (GitHub cannot reach a Jenkins on your laptop), so a deploy starts within ~1 minute of every push to `master`.

## One-time: make sure the default branch is `master`
You created the repo with `git init -b master` and pushed it, so `master` exists. On GitHub: **Settings -> Branches** -> *Default branch* must be `master` (switch with the pencil icon if it says `main`).
Optional safety: **Add branch protection rule** for `master` -> *Require a pull request before merging*.

## Daily routine (worked example: change the hello message)
```bash
cd ~/ai-analyzer-sre-platform
git switch master
git pull                                            # start from the latest master
git switch -c feature/hello-v2                      # new feature branch
```
Edit `apps/hello-app/app.py`: change `"Hello from the SRE training app"` to `"Hello v2 from the SRE training app"`. Optional local test (Appendix A of the step-by-step guide):
```bash
docker build -t YOUR_DOCKERHUB_USER/hello-app:dev apps/hello-app
docker run --rm -p 8090:8080 YOUR_DOCKERHUB_USER/hello-app:dev        # http://localhost:8090 (Ctrl+C stops)
```
Commit and push the branch:
```bash
git add -A
git commit -m "hello: change message to v2"
git push -u origin feature/hello-v2
```
**Merge into master - choose ONE way** (Figure 4 shows the GitHub buttons):
* *GitHub (recommended):* repository page -> yellow banner **Compare & pull request** -> *Create pull request* -> **Merge pull request** -> *Confirm merge*. Then locally:
  ```bash
  git switch master
  git pull
  git branch -d feature/hello-v2
  ```
* *Command line:*
  ```bash
  git switch master
  git pull
  git merge --no-ff feature/hello-v2 -m "Merge feature/hello-v2"
  git push origin master
  ```

## Watch it deploy
1. Jenkins (http://localhost:8080) -> job **ai-analyzer-platform** -> a new build starts within a minute -> *Console Output*.
2. Docker Hub shows the new tag `<build number>-<commit>`; in the cluster:
   ```bash
   kubectl -n sre-demo get pods -w                 # the two hello pods are replaced one after the other, Ctrl+C
   kubectl -n sre-demo get deployment hello-app -o jsonpath='{.spec.template.spec.containers[0].image}'; echo
   kubectl -n sre-demo run curl --rm -i --restart=Never --image=busybox:1.36 -- wget -qO- http://hello-app-headless.sre-demo.svc.cluster.local:8080/
   ```
3. If Trivy finds a fixable HIGH/CRITICAL vulnerability, the build stops before the push: the old version keeps running. Fix it on a new feature branch.

## Undo a bad release
```bash
git switch master
git pull
git revert <commit-sha-of-the-bad-merge> -m 1       # creates a new commit that undoes it
git push origin master                              # Jenkins deploys the reverted state
```
Emergency shortcut without waiting for Jenkins: `kubectl -n sre-demo rollout undo deployment/hello-app`.
