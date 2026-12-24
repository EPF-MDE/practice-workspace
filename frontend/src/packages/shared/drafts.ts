export type DraftScope = { studentId: number; competency: string };

function key(scope: DraftScope, ...rest: string[]) {
  return [
    "practice-workspace",
    scope.studentId,
    scope.competency,
    ...rest,
  ].join(":");
}

function read<T>(name: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(name);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

function write(name: string, value: unknown) {
  localStorage.setItem(name, JSON.stringify(value));
}

export const drafts = {
  get: (scope: DraftScope, step: string) =>
    read<Record<string, string>>(key(scope, "draft", step), {}),
  set: (scope: DraftScope, step: string, fields: Record<string, string>) =>
    write(key(scope, "draft", step), fields),
  getQuestion: (scope: DraftScope, step: string) =>
    read<string>(key(scope, "question", step), ""),
  setQuestion: (scope: DraftScope, step: string, text: string) =>
    write(key(scope, "question", step), text),
  getDrawing: (scope: DraftScope, step: string) =>
    read<Record<string, unknown> | null>(key(scope, "drawing", step), null),
  setDrawing: (scope: DraftScope, step: string, snapshot: unknown) => {
    try {
      write(key(scope, "drawing", step), snapshot);
      return true;
    } catch {
      return false;
    }
  },
};

export type LevelDraft = { level: string; link: string };

export const closingDrafts = {
  getTicks: (scope: DraftScope, step: string) =>
    read<string[] | null>(key(scope, "ticks", step), null),
  setTicks: (scope: DraftScope, step: string, missed: string[]) =>
    write(key(scope, "ticks", step), missed),
  clearTicks: (scope: DraftScope, step: string) =>
    localStorage.removeItem(key(scope, "ticks", step)),
  getLevels: (scope: DraftScope) =>
    read<Record<string, LevelDraft>>(key(scope, "levels"), {}),
  setLevels: (scope: DraftScope, levels: Record<string, LevelDraft>) =>
    write(key(scope, "levels"), levels),
  getPlan: (scope: DraftScope) => read<string | null>(key(scope, "plan"), null),
  setPlan: (scope: DraftScope, text: string | null) =>
    text === null
      ? localStorage.removeItem(key(scope, "plan"))
      : write(key(scope, "plan"), text),
  getExample: (scope: DraftScope) =>
    read<string | null>(key(scope, "example"), null),
  setExample: (scope: DraftScope, text: string) =>
    write(key(scope, "example"), text),
};

export type EvidenceDraft = { url: string; what_to_read: string };

type FormerEvidenceDraft = { url: string; note: string };

function evidenceDraft(
  stored: EvidenceDraft | FormerEvidenceDraft | null
): EvidenceDraft | null {
  if (stored === null || "what_to_read" in stored) return stored;
  return { url: stored.url, what_to_read: stored.note };
}

export const evidenceDrafts = {
  get: (scope: DraftScope) =>
    evidenceDraft(
      read<EvidenceDraft | FormerEvidenceDraft | null>(
        key(scope, "evidence"),
        null
      )
    ),
  set: (scope: DraftScope, draft: EvidenceDraft | null) =>
    draft === null
      ? localStorage.removeItem(key(scope, "evidence"))
      : write(key(scope, "evidence"), draft),
};

export const readSteps = {
  get: (scope: DraftScope) => read<string[]>(key(scope, "read"), []),
  add: (scope: DraftScope, step: string) =>
    write(key(scope, "read"), [...new Set([...readSteps.get(scope), step])]),
};

const LONGEST_BREAK = 2 * 60 * 60_000;

function writeIfRoom(name: string, value: unknown) {
  try {
    write(name, value);
  } catch {
    return;
  }
}

export const startedAt = {
  get: (scope: DraftScope, now: number) => {
    const started = read<number | null>(key(scope, "started"), null);
    if (started === null) return now;
    const lastOpen = read<number>(key(scope, "last-open"), started);
    return now - lastOpen > LONGEST_BREAK ? now : started;
  },
  set: (scope: DraftScope, at: number) =>
    writeIfRoom(key(scope, "started"), at),
  stillOpen: (scope: DraftScope, now: number) =>
    writeIfRoom(key(scope, "last-open"), now),
};

const lastPathKey = (studentId: number) =>
  ["practice-workspace", studentId, "last-path"].join(":");

export const lastPath = {
  get: (studentId: number) => read<string | null>(lastPathKey(studentId), null),
  set: ({ studentId, competency }: DraftScope) =>
    writeIfRoom(lastPathKey(studentId), competency),
};

export type EvalDraft = { text: string; link: string };

const evalDraftKey = (studentId: number, question: string) =>
  ["practice-workspace", studentId, "eval", question].join(":");

export const evalDrafts = {
  get: (studentId: number, question: string) =>
    read<EvalDraft | null>(evalDraftKey(studentId, question), null),
  set: (studentId: number, question: string, draft: EvalDraft) =>
    writeIfRoom(evalDraftKey(studentId, question), draft),
  forget: (studentId: number, question: string) =>
    localStorage.removeItem(evalDraftKey(studentId, question)),
};

export type CanDoDraft = { number: number | null; i_can: string };

const canDoDraftKey = (studentId: number) =>
  ["practice-workspace", studentId, "eval-can-do"].join(":");

export const canDoDrafts = {
  get: (studentId: number) =>
    read<CanDoDraft>(canDoDraftKey(studentId), { number: null, i_can: "" }),
  set: (studentId: number, draft: CanDoDraft) =>
    writeIfRoom(canDoDraftKey(studentId), draft),
  forget: (studentId: number) =>
    localStorage.removeItem(canDoDraftKey(studentId)),
};
