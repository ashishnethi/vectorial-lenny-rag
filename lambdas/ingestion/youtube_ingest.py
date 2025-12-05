import json
import boto3
import requests
import time
import os

s3 = boto3.client("s3")

BUCKET = os.environ.get("BUCKET_NAME")
SERPAPI_API_KEY = os.environ.get("SERPAPI_API_KEY")

def lambda_handler(event, context):
    if not SERPAPI_API_KEY:
        raise ValueError("SERPAPI_API_KEY missing from Lambda environment variables")

    if not BUCKET:
        raise ValueError("BUCKET_NAME missing from Lambda environment variables")

    # Read video_ids.json from S3
    video_ids_obj = s3.get_object(Bucket=BUCKET, Key="video_ids.json")
    video_ids = json.loads(video_ids_obj["Body"].read().decode("utf-8"))

    success = 0
    failed = 0

    for idx, video_id in enumerate(video_ids, start=1):
        try:
            print(f"[{idx}/{len(video_ids)}] Fetching transcript for {video_id}...")

            params = {
                "api_key": SERPAPI_API_KEY,
                "engine": "youtube_video_transcript",
                "v": video_id,
                "type": "asr"
            }

            response = requests.get("https://serpapi.com/search", params=params, timeout=20)
            data = response.json()

            segments = data.get("transcript", [])

            if not segments:
                print(f"❌ No transcript found for {video_id}")
                failed += 1
                continue

            full_text = " ".join(seg["snippet"] for seg in segments)

            # Save transcript to S3
            s3.put_object(
                Bucket=BUCKET,
                Key=f"data/youtube/{video_id}.txt",
                Body=full_text.encode("utf-8")
            )

            print(f"✅ Saved data/youtube/{video_id}.txt (length: {len(full_text)})")
            success += 1

            time.sleep(1.2)  # to avoid SerpAPI rate limiting

        except Exception as e:
            print(f"❌ Error for {video_id}: {e}")
            failed += 1

    summary = {
        "total_videos": len(video_ids),
        "success": success,
        "failed": failed
    }

    print("\n======== INGESTION SUMMARY ========")
    print(summary)

    return summary
