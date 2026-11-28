import { HeartHandshake, History, Link2, LogOut } from "lucide-react";
import type { CareCircle, CareRecipient, FamilyMember } from "../types/care";
import { AvatarInitials } from "./AvatarInitials";

interface CaregiverBarProps {
  recipient: CareRecipient | null;
  activeMember: FamilyMember;
  activeCircle: CareCircle | null;
  circles: CareCircle[];
  onSelectCircle: (circleId: number) => void;
  activeRelation?: string | null;
  onLogout: () => void;
  onOpenLogs: () => void;
  onOpenInvite: () => void;
}

export function CaregiverBar({
  recipient,
  activeMember,
  activeCircle,
  circles,
  onSelectCircle,
  activeRelation,
  onLogout,
  onOpenLogs,
  onOpenInvite,
}: CaregiverBarProps) {
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-600 text-white shadow-sm">
            <HeartHandshake className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold leading-tight text-slate-900">
              CareCircle Lite
            </h1>
            <p className="text-sm font-medium text-slate-600">
              {recipient
                ? `${recipient.relationship_label} · ${recipient.name}`
                : activeCircle?.name ?? "Select a family profile"}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {circles.length > 1 && (
            <select
              aria-label="Switch Care Circle"
              value={activeCircle?.id ?? ""}
              onChange={(e) => onSelectCircle(Number(e.target.value))}
              className="min-h-[42px] rounded-xl border border-slate-200 bg-white px-3 text-sm font-semibold text-slate-700 focus:border-teal-600 focus:outline-none"
            >
              {circles.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          )}
          <div className="flex items-center gap-2.5 rounded-full border border-slate-200 bg-slate-50 py-1 pl-1.5 pr-3">
            <AvatarInitials
              name={activeMember.name}
              color={activeMember.avatar_color}
              size="sm"
            />
            <div className="leading-tight">
              <p className="text-sm font-bold text-slate-900">
                {activeMember.name}
              </p>
              <p className="text-xs font-medium text-slate-500">
                {activeRelation || (recipient ? "Caregiver" : "Signed in")}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onOpenInvite}
            title="Create invite link"
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2 text-sm font-semibold text-teal-800 transition hover:bg-teal-100 active:scale-[0.98]"
          >
            <Link2 className="h-4 w-4 text-teal-700" />
            <span className="hidden sm:inline">Invite</span>
          </button>

          <button
            type="button"
            onClick={onOpenLogs}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 active:scale-[0.98]"
          >
            <History className="h-4 w-4 text-teal-600" />
            <span className="hidden sm:inline">AI Logs</span>
          </button>

          <button
            type="button"
            onClick={onLogout}
            title="Switch user / Sign out"
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 active:scale-[0.98]"
          >
            <LogOut className="h-4 w-4 text-slate-600" />
            <span className="hidden sm:inline">Switch</span>
          </button>
        </div>
      </div>
    </header>
  );
}
