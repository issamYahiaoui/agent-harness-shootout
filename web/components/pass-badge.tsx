import { Badge } from "@/components/ui/badge";

export function PassBadge({ passed }: { passed: boolean | null }) {
  if (passed === null) return <Badge variant="outline">not scored</Badge>;
  return passed ? (
    <Badge variant="success" data-testid="pass-badge">
      passed
    </Badge>
  ) : (
    <Badge variant="destructive" data-testid="pass-badge">
      failed
    </Badge>
  );
}
