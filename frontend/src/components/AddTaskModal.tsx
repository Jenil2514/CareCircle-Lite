import { useEffect, useState, type FormEvent } from "react";
import { Loader2, Plus, X } from "lucide-react";
import type { CreateTaskPayload, TaskCategory } from "../types/care";

interface AddTaskModalProps {
  isOpen: boolean;
  recipientId: number;
  onClose: () => void;
  onCreate: (payload: CreateTaskPayload) => Promise<void>;
}

const CATEGORIES: { value: TaskCategory; label: string }[] = [
  { value: "medicine", label: "Medicine" },
  { value: "vitals", label: "Vitals" },
  { value: "appointment", label: "Doctor" },
  { value: "check_in", label: "Check-in" },
  { value: "meal", label: "Meal" },
  { value: "other", label: "Other" },
];

const QUICK_TITLES = [
  { title: "Evening BP Tablet", category: "medicine" as TaskCategory },
  { title: "Check Blood Sugar", category: "vitals" as TaskCategory },
  { title: "Check-in Phone Call", category: "check_in" as TaskCategory },
  { title: "Confirm Doctor Appointment", category: "appointment" as TaskCategory },
];

function toLocalDateTimeInput(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate()
  )}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function AddTaskModal({
  isOpen,
  recipientId,
  onClose,
  onCreate,
}: AddTaskModalProps) {
  const defaultDate = new Date(Date.now() + 60 * 60 * 1000);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<TaskCategory>("medicine");
  const [dueLocal, setDueLocal] = useState(toLocalDateTimeInput(defaultDate));
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !submitting) onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, submitting, onClose]);

  if (!isOpen) return null;

  const setQuickTime = (minutesFromNow: number | "tonight8pm") => {
    const d = new Date();
    if (minutesFromNow === "tonight8pm") {
      d.setHours(20, 0, 0, 0);
      if (d.getTime() < Date.now()) {
        d.setHours(22, 0, 0, 0);
      }
    } else {
      d.setMinutes(d.getMinutes() + minutesFromNow);
    }
    setDueLocal(toLocalDateTimeInput(d));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;

    setSubmitting(true);
    setError(null);
    try {
      const isoUtc = new Date(dueLocal).toISOString();
      await onCreate({
        recipient_id: recipientId,
        title: title.trim(),
        category,
        due_time: isoUtc,
        notes: notes.trim() || null,
      });
      setTitle("");
      setNotes("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add task");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      onClick={() => {
        if (!submitting) onClose();
      }}
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 p-0 backdrop-blur-xs sm:items-center sm:p-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-t-3xl bg-white p-5 shadow-xl sm:rounded-2xl sm:p-6"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-bold text-slate-900">Add Care Task</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Quick Fill
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            {QUICK_TITLES.map((preset) => (
              <button
                key={preset.title}
                type="button"
                onClick={() => {
                  setTitle(preset.title);
                  setCategory(preset.category);
                }}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100"
              >
                + {preset.title}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label className="block text-sm font-bold text-slate-700">
              Task Name
            </label>
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. 8:00 PM Blood Pressure Tablet"
              className="mt-1.5 min-h-[48px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
            />
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700">
              Category
            </label>
            <div className="mt-1.5 grid grid-cols-3 gap-2">
              {CATEGORIES.map((cat) => (
                <button
                  key={cat.value}
                  type="button"
                  onClick={() => setCategory(cat.value)}
                  className={`min-h-[44px] rounded-xl border px-3 text-sm font-semibold transition ${
                    category === cat.value
                      ? "border-teal-700 bg-teal-700 text-white"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {cat.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700">
              Due Time
            </label>
            <div className="mt-1.5 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setQuickTime(30)}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                In 30m
              </button>
              <button
                type="button"
                onClick={() => setQuickTime(120)}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                In 2 hrs
              </button>
              <button
                type="button"
                onClick={() => setQuickTime("tonight8pm")}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
              >
                Tonight 8 PM
              </button>
            </div>
            <input
              type="datetime-local"
              required
              value={dueLocal}
              onChange={(e) => setDueLocal(e.target.value)}
              className="mt-2 min-h-[48px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700">
              Notes (optional)
            </label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Any instructions (e.g. give after food)"
              className="mt-1.5 w-full rounded-xl border border-slate-300 p-3 text-base text-slate-900 focus:border-teal-600 focus:outline-none"
            />
          </div>

          {error && (
            <p className="rounded-xl bg-rose-50 p-3 text-sm font-medium text-rose-700">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting || !title.trim()}
            className="flex min-h-[54px] w-full items-center justify-center gap-2 rounded-xl bg-teal-700 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-65"
          >
            {submitting ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin" />
                <span>Adding task...</span>
              </>
            ) : (
              <>
                <Plus className="h-5 w-5" />
                <span>Add to Today's Plan</span>
              </>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
