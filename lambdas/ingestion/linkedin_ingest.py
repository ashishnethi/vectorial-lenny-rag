import json
import os
import time
import boto3
import requests

s3 = boto3.client("s3")

APIFY_API_KEY = os.environ["APIFY_API_KEY"]
APIFY_ACTOR_ID = os.environ.get(
    "APIFY_ACTOR_ID",
    "apify~linkedin-profile-scraper"
)

BUCKET = os.environ.get("BUCKET_NAME")


def run_apify_actor(input_payload: dict) -> list:

    url = f"https://api.apify.com/v2/acts/{APIFY_ACTOR_ID}/runs?token={APIFY_API_KEY}"
    resp = requests.post(url, json=input_payload)
    resp.raise_for_status()

    run_id = resp.json()["data"]["id"]
    print(f"Started Apify Actor Run: {run_id}")

    status_url = f"https://api.apify.com/v2/actor-runs/{run_id}"
    dataset_id = None

    while True:
        status_resp = requests.get(status_url, params={"token": APIFY_API_KEY})
        data = status_resp.json()["data"]
        status = data["status"]

        print("Actor Status:", status)

        if status in ["SUCCEEDED", "FAILED", "ABORTED", "TIMED_OUT"]:
            if status != "SUCCEEDED":
                raise RuntimeError(f"Apify actor failed with status: {status}")

            dataset_id = data["defaultDatasetId"]
            break

        time.sleep(2)

    items_url = f"https://api.apify.com/v2/datasets/{dataset_id}/items"
    items_resp = requests.get(items_url, params={"token": APIFY_API_KEY})
    items_resp.raise_for_status()

    return items_resp.json()


def lambda_handler(event, context):

    print("Incoming LinkedIn fetch event:", json.dumps(event))

    if not BUCKET:
        raise ValueError("BUCKET_NAME must be set in Lambda environment variables")

    profile_url = event.get("linkedin_profile_url")
    max_posts = int(event.get("max_posts", 100))

    if not profile_url:
        raise ValueError("Required: linkedin_profile_url")

    input_payload = {
        "profileUrls": [profile_url],
        "resultsLimit": max_posts
    }

    items = run_apify_actor(input_payload)

    safe_name = profile_url.replace("https://", "").replace("/", "_")
    s3_key = f"linkedin/raw/{safe_name}.json"

    s3.put_object(
        Bucket=BUCKET,
        Key=s3_key,
        Body=json.dumps(items).encode("utf-8"),
        ContentType="application/json"
    )

    print(f"Saved LinkedIn data to s3://{BUCKET}/{s3_key}")

    return {
        "status": "success",
        "s3_bucket": BUCKET,
        "s3_key": s3_key,
        "items_count": len(items)
    }
