import { useState, type FormEvent } from "react";
import { Loader2, UserPlus, X } from "lucide-react";
import type { CreateRecipientPayload } from "../types/care";

interface AddProfileModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreate: (payload: CreateRecipientPayload) => Promise<void>;
}

const RELATION_CHIPS = ["Mum", "Dad", "Grandma", "Grandpa", "Uncle", "Aunt"];

export function AddProfileModal({
  isOpen,
  onClose,
  onCreate,
}: AddProfileModalProps) {
  const [name, setName] = useState("");
  const [relationshipLabel, setRelationshipLabel] = useState("Grandma");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !relationshipLabel.trim()) return;

    setSubmitting(true);
    setError(null);
    try {
      await onCreate({
        name: name.trim(),
        relationship_label: relationshipLabel.trim(),
        notes: notes.trim() || null,
      });
      setName("");
      setNotes("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add profile");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 backdrop-blur-xs sm:items-center sm:p-4"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-t-3xl bg-white p-5 shadow-xl sm:rounded-2xl sm:p-6"
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <UserPlus className="h-5 w-5 text-teal-700" />
            <h2 className="text-xl font-bold text-slate-900">
              Add Care Profile
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-sm font-bold text-slate-700">
              Full Name
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Margaret Sharma"
              className="mt-1.5 min-h-[48px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700">
              Relationship Label
            </label>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {RELATION_CHIPS.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  onClick={() => setRelationshipLabel(chip)}
                  className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                    relationshipLabel === chip
                      ? "border-teal-700 bg-teal-700 text-white"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {chip}
                </button>
              ))}
            </div>
            <input
              type="text"
              required
              value={relationshipLabel}
              onChange={(e) => setRelationshipLabel(e.target.value)}
              className="mt-2 min-h-[46px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700">
              Care Notes (optional)
            </label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Allergies, medication preferences, etc."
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
            disabled={submitting || !name.trim() || !relationshipLabel.trim()}
            className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-teal-700 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-65"
          >
            {submitting ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin" />
                <span>Creating profile...</span>
              </>
            ) : (
              <span>Create Profile</span>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
