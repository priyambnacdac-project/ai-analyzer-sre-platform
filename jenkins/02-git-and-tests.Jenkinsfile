// LEARNING PIPELINE 2 of 4 - adds: get the code from GitHub (master) and run the unit tests.
// Paste into: job -> Configure -> Pipeline -> Definition "Pipeline script".   CHANGE-ME: your GitHub URL in the Checkout stage.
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
  }
}
