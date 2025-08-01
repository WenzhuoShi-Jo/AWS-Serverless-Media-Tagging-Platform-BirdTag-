"""
utilities/s3_utils.py

Helper functions for S3 download and DynamoDB write operations.
"""

import logging
import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def download_from_s3(s3_client, bucket: str, key: str, local_path: str):
    """
    Download an object from S3 to a local file path.
    Raises an exception if the download fails.
    """
    try:
        s3_client.download_file(bucket, key, local_path)
        logger.info(f"Downloaded to local path: {local_path}")
    except ClientError as e:
        logger.error(f"S3 download failed: {e}")
        raise

def write_metadata_to_dynamodb(table, item: dict):
    """
    Write the given item (dict) into the specified DynamoDB table.
    Raises an exception if the write fails.
    """
    try:
        table.put_item(Item=item)
        logger.info("Successfully wrote item to DynamoDB")
    except ClientError as e:
        logger.error(f"Failed to write to DynamoDB: {e}")
        raise