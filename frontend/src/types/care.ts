export type TaskCategory =
  | "medicine"
  | "appointment"
  | "check_in"
  | "meal"
  | "vitals"
  | "other";

export type TaskStatus = "pending" | "completed";

export interface CareRecipient {
  id: number;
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
}

export interface MemberLoginPayload {
  name: string;
  relation: string;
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
  question: string;
  context_sent: string;
  answer: string;
  latency_ms: number;
  model_used: string;
  created_at: string;
}

export interface StreamDoneMeta {
  latency_ms: number;
  model_used: string;
  log_id: number;
}
