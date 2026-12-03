import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";
import FullCalendar from "@fullcalendar/react";
import dayGridPlugin from "@fullcalendar/daygrid";
import timeGridPlugin from "@fullcalendar/timegrid";
import interactionPlugin from "@fullcalendar/interaction";
import viLocale from "@fullcalendar/core/locales/vi";
import type {
  DateSelectArg,
  DatesSetArg,
  DayHeaderContentArg,
  EventClickArg,
  EventContentArg,
  EventDropArg,
  EventMountArg,
} from "@fullcalendar/core";
import type { EventResizeDoneArg } from "@fullcalendar/interaction";
import {
  Calendar as CalendarIcon,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  FolderKanban,
  PanelRight,
  Plus,
  Trash2,
  X,
} from "lucide-react";
import {
  api,
  type CalendarCategory,
  type ScheduleBlock,
  type WorkspaceOverview,
} from "../lib/api";

const FC_PLUGINS = [dayGridPlugin, timeGridPlugin, interactionPlugin];
const FC_LOCALES = [viLocale];
const SLOT_LABEL_FORMAT = {
  hour: "2-digit" as const,
  minute: "2-digit" as const,
  hour12: false,
};
const EVENT_TIME_FORMAT = {
  hour: "2-digit" as const,
  minute: "2-digit" as const,
  hour12: false,
};

interface Props {
  lang: "vi" | "en";
  dark: boolean;
  workspaces: WorkspaceOverview[];
  googleConnected: boolean;
}

type CalView = "timeGridWeek" | "timeGridDay" | "dayGridMonth";

interface EventMeta {
  id: string;
  title: string;
  workspaceId: string | null;
  workspaceName: string;
  start: string;
  end: string;
  categoryId: number | null;
  isWorkbench: boolean;
  sourceLabel: string;
}

interface ContextMenuState {
  x: number;
  y: number;
  event: EventMeta;
}

function escapeHtml(str: string): string {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function hexToRgba(hex: string, alpha: number): string {
  const clean = hex.replace("#", "");
  const r = parseInt(clean.slice(0, 2), 16) || 35;
  const g = parseInt(clean.slice(2, 4), 16) || 131;
  const b = parseInt(clean.slice(4, 6), 16) || 226;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

function toDateKey(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate()
  ).padStart(2, "0")}`;
}

function toMonthKey(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function parseDateKey(key: string): Date {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(y, (m || 1) - 1, d || 1);
}

function parseMonthKey(key: string): Date {
  const [y, m] = key.split("-").map(Number);
  return new Date(y, (m || 1) - 1, 1);
}

function formatTimeShort(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.slice(11, 16);
  return d.toLocaleTimeString("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function formatDuration(startIso: string, endIso: string): string {
  const diffMin = Math.max(
    0,
    Math.round((new Date(endIso).getTime() - new Date(startIso).getTime()) / 60000)
  );
  const h = Math.floor(diffMin / 60);
  const m = diffMin % 60;
  if (h > 0 && m > 0) return `${h}h ${m}m`;
  if (h > 0) return `${h}h`;
  return `${m}m`;
}

function formatDateHeading(iso: string, isVi: boolean): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.slice(0, 10);
  return d.toLocaleDateString(isVi ? "vi-VN" : "en-US", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export default function SchedulePage({
  lang,
  dark,
  workspaces,
  googleConnected,
}: Props) {
  const calRef = useRef<FullCalendar | null>(null);
  const evMetaRef = useRef<Record<string, EventMeta>>({});

  const [includeGoogle, setIncludeGoogle] = useState(googleConnected);
  const [view, setView] = useState<CalView>("timeGridWeek");
  const [activeDateKey, setActiveDateKey] = useState<string>(() => toDateKey(new Date()));
  const [miniMonthKey, setMiniMonthKey] = useState<string>(() => toMonthKey(new Date()));

  const [events, setEvents] = useState<ScheduleBlock[]>([]);
  const [gcCatMap, setGcCatMap] = useState<Record<string, number>>({});
  const [categories, setCategories] = useState<CalendarCategory[]>([]);
  const [hiddenCatIds, setHiddenCatIds] = useState<number[]>([]);
  const [toast, setToast] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const [showInspector, setShowInspector] = useState(true);
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null);
  const [ctxMenu, setCtxMenu] = useState<ContextMenuState | null>(null);

  const [quickSlot, setQuickSlot] = useState<{ start: string; end: string } | null>(null);
  const [qaTitle, setQaTitle] = useState("");
  const [qaWs, setQaWs] = useState(workspaces[0]?.workspace_id || "");
  const [qaCat, setQaCat] = useState<number | null>(null);
  const [qaSync, setQaSync] = useState(googleConnected);

  const [addingCat, setAddingCat] = useState(false);
  const [newCatName, setNewCatName] = useState("");
  const [newCatColor, setNewCatColor] = useState("#3B82F6");

  const isVi = lang === "vi";

  const wsNameMap = useMemo(
    () => Object.fromEntries(workspaces.map((w) => [w.workspace_id, w.name])),
    [workspaces]
  );
  const catById = useMemo(
    () => Object.fromEntries(categories.map((c) => [c.id, c])),
    [categories]
  );

  const showToast = useCallback((type: "ok" | "err", text: string) => {
    setToast({ type, text });
    window.setTimeout(() => setToast(null), 3200);
  }, []);

  const loadCalendar = useCallback(async () => {
    try {
      const data = await api.getCalendarEvents(includeGoogle);
      setEvents(data.events || []);
      setGcCatMap(data.google_event_categories || {});
      setCategories(data.categories || []);
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to load calendar.");
    }
  }, [includeGoogle, showToast]);

  useEffect(() => {
    if (googleConnected) {
      setIncludeGoogle(true);
      setQaSync(true);
    }
  }, [googleConnected]);

  useEffect(() => {
    loadCalendar();
  }, [loadCalendar]);

  useEffect(() => {
    if (!qaWs && workspaces.length > 0) {
      setQaWs(workspaces[0].workspace_id);
    }
  }, [workspaces, qaWs]);

  useEffect(() => {
    if (!ctxMenu) return;
    const close = () => setCtxMenu(null);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    window.addEventListener("click", close);
    window.addEventListener("contextmenu", close);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("click", close);
      window.removeEventListener("contextmenu", close);
      window.removeEventListener("keydown", onKey);
    };
  }, [ctxMenu]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      const calApi = calRef.current?.getApi();
      if (!calApi) return;

      const k = e.key.toLowerCase();
      if (k === "t") {
        calApi.today();
      } else if (k === "w") {
        setView("timeGridWeek");
        calApi.changeView("timeGridWeek");
      } else if (k === "d") {
        setView("timeGridDay");
        calApi.changeView("timeGridDay");
      } else if (k === "m") {
        setView("dayGridMonth");
        calApi.changeView("dayGridMonth");
      } else if (e.key === "ArrowLeft") {
        calApi.prev();
      } else if (e.key === "ArrowRight") {
        calApi.next();
      } else if (e.key === "]") {
        setShowInspector((s) => !s);
      } else if (e.key === "Escape") {
        setSelectedEventId(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const { fcEvents, metaMap } = useMemo(() => {
    const nextMetaMap: Record<string, EventMeta> = {};
    const mapped = events
      .map((b, idx) => {
        const isWb = b.source === "workbench_sqlite" && b.id != null;
        const evId = isWb
          ? `wb_${b.id}`
          : b.google_event_id
            ? `gc_${b.google_event_id}`
            : `ext_${idx}`;
        const wsLabel = b.workspace_id ? wsNameMap[b.workspace_id] || b.workspace_id : "";
        const cid = isWb
          ? (b.category_id ?? null)
          : b.google_event_id
            ? (gcCatMap[b.google_event_id] ?? null)
            : null;

        if (cid !== null && hiddenCatIds.includes(cid)) {
          return null;
        }

        const baseHex =
          cid && catById[cid] ? catById[cid].color_hex : isWb ? "#3B82F6" : "#64748B";

        nextMetaMap[evId] = {
          id: evId,
          title: b.title,
          workspaceId: b.workspace_id || null,
          workspaceName: wsLabel,
          start: b.start_time,
          end: b.end_time,
          categoryId: cid,
          isWorkbench: isWb,
          sourceLabel: isWb ? "AI Workbench" : "Google Calendar",
        };

        return {
          id: evId,
          title: b.title,
          start: b.start_time,
          end: b.end_time,
          editable: isWb || Boolean(b.google_event_id),
          backgroundColor: hexToRgba(baseHex, dark ? 0.28 : 0.16),
          borderColor: baseHex,
          textColor: dark ? "#F3F4F6" : "#1F1E1B",
        };
      })
      .filter((item): item is NonNullable<typeof item> => item !== null);

    return { fcEvents: mapped, metaMap: nextMetaMap };
  }, [events, wsNameMap, gcCatMap, hiddenCatIds, catById, dark]);

  evMetaRef.current = metaMap;
  const selectedEvent = selectedEventId ? metaMap[selectedEventId] || null : null;

  const activeDate = useMemo(() => parseDateKey(activeDateKey), [activeDateKey]);
  const miniMonth = useMemo(() => parseMonthKey(miniMonthKey), [miniMonthKey]);

  const miniDays = useMemo(() => {
    const year = miniMonth.getFullYear();
    const month = miniMonth.getMonth();
    const first = new Date(year, month, 1);
    const offset = (first.getDay() + 6) % 7;
    const start = new Date(year, month, 1 - offset);
    return Array.from({ length: 42 }, (_, i) => {
      const d = new Date(start);
      d.setDate(start.getDate() + i);
      return d;
    });
  }, [miniMonth]);

  const monthHeading = useMemo(() => {
    const raw = activeDate.toLocaleDateString(isVi ? "vi-VN" : "en-US", {
      month: "long",
      year: "numeric",
    });
    return raw.charAt(0).toUpperCase() + raw.slice(1);
  }, [activeDate, isVi]);

  const handleDatesSet = useCallback((arg: DatesSetArg) => {
    const mid = new Date((arg.start.getTime() + arg.end.getTime()) / 2);
    const nextDateKey = toDateKey(mid);
    const nextMonthKey = toMonthKey(mid);
    setActiveDateKey((prev) => (prev === nextDateKey ? prev : nextDateKey));
    setMiniMonthKey((prev) => (prev === nextMonthKey ? prev : nextMonthKey));
  }, []);

  function handleChangeView(nextView: CalView) {
    setView(nextView);
    calRef.current?.getApi().changeView(nextView);
  }

  const handleEventDidMount = useCallback((info: EventMountArg) => {
    info.el.oncontextmenu = (e: MouseEvent) => {
      e.preventDefault();
      e.stopPropagation();
      const meta = evMetaRef.current[info.event.id];
      if (!meta) return;
      const x = Math.min(e.clientX, window.innerWidth - 240);
      const y = Math.min(e.clientY, window.innerHeight - 320);
      setCtxMenu({ x: Math.max(12, x), y: Math.max(12, y), event: meta });
    };
  }, []);

  const handleEventClick = useCallback((info: EventClickArg) => {
    info.jsEvent.stopPropagation();
    setSelectedEventId(info.event.id);
    setShowInspector(true);
  }, []);

  const handleReschedule = useCallback(
    async (arg: EventDropArg | EventResizeDoneArg) => {
      const evId = arg.event.id;
      const newStart = arg.event.startStr;
      const newEnd = arg.event.endStr;
      try {
        await api.rescheduleCalendarEvent(evId, newStart, newEnd, includeGoogle);
        showToast(
          "ok",
          isVi ? `Đã dời lịch: ${arg.event.title}` : `Rescheduled: ${arg.event.title}`
        );
        await loadCalendar();
      } catch (err) {
        arg.revert();
        showToast("err", err instanceof Error ? err.message : "Reschedule failed.");
      }
    },
    [includeGoogle, isVi, loadCalendar, showToast]
  );

  const handleSelectSlot = useCallback((sel: DateSelectArg) => {
    setQuickSlot({ start: sel.startStr, end: sel.endStr });
    setQaTitle("");
    setQaCat(null);
  }, []);

  const renderDayHeader = useCallback(
    (arg: DayHeaderContentArg) => {
      const d = arg.date;
      const weekday = escapeHtml(
        d.toLocaleDateString(isVi ? "vi-VN" : "en-US", { weekday: "short" })
      );
      const dayNum = d.getDate();

      if (arg.view.type === "dayGridMonth") {
        return {
          html: `<span class="text-[11px] font-medium text-[var(--text-muted)] uppercase">${weekday}</span>`,
        };
      }

      const wdClass = arg.isToday
        ? "font-semibold text-[var(--text-primary)]"
        : "text-[var(--text-muted)]";
      const numClass = arg.isToday
        ? "inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-[#eb5757] px-1 text-[11px] font-bold text-white"
        : "font-medium text-[var(--text-muted)]";

      return {
        html: `<div class="flex items-center justify-center gap-1.5 text-xs"><span class="${wdClass}">${weekday}</span><span class="${numClass}">${dayNum}</span></div>`,
      };
    },
    [isVi]
  );

  const renderEventContent = useCallback((arg: EventContentArg) => {
    const title = escapeHtml(arg.event.title || "");
    const time = escapeHtml(arg.timeText || "");
    return {
      html: `<div class="flex h-full flex-col overflow-hidden leading-snug"><div class="line-clamp-2 text-[11.5px] font-semibold tracking-tight">${title}</div>${
        time ? `<div class="mt-0.5 truncate text-[10.5px] opacity-75">${time}</div>` : ""
      }</div>`,
    };
  }, []);

  async function handleCreateQuickEvent(e: FormEvent) {
    e.preventDefault();
    if (!quickSlot || !qaTitle.trim() || !qaWs) return;
    try {
      await api.createCalendarEvent({
        workspace_id: qaWs,
        title: qaTitle.trim(),
        start_time: quickSlot.start,
        end_time: quickSlot.end,
        category_id: qaCat,
        sync_to_google: qaSync && googleConnected,
      });
      setQuickSlot(null);
      showToast("ok", isVi ? `Đã tạo lịch: ${qaTitle.trim()}` : `Created: ${qaTitle.trim()}`);
      await loadCalendar();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to create event.");
    }
  }

  async function handleAssignColor(ev: EventMeta, cid: number | null) {
    setCtxMenu(null);
    try {
      await api.assignEventCategory(ev.id, cid);
      showToast("ok", isVi ? `Đã đổi màu: ${ev.title}` : `Updated color: ${ev.title}`);
      await loadCalendar();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to update color.");
    }
  }

  async function handleDeleteEvent(ev: EventMeta) {
    setCtxMenu(null);
    if (!ev.isWorkbench) return;
    try {
      await api.deleteCalendarEvent(Number(ev.id.slice(3)));
      if (selectedEventId === ev.id) setSelectedEventId(null);
      showToast("ok", isVi ? `Đã xóa sự kiện: ${ev.title}` : `Deleted: ${ev.title}`);
      await loadCalendar();
    } catch (err) {
      showToast("err", err instanceof Error ? err.message : "Failed to delete event.");
    }
  }

  const todayKey = toDateKey(new Date());
  const miniWeekdays = isVi
    ? ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
    : ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];

  return (
    <div className="notion-cal flex h-full w-full overflow-hidden bg-[var(--bg-main)]">
      {/* MAIN CALENDAR AREA */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* TOP BAR */}
        <header className="flex h-13 shrink-0 items-center justify-between border-b border-[var(--border-subtle)] px-5">
          <div className="flex items-center gap-3">
            <h1 className="text-lg font-bold tracking-tight">{monthHeading}</h1>
            <span className="rounded bg-[var(--bg-hover)] px-1.5 py-0.5 text-[10px] font-medium text-[var(--text-muted)]">
              GMT+7
            </span>
          </div>

          <div className="flex items-center gap-2">
            <div className="flex items-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-0.5 text-xs">
              {(
                [
                  { id: "timeGridWeek", label: isVi ? "Tuần" : "Week" },
                  { id: "timeGridDay", label: isVi ? "Ngày" : "Day" },
                  { id: "dayGridMonth", label: isVi ? "Tháng" : "Month" },
                ] as { id: CalView; label: string }[]
              ).map((item) => (
                <button
                  key={item.id}
                  onClick={() => handleChangeView(item.id)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                    view === item.id
                      ? "bg-[var(--bg-hover)] text-[var(--text-primary)] shadow-xs"
                      : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>

            <button
              onClick={() => calRef.current?.getApi().today()}
              className="rounded-lg border border-[var(--border-subtle)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
              title="Shortcut: T"
            >
              {isVi ? "Hôm nay" : "Today"}
            </button>

            <div className="flex items-center gap-0.5">
              <button
                onClick={() => calRef.current?.getApi().prev()}
                className="rounded-md p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>
              <button
                onClick={() => calRef.current?.getApi().next()}
                className="rounded-md p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>

            <div className="mx-1 h-4 w-px bg-[var(--border-subtle)]" />

            <button
              onClick={() => setShowInspector((s) => !s)}
              className={`rounded-md p-1.5 transition ${
                showInspector
                  ? "bg-[var(--bg-hover)] text-[var(--text-primary)]"
                  : "text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
              }`}
              title={isVi ? "Đóng/mở bảng chi tiết (])" : "Toggle inspector (])"}
            >
              <PanelRight className="h-4 w-4" />
            </button>
          </div>
        </header>

        {/* Floating Toast */}
        {toast && (
          <div className="fixed bottom-5 left-1/2 z-50 -translate-x-1/2">
            <div
              className={`rounded-lg border px-4 py-2 text-xs font-medium shadow-xl backdrop-blur-md ${
                toast.type === "ok"
                  ? "border-emerald-500/30 bg-zinc-900/95 text-emerald-400"
                  : "border-red-500/30 bg-zinc-900/95 text-red-400"
              }`}
            >
              {toast.text}
            </div>
          </div>
        )}

        {/* FULLCALENDAR GRID */}
        <div className="min-h-0 flex-1 overflow-hidden">
          <FullCalendar
            ref={calRef}
            plugins={FC_PLUGINS}
            locales={FC_LOCALES}
            locale={isVi ? "vi" : "en"}
            initialView="timeGridWeek"
            headerToolbar={false}
            firstDay={1}
            editable={true}
            selectable={true}
            selectMirror={true}
            allDaySlot={false}
            nowIndicator={true}
            expandRows={true}
            slotMinTime="06:00:00"
            slotMaxTime="23:30:00"
            slotDuration="00:30:00"
            slotLabelInterval="01:00:00"
            scrollTime="07:00:00"
            height="100%"
            slotLabelFormat={SLOT_LABEL_FORMAT}
            eventTimeFormat={EVENT_TIME_FORMAT}
            events={fcEvents}
            datesSet={handleDatesSet}
            dayHeaderContent={renderDayHeader}
            eventContent={renderEventContent}
            eventDidMount={handleEventDidMount}
            eventDrop={handleReschedule}
            eventResize={handleReschedule}
            select={handleSelectSlot}
            eventClick={handleEventClick}
          />
        </div>
      </div>

      {/* RIGHT INSPECTOR PANEL */}
      {showInspector && (
        <aside className="flex w-72 shrink-0 flex-col border-l border-[var(--border-subtle)] bg-[var(--bg-sidebar)]">
          {selectedEvent ? (
            <div className="flex flex-1 flex-col overflow-y-auto p-4">
              <div className="mb-4 flex items-center justify-between">
                <span className="text-xs font-semibold text-[var(--text-muted)]">
                  {isVi ? "Chi tiết sự kiện" : "Event"}
                </span>
                <button
                  onClick={() => setSelectedEventId(null)}
                  className="rounded-md p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>

              <h2 className="text-sm leading-snug font-semibold text-[var(--text-primary)]">
                {selectedEvent.title}
              </h2>

              <div className="mt-4 space-y-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-main)] p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="flex items-center gap-2 font-medium">
                    <Clock className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                    {formatTimeShort(selectedEvent.start)} → {formatTimeShort(selectedEvent.end)}
                  </span>
                  <span className="rounded bg-[var(--bg-hover)] px-1.5 py-0.5 text-[11px] text-[var(--text-muted)]">
                    {formatDuration(selectedEvent.start, selectedEvent.end)}
                  </span>
                </div>
                <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
                  <CalendarIcon className="h-3.5 w-3.5" />
                  {formatDateHeading(selectedEvent.start, isVi)}
                </div>
              </div>

              <div className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-4 text-xs">
                {selectedEvent.workspaceName && (
                  <div className="flex items-center gap-2 text-[var(--text-muted)]">
                    <FolderKanban className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                    <span className="truncate text-[var(--text-primary)]">
                      {selectedEvent.workspaceName}
                    </span>
                  </div>
                )}
                <div className="flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
                  <span
                    className={`h-2 w-2 rounded-full ${
                      selectedEvent.isWorkbench ? "bg-[var(--accent)]" : "bg-emerald-500"
                    }`}
                  />
                  {selectedEvent.sourceLabel}
                </div>
              </div>

              <div className="mt-4 border-t border-[var(--border-subtle)] pt-4">
                <div className="mb-2 text-[10px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
                  {isVi ? "Danh mục màu" : "Color Category"}
                </div>
                <div className="space-y-1">
                  <button
                    onClick={() => handleAssignColor(selectedEvent, null)}
                    className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-xs hover:bg-[var(--bg-hover)]"
                  >
                    <span className="flex items-center gap-2">
                      <span className="h-2.5 w-2.5 rounded-full bg-zinc-500" />
                      {isVi ? "(Mặc định)" : "(Default)"}
                    </span>
                    {selectedEvent.categoryId === null && (
                      <Check className="h-3.5 w-3.5 text-[var(--accent)]" />
                    )}
                  </button>
                  {categories.map((cat) => (
                    <button
                      key={cat.id}
                      onClick={() => handleAssignColor(selectedEvent, cat.id)}
                      className="flex w-full items-center justify-between rounded-lg px-2 py-1.5 text-left text-xs hover:bg-[var(--bg-hover)]"
                    >
                      <span className="flex items-center gap-2 truncate">
                        <span
                          className="h-2.5 w-2.5 shrink-0 rounded-full"
                          style={{ backgroundColor: cat.color_hex }}
                        />
                        <span className="truncate">{cat.name}</span>
                      </span>
                      {selectedEvent.categoryId === cat.id && (
                        <Check className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                      )}
                    </button>
                  ))}
                </div>
              </div>

              <div className="mt-auto border-t border-[var(--border-subtle)] pt-4">
                {selectedEvent.isWorkbench ? (
                  <button
                    onClick={() => handleDeleteEvent(selectedEvent)}
                    className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-red-500/25 bg-red-500/10 py-2 text-xs font-medium text-red-400 hover:bg-red-500/20"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    {isVi ? "Xóa sự kiện này" : "Delete event"}
                  </button>
                ) : (
                  <p className="text-[11px] text-[var(--text-muted)]">
                    {isVi
                      ? "Kéo-thả trực tiếp trên lưới để dời giờ Google Calendar."
                      : "Drag directly on the grid to reschedule Google Calendar events."}
                  </p>
                )}
              </div>
            </div>
          ) : (
            <div className="flex flex-1 flex-col overflow-y-auto p-4">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-xs font-semibold capitalize">
                  {miniMonth.toLocaleDateString(isVi ? "vi-VN" : "en-US", {
                    month: "long",
                    year: "numeric",
                  })}
                </span>
                <div className="flex items-center gap-0.5">
                  <button
                    onClick={() =>
                      setMiniMonthKey(
                        toMonthKey(new Date(miniMonth.getFullYear(), miniMonth.getMonth() - 1, 1))
                      )
                    }
                    className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={() =>
                      setMiniMonthKey(
                        toMonthKey(new Date(miniMonth.getFullYear(), miniMonth.getMonth() + 1, 1))
                      )
                    }
                    className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
                  >
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-7 gap-y-1 text-center text-[11px]">
                {miniWeekdays.map((wd) => (
                  <div key={wd} className="pb-1 text-[10px] font-medium text-[var(--text-muted)]">
                    {wd}
                  </div>
                ))}
                {miniDays.map((d, idx) => {
                  const key = toDateKey(d);
                  const inMonth = d.getMonth() === miniMonth.getMonth();
                  const isTodayCell = key === todayKey;
                  const isActiveCell = key === activeDateKey;
                  return (
                    <button
                      key={idx}
                      onClick={() => calRef.current?.getApi().gotoDate(d)}
                      className={`mx-auto flex h-6 w-6 items-center justify-center rounded-md text-[11px] transition ${
                        isTodayCell
                          ? "bg-[#eb5757] font-bold text-white"
                          : isActiveCell
                            ? "bg-[var(--bg-hover)] font-semibold text-[var(--text-primary)]"
                            : inMonth
                              ? "text-[var(--text-primary)] hover:bg-[var(--bg-hover)]"
                              : "text-[var(--text-muted)]/40 hover:bg-[var(--bg-hover)]"
                      }`}
                    >
                      {d.getDate()}
                    </button>
                  );
                })}
              </div>

              <div className="mt-5 border-t border-[var(--border-subtle)] pt-4">
                <div className="mb-2 text-[10px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
                  {isVi ? "Nguồn lịch" : "Calendars"}
                </div>
                <label className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-1.5 text-xs hover:bg-[var(--bg-hover)]">
                  <span className="flex items-center gap-2">
                    <span
                      className={`h-2.5 w-2.5 rounded-xs ${
                        googleConnected ? "bg-emerald-500" : "bg-zinc-500"
                      }`}
                    />
                    Google Calendar
                  </span>
                  <input
                    type="checkbox"
                    checked={includeGoogle}
                    disabled={!googleConnected}
                    onChange={(e) => setIncludeGoogle(e.target.checked)}
                    className="accent-[var(--accent)]"
                  />
                </label>
              </div>

              <div className="mt-4 border-t border-[var(--border-subtle)] pt-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-[10px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
                    {isVi ? "Danh mục màu" : "Categories"}
                  </span>
                  <button
                    onClick={() => setAddingCat((a) => !a)}
                    className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                    title={isVi ? "Thêm danh mục" : "Add category"}
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                </div>

                {addingCat && (
                  <form
                    onSubmit={async (e) => {
                      e.preventDefault();
                      if (!newCatName.trim()) return;
                      await api.createCategory(newCatName.trim(), newCatColor);
                      setNewCatName("");
                      setAddingCat(false);
                      await loadCalendar();
                    }}
                    className="mb-2 flex items-center gap-1.5"
                  >
                    <input
                      type="color"
                      value={newCatColor}
                      onChange={(e) => setNewCatColor(e.target.value)}
                      className="h-6 w-7 shrink-0 cursor-pointer rounded border border-[var(--border-subtle)] bg-transparent"
                    />
                    <input
                      autoFocus
                      value={newCatName}
                      onChange={(e) => setNewCatName(e.target.value)}
                      placeholder={isVi ? "Tên danh mục..." : "Name..."}
                      className="min-w-0 flex-1 rounded-md border border-[var(--border-subtle)] bg-transparent px-2 py-1 text-xs outline-none focus:border-[var(--accent)]"
                    />
                    <button
                      type="submit"
                      className="rounded-md bg-[var(--accent)] px-2 py-1 text-xs font-medium text-white"
                    >
                      <Check className="h-3.5 w-3.5" />
                    </button>
                  </form>
                )}

                <div className="space-y-0.5">
                  {categories.map((cat) => {
                    const isHidden = hiddenCatIds.includes(cat.id);
                    return (
                      <div
                        key={cat.id}
                        className="group flex items-center justify-between rounded-lg px-2 py-1.5 text-xs hover:bg-[var(--bg-hover)]"
                      >
                        <button
                          onClick={() =>
                            setHiddenCatIds((prev) =>
                              prev.includes(cat.id)
                                ? prev.filter((id) => id !== cat.id)
                                : [...prev, cat.id]
                            )
                          }
                          className={`flex min-w-0 flex-1 items-center gap-2 text-left ${
                            isHidden ? "opacity-40 line-through" : ""
                          }`}
                        >
                          <span
                            className="h-2.5 w-2.5 shrink-0 rounded-xs"
                            style={{ backgroundColor: cat.color_hex }}
                          />
                          <span className="truncate">{cat.name}</span>
                        </button>
                        <button
                          onClick={async () => {
                            await api.deleteCategory(cat.id);
                            await loadCalendar();
                          }}
                          className="opacity-0 transition group-hover:opacity-100"
                        >
                          <Trash2 className="h-3 w-3 text-[var(--text-muted)] hover:text-red-400" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="mt-auto border-t border-[var(--border-subtle)] pt-3 text-[10.5px] leading-relaxed text-[var(--text-muted)]">
                <div>
                  <kbd className="rounded bg-[var(--bg-hover)] px-1">T</kbd>{" "}
                  {isVi ? "Hôm nay" : "Today"} ·{" "}
                  <kbd className="rounded bg-[var(--bg-hover)] px-1">W</kbd>/
                  <kbd className="rounded bg-[var(--bg-hover)] px-1">D</kbd>/
                  <kbd className="rounded bg-[var(--bg-hover)] px-1">M</kbd>{" "}
                  {isVi ? "Đổi chế độ" : "Views"}
                </div>
                <div className="mt-1">
                  {isVi
                    ? "Bôi đen ô trống để tạo nhanh · Chuột phải để đổi màu."
                    : "Drag empty slots to add · Right-click to recolor."}
                </div>
              </div>
            </div>
          )}
        </aside>
      )}

      {/* RIGHT-CLICK CONTEXT MENU */}
      {ctxMenu && (
        <div
          style={{ top: ctxMenu.y, left: ctxMenu.x }}
          onClick={(e) => e.stopPropagation()}
          onContextMenu={(e) => e.stopPropagation()}
          className="fixed z-50 max-h-80 w-56 overflow-y-auto rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-2 shadow-2xl"
        >
          <div className="mb-1.5 truncate px-2 py-1 text-xs font-semibold">
            {ctxMenu.event.title}
          </div>
          <div className="mb-1 px-2 text-[10px] font-semibold tracking-wider text-[var(--text-muted)] uppercase">
            {isVi ? "Đổi màu danh mục" : "Color Category"}
          </div>

          <div className="space-y-0.5">
            <button
              onClick={() => handleAssignColor(ctxMenu.event, null)}
              className="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-xs hover:bg-[var(--bg-hover)]"
            >
              <span className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full bg-zinc-500" />
                {isVi ? "(Mặc định)" : "(Default)"}
              </span>
              {ctxMenu.event.categoryId === null && (
                <Check className="h-3.5 w-3.5 text-[var(--accent)]" />
              )}
            </button>

            {categories.map((cat) => (
              <button
                key={cat.id}
                onClick={() => handleAssignColor(ctxMenu.event, cat.id)}
                className="flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-xs hover:bg-[var(--bg-hover)]"
              >
                <span className="flex items-center gap-2 truncate">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ backgroundColor: cat.color_hex }}
                  />
                  <span className="truncate">{cat.name}</span>
                </span>
                {ctxMenu.event.categoryId === cat.id && (
                  <Check className="h-3.5 w-3.5 shrink-0 text-[var(--accent)]" />
                )}
              </button>
            ))}
          </div>

          <div className="my-1.5 border-t border-[var(--border-subtle)]" />

          {ctxMenu.event.isWorkbench ? (
            <button
              onClick={() => handleDeleteEvent(ctxMenu.event)}
              className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-xs text-red-400 hover:bg-red-500/10"
            >
              <Trash2 className="h-3.5 w-3.5" />
              {isVi ? "Xóa sự kiện này" : "Delete event"}
            </button>
          ) : (
            <div className="px-2 py-1 text-[11px] text-[var(--text-muted)]">
              {isVi
                ? "Sự kiện Google Calendar (kéo trực tiếp để đổi giờ)"
                : "Google Calendar event (drag to reschedule)"}
            </div>
          )}
        </div>
      )}

      {/* QUICK-ADD EVENT MODAL */}
      {quickSlot && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
          onClick={() => setQuickSlot(null)}
        >
          <form
            onSubmit={handleCreateQuickEvent}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-md space-y-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-5 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">
                ➕ {isVi ? "Thêm khối lịch mới" : "New Schedule Block"}
              </h3>
              <button
                type="button"
                onClick={() => setQuickSlot(null)}
                className="rounded p-1 text-[var(--text-muted)] hover:bg-[var(--bg-hover)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="text-[11px] text-[var(--text-muted)]">
              🕒 {quickSlot.start.replace("T", " ").slice(0, 16)} →{" "}
              {quickSlot.end.replace("T", " ").slice(0, 16)}
            </div>

            {workspaces.length === 0 ? (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-400">
                {isVi
                  ? "Chưa có Workspace nào. Hãy tạo ít nhất 1 Workspace trước khi thêm lịch."
                  : "No workspaces yet. Create at least one workspace first."}
              </div>
            ) : (
              <>
                <input
                  autoFocus
                  value={qaTitle}
                  onChange={(e) => setQaTitle(e.target.value)}
                  placeholder={isVi ? "Tên buổi học / công việc..." : "Event title..."}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-transparent px-3 py-2 text-xs outline-none focus:border-[var(--accent)]"
                />

                <div className="grid grid-cols-2 gap-2">
                  <select
                    value={qaWs}
                    onChange={(e) => setQaWs(e.target.value)}
                    className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-1.5 text-xs outline-none"
                  >
                    {workspaces.map((w) => (
                      <option key={w.workspace_id} value={w.workspace_id}>
                        {w.name}
                      </option>
                    ))}
                  </select>

                  <select
                    value={qaCat ?? ""}
                    onChange={(e) => setQaCat(e.target.value ? Number(e.target.value) : null)}
                    className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-1.5 text-xs outline-none"
                  >
                    <option value="">{isVi ? "(Màu mặc định)" : "(Default color)"}</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>

                {googleConnected && (
                  <label className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
                    <input
                      type="checkbox"
                      checked={qaSync}
                      onChange={(e) => setQaSync(e.target.checked)}
                      className="accent-[var(--accent)]"
                    />
                    {isVi ? "Đồng bộ sang Google Calendar" : "Sync to Google Calendar"}
                  </label>
                )}
              </>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setQuickSlot(null)}
                className="rounded-lg border border-[var(--border-subtle)] px-3 py-1.5 text-xs hover:bg-[var(--bg-hover)]"
              >
                {isVi ? "Hủy" : "Cancel"}
              </button>
              <button
                type="submit"
                disabled={workspaces.length === 0 || !qaTitle.trim()}
                className="rounded-lg bg-[var(--accent)] px-4 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40"
              >
                {isVi ? "Tạo lịch" : "Create"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}