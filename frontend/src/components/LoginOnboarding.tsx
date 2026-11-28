import { useState, type FormEvent } from "react";
import { ArrowRight, HeartHandshake, Loader2, Sparkles, UserPlus } from "lucide-react";
import type { FamilyMember, InviteValidation } from "../types/care";
import { AvatarInitials } from "./AvatarInitials";

interface LoginOnboardingProps {
  existingMembers: FamilyMember[];
  inviteInfo?: InviteValidation | null;
  onLogin: (name: string) => Promise<void>;
  onQuickSelect: (member: FamilyMember) => Promise<void>;
}

export function LoginOnboarding({
  existingMembers,
  inviteInfo,
  onLogin,
  onQuickSelect,
}: LoginOnboardingProps) {
  const [name, setName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [quickLoadingId, setQuickLoadingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isBusy = submitting || quickLoadingId !== null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim() || isBusy) return;

    setSubmitting(true);
    setError(null);
    try {
      await onLogin(name.trim());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleQuickClick = async (member: FamilyMember) => {
    if (isBusy) return;
    setQuickLoadingId(member.id);
    setError(null);
    try {
      await onQuickSelect(member);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sign in.");
    } finally {
      setQuickLoadingId(null);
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
            Shared family care coordination
          </p>
        </div>

        {inviteInfo?.valid && (
          <div className="flex items-start gap-3 rounded-2xl border border-teal-200 bg-teal-50 p-4 text-teal-900 shadow-xs">
            <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-teal-600" />
            <div className="text-sm leading-snug">
              <p className="font-bold">
                {inviteInfo.created_by_name
                  ? `${inviteInfo.created_by_name} invited you to join ${
                      inviteInfo.circle_name ?? "CareCircle"
                    }!`
                  : `You've been invited to join ${
                      inviteInfo.circle_name ?? "CareCircle"
                    }!`}
              </p>
              <p className="mt-0.5 text-teal-800">
                Enter your name below to join this family circle.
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

            {error && (
              <p className="rounded-xl bg-rose-50 p-3 text-sm font-medium text-rose-700">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={isBusy || !name.trim()}
              className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-teal-700 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-65 active:scale-[0.98]"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" />
                  <span>Signing in...</span>
                </>
              ) : (
                <>
                  <span>Enter Care Circle</span>
                  <ArrowRight className="h-5 w-5" />
                </>
              )}
            </button>
          </form>
        </div>

        {existingMembers.length > 0 && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Quick Sign In (Existing Members)
            </p>
            <div className="mt-3 space-y-2">
              {existingMembers.map((member) => {
                const isQuickLoading = quickLoadingId === member.id;
                return (
                  <button
                    key={member.id}
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleQuickClick(member)}
                    className="flex min-h-[56px] w-full items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2 text-left transition hover:border-teal-300 hover:bg-teal-50/50 disabled:cursor-not-allowed disabled:opacity-65 active:scale-[0.99]"
                  >
                    <div className="flex items-center gap-3">
                      <AvatarInitials
                        name={member.name}
                        color={member.avatar_color}
                        size="md"
                      />
                      <p className="text-base font-bold text-slate-900">
                        {member.name}
                      </p>
                    </div>
                    {isQuickLoading ? (
                      <Loader2 className="h-4 w-4 animate-spin text-teal-700" />
                    ) : (
                      <ArrowRight className="h-4 w-4 text-slate-400" />
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
