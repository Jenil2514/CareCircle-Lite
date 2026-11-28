import { useEffect, useState } from "react";
import { Clock, Database, X } from "lucide-react";
import { fetchAssistantLogs } from "../api/client";
import type { AIAssistantLog } from "../types/care";

interface AILogsDrawerProps {
  isOpen: boolean;
  circleId?: number | null;
  recipientId?: number;
  recipientLabel?: string;
  onClose: () => void;
}

export function AILogsDrawer({
  isOpen,
  circleId,
  recipientId,
  recipientLabel,
  onClose,
}: AILogsDrawerProps) {
  const [logs, setLogs] = useState<AIAssistantLog[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setLoading(true);
    fetchAssistantLogs(20, recipientId, circleId)
      .then(setLogs)
      .catch(() => setLogs([]))
      .finally(() => setLoading(false));
  }, [isOpen, recipientId, circleId]);

  if (!isOpen) return null;

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 backdrop-blur-xs sm:items-center sm:p-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-t-3xl bg-white shadow-xl sm:rounded-2xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <Database className="h-5 w-5 text-teal-700" />
            <h2 className="text-lg font-bold text-slate-900">
              {recipientLabel
                ? `${recipientLabel}'s AI Logs`
                : "AI Interaction Logs"}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close logs"
            className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {loading ? (
            <p className="text-center text-sm text-slate-500">
              Loading assistant logs...
            </p>
          ) : logs.length === 0 ? (
            <p className="text-center text-sm text-slate-500">
              No assistant queries logged yet. Try asking a question in "Ask
              about today"!
            </p>
          ) : (
            logs.map((log) => (
              <div
                key={log.id}
                className="rounded-xl border border-slate-200 bg-slate-50 p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-slate-500">
                  <span>
                    #{log.id} • {log.scope === "profile" ? "Profile (Tasks & Logs)" : "Home (Profiles)"} • {log.model_used}
                  </span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-0.5 text-slate-700 shadow-2xs">
                    <Clock className="h-3 w-3 text-teal-600" />
                    {log.latency_ms} ms
                  </span>
                </div>
                <p className="mt-2 text-base font-bold text-slate-900">
                  Q: {log.question}
                </p>
                <p className="mt-1.5 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                  A: {log.answer}
                </p>
                <details className="mt-2">
                  <summary className="cursor-pointer text-xs font-semibold text-teal-700 hover:underline">
                    View context sent to assistant
                  </summary>
                  <pre className="mt-2 whitespace-pre-wrap rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-600">
                    {log.context_sent}
                  </pre>
                </details>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
