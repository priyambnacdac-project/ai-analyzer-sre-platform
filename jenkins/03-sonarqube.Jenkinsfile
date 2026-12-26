// LEARNING PIPELINE 3 of 4 - adds: SonarQube analysis.  Needs the Jenkins credential  sonar-token  (Figure 13)
// and the SonarQube project ai-analyzer-sre-platform (Figure 10).   CHANGE-ME: your GitHub URL in the Checkout stage.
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
  }
}
