import json
import boto3
import datetime

# Initialize SNS client
sns_client = boto3.client("sns")

# Tag to SNS Topic ARN mapping
TAG_TOPIC_ARN_MAP = {
    "Kingfisher": "arn:aws:sns:us-east-1:903325409708:Kingfisher",
    "Myna": "arn:aws:sns:us-east-1:903325409708:Myna",
    "Owl": "arn:aws:sns:us-east-1:903325409708:Owl",
    "Peacocks": "arn:aws:sns:us-east-1:903325409708:Peacocks",
    "Pigeon": "arn:aws:sns:us-east-1:903325409708:Pigeon",
    "Sparrow": "arn:aws:sns:us-east-1:903325409708:Sparrow",
    "Crow": "arn:aws:sns:us-east-1:903325409708:Crows",  # Map "Crow" to "Crows"
}


def lambda_handler(event, context):
    """
    AWS Lambda handler function for processing DynamoDB stream events
    and sending SNS notifications based on detected bird tags.

    Parameters:
    event (dict): The event payload from DynamoDB Stream (INSERT or MODIFY events).
    context (LambdaContext): The context in which the function is called.

    Returns:
    dict: A response dictionary with statusCode and body.
    """
    # Log the incoming event
    print("Event received:", json.dumps(event))

    for record in event["Records"]:
        event_name = record["eventName"]
        print(f"Processing event: {event_name}")

        # Only handle INSERT or MODIFY events
        if event_name not in ["INSERT", "MODIFY"]:
            continue

        new_image = record["dynamodb"].get("NewImage", {})

        # Extract fields
        file_id = new_image.get("file_id", {}).get("S", "Unknown")
        tags_map = new_image.get("tags", {}).get("M", {})
        detected_tags = list(tags_map.keys())
        thumbnail_url = new_image.get("thumbnail_url", {}).get("S", "N/A")
        full_url = new_image.get("url", {}).get("S", "N/A")

        print(f"Detected tags: {detected_tags}")

        published_tags = []
        failed_tags = []

        # Publish notification for each detected tag
        for tag in detected_tags:
            topic_arn = TAG_TOPIC_ARN_MAP.get(tag)
            if topic_arn:
                try:
                    timestamp = datetime.datetime.utcnow().strftime(
                        "%Y-%m-%d %H:%M:%S UTC"
                    )

                    message = f"""
[BirdTag Notification] 🎉

Target bird detected: {tag}

Timestamp: {timestamp}
File ID: {file_id}

Thumbnail URL: {thumbnail_url}
Full Image / Video URL: {full_url}

This is an automated message from the BirdTag System.
"""
                    response = sns_client.publish(
                        TopicArn=topic_arn,
                        Message=message,
                        Subject=f"[BirdTag] {tag} Detected!",
                    )
                    print(f"SNS Publish Response for {tag}:", response)
                    published_tags.append(tag)
                except Exception as e:
                    print(f"Failed to publish to {tag}: {str(e)}")
                    failed_tags.append(tag)
            else:
                print(f"No SNS topic configured for tag: {tag}")
                failed_tags.append(tag)

        print(f"Publish Summary - Success: {published_tags}, Failed: {failed_tags}")

    return {"statusCode": 200, "body": json.dumps("Stream processing complete.")}
