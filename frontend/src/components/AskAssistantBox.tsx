import { useState, type FormEvent, type ReactNode } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Mic,
  MicOff,
  Send,
  Sparkles,
} from "lucide-react";
import { streamAskToday } from "../api/client";
import { useSpeechRecognition } from "../hooks/useSpeechRecognition";
import type { StreamDoneMeta } from "../types/care";

function renderInlineBold(text: string): ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-bold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function FormattedAssistantAnswer({
  answer,
  isStreaming,
}: {
  answer: string;
  isStreaming: boolean;
}) {
  const lines = answer.split("\n");

  return (
    <div className="space-y-1.5 text-sm leading-relaxed text-slate-800 sm:text-base">
      {lines.map((rawLine, idx) => {
        const line = rawLine.trim();
        if (!line) {
          return <div key={idx} className="h-1.5" />;
        }

        if (line.startsWith("✅ ")) {
          return (
            <div
              key={idx}
              className="flex items-start gap-2 rounded-lg bg-emerald-50/80 px-2.5 py-1.5 text-emerald-950"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
              <span className="flex-1">{renderInlineBold(line.slice(2).trim())}</span>
            </div>
          );
        }

        if (line.startsWith("⚠️ ") || line.startsWith("⚠ ")) {
          const content = line.replace(/^⚠️?\s*/, "");
          return (
            <div
              key={idx}
              className="flex items-start gap-2 rounded-lg bg-rose-50/80 px-2.5 py-1.5 text-rose-950"
            >
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
              <span className="flex-1">{renderInlineBold(content)}</span>
            </div>
          );
        }

        if (line.startsWith("🕒 ")) {
          return (
            <div
              key={idx}
              className="flex items-start gap-2 rounded-lg bg-sky-50/80 px-2.5 py-1.5 text-slate-900"
            >
              <Clock className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
              <span className="flex-1">{renderInlineBold(line.slice(2).trim())}</span>
            </div>
          );
        }

        if (/^[•\-*]\s+/.test(line)) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-600" />
              <span className="flex-1">
                {renderInlineBold(line.replace(/^[•\-*]\s+/, ""))}
              </span>
            </div>
          );
        }

        if (line.startsWith("**")) {
          return (
            <p key={idx} className="pt-1 text-sm font-bold text-slate-900 sm:text-base">
              {renderInlineBold(line)}
            </p>
          );
        }

        return <p key={idx}>{renderInlineBold(line)}</p>;
      })}
      {isStreaming && (
        <span className="inline-block h-4 w-2 animate-pulse rounded-xs bg-teal-600 align-middle" />
      )}
    </div>
  );
}

interface AskAssistantBoxProps {
  circleId?: number | null;
  recipientId?: number;
  recipientLabel?: string;
}

const HOME_PROMPTS = [
  "What's still pending today?",
  "Give me a summary of today",
  "Any overdue tasks right now?",
];

const PROFILE_PROMPTS = [
  "What's still pending today?",
  "Were medicines given today?",
  "Give me a summary of today",
];

export function AskAssistantBox({
  circleId,
  recipientId,
  recipientLabel,
}: AskAssistantBoxProps) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [meta, setMeta] = useState<StreamDoneMeta | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runQuery = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed || isStreaming) return;

    setQuestion(trimmed);
    setAnswer("");
    setMeta(null);
    setError(null);
    setIsStreaming(true);

    try {
      await streamAskToday(
        trimmed,
        recipientId,
        circleId,
        (token) => {
          setAnswer((prev) => prev + token);
        },
        (doneMeta) => {
          setMeta(doneMeta);
        }
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not reach care assistant."
      );
    } finally {
      setIsStreaming(false);
    }
  };

  const { isSupported, isListening, toggleListening } = useSpeechRecognition(
    (transcript) => {
      setQuestion(transcript);
      void runQuery(transcript);
    }
  );

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void runQuery(question);
  };

  const prompts = recipientId ? PROFILE_PROMPTS : HOME_PROMPTS;

  return (
    <section className="rounded-2xl border border-teal-200 bg-gradient-to-br from-teal-50/90 to-white p-4 shadow-sm sm:p-5">
      <div className="flex items-center justify-between gap-2 text-teal-900">
        <div className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-teal-600" />
          <h2 className="text-lg font-bold">
            {recipientLabel
              ? `Ask about ${recipientLabel} today`
              : "Ask about today"}
          </h2>
        </div>
        <span className="rounded-full bg-teal-100 px-2.5 py-0.5 text-xs font-semibold text-teal-800">
          {recipientId ? "Tasks & Logs" : "Profiles Context"}
        </span>
      </div>

      <form onSubmit={handleSubmit} className="mt-3 flex gap-2">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={
            recipientLabel
              ? `e.g. Did anyone give ${recipientLabel}'s medicine?`
              : "e.g. How is Mum today? Or did Grandpa take Aspirin?"
          }
          className="min-h-[50px] flex-1 rounded-xl border border-slate-300 bg-white px-4 text-base text-slate-900 placeholder:text-slate-400 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
        />

        {isSupported && (
          <button
            type="button"
            onClick={toggleListening}
            aria-label={isListening ? "Stop voice input" : "Start voice input"}
            className={`flex min-h-[50px] min-w-[50px] items-center justify-center rounded-xl border transition active:scale-95 ${
              isListening
                ? "animate-pulse border-rose-500 bg-rose-500 text-white"
                : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
            }`}
          >
            {isListening ? (
              <MicOff className="h-5 w-5" />
            ) : (
              <Mic className="h-5 w-5" />
            )}
          </button>
        )}

        <button
          type="submit"
          disabled={isStreaming || !question.trim()}
          className="flex min-h-[50px] items-center gap-2 rounded-xl bg-teal-700 px-4 text-base font-semibold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-50 active:scale-[0.98]"
        >
          <Send className="h-4 w-4" />
          <span className="hidden sm:inline">Ask</span>
        </button>
      </form>

      <div className="mt-3 flex flex-wrap gap-2">
        {prompts.map((prompt) => (
          <button
            key={prompt}
            type="button"
            disabled={isStreaming}
            onClick={() => void runQuery(prompt)}
            className="min-h-[36px] rounded-full border border-teal-200 bg-white px-3 py-1 text-sm font-medium text-teal-800 transition hover:bg-teal-50 disabled:opacity-50"
          >
            {prompt}
          </button>
        ))}
      </div>

      {error && (
        <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-medium text-rose-800">
          {error}
        </div>
      )}

      {(answer || isStreaming) && (
        <div className="mt-4 rounded-xl border border-teal-100 bg-white p-4 shadow-xs">
          <FormattedAssistantAnswer answer={answer} isStreaming={isStreaming} />
          {meta && !isStreaming && (
            <div className="mt-3 flex items-center gap-3 border-t border-slate-100 pt-2 text-xs font-medium text-slate-500">
              <span>Responded in {meta.latency_ms} ms</span>
              <span>•</span>
              <span>Logged (#{meta.log_id})</span>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
