export const REFRESH_EVERY_MS = 10_000;

export const dashboardKey = (group: string) => [
  "instructor",
  "groups",
  group,
  "dashboard",
];

export const studentDetailKey = (group: string, githubId: number) => [
  "instructor",
  "groups",
  group,
  "students",
  githubId,
];

export const debriefViewKey = (group: string) => [
  "instructor",
  "groups",
  group,
  "debrief",
];
