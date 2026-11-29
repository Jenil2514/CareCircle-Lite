export type TaskCategory =
  | "medicine"
  | "appointment"
  | "check_in"
  | "meal"
  | "vitals"
  | "other";

export type TaskStatus = "pending" | "completed";

export interface CareCircle {
  id: number;
  name: string;
  created_at: string;
}

export interface CareRecipient {
  id: number;
  circle_id?: number | null;
  name: string;
  relationship_label: string;
  notes: string | null;
  created_at: string;
}

export interface FamilyMember {
  id: number;
  name: string;
  role: string;
  relation: string;
  avatar_color: string;
  circle_id?: number | null;
  circles?: CareCircle[];
}

export interface MemberLoginPayload {
  name: string;
  password: string;
  relation?: string | null;
  invite_token?: string | null;
}

export interface MemberRegisterPayload {
  name: string;
  password: string;
  relation?: string | null;
  invite_token?: string | null;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  member: FamilyMember;
}

export interface DemoUser {
  id: number;
  name: string;
  role: string;
  avatar_color: string;
}

export interface MemberRelation {
  member_id: number;
  recipient_id: number;
  relation: string;
}

export type ActivityPeriod = "weekly" | "monthly";

export interface ActivityDay {
  date: string;
  label: string;
  done: number;
  total: number;
  status: "complete" | "partial" | "pending" | "empty";
  is_today: boolean;
}

export interface ActivitySummary {
  period: ActivityPeriod;
  title: string;
  days: ActivityDay[];
  total_done: number;
  total_tasks: number;
  completed_days: number;
}

export interface CareTask {
  id: number;
  recipient_id: number;
  title: string;
  category: TaskCategory;
  due_time: string;
  status: TaskStatus;
  completed_by_id: number | null;
  completed_by: FamilyMember | null;
  completed_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface TodayCounts {
  overdue: number;
  due: number;
  done: number;
  total: number;
}

export interface TodayTasksResponse {
  recipient: CareRecipient | null;
  overdue: CareTask[];
  due: CareTask[];
  done: CareTask[];
  counts: TodayCounts;
  adherence_percent: number;
  generated_at: string;
}

export interface RecipientOverview {
  recipient: CareRecipient;
  counts: TodayCounts;
  adherence_percent: number;
  last_completed_task: CareTask | null;
  next_pending_task: CareTask | null;
}

export interface CreateRecipientPayload {
  circle_id?: number | null;
  name: string;
  relationship_label: string;
  notes?: string | null;
}

export interface TaskCompleteResponse {
  task: CareTask;
  already_completed: boolean;
  message: string;
}

export interface CreateTaskPayload {
  recipient_id: number;
  title: string;
  category: TaskCategory;
  due_time: string;
  notes?: string | null;
}

export interface AIAssistantLog {
  id: number;
  recipient_id?: number | null;
  scope?: string;
  question: string;
  context_sent: string;
  answer: string;
  latency_ms: number;
  model_used: string;
  created_at: string;
}

export interface InviteCreatePayload {
  circle_id?: number | null;
  created_by_id?: number | null;
  recipient_id?: number | null;
  suggested_relation?: string | null;
}

export interface InviteResponse {
  token: string;
  invite_path: string;
  circle_id?: number | null;
  circle_name?: string | null;
  created_by_name: string | null;
  recipient_id: number | null;
  recipient_name: string | null;
  suggested_relation: string | null;
  expires_at: string;
}

export interface InviteValidation {
  valid: boolean;
  token: string;
  circle_id?: number | null;
  circle_name?: string | null;
  created_by_name: string | null;
  recipient: CareRecipient | null;
  suggested_relation: string | null;
  expires_at: string | null;
}

export interface InviteAcceptResponse {
  circle: CareCircle;
  recipient_id: number | null;
}

export interface StreamDoneMeta {
  latency_ms: number;
  model_used: string;
  log_id: number;
}
