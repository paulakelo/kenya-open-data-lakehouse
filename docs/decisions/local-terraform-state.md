# Decision: Local Terraform State vs. Remote Backend for Local-First Architecture

## Status

Accepted

## Context

Infrastructure as Code (IaC) requires maintaining a state file (`terraform.tfstate`) that maps real-world cloud resources to declared Terraform configurations.

In production cloud environments with multiple engineers, remote state backends (such as AWS S3 with DynamoDB table state locking, or HCP Terraform) are industry standard to ensure state sharing and prevent concurrent write corruption.

However, for a local-first, zero-cost portfolio project:

1. **Chicken-and-Egg Bootstrap Problem**: Creating an S3 bucket and DynamoDB table for state storage requires either pre-existing cloud infrastructure or manual bootstrap scripts.
2. **Cost & Cloud Lock-in**: Provisioning remote state requires an active AWS account, valid credit card credentials, and network connectivity, violating the core project requirement that the lakehouse must remain runnable and testable 100% locally with zero cloud spend.
3. **Local MinIO Parity**: When running locally against MinIO (`http://127.0.0.1:9000`), DynamoDB locking is not natively available without additional heavy services (like LocalStack Pro), adding unnecessary system overhead for student hardware.

## Decision

We use **local state** as the default backend for the Kenya Open Data Lakehouse infrastructure:

1. **Local State by Default**: OpenTofu / Terraform manages state in local files (`terraform.tfstate`).
2. **Strict Git Isolation**: `*.tfstate`, `*.tfstate.*`, and `*.tfvars` are strictly excluded in `.gitignore` to prevent committing sensitive infrastructure identifiers or secrets into Git.
3. **Stateless Quality Gate**: CI and pre-commit checks run `tofu fmt -check` and `tofu validate` using `tofu init -backend=false`, verifying syntax and provider schema correctness without requiring state storage or cloud credentials.
4. **Documented Migration Path**: Clear production migration instructions (defining `backend "s3" { bucket = "..."; dynamodb_table = "..." }`) are documented in `docs/cost.md` for production cloud deployments.

## Consequences

- **100% Local & Free**: Developers can initialize, plan, and emulate infrastructure against local MinIO with zero AWS subscription or credentials.
- **Zero Bootstrap Friction**: Clone repo, run `tofu init -backend=false`, and validate immediately.
- **Single-Operator Scope**: Concurrency locking is not needed for a single-developer repository. If team collaboration is required in the future, transitioning to an S3 backend requires only declaring the backend block and running `tofu init -migrate-state`.
