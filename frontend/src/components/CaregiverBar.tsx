import { HeartHandshake, History, UserCheck } from "lucide-react";
import type { CareRecipient, FamilyMember } from "../types/care";

interface CaregiverBarProps {
  recipient: CareRecipient | null;
  members: FamilyMember[];
  activeMemberId: number | null;
  onSelectMember: (id: number) => void;
  onOpenLogs: () => void;
}

export function CaregiverBar({
  recipient,
  members,
  activeMemberId,
  onSelectMember,
  onOpenLogs,
}: CaregiverBarProps) {
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto max-w-2xl px-4 py-3">
        <div className="flex items-center justify-between gap-3">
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
                  : "Loading care plan..."}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onOpenLogs}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-semibold text-slate-700 transition hover:bg-slate-100 active:scale-[0.98]"
          >
            <History className="h-4 w-4 text-teal-600" />
            <span>AI Logs</span>
          </button>
        </div>

        {members.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <UserCheck className="h-3.5 w-3.5" />
              Acting as:
            </span>
            {members.map((member) => {
              const isActive = member.id === activeMemberId;
              return (
                <button
                  key={member.id}
                  type="button"
                  onClick={() => onSelectMember(member.id)}
                  className={`inline-flex min-h-[40px] items-center gap-2 rounded-full px-3.5 py-1.5 text-sm font-semibold transition active:scale-[0.97] ${
                    isActive
                      ? "bg-slate-900 text-white shadow-sm"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: member.avatar_color }}
                  />
                  <span>{member.name}</span>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </header>
  );
}
