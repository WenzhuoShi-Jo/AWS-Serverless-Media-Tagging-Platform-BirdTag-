import boto3
import os
import tempfile
import json
import time
from birds_detection import image_prediction, video_prediction

def lambda_handler(event, context):
    """
    AWS Lambda function to process S3 event notifications for bird species detection in images and videos.

    This function supports:
      - Processing S3 events (either via SNS or direct S3 triggers).
      - Downloading the file from S3 (image or video).
      - Running prediction (image or video).
      - Writing detection results and metadata to DynamoDB.
      - Returning a summary of the operation.

    Args:
        event (dict): The event payload from AWS Lambda.
        context (LambdaContext): Lambda context runtime methods and attributes.

    Returns:
        dict: HTTP response containing status, detected tags/species, and thumbnail if applicable.
    """
    print("EVENT:", json.dumps(event))  # Debug: print incoming event
    
    # Initialize AWS resources
    dynamodb = boto3.resource('dynamodb')
    s3_client = boto3.client('s3')
    table = dynamodb.Table(os.environ['DDB_TABLE'])

    try:
        # Detect if event is from SNS (common pattern for S3 notifications via SNS)
        if 'Sns' in event['Records'][0]:
            # Extract SNS message
            sns_message = json.loads(event['Records'][0]['Sns']['Message'])
            
            # Ignore S3 test events
            if sns_message.get('Event') == 's3:TestEvent':
                print("This is a test event, skipping processing")
                return {
                    "statusCode": 200,
                    "body": json.dumps({"message": "Test event received and ignored"})
                }
            
            # Extract S3 bucket and key from SNS message
            bucket = sns_message['Records'][0]['s3']['bucket']['name']
            s3_key = sns_message['Records'][0]['s3']['object']['key']
        else:
            # Direct S3 event (no SNS wrapper)
            record = event['Records'][0]['s3']
            bucket = record['bucket']['name'] 
            s3_key = record['object']['key']
            
    except (KeyError, json.JSONDecodeError, IndexError) as e:
        # Handle cases where the event does not match expected format
        print(f"Error parsing event: {e}")
        return {
            "statusCode": 400,
            "body": json.dumps({"error": f"Invalid event format: {str(e)}"})
        }
    
    print("BUCKET:", bucket, "S3_KEY:", s3_key)

    # Parse file extension and determine file type
    filename = os.path.basename(s3_key) 
    file_ext = os.path.splitext(filename)[1].lower() 
    file_type = get_file_type(file_ext)
    print("File type:", file_type)

    # Use temporary directory for file processing
    with tempfile.TemporaryDirectory() as tmpdirname:
        local_file = os.path.join(tmpdirname, filename)
        s3_client.download_file(bucket, s3_key, local_file)  # Download S3 object to temp file
        
        tag_result = {"species": [], "tags": {}}
        thumbnail_url = None

        if file_type == 'image':
            # Run bird species detection on image
            species_counts = image_prediction(local_file)
            tag_result["tags"] = species_counts
            tag_result["species"] = list(species_counts.keys())

            # Generate thumbnail filename and S3 key
            base_name = os.path.splitext(filename)[0]
            file_extension = os.path.splitext(filename)[1]
            thumbnail_filename = f"{base_name}-thumb{file_extension}"
            thumbnail_key = s3_key.replace('images/', 'thumbnails/').replace(filename, thumbnail_filename)
            thumbnail_url = f"https://{bucket}.s3.amazonaws.com/{thumbnail_key}"

        elif file_type == 'video':
            # Run bird species detection on video
            species_max_counts = video_prediction(local_file)
            tag_result["tags"] = species_max_counts
            tag_result["species"] = list(species_max_counts.keys())
            thumbnail_url = None  # Not implemented for videos

        elif file_type == 'audio':
            # Ignore audio files (handled elsewhere)
            print("Audio file, ignored")
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "Audio file ignored. Handled by another Lambda."})
            }
        
        elif file_type == 'unsupported':
            # Unsupported file types
            print("Unsupported file type:", file_ext)
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Unsupported file type"})
            }

        # Prepare metadata item to store in DynamoDB
        item = {
            "file_id": s3_key,
            "file_type": file_type,
            "tags": tag_result["tags"],
            "species": tag_result["species"],
            "url": f"https://{bucket}.s3.amazonaws.com/{s3_key}",
            "thumbnail_url": thumbnail_url,
            "upload_time": int(time.time())
        }
        print("Try to write to DynamoDB, item:", json.dumps(item))
        try:
            res = table.put_item(Item=item)
            print("DynamoDB put_item response:", res)
        except Exception as e:
            print("DynamoDB put_item error:", str(e))
            return {
                "statusCode": 500,
                "body": json.dumps({"error": f"Failed to save to DynamoDB: {str(e)}"})
            }

    # Successful response
    return {
        "statusCode": 200,
        "body": json.dumps({
            "message": "Detection and DynamoDB write completed",
            "file_id": s3_key,
            "tags": tag_result["tags"],
            "species": tag_result["species"],
            "thumbnail_url": thumbnail_url
        })
    }

def get_file_type(ext):
    """
    Helper function to determine the file type based on extension.

    Args:
        ext (str): The file extension (including the dot, e.g. '.jpg').

    Returns:
        str: One of 'image', 'video', 'audio', or 'unsupported'.
    """
    if ext in ['.jpg', '.jpeg', '.png']:
        return 'image'
    elif ext in ['.mp4', '.avi', '.mov']:
        return 'video'
    elif ext in ['.mp3', '.wav']:
        return 'audio'
    else:
        return 'unsupported'
