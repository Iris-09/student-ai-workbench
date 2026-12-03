import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Bot,
  Calendar as CalendarIcon,
  Check,
  CheckSquare,
  Loader2,
  MessageSquare,
  PanelLeft,
  Plus,
  Send,
  Sparkles,
  Trash2,
  Wrench,
  X,
  Zap,
} from "lucide-react";
import {
  api,
  type ChatMessage,
  type ChatSession,
  type ProposalItem,
  type WorkspaceOverview,
} from "../lib/api";

interface Props {
  lang: "vi" | "en";
  workspaces: WorkspaceOverview[];
  onDataChanged: () => Promise<void> | void;
}

function getSessionId(s: ChatSession): string {
  return s.session_id || s.id || "";
}

function parseToolsUsed(raw: ChatMessage["tools_used"]): string[] {
  if (!raw) return [];
  if (Array.isArray(raw)) return raw.filter(Boolean);
  if (typeof raw === "string") {
    try {
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed.map(String) : [];
    } catch {
      return raw.trim() ? [raw.trim()] : [];
    }
  }
  return [];
}

function formatAgentLabel(
  agentKey: string,
  wsNameMap: Record<string, string>,
  isVi: boolean
): string {
  if (agentKey === "student_agent") {
    return isVi ? "Student Agent (Trợ lý chung)" : "Student Agent (General)";
  }
  if (wsNameMap[agentKey]) return wsNameMap[agentKey];
  const stripped = agentKey.replace(/^subject_/, "");
  if (wsNameMap[stripped]) return wsNameMap[stripped];
  return agentKey.replace(/_/g, " ");
}

const DEFAULT_SESSION_TITLES = new Set([
  "phiên chat mới",
  "cuộc trò chuyện mới",
  "new chat",
  "untitled chat",
]);

function formatSessionTitle(rawTitle: string | undefined | null, isVi: boolean): string {
  const trimmed = rawTitle?.trim() || "";
  if (!trimmed || DEFAULT_SESSION_TITLES.has(trimmed.toLowerCase())) {
    return isVi ? "Phiên chat mới" : "New chat";
  }
  return trimmed;
}

export default function ChatPage({ lang, workspaces, onDataChanged }: Props) {
  const isVi = lang === "vi";
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  const [agents, setAgents] = useState<string[]>(["student_agent"]);
  const [activeAgent, setActiveAgent] = useState<string>("student_agent");
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [proposals, setProposals] = useState<ProposalItem[]>([]);

  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [showSessions, setShowSessions] = useState(true);
  const [toast, setToast] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const wsNameMap = useMemo(
    () => Object.fromEntries(workspaces.map((w) => [w.workspace_id, w.name])),
    [workspaces]
  );

  const showToast = useCallback((type: "ok" | "err", text: string) => {
    setToast({ type, text });
    window.setTimeout(() => setToast(null), 3200);
  }, []);

  // 1. Load available agents once
  useEffect(() => {
    api
      .listAgents()
      .then((list) => {
        if (list.length > 0) {
          setAgents(list);
          if (!list.includes(activeAgent)) {
            setActiveAgent(list[0]);
          }
        }
      })
      .catch(() => {});
  }, []);

  // 2. Load sessions whenever activeAgent changes
  const loadSessions = useCallback(
    async (agentKey: string, preferSessionId?: string) => {
      try {
        const list = await api.listChatSessions(agentKey);
        setSessions(list);
        if (list.length === 0) {
          setActiveSessionId("");
          setMessages([]);
          setProposals([]);
          return;
        }
        const matched =
          preferSessionId && list.some((s) => getSessionId(s) === preferSessionId)
            ? preferSessionId
            : getSessionId(list[0]);
        setActiveSessionId(matched);
      } catch (err) {
        showToast("err", err instanceof Error ? err.message : "Failed to load sessions.");
      }
    },
    [showToast]
  );

  useEffect(() => {
    loadSessions(activeAgent);
  }, [activeAgent, loadSessions]);

  // 3. Load messages + session-scoped proposals whenever activeSessionId changes
  const loadSessionContent = useCallback(
    async (sid: string) => {
      if (!sid) return;
      setLoadingMsgs(true);
      try {
        const data = await api.getSessionMessages(sid);
        setMessages(data.messages || []);
        setProposals(data.pending_proposals || []);
      } catch (err) {
        showToast("err", err instanceof Error ? err.message : "Failed to load messages.");
      } finally {
        setLoadingMsgs(false);
      }
    },
    [showToast]
  );

  useEffect(() => {
    if (activeSessionId) {
      loadSessionContent(activeSessionId);
    }
  }, [activeSessionId, loadSessionContent]);

  // Auto-scroll to bottom
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, proposals, sending]);

  async function handleNewSession() {
    try {
      const created = await api.createChatSession(activeAgent);
      const newId = getSessionId(created);
      await loadSessions(activeAgent, newId);
      setMessages([]);
      setProposals([]);
      textareaRef.current?.focus();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to create session.");
    }
  }

  async function handleDeleteSession(sid: string) {
    try {
      await api.deleteChatSession(sid);
      const nextPrefer = sid === activeSessionId ? undefined : activeSessionId;
      await loadSessions(activeAgent, nextPrefer);
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to delete session.");
    }
  }

  async function sendPromptText(rawText: string) {
    const text = rawText.trim();
    if (!text || !activeSessionId || sending) return;

    const optimisticUser: ChatMessage = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: text,
    };
    setMessages((prev) => [...prev, optimisticUser]);
    setInput("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
    setSending(true);

    try {
      const res = await api.sendChatMessage(activeSessionId, activeAgent, text, lang);
      const assistantMsg: ChatMessage = {
        id: `asst-${Date.now()}`,
        role: "assistant",
        content: res.reply,
        tools_used: res.tools_used,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      setProposals(res.pending_proposals || []);

      // Refresh session list (in case backend auto-titled the new session) & global overview
      const updatedSessions = await api.listChatSessions(activeAgent);
      setSessions(updatedSessions);
      await onDataChanged();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to send message.";
      setMessages((prev) => [
        ...prev,
        { id: `err-${Date.now()}`, role: "assistant", content: `⚠️ ${msg}` },
      ]);
    } finally {
      setSending(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    sendPromptText(input);
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendPromptText(input);
    }
  }

  async function handleApproveProposal(p: ProposalItem) {
    try {
      await api.approveProposal(p.id);
      setProposals((prev) => prev.filter((item) => item.id !== p.id));
      showToast(
        "ok",
        isVi ? `Đã duyệt: ${p.payload.title}` : `Approved: ${p.payload.title}`
      );
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Approve failed.");
    }
  }

  async function handleDismissProposal(p: ProposalItem) {
    try {
      await api.dismissProposal(p.id);
      setProposals((prev) => prev.filter((item) => item.id !== p.id));
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Dismiss failed.");
    }
  }

  const starterPrompts = isVi
    ? [
        "Hôm nay mình có lịch học và deadline nào sắp tới?",
        "Kiểm tra email mới nhất trong Gmail giúp mình.",
        "Đề xuất 3 task cần làm tuần này cho các môn học.",
      ]
    : [
        "What schedule blocks and deadlines do I have today?",
        "Check my latest emails in Gmail.",
        "Propose 3 priority tasks for my active workspaces this week.",
      ];

  const activeSession = sessions.find((s) => getSessionId(s) === activeSessionId);

  return (
    <div className="flex h-full w-full overflow-hidden bg-[var(--bg-main)]">
      {/* LEFT SESSION PANEL */}
      {showSessions && (
        <aside className="flex w-64 shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-3">
          {/* Agent Selector */}
          <div className="mb-3">
            <label className="mb-1 block px-1 text-[10px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
              {isVi ? "Chọn AI Agent" : "Active Agent"}
            </label>
            <select
              value={activeAgent}
              onChange={(e) => setActiveAgent(e.target.value)}
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-1.5 text-xs font-medium outline-none focus:border-[var(--accent)]"
            >
              {agents.map((ag) => (
                <option key={ag} value={ag}>
                  {formatAgentLabel(ag, wsNameMap, isVi)}
                </option>
              ))}
            </select>
          </div>

          {/* New Chat Button */}
          <button
            onClick={handleNewSession}
            className="mb-3 flex w-full items-center justify-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)]"
          >
            <Plus className="h-3.5 w-3.5 text-[var(--accent)]" />
            {isVi ? "Cuộc trò chuyện mới" : "New Chat"}
          </button>

          {/* Sessions List */}
          <div className="mb-1.5 px-1 text-[10px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
            {isVi ? "Lịch sử phiên" : "Sessions"} ({sessions.length})
          </div>
          <div className="flex-1 space-y-0.5 overflow-y-auto">
            {sessions.map((s) => {
              const sid = getSessionId(s);
              const isActive = sid === activeSessionId;
              const label = formatSessionTitle(s.title, isVi);
              return (
                <div
                  key={sid}
                  className={`group flex items-center justify-between gap-1 rounded-lg px-2 py-1.5 text-xs transition ${
                    isActive
                      ? "bg-[var(--bg-hover)] font-medium text-[var(--text-primary)]"
                      : "text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <button
                    onClick={() => setActiveSessionId(sid)}
                    className="flex min-w-0 flex-1 items-center gap-2 text-left"
                  >
                    <MessageSquare className="h-3.5 w-3.5 shrink-0 opacity-70" />
                    <span className="truncate">{label}</span>
                  </button>
                  <button
                    onClick={() => handleDeleteSession(sid)}
                    className="rounded p-1 opacity-0 transition group-hover:opacity-100 hover:text-red-400"
                    title={isVi ? "Xóa phiên chat" : "Delete session"}
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              );
            })}
          </div>
        </aside>
      )}

      {/* MAIN CHAT COLUMN */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Top Bar */}
        <header className="flex h-12 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] px-4">
          <div className="flex min-w-0 items-center gap-2.5">
            <button
              onClick={() => setShowSessions((v) => !v)}
              className="rounded-md p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              title={isVi ? "Ẩn/hiện danh sách phiên" : "Toggle sessions"}
            >
              <PanelLeft className="h-4 w-4" />
            </button>
            <div className="flex min-w-0 items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-md bg-[var(--accent)]/15 px-2 py-0.5 text-[11px] font-semibold text-[var(--accent)]">
                <Bot className="h-3 w-3" />
                {formatAgentLabel(activeAgent, wsNameMap, isVi)}
              </span>
              {activeSession && (
                <span className="truncate text-xs text-[var(--text-muted)]">
                  / {formatSessionTitle(activeSession.title, isVi)}
                </span>
              )}
            </div>
          </div>

          <button
            onClick={handleNewSession}
            className="flex items-center gap-1 rounded-md border border-[var(--border-subtle)] px-2.5 py-1 text-xs text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
          >
            <Plus className="h-3.5 w-3.5" />
            {isVi ? "Mới" : "New"}
          </button>
        </header>

        {/* Toast */}
        {toast && (
          <div className="fixed top-4 right-5 z-50">
            <div
              className={`rounded-lg border px-3.5 py-2 text-xs font-medium shadow-xl ${
                toast.type === "ok"
                  ? "border-emerald-500/30 bg-zinc-900/95 text-emerald-400"
                  : "border-red-500/30 bg-zinc-900/95 text-red-400"
              }`}
            >
              {toast.text}
            </div>
          </div>
        )}

        {/* Messages Stream */}
        <div className="flex-1 overflow-y-auto px-6 py-6">
          <div className="mx-auto max-w-3xl space-y-6">
            {loadingMsgs ? (
              <div className="flex items-center justify-center py-16 text-xs text-[var(--text-muted)]">
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                {isVi ? "Đang tải lịch sử chat..." : "Loading messages..."}
              </div>
            ) : messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-center">
                <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-[var(--accent)]/15 text-[var(--accent)]">
                  <Sparkles className="h-5 w-5" />
                </div>
                <h2 className="text-base font-semibold">
                  {formatAgentLabel(activeAgent, wsNameMap, isVi)}
                </h2>
                <p className="mt-1 max-w-md text-xs text-[var(--text-muted)]">
                  {isVi
                    ? "Hỏi về lịch học, deadline, Gmail, hoặc nhờ Agent đề xuất task & lịch mới với thẻ duyệt 1 chạm."
                    : "Ask about your schedule, deadlines, Gmail, or let the agent propose tasks & blocks with 1-click approval."}
                </p>

                <div className="mt-6 grid w-full max-w-xl grid-cols-1 gap-2 sm:grid-cols-3">
                  {starterPrompts.map((prompt) => (
                    <button
                      key={prompt}
                      onClick={() => sendPromptText(prompt)}
                      className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3 text-left text-xs leading-relaxed text-[var(--text-muted)] transition hover:border-[var(--accent)]/60 hover:text-[var(--text-primary)]"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m, idx) => {
                const isUser = m.role === "user";
                const tools = parseToolsUsed(m.tools_used);
                return (
                  <div
                    key={m.id ?? idx}
                    className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                  >
                    {!isUser && (
                      <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] text-[var(--accent)]">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    <div
                      className={
                        isUser
                          ? "max-w-[78%] rounded-2xl bg-[var(--bg-hover)] px-4 py-2.5 text-sm leading-relaxed text-[var(--text-primary)]"
                          : "min-w-0 flex-1"
                      }
                    >
                      {!isUser && tools.length > 0 && (
                        <div className="mb-2 flex flex-wrap items-center gap-1.5">
                          {tools.map((tool, tIdx) => (
                            <span
                              key={`${tool}-${tIdx}`}
                              className="inline-flex items-center gap-1 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] px-2 py-0.5 text-[10.5px] text-[var(--text-muted)]"
                            >
                              <Wrench className="h-2.5 w-2.5 text-[var(--accent)]" />
                              {tool}
                            </span>
                          ))}
                        </div>
                      )}

                      {isUser ? (
                        <div className="whitespace-pre-wrap">{m.content}</div>
                      ) : (
                        <div className="notion-prose">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>
                            {m.content}
                          </ReactMarkdown>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}

            {/* Thinking indicator */}
            {sending && (
              <div className="flex items-center gap-3">
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] text-[var(--accent)]">
                  <Loader2 className="h-4 w-4 animate-spin" />
                </div>
                <span className="text-xs text-[var(--text-muted)]">
                  {isVi ? "Agent đang xử lý..." : "Agent is thinking..."}
                </span>
              </div>
            )}

            {/* SESSION-SCOPED 1-CLICK APPROVAL CARDS */}
            {proposals.length > 0 && (
              <div className="space-y-2.5 pt-2">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
                  <Zap className="h-3.5 w-3.5 text-amber-400" />
                  {isVi
                    ? `Đề xuất chờ duyệt trong phiên này (${proposals.length})`
                    : `Pending Proposals in This Session (${proposals.length})`}
                </div>
                {proposals.map((p) => {
                  const isSchedule = p.kind === "create_schedule_block";
                  return (
                    <div
                      key={p.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3.5 shadow-xs"
                    >
                      <div className="min-w-0 flex-1 border-l-2 border-[var(--accent)] pl-3">
                        <div className="flex items-center gap-1.5 text-xs font-semibold">
                          {isSchedule ? (
                            <CalendarIcon className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                          ) : (
                            <CheckSquare className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                          )}
                          <span className="truncate">{p.payload.title}</span>
                        </div>
                        <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-[var(--text-muted)]">
                          <span>
                            {wsNameMap[p.payload.workspace_id] || p.payload.workspace_id}
                          </span>
                          {p.payload.priority && (
                            <span className="rounded bg-[var(--bg-hover)] px-1.5 py-0.5 uppercase">
                              {p.payload.priority}
                            </span>
                          )}
                          {p.payload.deadline && (
                            <span>· 📅 {p.payload.deadline.slice(0, 10)}</span>
                          )}
                          {p.payload.start_time && p.payload.end_time && (
                            <span>
                              · 🕒 {p.payload.start_time.replace("T", " ").slice(0, 16)} →{" "}
                              {p.payload.end_time.slice(11, 16)}
                            </span>
                          )}
                        </div>
                        {p.reason && (
                          <p className="mt-1 text-[11px] text-[var(--text-muted)]">
                            {p.reason}
                          </p>
                        )}
                      </div>

                      <div className="flex shrink-0 items-center gap-1.5">
                        <button
                          onClick={() => handleApproveProposal(p)}
                          className="flex items-center gap-1 rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-medium text-white hover:opacity-90"
                        >
                          <Check className="h-3.5 w-3.5" />
                          {isVi ? "Duyệt" : "Approve"}
                        </button>
                        <button
                          onClick={() => handleDismissProposal(p)}
                          className="rounded-lg border border-[var(--border-subtle)] p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-red-400"
                          title={isVi ? "Bỏ qua" : "Dismiss"}
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        </div>

        {/* BOTTOM INPUT BAR */}
        <div className="shrink-0 border-t border-[var(--border-subtle)] bg-[var(--bg-main)] px-6 py-3.5">
          <form
            onSubmit={handleSubmit}
            className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] px-3 py-2 focus-within:border-[var(--accent)]"
          >
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = "auto";
                e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
              }}
              onKeyDown={handleKeyDown}
              placeholder={
                isVi
                  ? "Nhắn cho Agent... (Enter để gửi, Shift+Enter xuống dòng)"
                  : "Message the agent... (Enter to send, Shift+Enter for newline)"
              }
              className="max-h-40 min-h-6 flex-1 resize-none bg-transparent py-1 text-sm leading-relaxed outline-none"
            />
            <button
              type="submit"
              disabled={sending || !input.trim() || !activeSessionId}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[var(--accent)] text-white transition hover:opacity-90 disabled:opacity-35"
            >
              {sending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}