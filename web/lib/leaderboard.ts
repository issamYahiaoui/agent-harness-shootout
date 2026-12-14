/** The two views of the leaderboard page, chosen by the `by` search parameter. */
export const LEADERBOARD_VIEWS = [
  { by: "harness", label: "By harness" },
  { by: "task", label: "By task" },
] as const;

export type LeaderboardView = (typeof LEADERBOARD_VIEWS)[number]["by"];

/** `?by=task` shows the per-task table; anything else falls back to the per-harness one. */
export function leaderboardView(by: string | string[] | undefined): LeaderboardView {
  const value = Array.isArray(by) ? by[0] : by;
  return value === "task" ? "task" : "harness";
}
