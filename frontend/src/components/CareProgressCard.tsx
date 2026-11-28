import { AlertTriangle, Check, ChevronRight } from "lucide-react";
import type { CareRecipient, CareTask, TodayCounts } from "../types/care";

interface CareProgressCardProps {
  recipient: CareRecipient;
  counts: TodayCounts;
  adherencePercent: number;
  lastCompletedTask: CareTask | null;
  nextPendingTask: CareTask | null;
  onSelect?: () => void;
}

function getProfileEmoji(label: string): string {
  const lower = label.toLowerCase();
  if (
    lower.includes("grandpa") ||
    lower.includes("grandfather") ||
    lower.includes("dad") ||
    lower.includes("father")
  ) {
    return "👴";
  }
  return "👵";
}

function formatShortTime(iso: string): string {
  return new Date(iso).toLocaleTimeString([], {
    hour: "numeric",
    minute: "2-digit",
  });
}

export function CareProgressCard({
  recipient,
  counts,
  adherencePercent,
  lastCompletedTask,
  nextPendingTask,
  onSelect,
}: CareProgressCardProps) {
  const clampedPct = Math.max(0, Math.min(100, adherencePercent));
  const size = 86;
  const strokeWidth = 8;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clampedPct / 100) * circumference;

  const hasOverdue = counts.overdue > 0;
  const allDone = counts.total > 0 && counts.done === counts.total;

  let statusHeadline = `${counts.done} of ${counts.total} tasks completed`;
  if (counts.total === 0) {
    statusHeadline = "No tasks scheduled today";
  } else if (allDone) {
    statusHeadline = "All tasks completed";
  } else if (hasOverdue) {
    statusHeadline = `${counts.overdue} overdue · ${counts.done}/${counts.total} completed`;
  }

  let statusDetail = recipient.name;
  if (lastCompletedTask) {
    const timeStr = formatShortTime(
      lastCompletedTask.completed_at ?? lastCompletedTask.due_time
    );
    statusDetail = `Last completed: ${lastCompletedTask.title} · ${timeStr}`;
  } else if (nextPendingTask) {
    statusDetail = `Next due: ${nextPendingTask.title} · ${formatShortTime(
      nextPendingTask.due_time
    )}`;
  }

  const Wrapper = onSelect ? "button" : "div";

  return (
    <Wrapper
      {...(onSelect ? { type: "button" as const, onClick: onSelect } : {})}
      className={`w-full rounded-3xl bg-gradient-to-br from-[#F48B44] to-[#E36E27] p-5 text-left text-white shadow-md transition ${
        onSelect
          ? "cursor-pointer hover:brightness-[1.03] active:scale-[0.99]"
          : ""
      }`}
    >
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-rose-100 text-3xl ring-4 ring-white/90 shadow-sm">
            <span role="img" aria-label={recipient.relationship_label}>
              {getProfileEmoji(recipient.relationship_label)}
            </span>
          </div>

          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-2xl font-extrabold leading-tight tracking-tight text-white">
                {recipient.relationship_label}
              </h3>
              {onSelect && (
                <ChevronRight className="h-5 w-5 text-white/80" />
              )}
            </div>
            <p className="text-sm font-medium text-white/85">
              {recipient.name}
            </p>
            <div className="mt-1 flex items-baseline gap-1.5">
              <span className="text-xl font-extrabold text-white">
                {clampedPct}%
              </span>
              <span className="text-sm font-medium text-white/90">
                adherence
              </span>
            </div>
          </div>
        </div>

        {/* Circular SVG Ring Progress Bar */}
        <div
          className="relative flex shrink-0 items-center justify-center rounded-full bg-white shadow-sm"
          style={{ width: size, height: size }}
          aria-label={`${clampedPct}% adherence`}
        >
          <svg
            width={size}
            height={size}
            viewBox={`0 0 ${size} ${size}`}
            className="-rotate-90"
          >
            <circle
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke="#E2E8F0"
              strokeWidth={strokeWidth}
            />
            <circle
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke={hasOverdue && clampedPct < 50 ? "#EA580C" : "#16A34A"}
              strokeWidth={strokeWidth}
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              strokeLinecap="round"
              className="transition-all duration-500"
            />
          </svg>
          <span
            className={`absolute text-base font-extrabold ${
              hasOverdue && clampedPct < 50
                ? "text-orange-600"
                : "text-[#16A34A]"
            }`}
          >
            {clampedPct}%
          </span>
        </div>
      </div>

      {/* Bottom White Status Pill */}
      <div className="mt-4 flex items-center gap-3 rounded-2xl bg-white px-4 py-3 text-slate-800 shadow-xs">
        <div
          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${
            hasOverdue
              ? "bg-rose-50 text-rose-600"
              : "bg-emerald-50 text-emerald-600"
          }`}
        >
          {hasOverdue ? (
            <AlertTriangle className="h-5 w-5" />
          ) : (
            <Check className="h-5 w-5 stroke-[2.5]" />
          )}
        </div>

        <div className="min-w-0 flex-1">
          <p
            className={`truncate text-sm font-bold ${
              hasOverdue ? "text-rose-700" : "text-emerald-700"
            }`}
          >
            {allDone ? "✓ All tasks completed" : statusHeadline}
          </p>
          <p className="truncate text-xs font-medium text-slate-500">
            {statusDetail}
          </p>
        </div>
      </div>
    </Wrapper>
  );
}
