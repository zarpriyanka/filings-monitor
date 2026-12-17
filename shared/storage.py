"""S3 access for raw pages.

boto3 reads AWS_ENDPOINT_URL itself, so the same code talks to the local
stand-in under Docker Compose and to real S3 on AWS.
"""

import os

import boto3
from botocore.exceptions import ClientError

RAW_PREFIX = "raw/sec/"


def raw_key(release_number: str) -> str:
    return f"{RAW_PREFIX}{release_number}.html"


class RawPageStore:
    def __init__(self, bucket: str):
        self.bucket = bucket
        self.s3 = boto3.client("s3")

    def ensure_local_bucket(self) -> None:
        """Create the bucket on the local stand-in. On AWS it must already exist."""
        if os.environ.get("AWS_ENDPOINT_URL"):
            self.s3.create_bucket(Bucket=self.bucket)

    def exists(self, key: str) -> bool:
        try:
            self.s3.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError as err:
            if err.response["Error"]["Code"] in ("404", "NoSuchKey"):
                return False
            raise

    def save(self, key: str, html: str, metadata: dict[str, str]) -> None:
        self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=html.encode("utf-8"),
            ContentType="text/html; charset=utf-8",
            Metadata=metadata,
        )

    def load(self, key: str) -> tuple[str, dict[str, str]]:
        obj = self.s3.get_object(Bucket=self.bucket, Key=key)
        return obj["Body"].read().decode("utf-8"), obj["Metadata"]

    def list_keys(self) -> list[str]:
        pages = self.s3.get_paginator("list_objects_v2").paginate(
            Bucket=self.bucket, Prefix=RAW_PREFIX
        )
        return [item["Key"] for page in pages for item in page.get("Contents", [])]
