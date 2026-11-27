# Deploys the app to AWS Elastic Beanstalk using boto3.
# Usage:  python deploy.py v1      (use a new version name each time, e.g. v2, v3)
# Run setup_aws.py first so the DynamoDB tables and S3 bucket exist.
import os
import subprocess
import sys

import boto3
from dotenv import dotenv_values

import config

APP = "campus-lost-and-found"
ENV = "campus-lost-found-env"
VERSION = sys.argv[1] if len(sys.argv) > 1 else "v1"

os.chdir(os.path.dirname(os.path.abspath(__file__)))
eb = boto3.client("elasticbeanstalk", region_name=config.AWS_REGION)
s3 = boto3.client("s3", region_name=config.AWS_REGION)

# 1. zip the app (the .env file is NOT included)
zip_name = f"lostfound-{VERSION}.zip"
if os.path.exists(zip_name):
    os.remove(zip_name)
subprocess.check_call(["tar", "-a", "-c", "-f", zip_name, "application.py", "aws_helper.py",
                       "config.py", "requirements.txt", "templates", "static"])

# 2. upload the zip to the S3 bucket that Elastic Beanstalk uses
eb_bucket = eb.create_storage_location()["S3Bucket"]
key = f"{APP}/{zip_name}"
s3.upload_file(zip_name, eb_bucket, key)
print("Uploaded", zip_name, "to", eb_bucket)

# 3. create the application (first time only) and a new version
if not eb.describe_applications(ApplicationNames=[APP])["Applications"]:
    eb.create_application(ApplicationName=APP, Description="Campus Lost and Found System - UCS531")
eb.create_application_version(ApplicationName=APP, VersionLabel=VERSION,
                              SourceBundle={"S3Bucket": eb_bucket, "S3Key": key}, Process=True)

# 4. if the environment already exists, just update it to the new version
envs = eb.describe_environments(ApplicationName=APP, EnvironmentNames=[ENV])["Environments"]
if any(e["Status"] != "Terminated" for e in envs):
    eb.update_environment(EnvironmentName=ENV, VersionLabel=VERSION)
    print("Updating environment", ENV, "to", VERSION)
    sys.exit(0)

# 5. otherwise create a new environment with all settings
env_file = dotenv_values(".env")
props = {k: env_file[k] for k in ["SECRET_KEY", "ADMIN_EMAIL", "AWS_REGION", "S3_BUCKET",
                                  "USERS_TABLE", "ITEMS_TABLE", "MESSAGES_TABLE"]}
props["TZ"] = "Asia/Kolkata"

settings = [
    ("aws:autoscaling:launchconfiguration", "IamInstanceProfile", "LabInstanceProfile"),
    ("aws:autoscaling:launchconfiguration", "InstanceType", "t3.micro"),
    ("aws:elasticbeanstalk:environment", "EnvironmentType", "SingleInstance"),
    ("aws:elasticbeanstalk:environment", "ServiceRole", "LabRole"),
    ("aws:elasticbeanstalk:cloudwatch:logs", "StreamLogs", "true"),
    ("aws:elasticbeanstalk:cloudwatch:logs", "RetentionInDays", "7"),
    ("aws:elasticbeanstalk:application", "Application Healthcheck URL", "/health"),
]
settings += [("aws:elasticbeanstalk:application:environment", k, v) for k, v in props.items()]

eb.create_environment(
    ApplicationName=APP,
    EnvironmentName=ENV,
    CNAMEPrefix="campus-lost-found-1024240128",
    SolutionStackName="64bit Amazon Linux 2023 v4.14.4 running Python 3.12",
    VersionLabel=VERSION,
    OptionSettings=[{"Namespace": n, "OptionName": o, "Value": v} for n, o, v in settings],
)
print("Creating environment", ENV, "- takes about 5 minutes. Check the Elastic Beanstalk console.")
