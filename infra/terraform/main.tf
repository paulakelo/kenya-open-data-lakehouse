provider "aws" {
  region = var.aws_region

  dynamic "endpoints" {
    for_each = var.s3_endpoint != "" ? [1] : []
    content {
      s3 = var.s3_endpoint
    }
  }

  s3_use_path_style           = var.s3_endpoint != "" ? true : false
  skip_credentials_validation = var.s3_endpoint != "" ? true : false
  skip_metadata_api_check     = var.s3_endpoint != "" ? true : false
  skip_requesting_account_id  = var.s3_endpoint != "" ? true : false

  access_key = var.s3_endpoint != "" ? "mock_access_key" : null
  secret_key = var.s3_endpoint != "" ? "mock_secret_key" : null

  default_tags {
    tags = {
      Project     = "KenyaOpenDataLakehouse"
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

# ------------------------------------------------------------------------------
# S3 Storage Lake
# ------------------------------------------------------------------------------

resource "aws_s3_bucket" "lake" {
  bucket        = var.bucket_name
  force_destroy = var.force_destroy
}

# 1. Block all public access unconditionally
resource "aws_s3_bucket_public_access_block" "lake" {
  bucket = aws_s3_bucket.lake.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# 2. Enable object versioning
resource "aws_s3_bucket_versioning" "lake" {
  bucket = aws_s3_bucket.lake.id
  versioning_configuration {
    status = "Enabled"
  }
}

# 3. Default server-side encryption (AES256)
resource "aws_s3_bucket_server_side_encryption_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# 4. Lifecycle management: abort incomplete uploads & lifecycle non-raw artifacts
resource "aws_s3_bucket_lifecycle_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id

  rule {
    id     = "abort-incomplete-multipart-uploads"
    status = "Enabled"

    filter {}

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }

  rule {
    id     = "expire-noncurrent-silver-gold-versions"
    status = "Enabled"

    filter {
      prefix = "silver/"
    }

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}

# 5. Bucket policy denying insecure (non-TLS) transport
resource "aws_s3_bucket_policy" "enforce_tls" {
  # MinIO supports standard bucket policies but enforce_tls is primarily an AWS requirement
  count  = var.s3_endpoint == "" ? 1 : 0
  bucket = aws_s3_bucket.lake.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "EnforceTLSRequestsOnly"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource = [
          aws_s3_bucket.lake.arn,
          "${aws_s3_bucket.lake.arn}/*"
        ]
        Condition = {
          Bool = {
            "aws:SecureTransport" = "false"
          }
        }
      }
    ]
  })
}

# ------------------------------------------------------------------------------
# Least-Privilege Pipeline IAM User and Policy
# ------------------------------------------------------------------------------

resource "aws_iam_user" "pipeline" {
  name = "kenya-lakehouse-pipeline-${var.environment}"
}

resource "aws_iam_policy" "pipeline_least_privilege" {
  name        = "kenya-lakehouse-pipeline-policy-${var.environment}"
  description = "Prefix-scoped least privilege policy without DeleteObject permission"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ListLakePrefixes"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = [aws_s3_bucket.lake.arn]
        Condition = {
          StringLike = {
            "s3:prefix" = [
              "raw/*",
              "bronze/*",
              "silver/*",
              "gold/*"
            ]
          }
        }
      },
      {
        Sid    = "ReadWriteObjectsNoDelete"
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject"
        ]
        Resource = [
          "${aws_s3_bucket.lake.arn}/raw/*",
          "${aws_s3_bucket.lake.arn}/bronze/*",
          "${aws_s3_bucket.lake.arn}/silver/*",
          "${aws_s3_bucket.lake.arn}/gold/*"
        ]
      }
    ]
  })
}

resource "aws_iam_user_policy_attachment" "pipeline" {
  user       = aws_iam_user.pipeline.name
  policy_arn = aws_iam_policy.pipeline_least_privilege.arn
}

# ------------------------------------------------------------------------------
# AWS Budgets Cost Alert (Provisioned only for live AWS)
# ------------------------------------------------------------------------------

resource "aws_budgets_budget" "lake_budget" {
  count             = var.s3_endpoint == "" ? 1 : 0
  name              = "kenya-lakehouse-monthly-budget"
  budget_type       = "COST"
  limit_amount      = tostring(var.budget_limit_usd)
  limit_unit        = "USD"
  time_unit         = "MONTHLY"
  time_period_start = "2026-01-01_00:00"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_alert_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.budget_alert_email]
  }
}
