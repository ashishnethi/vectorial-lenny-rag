#  Lenny RAG Agent – Vectorial MLOps / AgentOps Assignment

This project implements a **retrieval-augmented, persona-aligned AI agent** that approximates **Lenny Rachitsky’s** thinking and writing style.  
It is powered by a fully **serverless ingestion pipeline**, **Qdrant vector search**, **Gemini embeddings**, and a **real-time WebSocket streaming interface**.

---

##  What This System Does

### **1. Ingests & Processes Real Lenny Content**

The system automatically collects ~100 pieces of Lenny’s real-world material from:

-  **Lenny’s Podcast** — YouTube transcripts via SerpAPI  
-  **LinkedIn Posts** — scraped using Apify  
-  **Tone-labeled examples** — manually curated to capture stylistic nuances  

Once collected, all data runs through a complete pipeline:

1. **Cleaning**  
2. **Normalization**  
3. **Chunking** (500–800 characters with controlled overlap)  
4. **Vector embedding** using Gemini  
5. **Storage into Qdrant** (COSINE similarity)

This ensures that the knowledge base reflects the **authentic voice, mindset, and vocabulary** of Lenny.

---

### **2. Builds a Persona-Aligned Product Thought Partner**

The agent is engineered to emulate Lenny’s:

- Calm, thoughtful tone  
- Product-first reasoning  
- Practical frameworks  
- Growth-oriented mindset  
- Conversational clarity  

**Persona alignment** is accomplished via:

- Retrieval-augmented prompting  
- Tone-labeled examples from LinkedIn  
- Style, structure, and reasoning demonstrations (**few-shot persona conditioning**)  
- Response audits during evaluation  

**The result:**  
An AI that doesn’t just sound like Lenny—it **thinks like he does**.

---

### **3. End-to-End RAG Pipeline With WebSocket Streaming**

All inference flows from a single **RAG Lambda** that performs:

1. **Query → Qdrant similarity search**  
2. **Context construction** (ranked passages)  
3. **Gemini text generation** with persona-aligned prompt  
4. **Token-by-token streaming over WebSocket**

This supports:

- **Real-time chat**  
- **Low-latency interaction**  
- **Unified API for multiple clients**

The system exposes the assistant via **WebSocket API Gateway (bidirectional streaming)**, used by:

-  **CLI client** for console-based streaming  
-  **Vercel chat UI** for a polished web experience  

A **shared protocol** ensures all clients receive **identical streaming behavior**.

---

### **4. Multi-Client Architecture (CLI + Web UI)**

**CLI Client**

- Connects directly to **API Gateway WebSocket**  
- Streams tokens with live updates  
- Shows **raw RAG chunks** (debug mode)

**Vercel Web UI**

- Modern chat interface  
- Message history  
- Expandable panel showing retrieved contexts  
- Streaming animation + error handling


