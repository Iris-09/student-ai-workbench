import { useCallback, useEffect, useState, type FormEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Brain,
  Check,
  Eye,
  KeyRound,
  Loader2,
  Mail,
  Pencil,
  Plus,
  Save,
  Trash2,
  Unplug,
  User,
} from "lucide-react";
import { api, type MemoryItem, type SystemStatus } from "../lib/api";

interface Props {
  lang: "vi" | "en";
  status: SystemStatus | null;
  onDataChanged: () => Promise<void> | void;
}

const DEFAULT_PROFILE_VI = `# Hồ sơ học tập & làm việc

- **Chuyên ngành / Công việc:** (Điền ngành học hoặc vai trò của bạn)
- **Khung giờ tập trung tốt nhất:** (Vd: Sáng 08:00-11:30, Tối 19:30-22:00)
- **Quy tắc lập lịch:** Không xếp lịch học sau 22:30; chừa ít nhất 15-30 phút nghỉ giữa 2 ca.
- **Phong cách trả lời ưa thích:** Ngắn gọn, đi thẳng vào vấn đề, ưu tiên gạch đầu dòng và ví dụ cụ thể.`;

const DEFAULT_PROFILE_EN = `# Study & Work Profile

- **Major / Role:** (Enter your major or current role)
- **Best Focus Hours:** (e.g., Morning 08:00-11:30, Evening 19:30-22:00)
- **Scheduling Rules:** Do not schedule study sessions after 22:30; leave at least 15-30 minutes break between blocks.
- **Preferred Response Style:** Concise, direct, bullet points first with concrete examples.`;

function normalizeMd(text: string): string {
  return text.replace(/\r\n/g, "\n").trim();
}

function isDefaultTemplate(text: string): boolean {
  const norm = normalizeMd(text);
  if (!norm) return true;
  return (
    norm === normalizeMd(DEFAULT_PROFILE_VI) ||
    norm === normalizeMd(DEFAULT_PROFILE_EN) ||
    (norm.includes("# Hồ sơ học tập & làm việc") &&
      norm.includes("(Điền ngành học hoặc vai trò của bạn)"))
  );
}

export default function MemoryPage({ lang, status, onDataChanged }: Props) {
  const isVi = lang === "vi";

  const [profileText, setProfileText] = useState("");
  const [profileMode, setProfileMode] = useState<"edit" | "preview">("edit");
  const [savingProfile, setSavingProfile] = useState(false);

  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [newMemText, setNewMemText] = useState("");
  const [newMemCat, setNewMemCat] = useState("preference");

  const [gmailLabel, setGmailLabel] = useState("");
  const [connectingGmail, setConnectingGmail] = useState(false);

  const [apiKeyInput, setApiKeyInput] = useState("");
  const [savingKey, setSavingKey] = useState(false);

  const [toast, setToast] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const showToast = useCallback((type: "ok" | "err", text: string) => {
    setToast({ type, text });
    window.setTimeout(() => setToast(null), 3200);
  }, []);

  const loadData = useCallback(async () => {
    try {
      const [prof, mems] = await Promise.all([
        api.getProfile(),
        api.listMemories(),
      ]);
      const raw = prof.content ?? prof.profile ?? "";
      if (isDefaultTemplate(raw)) {
        setProfileText(isVi ? DEFAULT_PROFILE_VI : DEFAULT_PROFILE_EN);
      } else {
        setProfileText(raw);
      }
      setMemories(Array.isArray(mems) ? mems : []);
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to load memory.");
    }
  }, [isVi, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Swap template language automatically only if still untouched
  useEffect(() => {
    setProfileText((prev) => {
      if (!isDefaultTemplate(prev)) return prev;
      return isVi ? DEFAULT_PROFILE_VI : DEFAULT_PROFILE_EN;
    });
  }, [isVi]);

  async function handleSaveProfile() {
    setSavingProfile(true);
    try {
      await api.saveProfile(profileText);
      showToast("ok", isVi ? "Đã lưu hồ sơ profile.md" : "Saved profile.md");
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to save profile.");
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleAddMemory(e: FormEvent) {
    e.preventDefault();
    if (!newMemText.trim()) return;
    try {
      await api.addMemory(newMemText.trim(), newMemCat);
      setNewMemText("");
      showToast("ok", isVi ? "Đã thêm ghi nhớ mới." : "Memory added.");
      await loadData();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to add memory.");
    }
  }

  async function handleDeleteMemory(id: number) {
    try {
      await api.deleteMemory(id);
      setMemories((prev) => prev.filter((m) => m.id !== id));
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to delete memory.");
    }
  }

  async function handleConnectGmail(e: FormEvent) {
    e.preventDefault();
    setConnectingGmail(true);
    try {
      await api.connectGmail(gmailLabel.trim() || undefined);
      setGmailLabel("");
      showToast("ok", isVi ? "Đã kết nối tài khoản Gmail." : "Gmail account connected.");
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to connect Gmail.");
    } finally {
      setConnectingGmail(false);
    }
  }

  async function handleDisconnectGmail(accountId: string) {
    try {
      await api.disconnectGmail(accountId);
      showToast("ok", isVi ? "Đã ngắt kết nối Gmail." : "Gmail disconnected.");
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Disconnect failed.");
    }
  }

  async function handleSaveApiKey(e: FormEvent) {
    e.preventDefault();
    if (!apiKeyInput.trim()) return;
    setSavingKey(true);
    try {
      await api.saveApiKey(apiKeyInput.trim());
      setApiKeyInput("");
      showToast("ok", isVi ? "Đã cập nhật Gemini API Key." : "Gemini API Key updated.");
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to save API key.");
    } finally {
      setSavingKey(false);
    }
  }

  const gmailAccounts = status?.gmail.accounts || [];

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      {/* HEADER */}
      <div>
        <div className="text-xs text-[var(--text-muted)]">AI Workbench / Memory</div>
        <h1 className="mt-1 text-2xl font-bold tracking-tight">
          {isVi ? "Hồ sơ & Bộ nhớ AI" : "Profile & AI Memory"}
        </h1>
        <p className="mt-1 text-xs text-[var(--text-muted)]">
          {isVi
            ? "Quản lý thông tin nền (profile.md), bộ nhớ dài hạn và các kết nối Google cho AI Agents."
            : "Manage your personal profile, long-term AI memories, and Google integrations."}
        </p>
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

      {/* SECTION 1: PROFILE.MD */}
      <section className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <User className="h-4 w-4 text-[var(--accent)]" />
            <span>{isVi ? "Hồ sơ cá nhân (profile.md)" : "Personal Profile (profile.md)"}</span>
          </div>

          <div className="flex items-center gap-2">
            <div className="flex rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-0.5 text-xs">
              <button
                onClick={() => setProfileMode("edit")}
                className={`flex items-center gap-1 rounded-md px-2.5 py-1 font-medium ${
                  profileMode === "edit"
                    ? "bg-[var(--bg-hover)] text-[var(--text-primary)]"
                    : "text-[var(--text-muted)]"
                }`}
              >
                <Pencil className="h-3 w-3" />
                {isVi ? "Sửa" : "Edit"}
              </button>
              <button
                onClick={() => setProfileMode("preview")}
                className={`flex items-center gap-1 rounded-md px-2.5 py-1 font-medium ${
                  profileMode === "preview"
                    ? "bg-[var(--bg-hover)] text-[var(--text-primary)]"
                    : "text-[var(--text-muted)]"
                }`}
              >
                <Eye className="h-3 w-3" />
                {isVi ? "Xem trước" : "Preview"}
              </button>
            </div>

            <button
              onClick={handleSaveProfile}
              disabled={savingProfile}
              className="flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50"
            >
              {savingProfile ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Save className="h-3.5 w-3.5" />
              )}
              {isVi ? "Lưu hồ sơ" : "Save"}
            </button>
          </div>
        </div>

        {profileMode === "edit" ? (
          <textarea
            value={profileText}
            onChange={(e) => setProfileText(e.target.value)}
            rows={10}
            placeholder={
              isVi
                ? "Viết thông tin ngành học, mục tiêu học kỳ, phong cách học tập bằng Markdown..."
                : "Write your major, semester goals, and study preferences in Markdown..."
            }
            className="w-full resize-y rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] p-3.5 font-mono text-xs leading-relaxed outline-none focus:border-[var(--accent)]"
          />
        ) : (
          <div className="notion-prose min-h-48 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] p-4">
            {profileText.trim() ? (
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{profileText}</ReactMarkdown>
            ) : (
              <p className="text-xs text-[var(--text-muted)]">
                {isVi ? "(Chưa có nội dung hồ sơ)" : "(Empty profile)"}
              </p>
            )}
          </div>
        )}
      </section>

      {/* SECTION 2: LONG-TERM MEMORY ITEMS */}
      <section className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <Brain className="h-4 w-4 text-[var(--accent)]" />
            <span>
              {isVi ? "Bộ nhớ dài hạn" : "Long-Term Memory"} ({memories.length})
            </span>
          </div>
        </div>

        <form onSubmit={handleAddMemory} className="mb-4 flex flex-wrap gap-2">
          <select
            value={newMemCat}
            onChange={(e) => setNewMemCat(e.target.value)}
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-main)] px-2.5 py-2 text-xs outline-none"
          >
            <option value="preference">{isVi ? "Thói quen / Ưu tiên" : "Preference"}</option>
            <option value="study">{isVi ? "Học tập" : "Study"}</option>
            <option value="project">{isVi ? "Đồ án" : "Project"}</option>
            <option value="general">{isVi ? "Chung" : "General"}</option>
          </select>

          <input
            value={newMemText}
            onChange={(e) => setNewMemText(e.target.value)}
            placeholder={
              isVi
                ? "Vd: Luôn trả lời ngắn gọn, ưu tiên xếp lịch học vào buổi tối..."
                : "e.g. Prefer concise answers, schedule study blocks in the evening..."
            }
            className="min-w-0 flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-main)] px-3 py-2 text-xs outline-none focus:border-[var(--accent)]"
          />

          <button
            type="submit"
            disabled={!newMemText.trim()}
            className="flex items-center gap-1 rounded-lg bg-[var(--accent)] px-3.5 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40"
          >
            <Plus className="h-3.5 w-3.5" />
            {isVi ? "Thêm" : "Add"}
          </button>
        </form>

        {memories.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[var(--border-subtle)] py-8 text-center text-xs text-[var(--text-muted)]">
            {isVi
              ? "Chưa có mục ghi nhớ nào. Thêm ở trên để AI luôn nhớ ngữ cảnh của bạn."
              : "No saved memories yet."}
          </div>
        ) : (
          <div className="space-y-2">
            {memories.map((m) => (
              <div
                key={m.id}
                className="group flex items-start justify-between gap-3 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] px-3.5 py-2.5 text-xs"
              >
                <div className="min-w-0 flex-1">
                  <div className="leading-relaxed text-[var(--text-primary)]">{m.content}</div>
                  {m.category && (
                    <span className="mt-1 inline-block rounded bg-[var(--bg-hover)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)] uppercase">
                      {m.category}
                    </span>
                  )}
                </div>
                <button
                  onClick={() => handleDeleteMemory(m.id)}
                  className="rounded p-1 text-[var(--text-muted)] opacity-0 transition group-hover:opacity-100 hover:bg-red-500/10 hover:text-red-400"
                  title={isVi ? "Xóa ghi nhớ" : "Delete memory"}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* SECTION 3: INTEGRATIONS & API KEY */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {/* Gmail Accounts */}
        <section className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold">
            <Mail className="h-4 w-4 text-[var(--accent)]" />
            <span>{isVi ? "Tài khoản Gmail đã kết nối" : "Connected Gmail Accounts"}</span>
          </div>

          {gmailAccounts.length === 0 ? (
            <p className="mb-3 text-xs text-[var(--text-muted)]">
              {isVi ? "Chưa có tài khoản Gmail nào." : "No Gmail accounts connected."}
            </p>
          ) : (
            <div className="mb-4 space-y-2">
              {gmailAccounts.map((acc) => (
                <div
                  key={acc.id}
                  className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-main)] px-3 py-2 text-xs"
                >
                  <div className="min-w-0">
                    <div className="truncate font-medium">{acc.label || acc.id}</div>
                    {acc.email && (
                      <div className="truncate text-[11px] text-[var(--text-muted)]">
                        {acc.email}
                      </div>
                    )}
                  </div>
                  <button
                    onClick={() => handleDisconnectGmail(acc.id)}
                    className="flex shrink-0 items-center gap-1 rounded-md px-2 py-1 text-[11px] text-red-400 hover:bg-red-500/10"
                  >
                    <Unplug className="h-3 w-3" />
                    {isVi ? "Ngắt" : "Disconnect"}
                  </button>
                </div>
              ))}
            </div>
          )}

          <form onSubmit={handleConnectGmail} className="flex gap-2">
            <input
              value={gmailLabel}
              onChange={(e) => setGmailLabel(e.target.value)}
              placeholder={isVi ? "Nhãn (vd: Trường, Cá nhân)..." : "Label (e.g. School)..."}
              className="min-w-0 flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-main)] px-2.5 py-1.5 text-xs outline-none focus:border-[var(--accent)]"
            />
            <button
              type="submit"
              disabled={connectingGmail}
              className="flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-hover)] disabled:opacity-50"
            >
              {connectingGmail ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Plus className="h-3.5 w-3.5 text-[var(--accent)]" />
              )}
              {isVi ? "Kết nối Gmail" : "Connect"}
            </button>
          </form>
        </section>

        {/* Gemini API Key & Model Info */}
        <section className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold">
            <KeyRound className="h-4 w-4 text-[var(--accent)]" />
            <span>Google Gemini API Key</span>
          </div>

          <div className="mb-3 flex items-center gap-2 text-xs text-[var(--text-muted)]">
            <span
              className={`h-2 w-2 rounded-full ${
                status?.has_google_api_key ? "bg-emerald-500" : "bg-red-500"
              }`}
            />
            <span>
              {status?.has_google_api_key
                ? isVi
                  ? "Đã cấu hình API Key"
                  : "API Key configured"
                : isVi
                  ? "Chưa có API Key"
                  : "Missing API Key"}
            </span>
          </div>

          {status?.student_model && (
            <div className="mb-4 rounded-lg bg-[var(--bg-main)] px-3 py-2 text-[11px] text-[var(--text-muted)]">
              Model: <b className="text-[var(--text-primary)]">{status.student_model}</b>
            </div>
          )}

          <form onSubmit={handleSaveApiKey} className="flex gap-2">
            <input
              type="password"
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              placeholder="AIzaSy..."
              className="min-w-0 flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-main)] px-2.5 py-1.5 text-xs outline-none focus:border-[var(--accent)]"
            />
            <button
              type="submit"
              disabled={savingKey || !apiKeyInput.trim()}
              className="flex items-center gap-1 rounded-lg bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40"
            >
              {savingKey ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Check className="h-3.5 w-3.5" />
              )}
              {isVi ? "Lưu" : "Save"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}