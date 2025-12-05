import json
import os
from typing import Any, Dict, List

import boto3
from google import genai
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

s3 = boto3.client("s3")

# ========== ENV VARS ==========

BUCKET = os.environ["BUCKET_NAME"]
QDRANT_URL = os.environ["QDRANT_URL"]
QDRANT_API_KEY = os.environ["QDRANT_API_KEY"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

COLLECTION_NAME = os.environ.get("COLLECTION_NAME", "rag_gemini_collection")
EMBED_MODEL_NAME = os.environ.get("EMBED_MODEL_NAME", "models/text-embedding-004")
VECTOR_SIZE = int(os.environ.get("VECTOR_SIZE", "768"))
BATCH_SIZE = int(os.environ.get("BATCH_SIZE", "16"))

# ========== CLIENT INIT ==========

qdrant_client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
gemini_client = genai.Client(api_key=GEMINI_API_KEY)

# ========== HELPERS ==========


def ensure_collection():
    try:
        qdrant_client.get_collection(COLLECTION_NAME)
        return
    except Exception:
        pass

    qdrant_client.recreate_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(
            size=VECTOR_SIZE,
            distance=Distance.COSINE,
        ),
    )
    print(f"Created Qdrant collection: {COLLECTION_NAME}")


def load_chunks_from_s3(bucket: str, key: str) -> List[Dict[str, Any]]:
    obj = s3.get_object(Bucket=bucket, Key=key)
    data = obj["Body"].read().decode("utf-8")
    return json.loads(data)


def chunk_list(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]


def embed_batch(texts: List[str]) -> List[List[float]]:
    resp = gemini_client.models.embed_content(
        model=EMBED_MODEL_NAME,
        contents=texts,
    )
    return [e.values for e in resp.embeddings]


def embed_texts(texts: List[str]) -> List[List[float]]:
    vectors: List[List[float]] = []

    for batch in chunk_list(texts, BATCH_SIZE):
        batch_vectors = embed_batch(batch)
        vectors.extend(batch_vectors)

    return vectors


def lambda_handler(event, context):
    print("Embedding + Qdrant upsert event:", json.dumps(event))

    if not BUCKET:
        raise ValueError("BUCKET_NAME missing from environment")

    input_key = event.get("input_s3_key")
    if not input_key:
        raise ValueError("input_s3_key is required")

    ensure_collection()

    chunks = load_chunks_from_s3(BUCKET, input_key)
    print(f"Loaded {len(chunks)} chunks from s3://{BUCKET}/{input_key}")

    texts = [chunk.get("text") or "" for chunk in chunks]

    vectors = embed_texts(texts)
    print(f"Generated {len(vectors)} embeddings")

    points: List[Dict[str, Any]] = []

    for i, chunk in enumerate(chunks):
        vec = vectors[i]
        if not vec:
            continue

        payload = {
            "creator_id": chunk.get("creator_id") or "unknown",
            "source": chunk.get("source"),
            "source_id": chunk.get("source_id"),
            "chunk_id": chunk.get("chunk_id"),
            "text": chunk.get("text"),
        }

        tone_label = chunk.get("tone_label")
        if tone_label:
            payload["tone_label"] = tone_label

        points.append({
            "id": payload["chunk_id"] or i,
            "vector": vec,
            "payload": payload
        })

    if points:
        qdrant_client.upsert(
            collection_name=COLLECTION_NAME,
            points=points,
        )
        print(f"Upserted {len(points)} points to Qdrant")

    output_key = input_key.replace("cleaned/", "embedded/").replace(".json", "_embedded.json")

    s3.put_object(
        Bucket=BUCKET,
        Key=output_key,
        Body=json.dumps({"count": len(points), "collection": COLLECTION_NAME}).encode("utf-8"),
        ContentType="application/json"
    )

    return {
        "status": "success",
        "upserted_points": len(points),
        "collection": COLLECTION_NAME,
        "s3_bucket": BUCKET,
        "s3_key": output_key
    }
