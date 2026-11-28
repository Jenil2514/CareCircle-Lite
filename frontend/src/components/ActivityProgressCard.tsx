import { useEffect, useState } from "react";
import { Check } from "lucide-react";
import { fetchTaskActivity } from "../api/client";
import type { ActivityPeriod, ActivitySummary } from "../types/care";

interface ActivityProgressCardProps {
  recipientId: number;
  recipientLabel?: string;
  refreshTrigger: number;
}

export function ActivityProgressCard({
  recipientId,
  recipientLabel,
  refreshTrigger,
}: ActivityProgressCardProps) {
  const [period, setPeriod] = useState<ActivityPeriod>("weekly");
  const [data, setData] = useState<ActivitySummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchTaskActivity(period, recipientId)
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch(() => {
        if (!cancelled) setData(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [period, recipientId, refreshTrigger]);

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-bold text-slate-900">
            {period === "weekly" ? "Weekly activity" : "Monthly activity"}
          </h2>
          {data && (
            <p className="text-xs font-medium text-slate-500">
              {recipientLabel ? `${recipientLabel} · ${data.title}` : data.title}
            </p>
          )}
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-0.5">
          <button
            type="button"
            onClick={() => setPeriod("weekly")}
            className={`rounded-lg px-3 py-1 text-xs font-bold transition ${
              period === "weekly"
                ? "bg-white text-slate-900 shadow-2xs"
                : "text-slate-500 hover:text-slate-800"
            }`}
          >
            This week
          </button>
          <button
            type="button"
            onClick={() => setPeriod("monthly")}
            className={`rounded-lg px-3 py-1 text-xs font-bold transition ${
              period === "monthly"
                ? "bg-white text-slate-900 shadow-2xs"
                : "text-slate-500 hover:text-slate-800"
            }`}
          >
            Monthly
          </button>
        </div>
      </div>

      {loading && !data ? (
        <div className="py-6 text-center text-sm text-slate-400">
          Loading activity...
        </div>
      ) : data ? (
        <>
          <div className="mt-4 grid grid-cols-7 gap-2">
            {data.days.map((day) => {
              const isComplete = day.status === "complete";
              const isPartial = day.status === "partial";

              return (
                <div
                  key={day.date}
                  title={`${day.date}: ${day.done}/${day.total} tasks completed`}
                  className="flex flex-col items-center gap-1.5"
                >
                  <div
                    className={`flex items-center justify-center rounded-full font-bold transition ${
                      period === "weekly"
                        ? "h-10 w-10 text-xs"
                        : "h-8 w-8 text-[11px]"
                    } ${
                      isComplete
                        ? "bg-[#EA7E3B] text-white shadow-xs"
                        : isPartial
                          ? "border-2 border-[#EA7E3B] bg-[#FFF0E6] text-[#C2591B]"
                          : "border-2 border-dashed border-[#F3B895] bg-white text-slate-400"
                    } ${day.is_today ? "ring-2 ring-teal-500/40 ring-offset-1" : ""}`}
                  >
                    {isComplete ? (
                      <Check
                        className={
                          period === "weekly"
                            ? "h-5 w-5 stroke-[2.75]"
                            : "h-4 w-4 stroke-[2.75]"
                        }
                      />
                    ) : isPartial ? (
                      <span>
                        {day.done}/{day.total}
                      </span>
                    ) : period === "monthly" ? (
                      <span>{day.label}</span>
                    ) : null}
                  </div>

                  {period === "weekly" && (
                    <span
                      className={`text-[11px] font-semibold ${
                        day.is_today ? "text-teal-700" : "text-slate-500"
                      }`}
                    >
                      {day.label}
                    </span>
                  )}
                </div>
              );
            })}
          </div>

          <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs font-semibold text-slate-500">
            <span>
              {data.total_done} of {data.total_tasks} tasks done
            </span>
            <span>{data.completed_days} full day(s) ✓</span>
          </div>
        </>
      ) : null}
    </section>
  );
}
