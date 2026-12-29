import os
import shutil
import subprocess
from urllib.parse import urlparse
from dotenv import load_dotenv
from networksecurity.logging.logger import logging

load_dotenv()

try:
    import boto3
except ImportError:
    boto3 = None


class S3Sync:
    @staticmethod
    def _aws_creds_available() -> bool:
        has_env_creds = bool(os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"))
        has_shared_creds = os.path.exists(os.path.expanduser("~/.aws/credentials"))
        return has_env_creds or has_shared_creds

    @staticmethod
    def _parse_s3_url(aws_bucket_url: str):
        parsed = urlparse(aws_bucket_url)
        return parsed.netloc, parsed.path.lstrip("/")

    def sync_folder_to_s3(self, folder, aws_bucket_url):
        if not self._aws_creds_available():
            logging.warning(f"AWS credentials not configured; skipping S3 sync to {aws_bucket_url}.")
            return

        bucket, prefix = self._parse_s3_url(aws_bucket_url)
        if boto3 is not None:
            try:
                s3 = boto3.client(
                    "s3",
                    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
                    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
                    region_name=os.getenv("AWS_REGION", "us-east-1"),
                )
                s3.head_bucket(Bucket=bucket)
                for root, _, files in os.walk(folder):
                    for file in files:
                        local_path = os.path.join(root, file)
                        rel_path = os.path.relpath(local_path, folder).replace("\\", "/")
                        s3_key = f"{prefix.rstrip('/')}/{rel_path}".lstrip("/")
                        s3.upload_file(local_path, bucket, s3_key)
                logging.info(f"Synced {folder} -> {aws_bucket_url} via boto3")
                return
            except Exception as exc:
                logging.warning(f"S3 sync to {aws_bucket_url} skipped ({exc}).")
                return

        if shutil.which("aws") is None:
            logging.warning(f"Neither boto3 nor aws CLI available; skipping S3 sync to {aws_bucket_url}.")
            return
        try:
            subprocess.run(["aws", "s3", "sync", folder, aws_bucket_url], check=True)
            logging.info(f"Synced {folder} -> {aws_bucket_url}")
        except Exception as exc:
            logging.warning(f"S3 sync to {aws_bucket_url} failed ({exc}); continuing locally.")

    def sync_folder_from_s3(self, folder, aws_bucket_url):
        if not self._aws_creds_available() or shutil.which("aws") is None:
            logging.warning(f"AWS CLI or credentials not configured; skipping S3 sync from {aws_bucket_url}.")
            return
        try:
            subprocess.run(["aws", "s3", "sync", aws_bucket_url, folder], check=True)
            logging.info(f"Synced {aws_bucket_url} -> {folder}")
        except Exception as exc:
            logging.warning(f"S3 sync from {aws_bucket_url} failed ({exc}); continuing locally.")
