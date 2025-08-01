import json
import boto3

def lambda_handler(event, context):
    # Initialize DynamoDB resource and table
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table('BirdTagData')

    # Handle input: from API Gateway ('body') or direct event (for testing)
    if 'body' in event:
        body_str = event.get('body', '{}')
        body = json.loads(body_str)
    else:
        body = event

    # Determine search mode: 'species', 'counts', 'thumbnail', or 'filetags'
    mode = body.get('mode', 'species')

    # Scan the entire table (note: not efficient for large datasets)
    response = table.scan()
    items = response['Items']

    results = []

    # Search by tag counts: files must contain all specified tags and meet minimum counts (AND logic)
    if mode == 'counts':
        tags_with_counts = body.get('tags_with_counts', {})
        for item in items:
            item_tags = item.get('tags', {})  # item_tags is a dictionary: {tag: count}
            match = True
            for tag, count in tags_with_counts.items():
                # File must contain the tag and the count must be >= required count
                if str(tag) not in item_tags or int(item_tags[str(tag)]) < int(count):
                    match = False
                    break
            if match:
                url = get_return_url(item)
                results.append(url)

    # Search by species/tags: files must contain all specified tags (ignore counts)
    elif mode == 'species':
        tags = body.get('tags', [])
        for item in items:
            item_tags = item.get('tags', {})
            match = True
            for tag in tags:
                # File must contain this tag
                if str(tag) not in item_tags:
                    match = False
                    break
            if match:
                url = get_return_url(item)
                results.append(url)

    # Find original file URL by thumbnail URL
    elif mode == 'thumbnail':
        thumbnail_url = body.get('thumbnail_url', '')        
        found = False
        for item in items:            
            if item.get('thumbnail_url', '') == thumbnail_url:
                results.append(item.get('url', ''))
                found = True
        

    # Find all files with the same tags as a specified file_id
    elif mode == 'filetags':
        file_id = body.get('file_id', '')
        target_tags = []
        # First, find the file and extract its tags
        for item in items:
            if item.get('file_id', '') == file_id:
                target_tags = list(item.get('tags', {}).keys())
                break
        if not target_tags:
            # If file_id is not found, return 404
            return {
                'statusCode': 404,
                'body': json.dumps({
                    'error': 'File ID not found!',
                    'links': []
                }),
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                }
            }
        # Now, find all files containing all these tags
        for item in items:
            item_tags = item.get('tags', {})
            match = True
            for tag in target_tags:
                if str(tag) not in item_tags:
                    match = False
                    break
            if match:
                url = get_return_url(item)
                results.append(url)

    # Return the list of URLs as a JSON response
    return {
        'statusCode': 200,
        'body': json.dumps({
            'links': results
        }),
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*'
        }
    }

# Helper function: Return the thumbnail URL if the file is an image, otherwise the original file URL
def get_return_url(item):
    if item.get('file_type', '') == 'image':
        return item.get('thumbnail_url', '')
    else:
        return item.get('url', '')
