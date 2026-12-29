import os
import shutil
import subprocess
from networksecurity.logging.logger import logging


class S3Sync:
    @staticmethod
    def _aws_configured() -> bool:
        if shutil.which("aws") is None:
            return False
        has_env_creds = bool(os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"))
        has_shared_creds = os.path.exists(os.path.expanduser("~/.aws/credentials"))
        return has_env_creds or has_shared_creds

    def sync_folder_to_s3(self, folder, aws_bucket_url):
        if not self._aws_configured():
            logging.warning(f"AWS CLI or credentials not configured; skipping S3 sync to {aws_bucket_url}.")
            return
        try:
            subprocess.run(["aws", "s3", "sync", folder, aws_bucket_url], check=True)
            logging.info(f"Synced {folder} -> {aws_bucket_url}")
        except Exception as exc:
            logging.warning(f"S3 sync to {aws_bucket_url} failed ({exc}); continuing locally.")

    def sync_folder_from_s3(self, folder, aws_bucket_url):
        if not self._aws_configured():
            logging.warning(f"AWS CLI or credentials not configured; skipping S3 sync from {aws_bucket_url}.")
            return
        try:
            subprocess.run(["aws", "s3", "sync", aws_bucket_url, folder], check=True)
            logging.info(f"Synced {aws_bucket_url} -> {folder}")
        except Exception as exc:
            logging.warning(f"S3 sync from {aws_bucket_url} failed ({exc}); continuing locally.")
