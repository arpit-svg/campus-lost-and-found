# Campus Lost and Found System

**UCS531 – Cloud Computing Project**
**Team:** Arpit (1024240128) &nbsp;|&nbsp; **Lab:** L430, Monday 3:30–5:00 PM &nbsp;|&nbsp; **Faculty Advisor:** Samya Muhuri

A cloud-based web application where students and staff can report lost or found items on campus, upload a photo, search listings, contact each other, and mark items as recovered. The app is built with **Python Flask** and runs fully on **Amazon Web Services (AWS)**.

---

## Features

**Users**
- Register / login (passwords stored as salted hashes)
- Report a **lost** or **found** item with title, description, category, location, date and a photo
- Photos uploaded to **Amazon S3**
- Browse and search items by keyword, category, lost/found and status
- View item details and **send a message** to the person who posted it ("I think this is mine" / "I found your item")
- Personal dashboard: my reports, messages received, edit, delete, mark as **recovered**

**Admin**
- Admin panel with overall stats (users, reports, lost, found, recovered, recovery rate)
- Reports-by-category chart
- View and delete any report (remove inappropriate entries)
- View all users and remove a user (along with their reports)

**REST API (JSON)**
| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/items` | List items. Optional filters: `q`, `category`, `type`, `status` |
| GET | `/api/items/<item_id>` | Details of one item |
| GET | `/api/stats` | Total / lost / found / recovered counts |
| GET | `/health` | Health check used for monitoring |

Example: `/api/items?type=lost&category=Electronics&q=charger`

---

## Cloud Services Used

| AWS Service | What it is used for | Cloud concept |
|---|---|---|
| **Elastic Beanstalk** (with EC2) | Hosts the Flask web app (gunicorn + nginx) | PaaS, cloud hosting, auto-provisioning |
| **Amazon DynamoDB** | Stores users, items and messages (3 tables) | NoSQL cloud database (DBaaS) |
| **Amazon S3** | Stores the uploaded item photos (private bucket + presigned URLs) | Object storage (STaaS) |
| **IAM Role** | Gives the EC2 instance permission to use DynamoDB and S3, so no keys are stored in code | Cloud security, access control |
| **CloudWatch** | Application logs and instance monitoring (CPU, requests, health) | Monitoring |

---

## System Architecture

![System architecture](docs/architecture.png)

```mermaid
flowchart TD
    U["Student / Staff / Admin<br/>Web Browser"] -->|HTTP| EB

    subgraph AWS["AWS Cloud (us-east-1)"]
        EB["Elastic Beanstalk Environment<br/>EC2 instance: nginx + gunicorn + Flask app"]
        IAM["IAM Role<br/>(DynamoDB + S3 permissions)"]
        DB[("Amazon DynamoDB<br/>LF_Users · LF_Items · LF_Messages")]
        S3[("Amazon S3<br/>item-images/")]
        CW["Amazon CloudWatch<br/>logs & metrics"]

        EB -->|boto3: put / get / scan / query| DB
        EB -->|boto3: upload_fileobj, presigned URL| S3
        IAM -.-> EB
        EB -.->|logs| CW
    end

    U -->|loads photo using presigned URL| S3
```

**Request flow (reporting an item):**
1. User fills the report form and selects a photo.
2. Flask receives the form, uploads the photo to S3 and gets back its key.
3. The item details + S3 key are saved in the `LF_Items` DynamoDB table.
4. When anyone views the item, Flask creates a presigned S3 URL (valid 1 hour) so the browser can load the private photo.

### Database design (DynamoDB)

| Table | Partition key | Sort key | Main attributes |
|---|---|---|---|
| `LF_Users` | `email` | – | name, roll_no, phone, password_hash, role (user/admin), created_at |
| `LF_Items` | `item_id` | – | type (lost/found), title, description, category, location, date, image_key, status (open/recovered), posted_by, contact_phone, created_at |
| `LF_Messages` | `item_id` | `message_id` | sender_email, sender_name, text, created_at |

---

## Project Structure

```
campus-lost-and-found/
├── application.py      # Flask app – all routes (pages + REST API)
├── aws_helper.py       # All DynamoDB and S3 code (boto3)
├── config.py           # Settings read from environment variables
├── setup_aws.py        # One-time script to create DynamoDB tables + S3 bucket
├── deploy.py           # Deploys the app to Elastic Beanstalk using boto3
├── requirements.txt
├── .env.example        # Sample environment variables
├── templates/          # Jinja2 HTML pages (Bootstrap 5)
│   ├── base.html, index.html, items.html, item_detail.html
│   ├── report.html, dashboard.html, admin.html
│   └── login.html, register.html, 404.html, _item_card.html
├── static/
│   ├── style.css, script.js
│   └── img/            # Thapar logo
├── docs/
│   ├── architecture.png  # System architecture diagram
│   └── screenshots/      # App screenshots
└── DEPLOYMENT.md       # Step-by-step AWS deployment guide
```

---

## Running Locally

The app always uses the real AWS DynamoDB and S3, even when running on your laptop.

```bash
# 1. create virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Mac / Linux

# 2. install packages
pip install -r requirements.txt

# 3. create .env from the sample and fill in your values + AWS keys
copy .env.example .env

# 4. create DynamoDB tables and S3 bucket (only first time)
python setup_aws.py

# 5. run
python application.py
```

Open http://127.0.0.1:5000. Register using the email you set as `ADMIN_EMAIL` to get the admin account.

## Deploying to AWS

Deployment is automated with boto3:

```bash
python setup_aws.py      # tables + bucket
python deploy.py v1      # Elastic Beanstalk environment (about 5 minutes)
```

**Live URL:** http://campus-lost-found-1024240128.us-east-1.elasticbeanstalk.com (works while the AWS lab is running)

See **[DEPLOYMENT.md](DEPLOYMENT.md)** for the manual console steps (Elastic Beanstalk, IAM role, environment variables, CloudWatch).

---

## Screenshots

| Home | Browse items |
|---|---|
| ![Home](docs/screenshots/home.png) | ![Browse](docs/screenshots/browse.png) |
| **Item details** | **Admin panel** |
| ![Item details](docs/screenshots/item_detail.png) | ![Admin](docs/screenshots/admin.png) |

---

## Tech Stack
Python 3 · Flask · Jinja2 · Bootstrap 5 · boto3 · AWS Elastic Beanstalk · DynamoDB · S3 · IAM · CloudWatch

## Future Scope
- Email notification (Amazon SES) when someone messages you
- Image-based matching of lost and found items using Amazon Rekognition
- Login with college Google account (Amazon Cognito)
