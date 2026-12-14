interface BadgeProps {
  tone: "blue" | "green" | "amber" | "red" | "slate" | "indigo" | "purple";
  children: React.ReactNode;
  testId?: string;
}

const TONE_MAP: Record<BadgeProps["tone"], string> = {
  blue: "bg-sky-50 text-sky-800 border-sky-200",
  green: "bg-emerald-50 text-emerald-800 border-emerald-200",
  amber: "bg-amber-50 text-amber-900 border-amber-300",
  red: "bg-rose-50 text-rose-800 border-rose-200",
  slate: "bg-slate-100 text-slate-700 border-slate-200",
  indigo: "bg-indigo-50 text-indigo-800 border-indigo-200",
  purple: "bg-purple-50 text-purple-800 border-purple-200",
};

export function StatusBadge({ tone, children, testId }: BadgeProps) {
  return (
    <span
      data-testid={testId}
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium whitespace-nowrap ${TONE_MAP[tone]}`}
    >
      {children}
    </span>
  );
}

export function toneForOperationStatus(status: string): BadgeProps["tone"] {
  switch (status) {
    case "COMPLETED":
    case "ALREADY_IN_DESIRED_STATE":
      return "green";
    case "ACCEPTED":
      return "amber";
    case "CONFLICT":
    case "POLICY_BLOCKED":
    case "PERMISSION_DENIED":
    case "NOT_FOUND":
      return "red";
    case "RETRYABLE_ERROR":
    case "UNKNOWN_OUTCOME":
      return "purple";
    default:
      return "slate";
  }
}
