import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router";
import { Bot, X } from "lucide-react";
import { useAuth } from "../../app/providers/AuthProvider";
import { ApiError } from "../../lib/api/errors";
import { toast } from "../../lib/toast";
import {
  listConversations,
  type ChatMode,
  type ConversationSummary,
} from "../../lib/api/services/chatService";
import { ChatComposer } from "./ChatComposer";
import { ChatHeader } from "./ChatHeader";
import { ChatHistoryPanel } from "./ChatHistoryPanel";
import { ChatMessageList } from "./ChatMessageList";
import {
  buildAssistantMessage,
  cancelChatAction,
  confirmChatAction,
  dispatchChatTurn,
  loadSavedConversation,
  removeSavedConversation,
  sendTurnFeedback,
} from "./chatActionHandlers";
import {
  extractPageContext,
  getAllowedChatModes,
  getModeMeta,
  MAX_MESSAGE_LENGTH,
  resolveActiveChatMode,
  type ChatMessage,
} from "./chatHelpers";
import "../../styles/chat-actions.css";

export function ChatWidget({
  onActionSuccess,
  defaultMode,
}: {
  onActionSuccess?: (actionType: string) => void;
  defaultMode?: ChatMode;
} = {}) {
  const auth = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const allowedModes = getAllowedChatModes(auth.isAuthenticated, auth.user?.roles);

  // Keep first 11 useState slots stable (isOpen=0, input=1, messages=2, ..., isExpanded=10).
  const [isOpen, setIsOpen] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [conversationId, setConversationId] = useState<string>();
  const [isSending, setIsSending] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string>("Trợ lý đang trả lời…");
  const [showHistory, setShowHistory] = useState(false);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [isLoadingHistory, setIsLoadingHistory] = useState(false);
  const [streamingAnswer, setStreamingAnswer] = useState("");
  const [isExpanded, setIsExpanded] = useState(false);
  const [selectedMode, setSelectedMode] = useState<ChatMode | null>(null);

  const chatMode: ChatMode = resolveActiveChatMode(selectedMode ?? defaultMode ?? null, allowedModes);
  const meta = getModeMeta(chatMode);

  const requestVersion = useRef(0);
  const previousMode = useRef<ChatMode>(chatMode);
  const nextMessageId = useRef(0);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const closePanel = useCallback(() => {
    setIsOpen(false);
    launcherRef.current?.focus();
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") closePanel();
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [closePanel, isOpen]);

  useEffect(() => {
    if (isOpen && auth.isAuthenticated && !showHistory) inputRef.current?.focus();
  }, [isOpen, auth.isAuthenticated, showHistory]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending, statusMessage, streamingAnswer]);

  useEffect(() => {
    requestVersion.current += 1;
    return () => {
      requestVersion.current += 1;
    };
  }, []);

  useEffect(() => {
    if (previousMode.current === chatMode) return;
    previousMode.current = chatMode;
    requestVersion.current += 1;
    setConversationId(undefined);
    setMessages([]);
    setConversations([]);
    setShowHistory(false);
    setIsSending(false);
    setStreamingAnswer("");
    setStatusMessage("Trợ lý đang trả lời…");
  }, [chatMode]);

  const refreshConversations = useCallback(async () => {
    if (!auth.isAuthenticated || typeof listConversations !== "function") return;
    setIsLoadingHistory(true);
    try {
      setConversations(await listConversations(20, chatMode));
    } catch {
      // Keep chat usable even if history fetch fails transiently.
    } finally {
      setIsLoadingHistory(false);
    }
  }, [auth.isAuthenticated, chatMode]);

  const startNewConversation = useCallback(() => {
    requestVersion.current += 1;
    setConversationId(undefined);
    setMessages([]);
    setIsSending(false);
    setStreamingAnswer("");
    setShowHistory(false);
    inputRef.current?.focus();
  }, []);

  const openConversation = useCallback(async (id: string) => {
    setIsLoadingHistory(true);
    const loaded = await loadSavedConversation(id, chatMode, () => ++nextMessageId.current);
    if (loaded) {
      setConversationId(loaded.id);
      setMessages(loaded.messages);
      setShowHistory(false);
    }
    setIsLoadingHistory(false);
  }, [chatMode]);

  const handleDeleteConversation = useCallback(async (id: string) => {
    const removed = await removeSavedConversation(id, chatMode, setConversations);
    if (removed && conversationId === id) {
      setConversationId(undefined);
      setMessages([]);
    }
  }, [chatMode, conversationId]);

  const toggleHistory = useCallback(() => {
    setShowHistory((open) => {
      const next = !open;
      if (next) void refreshConversations();
      return next;
    });
  }, [refreshConversations]);

  const submitMessageText = async (rawMessage: string) => {
    const message = rawMessage.trim();
    if (!auth.isAuthenticated || isSending || !message || message.length > MAX_MESSAGE_LENGTH) return;

    const version = requestVersion.current;
    const previousConversationId = conversationId;
    const pageContext = extractPageContext(location.pathname);
    setInput("");
    setShowHistory(false);
    setStatusMessage("Trợ lý đang trả lời…");
    setStreamingAnswer("");
    const messageId = ++nextMessageId.current;
    setMessages((current) => [...current, { id: messageId, role: "user", content: message }]);
    setIsSending(true);

    const onStatus = (status: { message?: string }) => {
      if (version === requestVersion.current && status.message) setStatusMessage(status.message);
    };
    const onDelta = (delta: string) => {
      if (version === requestVersion.current && delta) setStreamingAnswer((prev) => prev + delta);
    };

    try {
      const response = await dispatchChatTurn({
        message,
        chatMode,
        conversationId: previousConversationId,
        pageContext,
        onStatus,
        onDelta,
      });
      if (version !== requestVersion.current) return;
      setStreamingAnswer("");
      setConversationId(response.conversation_id);
      setMessages((current) => [
        ...current,
        buildAssistantMessage(++nextMessageId.current, response),
      ]);
    } catch (cause) {
      if (version !== requestVersion.current) return;
      setStreamingAnswer("");
      setInput(message);
      toast.error(
        cause instanceof ApiError && cause.status === 401
          ? "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
          : "Không thể gửi tin nhắn lúc này. Vui lòng thử lại.",
      );
      setMessages((current) => current.filter((item) => item.id !== messageId));
    } finally {
      if (version === requestVersion.current) {
        setIsSending(false);
        setStreamingAnswer("");
        setStatusMessage("Trợ lý đang trả lời…");
      }
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    await submitMessageText(input);
  };

  return (
    <div className="chat-widget">
      {isOpen && (
        <section
          id="chat-panel"
          className={`chat-panel${isExpanded ? " chat-panel-expanded" : ""}`}
          aria-label={meta.title}
        >
          <ChatHeader
            title={meta.title}
            subtitle={meta.subtitle}
            isAuthenticated={auth.isAuthenticated}
            isExpanded={isExpanded}
            allowedModes={allowedModes}
            activeMode={chatMode}
            onSelectMode={(next) => setSelectedMode(next)}
            onToggleExpand={() => setIsExpanded((expanded) => !expanded)}
            onToggleHistory={toggleHistory}
            onNewConversation={startNewConversation}
            onClose={closePanel}
          />

          <div className="chat-messages" role="log" aria-live="polite" aria-relevant="additions">
            {!auth.isAuthenticated ? (
              <div className="chat-welcome">
                <p>Đăng nhập để trò chuyện với trợ lý mua sắm.</p>
                <button
                  className="chat-login-button"
                  type="button"
                  onClick={() =>
                    navigate("/auth/login", {
                      state: { from: location.pathname + location.search },
                    })
                  }
                >
                  Đăng nhập
                </button>
              </div>
            ) : showHistory ? (
              <ChatHistoryPanel
                conversations={conversations}
                isLoading={isLoadingHistory}
                onClose={() => setShowHistory(false)}
                onOpen={(id) => void openConversation(id)}
                onDelete={(id) => void handleDeleteConversation(id)}
              />
            ) : (
              <ChatMessageList
                messages={messages}
                welcomeMessage={meta.welcome}
                quickPrompts={meta.quickPrompts}
                isSending={isSending}
                statusMessage={statusMessage}
                streamingAnswer={streamingAnswer}
                messagesEndRef={messagesEndRef}
                onQuickPrompt={(prompt) => void submitMessageText(prompt)}
                onConfirmAction={(id) =>
                  void confirmChatAction(id, messages, setMessages, onActionSuccess)
                }
                onCancelAction={(id) => cancelChatAction(id, setMessages)}
                onFeedback={(id, val) => void sendTurnFeedback(id, val, messages, setMessages)}
              />
            )}
          </div>

          {auth.isAuthenticated && (
            <ChatComposer
              input={input}
              isSending={isSending}
              inputRef={inputRef}
              onChange={setInput}
              onSubmit={handleSubmit}
            />
          )}
        </section>
      )}

      <button
        className="chat-launcher"
        type="button"
        aria-label={isOpen ? `Đóng ${meta.title.toLowerCase()}` : `Mở ${meta.title.toLowerCase()}`}
        aria-expanded={isOpen}
        aria-controls={isOpen ? "chat-panel" : undefined}
        ref={launcherRef}
        onClick={() => setIsOpen((open) => !open)}
      >
        {isOpen ? <X size={23} /> : <Bot size={23} />}
      </button>
    </div>
  );
}
