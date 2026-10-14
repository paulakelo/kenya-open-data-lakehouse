variable "bucket_name" {
  description = "Name of the S3 bucket hosting the lakehouse data"
  type        = string
  default     = "kenya-open-data-lakehouse"
}

variable "aws_region" {
  description = "AWS region for provisioning resources"
  type        = string
  default     = "eu-west-1"
}

variable "environment" {
  description = "Deployment environment (e.g. dev, prod)"
  type        = string
  default     = "dev"
}

variable "budget_limit_usd" {
  description = "Monthly budget alert limit in USD"
  type        = number
  default     = 5.0
}

variable "budget_alert_email" {
  description = "Email address for AWS Budgets cost alerts"
  type        = string
  default     = "developer@example.com"
}

variable "s3_endpoint" {
  description = "Custom S3 endpoint URL for local MinIO / LocalStack emulation (empty for real AWS)"
  type        = string
  default     = ""
}

variable "force_destroy" {
  description = "Allow destroying the bucket even if it contains objects (useful for local dev/teardown)"
  type        = bool
  default     = false
}
