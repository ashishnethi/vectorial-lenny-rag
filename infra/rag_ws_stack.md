# RAG WebSocket Stack (API Gateway + Lambda)

This document describes how the real-time streaming RAG agent is deployed on AWS using:

- AWS Lambda
- API Gateway WebSocket API
- Qdrant (managed vector DB)
- Gemini (embeddings + generation)

---

## 1. Components

### 1.1 RAG WebSocket Lambda

- Single Lambda function responsible for:
  - Receiving user queries over WebSocket
  - Embedding questions with Gemini
  - Retrieving relevant chunks from Qdrant
  - Building a persona-aware prompt using Lenny’s content
  - Generating an answer with Gemini
  - Streaming the answer back to the client

Environment variables configured on the Lambda:

- `QDRANT_URL`
- `QDRANT_API_KEY`
- `GEMINI_API_KEY`
- `COLLECTION_NAME = lenny_rag_gemini`
- `TOP_K = 5`
- `STREAM_CHUNK_SIZE = 80`

---

### 1.2 API Gateway WebSocket API

A WebSocket API is used to support **true real-time streaming**.

- Route selection expression:


#### Routes

| Route | Purpose |
|------|---------|
| `$connect` | Establish client connection |
| `$disconnect` | Cleanup on disconnect |
| `sendMessage` | Main route for sending user questions |

All three routes are integrated with the **same RAG WebSocket Lambda**.

---

## 2. WebSocket Message Protocol

### Client → Server

```json
{
"action": "sendMessage",
"question": "How do you think about product-market fit, Lenny?"
}

