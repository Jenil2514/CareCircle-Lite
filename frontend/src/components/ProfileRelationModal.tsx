import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, Loader2, Users, X } from "lucide-react";
import type { CareRecipient } from "../types/care";

interface ProfileRelationModalProps {
  recipient: CareRecipient | null;
  defaultRelation?: string;
  onClose: () => void;
  onSave: (recipientId: number, relation: string) => Promise<void>;
}

const RELATION_PRESETS = [
  "Daughter",
  "Son",
  "Granddaughter",
  "Grandson",
  "Spouse",
  "Daughter-in-law",
  "Visiting Nurse",
  "Caregiver",
];

export function ProfileRelationModal({
  recipient,
  defaultRelation = "",
  onClose,
  onSave,
}: ProfileRelationModalProps) {
  const [relation, setRelation] = useState(defaultRelation);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setRelation(defaultRelation);
    setError(null);
  }, [recipient?.id, defaultRelation]);

  if (!recipient) return null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!relation.trim()) return;

    setSubmitting(true);
    setError(null);
    try {
      await onSave(recipient.id, relation.trim());
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not save your relation."
      );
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
            <Users className="h-5 w-5 text-teal-700" />
            <h2 className="text-xl font-bold text-slate-900">
              How are you related to {recipient.relationship_label}?
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-1.5 text-sm text-slate-600">
          For{" "}
          <span className="font-semibold text-slate-800">
            {recipient.name}
          </span>{" "}
          — we only ask this once per profile.
        </p>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="flex flex-wrap gap-1.5">
            {RELATION_PRESETS.map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => setRelation(preset)}
                className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
                  relation === preset
                    ? "border-teal-700 bg-teal-700 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                {preset}
              </button>
            ))}
          </div>

          <div>
            <label className="block text-sm font-bold text-slate-700">
              Your Relation
            </label>
            <input
              type="text"
              required
              value={relation}
              onChange={(e) => setRelation(e.target.value)}
              placeholder="e.g. Daughter, Grandson, Visiting Nurse"
              className="mt-1.5 min-h-[48px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
            />
          </div>

          {error && (
            <p className="rounded-xl bg-rose-50 p-3 text-sm font-medium text-rose-700">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting || !relation.trim()}
            className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-teal-700 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-65"
          >
            {submitting ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin" />
                <span>Saving relation...</span>
              </>
            ) : (
              <>
                <span>Continue to {recipient.relationship_label}'s Plan</span>
                <ArrowRight className="h-5 w-5" />
              </>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
