"""
Lambda-Thumbnail Function
-------------------------
This Lambda function is automatically triggered when an image is uploaded to S3 (images/).
It generates a thumbnail (width = 200 px), stores it in S3 (thumbnails/).
No database update is performed.
"""

import json
import boto3
import cv2
import numpy as np
import urllib.parse
import os
from io import BytesIO

# Initialize S3 client
s3_client = boto3.client("s3")

# Read target bucket from environment variable (defaults to None if not configured)
TARGET_BUCKET = os.environ.get("THUMBNAIL_BUCKET")

def lambda_handler(event, context):
    print("Event Received:", json.dumps(event))
    print(f"THUMBNAIL_BUCKET environment variable: {TARGET_BUCKET}")

    # Iterate through all records in S3 event
    for record in event["Records"]:
        try:
            # 1. Read source bucket and key
            sns_msg = json.loads(record["Sns"]["Message"])
            s3_info = sns_msg["Records"][0]["s3"]
            src_bucket = s3_info["bucket"]["name"]
            object_key = urllib.parse.unquote_plus(s3_info["object"]["key"])
            print(f"Processing file: s3://{src_bucket}/{object_key}")

            # 2. Only process PNG/JPG/JPEG files under images/ prefix
            if not object_key.lower().startswith("images/"):
                print("Not in images/ path. Skipping.")
                continue

            if not object_key.lower().endswith((".png", ".jpg", ".jpeg")):
                print("Not an image file. Skipping.")
                continue

            # 3. Download original image to memory
            response = s3_client.get_object(Bucket=src_bucket, Key=object_key)
            image_bytes = response["Body"].read()

            # 4. Load binary data into OpenCV format
            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                print(f"Failed to decode image: {object_key}")
                continue

            # 5. Proportional resize with fixed width of 200 px
            THUMB_WIDTH = 200
            height, width = img.shape[:2]
            scale = THUMB_WIDTH / float(width)
            new_size = (THUMB_WIDTH, int(height * scale))
            thumb = cv2.resize(img, new_size, interpolation=cv2.INTER_AREA)

            # 6. Encode thumbnail as JPEG and put into BytesIO
            success, buffer = cv2.imencode(".jpg", thumb)
            if not success:
                print(f"Failed to encode thumbnail for {object_key}")
                continue
            thumb_bytes = BytesIO(buffer.tobytes())

            # 7. Construct thumbnail filename: <original_basename>-thumb<extension>
            base_name = os.path.basename(object_key)      # e.g., "crows_2.jpg"
            name, ext = os.path.splitext(base_name)       # name="crows_2", ext=".jpg"
            thumb_name = f"{name}-thumb{ext}"              # "crows_2-thumb.jpg"
            thumbnail_key = f"thumbnails/{thumb_name}"
            print(f"Saving thumbnail to: {thumbnail_key}")

            # 8. Determine target bucket: prioritize environment variable, otherwise use original image bucket
            dest_bucket = TARGET_BUCKET if TARGET_BUCKET else src_bucket
            print(f"Target bucket: {dest_bucket}")

            # 9. Upload thumbnail to S3
            try:
                s3_client.put_object(
                    Bucket=dest_bucket,
                    Key=thumbnail_key,
                    Body=thumb_bytes.getvalue(),
                    ContentType="image/jpeg",
                )
                print(f"Thumbnail uploaded successfully to s3://{dest_bucket}/{thumbnail_key}")
            except Exception as upload_error:
                print(f"Failed to upload to S3: {upload_error}")
                print(f"Target bucket: {dest_bucket}")
                print(f"Target key: {thumbnail_key}")
                print(f"Thumbnail size: {len(thumb_bytes.getvalue())} bytes")
                raise upload_error

        except Exception as e:
            # Catch and log exceptions during single record processing, continue with next record
            try:
                sns_msg = json.loads(record["Sns"]["Message"])
                s3_info = sns_msg["Records"][0]["s3"]
                error_key = s3_info["object"]["key"]
            except:
                error_key = "unknown"
            print(f"Error processing {error_key}: {e}")
            continue

    # Return success response
    return {"statusCode": 200, "body": json.dumps("Thumbnail processing complete!")}
