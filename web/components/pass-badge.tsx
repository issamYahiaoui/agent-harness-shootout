/** Pass or fail as a shape and a word: filled circle for passed, diamond for failed. */
export function PassBadge({ passed }: { passed: boolean | null }) {
  if (passed === null) return <span className="state warn">not scored</span>;
  return (
    <span className={passed ? "state ok" : "state fail"} data-testid="pass-badge">
      {passed ? "passed" : "failed"}
    </span>
  );
}
