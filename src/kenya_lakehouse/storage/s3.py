"""S3 and MinIO implementation of LakeStore using the manifest-last commit pattern."""

import os
from typing import Any

import boto3
from botocore.exceptions import ClientError


class S3Store:
    """LakeStore backed by an S3 bucket or MinIO instance."""

    def __init__(
        self,
        bucket: str,
        prefix: str = "",
        client: Any = None,
        endpoint_url: str | None = None,
    ) -> None:
        self.bucket = bucket
        self.prefix = prefix.strip("/")
        if client is not None:
            self.client = client
        else:
            ep = (
                endpoint_url
                or os.getenv("AWS_ENDPOINT_URL_S3")
                or os.getenv("AWS_ENDPOINT_URL")
                or os.getenv("S3_ENDPOINT_URL")
            )
            self.client = boto3.client("s3", endpoint_url=ep)

    def _full_key(self, path: str) -> str:
        p = path.strip("/")
        if self.prefix:
            return f"{self.prefix}/{p}"
        return p

    def write_run(
        self,
        prefix: str,
        files: dict[str, bytes],
        manifest_filename: str = "_manifest.json",
    ) -> str:
        """Write files into S3 prefix using manifest-last commit pattern.

        Data files are uploaded first; the manifest file is uploaded last as the atomic
        commit marker. Any interruption leaves the run incomplete and invisible.
        """
        run_key_prefix = self._full_key(prefix)

        # 1. Upload non-manifest data files
        for filename, content in files.items():
            if filename != manifest_filename:
                key = f"{run_key_prefix}/{filename}"
                self.client.put_object(Bucket=self.bucket, Key=key, Body=content)

        # 2. Upload manifest file LAST as commit marker
        if manifest_filename in files:
            manifest_key = f"{run_key_prefix}/{manifest_filename}"
            self.client.put_object(
                Bucket=self.bucket, Key=manifest_key, Body=files[manifest_filename]
            )

        return f"s3://{self.bucket}/{run_key_prefix}"

    def list_runs(self, prefix: str, manifest_filename: str = "_manifest.json") -> list[str]:
        """List completed runs containing the manifest marker under prefix."""
        search_prefix = self._full_key(prefix)
        if search_prefix and not search_prefix.endswith("/"):
            search_prefix += "/"

        paginator = self.client.get_paginator("list_objects_v2")
        runs: list[str] = []

        for page in paginator.paginate(Bucket=self.bucket, Prefix=search_prefix, Delimiter="/"):
            for common_prefix in page.get("CommonPrefixes", []):
                p_str: str = common_prefix.get("Prefix", "")
                folder_name = p_str.rstrip("/").split("/")[-1]

                # Check if manifest marker exists in this candidate run
                manifest_key = f"{p_str}{manifest_filename}"
                try:
                    self.client.head_object(Bucket=self.bucket, Key=manifest_key)
                    runs.append(folder_name)
                except ClientError:
                    # Incomplete run (manifest missing): ignore deterministically
                    continue

        return sorted(runs)

    def read_bytes(self, path: str) -> bytes:
        """Read bytes from an S3 key."""
        key = self._full_key(path)
        response = self.client.get_object(Bucket=self.bucket, Key=key)
        content: bytes = response["Body"].read()
        return content

    def exists(self, path: str) -> bool:
        """Check if an S3 key exists."""
        key = self._full_key(path)
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError:
            # Check if it is a non-empty prefix directory
            resp = self.client.list_objects_v2(
                Bucket=self.bucket, Prefix=key if key.endswith("/") else f"{key}/", MaxKeys=1
            )
            return bool(resp.get("KeyCount", 0) > 0)
