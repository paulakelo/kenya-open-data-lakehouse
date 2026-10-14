"""Unit tests for LakeStore abstraction, LocalStore, and S3Store using moto."""

from pathlib import Path

import boto3
from moto import mock_aws

from kenya_lakehouse.storage import LocalStore, S3Store, get_store


def test_local_store_write_read_and_list(tmp_path: Path) -> None:
    store = LocalStore(tmp_path)
    files = {
        "file1.txt": b"content 1",
        "file2.parquet": b"parquet binary",
        "_manifest.json": b'{"status": "ok"}',
    }

    run_uri = store.write_run("raw/knbs/test/retrieved_at=20261014T100000Z", files)
    assert Path(run_uri).is_dir()
    assert store.exists("raw/knbs/test/retrieved_at=20261014T100000Z")
    assert store.exists("raw/knbs/test/retrieved_at=20261014T100000Z/file1.txt")
    assert store.read_bytes("raw/knbs/test/retrieved_at=20261014T100000Z/file1.txt") == b"content 1"

    runs = store.list_runs("raw/knbs/test")
    assert runs == ["retrieved_at=20261014T100000Z"]


def test_local_store_ignores_incomplete_run_without_manifest(tmp_path: Path) -> None:
    store = LocalStore(tmp_path)
    # Complete run
    store.write_run(
        "raw/knbs/test/retrieved_at=20261014T100000Z",
        {"data.csv": b"1,2,3", "_manifest.json": b"{}"},
    )

    # Incomplete run (crash before manifest)
    incomplete_dir = tmp_path / "raw/knbs/test/retrieved_at=20261014T110000Z"
    incomplete_dir.mkdir(parents=True)
    (incomplete_dir / "data.csv").write_bytes(b"partial")

    runs = store.list_runs("raw/knbs/test")
    assert runs == ["retrieved_at=20261014T100000Z"]
    assert "retrieved_at=20261014T110000Z" not in runs


@mock_aws
def test_s3_store_manifest_last_pattern() -> None:
    client = boto3.client("s3", region_name="eu-west-1")
    client.create_bucket(
        Bucket="kenya-lakehouse-test",
        CreateBucketConfiguration={"LocationConstraint": "eu-west-1"},
    )

    store = S3Store(bucket="kenya-lakehouse-test", prefix="lakehouse", client=client)

    files = {
        "dataset.json": b'{"key": "value"}',
        "_manifest.json": b'{"status": "complete"}',
    }
    run_uri = store.write_run("raw/worldbank/kenya/retrieved_at=20261014T120000Z", files)
    assert (
        run_uri
        == "s3://kenya-lakehouse-test/lakehouse/raw/worldbank/kenya/retrieved_at=20261014T120000Z"
    )

    assert store.exists("raw/worldbank/kenya/retrieved_at=20261014T120000Z")
    assert (
        store.read_bytes("raw/worldbank/kenya/retrieved_at=20261014T120000Z/dataset.json")
        == b'{"key": "value"}'
    )

    runs = store.list_runs("raw/worldbank/kenya")
    assert runs == ["retrieved_at=20261014T120000Z"]


@mock_aws
def test_s3_store_failure_injection_crash_before_manifest() -> None:
    client = boto3.client("s3", region_name="eu-west-1")
    client.create_bucket(
        Bucket="kenya-lakehouse-test",
        CreateBucketConfiguration={"LocationConstraint": "eu-west-1"},
    )

    store = S3Store(bucket="kenya-lakehouse-test", prefix="lakehouse", client=client)

    # 1. Successful run 1
    store.write_run(
        "raw/worldbank/kenya/retrieved_at=20261014T100000Z",
        {"data.json": b"valid", "_manifest.json": b"{}"},
    )

    # 2. Crash simulation during run 2: data uploaded, but crash before _manifest.json
    client.put_object(
        Bucket="kenya-lakehouse-test",
        Key="lakehouse/raw/worldbank/kenya/retrieved_at=20261014T110000Z/data.json",
        Body=b"partial data from interrupted worker",
    )

    # 3. Verify reader only sees run 1
    runs = store.list_runs("raw/worldbank/kenya")
    assert runs == ["retrieved_at=20261014T100000Z"]
    assert "retrieved_at=20261014T110000Z" not in runs


def test_factory_get_store_dispatch(tmp_path: Path) -> None:
    local_store = get_store(tmp_path)
    assert isinstance(local_store, LocalStore)

    s3_store = get_store("s3://my-bucket/lakehouse/data")
    assert isinstance(s3_store, S3Store)
    assert s3_store.bucket == "my-bucket"
    assert s3_store.prefix == "lakehouse/data"
