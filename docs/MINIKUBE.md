# Optional Minikube deployment

Docker Compose is the recommended laptop deployment. Kubernetes is an optional demonstration and has not been assumed available during local verification. Allocate approximately 6 GB to Minikube and stop the Compose stack first to avoid running duplicate databases/simulators.

Prerequisites: Docker Desktop/WSL2, Minikube, kubectl, generated root `.env`.

```powershell
minikube start --driver=docker --memory=6144 --cpus=4
minikube image build -t pulseops-backend:local -f backend/Dockerfile .
minikube image build -t pulseops-frontend:local -f frontend/Dockerfile .
kubectl apply -f infra/k8s/namespace.yaml
kubectl -n pulseops create secret generic pulseops-secrets --from-env-file=.env
kubectl apply -f infra/k8s/postgres.yaml
kubectl -n pulseops rollout status deployment/postgres --timeout=180s
kubectl apply -f infra/k8s/backend.yaml
kubectl -n pulseops rollout status deployment/backend --timeout=240s
kubectl apply -f infra/k8s/frontend.yaml
kubectl -n pulseops rollout status deployment/frontend --timeout=120s
kubectl -n pulseops port-forward service/frontend 8080:8080
```

Open http://localhost:8080. In a second terminal, optionally `kubectl -n pulseops port-forward service/backend 8000:8000` to inspect Swagger. The Nginx image resolves service DNS `backend`, matching Compose and Kubernetes naming.

The secret comes from your local ignored `.env`; no Secret manifest with credentials is committed. The backend explicitly overrides its database URL to use PostgreSQL and builds the password into that URI via Kubernetes env expansion. Generated hex passwords avoid URI escaping issues. The bootstrapped administrator email must be present in the secret. A PostgreSQL PVC retains data; model bundles are embedded in the immutable image. For updated models, rebuild and reload the image and restart the backend. A production model PVC/registry is future work.

The backend has one replica and `Recreate` strategy to avoid simultaneous simulators. Startup, readiness and liveness probes and resource limits are defined. Monitoring manifests are not duplicated; demonstrate the provided Compose monitoring profile or install a dedicated stack yourself. No cloud credentials are needed.

Stopping the cluster with `minikube stop` preserves it. Deleting the namespace or cluster may delete persistent data; back up first. Do not scale backend replicas until simulator ownership is moved to a single elected worker.
