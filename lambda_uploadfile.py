import boto3
import json
import os
from botocore.exceptions import ClientError
import mimetypes


s3_client = boto3.client('s3')

def lambda_handler(event, context):
    bucket_name = os.environ.get('S3_BUCKET_NAME', 'mbb-media-upload')

    if 'body' in event:
        try:
            body = event['body']
            if isinstance(body, str):
                body = json.loads(body)
        except Exception as e:
            body = {}
        filename = body.get('filename')
        content_type = body.get('content-type')
    else:
        filename = event.get('filename')
        content_type = event.get('content-type')

    try:

        if not filename:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Filename is required'})
            }
       
        file_category = classify_file(filename, content_type)
        if not file_category:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Unsupported file type'})
            }
        file_key = f"{file_category}/{filename}"
        presigned_url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': bucket_name,
                'Key': file_key,
                'ContentType': content_type or 'application/octet-stream'
            },
            ExpiresIn=3600
        )
        return {
            'statusCode': 200,
            headers: {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Content-Type,Authorization",
                "Access-Control-Allow-Methods": "OPTIONS,POST,GET"
            },
            'body': json.dumps({
                'url': presigned_url,
                'key': file_key,
                'category': file_category
            })
        }
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }


def classify_file(filename, content_type):

    extension_mapping = {
        # image
        'images': ['.jpg', '.jpeg', '.png'],
        # video
        'videos': ['.mp4'],
        # audio
        'audios': ['.mp3', '.wav']
    }

    mime_mapping = {
        # image
        'images': ['image/jpeg', 'image/png', 'image/gif', 'image/bmp', 
                  'image/tiff', 'image/svg+xml', 'image/webp'],
        # video
        'videos': ['video/mp4', 'video/avi', 'video/quicktime', 'video/x-msvideo',
                  'video/x-flv', 'video/webm', 'video/x-matroska'],
        # audio
        'audios': ['audio/mpeg', 'audio/wav', 'audio/flac', 'audio/aac',
                 'audio/ogg', 'audio/x-ms-wma', 'audio/mp4']
    }
    if content_type:
        for category, mime_types in mime_mapping.items():
            if content_type in mime_types:
                return category
            


    file_ext = os.path.splitext(filename)[1].lower()
    for category, extension in extension_mapping.items():
        if file_ext in extension:
            return category


    return None


def get_file_info(filename, content_type):
    category = classify_file(filename, content_type)
    file_ext = os.path.splitext(filename)[1].lower()

    return {
        'category': category,
        'extension': file_ext,
        'mime_type': content_type,
        'is_supported': category is not None
    }
