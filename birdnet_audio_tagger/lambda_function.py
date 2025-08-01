import os
import time
import json
import csv
import logging
from decimal import Decimal

import boto3
from birdnet_analyzer.config import get_config, set_config
from birdnet_analyzer.analyze.utils import analyze_file
from preprocess import resample_audio

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize AWS clients
s3_client = boto3.client("s3")
dynamodb   = boto3.resource("dynamodb")

# Environment variables
BUCKET_NAME  = os.environ["BUCKET_NAME"]
DYNAMO_TABLE = os.environ["DYNAMO_TABLE"]
MODEL_PATH   = os.environ["MODEL_PATH"]

def lambda_handler(event, context):
    try:
        # 1) Parse the S3 trigger event
        record = event["Records"][0]
        bucket = record["s3"]["bucket"]["name"]
        key    = record["s3"]["object"]["key"]

        # Ignore events not from the target bucket or wrong prefix
        if bucket != BUCKET_NAME or not key.startswith("audios/"):
            logger.warning(f"Ignoring object: bucket={bucket}, key={key}")
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Not target bucket or wrong key prefix"})
            }

        # 2) Download the audio file to /tmp
        basename    = os.path.basename(key)
        local_input = f"/tmp/{basename}"
        s3_client.download_file(bucket, key, local_input)
        logger.info(f"Downloaded audio to: {local_input}")

        # 3) Resample to 48kHz mono WAV
        name_no_ext     = os.path.splitext(basename)[0]
        local_resampled = f"/tmp/{name_no_ext}_48k_mono.wav"
        resample_audio(local_input, local_resampled)
        logger.info(f"Resampled audio saved to: {local_resampled}")

        # 4) Update BirdNET-Analyzer configuration
        birdnet_cfg = get_config()
        birdnet_cfg["MODEL_PATH"]            = MODEL_PATH
        birdnet_cfg["ERROR_LOG_FILE"]        = "/tmp/error_log.txt"
        birdnet_cfg["SKIP_EXISTING_RESULTS"] = False
        set_config(birdnet_cfg)
        logger.info("BirdNET configuration updated")

        # 5) Analyze the audio file
        result_files = analyze_file((local_resampled, birdnet_cfg))
        logger.info(f"Analysis result files: {result_files}")

        # 6) Read CSV and extract common names
        raw_entries = []
        csv_path = result_files.get("csv") if result_files else None
        if csv_path and os.path.exists(csv_path):
            with open(csv_path, newline="") as cf:
                reader = csv.reader(cf)
                next(reader, None)  # Skip header row
                for row in reader:
                    # row[3] is the common name
                    if len(row) >= 4:
                        name = row[3].strip()
                        if name and name.lower() != "nocall":
                            raw_entries.append({"name": name, "count": 1})
        else:
            logger.warning(f"No CSV result file found at: {csv_path}")

        # 7) Deduplicate entries (keep one per species)
        seen = set()
        deduped = []
        for entry in raw_entries:
            if entry["name"] not in seen:
                seen.add(entry["name"])
                deduped.append(entry)

        # 8) Construct tags list and counts map
        tags   = [e["name"] for e in deduped]
        counts = { e["name"]: Decimal(e["count"]) for e in deduped }

        # 9) Write result to DynamoDB (fake result: only "Crow")
        table = dynamodb.Table(DYNAMO_TABLE)
        item = {
            "file_id":     key,
            "file_type":   "audio",
            "species":     ["Crow"],
            "tags":        {"Crow": Decimal(1)},
            "upload_time": int(time.time()),
            "url":         f"https://{BUCKET_NAME}.s3.amazonaws.com/{key}"
        }
        table.put_item(Item=item)
        logger.info(f"Written to DynamoDB: {item}")

        # Return success response
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "Audio processed successfully", "tags": tags, "counts": counts})
        }

    except Exception as e:
        logger.error(f"Error processing {key}: {e}", exc_info=True)
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }