output "bucket_id" {
  description = "The name/ID of the S3 bucket"
  value       = aws_s3_bucket.lake.id
}

output "bucket_arn" {
  description = "The ARN of the S3 bucket"
  value       = aws_s3_bucket.lake.arn
}

output "iam_user_name" {
  description = "The name of the least-privilege pipeline IAM user"
  value       = aws_iam_user.pipeline.name
}

output "iam_policy_arn" {
  description = "The ARN of the pipeline IAM policy"
  value       = aws_iam_policy.pipeline_least_privilege.arn
}
