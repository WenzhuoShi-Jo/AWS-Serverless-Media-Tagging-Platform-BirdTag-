import json
import boto3

# Initialize DynamoDB resource and reference the table

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('BirdTagData') 

# Initialize S3 client and specify the bucket name
s3 = boto3.client('s3')
bucket_name = 'mbb-media-upload'      

def make_response(status_code, body_dict):
    """
    Create a standard HTTP response for API Gateway.

    Args:
        status_code (int): HTTP status code to return.
        body_dict (dict): A dictionary to be JSON-serialized as the response body.

    Returns:
        dict: A response object with headers and a JSON body.
    """
    return {
        "statusCode": status_code,
        "headers": {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "OPTIONS,POST,DELETE"
        },
        "body": json.dumps(body_dict)
    }

def extract_key_from_url(s3_url):
    

    
    return s3_url.split(".com/")[1]

def delete_s3_objects_with_thumbnail(file_key):
    """
    Delete both the main file and its corresponding thumbnail from S3.

    The thumbnail is assumed to live under "thumbnails/" and have the same base filename
    with "-thumb" appended before the file extension.

    Args:
        file_key (str): The key of the main file in S3 (e.g., "uploads/myimage.jpg").

    Returns:
        tuple:
            - deleted_main (bool): True if the main object deletion was attempted successfully.
            - deleted_thumb (bool or None): True if thumbnail deletion succeeded,
              False if it failed, or None if no thumbnail key was constructed.
    """
    deleted_main = False
    try:
        # Attempt to delete the main object
        s3.delete_object(Bucket=bucket_name, Key=file_key)
        deleted_main = True
    except Exception as e:
        print(f"Failed to delete from S3: {str(e)}")

    # Determine thumbnail key based on the main file's key
    deleted_thumb = None
    import os
    dirname, filename = os.path.split(file_key)
    if '.' in filename:
        # Insert '-thumb' before the file extension
        dot_idx = filename.rfind('.')
        thumb_filename = f"{filename[:dot_idx]}-thumb{filename[dot_idx:]}"
        thumb_key = f"thumbnails/{thumb_filename}"
        try:
            # Attempt to delete the thumbnail object
            s3.delete_object(Bucket=bucket_name, Key=thumb_key)
            deleted_thumb = True
        except Exception as e:
            print(f"Failed to delete thumbnail from S3: {str(e)}")
            deleted_thumb = False
    return deleted_main, deleted_thumb

def lambda_handler(event, context):
    """
    AWS Lambda handler to delete media files (and associated thumbnails) based on URLs.

    Expects a JSON body with a "url" field: a list of file URLs to delete.

    For each URL:
      - Extract the S3 key.
      - Lookup the corresponding metadata entry in DynamoDB by URL.
      - Delete the file and thumbnail from S3.
      - Remove the metadata entry from DynamoDB if deletion succeeded.

    Args:
        event (dict): The event payload from API Gateway.
        context (LambdaContext): Metadata about the Lambda execution.

    Returns:
        dict: A formatted HTTP response via make_response().
    """
    try:
        # Validate that the incoming event has a body
        if "body" not in event:
            return make_response(400, {
                "error": "No 'body' in event!",
                "event": str(event)
            })

         # Parse the JSON body
        body = json.loads(event['body'])
        urls = body.get("url", [])

        results = []
        for url in urls:
            # 1. Extract the S3 key from the URL
            file_key = extract_key_from_url(url)
            full_url = f"https://{bucket_name}.s3.amazonaws.com/{file_key}"
            # 2. Query DynamoDB for an item matching this URL
            response = table.scan(
                FilterExpression='#u = :val',
                ExpressionAttributeNames={'#u': 'url'},
                ExpressionAttributeValues={':val': full_url}
            )
            items = response.get('Items', [])
            # If no metadata entry, record "not found" and continue
            if not items:
                results.append({"file_key": file_key, "status": "not found"})
                continue
            
            # We expect one matching item
            item = items[0]
            file_id = item['file_id']
            
            # 3. Delete objects from S3 (main + thumbnail)
            deleted_main, deleted_thumb = delete_s3_objects_with_thumbnail(file_key)
            if deleted_main:
                # 4. If main object deletion succeeded, remove the DynamoDB entry
                table.delete_item(Key={'file_id': file_id})
                results.append({
                    "file_key": file_key,
                    "status": "deleted from s3 & db",
                    "thumbnail_deleted": deleted_thumb
                })
            else:
                # Main deletion failed
                results.append({"file_key": file_key, "status": "s3 delete failed"})

        # Return aggregated results
        return make_response(200, {"results": results})
    except Exception as e:
        # Catch-all for unexpected errors
        return make_response(500, {"error": str(e)})
