// CI/CD pipeline - runs automatically for every push to the MASTER branch (Jenkins polls GitHub every minute).
//   tests -> SonarQube -> validate manifests -> docker build -> Trivy scan (gate) -> docker push (Docker Hub) -> kubectl deploy
// Images are pushed ONLY after Trivy has passed for ALL images.
pipeline {
  agent {
    kubernetes {
      namespace 'cicd'
      defaultContainer 'tools'
      yaml '''
apiVersion: v1
kind: Pod
spec:
  serviceAccountName: jenkins-agent      # may deploy ONLY in namespace sre-demo
  containers:
  - name: tools                          # kubectl + bash + sed (validate and deploy stages)
    image: alpine/k8s:1.30.6
    command: ["sleep"]
    args: ["99999"]
    resources: { requests: { cpu: 100m, memory: 128Mi } }
  - name: python
    image: python:3.12-slim
    command: ["sleep"]
    args: ["99999"]
    resources: { requests: { cpu: 100m, memory: 256Mi } }
  - name: sonar
    image: sonarsource/sonar-scanner-cli:latest
    command: ["sleep"]
    args: ["99999"]
    resources: { requests: { cpu: 200m, memory: 512Mi }, limits: { memory: 2Gi } }
  - name: docker                         # Docker CLI, talks to the dind sidecar below
    image: docker:27-cli
    command: ["sleep"]
    args: ["99999"]
    env:
    - { name: DOCKER_HOST, value: "tcp://localhost:2375" }
    resources: { requests: { cpu: 100m, memory: 128Mi } }
  - name: dind                           # Docker daemon (Docker-in-Docker) - needs privileged mode
    image: docker:27-dind
    securityContext: { privileged: true }
    env:
    - { name: DOCKER_TLS_CERTDIR, value: "" }
    resources: { requests: { cpu: 500m, memory: 1Gi }, limits: { memory: 6Gi } }
    volumeMounts:
    - { name: dind-storage, mountPath: /var/lib/docker }
  - name: trivy
    image: aquasec/trivy:0.57.1
    command: ["sleep"]
    args: ["99999"]
    resources: { requests: { cpu: 200m, memory: 512Mi }, limits: { memory: 2Gi } }
  volumes:
  - name: dind-storage
    emptyDir: {}
'''
    }
  }

  options {
    timestamps()
    timeout(time: 90, unit: 'MINUTES')
    disableConcurrentBuilds()
  }

  stages {
    stage('Prepare') {
      steps {
        script { env.IMAGE_TAG = "${env.BUILD_NUMBER}-${(env.GIT_COMMIT ?: 'local').take(7)}" }
        sh 'mkdir -p build && echo "Image tag: $IMAGE_TAG   branch: $GIT_BRANCH"'
      }
    }

    stage('Unit tests') {
      steps {
        container('python') {
          sh '''
            pip install -q pytest flask requests prometheus-client
            (cd apps/hello-app           && python -m pytest -q)
            (cd apps/ai-analyzer-portal  && python -m pytest -q)
          '''
        }
      }
    }

    stage('SonarQube analysis') {
      steps {
        container('sonar') {
          withCredentials([string(credentialsId: 'sonar-token', variable: 'SONAR_TOKEN')]) {
            sh '''
              . ./config/pipeline.env
              sonar-scanner \
                -Dsonar.host.url=http://sonarqube.cicd.svc.cluster.local:9000 \
                -Dsonar.token="$SONAR_TOKEN" \
                -Dsonar.projectVersion="$IMAGE_TAG" \
                -Dsonar.qualitygate.wait="${SONAR_ENFORCE_GATE:-false}"
            '''
          }
        }
      }
    }

    stage('Validate manifests') {
      steps {
        container('tools') {
          sh '''
            mkdir -p build/check
            for f in k8s/50-apps/*.yaml; do
              sed -e "s|__DOCKERHUB_USER__|example|g" -e "s|__IMAGE_TAG__|test|g" "$f" > "build/check/$(basename "$f")"
            done
            kubectl apply --dry-run=client -f build/check/
          '''
        }
      }
    }

    stage('Docker build') {
      steps {
        container('docker') {
          sh '''
            . ./config/pipeline.env
            until docker info >/dev/null 2>&1; do echo "waiting for the Docker daemon..."; sleep 3; done
            for APP in hello-app ai-analyzer-portal; do
              docker build -t "${DOCKERHUB_USER}/${APP}:${IMAGE_TAG}" "apps/${APP}"
              docker save "${DOCKERHUB_USER}/${APP}:${IMAGE_TAG}" -o "build/${APP}.tar"
            done
          '''
        }
      }
    }

    stage('Trivy scan (gate)') {
      steps {
        container('trivy') {
          // exit-code 1 => the stage fails => the push stage never runs => nothing is published
          sh '''
            for APP in hello-app ai-analyzer-portal; do
              echo "=== Trivy: $APP ==="
              trivy image --input "build/${APP}.tar" \
                --severity CRITICAL,HIGH --ignore-unfixed --exit-code 1 \
                --ignorefile .trivyignore --no-progress --timeout 15m --cache-dir /tmp/trivy
            done
          '''
        }
      }
    }

    stage('Push to Docker Hub') {
      steps {
        container('docker') {
          withCredentials([usernamePassword(credentialsId: 'dockerhub', usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
            sh '''
              . ./config/pipeline.env
              echo "$DH_TOKEN" | docker login -u "$DH_USER" --password-stdin
              for APP in hello-app ai-analyzer-portal; do
                docker push "${DOCKERHUB_USER}/${APP}:${IMAGE_TAG}"
                docker tag  "${DOCKERHUB_USER}/${APP}:${IMAGE_TAG}" "${DOCKERHUB_USER}/${APP}:latest"
                docker push "${DOCKERHUB_USER}/${APP}:latest"
              done
              docker logout
            '''
          }
        }
      }
    }

    stage('Deploy with kubectl') {
      steps {
        container('tools') {
          sh '''
            . ./config/pipeline.env
            mkdir -p build/rendered
            for f in k8s/50-apps/*.yaml; do
              sed -e "s|__DOCKERHUB_USER__|${DOCKERHUB_USER}|g" -e "s|__IMAGE_TAG__|${IMAGE_TAG}|g" "$f" > "build/rendered/$(basename "$f")"
            done
            kubectl apply -f build/rendered/
            kubectl -n sre-demo rollout status deployment/hello-app --timeout=300s
            kubectl -n sre-demo rollout status deployment/ai-analyzer-portal --timeout=600s
          '''
        }
      }
    }
  }

  post {
    always { sh 'rm -rf build || true' }
  }
}
