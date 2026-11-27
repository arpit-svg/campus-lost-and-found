# Deployment Guide – AWS

This guide deploys the app on **AWS Elastic Beanstalk**, with **DynamoDB** and **S3** behind it. Everything here is done from the AWS web console, so you don't need to install the AWS CLI.

> **Which AWS account do you have?**
> - **Normal AWS account (Free Tier):** follow the steps as written.
> - **AWS Academy Learner Lab** (login with college email, "Start Lab" button): you **cannot create IAM roles**. Wherever a step asks for a role, pick **`LabRole`** / **`LabInstanceProfile`**. Also, lab credentials expire after ~4 hours, so you have to refresh them in `.env` for local runs. A **Sandbox** can be reset when the lab ends, which deletes the tables, bucket and environment. If that happens, run the two scripts below again.

Use the same region everywhere: **us-east-1 (N. Virginia)**.

## Quick way – deploy with the script

The whole deployment is automated with boto3. Put your keys in `.env`, then run:

```bash
python setup_aws.py      # creates the 3 DynamoDB tables and the S3 bucket
python deploy.py v1      # zips the code, uploads it to S3, creates the Elastic Beanstalk environment
```

`deploy.py` creates the environment with all the settings from Step 4 (LabRole, t3.micro, /health check, CloudWatch logs, environment properties). Wait about 5 minutes until the environment is **Green** in the Elastic Beanstalk console. To deploy a code change later, run it again with a new version name: `python deploy.py v2`.

The steps below do the same thing by hand in the AWS console.

---

## Step 1 – Create DynamoDB tables and S3 bucket

**Option A – using the script (easiest)**
1. Copy `.env.example` to `.env` and fill it in.
   - `S3_BUCKET` must be globally unique, e.g. `campus-lost-found-1024240128`
   - Put your AWS keys in it. For Learner Lab: *AWS Details → AWS CLI → Show* gives `aws_access_key_id`, `aws_secret_access_key` and `aws_session_token`.
2. Run:
   ```
   pip install -r requirements.txt
   python setup_aws.py
   ```

**Option B – by hand in the console**
- DynamoDB → Create table (use these names exactly; capacity mode: *Provisioned*, 5 read / 5 write units):
  - `LF_Users` – partition key `email` (String)
  - `LF_Items` – partition key `item_id` (String)
  - `LF_Messages` – partition key `item_id` (String), sort key `message_id` (String)
- S3 → Create bucket → name e.g. `campus-lost-found-1024240128`, keep **"Block all public access" ON** (photos are shown using presigned URLs).

You can test locally now with `python application.py`.

---

## Step 2 – IAM role for the EC2 instance
*(Skip for AWS Academy – use `LabInstanceProfile`.)*

1. IAM → Roles → **Create role** → Trusted entity: **AWS service → EC2**.
2. Attach policies:
   - `AWSElasticBeanstalkWebTier`
   - `AmazonDynamoDBFullAccess`
   - `AmazonS3FullAccess`
3. Name it `lostfound-ec2-role` and create it.

With this role the app gets AWS access automatically, so **no access keys are stored on the server**.

---

## Step 3 – Make the zip file

The zip must have `application.py` at the **top level**, not inside a folder. In PowerShell, inside the `campus-lost-and-found` folder, run:

```powershell
tar -a -c -f lostfound-app.zip application.py aws_helper.py config.py requirements.txt templates static
```

(Don't use right-click → "Compress" or `Compress-Archive` on Windows. They can save paths with `\`, which breaks on the Linux server.)
Never put the `.env` file in the zip.

---

## Step 4 – Create the Elastic Beanstalk environment

1. Elastic Beanstalk → **Create application**.
2. **Environment tier:** Web server environment.
3. **Application name:** `campus-lost-and-found`.
4. **Platform:** Python → latest *Python 3.x running on 64bit Amazon Linux 2023*.
5. **Application code:** Upload your code → choose `lostfound-app.zip`, version label `v1`.
6. **Presets:** **Single instance (free tier eligible)**. Next.
7. **Service access:**
   - Service role: create/use default `aws-elasticbeanstalk-service-role` (Academy: `LabRole`)
   - EC2 instance profile: `lostfound-ec2-role` (Academy: `LabInstanceProfile`)
   - EC2 key pair: optional
8. Networking: default VPC, tick **public IP address**, any subnet. Database: none (we use DynamoDB).
9. Instance type: **t3.micro** (or t2.micro).
10. **Monitoring & logging:**
    - Health reporting: Basic is fine
    - **Instance log streaming to CloudWatch Logs: Activated** (retention 7 days)
    - **Environment properties**: add these:

    | Name | Value |
    |---|---|
    | `SECRET_KEY` | any long random text |
    | `ADMIN_EMAIL` | your email (this user becomes admin) |
    | `AWS_REGION` | `us-east-1` |
    | `S3_BUCKET` | your bucket name |
    | `USERS_TABLE` | `LF_Users` |
    | `ITEMS_TABLE` | `LF_Items` |
    | `MESSAGES_TABLE` | `LF_Messages` |
    | `TZ` | `Asia/Kolkata` (so the server shows Indian time instead of UTC) |

11. Review → **Submit**. Wait 5–10 minutes until Health is **Green (Ok)**.
12. Open the URL shown (like `http://campus-lost-and-found-env.eba-xxxx.us-east-1.elasticbeanstalk.com`).
13. **Register with the `ADMIN_EMAIL`** to get the admin account.

---

## Step 5 – Updating the app later
Make a new zip (Step 3), then Elastic Beanstalk → your environment → **Upload and deploy** → choose the zip → new version label (`v2`, `v3`...).

---

## Step 6 – Things to show in the demo
- The live EB URL working from your phone (centralized access from anywhere)
- DynamoDB → Tables → `LF_Items` → *Explore items*: new report appears as soon as you submit it
- S3 → bucket → `item-images/`: the uploaded photo
- Try opening the raw S3 object URL → **Access Denied** (the bucket is private), but the app shows it using a presigned URL
- CloudWatch → Log groups → `/aws/elasticbeanstalk/...`: request logs
- Elastic Beanstalk → Monitoring: CPU, requests, health graphs
- `/api/items` and `/api/stats` in the browser: JSON REST API

---

## Troubleshooting

| Problem | Fix |
|---|---|
| Health is Red / 502 Bad Gateway | EB → **Logs → Request logs → Last 100 lines**. Usually `application.py` is not at the top level of the zip. |
| `AccessDeniedException` for DynamoDB/S3 | The instance profile doesn't have the DynamoDB/S3 policies (Step 2). |
| `ResourceNotFoundException` | Table names / region in environment properties don't match the ones you created. |
| Images not showing | `S3_BUCKET` is wrong or the bucket is in a different region. |
| Works locally but `ExpiredToken` | Learner Lab session expired. Copy fresh credentials into `.env`. |

## Cost / clean up
Everything fits in the free tier (1 t3.micro, DynamoDB 15 RCU/WCU, a few MB in S3). After evaluation, **terminate the EB environment** so it doesn't keep running. In Learner Lab, the EC2 instance also uses your lab credit.
