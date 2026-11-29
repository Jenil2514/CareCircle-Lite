import { useState, type FormEvent } from "react";
import {
  ArrowRight,
  Eye,
  EyeOff,
  HeartHandshake,
  Loader2,
  Lock,
  Sparkles,
  UserPlus,
} from "lucide-react";
import type { DemoUser, InviteValidation } from "../types/care";
import { AvatarInitials } from "./AvatarInitials";

type AuthMode = "login" | "register";

interface LoginOnboardingProps {
  demoUsers: DemoUser[];
  inviteInfo?: InviteValidation | null;
  onLogin: (name: string, password: string) => Promise<void>;
  onRegister: (name: string, password: string) => Promise<void>;
  onQuickLogin: (demoUser: DemoUser) => Promise<void>;
}

export function LoginOnboarding({
  demoUsers,
  inviteInfo,
  onLogin,
  onRegister,
  onQuickLogin,
}: LoginOnboardingProps) {
  const [mode, setMode] = useState<AuthMode>("login");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [quickLoadingId, setQuickLoadingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const isBusy = submitting || quickLoadingId !== null;

  const switchMode = (nextMode: AuthMode) => {
    setMode(nextMode);
    setError(null);
    setConfirmPassword("");
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !password || isBusy) return;

    if (mode === "register") {
      if (password.length < 6) {
        setError("Password must be at least 6 characters.");
        return;
      }
      if (password !== confirmPassword) {
        setError("Passwords do not match.");
        return;
      }
    }

    setSubmitting(true);
    setError(null);
    try {
      if (mode === "login") {
        await onLogin(name.trim(), password);
      } else {
        await onRegister(name.trim(), password);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : mode === "login"
            ? "Could not sign in."
            : "Could not create account."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleQuickClick = async (demoUser: DemoUser) => {
    if (isBusy) return;
    setQuickLoadingId(demoUser.id);
    setError(null);
    try {
      await onQuickLogin(demoUser);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sign in.");
    } finally {
      setQuickLoadingId(null);
    }
  };

  const isSubmitDisabled =
    isBusy ||
    !name.trim() ||
    !password ||
    (mode === "register" && !confirmPassword);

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
                Sign in or create an account below to join this family circle.
              </p>
            </div>
          </div>
        )}

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
          <div className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => switchMode("login")}
              className={`flex min-h-[40px] items-center justify-center gap-1.5 rounded-lg text-sm font-bold transition ${
                mode === "login"
                  ? "bg-white text-slate-900 shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Lock className="h-4 w-4 text-teal-600" />
              <span>Sign In</span>
            </button>
            <button
              type="button"
              onClick={() => switchMode("register")}
              className={`flex min-h-[40px] items-center justify-center gap-1.5 rounded-lg text-sm font-bold transition ${
                mode === "register"
                  ? "bg-white text-slate-900 shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <UserPlus className="h-4 w-4 text-teal-600" />
              <span>Create Account</span>
            </button>
          </div>

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label
                htmlFor="caregiver-name"
                className="block text-sm font-bold text-slate-700"
              >
                Your Name
              </label>
              <input
                id="caregiver-name"
                type="text"
                required
                autoComplete="username"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Anita Sharma"
                className="mt-1.5 min-h-[48px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
              />
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label
                  htmlFor="caregiver-password"
                  className="block text-sm font-bold text-slate-700"
                >
                  Password
                </label>
                {mode === "register" && (
                  <span className="text-xs font-medium text-slate-500">
                    Min. 6 characters
                  </span>
                )}
              </div>
              <div className="relative mt-1.5">
                <input
                  id="caregiver-password"
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={mode === "register" ? 6 : 1}
                  autoComplete={
                    mode === "login" ? "current-password" : "new-password"
                  }
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={
                    mode === "login"
                      ? "Enter your password"
                      : "Create a password"
                  }
                  className="min-h-[48px] w-full rounded-xl border border-slate-300 pl-4 pr-12 text-base text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute inset-y-0 right-0 flex w-11 items-center justify-center text-slate-500 hover:text-slate-700"
                >
                  {showPassword ? (
                    <EyeOff className="h-5 w-5" />
                  ) : (
                    <Eye className="h-5 w-5" />
                  )}
                </button>
              </div>
            </div>

            {mode === "register" && (
              <div>
                <label
                  htmlFor="caregiver-confirm-password"
                  className="block text-sm font-bold text-slate-700"
                >
                  Confirm Password
                </label>
                <input
                  id="caregiver-confirm-password"
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={6}
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Re-enter your password"
                  className="mt-1.5 min-h-[48px] w-full rounded-xl border border-slate-300 px-4 text-base text-slate-900 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
                />
              </div>
            )}

            {error && (
              <p
                role="alert"
                className="rounded-xl bg-rose-50 p-3 text-sm font-medium text-rose-700"
              >
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={isSubmitDisabled}
              className="flex min-h-[52px] w-full items-center justify-center gap-2 rounded-xl bg-teal-700 text-base font-bold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-65 active:scale-[0.98]"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-5 w-5 animate-spin" />
                  <span>
                    {mode === "login"
                      ? "Signing in..."
                      : "Creating account..."}
                  </span>
                </>
              ) : (
                <>
                  <span>
                    {mode === "login"
                      ? "Sign In to Care Circle"
                      : "Create Account & Enter"}
                  </span>
                  <ArrowRight className="h-5 w-5" />
                </>
              )}
            </button>
          </form>
        </div>

        {demoUsers.length > 0 && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                Quick Login (Demo Caregivers)
              </p>
              <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-[11px] font-semibold text-teal-700">
                pw: care1234
              </span>
            </div>
            <div className="mt-3 space-y-2">
              {demoUsers.map((demoUser) => {
                const isQuickLoading = quickLoadingId === demoUser.id;
                return (
                  <button
                    key={demoUser.id}
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleQuickClick(demoUser)}
                    className="flex min-h-[56px] w-full items-center justify-between rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2 text-left transition hover:border-teal-300 hover:bg-teal-50/50 disabled:cursor-not-allowed disabled:opacity-65 active:scale-[0.99]"
                  >
                    <div className="flex items-center gap-3">
                      <AvatarInitials
                        name={demoUser.name}
                        color={demoUser.avatar_color}
                        size="md"
                      />
                      <div>
                        <p className="text-base font-bold text-slate-900">
                          {demoUser.name}
                        </p>
                        <p className="text-xs font-medium text-slate-500">
                          {demoUser.role}
                        </p>
                      </div>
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
