import { useEffect, useState, type FormEvent } from "react";
import { ArrowRight, HeartHandshake, Sparkles, UserPlus } from "lucide-react";
import type { CareRecipient, FamilyMember, InviteValidation } from "../types/care";
import { AvatarInitials } from "./AvatarInitials";

interface LoginOnboardingProps {
  recipient: CareRecipient | null;
  existingMembers: FamilyMember[];
  inviteInfo?: InviteValidation | null;
  onLogin: (name: string, relation: string) => Promise<void>;
  onQuickSelect: (member: FamilyMember) => void;
}

const RELATION_PRESETS = [
  "Daughter",
  "Son",
  "Spouse",
  "Daughter-in-law",
  "Visiting Nurse",
  "Caregiver",
];

export function LoginOnboarding({
  recipient,
  existingMembers,
  inviteInfo,
  onLogin,
  onQuickSelect,
}: LoginOnboardingProps) {
  const [name, setName] = useState("");
  const [relation, setRelation] = useState(inviteInfo?.suggested_relation ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (inviteInfo?.suggested_relation) {
      setRelation(inviteInfo.suggested_relation);
    }
  }, [inviteInfo]);

  const targetRecipient = inviteInfo?.recipient ?? recipient;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !relation.trim()) return;

    setSubmitting(true);
    setError(null);
    try {
      await onLogin(name.trim(), relation.trim());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 py-8">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-teal-600 text-white shadow-md">
            <HeartHandshake className="h-7 w-7" />
          </div>
          <h1 className="mt-4 text-3xl font-extrabold text-slate-900">
            CareCircle Lite
          </h1>
          <p className="mt-1.5 text-base font-medium text-slate-600">
            {targetRecipient
              ? `Shared care plan for ${targetRecipient.relationship_label} (${targetRecipient.name})`
              : "Shared family care coordination"}
          </p>
        </div>

        {inviteInfo?.valid && (
          <div className="flex items-start gap-3 rounded-2xl border border-teal-200 bg-teal-50 p-4 text-teal-900 shadow-xs">
            <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-teal-600" />
            <div className="text-sm leading-snug">
              <p className="font-bold">
                {inviteInfo.created_by_name
                  ? `${inviteInfo.created_by_name} invited you to join CareCircle!`
                  : "You've been invited to join CareCircle!"}
              </p>
              <p className="mt-0.5 text-teal-800">
                Enter your name and relation below to get started.
              </p>
            </div>
          </div>
        )}

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
          <div className="flex items-center gap-2 text-slate-900">
            <UserPlus className="h-5 w-5 text-teal-600" />
            <h2 className="text-lg font-bold">Sign in or join family circle</h2>
          </div>

          <form onSubmit={handleSubmit} className="mt-4 space-y-4">
            <div>
              <label className="block text-sm font-bold text-slate-700">
                Your Name
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Anita Sharma"
                className="mt-1.5 min-h-[48px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
              />
            </div>

            <div>
              <label className="block text-sm font-bold text-slate-700">
                Relation to {recipient?.relationship_label ?? "Parent"}
              </label>
              <input
                type="text"
                required
                value={relation}
                onChange={(e) => setRelation(e.target.value)}
                placeholder="e.g. Daughter, Son, Visiting Nurse"
                className="mt-1.5 min-h-[48px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
              />

              <div className="mt-2.5 flex flex-wrap gap-1.5">
                {RELATION_PRESETS.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setRelation(preset)}
                    className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                      relation === preset
                        ? "border-teal-700 bg-teal-700 text-white"
                        : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    {preset}
                  </button>
                ))}
              </div>
            </div>

            {error && (
              <p className="rounded-xl bg-rose-50 p-3 text-sm font-medium text-rose-700">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={submitting || !name.trim() || !relation.trim()}
              className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-teal-700 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 disabled:opacity-50 active:scale-[0.98]"
            >
              <span>{submitting ? "Signing in..." : "Enter Care Circle"}</span>
              <ArrowRight className="h-5 w-5" />
            </button>
          </form>
        </div>

        {existingMembers.length > 0 && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Quick Sign In (Existing Members)
            </p>
            <div className="mt-3 space-y-2">
              {existingMembers.map((member) => (
                <button
                  key={member.id}
                  type="button"
                  onClick={() => onQuickSelect(member)}
                  className="flex min-h-[56px] w-full items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2 text-left transition hover:border-teal-300 hover:bg-teal-50/50 active:scale-[0.99]"
                >
                  <div className="flex items-center gap-3">
                    <AvatarInitials
                      name={member.name}
                      color={member.avatar_color}
                      size="md"
                    />
                    <div>
                      <p className="text-base font-bold text-slate-900">
                        {member.name}
                      </p>
                      <p className="text-xs font-semibold text-slate-500">
                        {member.relation || member.role}
                      </p>
                    </div>
                  </div>
                  <ArrowRight className="h-4 w-4 text-slate-400" />
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
