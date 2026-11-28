import { useState, type FormEvent } from "react";
import { Mic, MicOff, Send, Sparkles } from "lucide-react";
import { streamAskToday } from "../api/client";
import { useSpeechRecognition } from "../hooks/useSpeechRecognition";
import type { StreamDoneMeta } from "../types/care";

interface AskAssistantBoxProps {
  recipientId?: number;
}

const QUICK_PROMPTS = [
  "What's still pending today?",
  "Were medicines given today?",
  "Give me a summary of today",
];

export function AskAssistantBox({ recipientId }: AskAssistantBoxProps) {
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

  return (
    <section className="rounded-2xl border border-teal-200 bg-gradient-to-br from-teal-50/90 to-white p-4 shadow-sm sm:p-5">
      <div className="flex items-center gap-2 text-teal-900">
        <Sparkles className="h-5 w-5 text-teal-600" />
        <h2 className="text-lg font-bold">Ask about today</h2>
      </div>

      <form onSubmit={handleSubmit} className="mt-3 flex gap-2">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="e.g. Did anyone give the 9 am BP tablet?"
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
        {QUICK_PROMPTS.map((prompt) => (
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
          <p className="text-base leading-relaxed text-slate-800">
            {answer}
            {isStreaming && (
              <span className="ml-1 inline-block h-4 w-2 animate-pulse rounded-xs bg-teal-600 align-middle" />
            )}
          </p>
          {meta && !isStreaming && (
            <div className="mt-2 flex items-center gap-3 text-xs font-medium text-slate-500">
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
