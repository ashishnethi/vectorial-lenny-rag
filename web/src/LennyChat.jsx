import React, { useState, useEffect, useRef } from "react";
import "./LennyChat.css";

export default function LennyChat() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [isConnected, setIsConnected] = useState(false);
  const [expandedMessages, setExpandedMessages] = useState(new Set());
  const wsRef = useRef(null);
  const chatEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }, 50);
    return () => clearTimeout(timer);
  }, [messages]);

  useEffect(() => {
    const connectWebSocket = () => {
      try {
        wsRef.current = new WebSocket(WS_URL);

        wsRef.current.onopen = () => {
          setIsConnected(true);
        };

        wsRef.current.onclose = () => {
          setIsConnected(false);
          setTimeout(connectWebSocket, 3000);
        };

        wsRef.current.onerror = () => {
          setIsConnected(false);
        };

        wsRef.current.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);

            setMessages((prev) => {
              const lennyIndex = prev.length - 1;
              const last = prev[lennyIndex];
              
              if (data.type === "start") {
                if (last && last.role === "lenny" && last.isPending) {
                  const updated = {
                    ...last,
                    isPending: false,
                    isStreaming: true,
                    raw: [data],
                  };
                  return [...prev.slice(0, -1), updated];
                } else {
                  const msg = {
                    role: "lenny",
                    text: "",
                    chunks: [],
                    raw: [data],
                    id: Date.now() + Math.random(),
                    isPending: false,
                    isStreaming: true,
                  };
                  return [...prev, msg];
                }
              } else if (data.type === "chunk") {
                if (last && last.role === "lenny" && (last.isStreaming || last.isPending)) {
                  // If still pending, convert to streaming
                  const updated = {
                    ...last,
                    isPending: false,
                    isStreaming: true,
                    text: (last.text || "") + (data.delta || ""),
                    chunks: [...(last.chunks || []), data.delta || ""],
                    raw: [...(last.raw || []), data],
                  };
                  return [...prev.slice(0, -1), updated];
                }
              } else if (data.type === "done" || data.type === "meta") {
                if (last && last.role === "lenny") {
                  const updated = {
                    ...last,
                    raw: [...(last.raw || []), data],
                    isStreaming: false,
                    isPending: false,
                  };
                  return [...prev.slice(0, -1), updated];
                }
              }
              return prev;
            });
          } catch (error) {
            console.error("Error parsing WebSocket message:", error);
          }
        };
      } catch (error) {
        console.error("WebSocket connection error:", error);
        setIsConnected(false);
      }
    };

    connectWebSocket();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  const sendMessage = () => {
    if (!input.trim() || !isConnected) return;

    const question = input.trim();
    const userMessage = {
      role: "user",
      text: question,
      chunks: [],
      raw: [{ action: "sendMessage", question }],
      id: Date.now(),
    };

    const pendingLennyMessage = {
      role: "lenny",
      text: "",
      chunks: [],
      raw: [],
      id: Date.now() + 1,
      isPending: true, 
      isStreaming: false,
    };

    setMessages((prev) => [...prev, userMessage, pendingLennyMessage]);

    try {
      wsRef.current?.send(
        JSON.stringify({ action: "sendMessage", question })
      );
      setInput("");
      inputRef.current?.focus();
    } catch (error) {
      console.error("Error sending message:", error);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const toggleExpand = (messageId) => {
    setExpandedMessages((prev) => {
      const next = new Set(prev);
      if (next.has(messageId)) {
        next.delete(messageId);
      } else {
        next.add(messageId);
      }
      return next;
    });
  };

  return (
    <div className="lenny-chat-container">
      <div className="lenny-chat-header">
        <div className="lenny-avatar">🧠</div>
        <div className="header-content">
          <h1>Lenny Rachitsky</h1>
          <div className="connection-status">
            <span className={`status-dot ${isConnected ? "connected" : "disconnected"}`}></span>
            <span>{isConnected ? "Connected" : "Connecting..."}</span>
          </div>
        </div>
      </div>

      <div className="lenny-chat-messages">
        {messages.length === 0 && (
          <div className="empty-state">
            <div className="empty-icon">💬</div>
            <p>Start a conversation with Lenny Rachitsky</p>
            <p className="empty-hint">Ask anything and I'll help you out!</p>
          </div>
        )}

        {messages.map((message) => (
          <MessageBubble
            key={message.id}
            message={message}
            isExpanded={expandedMessages.has(message.id)}
            onToggleExpand={() => toggleExpand(message.id)}
          />
        ))}

        <div ref={chatEndRef} className="scroll-anchor" />
      </div>

      <div className="lenny-chat-input-container">
        <div className="input-wrapper">
          <input
            ref={inputRef}
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask Lenny a question..."
            disabled={!isConnected}
            className="chat-input"
          />
          <button
            onClick={sendMessage}
            disabled={!input.trim() || !isConnected}
            className="send-button"
            aria-label="Send message"
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <line x1="22" y1="2" x2="11" y2="13"></line>
              <polygon points="22 2 15 22 11 13 2 9 22 2"></polygon>
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
}

function MessageBubble({ message, isExpanded, onToggleExpand }) {
  const isUser = message.role === "user";
  const isStreaming = message.isStreaming && message.role === "lenny";
  const isPending = message.isPending && message.role === "lenny";
  const hasRawData = message.raw && message.raw.length > 0;
  const showThinking = isPending || (!message.text && !isStreaming);

  return (
    <div className={`message-wrapper ${isUser ? "user-message" : "lenny-message"}`}>
      {!isUser && (
        <div className="message-avatar" aria-label="Lenny">
          🧠
        </div>
      )}
      
      <div className="message-content-wrapper">
        <div className={`message-bubble ${isUser ? "user-bubble" : "lenny-bubble"}`}>
          {isUser ? (
            <div className="message-text">{message.text}</div>
          ) : (
            <>
              {showThinking ? (
                <div className="typing-indicator">
                  <span className="typing-dots">
                    <span></span>
                    <span></span>
                    <span></span>
                  </span>
                  <span className="typing-text">🧠 Lenny is thinking...</span>
                </div>
              ) : (
                <div className="message-text">
                  {message.text}
                  {isStreaming && <span className="streaming-cursor">▊</span>}
                </div>
              )}
            </>
          )}

          {!isUser && (hasRawData || message.text) && (
            <button
              className="expand-button"
              onClick={onToggleExpand}
              aria-label={isExpanded ? "Collapse details" : "Expand details"}
            >
              <svg
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className={isExpanded ? "expanded" : ""}
              >
                <polyline points="6 9 12 15 18 9"></polyline>
              </svg>
              <span>{isExpanded ? "Hide" : "Show"} WebSocket Stream</span>
            </button>
          )}
        </div>

        {!isUser && isExpanded && hasRawData && (
          <div className="raw-data-panel">
            <div className="raw-data-header">
              <span>WebSocket Events ({message.raw.length})</span>
            </div>
            <div className="raw-data-content">
              {message.raw.map((event, idx) => (
                <div key={idx} className="raw-event">
                  <div className="raw-event-type">{event.type || event.action || "event"}</div>
                  <pre className="raw-event-data">
                    {JSON.stringify(event, null, 2)}
                  </pre>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {isUser && (
        <div className="message-avatar user-avatar" aria-label="You">
          👤
        </div>
      )}
    </div>
  );
}
