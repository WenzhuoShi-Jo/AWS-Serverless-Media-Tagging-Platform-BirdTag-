import json
import boto3
from decimal import Decimal

# Initialize AWS services
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('BirdTagData')  # Replace with your table name
bucket_name = 'mbb-media-upload' 

def make_response(status_code, body_dict):
    return {
        "statusCode": status_code,
        "headers": {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "OPTIONS,POST,GET"
        },
        "body": json.dumps(body_dict, default=default_converter)
    }

def lambda_handler(event, context):
    print("==== DEBUG EVENT ====")
    print(event)
    if "body" not in event:
        return make_response(400, {
            "error": "No 'body' in event!",
            "event": str(event)
        })

    try:
        body = json.loads(event['body'])
        urls = body.get("url", [])
        operation = int(body.get("operation"))
        tag_list = body.get("tags", [])

        results = []
        for url in urls:
            key = extract_key_from_url(url)
            result = process_tag_update(key, operation, tag_list)
            results.append(result)

        return make_response(200, {"results": results})
    except Exception as e:
        return make_response(500, {"error": str(e)})

def extract_key_from_url(s3_url):
    """
    Extract the S3 object key from full URL.
    """
    try:
        return s3_url.split(".com/")[1]
    except Exception:
        raise ValueError(f"URL format error: {s3_url}")

def default_converter(o):
    if isinstance(o, Decimal):
        return float(o) if o % 1 else int(o)
    raise TypeError

def process_tag_update(file_key, operation, tag_list):
    try:
        full_url = f"https://{bucket_name}.s3.amazonaws.com/{file_key}"
        print("Looking for url =", full_url)

        try:
            response = table.scan(
                FilterExpression='#u = :val',
                ExpressionAttributeNames={'#u': 'url'},
                ExpressionAttributeValues={':val': full_url}
            )
        except Exception as e:
            return {"file_key": file_key, "status": "error", "message": str(e)}

        items = response.get('Items', [])
        if not items:
            return {"file_key": file_key, "status": "not found"}

        item = items[0]
        file_id = item['file_id']
        tags = item.get("tags", {})

        # Add tags
        if operation == 1:
            for t in tag_list:
                name, count = t.split(",")
                name = name.strip().capitalize()
                count = int(count)
                tags[name] = tags.get(name, 0) + count

            table.update_item(
                Key={'file_id': file_id},
                UpdateExpression="SET tags = :val1",
                ExpressionAttributeValues={":val1": tags}
            )
            return {"file_key": file_key, "status": "updated", "tags": tags}

        # Remove tags
        elif operation == 0:
            for t in tag_list:
                name, count = t.split(",")
                name = name.strip().capitalize()
                count = int(count)
                if name in tags:
                    tags[name] -= count
                    if tags[name] <= 0:
                        del tags[name]

            table.update_item(
                Key={'file_id': file_id},
                UpdateExpression="SET tags = :val1",
                ExpressionAttributeValues={":val1": tags}
            )
            return {"file_key": file_key, "status": "updated", "tags": tags}

    except Exception as e:
        return {"file_key": file_key, "status": "error", "message": str(e)}
