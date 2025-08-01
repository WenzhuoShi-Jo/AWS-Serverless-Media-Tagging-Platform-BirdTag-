import boto3
import json

# Initialize SNS client
sns_client = boto3.client("sns")

# Tag to SNS Topic ARN mapping
TAG_TOPIC_ARN_MAP = {
    "Crows": "arn:aws:sns:us-east-1:903325409708:Crows",
    "Kingfisher": "arn:aws:sns:us-east-1:903325409708:Kingfisher",
    "Myna": "arn:aws:sns:us-east-1:903325409708:Myna",
    "Owl": "arn:aws:sns:us-east-1:903325409708:Owl",
    "Peacocks": "arn:aws:sns:us-east-1:903325409708:Peacocks",
    "Pigeon": "arn:aws:sns:us-east-1:903325409708:Pigeon",
    "Sparrow": "arn:aws:sns:us-east-1:903325409708:Sparrow",
}


def lambda_handler(event, context):
    """
    AWS Lambda handler function for subscribing an email to SNS topics
    based on selected bird tags.

    Parameters:
    event (dict): The event payload, typically from API Gateway (proxy integration).
    context (LambdaContext): The context in which the Lambda function is called.

    Returns:
    dict: A response dictionary with statusCode, body, and headers.
    """
    print("Event received:", json.dumps(event))

    # Parse body (for API Gateway proxy integration)
    if event.get("body"):
        try:
            body = json.loads(event["body"])
        except Exception as e:
            return {
                "statusCode": 400,
                "body": json.dumps({"message": "Invalid JSON in body."}),
                "headers": {
                    "Content-Type": "application/json",
                    "Access-Control-Allow-Origin": "*",
                },
            }
    else:
        body = event  # Support direct test event

    email = body.get("email")
    tags = body.get("tags", [])

    # Validate required email field
    if not email:
        return {
            "statusCode": 400,
            "body": json.dumps({"message": "Email is required."}),
            "headers": {
                "Content-Type": "application/json",
                "Access-Control-Allow-Origin": "*",
            },
        }

    subscribed_topics = []
    failed_topics = []

    # Subscribe email to each selected tag's SNS topic
    for tag in tags:
        topic_arn = TAG_TOPIC_ARN_MAP.get(tag)
        if topic_arn:
            try:
                response = sns_client.subscribe(
                    TopicArn=topic_arn, Protocol="email", Endpoint=email
                )
                print(f"Subscribed to {tag}: {response}")
                subscribed_topics.append(tag)
            except Exception as e:
                print(f"Failed to subscribe to {tag}: {str(e)}")
                failed_topics.append(tag)
        else:
            print(f"No topic ARN found for tag: {tag}")
            failed_topics.append(tag)

    # Construct response message
    message = f"Subscription request sent to {email} for topics: {subscribed_topics}."
    if failed_topics:
        message += f" Failed to subscribe to: {failed_topics}."

    return {
        "statusCode": 200,
        "body": json.dumps({"message": message}),
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
    }
