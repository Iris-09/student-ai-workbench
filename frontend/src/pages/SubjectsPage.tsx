import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type ReactNode,
} from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  BookOpen,
  FileText,
  FolderOpen,
  Layers,
  ListChecks,
  Loader2,
  RefreshCw,
  StickyNote,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import {
  api,
  type SubjectContextResponse,
  type WorkspaceOverview,
} from "../lib/api";

interface Props {
  lang: "vi" | "en";
  workspaces: WorkspaceOverview[];
  initialSubjectId?: string | null;
  onDataChanged: () => Promise<void> | void;
}

type SubTab = "sources" | "progress" | "notes";

interface NormalizedSource {
  filename: string;
  sizeLabel?: string;
}

interface NormalizedChapter {
  code: string;
  title: string;
  status: string;
  notes?: string;
}

function normalizeSources(raw: unknown[]): NormalizedSource[] {
  if (!Array.isArray(raw)) return [];
  const result: NormalizedSource[] = [];
  for (const item of raw) {
    if (typeof item === "string" && item.trim()) {
      result.push({ filename: item });
    } else if (item && typeof item === "object") {
      const obj = item as Record<string, unknown>;
      const filename = String(obj.filename || obj.name || obj.path || "");
      if (!filename) continue;
      const bytes =
        typeof obj.size_bytes === "number"
          ? obj.size_bytes
          : typeof obj.size === "number"
            ? obj.size
            : null;
      const entry: NormalizedSource = { filename };
      if (bytes !== null) {
        entry.sizeLabel =
          bytes > 1024 * 1024
            ? `${(bytes / (1024 * 1024)).toFixed(1)} MB`
            : `${Math.max(1, Math.round(bytes / 1024))} KB`;
      }
      result.push(entry);
    }
  }
  return result;
}

function normalizeNotes(ctx: Record<string, unknown>): string[] {
  const raw = ctx.confirmed_notes ?? ctx.notes ?? [];
  if (!Array.isArray(raw)) return [];
  return raw
    .map((item) => {
      if (typeof item === "string") return item;
      if (item && typeof item === "object") {
        const obj = item as Record<string, unknown>;
        return String(obj.filename || obj.name || "");
      }
      return "";
    })
    .filter(Boolean);
}

function normalizeChapters(ctx: Record<string, unknown>): NormalizedChapter[] {
  const raw = ctx.study_progress ?? ctx.progress ?? ctx.chapters;
  if (!raw) return [];

  const result: NormalizedChapter[] = [];

  if (Array.isArray(raw)) {
    raw.forEach((item, idx) => {
      if (!item || typeof item !== "object") return;
      const obj = item as Record<string, unknown>;
      const code = String(obj.chapter_code || obj.code || obj.id || `ch_${idx + 1}`);
      const chapter: NormalizedChapter = {
        code,
        title: String(obj.title || obj.name || code),
        status: String(obj.status || "in_progress"),
      };
      const noteText = obj.notes
        ? String(obj.notes)
        : obj.summary
          ? String(obj.summary)
          : "";
      if (noteText) chapter.notes = noteText;
      result.push(chapter);
    });
    return result;
  }

  if (typeof raw === "object") {
    const obj = raw as Record<string, unknown>;
    const entries =
      obj.chapters && typeof obj.chapters === "object"
        ? Object.entries(obj.chapters as Record<string, unknown>)
        : Object.entries(obj);

    const ignored = new Set([
      "updated_at",
      "subject_id",
      "overall_percent",
      "progress_percent",
    ]);

    for (const [code, val] of entries) {
      if (ignored.has(code)) continue;
      if (val && typeof val === "object") {
        const v = val as Record<string, unknown>;
        const chapter: NormalizedChapter = {
          code: String(v.chapter_code || code),
          title: String(v.title || v.name || code),
          status: String(v.status || "in_progress"),
        };
        const noteText = v.notes
          ? String(v.notes)
          : v.summary
            ? String(v.summary)
            : "";
        if (noteText) chapter.notes = noteText;
        result.push(chapter);
      } else {
        result.push({
          code,
          title: code,
          status: String(val || "in_progress"),
        });
      }
    }
  }

  return result;
}

function renderUnknownAsMarkdown(val: unknown): string {
  if (val == null) return "";
  if (typeof val === "string") return val;
  if (typeof val === "object") {
    const obj = val as Record<string, unknown>;
    if (typeof obj.content === "string") return obj.content;
    if (typeof obj.markdown === "string") return obj.markdown;
    if (typeof obj.overview === "string") return obj.overview;
    if (typeof obj.summary === "string") return obj.summary;
  }
  return "```json\n" + JSON.stringify(val, null, 2) + "\n```";
}

export default function SubjectsPage({
  lang,
  workspaces,
  initialSubjectId,
  onDataChanged,
}: Props) {
  const isVi = lang === "vi";
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const subjectWorkspaces = useMemo(() => {
    const onlySubjects = workspaces.filter((w) => w.type === "subject");
    return onlySubjects.length > 0 ? onlySubjects : workspaces;
  }, [workspaces]);

  const [activeSubjectId, setActiveSubjectId] = useState<string>(
    initialSubjectId || subjectWorkspaces[0]?.workspace_id || ""
  );
  const [subTab, setSubTab] = useState<SubTab>("sources");
  const [data, setData] = useState<SubjectContextResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [syncing, setSyncing] = useState(false);

  const [l1File, setL1File] = useState<string | null>(null);
  const [l1Content, setL1Content] = useState<string>("");
  const [loadingL1, setLoadingL1] = useState(false);

  const [activeNoteFile, setActiveNoteFile] = useState<string | null>(null);
  const [activeNoteContent, setActiveNoteContent] = useState<string>("");
  const [loadingNote, setLoadingNote] = useState(false);

  const [toast, setToast] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const showToast = useCallback((type: "ok" | "err", text: string) => {
    setToast({ type, text });
    window.setTimeout(() => setToast(null), 3200);
  }, []);

  useEffect(() => {
    if (
      initialSubjectId &&
      subjectWorkspaces.some((w) => w.workspace_id === initialSubjectId)
    ) {
      setActiveSubjectId(initialSubjectId);
    }
  }, [initialSubjectId, subjectWorkspaces]);

  useEffect(() => {
    if (
      subjectWorkspaces.length > 0 &&
      !subjectWorkspaces.some((w) => w.workspace_id === activeSubjectId)
    ) {
      setActiveSubjectId(subjectWorkspaces[0].workspace_id);
    }
  }, [subjectWorkspaces, activeSubjectId]);

  const loadSubject = useCallback(
    async (subjectId: string) => {
      if (!subjectId) return;
      setLoading(true);
      try {
        const res = await api.getSubjectContext(subjectId);
        setData(res);
      } catch (err) {
        showToast("err", err instanceof Error ? err.message : "Failed to load subject.");
      } finally {
        setLoading(false);
      }
    },
    [showToast]
  );

  useEffect(() => {
    if (activeSubjectId) {
      setL1File(null);
      setL1Content("");
      setActiveNoteFile(null);
      setActiveNoteContent("");
      loadSubject(activeSubjectId);
    }
  }, [activeSubjectId, loadSubject]);

  const sources = useMemo(() => normalizeSources(data?.sources || []), [data]);
  const noteFiles = useMemo(
    () => normalizeNotes((data?.context || {}) as Record<string, unknown>),
    [data]
  );
  const chapters = useMemo(
    () => normalizeChapters((data?.context || {}) as Record<string, unknown>),
    [data]
  );

  async function handleFileSelected(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !activeSubjectId) return;
    setUploading(true);
    try {
      await api.uploadSubjectSource(activeSubjectId, file);
      showToast("ok", isVi ? `Đã tải lên: ${file.name}` : `Uploaded: ${file.name}`);
      await loadSubject(activeSubjectId);
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleDeleteSource(filename: string) {
    if (!activeSubjectId) return;
    try {
      await api.deleteSubjectSource(activeSubjectId, filename);
      if (l1File === filename) {
        setL1File(null);
        setL1Content("");
      }
      showToast("ok", isVi ? `Đã xóa tài liệu: ${filename}` : `Deleted: ${filename}`);
      await loadSubject(activeSubjectId);
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Delete failed.");
    }
  }

  async function handleSyncIndex() {
    if (!activeSubjectId) return;
    setSyncing(true);
    try {
      await api.syncSubjectIndex(activeSubjectId, true);
      showToast("ok", isVi ? "Đã đồng bộ chỉ mục L0/L1." : "Index synced.");
      await loadSubject(activeSubjectId);
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Sync failed.");
    } finally {
      setSyncing(false);
    }
  }

  async function handleOpenL1(filename: string) {
    if (!activeSubjectId) return;
    setL1File(filename);
    setLoadingL1(true);
    try {
      const res = await api.getSubjectL1Overview(activeSubjectId, filename);
      setL1Content(renderUnknownAsMarkdown(res.overview));
    } catch {
      setL1Content(
        isVi
          ? `⚠️ Chưa có tóm tắt L1 cho tệp này. Hãy bấm **Đồng bộ chỉ mục** trước.`
          : `⚠️ No L1 overview available yet. Try clicking **Sync Index**.`
      );
    } finally {
      setLoadingL1(false);
    }
  }

  async function handleOpenNote(filename: string) {
    if (!activeSubjectId) return;
    setActiveNoteFile(filename);
    setLoadingNote(true);
    try {
      const res = await api.readSubjectNote(activeSubjectId, filename);
      setActiveNoteContent(renderUnknownAsMarkdown(res));
    } catch (err) {
      setActiveNoteContent(
        `⚠️ ${err instanceof Error ? err.message : "Failed to read note."}`
      );
    } finally {
      setLoadingNote(false);
    }
  }

  async function handleDeleteNote(filename: string) {
    if (!activeSubjectId) return;
    try {
      await api.deleteSubjectNote(activeSubjectId, filename);
      if (activeNoteFile === filename) {
        setActiveNoteFile(null);
        setActiveNoteContent("");
      }
      showToast("ok", isVi ? `Đã xóa ghi chú: ${filename}` : `Deleted note: ${filename}`);
      await loadSubject(activeSubjectId);
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Delete failed.");
    }
  }

  async function handleDeleteChapter(chapterCode: string) {
    if (!activeSubjectId) return;
    try {
      await api.deleteChapterProgress(activeSubjectId, chapterCode);
      showToast(
        "ok",
        isVi ? `Đã xóa tiến độ: ${chapterCode}` : `Removed chapter: ${chapterCode}`
      );
      await loadSubject(activeSubjectId);
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Delete failed.");
    }
  }

  const activeSubject = subjectWorkspaces.find((w) => w.workspace_id === activeSubjectId);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* HEADER */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-xs text-[var(--text-muted)]">AI Workbench / Subjects</div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">
            {isVi ? "Môn học & Tài liệu (Subjects)" : "Subjects & Study Notes"}
          </h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            {isVi
              ? "Tải lên giáo trình (PDF/MD/TXT), đồng bộ chỉ mục L0/L1, theo dõi tiến độ chương và đọc ghi chú."
              : "Upload course materials, sync L0/L1 indexes, track chapter progress, and read confirmed notes."}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.md,.txt,.docx,.pptx"
            onChange={handleFileSelected}
            className="hidden"
          />
          <button
            onClick={handleSyncIndex}
            disabled={syncing || !activeSubjectId}
            className="flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-1.5 text-xs hover:bg-[var(--bg-hover)] disabled:opacity-40"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 text-[var(--accent)] ${syncing ? "animate-spin" : ""}`}
            />
            {isVi ? "Đồng bộ chỉ mục" : "Sync Index"}
          </button>
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading || !activeSubjectId}
            className="flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40"
          >
            {uploading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Upload className="h-3.5 w-3.5" />
            )}
            {isVi ? "Tải tài liệu" : "Upload Source"}
          </button>
        </div>
      </div>

      {/* TOAST */}
      {toast && (
        <div
          className={`rounded-lg border px-3.5 py-2 text-xs ${
            toast.type === "ok"
              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
              : "border-red-500/30 bg-red-500/10 text-red-400"
          }`}
        >
          {toast.text}
        </div>
      )}

      {/* SUBJECT SELECTOR PILLS */}
      {subjectWorkspaces.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-[var(--border-subtle)] py-16 text-center text-xs text-[var(--text-muted)]">
          {isVi ? "Chưa có môn học nào." : "No subject workspaces found."}
        </div>
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            {subjectWorkspaces.map((ws) => {
              const active = ws.workspace_id === activeSubjectId;
              return (
                <button
                  key={ws.workspace_id}
                  onClick={() => setActiveSubjectId(ws.workspace_id)}
                  className={`flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition ${
                    active
                      ? "border-[var(--accent)] bg-[var(--accent)]/12 text-[var(--text-primary)]"
                      : "border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <BookOpen className="h-3.5 w-3.5 text-[var(--accent)]" />
                  <span>{ws.name}</span>
                </button>
              );
            })}
          </div>

          {/* SUB-TABS */}
          <div className="flex items-center gap-1 border-b border-[var(--border-subtle)]">
            {(
              [
                {
                  key: "sources",
                  label: isVi
                    ? `Tài liệu & Chỉ mục (${sources.length})`
                    : `Sources & Index (${sources.length})`,
                  icon: <FolderOpen className="h-3.5 w-3.5" />,
                },
                {
                  key: "progress",
                  label: isVi
                    ? `Tiến độ chương (${chapters.length})`
                    : `Chapter Progress (${chapters.length})`,
                  icon: <ListChecks className="h-3.5 w-3.5" />,
                },
                {
                  key: "notes",
                  label: isVi
                    ? `Ghi chú xác nhận (${noteFiles.length})`
                    : `Confirmed Notes (${noteFiles.length})`,
                  icon: <StickyNote className="h-3.5 w-3.5" />,
                },
              ] as { key: SubTab; label: string; icon: ReactNode }[]
            ).map((tab) => (
              <button
                key={tab.key}
                onClick={() => setSubTab(tab.key)}
                className={`flex items-center gap-1.5 border-b-2 px-3.5 py-2.5 text-xs font-medium transition ${
                  subTab === tab.key
                    ? "border-[var(--accent)] text-[var(--text-primary)]"
                    : "border-transparent text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                {tab.icon}
                <span>{tab.label}</span>
              </button>
            ))}
          </div>

          {/* CONTENT AREA */}
          {loading ? (
            <div className="flex items-center justify-center py-16 text-xs text-[var(--text-muted)]">
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              {isVi ? "Đang tải dữ liệu môn học..." : "Loading subject data..."}
            </div>
          ) : subTab === "sources" ? (
            <div className="space-y-5">
              {/* Source files list */}
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
                <div className="mb-3 flex items-center justify-between">
                  <span className="text-xs font-semibold">
                    {activeSubject?.name} — {isVi ? "Tài liệu gốc" : "Source Documents"}
                  </span>
                </div>

                {sources.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-[var(--border-subtle)] py-10 text-center text-xs text-[var(--text-muted)]">
                    {isVi
                      ? "Chưa có tài liệu nào. Bấm 'Tải tài liệu' ở góc trên để thêm PDF, slide hoặc ghi chú Markdown."
                      : "No source documents yet. Click 'Upload Source' to add PDFs or Markdown files."}
                  </div>
                ) : (
                  <div className="space-y-2">
                    {sources.map((src) => (
                      <div
                        key={src.filename}
                        className="flex items-center justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] px-3.5 py-2.5 text-xs"
                      >
                        <div className="flex min-w-0 items-center gap-2.5">
                          <FileText className="h-4 w-4 shrink-0 text-[var(--accent)]" />
                          <span className="truncate font-medium">{src.filename}</span>
                          {src.sizeLabel && (
                            <span className="shrink-0 rounded bg-[var(--bg-hover)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)]">
                              {src.sizeLabel}
                            </span>
                          )}
                        </div>
                        <div className="flex shrink-0 items-center gap-1.5">
                          <button
                            onClick={() => handleOpenL1(src.filename)}
                            className="flex items-center gap-1 rounded-md border border-[var(--border-subtle)] px-2.5 py-1 text-[11px] hover:bg-[var(--bg-hover)]"
                          >
                            <Layers className="h-3 w-3 text-[var(--accent)]" />
                            L1
                          </button>
                          <button
                            onClick={() => handleDeleteSource(src.filename)}
                            className="rounded-md p-1.5 text-[var(--text-muted)] hover:bg-red-500/10 hover:text-red-400"
                            title={isVi ? "Xóa tài liệu" : "Delete source"}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* L1 Overview Drawer */}
              {l1File && (
                <div className="rounded-2xl border border-[var(--accent)]/40 bg-[var(--bg-card)] p-5">
                  <div className="mb-3 flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs font-semibold">
                      <Layers className="h-4 w-4 text-[var(--accent)]" />
                      <span>L1 Overview: {l1File}</span>
                    </div>
                    <button
                      onClick={() => setL1File(null)}
                      className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  </div>
                  {loadingL1 ? (
                    <div className="flex items-center py-6 text-xs text-[var(--text-muted)]">
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      {isVi ? "Đang tải tóm tắt L1..." : "Loading L1 overview..."}
                    </div>
                  ) : (
                    <div className="notion-prose max-h-96 overflow-y-auto rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] p-4">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{l1Content}</ReactMarkdown>
                    </div>
                  )}
                </div>
              )}

              {/* L0 Index Snapshot */}
              {Boolean(data?.l0_index) && (
                <details className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-sidebar)]/50 p-4">
                  <summary className="cursor-pointer text-xs font-semibold text-[var(--text-muted)] hover:text-[var(--text-primary)]">
                    {isVi ? "Xem chỉ mục tổng quan (L0 Index)" : "View L0 Subject Index"}
                  </summary>
                  <div className="notion-prose mt-3 max-h-80 overflow-y-auto rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] p-4">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {renderUnknownAsMarkdown(data?.l0_index)}
                    </ReactMarkdown>
                  </div>
                </details>
              )}
            </div>
          ) : subTab === "progress" ? (
            <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
              {chapters.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[var(--border-subtle)] py-12 text-center text-xs text-[var(--text-muted)]">
                  {isVi
                    ? "Chưa có dữ liệu tiến độ chương. Hãy trò chuyện với Subject Agent để cập nhật tiến độ học tập."
                    : "No chapter progress recorded yet. Chat with the Subject Agent to track chapters."}
                </div>
              ) : (
                <div className="space-y-2.5">
                  {chapters.map((ch) => (
                    <div
                      key={ch.code}
                      className="flex items-start justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] p-3.5 text-xs"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded bg-[var(--bg-hover)] px-1.5 py-0.5 font-mono text-[10.5px] text-[var(--accent)]">
                            {ch.code}
                          </span>
                          <span className="font-semibold">{ch.title}</span>
                          <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-medium text-emerald-400 uppercase">
                            {ch.status}
                          </span>
                        </div>
                        {ch.notes && (
                          <p className="mt-1.5 text-[11.5px] leading-relaxed text-[var(--text-muted)]">
                            {ch.notes}
                          </p>
                        )}
                      </div>
                      <button
                        onClick={() => handleDeleteChapter(ch.code)}
                        className="rounded p-1.5 text-[var(--text-muted)] hover:bg-red-500/10 hover:text-red-400"
                        title={isVi ? "Xóa chương này" : "Delete chapter"}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            /* CONFIRMED NOTES SPLIT VIEW */
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3">
                <div className="mb-2 px-1 text-[10.5px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
                  {isVi ? "Danh sách ghi chú" : "Notes List"}
                </div>
                {noteFiles.length === 0 ? (
                  <p className="px-1 py-6 text-center text-xs text-[var(--text-muted)]">
                    {isVi ? "Chưa có ghi chú xác nhận nào." : "No confirmed notes yet."}
                  </p>
                ) : (
                  <div className="space-y-1">
                    {noteFiles.map((fn) => {
                      const active = fn === activeNoteFile;
                      return (
                        <div
                          key={fn}
                          className={`group flex items-center justify-between gap-1 rounded-lg px-2 py-1.5 text-xs ${
                            active
                              ? "bg-[var(--bg-hover)] font-medium text-[var(--text-primary)]"
                              : "text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                          }`}
                        >
                          <button
                            onClick={() => handleOpenNote(fn)}
                            className="flex min-w-0 flex-1 items-center gap-2 text-left"
                          >
                            <StickyNote className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                            <span className="truncate">{fn}</span>
                          </button>
                          <button
                            onClick={() => handleDeleteNote(fn)}
                            className="rounded p-1 opacity-0 transition group-hover:opacity-100 hover:text-red-400"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              <div className="min-h-80 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-5 md:col-span-2">
                {!activeNoteFile ? (
                  <div className="flex h-full items-center justify-center text-xs text-[var(--text-muted)]">
                    {isVi
                      ? "Chọn một ghi chú bên trái để đọc nội dung."
                      : "Select a note on the left to read."}
                  </div>
                ) : loadingNote ? (
                  <div className="flex h-full items-center justify-center text-xs text-[var(--text-muted)]">
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    {isVi ? "Đang tải ghi chú..." : "Loading note..."}
                  </div>
                ) : (
                  <div>
                    <div className="mb-3 border-b border-[var(--border-subtle)] pb-2 text-xs font-semibold text-[var(--text-muted)]">
                      {activeNoteFile}
                    </div>
                    <div className="notion-prose">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {activeNoteContent}
                      </ReactMarkdown>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}