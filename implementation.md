# Implementation – Lenny RAG Agent

Detailed **end-to-end implementation** of the Lenny RAG Agent.

---

## 1. System Overview
- Ingests **YouTube transcripts** + **LinkedIn posts**  
- Embeds and stores in **Qdrant**  
- Uses **Gemini** for embeddings & generation  
- **WebSocket-based RAG agent**  
- Two clients: **CLI streaming** + **Vercel web UI**  

---

## 2. Ingestion Pipeline (Step Functions + Lambdas)

**YouTube Lambda**
- Inputs: channel/playlist  
- Fetches ~100 episodes  
- Normalizes to `video_id`, `title`, `text`

**LinkedIn Lambda**
- Inputs: Apify config  
- Scrapes posts  
- Normalizes to `post_id`, `text`, metadata

**Clean + Chunk Lambda**
- Cleans text, splits into ~500–800 char chunks w/ overlap  
- Metadata: `source`, `source_id`, `creator_id`, `chunk_id`

**Embedding + Qdrant Lambda**
- Generates embeddings (Gemini)  
- Upserts to Qdrant (`lenny_rag_gemini`)  
- Cosine similarity  
- Tone-labeled subset for persona alignment

---

## 3. Vector Database
- **Qdrant**, collection: `lenny_rag_gemini`  
- Payload: `text`, `source`, `source_id`, `creator_id`, `tone/style tags`  

---

## 4. Online RAG + Persona Agent
- Lambda behind **API Gateway WebSocket**  
- **Query flow**:
  1. Receive client message  
  2. Embed question  
  3. Retrieve top-k chunks  
  4. Construct persona context  
  5. Generate answer  

**Persona Prompting:**  
Grounded in real content + tone examples

---

## 5. WebSocket Streaming
- Routes: `$connect`, `$disconnect`, `sendMessage`  
- Protocol: chunked streaming (`type: chunk`, `delta`)  
- Supports optional meta for retrieved chunks  

---

## 6. CLI Client
- Connects WebSocket  
- Sends `sendMessage`  
- Prints chunk deltas in real time  
- Stops at `done` event  

---

## 7. Evaluation Approach
- **Relevance** – addresses question?  
- **Grounding** – factual, non-hallucinated?  
- **Persona Fidelity** – sounds like Lenny?  
