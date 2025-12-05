import asyncio
import json
import os

import websockets


WS_URL = os.environ.get("WS_URL")
if not WS_URL:
    WS_URL = "wss://j19lkgarlk.execute-api.eu-north-1.amazonaws.com/production/"


async def chat_once(question: str):
    async with websockets.connect(WS_URL) as ws:
        msg = {
            "action": "sendMessage",
            "question": question,
        }
        await ws.send(json.dumps(msg))
        print(f"\n👉 Sent question: {question}\n")
        print("🧠 Lenny is thinking...\n")

        full_answer = ""

        async for raw in ws:
            try:
                data = json.loads(raw)
            except Exception:
                print(f"\n[raw] {raw}")
                continue

            msg_type = data.get("type")

            if msg_type == "start":
                print("[stream started]\n")
            elif msg_type == "chunk":
                delta = data.get("delta", "")
                full_answer += delta
                print(delta, end="", flush=True)
            elif msg_type == "done":
                print("\n\n[stream done]\n")
                break
            elif msg_type == "meta":
                pass
            elif msg_type == "error":
                print("\n[error from server]:", data.get("error"))
                break
            else:
                print("\n[unknown message]:", data)

        return full_answer


async def main():
    print("Lenny Rachitsky CLI – WebSocket Chat\n")
    print(f"Using WebSocket URL: {WS_URL}\n")

    while True:
        try:
            question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break

        if not question:
            continue

        if question.lower() in {"exit", "quit"}:
            print("Bye!")
            break

        await chat_once(question)


if __name__ == "__main__":
    asyncio.run(main())
