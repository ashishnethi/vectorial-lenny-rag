import json
import re
import os
import boto3
from typing import Any, Dict, List

s3 = boto3.client("s3")

BUCKET = os.environ.get("BUCKET_NAME")


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> List[str]:
    if not text:
        return []

    chunks = []
    start = 0
    length = len(text)

    while start < length:
        end = min(start + chunk_size, length)
        chunks.append(text[start:end])
        if end >= length:
            break
        start = end - overlap  # overlap for context

    return chunks


def load_items_from_s3(bucket: str, key: str) -> List[Dict[str, Any]]:
    obj = s3.get_object(Bucket=bucket, Key=key)
    data = obj["Body"].read().decode("utf-8")
    return json.loads(data)


def save_chunks_to_s3(bucket: str, key: str, chunks: List[Dict[str, Any]]):
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(chunks).encode("utf-8"),
        ContentType="application/json"
    )


def lambda_handler(event, context):

    print("Clean & chunk event:", json.dumps(event))

    if not BUCKET:
        raise ValueError("BUCKET_NAME must be set as an environment variable")

    input_key = event.get("input_s3_key")
    if not input_key:
        raise ValueError("Missing required field: input_s3_key")

    items = load_items_from_s3(BUCKET, input_key)

    output_chunks: List[Dict[str, Any]] = []

    for idx, item in enumerate(items):

        raw_text = item.get("text") or ""
        cleaned = clean_text(raw_text)
        if not cleaned:
            continue

        creator_id = item.get("creator_id") or "unknown"
        source = item.get("source") or "linkedin"
        source_id = item.get("source_id") or f"item-{idx}"
        tone_label = item.get("tone_label")

        text_chunks = chunk_text(cleaned, chunk_size=800, overlap=120)

        for j, chunk_value in enumerate(text_chunks):
            chunk = {
                "creator_id": creator_id,
                "source": source,
                "source_id": source_id,
                "chunk_id": f"{source_id}-{idx}-{j}",
                "text": chunk_value,
            }

            if tone_label:
                chunk["tone_label"] = tone_label

            output_chunks.append(chunk)

    output_key = input_key.replace("raw/", "cleaned/").replace(".json", "_chunks.json")
    save_chunks_to_s3(BUCKET, output_key, output_chunks)

    print(f"Saved cleaned chunks to s3://{BUCKET}/{output_key}")

    return {
        "status": "success",
        "s3_bucket": BUCKET,
        "s3_key": output_key,
        "chunks_count": len(output_chunks),
    }
