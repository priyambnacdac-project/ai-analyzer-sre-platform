// LEARNING PIPELINE 4 of 4 - adds: docker build, Trivy scan (gate), docker push to Docker Hub.
// Needs the Jenkins credentials sonar-token and dockerhub (Figure 13) and DOCKERHUB_USER in config/pipeline.env.
// Images are pushed with the tag manual-<build number>.   CHANGE-ME: your GitHub URL in the Checkout stage.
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
  - name: tools                          # kubectl + bash + sed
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
  options { timestamps(); timeout(time: 60, unit: 'MINUTES') }
  stages {
    stage('Checkout master from GitHub') {
      steps {
        // CHANGE-ME: put YOUR repository URL (public repository, no credentials needed)
        git branch: 'master', url: 'https://github.com/YOUR_GITHUB_USER/ai-analyzer-sre-platform.git'
        sh 'ls -la'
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
          // credential "sonar-token" = the Secret text you created in the Jenkins UI (Figure 13)
          withCredentials([string(credentialsId: 'sonar-token', variable: 'SONAR_TOKEN')]) {
            sh '''
              . ./config/pipeline.env
              sonar-scanner \
                -Dsonar.host.url=http://sonarqube.cicd.svc.cluster.local:9000 \
                -Dsonar.token="$SONAR_TOKEN" \
                -Dsonar.projectVersion="$BUILD_NUMBER" \
                -Dsonar.qualitygate.wait="${SONAR_ENFORCE_GATE:-false}"
            '''
          }
        }
      }
    }
    stage('Docker build') {
      steps {
        container('docker') {
          sh '''
            . ./config/pipeline.env
            until docker info >/dev/null 2>&1; do echo "waiting for the Docker daemon..."; sleep 3; done
            mkdir -p build
            for APP in hello-app ai-analyzer-portal; do
              docker build -t "${DOCKERHUB_USER}/${APP}:manual-${BUILD_NUMBER}" "apps/${APP}"
              docker save "${DOCKERHUB_USER}/${APP}:manual-${BUILD_NUMBER}" -o "build/${APP}.tar"
            done
          '''
        }
      }
    }
    stage('Trivy scan (gate)') {
      steps {
        container('trivy') {
          // exit-code 1 => this stage fails => the push stage never runs => nothing is published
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
          // credential "dockerhub" = Username with password you created in the Jenkins UI (Figure 13)
          withCredentials([usernamePassword(credentialsId: 'dockerhub', usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
            sh '''
              . ./config/pipeline.env
              echo "$DH_TOKEN" | docker login -u "$DH_USER" --password-stdin
              for APP in hello-app ai-analyzer-portal; do
                docker push "${DOCKERHUB_USER}/${APP}:manual-${BUILD_NUMBER}"
              done
              docker logout
            '''
          }
        }
      }
    }
  }
}
