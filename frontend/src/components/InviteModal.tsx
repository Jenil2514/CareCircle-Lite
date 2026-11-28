import { useEffect, useState } from "react";
import { Check, Copy, Link2, MessageCircle, X } from "lucide-react";
import { createInviteLink } from "../api/client";
import type { CareRecipient, FamilyMember, InviteResponse } from "../types/care";

interface InviteModalProps {
  isOpen: boolean;
  activeMember: FamilyMember;
  circleId: number | null;
  selectedRecipient: CareRecipient | null;
  onClose: () => void;
}

const SUGGESTED_RELATIONS = [
  "",
  "Daughter",
  "Son",
  "Spouse",
  "Visiting Nurse",
  "Caregiver",
];

export function InviteModal({
  isOpen,
  activeMember,
  circleId,
  selectedRecipient,
  onClose,
}: InviteModalProps) {
  const [suggestedRelation, setSuggestedRelation] = useState("");
  const [invite, setInvite] = useState<InviteResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const generateLink = async (relationValue: string) => {
    setLoading(true);
    setError(null);
    setCopied(false);
    try {
      const result = await createInviteLink({
        circle_id: circleId,
        created_by_id: activeMember.id,
        recipient_id: selectedRecipient?.id ?? null,
        suggested_relation: relationValue || null,
      });
      setInvite(result);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not generate invite link."
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!isOpen) return;
    void generateLink(suggestedRelation);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, selectedRecipient?.id]);

  if (!isOpen) return null;

  const fullUrl = invite
    ? `${window.location.origin}${invite.invite_path}`
    : "";

  const handleCopy = async () => {
    if (!fullUrl) return;
    await navigator.clipboard.writeText(fullUrl);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2500);
  };

  const whatsappText = encodeURIComponent(
    selectedRecipient
      ? `Join ${selectedRecipient.relationship_label} (${selectedRecipient.name})'s CareCircle so we can coordinate medicines and tasks together: ${fullUrl}`
      : `Join our family CareCircle so we can coordinate care tasks together: ${fullUrl}`
  );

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
            <Link2 className="h-5 w-5 text-teal-700" />
            <h2 className="text-xl font-bold text-slate-900">
              Invite Family Member
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close invite modal"
            className="flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-2 text-sm text-slate-600">
          {selectedRecipient
            ? `Share this link to invite someone to ${selectedRecipient.relationship_label}'s care plan.`
            : "Share this link to invite a family member or nurse into your CareCircle."}
        </p>

        <div className="mt-4">
          <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
            Optional: Pre-fill Relation
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {SUGGESTED_RELATIONS.map((rel) => (
              <button
                key={rel || "any"}
                type="button"
                onClick={() => {
                  setSuggestedRelation(rel);
                  void generateLink(rel);
                }}
                className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                  suggestedRelation === rel
                    ? "border-teal-700 bg-teal-700 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                {rel || "Anyone"}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4">
          <label className="block text-xs font-bold uppercase tracking-wide text-slate-500">
            Shareable Invite Link (valid 7 days)
          </label>
          <div className="mt-1.5 flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2.5">
            <input
              type="text"
              readOnly
              value={loading ? "Generating link..." : fullUrl}
              className="w-full bg-transparent text-sm font-medium text-slate-800 focus:outline-none"
            />
          </div>
        </div>

        {error && (
          <p className="mt-3 rounded-xl bg-rose-50 p-3 text-sm font-medium text-rose-700">
            {error}
          </p>
        )}

        <div className="mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
          <button
            type="button"
            disabled={loading || !fullUrl}
            onClick={() => void handleCopy()}
            className="flex min-h-[48px] items-center justify-center gap-2 rounded-xl bg-slate-900 px-4 text-sm font-bold text-white transition hover:bg-slate-800 disabled:opacity-50"
          >
            {copied ? (
              <>
                <Check className="h-4 w-4 text-emerald-400" />
                <span>Copied!</span>
              </>
            ) : (
              <>
                <Copy className="h-4 w-4" />
                <span>Copy Link</span>
              </>
            )}
          </button>

          <a
            href={fullUrl ? `https://wa.me/?text=${whatsappText}` : "#"}
            target="_blank"
            rel="noopener noreferrer"
            className="flex min-h-[48px] items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 text-sm font-bold text-white transition hover:bg-emerald-700"
          >
            <MessageCircle className="h-4 w-4" />
            <span>Share on WhatsApp</span>
          </a>
        </div>
      </div>
    </div>
  );
}
