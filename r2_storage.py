import os
from dotenv import load_dotenv
load_dotenv()
import boto3
from botocore.exceptions import ClientError

IS_PROD = os.getenv("IS_PROD", "false").strip().lower() == "true"
DB_FILE = "NISM_Mock.db"
R2_KEY = os.getenv("R2_KEY")

R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID")
R2_ACCESS_KEY = os.getenv("R2_ACCESS_KEY")
R2_SECRET_KEY = os.getenv("R2_SECRET_KEY")
R2_BUCKET_NAME = os.getenv("R2_BUCKET_NAME")


def _get_r2_client():
    if not all([R2_ACCOUNT_ID, R2_ACCESS_KEY, R2_SECRET_KEY, R2_BUCKET_NAME, R2_KEY]):
        raise ValueError("R2 credentials or key are not set")
    return boto3.client(
        's3',
        endpoint_url=f"https://{R2_ACCOUNT_ID}.r2.cloudflarestorage.com",
        aws_access_key_id=R2_ACCESS_KEY,
        aws_secret_access_key=R2_SECRET_KEY,
    )


def backup_db():
    if not IS_PROD:
        print("Dev mode — skipping R2 backup.")
        return
    s3 = _get_r2_client()
    s3.upload_file(DB_FILE, R2_BUCKET_NAME, R2_KEY)
    print("Backup uploaded to R2.")


def restore_db():
    if not IS_PROD:
        print("Dev mode — skipping R2 restore.")
        return
    s3 = _get_r2_client()
    try:
        s3.download_file(R2_BUCKET_NAME, R2_KEY, DB_FILE)
        print("Restored DB from R2.")
    except ClientError as e:
        if e.response['Error']['Code'] == '404':
            print("No backup found on R2 — starting fresh.")
        else:
            raise