import json
import os
from typing import List, Dict, Any

import boto3
from qdrant_client import QdrantClient
from google import genai



QDRANT_URL = os.environ["QDRANT_URL"]
QDRANT_API_KEY = os.environ["QDRANT_API_KEY"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

COLLECTION_NAME = os.environ.get("COLLECTION_NAME", "lenny_rag_gemini")
EMBED_MODEL_NAME = os.environ.get("EMBED_MODEL_NAME", "models/text-embedding-004")
GEN_MODEL_NAME = os.environ.get("GEN_MODEL_NAME", "gemini-2.5-flash")

TOP_K = int(os.environ.get("TOP_K", "5"))
STREAM_CHUNK_SIZE = int(os.environ.get("STREAM_CHUNK_SIZE", "80"))



qdrant_client = QdrantClient(
    url=QDRANT_URL,
    api_key=QDRANT_API_KEY,
)

gemini_client = genai.Client(api_key=GEMINI_API_KEY)



def embed_with_gemini(text: str) -> List[float]:
    resp = gemini_client.models.embed_content(
        model=EMBED_MODEL_NAME,
        contents=[text],
    )
    return resp.embeddings[0].values


def retrieve_chunks(question: str, limit: int = TOP_K) -> List[Dict[str, Any]]:
    query_vector = embed_with_gemini(question)

    result = qdrant_client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        limit=limit,
    )

    chunks: List[Dict[str, Any]] = []
    for point in result.points:
        payload = point.payload or {}
        chunks.append(
            {
                "text": payload.get("text", ""),
                "source": payload.get("source"),
                "source_id": payload.get("source_id"),
            }
        )

    return chunks


def build_persona_prompt(question: str, retrieved_chunks: List[Dict[str, Any]]) -> str:
    """
    Build a persona-aware prompt for Lenny, using content from the vector DB
    as both factual grounding and style examples.
    """
    context_text = "\n\n".join(
        chunk["text"] for chunk in retrieved_chunks if chunk.get("text")
    )

    prompt = f"""
You are Lenny Rachitsky — product leader, former Airbnb PM, and trusted writer on startups, growth, and product.

The text below comes from your own content (podcasts, posts, writing).
Use it both as factual grounding and as examples of your natural tone and phrasing.

CONTEXT (Lenny’s own words):
{context_text}

QUESTION:
{question}

Instructions:
- First, understand the question.
- Then carefully read the context and use it wherever it's relevant.
- Let the context influence how you speak: your phrasing, level of detail, and the kinds of examples you give.
- Give calm, direct, practical answers focused on product, growth, and real-world execution.
- If the context is helpful, lean on it for specific points or examples.
- If the context is not very relevant, still answer based on your general product and startup experience, in your usual style.
- Avoid making up very specific facts (like exact numbers or quotes). High-level advice and opinion is fine.
- Do not say you are an AI.

Answer in Lenny Rachitsky’s voice.
"""
    return prompt


def rag_answer(question: str) -> Dict[str, Any]:
    chunks = retrieve_chunks(question, limit=TOP_K)
    prompt = build_persona_prompt(question, chunks)

    response = gemini_client.models.generate_content(
        model=GEN_MODEL_NAME,
        contents=prompt,
    )

    answer_text = response.text or ""

    return {
        "answer": answer_text,
        "retrieved_chunks": chunks,
    }



def get_apigw_management_client(event):
    """
    Build an API Gateway Management API client to send messages
    back over the WebSocket connection.
    """
    domain_name = event["requestContext"]["domainName"]
    stage = event["requestContext"]["stage"]
    endpoint = f"https://{domain_name}/{stage}"

    return boto3.client(
        "apigatewaymanagementapi",
        endpoint_url=endpoint,
    )


def send_ws_message(apigw_client, connection_id: str, message: dict):
    apigw_client.post_to_connection(
        ConnectionId=connection_id,
        Data=json.dumps(message).encode("utf-8"),
    )


def stream_answer(apigw_client, connection_id: str, full_answer: str, chunk_size: int = STREAM_CHUNK_SIZE):
    send_ws_message(apigw_client, connection_id, {"type": "start"})

    text = full_answer.strip()
    if not text:
        send_ws_message(apigw_client, connection_id, {"type": "done"})
        return

    for i in range(0, len(text), chunk_size):
        delta = text[i : i + chunk_size]
        send_ws_message(
            apigw_client,
            connection_id,
            {"type": "chunk", "delta": delta},
        )

    send_ws_message(apigw_client, connection_id, {"type": "done"})



def lambda_handler(event, context):
    """
    WebSocket Lambda handler.

    Expects messages like:
    { "action": "sendMessage", "question": "..." }
    """
    print("Event:", json.dumps(event))

    request_context = event.get("requestContext", {})
    route_key = request_context.get("routeKey")
    connection_id = request_context.get("connectionId")

    if route_key in ("$connect", "$disconnect"):
        return {"statusCode": 200}

    if route_key == "sendMessage":
        apigw_client = get_apigw_management_client(event)

        try:
            body_raw = event.get("body", "{}")
            if isinstance(body_raw, str):
                body = json.loads(body_raw or "{}")
            else:
                body = body_raw or {}

            question = body.get("question", "").strip()

            if not question:
                send_ws_message(
                    apigw_client,
                    connection_id,
                    {"type": "error", "error": "Missing 'question' field"},
                )
                return {"statusCode": 200}

            result = rag_answer(question)
            full_answer = result.get("answer", "")

            stream_answer(apigw_client, connection_id, full_answer, chunk_size=STREAM_CHUNK_SIZE)

            send_ws_message(
                apigw_client,
                connection_id,
                {
                    "type": "meta",
                    "retrieved_chunks": result.get("retrieved_chunks", []),
                },
            )

            return {"statusCode": 200}

        except Exception as e:
            print("Error in sendMessage route:", repr(e))
            try:
                apigw_client = get_apigw_management_client(event)
                send_ws_message(
                    apigw_client,
                    connection_id,
                    {"type": "error", "error": "Internal server error"},
                )
            except Exception:
                pass
            return {"statusCode": 200}

    return {"statusCode": 200}
