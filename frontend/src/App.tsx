import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Plus,
  RefreshCw,
} from "lucide-react";
import {
  completeTask,
  createTask,
  fetchMembers,
  fetchTodayTasks,
  uncompleteTask,
} from "./api/client";
import { AILogsDrawer } from "./components/AILogsDrawer";
import { AddTaskModal } from "./components/AddTaskModal";
import { AskAssistantBox } from "./components/AskAssistantBox";
import { CaregiverBar } from "./components/CaregiverBar";
import { TaskCard } from "./components/TaskCard";
import type {
  CreateTaskPayload,
  FamilyMember,
  TodayTasksResponse,
} from "./types/care";

const STORAGE_MEMBER_KEY = "carecircle_active_member_id";

export default function App() {
  const [todayData, setTodayData] = useState<TodayTasksResponse | null>(null);
  const [members, setMembers] = useState<FamilyMember[]>([]);
  const [activeMemberId, setActiveMemberId] = useState<number | null>(() => {
    const saved = localStorage.getItem(STORAGE_MEMBER_KEY);
    return saved ? Number(saved) : null;
  });
  const [busyTaskId, setBusyTaskId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [isLogsOpen, setIsLogsOpen] = useState(false);

  const showToast = useCallback((message: string) => {
    setToast(message);
    window.setTimeout(() => {
      setToast((current) => (current === message ? null : current));
    }, 3500);
  }, []);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [today, memberList] = await Promise.all([
        fetchTodayTasks(),
        fetchMembers(),
      ]);
      setTodayData(today);
      setMembers(memberList);

      if (memberList.length > 0) {
        setActiveMemberId((prev) => {
          if (prev && memberList.some((m) => m.id === prev)) {
            return prev;
          }
          const firstId = memberList[0].id;
          localStorage.setItem(STORAGE_MEMBER_KEY, String(firstId));
          return firstId;
        });
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load today's care plan."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSelectMember = (id: number) => {
    setActiveMemberId(id);
    localStorage.setItem(STORAGE_MEMBER_KEY, String(id));
  };

  const handleMarkDone = async (taskId: number) => {
    if (!activeMemberId) return;
    setBusyTaskId(taskId);
    try {
      const result = await completeTask(taskId, activeMemberId);
      showToast(result.message);
      await loadData();
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Could not mark task done."
      );
    } finally {
      setBusyTaskId(null);
    }
  };

  const handleUndo = async (taskId: number) => {
    setBusyTaskId(taskId);
    try {
      await uncompleteTask(taskId);
      showToast("Moved back to pending.");
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not undo task.");
    } finally {
      setBusyTaskId(null);
    }
  };

  const handleCreateTask = async (payload: CreateTaskPayload) => {
    await createTask(payload);
    showToast("Task added to today's plan.");
    await loadData();
  };

  const recipientId = todayData?.recipient?.id ?? 1;

  return (
    <div className="min-h-screen bg-slate-50 pb-24">
      <CaregiverBar
        recipient={todayData?.recipient ?? null}
        members={members}
        activeMemberId={activeMemberId}
        onSelectMember={handleSelectMember}
        onOpenLogs={() => setIsLogsOpen(true)}
      />

      <main className="mx-auto max-w-2xl space-y-6 px-4 pt-5">
        {toast && (
          <div
            role="status"
            className="fixed bottom-20 left-1/2 z-40 -translate-x-1/2 rounded-full bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-lg"
          >
            {toast}
          </div>
        )}

        <AskAssistantBox recipientId={todayData?.recipient?.id} />

        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-2xl font-extrabold text-slate-900">Today</h2>
            <p className="text-sm font-medium text-slate-600">
              {new Date().toLocaleDateString([], {
                weekday: "long",
                month: "short",
                day: "numeric",
              })}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void loadData()}
              aria-label="Refresh tasks"
              className="flex min-h-[46px] min-w-[46px] items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 hover:bg-slate-100"
            >
              <RefreshCw className="h-5 w-5" />
            </button>
            <button
              type="button"
              onClick={() => setIsAddOpen(true)}
              className="inline-flex min-h-[46px] items-center gap-2 rounded-xl bg-slate-900 px-4 text-base font-bold text-white shadow-sm transition hover:bg-slate-800 active:scale-[0.98]"
            >
              <Plus className="h-5 w-5" />
              <span>Add Task</span>
            </button>
          </div>
        </div>

        {todayData && (
          <div className="grid grid-cols-3 gap-2.5">
            <div className="rounded-2xl border border-rose-200 bg-rose-50 p-3 text-center">
              <p className="text-2xl font-extrabold text-rose-700">
                {todayData.counts.overdue}
              </p>
              <p className="text-xs font-bold uppercase tracking-wide text-rose-800">
                Overdue
              </p>
            </div>
            <div className="rounded-2xl border border-sky-200 bg-sky-50 p-3 text-center">
              <p className="text-2xl font-extrabold text-sky-700">
                {todayData.counts.due}
              </p>
              <p className="text-xs font-bold uppercase tracking-wide text-sky-800">
                Due Today
              </p>
            </div>
            <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-3 text-center">
              <p className="text-2xl font-extrabold text-emerald-700">
                {todayData.counts.done}
              </p>
              <p className="text-xs font-bold uppercase tracking-wide text-emerald-800">
                Done
              </p>
            </div>
          </div>
        )}

        {loading && (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-base font-medium text-slate-500">
            Loading today's care tasks...
          </div>
        )}

        {error && (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 p-5 text-base font-medium text-rose-800">
            {error}
          </div>
        )}

        {!loading && todayData && (
          <>
            {/* OVERDUE SECTION */}
            <section className="space-y-3">
              <div className="flex items-center gap-2">
                <AlertTriangle className="h-5 w-5 text-rose-600" />
                <h3 className="text-lg font-extrabold text-rose-800">
                  Overdue ({todayData.overdue.length})
                </h3>
              </div>
              {todayData.overdue.length === 0 ? (
                <p className="rounded-2xl border border-dashed border-slate-200 bg-white p-4 text-sm font-medium text-slate-500">
                  Nothing is overdue right now.
                </p>
              ) : (
                <div className="space-y-3">
                  {todayData.overdue.map((task) => (
                    <TaskCard
                      key={task.id}
                      task={task}
                      variant="overdue"
                      isBusy={busyTaskId === task.id}
                      onMarkDone={handleMarkDone}
                      onUndo={handleUndo}
                    />
                  ))}
                </div>
              )}
            </section>

            {/* DUE TODAY SECTION */}
            <section className="space-y-3">
              <div className="flex items-center gap-2">
                <CalendarClock className="h-5 w-5 text-sky-700" />
                <h3 className="text-lg font-extrabold text-slate-900">
                  Due Today ({todayData.due.length})
                </h3>
              </div>
              {todayData.due.length === 0 ? (
                <p className="rounded-2xl border border-dashed border-slate-200 bg-white p-4 text-sm font-medium text-slate-500">
                  No more pending tasks left for today.
                </p>
              ) : (
                <div className="space-y-3">
                  {todayData.due.map((task) => (
                    <TaskCard
                      key={task.id}
                      task={task}
                      variant="due"
                      isBusy={busyTaskId === task.id}
                      onMarkDone={handleMarkDone}
                      onUndo={handleUndo}
                    />
                  ))}
                </div>
              )}
            </section>

            {/* DONE TODAY SECTION */}
            <section className="space-y-3">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                <h3 className="text-lg font-extrabold text-emerald-900">
                  Done Today ({todayData.done.length})
                </h3>
              </div>
              {todayData.done.length === 0 ? (
                <p className="rounded-2xl border border-dashed border-slate-200 bg-white p-4 text-sm font-medium text-slate-500">
                  No tasks completed yet today.
                </p>
              ) : (
                <div className="space-y-3">
                  {todayData.done.map((task) => (
                    <TaskCard
                      key={task.id}
                      task={task}
                      variant="done"
                      isBusy={busyTaskId === task.id}
                      onMarkDone={handleMarkDone}
                      onUndo={handleUndo}
                    />
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </main>

      <AddTaskModal
        isOpen={isAddOpen}
        recipientId={recipientId}
        onClose={() => setIsAddOpen(false)}
        onCreate={handleCreateTask}
      />

      <AILogsDrawer
        isOpen={isLogsOpen}
        onClose={() => setIsLogsOpen(false)}
      />
    </div>
  );
}
