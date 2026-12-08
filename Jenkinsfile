
pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Install dependencies') {
            steps {
                sh 'python3 -m venv venv'
                sh 'venv/bin/pip install -r requirements.txt'
            }
        }

        stage('Tests') {
            steps {
                sh 'PYTHONPATH=$WORKSPACE venv/bin/pytest -q'
            }
        }

        stage('Build Docker image') {
            steps {
                sh 'docker build -t fittrack:latest .'
            }
        }
    }

    post {
        always {
            echo 'FitTrack pipeline finished. Check stage results above.'
        }
    }
}
