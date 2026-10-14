# Cloud Cost Analysis & Infrastructure Economics

This document details the cost structure, pricing assumptions, regional trade-offs, and teardown procedures for running the Kenya Open Data Lakehouse object storage layer on AWS S3 versus a local MinIO container.

---

## 1. Executive Summary & Zero-Cost Local Strategy

To ensure zero financial burden while developing, testing, and showcasing production-grade Infrastructure as Code (IaC):

- **Development & Portfolio Default**: **MinIO** running in Docker/Podman via `compose.yaml`. Provides an S3-compatible API at `http://127.0.0.1:9000`. Tested and managed using standard Terraform AWS Provider. **Monthly Cost: $0.00**.
- **Optional AWS Deployment**: If deployed to real AWS S3, the lakehouse's minimal data footprint (~30 MB) costs **< $0.01 per month** (fractions of a cent), and falls entirely within the 12-month AWS Free Tier.

---

## 2. Verified Live AWS Pricing (Checked October 2026)

*Source: [AWS S3 Pricing](https://aws.amazon.com/s3/pricing/) and [AWS Budgets Pricing](https://aws.amazon.com/aws-cost-management/aws-budgets/pricing/).*

| Service Component | `eu-west-1` (Ireland) | `af-south-1` (Cape Town) | Notes |
| :--- | :--- | :--- | :--- |
| **S3 Standard Storage** | $0.024 / GB-month | ~$0.032 / GB-month | Billed per GB-month (Cape Town has ~33% premium) |
| **Class A Requests** (PUT, COPY, LIST) | $0.005 / 1,000 requests | $0.007 / 1,000 requests | For uploading files and listing runs |
| **Class B Requests** (GET, SELECT) | $0.0004 / 1,000 requests | $0.00055 / 1,000 requests | For reading parquet / manifest files |
| **Data Transfer In (Ingress)** | Free ($0.00) | Free ($0.00) | All regions |
| **Data Transfer Out (Internet)** | Free (first 100 GB/mo) | Free (first 100 GB/mo) | Permanently free up to 100 GB/month |
| **AWS Budgets (Alerts)** | Free ($0.00) | Free ($0.00) | Up to 5 alert thresholds per budget are free |
| **AWS Budgets (Actions)** | 2 free budgets / month | 2 free budgets / month | $0.10/day per budget beyond first 2 |

### AWS Free Tier Rules (Non-Permanent)

- **Eligibility**: 12 months from AWS account registration.
- **Allowance**: 5 GB S3 Standard storage, 20,000 GET requests, 2,000 PUT requests, 15 GB data transfer out.
- **Warning**: The 5 GB S3 Free Tier is **not permanent**. After month 12, standard pay-as-you-go pricing applies.

---

## 3. Data Lake Volume & Cost Model

### Current Measured Volume

```text
20M   data/raw
2.3M  data/bronze
2.7M  data/silver
5.4M  data/gold
-----
30.4M Total Data Footprint (~0.03 GB)
```

### Monthly Cost Estimation (Real AWS S3)

Assuming 4 pipeline runs per month refreshing all datasets:

1. **Storage**: $0.024 \times 0.03\text{ GB} = \mathbf{\$0.00072\text{ / month}}$.
2. **PUT Requests**: ~200 PUT requests/month $\times \$0.005 / 1,000 = \mathbf{\$0.0010\text{ / month}}$.
3. **GET Requests**: ~1,000 GET requests/month $\times \$0.0004 / 1,000 = \mathbf{\$0.0004\text{ / month}}$.
4. **Data Transfer Out**: < 500 MB/month $\rightarrow \mathbf{\$0.00}$ (within 100 GB free allowance).
5. **AWS Budget Alert**: $\mathbf{\$0.00}$ (basic email alert).

**Total Estimated AWS Cost**: **< $0.01 / month** (under 1 US cent/month).

---

## 4. Regional Latency & Availability for Kenya

| Region | Latency to Nairobi | Cost Profile | Availability & Setup |
| :--- | :--- | :--- | :--- |
| **`eu-west-1` (Ireland)** *(Recommended for AWS)* | ~95–120 ms | Baseline Tier 1 ($0.024/GB) | Default enabled; direct submarine fiber routing via Red Sea cables (SEACOM, TEAMS, EASSy, 2Africa) |
| **`af-south-1` (Cape Town)** | ~80–110 ms | Premium (+33% storage cost) | Requires manual region opt-in in AWS Console; slightly lower latency but higher unit cost |

*(Note: AWS operates an Outpost/Local Zone in Nairobi connected to `af-south-1`, but S3 standard buckets are provisioned in the parent region).*

---

## 5. Teardown Checklist (When Using AWS)

If you ever provision real resources on AWS with Terraform, execute this teardown checklist immediately after experimentation to guarantee zero recurring charges:

1. [ ] Empty the S3 bucket:

   ```bash
   aws s3 rm s3://<bucket-name> --recursive
   # If versioning is enabled, remove all delete markers and object versions
   ```

2. [ ] Destroy all Terraform-managed infrastructure:

   ```bash
   cd infra/terraform && terraform destroy
   ```

3. [ ] Confirm in the AWS Console:
   - S3: No buckets remain.
   - IAM: Pipeline roles/policies removed.
   - Budgets: Deleted.
4. [ ] Verify Cost Explorer shows $0.00 forecast.
