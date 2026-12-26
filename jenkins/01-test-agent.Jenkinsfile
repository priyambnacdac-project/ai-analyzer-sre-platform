// LEARNING PIPELINE 1 of 4 - does Jenkins start a build pod in Kubernetes?
// Paste this whole file into: job ai-analyzer-platform -> Configure -> Pipeline -> Definition "Pipeline script".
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
'''
    }
  }
  options { timestamps(); timeout(time: 60, unit: 'MINUTES') }
  stages {
    stage('Hello from a Kubernetes build pod') {
      steps {
        sh '''
          echo "I run inside the pod: $(hostname)"
          kubectl version --client
          kubectl -n sre-demo get pods
        '''
      }
    }
  }
}
