const API_BASE = "http://127.0.0.1:8000/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export interface SystemStatus {
  user_name: string;
  default_language: "vi" | "en";
  server_time: string;
  has_google_api_key: boolean;
  student_model: string;
  subject_fallback_chain: string[];
  focus_mode: boolean;
  workspace_count: number;
  handoff_inbox_count: number;
  calendar: {
    google_credentials_found: boolean;
    google_token_authorized: boolean;
    calendar_id?: string;
  };
  gmail: {
    google_credentials_found: boolean;
    gmail_token_authorized: boolean;
    account_count: number;
    accounts?: { id: string; label: string; email?: string }[];
  };
}

export interface WorkspaceOverview {
  workspace_id: string;
  name: string;
  type: "subject" | "project";
  status: string;
  progress_percent: number | null;
  total_tasks: number;
  todo: number;
  in_progress: number;
  done: number;
  blocked: number;
  overdue_tasks: number;
  nearest_upcoming_deadline: string | null;
}

export interface TaskItem {
  id: number;
  workspace_id: string;
  title: string;
  priority: "low" | "medium" | "high" | "urgent";
  status: string;
  deadline: string | null;
}

export interface QuickNote {
  id: number;
  content: string;
  status: string;
  created_at?: string;
}

export interface ProposalItem {
  id: string;
  session_id?: string | null;
  kind: "create_task" | "create_schedule_block";
  status: string;
  reason?: string;
  payload: {
    workspace_id: string;
    title: string;
    priority?: string;
    deadline?: string | null;
    start_time?: string;
    end_time?: string;
  };
}

export interface CalendarCategory {
  id: number;
  name: string;
  color_hex: string;
}

export interface ScheduleBlock {
  id?: number | null;
  google_event_id?: string | null;
  source?: string;
  workspace_id?: string | null;
  title: string;
  start_time: string;
  end_time: string;
  category_id?: number | null;
  sync_status?: string;
}

export interface CalendarEventsResponse {
  events: ScheduleBlock[];
  google_event_categories: Record<string, number>;
  categories: CalendarCategory[];
}

export interface ChatSession {
  id?: string;
  session_id?: string;
  agent_key: string;
  title?: string;
  created_at?: string;
  updated_at?: string;
}

export interface ChatMessage {
  id?: number | string;
  role: "user" | "assistant";
  content: string;
  tools_used?: string[] | string | null;
  created_at?: string;
}

export interface SessionMessagesResponse {
  session_id: string;
  messages: ChatMessage[];
  pending_proposals: ProposalItem[];
}

export interface SendMessageResponse {
  reply: string;
  tools_used: string[];
  pending_proposals: ProposalItem[];
}

export interface MemoryItem {
  id: number;
  content: string;
  category?: string;
  created_at?: string;
}

export interface SubjectContextResponse {
  context: Record<string, unknown>;
  sources: unknown[];
  l0_index: unknown;
}

export interface L1OverviewResponse {
  filename: string;
  overview: unknown;
}

export const api = {
  getStatus: () => request<SystemStatus>("/system/status"),
  searchGlobal: (q: string) =>
    request<{ query: string; total: number; results: Record<string, unknown[]> }>(
      `/system/search?q=${encodeURIComponent(q)}`
    ),
  listQuickNotes: () => request<QuickNote[]>("/system/quick-notes"),
  addQuickNote: (content: string) =>
    request<QuickNote>("/system/quick-notes", {
      method: "POST",
      body: JSON.stringify({ content }),
    }),
  deleteQuickNote: (id: number) =>
    request(`/system/quick-notes/${id}`, { method: "DELETE" }),

  listProposals: (sessionId?: string) =>
    request<ProposalItem[]>(
      sessionId
        ? `/system/proposals?session_id=${encodeURIComponent(sessionId)}`
        : "/system/proposals"
    ),
  approveProposal: (id: string) =>
    request(`/system/proposals/${id}/approve`, { method: "POST" }),
  dismissProposal: (id: string) =>
    request(`/system/proposals/${id}/dismiss`, { method: "POST" }),

  getWorkspacesOverview: () =>
    request<WorkspaceOverview[]>("/workspaces/overview"),

  // --- Tasks & Handoff ---
  listTasks: (params?: {
    workspace_id?: string;
    status?: string;
    priority?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.workspace_id) qs.set("workspace_id", params.workspace_id);
    if (params?.status) qs.set("status", params.status);
    if (params?.priority) qs.set("priority", params.priority);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<TaskItem[]>(`/tasks${suffix}`);
  },
  getUpcomingTasks: (days = 7) =>
    request<TaskItem[]>(`/tasks/upcoming?days=${days}`),
  getOverdueTasks: () => request<TaskItem[]>("/tasks/overdue"),
  createTask: (body: {
    workspace_id: string;
    title: string;
    priority: string;
    deadline: string | null;
  }) =>
    request<TaskItem>("/tasks", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateTask: (
    taskId: number,
    body: {
      workspace_id: string;
      title?: string;
      priority?: string;
      status?: string;
      deadline?: string | null;
    }
  ) =>
    request(`/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  completeTask: (taskId: number, workspaceId: string) =>
    request(
      `/tasks/${taskId}/complete?workspace_id=${encodeURIComponent(workspaceId)}`,
      { method: "POST" }
    ),
  deleteTask: (taskId: number, workspaceId: string) =>
    request(
      `/tasks/${taskId}?workspace_id=${encodeURIComponent(workspaceId)}`,
      { method: "DELETE" }
    ),
  clearCompletedTasks: (workspaceId?: string) =>
    request<{ cleared: number }>(
      workspaceId
        ? `/tasks/completed/clear?workspace_id=${encodeURIComponent(workspaceId)}`
        : "/tasks/completed/clear",
      { method: "DELETE" }
    ),
  listHandoffInbox: () => request<string[]>("/tasks/handoff/inbox"),
  importHandoffFile: (filename: string) =>
    request<Record<string, unknown>>(
      `/tasks/handoff/import/${encodeURIComponent(filename)}`,
      { method: "POST" }
    ),

  // --- Subjects & Notes ---
  getSubjectContext: (subjectId: string) =>
    request<SubjectContextResponse>(
      `/subjects/${encodeURIComponent(subjectId)}/context`
    ),
  uploadSubjectSource: async (subjectId: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch(
      `${API_BASE}/subjects/${encodeURIComponent(subjectId)}/sources`,
      {
        method: "POST",
        body: formData,
      }
    );
    if (!res.ok) {
      const errText = await res.text();
      throw new Error(errText || `HTTP ${res.status}`);
    }
    return res.json() as Promise<{ uploaded: boolean; filename: string }>;
  },
  deleteSubjectSource: (subjectId: string, filename: string) =>
    request(
      `/subjects/${encodeURIComponent(subjectId)}/sources/${encodeURIComponent(filename)}`,
      { method: "DELETE" }
    ),
  syncSubjectIndex: (subjectId: string, force = true) =>
    request<unknown>(
      `/subjects/${encodeURIComponent(subjectId)}/index/sync?force=${force}`,
      { method: "POST" }
    ),
  getSubjectL1Overview: (subjectId: string, filename: string) =>
    request<L1OverviewResponse>(
      `/subjects/${encodeURIComponent(subjectId)}/index/l1/${encodeURIComponent(filename)}`
    ),
  readSubjectNote: (subjectId: string, filename: string) =>
    request<Record<string, unknown>>(
      `/subjects/${encodeURIComponent(subjectId)}/notes/${encodeURIComponent(filename)}`
    ),
  deleteSubjectNote: (subjectId: string, filename: string) =>
    request(
      `/subjects/${encodeURIComponent(subjectId)}/notes/${encodeURIComponent(filename)}`,
      { method: "DELETE" }
    ),
  deleteChapterProgress: (subjectId: string, chapterCode: string) =>
    request(
      `/subjects/${encodeURIComponent(subjectId)}/progress/${encodeURIComponent(chapterCode)}`,
      { method: "DELETE" }
    ),

  // --- Memory & Settings ---
  getProfile: () =>
    request<{ content?: string; profile?: string }>("/memory/profile"),
  saveProfile: (content: string) =>
    request("/memory/profile", {
      method: "PUT",
      body: JSON.stringify({ content }),
    }),
  listMemories: () => request<MemoryItem[]>("/memory/items"),
  addMemory: (content: string, category = "general") =>
    request<MemoryItem>("/memory/items", {
      method: "POST",
      body: JSON.stringify({ content, category }),
    }),
  deleteMemory: (memoryId: number) =>
    request(`/memory/items/${memoryId}`, { method: "DELETE" }),
  setFocusMode: (enabled: boolean) =>
    request("/memory/focus-mode", {
      method: "PUT",
      body: JSON.stringify({ enabled }),
    }),
  connectGmail: (label?: string) =>
    request("/memory/gmail/connect", {
      method: "POST",
      body: JSON.stringify(label ? { label } : {}),
    }),
  disconnectGmail: (accountId: string) =>
    request(`/memory/gmail/${encodeURIComponent(accountId)}`, {
      method: "DELETE",
    }),
  saveApiKey: (googleApiKey: string) =>
    request("/memory/settings/api-key", {
      method: "POST",
      body: JSON.stringify({ google_api_key: googleApiKey }),
    }),

  // --- Calendar ---
  getCalendarEvents: (includeGoogle = true) =>
    request<CalendarEventsResponse>(
      `/calendar/events?include_google=${includeGoogle}`
    ),
  createCalendarEvent: (body: {
    workspace_id: string;
    title: string;
    start_time: string;
    end_time: string;
    category_id?: number | null;
    sync_to_google?: boolean;
  }) =>
    request<ScheduleBlock>("/calendar/events", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  rescheduleCalendarEvent: (
    eventId: string,
    startTime: string,
    endTime: string,
    checkGoogle = true
  ) =>
    request(`/calendar/events/${encodeURIComponent(eventId)}/reschedule`, {
      method: "PATCH",
      body: JSON.stringify({
        start_time: startTime,
        end_time: endTime,
        check_google: checkGoogle,
      }),
    }),
  assignEventCategory: (eventId: string, categoryId: number | null) =>
    request(`/calendar/events/${encodeURIComponent(eventId)}/category`, {
      method: "PATCH",
      body: JSON.stringify({ category_id: categoryId }),
    }),
  deleteCalendarEvent: (blockId: number) =>
    request(`/calendar/events/${blockId}`, { method: "DELETE" }),
  createCategory: (name: string, colorHex: string) =>
    request<CalendarCategory>("/calendar/categories", {
      method: "POST",
      body: JSON.stringify({ name, color_hex: colorHex }),
    }),
  updateCategory: (id: number, name: string, colorHex: string) =>
    request(`/calendar/categories/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ name, color_hex: colorHex }),
    }),
  deleteCategory: (id: number) =>
    request(`/calendar/categories/${id}`, { method: "DELETE" }),

  // --- AI Agents Chat ---
  listAgents: () => request<string[]>("/chat/agents"),
  listChatSessions: (agentKey: string) =>
    request<ChatSession[]>(
      `/chat/sessions?agent_key=${encodeURIComponent(agentKey)}`
    ),
  createChatSession: (agentKey: string) =>
    request<ChatSession>("/chat/sessions", {
      method: "POST",
      body: JSON.stringify({ agent_key: agentKey }),
    }),
  deleteChatSession: (sessionId: string) =>
    request(`/chat/sessions/${encodeURIComponent(sessionId)}`, {
      method: "DELETE",
    }),
  getSessionMessages: (sessionId: string) =>
    request<SessionMessagesResponse>(
      `/chat/sessions/${encodeURIComponent(sessionId)}/messages`
    ),
  sendChatMessage: (
    sessionId: string,
    agentKey: string,
    content: string,
    lang: "vi" | "en"
  ) =>
    request<SendMessageResponse>(
      `/chat/sessions/${encodeURIComponent(sessionId)}/messages`,
      {
        method: "POST",
        body: JSON.stringify({ agent_key: agentKey, content, lang }),
      }
    ),
};