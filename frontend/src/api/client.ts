import type {
  AIAssistantLog,
  ActivityPeriod,
  ActivitySummary,
  AuthTokenResponse,
  CareRecipient,
  CareTask,
  CreateRecipientPayload,
  CreateTaskPayload,
  DemoUser,
  FamilyMember,
  InviteAcceptResponse,
  InviteCreatePayload,
  InviteResponse,
  InviteValidation,
  MemberLoginPayload,
  MemberRegisterPayload,
  MemberRelation,
  RecipientOverview,
  StreamDoneMeta,
  TaskCompleteResponse,
  TodayTasksResponse,
} from "../types/care";

const STORAGE_TOKEN_KEY = "carecircle_access_token";

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export function getAuthToken(): string | null {
  return localStorage.getItem(STORAGE_TOKEN_KEY);
}

export function setAuthToken(token: string): void {
  localStorage.setItem(STORAGE_TOKEN_KEY, token);
}

export function clearAuthToken(): void {
  localStorage.removeItem(STORAGE_TOKEN_KEY);
}

/** Client's local offset ahead of UTC in minutes (e.g., +330 for IST). */
export function getLocalUtcOffsetMinutes(): number {
  return -new Date().getTimezoneOffset();
}

function extractErrorMessage(rawText: string, status: number): string {
  if (!rawText) {
    return `Request failed with status ${status}`;
  }
  try {
    const parsed = JSON.parse(rawText) as {
      detail?: string | Array<{ msg?: string }>;
    };
    if (typeof parsed.detail === "string" && parsed.detail.trim()) {
      return parsed.detail;
    }
    if (Array.isArray(parsed.detail) && parsed.detail.length > 0) {
      const firstMsg = parsed.detail[0]?.msg;
      if (firstMsg) return firstMsg;
    }
  } catch {
    // Non-JSON error body
  }
  return rawText;
}

async function authFetch(
  input: RequestInfo | URL,
  init: RequestInit = {}
): Promise<Response> {
  const token = getAuthToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(input, { ...init, headers });
  if (res.status === 401) {
    clearAuthToken();
    unauthorizedHandler?.();
  }
  return res;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text();
    throw new Error(extractErrorMessage(text, res.status));
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export async function loginMember(
  payload: MemberLoginPayload
): Promise<AuthTokenResponse> {
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await handleResponse<AuthTokenResponse>(res);
  setAuthToken(data.access_token);
  return data;
}

export async function registerMember(
  payload: MemberRegisterPayload
): Promise<AuthTokenResponse> {
  const res = await fetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await handleResponse<AuthTokenResponse>(res);
  setAuthToken(data.access_token);
  return data;
}

export async function fetchCurrentMember(): Promise<FamilyMember> {
  const res = await authFetch("/api/auth/me");
  return handleResponse<FamilyMember>(res);
}

export async function fetchDemoUsers(): Promise<DemoUser[]> {
  const res = await fetch("/api/auth/demo-users");
  return handleResponse<DemoUser[]>(res);
}

export async function demoQuickLogin(
  memberId: number,
  inviteToken?: string | null
): Promise<AuthTokenResponse> {
  const res = await fetch("/api/auth/demo-login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      member_id: memberId,
      invite_token: inviteToken ?? null,
    }),
  });
  const data = await handleResponse<AuthTokenResponse>(res);
  setAuthToken(data.access_token);
  return data;
}

export async function fetchRecipients(): Promise<CareRecipient[]> {
  const res = await authFetch("/api/recipients");
  return handleResponse<CareRecipient[]>(res);
}

export async function fetchRecipientsOverview(
  circleId?: number | null
): Promise<RecipientOverview[]> {
  const params = new URLSearchParams({
    utc_offset_minutes: String(getLocalUtcOffsetMinutes()),
  });
  if (circleId !== undefined && circleId !== null) {
    params.set("circle_id", String(circleId));
  }
  const res = await authFetch(`/api/recipients/overview?${params.toString()}`);
  return handleResponse<RecipientOverview[]>(res);
}

export async function createRecipient(
  payload: CreateRecipientPayload
): Promise<CareRecipient> {
  const res = await authFetch("/api/recipients", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<CareRecipient>(res);
}

export async function fetchMembers(): Promise<FamilyMember[]> {
  const res = await authFetch("/api/members");
  return handleResponse<FamilyMember[]>(res);
}

export async function fetchMemberRelations(
  memberId: number
): Promise<MemberRelation[]> {
  const res = await authFetch(`/api/members/${memberId}/relations`);
  return handleResponse<MemberRelation[]>(res);
}

export async function saveMemberRelation(
  memberId: number,
  recipientId: number,
  relation: string
): Promise<MemberRelation> {
  const res = await authFetch(`/api/members/${memberId}/relations`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ recipient_id: recipientId, relation }),
  });
  return handleResponse<MemberRelation>(res);
}

export async function fetchTodayTasks(
  recipientId?: number
): Promise<TodayTasksResponse> {
  const params = new URLSearchParams({
    utc_offset_minutes: String(getLocalUtcOffsetMinutes()),
  });
  if (recipientId !== undefined) {
    params.set("recipient_id", String(recipientId));
  }
  const res = await authFetch(`/api/tasks/today?${params.toString()}`);
  return handleResponse<TodayTasksResponse>(res);
}

export async function createTask(payload: CreateTaskPayload): Promise<CareTask> {
  const res = await authFetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<CareTask>(res);
}

export async function completeTask(
  taskId: number,
  completedById: number
): Promise<TaskCompleteResponse> {
  const res = await authFetch(`/api/tasks/${taskId}/complete`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ completed_by_id: completedById }),
  });
  return handleResponse<TaskCompleteResponse>(res);
}

export async function uncompleteTask(taskId: number): Promise<CareTask> {
  const res = await authFetch(`/api/tasks/${taskId}/uncomplete`, {
    method: "POST",
  });
  return handleResponse<CareTask>(res);
}

export async function deleteTask(taskId: number): Promise<void> {
  const res = await authFetch(`/api/tasks/${taskId}`, {
    method: "DELETE",
  });
  return handleResponse<void>(res);
}

export async function fetchTaskActivity(
  period: ActivityPeriod,
  recipientId?: number
): Promise<ActivitySummary> {
  const params = new URLSearchParams({
    period,
    utc_offset_minutes: String(getLocalUtcOffsetMinutes()),
  });
  if (recipientId !== undefined) {
    params.set("recipient_id", String(recipientId));
  }
  const res = await authFetch(`/api/tasks/activity?${params.toString()}`);
  return handleResponse<ActivitySummary>(res);
}

export async function fetchAssistantLogs(
  limit = 20,
  recipientId?: number,
  circleId?: number | null
): Promise<AIAssistantLog[]> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (recipientId !== undefined) {
    params.set("recipient_id", String(recipientId));
  }
  if (circleId !== undefined && circleId !== null) {
    params.set("circle_id", String(circleId));
  }
  const res = await authFetch(`/api/assistant/logs?${params.toString()}`);
  return handleResponse<AIAssistantLog[]>(res);
}

export async function createInviteLink(
  payload: InviteCreatePayload
): Promise<InviteResponse> {
  const res = await authFetch("/api/invites", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return handleResponse<InviteResponse>(res);
}

export async function validateInviteLink(
  token: string
): Promise<InviteValidation> {
  const res = await fetch(`/api/invites/${encodeURIComponent(token)}`);
  return handleResponse<InviteValidation>(res);
}

export async function acceptInviteLink(
  token: string,
  memberId: number
): Promise<InviteAcceptResponse> {
  const res = await authFetch(`/api/invites/${encodeURIComponent(token)}/accept`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ member_id: memberId }),
  });
  return handleResponse<InviteAcceptResponse>(res);
}

export async function streamAskToday(
  question: string,
  recipientId: number | undefined,
  circleId: number | null | undefined,
  onToken: (token: string) => void,
  onDone: (meta: StreamDoneMeta) => void
): Promise<void> {
  const res = await authFetch("/api/assistant/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      circle_id: circleId ?? null,
      recipient_id: recipientId ?? null,
      utc_offset_minutes: getLocalUtcOffsetMinutes(),
    }),
  });

  if (!res.ok || !res.body) {
    const text = await res.text();
    throw new Error(
      extractErrorMessage(text, res.status) ||
        "Failed to connect to assistant stream"
    );
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line.startsWith("data: ")) continue;
      const jsonStr = line.slice(6).trim();
      if (!jsonStr) continue;

      const event = JSON.parse(jsonStr) as {
        token?: string;
        done: boolean;
        latency_ms?: number;
        model_used?: string;
        log_id?: number;
      };

      if (event.done) {
        onDone({
          latency_ms: event.latency_ms ?? 0,
          model_used: event.model_used ?? "context-synthesizer",
          log_id: event.log_id ?? 0,
        });
      } else if (event.token) {
        onToken(event.token);
      }
    }
  }
}
