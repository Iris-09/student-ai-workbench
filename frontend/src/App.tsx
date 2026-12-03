import { check, type Update } from "@tauri-apps/plugin-updater";
import { relaunch } from "@tauri-apps/plugin-process";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  BookOpen,
  Brain,
  Calendar as CalendarIcon,
  Check,
  CheckSquare,
  FolderKanban,
  Home,
  KeyRound,
  Loader2,
  MessageSquare,
  Moon,
  Plus,
  Search,
  Settings,
  Sun,
  X,
  Zap,
} from "lucide-react";
import {
  api,
  type ProposalItem,
  type QuickNote,
  type SystemStatus,
  type TaskItem,
  type WorkspaceOverview,
} from "./lib/api";
import SchedulePage from "./pages/SchedulePage";
import ChatPage from "./pages/ChatPage";
import TasksPage from "./pages/TasksPage";
import MemoryPage from "./pages/MemoryPage";
import SubjectsPage from "./pages/SubjectsPage";

type PageKey = "overview" | "chat" | "tasks" | "schedule" | "subject" | "memory";
type Lang = "vi" | "en";

interface SearchResultPayload {
  query: string;
  total: number;
  results: Record<string, unknown[]>;
}

const COPY = {
  vi: {
    navGroup: "KHÔNG GIAN LÀM VIỆC",
    overview: "Tổng quan",
    chat: "Chat AI Agents",
    tasks: "Công việc & Handoff",
    schedule: "Lịch học & Calendar",
    subject: "Môn học (Subjects)",
    memory: "Hồ sơ & Bộ nhớ",
    searchPh: "Tìm kiếm... (Ctrl+K)",
    quickCapture: "Ghi chú nhanh",
    quickNotePh: "Vd: Nộp slide tuần sau...",
    noQuickNotes: "Chưa có ghi chú nào.",
    settings: "Cấu hình & Hệ thống",
    focusMode: "Focus Mode (Ngắn gọn)",
    workspaces: "WORKSPACES",
    upcoming: "Hạn trong 7 ngày tới",
    overdue: "Quá hạn",
    noUpcoming: "Không có hạn chót nào trong 7 ngày tới.",
    noOverdue: "Tuyệt vời — không có task nào quá hạn.",
    proposals: "ĐỀ XUẤT CHỜ DUYỆT",
    approve: "Duyệt",
    progress: "Tiến độ",
    notUpdated: "Chưa cập nhật",
    open: "Đang mở",
    overdueLbl: "Quá hạn",
    nextDl: "Hạn gần nhất",
    none: "Không có",
    subjectTag: "Môn học",
    projectTag: "Dự án",
    greetingMorning: "Chào buổi sáng",
    greetingAfternoon: "Chào buổi chiều",
    greetingEvening: "Chào buổi tối",
    overviewSub: "Theo dõi môn học, đồ án, deadline và lịch trình của bạn tại một nơi.",
    onboardingTitle: "Chào mừng tới AI Workbench",
    onboardingSub: "Dán Google Gemini API Key miễn phí để bắt đầu sử dụng các AI Agent.",
    saveKey: "Lưu API Key & Bắt đầu",
  },
  en: {
    navGroup: "WORKSPACE",
    overview: "Overview",
    chat: "AI Agents Chat",
    tasks: "Tasks & Handoff",
    schedule: "Schedule & Calendar",
    subject: "Subjects & Notes",
    memory: "Profile & Memory",
    searchPh: "Search... (Ctrl+K)",
    quickCapture: "Quick Capture",
    quickNotePh: "e.g. Submit slides next week...",
    noQuickNotes: "No pending quick notes.",
    settings: "Settings & System",
    focusMode: "Focus Mode (Concise)",
    workspaces: "WORKSPACES",
    upcoming: "Due in Next 7 Days",
    overdue: "Overdue Tasks",
    noUpcoming: "No upcoming deadlines in the next 7 days.",
    noOverdue: "All clear — no overdue tasks.",
    proposals: "PENDING PROPOSALS",
    approve: "Approve",
    progress: "Progress",
    notUpdated: "Not updated",
    open: "Open",
    overdueLbl: "Overdue",
    nextDl: "Next deadline",
    none: "None",
    subjectTag: "Subject",
    projectTag: "Project",
    greetingMorning: "Good morning",
    greetingAfternoon: "Good afternoon",
    greetingEvening: "Good evening",
    overviewSub: "Track your study workspaces, personal projects, and calendar in one place.",
    onboardingTitle: "Welcome to AI Workbench",
    onboardingSub: "Paste your free Google Gemini API Key to activate the AI Agents.",
    saveKey: "Save API Key & Continue",
  },
} as const;

function resolveSearchGroupTarget(group: string): PageKey {
  const g = group.toLowerCase();
  if (g.includes("task")) return "tasks";
  if (g.includes("schedule") || g.includes("calendar") || g.includes("event")) return "schedule";
  if (g.includes("note") || g.includes("subject") || g.includes("source")) return "subject";
  if (g.includes("mem") || g.includes("profile")) return "memory";
  if (g.includes("chat") || g.includes("message")) return "chat";
  return "overview";
}

function formatSearchItem(item: unknown): {
  title: string;
  subtitle: string;
  subjectId?: string;
} {
  if (typeof item === "string") return { title: item, subtitle: "" };
  if (item && typeof item === "object") {
    const obj = item as Record<string, unknown>;
    const title = String(
      obj.title || obj.name || obj.filename || obj.content || obj.text || "Untitled"
    );
    const parts: string[] = [];
    if (obj.workspace_id) parts.push(String(obj.workspace_id));
    if (obj.deadline) parts.push(String(obj.deadline).slice(0, 10));
    if (obj.start_time) parts.push(String(obj.start_time).replace("T", " ").slice(0, 16));
    if (obj.status) parts.push(String(obj.status));
    if (obj.category) parts.push(String(obj.category));
    const subjectId =
      typeof obj.subject_id === "string"
        ? obj.subject_id
        : typeof obj.workspace_id === "string"
          ? obj.workspace_id
          : undefined;
    return { title, subtitle: parts.join(" · "), subjectId };
  }
  return { title: String(item), subtitle: "" };
}

export default function App() {
  const [dark, setDark] = useState(true);
  const [mono, setMono] = useState(true);
  const [lang, setLang] = useState<Lang>("vi");
  const [page, setPage] = useState<PageKey>("overview");
  const [selectedSubjectId, setSelectedSubjectId] = useState<string | null>(null);
  const [showSettings, setShowSettings] = useState(false);

  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [workspaces, setWorkspaces] = useState<WorkspaceOverview[]>([]);
  const [upcoming, setUpcoming] = useState<TaskItem[]>([]);
  const [overdue, setOverdue] = useState<TaskItem[]>([]);
  const [quickNotes, setQuickNotes] = useState<QuickNote[]>([]);
  const [proposals, setProposals] = useState<ProposalItem[]>([]);
  const [newNote, setNewNote] = useState("");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [booting, setBooting] = useState(true);
  const [availableUpdate, setAvailableUpdate] = useState<Update | null>(null);
  const [updatingApp, setUpdatingApp] = useState(false);

  // Global Search Modal
  const [searchText, setSearchText] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const [searching, setSearching] = useState(false);
  const [searchData, setSearchData] = useState<SearchResultPayload | null>(null);

  const t = COPY[lang];
  const isVi = lang === "vi";

  useEffect(() => {
    if (typeof window === "undefined" || !("__TAURI_INTERNALS__" in window)) return;
    check()
      .then((update) => {
        if (update?.available) setAvailableUpdate(update);
      })
      .catch(() => {});
  }, []);

  async function handleInstallUpdate() {
    if (!availableUpdate || updatingApp) return;
    setUpdatingApp(true);
    try {
      await availableUpdate.downloadAndInstall();
      await relaunch();
    } catch {
      setUpdatingApp(false);
    }
  }

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    document.body.classList.toggle("font-mono-mode", mono);
  }, [mono]);

  // Ctrl+K / Cmd+K opens Global Search
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen(true);
      } else if (e.key === "Escape") {
        setSearchOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  async function refreshAll() {
    try {
      setErrorMsg(null);
      const [st, ws, up, ov, qn, pr] = await Promise.all([
        api.getStatus(),
        api.getWorkspacesOverview(),
        api.getUpcomingTasks(7),
        api.getOverdueTasks(),
        api.listQuickNotes(),
        api.listProposals(),
      ]);
      setStatus(st);
      setWorkspaces(ws);
      setUpcoming(up);
      setOverdue(ov);
      setQuickNotes(qn);
      setProposals(pr);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to connect to FastAPI backend.");
    }
  }

  useEffect(() => {
    let cancelled = false;
    async function boot() {
      for (let attempt = 0; attempt < 35; attempt++) {
        if (cancelled) return;
        try {
          await api.getStatus();
          if (cancelled) return;
          await refreshAll();
          if (!cancelled) setBooting(false);
          return;
        } catch {
          await new Promise((r) => window.setTimeout(r, 700));
        }
      }
      if (!cancelled) {
        setErrorMsg("Không thể kết nối tới máy chủ nội bộ (cổng 8000).");
        setBooting(false);
      }
    }
    boot();
    return () => {
      cancelled = true;
    };
  }, []);

  async function runGlobalSearch(rawQuery: string) {
    const q = rawQuery.trim();
    setSearchOpen(true);
    if (!q) {
      setSearchData(null);
      return;
    }
    setSearching(true);
    try {
      const res = await api.searchGlobal(q);
      setSearchData(res);
    } catch {
      setSearchData({ query: q, total: 0, results: {} });
    } finally {
      setSearching(false);
    }
  }

  function handleSidebarSearchSubmit(e: FormEvent) {
    e.preventDefault();
    runGlobalSearch(searchText);
  }

  const wsNameMap = Object.fromEntries(workspaces.map((w) => [w.workspace_id, w.name]));

  const hour = new Date().getHours();
  const greeting =
    hour < 12 ? t.greetingMorning : hour < 18 ? t.greetingAfternoon : t.greetingEvening;

  async function handleAddQuickNote(e: FormEvent) {
    e.preventDefault();
    if (!newNote.trim()) return;
    await api.addQuickNote(newNote.trim());
    setNewNote("");
    setQuickNotes(await api.listQuickNotes());
  }

  async function handleSaveApiKey(e: FormEvent) {
    e.preventDefault();
    if (!apiKeyInput.trim()) return;
    await api.saveApiKey(apiKeyInput.trim());
    setApiKeyInput("");
    await refreshAll();
  }

  function handleOpenWorkspace(ws: WorkspaceOverview) {
    if (ws.type === "subject") {
      setSelectedSubjectId(ws.workspace_id);
      setPage("subject");
    } else {
      setPage("tasks");
    }
  }

  const navItems: { key: PageKey; label: string; icon: ReactNode }[] = [
    { key: "overview", label: t.overview, icon: <Home className="h-4 w-4" /> },
    { key: "chat", label: t.chat, icon: <MessageSquare className="h-4 w-4" /> },
    { key: "tasks", label: t.tasks, icon: <CheckSquare className="h-4 w-4" /> },
    { key: "schedule", label: t.schedule, icon: <CalendarIcon className="h-4 w-4" /> },
    { key: "subject", label: t.subject, icon: <BookOpen className="h-4 w-4" /> },
    { key: "memory", label: t.memory, icon: <Brain className="h-4 w-4" /> },
  ];

  const isFullBleed = page === "schedule" || page === "chat";

  const searchGroups = Object.entries(searchData?.results || {}).filter(
    ([, items]) => Array.isArray(items) && items.length > 0
  );

  if (booting) {
    return (
      <div className="flex h-screen w-screen flex-col items-center justify-center gap-3 bg-[var(--bg-main)] text-[var(--text-primary)]">
        <Loader2 className="h-7 w-7 animate-spin text-[var(--accent)]" />
        <div className="text-sm font-semibold">🎓 AI Workbench</div>
        <div className="text-xs text-[var(--text-muted)]">
          {isVi ? "Đang khởi động hệ thống AI nội bộ..." : "Starting local AI backend..."}
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[var(--bg-main)] text-[var(--text-primary)]">
      {/* SIDEBAR */}
      <aside className="flex w-64 shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-3">
        <div className="mb-3 flex items-center justify-between px-1.5">
          <div>
            <div className="text-sm font-semibold tracking-tight">🎓 AI Workbench</div>
            <div className="text-[11px] text-[var(--text-muted)]">Desktop v2</div>
          </div>
          <button
            onClick={() => setDark((d) => !d)}
            className="rounded-md p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
            title="Toggle theme"
          >
            {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>

        {/* Global Search */}
        <form onSubmit={handleSidebarSearchSubmit} className="relative mb-4">
          <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-[var(--text-muted)]" />
          <input
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder={t.searchPh}
            className="w-full rounded-lg border border-[var(--border-subtle)] bg-transparent py-1.5 pr-3 pl-8 text-xs outline-none focus:border-[var(--accent)]"
          />
        </form>

        {/* Navigation */}
        <div className="mb-1.5 px-2 text-[10px] font-semibold tracking-wider text-[var(--text-muted)]">
          {t.navGroup}
        </div>
        <nav className="space-y-0.5">
          {navItems.map((item) => {
            const active = page === item.key;
            return (
              <button
                key={item.key}
                onClick={() => setPage(item.key)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs font-medium transition ${
                  active
                    ? "bg-[var(--bg-hover)] text-[var(--text-primary)]"
                    : "text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                }`}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Quick Capture */}
        <div className="mt-5 flex-1 overflow-y-auto border-t border-[var(--border-subtle)] pt-3">
          <div className="mb-2 flex items-center justify-between px-1 text-[11px] font-semibold text-[var(--text-muted)]">
            <span>📝 {t.quickCapture}</span>
            {quickNotes.length > 0 && <span>{quickNotes.length}</span>}
          </div>
          <form onSubmit={handleAddQuickNote} className="mb-2 flex gap-1">
            <input
              value={newNote}
              onChange={(e) => setNewNote(e.target.value)}
              placeholder={t.quickNotePh}
              className="min-w-0 flex-1 rounded-md border border-[var(--border-subtle)] bg-transparent px-2 py-1 text-xs outline-none focus:border-[var(--accent)]"
            />
            <button
              type="submit"
              className="rounded-md border border-[var(--border-subtle)] px-2 py-1 text-xs hover:bg-[var(--bg-hover)]"
            >
              <Plus className="h-3.5 w-3.5" />
            </button>
          </form>
          {quickNotes.length === 0 ? (
            <p className="px-1 text-[11px] text-[var(--text-muted)]">{t.noQuickNotes}</p>
          ) : (
            <ul className="space-y-1">
              {quickNotes.slice(0, 6).map((qn) => (
                <li
                  key={qn.id}
                  className="group flex items-start justify-between gap-1.5 rounded-md px-1.5 py-1 text-xs hover:bg-[var(--bg-hover)]"
                >
                  <span className="line-clamp-2 text-[var(--text-muted)]">• {qn.content}</span>
                  <button
                    onClick={async () => {
                      await api.deleteQuickNote(qn.id);
                      setQuickNotes(await api.listQuickNotes());
                    }}
                    className="opacity-0 transition group-hover:opacity-100"
                  >
                    <X className="h-3.5 w-3.5 text-[var(--text-muted)] hover:text-red-400" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Footer status + Settings */}
        <div className="mt-2 border-t border-[var(--border-subtle)] pt-2.5">
          <div className="mb-2 flex items-center gap-3 px-1.5 text-[11px] text-[var(--text-muted)]">
            <span className="flex items-center gap-1.5">
              <span
                className={`h-2 w-2 rounded-full ${
                  status?.calendar.google_token_authorized ? "bg-emerald-500" : "bg-zinc-500"
                }`}
              />
              Calendar
            </span>
            <span className="flex items-center gap-1.5">
              <span
                className={`h-2 w-2 rounded-full ${
                  status?.gmail.gmail_token_authorized ? "bg-emerald-500" : "bg-zinc-500"
                }`}
              />
              Gmail ({status?.gmail.account_count ?? 0})
            </span>
          </div>
          {availableUpdate && (
          <button
            onClick={handleInstallUpdate}
            disabled={updatingApp}
            className="mb-2 flex w-full items-center justify-between rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-2 text-left text-xs font-medium text-emerald-400 hover:bg-emerald-500/25 disabled:opacity-50"
          >
            <span>
              {updatingApp
                ? isVi
                  ? "Đang tải bản cập nhật..."
                  : "Updating..."
                : isVi
                  ? `Có bản mới v${availableUpdate.version}`
                  : `Update v${availableUpdate.version}`}
            </span>
          </button>
        )}
          <button
            onClick={() => setShowSettings(true)}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
          >
            <Settings className="h-3.5 w-3.5" />
            <span>{t.settings}</span>
          </button>
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <main
        className={`flex-1 ${
          isFullBleed ? "overflow-hidden p-0" : "overflow-y-auto px-10 py-8"
        }`}
      >
        {errorMsg && !isFullBleed && (
          <div className="mb-6 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-400">
            ⚠️ {errorMsg} — Hãy chắc chắn FastAPI đang chạy ở cổng 8000.
          </div>
        )}

        {page === "overview" ? (
          <div className="mx-auto max-w-5xl space-y-8">
            {/* Header */}
            <div>
              <div className="text-xs text-[var(--text-muted)]">AI Workbench</div>
              <h1 className="mt-1 text-3xl font-bold tracking-tight">
                {greeting}, {status?.user_name || "Hoàng"}
              </h1>
              <p className="mt-1 text-sm text-[var(--text-muted)]">{t.overviewSub}</p>
            </div>

            {/* Pending Proposals */}
            {proposals.length > 0 && (
              <section>
                <div className="mb-3 flex items-center gap-1.5 text-xs font-semibold tracking-wider text-[var(--text-muted)]">
                  <Zap className="h-3.5 w-3.5 text-amber-400" />
                  {t.proposals} ({proposals.length})
                </div>
                <div className="space-y-2.5">
                  {proposals.map((p) => (
                    <div
                      key={p.id}
                      className="flex items-center justify-between gap-4 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4"
                    >
                      <div className="border-l-2 border-[var(--accent)] pl-3">
                        <div className="text-sm font-semibold">{p.payload.title}</div>
                        <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[var(--text-muted)]">
                          <span>{wsNameMap[p.payload.workspace_id] || p.payload.workspace_id}</span>
                          {p.payload.deadline && <span>· 📅 {p.payload.deadline.slice(0, 10)}</span>}
                        </div>
                        {p.reason && (
                          <p className="mt-1 text-xs text-[var(--text-muted)]">{p.reason}</p>
                        )}
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <button
                          onClick={async () => {
                            await api.approveProposal(p.id);
                            await refreshAll();
                          }}
                          className="flex items-center gap-1 rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-medium text-white hover:opacity-90"
                        >
                          <Check className="h-3.5 w-3.5" />
                          {t.approve}
                        </button>
                        <button
                          onClick={async () => {
                            await api.dismissProposal(p.id);
                            await refreshAll();
                          }}
                          className="rounded-lg border border-[var(--border-subtle)] p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Workspaces Grid */}
            <section>
              <div className="mb-3 text-xs font-semibold tracking-wider text-[var(--text-muted)]">
                {t.workspaces}
              </div>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                {workspaces.map((ws) => {
                  const pct = ws.progress_percent ?? 0;
                  const openCount = ws.todo + ws.in_progress + ws.blocked;
                  return (
                    <button
                      key={ws.workspace_id}
                      type="button"
                      onClick={() => handleOpenWorkspace(ws)}
                      className="flex cursor-pointer flex-col justify-between rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 text-left transition hover:border-[var(--accent)]/60 hover:bg-[var(--bg-hover)]/40"
                    >
                      <div>
                        <div className="flex items-start gap-2 text-sm font-semibold">
                          <FolderKanban className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" />
                          <span>{ws.name}</span>
                        </div>
                        <span
                          className={`mt-2 inline-block rounded px-2 py-0.5 text-[11px] font-semibold ${
                            ws.type === "subject"
                              ? "bg-purple-500/15 text-purple-400"
                              : "bg-blue-500/15 text-blue-400"
                          }`}
                        >
                          {ws.type === "subject" ? t.subjectTag : t.projectTag}
                        </span>
                      </div>

                      <div className="mt-4 w-full space-y-2">
                        <div className="flex justify-between text-[11px] text-[var(--text-muted)]">
                          <span>{t.progress}</span>
                          <span>
                            {ws.progress_percent !== null ? `${pct}%` : t.notUpdated}
                          </span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-subtle)]">
                          <div
                            className="h-full rounded-full bg-[var(--accent)]"
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <div className="flex justify-between pt-1 text-xs">
                          <span>
                            <span className="text-[var(--text-muted)]">{t.open}: </span>
                            <b>{openCount}</b>
                          </span>
                          <span>
                            <span className="text-[var(--text-muted)]">{t.overdueLbl}: </span>
                            <b className={ws.overdue_tasks > 0 ? "text-red-400" : ""}>
                              {ws.overdue_tasks}
                            </b>
                          </span>
                        </div>
                        <div className="text-[11px] text-[var(--text-muted)]">
                          {t.nextDl}:{" "}
                          <b className="text-[var(--text-primary)]">
                            {ws.nearest_upcoming_deadline
                              ? ws.nearest_upcoming_deadline.slice(0, 10)
                              : t.none}
                          </b>
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </section>

            {/* Deadlines 2 columns */}
            <section className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div>
                <h2 className="mb-3 text-sm font-semibold">⏰ {t.upcoming}</h2>
                {upcoming.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-[var(--border-subtle)] p-4 text-xs text-[var(--text-muted)]">
                    {t.noUpcoming}
                  </div>
                ) : (
                  <div className="space-y-2">
                    {upcoming.map((tk) => (
                      <div
                        key={tk.id}
                        className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3"
                      >
                        <div>
                          <div className="text-xs font-medium">
                            #{tk.id} {tk.title}
                          </div>
                          <div className="mt-0.5 text-[11px] text-[var(--text-muted)]">
                            {wsNameMap[tk.workspace_id] || tk.workspace_id} · 📅{" "}
                            {tk.deadline?.slice(0, 10) || "—"}
                          </div>
                        </div>
                        <button
                          onClick={async () => {
                            await api.completeTask(tk.id, tk.workspace_id);
                            await refreshAll();
                          }}
                          className="rounded-md border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-hover)]"
                        >
                          <Check className="h-3.5 w-3.5 text-emerald-400" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <h2 className="mb-3 text-sm font-semibold">🚨 {t.overdue}</h2>
                {overdue.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-[var(--border-subtle)] p-4 text-xs text-[var(--text-muted)]">
                    {t.noOverdue}
                  </div>
                ) : (
                  <div className="space-y-2">
                    {overdue.map((tk) => (
                      <div
                        key={tk.id}
                        className="flex items-center justify-between rounded-xl border border-red-500/25 bg-[var(--bg-card)] p-3"
                      >
                        <div>
                          <div className="text-xs font-medium">
                            #{tk.id} {tk.title}
                          </div>
                          <div className="mt-0.5 text-[11px] text-red-400">
                            {wsNameMap[tk.workspace_id] || tk.workspace_id} · 📅{" "}
                            {tk.deadline?.slice(0, 10) || "—"}
                          </div>
                        </div>
                        <button
                          onClick={async () => {
                            await api.completeTask(tk.id, tk.workspace_id);
                            await refreshAll();
                          }}
                          className="rounded-md border border-[var(--border-subtle)] p-1.5 hover:bg-[var(--bg-hover)]"
                        >
                          <Check className="h-3.5 w-3.5 text-emerald-400" />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </section>
          </div>
        ) : page === "chat" ? (
          <ChatPage
            lang={lang}
            workspaces={workspaces}
            onDataChanged={refreshAll}
          />
        ) : page === "tasks" ? (
          <TasksPage
            lang={lang}
            workspaces={workspaces}
            onDataChanged={refreshAll}
          />
        ) : page === "schedule" ? (
          <SchedulePage
            lang={lang}
            dark={dark}
            workspaces={workspaces}
            googleConnected={Boolean(status?.calendar.google_token_authorized)}
          />
        ) : page === "subject" ? (
          <SubjectsPage
            lang={lang}
            workspaces={workspaces}
            initialSubjectId={selectedSubjectId}
            onDataChanged={refreshAll}
          />
        ) : (
          <MemoryPage
            lang={lang}
            status={status}
            onDataChanged={refreshAll}
          />
        )}
      </main>

      {/* GLOBAL SEARCH MODAL (Ctrl+K) */}
      {searchOpen && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 px-4 pt-20 backdrop-blur-xs"
          onClick={() => setSearchOpen(false)}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-xl overflow-hidden rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] shadow-2xl"
          >
            <form
              onSubmit={(e) => {
                e.preventDefault();
                runGlobalSearch(searchText);
              }}
              className="flex items-center gap-2 border-b border-[var(--border-subtle)] px-4 py-3"
            >
              <Search className="h-4 w-4 shrink-0 text-[var(--text-muted)]" />
              <input
                autoFocus
                value={searchText}
                onChange={(e) => setSearchText(e.target.value)}
                placeholder={
                  isVi
                    ? "Tìm task, tài liệu, ghi chú, bộ nhớ... (Enter)"
                    : "Search tasks, notes, workspaces, memories... (Enter)"
                }
                className="flex-1 bg-transparent text-sm outline-none"
              />
              <button
                type="button"
                onClick={() => setSearchOpen(false)}
                className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
              >
                <X className="h-4 w-4" />
              </button>
            </form>

            <div className="max-h-96 overflow-y-auto p-3">
              {searching ? (
                <div className="flex items-center justify-center py-10 text-xs text-[var(--text-muted)]">
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  {isVi ? "Đang tìm kiếm..." : "Searching..."}
                </div>
              ) : !searchData ? (
                <div className="py-10 text-center text-xs text-[var(--text-muted)]">
                  {isVi
                    ? "Nhập từ khóa rồi bấm Enter để tìm toàn bộ Workbench."
                    : "Type a keyword and press Enter to search across your Workbench."}
                </div>
              ) : searchGroups.length === 0 ? (
                <div className="py-10 text-center text-xs text-[var(--text-muted)]">
                  {isVi
                    ? `Không tìm thấy kết quả cho "${searchData.query}".`
                    : `No matches found for "${searchData.query}".`}
                </div>
              ) : (
                <div className="space-y-4">
                  {searchGroups.map(([group, items]) => {
                    const targetPage = resolveSearchGroupTarget(group);
                    return (
                      <div key={group}>
                        <div className="mb-1.5 px-2 text-[10px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
                          {group.replace(/_/g, " ")} ({items.length})
                        </div>
                        <div className="space-y-1">
                          {items.slice(0, 8).map((item, idx) => {
                            const formatted = formatSearchItem(item);
                            return (
                              <button
                                key={`${group}-${idx}`}
                                onClick={() => {
                                  if (targetPage === "subject" && formatted.subjectId) {
                                    setSelectedSubjectId(formatted.subjectId);
                                  }
                                  setPage(targetPage);
                                  setSearchOpen(false);
                                }}
                                className="flex w-full flex-col rounded-lg px-2.5 py-2 text-left text-xs hover:bg-[var(--bg-hover)]"
                              >
                                <span className="truncate font-medium text-[var(--text-primary)]">
                                  {formatted.title}
                                </span>
                                {formatted.subtitle && (
                                  <span className="mt-0.5 truncate text-[11px] text-[var(--text-muted)]">
                                    {formatted.subtitle}
                                  </span>
                                )}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* SETTINGS MODAL */}
      {showSettings && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
          onClick={() => setShowSettings(false)}
        >
          <div
            className="w-full max-w-md rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-sm font-semibold">⚙️ {t.settings}</h3>
              <button
                onClick={() => setShowSettings(false)}
                className="rounded-md p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="space-y-4 text-xs">
              <div className="flex items-center justify-between">
                <span>Language</span>
                <div className="flex gap-1">
                  {(["vi", "en"] as Lang[]).map((l) => (
                    <button
                      key={l}
                      onClick={() => setLang(l)}
                      className={`rounded-md px-2.5 py-1 ${
                        lang === l
                          ? "bg-[var(--accent)] text-white"
                          : "border border-[var(--border-subtle)] text-[var(--text-muted)]"
                      }`}
                    >
                      {l === "vi" ? "Tiếng Việt" : "English"}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between">
                <span>Font</span>
                <div className="flex gap-1">
                  <button
                    onClick={() => setMono(true)}
                    className={`rounded-md px-2.5 py-1 ${
                      mono
                        ? "bg-[var(--accent)] text-white"
                        : "border border-[var(--border-subtle)] text-[var(--text-muted)]"
                    }`}
                  >
                    Mono
                  </button>
                  <button
                    onClick={() => setMono(false)}
                    className={`rounded-md px-2.5 py-1 ${
                      !mono
                        ? "bg-[var(--accent)] text-white"
                        : "border border-[var(--border-subtle)] text-[var(--text-muted)]"
                    }`}
                  >
                    Sans
                  </button>
                </div>
              </div>

              <div className="flex items-center justify-between">
                <span>⚡ {t.focusMode}</span>
                <button
                  onClick={async () => {
                    const next = !(status?.focus_mode ?? false);
                    await api.setFocusMode(next);
                    await refreshAll();
                  }}
                  className={`rounded-full px-3 py-1 font-medium ${
                    status?.focus_mode
                      ? "bg-emerald-500/20 text-emerald-400"
                      : "border border-[var(--border-subtle)] text-[var(--text-muted)]"
                  }`}
                >
                  {status?.focus_mode ? "ON" : "OFF"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ONBOARDING WIZARD */}
      {status && !status.has_google_api_key && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <form
            onSubmit={handleSaveApiKey}
            className="w-full max-w-md rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-6 shadow-2xl"
          >
            <div className="mb-3 flex items-center gap-2 text-base font-semibold">
              <KeyRound className="h-5 w-5 text-[var(--accent)]" />
              {t.onboardingTitle}
            </div>
            <p className="mb-4 text-xs text-[var(--text-muted)]">{t.onboardingSub}</p>
            <input
              type="password"
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              placeholder="AIzaSy..."
              className="mb-4 w-full rounded-lg border border-[var(--border-subtle)] bg-transparent px-3 py-2 text-xs outline-none focus:border-[var(--accent)]"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-[var(--accent)] py-2 text-xs font-semibold text-white hover:opacity-90"
            >
              {t.saveKey}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}