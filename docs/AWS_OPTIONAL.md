# Optional future AWS deployment

AWS is not required, configured or contacted by the application. This document describes a possible migration path, not a completed AWS deployment. Cloud resources incur charges; provision only after selecting a budget and reviewing current provider documentation.

## Small demonstration: EC2

Build the supplied images in CI, scan and push them to separate Amazon ECR repositories. Use immutable tags/digests. An EC2 Linux host can run the core Compose stack behind an HTTPS reverse proxy. Bind the database only to the internal Docker network. Use EBS for persistent database/model storage and snapshots. Restrict security groups to HTTPS, with administrative access through Systems Manager rather than open SSH. Use an instance role with narrowly scoped ECR pull and log permissions instead of access keys in `.env`.

For a durable application, use RDS PostgreSQL in private subnets with backups, TLS and restricted inbound access from the application security group. Change `DATABASE_URL`; migrations remain an explicit deployment step. Do not expose PostgreSQL directly to the internet.

## Larger deployment: EKS

The Minikube manifests demonstrate deployment structure, probes and resources but are not a production EKS blueprint. Before EKS, separate the single simulator/collector from horizontally scalable API workers, use workload identity, configure network policies and an ALB ingress with ACM TLS, and move credentials to Secrets Manager with controlled workload access. Use IRSA/EKS Pod Identity as appropriate to the chosen cluster. Maintain one active collector per telemetry source and introduce durable work ownership before scaling.

## Storage and model artifacts

S3 can hold versioned, checksum-verified model bundles, immutable evaluation records and database exports. Restrict each runtime role to the specific bucket prefix and read/write operations it needs. Encrypt at rest, block public access, and enable lifecycle policies. The current app loads local files; a verified S3 download stage would be a new integration, not existing behavior.

## Monitoring and networking

The existing OpenTelemetry endpoint can point to an authorized collector exporting to a selected backend. Structured API logs and container logs can be forwarded to CloudWatch with a retention policy. Public traffic terminates at a load balancer; application and database workloads stay in private subnets. VPC endpoints can reduce NAT dependence, but architecture and cost should be reviewed for the chosen region.

## IAM and delivery

Use GitHub Actions OIDC to assume a repository/environment-scoped deployment role. Separate build/push and deployment permissions. Avoid long-lived AWS keys in GitHub secrets where workload identity is available. Require a reviewed deployment job, run migrations once, probe health, and retain a previous image/model version for rollback. The included CI validates builds and local Compose; it does not provision AWS or publish images automatically.
