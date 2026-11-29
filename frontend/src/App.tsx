import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  CalendarClock,
  CheckCircle2,
  Loader2,
  Plus,
  RefreshCw,
  UserPlus,
} from "lucide-react";
import {
  acceptInviteLink,
  clearAuthToken,
  completeTask,
  createRecipient,
  createTask,
  deleteTask,
  demoQuickLogin,
  fetchCurrentMember,
  fetchDemoUsers,
  fetchMemberRelations,
  fetchRecipientsOverview,
  fetchTodayTasks,
  getAuthToken,
  loginMember,
  registerMember,
  saveMemberRelation,
  setUnauthorizedHandler,
  uncompleteTask,
  validateInviteLink,
} from "./api/client";
import { AILogsDrawer } from "./components/AILogsDrawer";
import { ActivityProgressCard } from "./components/ActivityProgressCard";
import { AddProfileModal } from "./components/AddProfileModal";
import { AddTaskModal } from "./components/AddTaskModal";
import { AskAssistantBox } from "./components/AskAssistantBox";
import { CareProgressCard } from "./components/CareProgressCard";
import { CaregiverBar } from "./components/CaregiverBar";
import { InviteModal } from "./components/InviteModal";
import { LoginOnboarding } from "./components/LoginOnboarding";
import { ProfileRelationModal } from "./components/ProfileRelationModal";
import { TaskCard, type TaskBusyAction } from "./components/TaskCard";
import type {
  CareRecipient,
  CreateRecipientPayload,
  CreateTaskPayload,
  DemoUser,
  FamilyMember,
  InviteValidation,
  RecipientOverview,
  TodayTasksResponse,
} from "./types/care";

const STORAGE_CIRCLE_KEY = "carecircle_active_circle_id";

export default function App() {
  const [overviews, setOverviews] = useState<RecipientOverview[]>([]);
  const [selectedRecipientId, setSelectedRecipientId] = useState<number | null>(
    null
  );
  const [todayData, setTodayData] = useState<TodayTasksResponse | null>(null);
  const [activeMember, setActiveMember] = useState<FamilyMember | null>(null);
  const [demoUsers, setDemoUsers] = useState<DemoUser[]>([]);
  const [activeCircleId, setActiveCircleId] = useState<number | null>(() => {
    const saved = localStorage.getItem(STORAGE_CIRCLE_KEY);
    return saved ? Number(saved) : null;
  });
  const [busyTask, setBusyTask] = useState<{
    id: number;
    action: Exclude<TaskBusyAction, null>;
  } | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isLoadingProfiles, setIsLoadingProfiles] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [isAddTaskOpen, setIsAddTaskOpen] = useState(false);
  const [isAddProfileOpen, setIsAddProfileOpen] = useState(false);
  const [isLogsOpen, setIsLogsOpen] = useState(false);
  const [isInviteOpen, setIsInviteOpen] = useState(false);
  const [inviteInfo, setInviteInfo] = useState<InviteValidation | null>(null);
  const [relationsMap, setRelationsMap] = useState<Record<number, string>>({});
  const [pendingRelationRecipient, setPendingRelationRecipient] =
    useState<CareRecipient | null>(null);
  const [pendingRelationDefault, setPendingRelationDefault] = useState("");
  const [activityRefresh, setActivityRefresh] = useState(0);
  const loadSeqRef = useRef(0);

  const showToast = useCallback((message: string) => {
    setToast(message);
    window.setTimeout(() => {
      setToast((current) => (current === message ? null : current));
    }, 3500);
  }, []);

  const loadData = useCallback(
    async (
      overrideCircleId?: number | null,
      overrideMember?: FamilyMember | null
    ) => {
      const seq = ++loadSeqRef.current;
      try {
        setError(null);
        setIsRefreshing(true);
        setIsLoadingProfiles(true);

        let currentMember =
          overrideMember !== undefined ? overrideMember : activeMember;

        if (!currentMember) {
          const token = getAuthToken();
          if (!token) {
            setOverviews([]);
            setTodayData(null);
            return;
          }
          try {
            currentMember = await fetchCurrentMember();
            if (seq !== loadSeqRef.current) return;
            setActiveMember(currentMember);
          } catch {
            clearAuthToken();
            localStorage.removeItem(STORAGE_CIRCLE_KEY);
            setActiveMember(null);
            setActiveCircleId(null);
            setOverviews([]);
            setTodayData(null);
            return;
          }
        }

        let resolvedCircleId =
          overrideCircleId !== undefined ? overrideCircleId : activeCircleId;

        const memberCircles = currentMember.circles ?? [];
        if (
          resolvedCircleId === null ||
          (memberCircles.length > 0 &&
            !memberCircles.some((c) => c.id === resolvedCircleId))
        ) {
          resolvedCircleId =
            currentMember.circle_id ?? memberCircles[0]?.id ?? null;
          if (resolvedCircleId !== null) {
            localStorage.setItem(STORAGE_CIRCLE_KEY, String(resolvedCircleId));
          }
          setActiveCircleId(resolvedCircleId);
        }

        if (resolvedCircleId !== null) {
          const overviewList = await fetchRecipientsOverview(resolvedCircleId);
          if (seq !== loadSeqRef.current) return;
          setOverviews(overviewList);
        } else {
          setOverviews([]);
        }

        if (selectedRecipientId !== null) {
          const today = await fetchTodayTasks(selectedRecipientId);
          if (seq !== loadSeqRef.current) return;
          setTodayData(today);
        } else {
          setTodayData(null);
        }
        setActivityRefresh((n) => n + 1);
      } catch (err) {
        if (seq !== loadSeqRef.current) return;
        setError(
          err instanceof Error ? err.message : "Could not load care profiles."
        );
      } finally {
        if (seq === loadSeqRef.current) {
          setIsRefreshing(false);
          setIsLoadingProfiles(false);
          setLoading(false);
        }
      }
    },
    [selectedRecipientId, activeMember, activeCircleId]
  );

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const loadMemberRelations = useCallback(async (memberId: number) => {
    try {
      const list = await fetchMemberRelations(memberId);
      const next: Record<number, string> = {};
      for (const item of list) {
        next[item.recipient_id] = item.relation;
      }
      setRelationsMap(next);
      return next;
    } catch {
      return {};
    }
  }, []);

  useEffect(() => {
    if (activeMember !== null) {
      void loadMemberRelations(activeMember.id);
    } else {
      setRelationsMap({});
      fetchDemoUsers()
        .then(setDemoUsers)
        .catch(() => {
          // Demo quick-login list is optional
        });
    }
  }, [activeMember, loadMemberRelations]);

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("invite");
    if (!token) return;
    validateInviteLink(token)
      .then((info) => {
        if (info.valid) {
          setInviteInfo(info);
        } else {
          showToast("Invite link is invalid or expired.");
        }
      })
      .catch(() => {
        showToast("Could not validate invite link.");
      });
  }, [showToast]);

  const selectedOverview =
    overviews.find((o) => o.recipient.id === selectedRecipientId) ?? null;

  const clearInviteFromUrl = useCallback(() => {
    const url = new URL(window.location.href);
    if (url.searchParams.has("invite")) {
      url.searchParams.delete("invite");
      window.history.replaceState({}, "", url.pathname + url.search);
    }
    setInviteInfo(null);
  }, []);

  const openProfileWithRelationCheck = useCallback(
    (
      recipient: CareRecipient,
      currentRelations: Record<number, string>,
      suggested = ""
    ) => {
      if (currentRelations[recipient.id]) {
        setSelectedRecipientId(recipient.id);
      } else {
        setPendingRelationDefault(suggested);
        setPendingRelationRecipient(recipient);
      }
    },
    []
  );

  useEffect(() => {
    if (!inviteInfo?.valid || !activeMember) return;
    const invitedTarget = inviteInfo.recipient ?? null;
    const invitedRelation = inviteInfo.suggested_relation ?? "";
    const token = inviteInfo.token;
    clearInviteFromUrl();
    acceptInviteLink(token, activeMember.id)
      .then(async (accepted) => {
        localStorage.setItem(STORAGE_CIRCLE_KEY, String(accepted.circle.id));
        setActiveCircleId(accepted.circle.id);
        setSelectedRecipientId(null);
        const [, loadedRelations] = await Promise.all([
          loadData(accepted.circle.id),
          loadMemberRelations(activeMember.id),
        ]);
        showToast(`Joined ${accepted.circle.name}!`);
        if (invitedTarget) {
          openProfileWithRelationCheck(
            invitedTarget,
            loadedRelations,
            invitedRelation
          );
        }
      })
      .catch(() => {
        showToast("Could not accept invite link.");
      });
  }, [
    inviteInfo,
    activeMember,
    clearInviteFromUrl,
    loadData,
    loadMemberRelations,
    openProfileWithRelationCheck,
    showToast,
  ]);

  const completeAuthSession = async (
    member: FamilyMember,
    inviteToken: string | null,
    invitedTarget: CareRecipient | null,
    invitedRelation: string
  ) => {
    const nextCircleId = member.circle_id ?? member.circles?.[0]?.id ?? null;

    setIsLoadingProfiles(true);
    setOverviews([]);
    if (nextCircleId !== null) {
      localStorage.setItem(STORAGE_CIRCLE_KEY, String(nextCircleId));
    }
    setActiveMember(member);
    setActiveCircleId(nextCircleId);
    setSelectedRecipientId(null);
    clearInviteFromUrl();

    const [, loadedRelations] = await Promise.all([
      loadData(nextCircleId, member),
      loadMemberRelations(member.id),
    ]);
    showToast(
      inviteToken && member.circles?.length
        ? `Joined ${
            member.circles.find((c) => c.id === nextCircleId)?.name ??
            "CareCircle"
          } as ${member.name}`
        : `Signed in as ${member.name}`
    );
    if (invitedTarget) {
      openProfileWithRelationCheck(
        invitedTarget,
        loadedRelations,
        invitedRelation
      );
    }
  };

  const handleLogin = async (name: string, password: string) => {
    const invitedTarget = inviteInfo?.recipient ?? null;
    const invitedRelation = inviteInfo?.suggested_relation ?? "";
    const inviteToken = inviteInfo?.valid ? inviteInfo.token : null;
    const authRes = await loginMember({
      name,
      password,
      invite_token: inviteToken,
    });
    await completeAuthSession(
      authRes.member,
      inviteToken,
      invitedTarget,
      invitedRelation
    );
  };

  const handleRegister = async (name: string, password: string) => {
    const invitedTarget = inviteInfo?.recipient ?? null;
    const invitedRelation = inviteInfo?.suggested_relation ?? "";
    const inviteToken = inviteInfo?.valid ? inviteInfo.token : null;
    const authRes = await registerMember({
      name,
      password,
      invite_token: inviteToken,
    });
    await completeAuthSession(
      authRes.member,
      inviteToken,
      invitedTarget,
      invitedRelation
    );
  };

  const handleQuickLogin = async (demoUser: DemoUser) => {
    const invitedTarget = inviteInfo?.recipient ?? null;
    const invitedRelation = inviteInfo?.suggested_relation ?? "";
    const inviteToken = inviteInfo?.valid ? inviteInfo.token : null;
    const authRes = await demoQuickLogin(demoUser.id, inviteToken);
    await completeAuthSession(
      authRes.member,
      inviteToken,
      invitedTarget,
      invitedRelation
    );
  };

  const handleSelectCircle = async (circleId: number) => {
    setIsLoadingProfiles(true);
    setOverviews([]);
    localStorage.setItem(STORAGE_CIRCLE_KEY, String(circleId));
    setActiveCircleId(circleId);
    setSelectedRecipientId(null);
    await loadData(circleId);
  };

  const handleSaveProfileRelation = async (
    recipientId: number,
    relation: string
  ) => {
    if (!activeMember) return;
    await saveMemberRelation(activeMember.id, recipientId, relation);
    setRelationsMap((prev) => ({ ...prev, [recipientId]: relation }));
    setPendingRelationRecipient(null);
    setPendingRelationDefault("");
    setSelectedRecipientId(recipientId);
    showToast(`Saved relation: ${relation}`);
  };

  const handleLogout = useCallback(() => {
    clearAuthToken();
    localStorage.removeItem(STORAGE_CIRCLE_KEY);
    setActiveMember(null);
    setActiveCircleId(null);
    setSelectedRecipientId(null);
    setOverviews([]);
    setTodayData(null);
    setRelationsMap({});
    setPendingRelationRecipient(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      handleLogout();
      showToast("Session expired. Please sign in again.");
    });
    return () => setUnauthorizedHandler(null);
  }, [handleLogout, showToast]);

  const handleMarkDone = async (taskId: number) => {
    if (!activeMember) return;
    setBusyTask({ id: taskId, action: "done" });
    try {
      const result = await completeTask(taskId, activeMember.id);
      await loadData();
      showToast(result.message);
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Could not mark task done."
      );
    } finally {
      setBusyTask(null);
    }
  };

  const handleUndo = async (taskId: number) => {
    setBusyTask({ id: taskId, action: "undo" });
    try {
      await uncompleteTask(taskId);
      await loadData();
      showToast("Moved back to pending.");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not undo task.");
    } finally {
      setBusyTask(null);
    }
  };

  const handleDeleteTask = async (taskId: number) => {
    setBusyTask({ id: taskId, action: "delete" });
    try {
      await deleteTask(taskId);
      await loadData();
      showToast("Task removed.");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Could not remove task.");
    } finally {
      setBusyTask(null);
    }
  };

  const handleCreateTask = async (payload: CreateTaskPayload) => {
    await createTask(payload);
    showToast("Task added to today's plan.");
    await loadData();
  };

  const handleCreateProfile = async (payload: CreateRecipientPayload) => {
    const created = await createRecipient({
      ...payload,
      circle_id: activeCircleId,
    });
    showToast(`Added ${created.relationship_label} (${created.name})`);
    await loadData(activeCircleId);
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6 text-base font-medium text-slate-600">
        Loading CareCircle Lite...
      </div>
    );
  }

  if (!activeMember) {
    return (
      <LoginOnboarding
        demoUsers={demoUsers}
        inviteInfo={inviteInfo}
        onLogin={handleLogin}
        onRegister={handleRegister}
        onQuickLogin={handleQuickLogin}
      />
    );
  }

  const memberCircles = activeMember.circles ?? [];
  const activeCircle =
    memberCircles.find((c) => c.id === activeCircleId) ??
    memberCircles[0] ??
    null;

  const activeRecipient =
    todayData?.recipient ?? selectedOverview?.recipient ?? null;

  return (
    <div className="min-h-screen bg-slate-50 pb-24">
      <CaregiverBar
        recipient={selectedRecipientId ? activeRecipient : null}
        activeMember={activeMember}
        activeCircle={activeCircle}
        circles={memberCircles}
        onSelectCircle={handleSelectCircle}
        activeRelation={
          selectedRecipientId ? relationsMap[selectedRecipientId] ?? null : null
        }
        onLogout={handleLogout}
        onOpenLogs={() => setIsLogsOpen(true)}
        onOpenInvite={() => setIsInviteOpen(true)}
      />

      <main className="mx-auto max-w-6xl px-4 pt-6">
        {toast && (
          <div
            role="status"
            className="fixed bottom-6 left-1/2 z-40 -translate-x-1/2 rounded-full bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white shadow-lg"
          >
            {toast}
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-start">
          {/* LEFT COLUMN: EITHER HOME PROFILES LIST OR SELECTED PERSON'S TODAY PAGE */}
          <div className="space-y-6 lg:col-span-7">
            {error && (
              <div className="rounded-2xl border border-rose-200 bg-rose-50 p-5 text-base font-medium text-rose-800">
                {error}
              </div>
            )}

            {selectedRecipientId === null ? (
              /* HOME / PROFILES SELECTION VIEW */
              <>
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-2xl font-extrabold text-slate-900">
                      Care Profiles
                    </h2>
                    <p className="text-sm font-medium text-slate-600">
                      Select a family member to manage today's care plan
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => setIsAddProfileOpen(true)}
                    className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-slate-900 px-4 text-sm font-bold text-white shadow-sm transition hover:bg-slate-800 active:scale-[0.98]"
                  >
                    <UserPlus className="h-4 w-4" />
                    <span>Add Profile</span>
                  </button>
                </div>

                {isLoadingProfiles && overviews.length === 0 ? (
                  <div className="flex items-center justify-center gap-2.5 rounded-2xl border border-slate-200 bg-white p-10 text-base font-semibold text-slate-600">
                    <Loader2 className="h-5 w-5 animate-spin text-teal-700" />
                    <span>Loading your care profiles...</span>
                  </div>
                ) : overviews.length === 0 ? (
                  <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
                    <p className="text-base font-bold text-slate-800">
                      Your care circle has no profiles yet
                    </p>
                    <p className="mt-1 text-sm text-slate-500">
                      Add a parent or loved one to start tracking tasks, or open an invite link from a family member to join their circle.
                    </p>
                    <button
                      type="button"
                      onClick={() => setIsAddProfileOpen(true)}
                      className="mt-4 inline-flex min-h-[46px] items-center gap-2 rounded-xl bg-teal-700 px-5 text-sm font-bold text-white shadow-sm hover:bg-teal-800"
                    >
                      <UserPlus className="h-4 w-4" />
                      <span>Add First Profile</span>
                    </button>
                  </div>
                ) : (
                  <div className="space-y-4">
                    {overviews.map((item) => (
                      <CareProgressCard
                        key={item.recipient.id}
                        recipient={item.recipient}
                        counts={item.counts}
                        adherencePercent={item.adherence_percent}
                        lastCompletedTask={item.last_completed_task}
                        nextPendingTask={item.next_pending_task}
                        onSelect={() =>
                          openProfileWithRelationCheck(
                            item.recipient,
                            relationsMap
                          )
                        }
                      />
                    ))}
                  </div>
                )}
              </>
            ) : (
              /* SELECTED PROFILE TODAY PAGE */
              <>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <button
                    type="button"
                    onClick={() => setSelectedRecipientId(null)}
                    className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 text-sm font-bold text-slate-800 shadow-2xs transition hover:bg-slate-100 active:scale-[0.98]"
                  >
                    <ArrowLeft className="h-4 w-4" />
                    <span>All Profiles</span>
                  </button>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={isRefreshing}
                      onClick={() => void loadData()}
                      aria-label="Refresh tasks"
                      className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 hover:bg-slate-100 disabled:opacity-60"
                    >
                      <RefreshCw
                        className={`h-5 w-5 ${isRefreshing ? "animate-spin text-teal-700" : ""}`}
                      />
                    </button>
                    <button
                      type="button"
                      onClick={() => setIsAddTaskOpen(true)}
                      className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-slate-900 px-4 text-base font-bold text-white shadow-sm transition hover:bg-slate-800 active:scale-[0.98]"
                    >
                      <Plus className="h-5 w-5" />
                      <span>Add Task</span>
                    </button>
                  </div>
                </div>

                {(!todayData || todayData.recipient?.id !== selectedRecipientId) && (
                  <div className="flex items-center justify-center gap-2.5 rounded-2xl border border-slate-200 bg-white p-8 text-base font-semibold text-slate-600">
                    <Loader2 className="h-5 w-5 animate-spin text-teal-700" />
                    <span>Loading care plan...</span>
                  </div>
                )}

                {activeRecipient && todayData && todayData.recipient?.id === selectedRecipientId && (
                  <CareProgressCard
                    recipient={activeRecipient}
                    counts={todayData.counts}
                    adherencePercent={todayData.adherence_percent}
                    lastCompletedTask={todayData.done[0] ?? null}
                    nextPendingTask={
                      todayData.overdue[0] ?? todayData.due[0] ?? null
                    }
                  />
                )}

                {todayData && todayData.recipient?.id === selectedRecipientId && (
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
                              busyAction={
                                busyTask?.id === task.id ? busyTask.action : null
                              }
                              onMarkDone={handleMarkDone}
                              onUndo={handleUndo}
                              onDelete={handleDeleteTask}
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
                              busyAction={
                                busyTask?.id === task.id ? busyTask.action : null
                              }
                              onMarkDone={handleMarkDone}
                              onUndo={handleUndo}
                              onDelete={handleDeleteTask}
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
                              busyAction={
                                busyTask?.id === task.id ? busyTask.action : null
                              }
                              onMarkDone={handleMarkDone}
                              onUndo={handleUndo}
                              onDelete={handleDeleteTask}
                            />
                          ))}
                        </div>
                      )}
                    </section>
                  </>
                )}
              </>
            )}
          </div>

          {/* RIGHT COLUMN: ASK ABOUT TODAY AI ASSISTANT + WEEKLY/MONTHLY ACTIVITY */}
          <aside className="order-first space-y-5 lg:order-none lg:col-span-5 lg:sticky lg:top-24">
            <AskAssistantBox
              circleId={activeCircle?.id ?? activeCircleId}
              recipientId={selectedRecipientId ?? undefined}
              recipientLabel={
                selectedRecipientId && activeRecipient
                  ? activeRecipient.relationship_label
                  : undefined
              }
            />
            {selectedRecipientId !== null && (
              <ActivityProgressCard
                recipientId={selectedRecipientId}
                recipientLabel={activeRecipient?.relationship_label}
                refreshTrigger={activityRefresh}
              />
            )}
          </aside>
        </div>
      </main>

      {selectedRecipientId !== null && (
        <AddTaskModal
          isOpen={isAddTaskOpen}
          recipientId={selectedRecipientId}
          onClose={() => setIsAddTaskOpen(false)}
          onCreate={handleCreateTask}
        />
      )}

      <AddProfileModal
        isOpen={isAddProfileOpen}
        onClose={() => setIsAddProfileOpen(false)}
        onCreate={handleCreateProfile}
      />

      <AILogsDrawer
        isOpen={isLogsOpen}
        circleId={activeCircle?.id ?? activeCircleId}
        recipientId={selectedRecipientId ?? undefined}
        recipientLabel={
          selectedRecipientId && activeRecipient
            ? activeRecipient.relationship_label
            : undefined
        }
        onClose={() => setIsLogsOpen(false)}
      />

      <InviteModal
        isOpen={isInviteOpen}
        activeMember={activeMember}
        circleId={activeCircle?.id ?? activeCircleId}
        selectedRecipient={selectedRecipientId ? activeRecipient : null}
        onClose={() => setIsInviteOpen(false)}
      />

      <ProfileRelationModal
        recipient={pendingRelationRecipient}
        defaultRelation={pendingRelationDefault}
        onClose={() => {
          setPendingRelationRecipient(null);
          setPendingRelationDefault("");
        }}
        onSave={handleSaveProfileRelation}
      />
    </div>
  );
}
