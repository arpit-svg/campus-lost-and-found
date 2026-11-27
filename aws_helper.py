# aws_helper.py
# All the code that talks to AWS is in this file.
#   - DynamoDB  -> stores users, lost/found items and messages
#   - S3        -> stores the uploaded item images
#
# boto3 automatically picks up AWS credentials:
#   - on your laptop: from "aws configure" or the .env file
#   - on Elastic Beanstalk: from the IAM role attached to the EC2 instance

import uuid

import boto3
from boto3.dynamodb.conditions import Attr, Key

import config

dynamodb = boto3.resource("dynamodb", region_name=config.AWS_REGION)
s3 = boto3.client("s3", region_name=config.AWS_REGION)

users_table = dynamodb.Table(config.USERS_TABLE)
items_table = dynamodb.Table(config.ITEMS_TABLE)
messages_table = dynamodb.Table(config.MESSAGES_TABLE)


def scan_full_table(table, **kwargs):
    """DynamoDB scan returns max 1MB at a time, so we keep scanning
    until there is no LastEvaluatedKey."""
    response = table.scan(**kwargs)
    results = response["Items"]
    while "LastEvaluatedKey" in response:
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"], **kwargs)
        results.extend(response["Items"])
    return results


# ---------------- USERS ----------------

def get_user(email):
    response = users_table.get_item(Key={"email": email})
    return response.get("Item")


def create_user(user):
    users_table.put_item(Item=user)


def get_all_users():
    return scan_full_table(users_table)


def delete_user(email):
    users_table.delete_item(Key={"email": email})


# ---------------- ITEMS ----------------

def add_item(item):
    items_table.put_item(Item=item)


def get_item(item_id):
    response = items_table.get_item(Key={"item_id": item_id})
    return response.get("Item")


def get_all_items():
    items = scan_full_table(items_table)
    # newest first
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return items


def get_items_by_user(email):
    items = scan_full_table(items_table, FilterExpression=Attr("posted_by").eq(email))
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return items


def update_item(item_id, fields):
    """fields is a dict like {"title": "...", "status": "..."}"""
    update_parts = []
    names = {}
    values = {}
    for i, (key, value) in enumerate(fields.items()):
        update_parts.append(f"#f{i} = :v{i}")
        names[f"#f{i}"] = key   # using #name because words like "status" and "date" are reserved in DynamoDB
        values[f":v{i}"] = value

    items_table.update_item(
        Key={"item_id": item_id},
        UpdateExpression="SET " + ", ".join(update_parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def delete_item(item_id):
    items_table.delete_item(Key={"item_id": item_id})


# ---------------- MESSAGES ----------------
# Messages table: partition key = item_id, sort key = message_id
# so we can quickly get all messages of one item using query()

def add_message(message):
    messages_table.put_item(Item=message)


def get_messages_for_item(item_id):
    response = messages_table.query(KeyConditionExpression=Key("item_id").eq(item_id))
    return response["Items"]


def delete_messages_for_item(item_id):
    for msg in get_messages_for_item(item_id):
        messages_table.delete_item(Key={"item_id": item_id, "message_id": msg["message_id"]})


# ---------------- S3 IMAGES ----------------

def upload_image(file):
    """Uploads the image to S3 and returns the key (path) of the file in the bucket."""
    extension = file.filename.rsplit(".", 1)[1].lower()
    key = f"item-images/{uuid.uuid4().hex}.{extension}"
    s3.upload_fileobj(
        file,
        config.S3_BUCKET,
        key,
        ExtraArgs={"ContentType": file.content_type},
    )
    return key


def get_image_url(key):
    """Our bucket is private, so we generate a temporary (presigned) URL
    which is valid for 1 hour."""
    if not key:
        return None
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": config.S3_BUCKET, "Key": key},
        ExpiresIn=3600,
    )


def delete_image(key):
    if key:
        s3.delete_object(Bucket=config.S3_BUCKET, Key=key)
