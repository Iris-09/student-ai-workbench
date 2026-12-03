import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type DragEvent,
  type FormEvent,
} from "react";
import {
  Calendar as CalendarIcon,
  Check,
  ChevronDown,
  ChevronRight,
  FileJson,
  GripVertical,
  Inbox,
  LayoutGrid,
  List,
  Pencil,
  Plus,
  RotateCcw,
  Trash2,
  X,
} from "lucide-react";
import { api, type TaskItem, type WorkspaceOverview } from "../lib/api";

interface Props {
  lang: "vi" | "en";
  workspaces: WorkspaceOverview[];
  onDataChanged: () => Promise<void> | void;
}

type ViewMode = "kanban" | "table";
type Priority = "low" | "medium" | "high" | "urgent";

const PRIORITY_STYLE: Record<Priority, string> = {
  urgent: "bg-red-500/15 text-red-400 border-red-500/25",
  high: "bg-amber-500/15 text-amber-400 border-amber-500/25",
  medium: "bg-blue-500/15 text-blue-400 border-blue-500/25",
  low: "bg-zinc-500/15 text-zinc-400 border-zinc-500/25",
};

function isOverdue(deadline: string | null, status: string): boolean {
  if (!deadline || status === "done") return false;
  const today = new Date().toISOString().slice(0, 10);
  return deadline.slice(0, 10) < today;
}

export default function TasksPage({ lang, workspaces, onDataChanged }: Props) {
  const isVi = lang === "vi";

  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [handoffFiles, setHandoffFiles] = useState<string[]>([]);
  const [viewMode, setViewMode] = useState<ViewMode>("kanban");
  const [filterWs, setFilterWs] = useState<string>("all");
  const [filterPriority, setFilterPriority] = useState<string>("all");
  const [showCompleted, setShowCompleted] = useState(false);
  const [showHandoff, setShowHandoff] = useState(false);

  // Drag-and-drop state
  const [draggingId, setDraggingId] = useState<number | null>(null);
  const [dragOverCol, setDragOverCol] = useState<"todo" | "in_progress" | null>(null);

  // Modal state (Create / Edit)
  const [modalOpen, setModalOpen] = useState(false);
  const [editingTask, setEditingTask] = useState<TaskItem | null>(null);
  const [formWs, setFormWs] = useState(workspaces[0]?.workspace_id || "");
  const [formTitle, setFormTitle] = useState("");
  const [formPriority, setFormPriority] = useState<Priority>("medium");
  const [formStatus, setFormStatus] = useState<string>("todo");
  const [formDeadline, setFormDeadline] = useState("");

  const [toast, setToast] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const wsNameMap = useMemo(
    () => Object.fromEntries(workspaces.map((w) => [w.workspace_id, w.name])),
    [workspaces]
  );

  const showToast = useCallback((type: "ok" | "err", text: string) => {
    setToast({ type, text });
    window.setTimeout(() => setToast(null), 3200);
  }, []);

  const loadTasks = useCallback(async () => {
    try {
      const [taskList, inbox] = await Promise.all([
        api.listTasks({
          workspace_id: filterWs === "all" ? undefined : filterWs,
          priority: filterPriority === "all" ? undefined : filterPriority,
        }),
        api.listHandoffInbox(),
      ]);
      setTasks(taskList);
      setHandoffFiles(inbox);
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to load tasks.");
    }
  }, [filterWs, filterPriority, showToast]);

  useEffect(() => {
    loadTasks();
  }, [loadTasks]);

  useEffect(() => {
    if (!formWs && workspaces.length > 0) {
      setFormWs(workspaces[0].workspace_id);
    }
  }, [workspaces, formWs]);

  const todoTasks = useMemo(
    () => tasks.filter((t) => t.status === "todo" || t.status === "blocked"),
    [tasks]
  );
  const inProgressTasks = useMemo(
    () => tasks.filter((t) => t.status === "in_progress"),
    [tasks]
  );
  const doneTasks = useMemo(
    () => tasks.filter((t) => t.status === "done"),
    [tasks]
  );

  function openCreateModal(defaultStatus: "todo" | "in_progress" = "todo") {
    setEditingTask(null);
    setFormWs(
      filterWs !== "all" ? filterWs : workspaces[0]?.workspace_id || ""
    );
    setFormTitle("");
    setFormPriority("medium");
    setFormStatus(defaultStatus);
    setFormDeadline("");
    setModalOpen(true);
  }

  function openEditModal(task: TaskItem) {
    setEditingTask(task);
    setFormWs(task.workspace_id);
    setFormTitle(task.title);
    setFormPriority(task.priority || "medium");
    setFormStatus(task.status || "todo");
    setFormDeadline(task.deadline ? task.deadline.slice(0, 10) : "");
    setModalOpen(true);
  }

  async function handleSaveModal(e: FormEvent) {
    e.preventDefault();
    if (!formTitle.trim() || !formWs) return;
    try {
      if (editingTask) {
        await api.updateTask(editingTask.id, {
          workspace_id: formWs,
          title: formTitle.trim(),
          priority: formPriority,
          status: formStatus,
          deadline: formDeadline ? formDeadline : null,
        });
        showToast("ok", isVi ? "Đã cập nhật công việc." : "Task updated.");
      } else {
        const created = await api.createTask({
          workspace_id: formWs,
          title: formTitle.trim(),
          priority: formPriority,
          deadline: formDeadline ? formDeadline : null,
        });
        if (formStatus !== "todo" && created?.id) {
          await api.updateTask(created.id, {
            workspace_id: formWs,
            status: formStatus,
          });
        }
        showToast("ok", isVi ? "Đã tạo công việc mới." : "Task created.");
      }
      setModalOpen(false);
      await loadTasks();
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to save task.");
    }
  }

  async function handleComplete(task: TaskItem) {
    try {
      await api.completeTask(task.id, task.workspace_id);
      showToast("ok", isVi ? `Hoàn thành: ${task.title}` : `Completed: ${task.title}`);
      await loadTasks();
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Complete failed.");
    }
  }

  async function handleReopen(task: TaskItem) {
    try {
      await api.updateTask(task.id, {
        workspace_id: task.workspace_id,
        status: "todo",
      });
      await loadTasks();
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Reopen failed.");
    }
  }

  async function handleDelete(task: TaskItem) {
    try {
      await api.deleteTask(task.id, task.workspace_id);
      showToast("ok", isVi ? `Đã xóa: ${task.title}` : `Deleted: ${task.title}`);
      await loadTasks();
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Delete failed.");
    }
  }

  async function handleClearCompleted() {
    try {
      const res = await api.clearCompletedTasks(
        filterWs === "all" ? undefined : filterWs
      );
      showToast(
        "ok",
        isVi
          ? `Đã dọn ${res.cleared} task đã hoàn thành.`
          : `Cleared ${res.cleared} completed tasks.`
      );
      await loadTasks();
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Clear failed.");
    }
  }

  async function handleImportHandoff(filename: string) {
    try {
      await api.importHandoffFile(filename);
      showToast("ok", isVi ? `Đã nhập Handoff: ${filename}` : `Imported: ${filename}`);
      await loadTasks();
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Import failed.");
    }
  }

  // Drag & Drop handlers
  function onCardDragStart(e: DragEvent<HTMLDivElement>, task: TaskItem) {
    setDraggingId(task.id);
    e.dataTransfer.setData("text/plain", String(task.id));
    e.dataTransfer.effectAllowed = "move";
  }

  function onColDragOver(e: DragEvent<HTMLDivElement>, col: "todo" | "in_progress") {
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    if (dragOverCol !== col) setDragOverCol(col);
  }

  async function onColDrop(e: DragEvent<HTMLDivElement>, targetStatus: "todo" | "in_progress") {
    e.preventDefault();
    setDragOverCol(null);
    const idStr = e.dataTransfer.getData("text/plain");
    const taskId = Number(idStr || draggingId);
    setDraggingId(null);

    const task = tasks.find((t) => t.id === taskId);
    if (!task || task.status === targetStatus) return;

    // Optimistic update
    setTasks((prev) =>
      prev.map((t) => (t.id === taskId ? { ...t, status: targetStatus } : t))
    );

    try {
      await api.updateTask(task.id, {
        workspace_id: task.workspace_id,
        status: targetStatus,
      });
      await onDataChanged();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Move failed.");
      await loadTasks();
    }
  }

  function renderKanbanCard(task: TaskItem) {
    const overdue = isOverdue(task.deadline, task.status);
    const prioClass = PRIORITY_STYLE[task.priority] || PRIORITY_STYLE.medium;
    return (
      <div
        key={task.id}
        draggable
        onDragStart={(e) => onCardDragStart(e, task)}
        onDragEnd={() => {
          setDraggingId(null);
          setDragOverCol(null);
        }}
        className={`group rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3.5 transition hover:border-[var(--accent)]/60 ${
          draggingId === task.id ? "opacity-45" : ""
        }`}
      >
        <div className="flex items-start gap-2">
          <button
            onClick={() => handleComplete(task)}
            title={isVi ? "Đánh dấu hoàn thành" : "Mark complete"}
            className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border border-[var(--text-muted)]/60 text-transparent transition hover:border-emerald-400 hover:bg-emerald-500/15 hover:text-emerald-400"
          >
            <Check className="h-2.5 w-2.5" />
          </button>

          <div className="min-w-0 flex-1">
            <div className="text-xs leading-snug font-medium text-[var(--text-primary)]">
              {task.title}
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[10.5px]">
              <span className="truncate rounded bg-[var(--bg-hover)] px-1.5 py-0.5 text-[var(--text-muted)]">
                {wsNameMap[task.workspace_id] || task.workspace_id}
              </span>
              <span className={`rounded border px-1.5 py-0.5 font-medium uppercase ${prioClass}`}>
                {task.priority}
              </span>
              {task.status === "blocked" && (
                <span className="rounded border border-red-500/30 bg-red-500/15 px-1.5 py-0.5 font-medium text-red-400">
                  BLOCKED
                </span>
              )}
              {task.deadline && (
                <span
                  className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 ${
                    overdue
                      ? "bg-red-500/15 font-medium text-red-400"
                      : "text-[var(--text-muted)]"
                  }`}
                >
                  <CalendarIcon className="h-2.5 w-2.5" />
                  {task.deadline.slice(0, 10)}
                </span>
              )}
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-0.5 opacity-0 transition group-hover:opacity-100">
            <button
              onClick={() => openEditModal(task)}
              className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              title={isVi ? "Chỉnh sửa" : "Edit"}
            >
              <Pencil className="h-3 w-3" />
            </button>
            <button
              onClick={() => handleDelete(task)}
              className="rounded p-1 text-[var(--text-muted)] hover:bg-red-500/10 hover:text-red-400"
              title={isVi ? "Xóa" : "Delete"}
            >
              <Trash2 className="h-3 w-3" />
            </button>
            <GripVertical className="h-3.5 w-3.5 cursor-grab text-[var(--text-muted)]/60" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* HEADER */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-xs text-[var(--text-muted)]">AI Workbench / Tasks</div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">
            {isVi ? "Công việc & Handoff" : "Tasks & Handoff"}
          </h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            {isVi
              ? "Kéo-thả thẻ giữa 2 cột để đổi trạng thái · Task đã xong tự thu gọn để giữ không gian sạch."
              : "Drag cards across columns to update status · Completed tasks stay collapsed."}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowHandoff((s) => !s)}
            className="flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-1.5 text-xs hover:bg-[var(--bg-hover)]"
          >
            <Inbox className="h-3.5 w-3.5 text-[var(--accent)]" />
            <span>Handoff</span>
            {handoffFiles.length > 0 && (
              <span className="rounded-full bg-[var(--accent)] px-1.5 py-0.2 text-[10px] font-bold text-white">
                {handoffFiles.length}
              </span>
            )}
          </button>

          <button
            onClick={() => openCreateModal("todo")}
            className="flex items-center gap-1.5 rounded-lg bg-[var(--accent)] px-3.5 py-1.5 text-xs font-semibold text-white hover:opacity-90"
          >
            <Plus className="h-3.5 w-3.5" />
            {isVi ? "Thêm công việc" : "New Task"}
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

      {/* HANDOFF INBOX PANEL */}
      {showHandoff && (
        <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4">
          <div className="mb-2.5 flex items-center justify-between">
            <span className="flex items-center gap-2 text-xs font-semibold">
              <FileJson className="h-4 w-4 text-[var(--accent)]" />
              {isVi ? "Hộp thư Handoff JSON" : "Handoff JSON Inbox"}
            </span>
            <button
              onClick={() => setShowHandoff(false)}
              className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          {handoffFiles.length === 0 ? (
            <p className="text-xs text-[var(--text-muted)]">
              {isVi
                ? "Chưa có file cập nhật nào trong thư mục handoff/inbox."
                : "No JSON handoff files waiting in handoff/inbox."}
            </p>
          ) : (
            <div className="space-y-2">
              {handoffFiles.map((fn) => (
                <div
                  key={fn}
                  className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] px-3 py-2 text-xs"
                >
                  <span className="truncate font-mono text-[11.5px]">{fn}</span>
                  <button
                    onClick={() => handleImportHandoff(fn)}
                    className="rounded-md bg-[var(--accent)] px-2.5 py-1 text-[11px] font-medium text-white hover:opacity-90"
                  >
                    {isVi ? "Nhập ngay" : "Import"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* FILTER & VIEW BAR */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-3">
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={filterWs}
            onChange={(e) => setFilterWs(e.target.value)}
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-1.5 text-xs outline-none focus:border-[var(--accent)]"
          >
            <option value="all">{isVi ? "Tất cả Workspace" : "All Workspaces"}</option>
            {workspaces.map((w) => (
              <option key={w.workspace_id} value={w.workspace_id}>
                {w.name}
              </option>
            ))}
          </select>

          <select
            value={filterPriority}
            onChange={(e) => setFilterPriority(e.target.value)}
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-1.5 text-xs outline-none focus:border-[var(--accent)]"
          >
            <option value="all">{isVi ? "Mọi mức ưu tiên" : "All Priorities"}</option>
            <option value="urgent">Urgent</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>

        <div className="flex items-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-0.5 text-xs">
          <button
            onClick={() => setViewMode("kanban")}
            className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium transition ${
              viewMode === "kanban"
                ? "bg-[var(--bg-hover)] text-[var(--text-primary)]"
                : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            }`}
          >
            <LayoutGrid className="h-3.5 w-3.5" />
            Kanban
          </button>
          <button
            onClick={() => setViewMode("table")}
            className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium transition ${
              viewMode === "table"
                ? "bg-[var(--bg-hover)] text-[var(--text-primary)]"
                : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
            }`}
          >
            <List className="h-3.5 w-3.5" />
            {isVi ? "Bảng" : "Table"}
          </button>
        </div>
      </div>

      {/* MAIN CONTENT: KANBAN OR TABLE */}
      {viewMode === "kanban" ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {/* COLUMN 1: TO DO */}
          <div
            onDragOver={(e) => onColDragOver(e, "todo")}
            onDragLeave={() => setDragOverCol(null)}
            onDrop={(e) => onColDrop(e, "todo")}
            className={`flex min-h-72 flex-col rounded-2xl border p-3.5 transition ${
              dragOverCol === "todo"
                ? "border-[var(--accent)] bg-[var(--accent)]/5"
                : "border-[var(--border-subtle)] bg-[var(--bg-sidebar)]/60"
            }`}
          >
            <div className="mb-3 flex items-center justify-between px-1">
              <div className="flex items-center gap-2 text-xs font-semibold">
                <span className="h-2 w-2 rounded-full bg-zinc-400" />
                <span>{isVi ? "Cần làm (To Do)" : "To Do"}</span>
                <span className="rounded-full bg-[var(--bg-hover)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)]">
                  {todoTasks.length}
                </span>
              </div>
              <button
                onClick={() => openCreateModal("todo")}
                className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="space-y-2.5">
              {todoTasks.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[var(--border-subtle)] py-10 text-center text-xs text-[var(--text-muted)]">
                  {isVi ? "Không có việc nào cần làm." : "No tasks in To Do."}
                </div>
              ) : (
                todoTasks.map(renderKanbanCard)
              )}
            </div>
          </div>

          {/* COLUMN 2: IN PROGRESS */}
          <div
            onDragOver={(e) => onColDragOver(e, "in_progress")}
            onDragLeave={() => setDragOverCol(null)}
            onDrop={(e) => onColDrop(e, "in_progress")}
            className={`flex min-h-72 flex-col rounded-2xl border p-3.5 transition ${
              dragOverCol === "in_progress"
                ? "border-[var(--accent)] bg-[var(--accent)]/5"
                : "border-[var(--border-subtle)] bg-[var(--bg-sidebar)]/60"
            }`}
          >
            <div className="mb-3 flex items-center justify-between px-1">
              <div className="flex items-center gap-2 text-xs font-semibold">
                <span className="h-2 w-2 rounded-full bg-[var(--accent)]" />
                <span>{isVi ? "Đang làm (In Progress)" : "In Progress"}</span>
                <span className="rounded-full bg-[var(--bg-hover)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)]">
                  {inProgressTasks.length}
                </span>
              </div>
              <button
                onClick={() => openCreateModal("in_progress")}
                className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              >
                <Plus className="h-3.5 w-3.5" />
              </button>
            </div>

            <div className="space-y-2.5">
              {inProgressTasks.length === 0 ? (
                <div className="rounded-xl border border-dashed border-[var(--border-subtle)] py-10 text-center text-xs text-[var(--text-muted)]">
                  {isVi ? "Kéo thẻ vào đây khi bắt đầu làm." : "Drag cards here while working."}
                </div>
              ) : (
                inProgressTasks.map(renderKanbanCard)
              )}
            </div>
          </div>
        </div>
      ) : (
        /* TABLE VIEW */
        <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-sidebar)] text-[11px] text-[var(--text-muted)]">
              <tr>
                <th className="w-10 px-3 py-2.5"></th>
                <th className="px-3 py-2.5 font-semibold">{isVi ? "Công việc" : "Task"}</th>
                <th className="px-3 py-2.5 font-semibold">Workspace</th>
                <th className="px-3 py-2.5 font-semibold">{isVi ? "Trạng thái" : "Status"}</th>
                <th className="px-3 py-2.5 font-semibold">{isVi ? "Ưu tiên" : "Priority"}</th>
                <th className="px-3 py-2.5 font-semibold">{isVi ? "Hạn chót" : "Deadline"}</th>
                <th className="w-20 px-3 py-2.5 text-right"></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {[...todoTasks, ...inProgressTasks].length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-10 text-center text-[var(--text-muted)]">
                    {isVi ? "Không có công việc đang mở." : "No active tasks."}
                  </td>
                </tr>
              ) : (
                [...todoTasks, ...inProgressTasks].map((task) => {
                  const overdue = isOverdue(task.deadline, task.status);
                  const prioClass = PRIORITY_STYLE[task.priority] || PRIORITY_STYLE.medium;
                  return (
                    <tr key={task.id} className="hover:bg-[var(--bg-hover)]/50">
                      <td className="px-3 py-2.5">
                        <button
                          onClick={() => handleComplete(task)}
                          className="flex h-4 w-4 items-center justify-center rounded-full border border-[var(--text-muted)]/60 text-transparent hover:border-emerald-400 hover:text-emerald-400"
                        >
                          <Check className="h-2.5 w-2.5" />
                        </button>
                      </td>
                      <td className="px-3 py-2.5 font-medium">{task.title}</td>
                      <td className="px-3 py-2.5 text-[var(--text-muted)]">
                        {wsNameMap[task.workspace_id] || task.workspace_id}
                      </td>
                      <td className="px-3 py-2.5">
                        <span className="rounded bg-[var(--bg-hover)] px-2 py-0.5 text-[10.5px]">
                          {task.status}
                        </span>
                      </td>
                      <td className="px-3 py-2.5">
                        <span
                          className={`rounded border px-1.5 py-0.5 text-[10px] font-medium uppercase ${prioClass}`}
                        >
                          {task.priority}
                        </span>
                      </td>
                      <td
                        className={`px-3 py-2.5 ${
                          overdue ? "font-medium text-red-400" : "text-[var(--text-muted)]"
                        }`}
                      >
                        {task.deadline ? task.deadline.slice(0, 10) : "—"}
                      </td>
                      <td className="px-3 py-2.5 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            onClick={() => openEditModal(task)}
                            className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                          >
                            <Pencil className="h-3.5 w-3.5" />
                          </button>
                          <button
                            onClick={() => handleDelete(task)}
                            className="rounded p-1 text-[var(--text-muted)] hover:text-red-400"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* COLLAPSIBLE COMPLETED ARCHIVE */}
      <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-sidebar)]/40">
        <div className="flex items-center justify-between px-4 py-2.5">
          <button
            onClick={() => setShowCompleted((s) => !s)}
            className="flex items-center gap-2 text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)]"
          >
            {showCompleted ? (
              <ChevronDown className="h-3.5 w-3.5" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5" />
            )}
            <span>
              {isVi ? "Đã hoàn thành" : "Completed"} ({doneTasks.length})
            </span>
          </button>

          {doneTasks.length > 0 && (
            <button
              onClick={handleClearCompleted}
              className="text-[11px] text-[var(--text-muted)] hover:text-red-400"
            >
              {isVi ? "Dọn sạch mục đã xong" : "Clear completed"}
            </button>
          )}
        </div>

        {showCompleted && (
          <div className="space-y-1.5 border-t border-[var(--border-subtle)] p-3">
            {doneTasks.length === 0 ? (
              <p className="px-2 py-2 text-xs text-[var(--text-muted)]">
                {isVi ? "Chưa có công việc nào hoàn thành." : "No completed tasks yet."}
              </p>
            ) : (
              doneTasks.map((task) => (
                <div
                  key={task.id}
                  className="flex items-center justify-between rounded-lg px-2.5 py-1.5 text-xs hover:bg-[var(--bg-hover)]"
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <Check className="h-3.5 w-3.5 shrink-0 text-emerald-500" />
                    <span className="truncate text-[var(--text-muted)] line-through">
                      {task.title}
                    </span>
                    <span className="hidden rounded bg-[var(--bg-hover)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)] sm:inline">
                      {wsNameMap[task.workspace_id] || task.workspace_id}
                    </span>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      onClick={() => handleReopen(task)}
                      title={isVi ? "Mở lại" : "Reopen"}
                      className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-card)] hover:text-[var(--text-primary)]"
                    >
                      <RotateCcw className="h-3 w-3" />
                    </button>
                    <button
                      onClick={() => handleDelete(task)}
                      className="rounded p-1 text-[var(--text-muted)] hover:text-red-400"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>

      {/* CREATE / EDIT MODAL */}
      {modalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
          onClick={() => setModalOpen(false)}
        >
          <form
            onSubmit={handleSaveModal}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-md space-y-3.5 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-5 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">
                {editingTask
                  ? isVi
                    ? "Chỉnh sửa công việc"
                    : "Edit Task"
                  : isVi
                    ? "Thêm công việc mới"
                    : "New Task"}
              </h3>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {workspaces.length === 0 ? (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">
                {isVi
                  ? "Chưa có Workspace nào. Hãy tạo ít nhất 1 Workspace trước."
                  : "No workspaces available yet."}
              </div>
            ) : (
              <>
                <input
                  autoFocus
                  value={formTitle}
                  onChange={(e) => setFormTitle(e.target.value)}
                  placeholder={isVi ? "Tên công việc..." : "Task title..."}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-transparent px-3 py-2 text-xs outline-none focus:border-[var(--accent)]"
                />

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="mb-1 block text-[10.5px] text-[var(--text-muted)]">
                      Workspace
                    </label>
                    <select
                      value={formWs}
                      disabled={Boolean(editingTask)}
                      onChange={(e) => setFormWs(e.target.value)}
                      className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-1.5 text-xs outline-none disabled:opacity-60"
                    >
                      {workspaces.map((w) => (
                        <option key={w.workspace_id} value={w.workspace_id}>
                          {w.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-[10.5px] text-[var(--text-muted)]">
                      {isVi ? "Ưu tiên" : "Priority"}
                    </label>
                    <select
                      value={formPriority}
                      onChange={(e) => setFormPriority(e.target.value as Priority)}
                      className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-1.5 text-xs outline-none"
                    >
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                      <option value="urgent">Urgent</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label className="mb-1 block text-[10.5px] text-[var(--text-muted)]">
                      {isVi ? "Trạng thái" : "Status"}
                    </label>
                    <select
                      value={formStatus}
                      onChange={(e) => setFormStatus(e.target.value)}
                      className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-1.5 text-xs outline-none"
                    >
                      <option value="todo">To Do</option>
                      <option value="in_progress">In Progress</option>
                      <option value="blocked">Blocked</option>
                      <option value="done">Done</option>
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-[10.5px] text-[var(--text-muted)]">
                      {isVi ? "Hạn chót" : "Deadline"}
                    </label>
                    <input
                      type="date"
                      value={formDeadline}
                      onChange={(e) => setFormDeadline(e.target.value)}
                      className="w-full rounded-lg border border-[var(--border-subtle)] bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--accent)]"
                    />
                  </div>
                </div>
              </>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-lg border border-[var(--border-subtle)] px-3 py-1.5 text-xs hover:bg-[var(--bg-hover)]"
              >
                {isVi ? "Hủy" : "Cancel"}
              </button>
              <button
                type="submit"
                disabled={workspaces.length === 0 || !formTitle.trim()}
                className="rounded-lg bg-[var(--accent)] px-4 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40"
              >
                {editingTask ? (isVi ? "Lưu" : "Save") : isVi ? "Tạo" : "Create"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}