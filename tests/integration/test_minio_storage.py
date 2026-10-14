"""Integration tests for live MinIO / S3 storage operations."""

import uuid

import boto3
import pytest

from kenya_lakehouse.common.settings import get_settings
from kenya_lakehouse.storage.s3 import S3Store

pytestmark = pytest.mark.integration


def get_minio_client() -> boto3.client | None:
    settings = get_settings()
    endpoint = settings.s3_endpoint_url or "http://127.0.0.1:9000"
    access_key = settings.aws_access_key_id or "minioadmin"
    secret_key = settings.aws_secret_access_key or "minioadmin"
    region = settings.aws_region or "eu-west-1"

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=region,
    )
    try:
        client.list_buckets()
        return client
    except Exception:
        return None


def test_minio_live_write_and_atomic_listing() -> None:
    client = get_minio_client()
    if client is None:
        pytest.skip("MinIO is not reachable on configured endpoint")

    bucket_name = f"test-lakehouse-{uuid.uuid4().hex[:8]}"
    client.create_bucket(Bucket=bucket_name)

    try:
        store = S3Store(
            bucket=bucket_name,
            prefix="lakehouse-test",
            client=client,
        )

        # 1. Complete run with manifest
        run_1_files = {
            "population.parquet": b"PAR1_test_bytes",
            "_manifest.json": b'{"status": "ok", "run_id": "run_1"}',
        }
        run_1_uri = store.write_run(
            "raw/worldbank/population/retrieved_at=20261014T100000Z",
            run_1_files,
        )
        assert (
            run_1_uri
            == f"s3://{bucket_name}/lakehouse-test/raw/worldbank/population/retrieved_at=20261014T100000Z"
        )
        assert store.exists("raw/worldbank/population/retrieved_at=20261014T100000Z")
        assert (
            store.read_bytes(
                "raw/worldbank/population/retrieved_at=20261014T100000Z/population.parquet"
            )
            == b"PAR1_test_bytes"
        )

        # 2. Incomplete run (crash before manifest)
        client.put_object(
            Bucket=bucket_name,
            Key="lakehouse-test/raw/worldbank/population/retrieved_at=20261014T110000Z/partial.parquet",
            Body=b"corrupted_or_partial",
        )

        # 3. Verify store lists only the valid committed run
        runs = store.list_runs("raw/worldbank/population")
        assert runs == ["retrieved_at=20261014T100000Z"]
        assert "retrieved_at=20261014T110000Z" not in runs

    finally:
        # Cleanup test bucket
        resp = client.list_objects_v2(Bucket=bucket_name)
        for obj in resp.get("Contents", []):
            client.delete_object(Bucket=bucket_name, Key=obj["Key"])
        client.delete_bucket(Bucket=bucket_name)
