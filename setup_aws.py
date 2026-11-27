# setup_aws.py
# Run this ONCE to create the DynamoDB tables and the S3 bucket.
#   python setup_aws.py
#
# We use provisioned capacity of 5 read / 5 write units per table,
# 3 tables x 5 = 15 units, which is inside the DynamoDB free tier (25 units).

import boto3
from botocore.exceptions import ClientError

import config

dynamodb = boto3.client("dynamodb", region_name=config.AWS_REGION)
s3 = boto3.client("s3", region_name=config.AWS_REGION)

THROUGHPUT = {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}


def create_table(name, key_schema, attributes):
    try:
        dynamodb.create_table(
            TableName=name,
            KeySchema=key_schema,
            AttributeDefinitions=attributes,
            ProvisionedThroughput=THROUGHPUT,
        )
        print(f"Creating table {name} ...")
        dynamodb.get_waiter("table_exists").wait(TableName=name)
        print(f"Table {name} created")
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceInUseException":
            print(f"Table {name} already exists, skipping")
        else:
            raise


def create_bucket(name):
    try:
        if config.AWS_REGION == "us-east-1":
            s3.create_bucket(Bucket=name)
        else:
            s3.create_bucket(
                Bucket=name,
                CreateBucketConfiguration={"LocationConstraint": config.AWS_REGION},
            )
        print(f"S3 bucket {name} created (private by default)")
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code == "BucketAlreadyOwnedByYou":
            print(f"Bucket {name} already exists, skipping")
        elif code == "BucketAlreadyExists":
            print(f"Bucket name {name} is taken by someone else. Change S3_BUCKET in .env")
        else:
            raise


if __name__ == "__main__":
    create_table(
        config.USERS_TABLE,
        [{"AttributeName": "email", "KeyType": "HASH"}],
        [{"AttributeName": "email", "AttributeType": "S"}],
    )
    create_table(
        config.ITEMS_TABLE,
        [{"AttributeName": "item_id", "KeyType": "HASH"}],
        [{"AttributeName": "item_id", "AttributeType": "S"}],
    )
    create_table(
        config.MESSAGES_TABLE,
        [
            {"AttributeName": "item_id", "KeyType": "HASH"},
            {"AttributeName": "message_id", "KeyType": "RANGE"},
        ],
        [
            {"AttributeName": "item_id", "AttributeType": "S"},
            {"AttributeName": "message_id", "AttributeType": "S"},
        ],
    )
    create_bucket(config.S3_BUCKET)
    print("\nAWS setup done!")
