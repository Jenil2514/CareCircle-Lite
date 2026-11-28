import {
  Activity,
  Check,
  ClipboardList,
  Clock,
  Loader2,
  PhoneCall,
  Pill,
  RotateCcw,
  Stethoscope,
  Trash2,
  Utensils,
} from "lucide-react";
import type { CareTask, TaskCategory } from "../types/care";
import { AvatarInitials } from "./AvatarInitials";

export type TaskBusyAction = "done" | "undo" | "delete" | null;

interface TaskCardProps {
  task: CareTask;
  variant: "overdue" | "due" | "done";
  busyAction: TaskBusyAction;
  onMarkDone: (taskId: number) => void;
  onUndo: (taskId: number) => void;
  onDelete: (taskId: number) => void;
}

const CATEGORY_META: Record<
  TaskCategory,
  { label: string; Icon: typeof Pill; pillClass: string }
> = {
  medicine: {
    label: "Medicine",
    Icon: Pill,
    pillClass: "bg-indigo-50 text-indigo-700 border-indigo-200",
  },
  appointment: {
    label: "Appointment",
    Icon: Stethoscope,
    pillClass: "bg-purple-50 text-purple-700 border-purple-200",
  },
  check_in: {
    label: "Check-in",
    Icon: PhoneCall,
    pillClass: "bg-sky-50 text-sky-700 border-sky-200",
  },
  meal: {
    label: "Meal",
    Icon: Utensils,
    pillClass: "bg-amber-50 text-amber-800 border-amber-200",
  },
  vitals: {
    label: "Vitals",
    Icon: Activity,
    pillClass: "bg-teal-50 text-teal-800 border-teal-200",
  },
  other: {
    label: "Care Task",
    Icon: ClipboardList,
    pillClass: "bg-slate-100 text-slate-700 border-slate-200",
  },
};

function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString([], {
    hour: "numeric",
    minute: "2-digit",
  });
}

function getRelativeBadge(dueIso: string, variant: "overdue" | "due" | "done"): string {
  const diffMins = Math.round((new Date(dueIso).getTime() - Date.now()) / 60000);
  if (variant === "overdue") {
    const lateMins = Math.abs(diffMins);
    if (lateMins < 60) return `${lateMins}m overdue`;
    const hrs = Math.floor(lateMins / 60);
    return `${hrs}h ${lateMins % 60}m overdue`;
  }
  if (variant === "due") {
    if (diffMins <= 1) return "Due now";
    if (diffMins < 60) return `In ${diffMins}m`;
    const hrs = Math.floor(diffMins / 60);
    return `In ${hrs}h ${diffMins % 60}m`;
  }
  return "";
}

export function TaskCard({
  task,
  variant,
  busyAction,
  onMarkDone,
  onUndo,
  onDelete,
}: TaskCardProps) {
  const isBusy = busyAction !== null;
  const meta = CATEGORY_META[task.category] ?? CATEGORY_META.other;
  const Icon = meta.Icon;

  const containerStyle =
    variant === "overdue"
      ? "border-rose-300 bg-rose-50/70"
      : variant === "done"
        ? "border-emerald-200 bg-emerald-50/50"
        : "border-slate-200 bg-white";

  const relativeText = getRelativeBadge(task.due_time, variant);

  return (
    <article
      className={`rounded-2xl border-2 p-4 shadow-xs transition ${containerStyle}`}
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${meta.pillClass}`}
            >
              <Icon className="h-3.5 w-3.5" />
              {meta.label}
            </span>

            <span
              className={`inline-flex items-center gap-1 text-sm font-bold ${
                variant === "overdue" ? "text-rose-700" : "text-slate-700"
              }`}
            >
              <Clock className="h-4 w-4" />
              {formatTime(task.due_time)}
              {relativeText && (
                <span className="ml-1 font-semibold">({relativeText})</span>
              )}
            </span>
          </div>

          <h3
            className={`text-lg font-bold leading-snug ${
              variant === "done"
                ? "text-slate-500 line-through"
                : "text-slate-900"
            }`}
          >
            {task.title}
          </h3>

          {task.notes && (
            <p className="text-sm leading-relaxed text-slate-600">
              {task.notes}
            </p>
          )}

          {variant === "done" && (
            <div className="flex flex-wrap items-center gap-2 pt-0.5 text-sm font-semibold text-emerald-800">
              {task.completed_by && (
                <AvatarInitials
                  name={task.completed_by.name}
                  color={task.completed_by.avatar_color}
                  size="xs"
                />
              )}
              <span>
                Done by {task.completed_by?.name ?? "Family"}
                {task.completed_at
                  ? ` at ${formatTime(task.completed_at)}`
                  : ""}
              </span>
            </div>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {variant !== "done" ? (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onMarkDone(task.id)}
              className={`flex min-h-[52px] flex-1 items-center justify-center gap-2 rounded-xl px-5 text-base font-bold text-white shadow-sm transition active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-65 sm:flex-initial ${
                variant === "overdue"
                  ? "bg-rose-600 hover:bg-rose-700"
                  : "bg-emerald-600 hover:bg-emerald-700"
              }`}
            >
              {busyAction === "done" ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" />
                  <span>Saving...</span>
                </>
              ) : (
                <>
                  <Check className="h-5 w-5 stroke-[2.5]" />
                  <span>Mark Done</span>
                </>
              )}
            </button>
          ) : (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onUndo(task.id)}
              className="inline-flex min-h-[44px] flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-65 sm:flex-initial"
            >
              {busyAction === "undo" ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Undoing...</span>
                </>
              ) : (
                <>
                  <RotateCcw className="h-4 w-4" />
                  <span>Undo</span>
                </>
              )}
            </button>
          )}

          <button
            type="button"
            disabled={isBusy}
            onClick={() => onDelete(task.id)}
            aria-label={`Remove ${task.title}`}
            title="Remove task"
            className={`inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 text-sm font-semibold text-slate-500 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700 disabled:cursor-not-allowed disabled:opacity-65 ${
              variant !== "done" ? "min-h-[52px]" : "min-h-[44px]"
            }`}
          >
            {busyAction === "delete" ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin text-rose-600" />
                <span className="text-xs text-rose-700">Removing...</span>
              </>
            ) : (
              <Trash2 className="h-4 w-4" />
            )}
          </button>
        </div>
      </div>
    </article>
  );
}
