import { AlertTriangle, CheckCircle2, Info, RefreshCw, ShieldAlert, XCircle } from "lucide-react";
import type { OperationResponseEnvelope } from "../types/entra";
import { StatusBadge, toneForOperationStatus } from "./StatusBadge";

export function CapabilityUnavailablePanel({
  capabilityName,
  detail,
}: {
  capabilityName: string;
  detail?: string;
}) {
  return (
    <div
      data-testid="capability-unavailable-panel"
      role="status"
      className="rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-950"
    >
      <div className="flex items-start gap-3">
        <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
        <div className="space-y-1 text-sm">
          <div className="font-semibold">
            Capability Unavailable (`DEC-03`): <span className="font-mono">{capabilityName}</span>
          </div>
          <p className="text-amber-900">
            {detail ||
              "This tenant capability profile flag is currently disabled in the simulator configuration. Per DEC-03 / DEC-06, telemetry or PIM features cannot be inspected while disabled."}
          </p>
        </div>
      </div>
    </div>
  );
}

export function ExceptionPanel({
  exceptionRecordId,
  messageCode,
  detail,
}: {
  exceptionRecordId?: string | null;
  messageCode?: string;
  detail: string;
}) {
  return (
    <div
      data-testid="dec02-exception-panel"
      role="alert"
      className="rounded-lg border border-rose-300 bg-rose-50 p-4 text-rose-950"
    >
      <div className="flex items-start gap-3">
        <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-700" />
        <div className="space-y-1 text-sm">
          <div className="flex flex-wrap items-center gap-2 font-semibold">
            <span>Documented Exception Recorded (DEC-02)</span>
            {messageCode && <StatusBadge tone="red">{messageCode}</StatusBadge>}
            {exceptionRecordId && (
              <span className="rounded bg-rose-100 px-2 py-0.5 font-mono text-xs text-rose-900">
                {exceptionRecordId}
              </span>
            )}
          </div>
          <p>{detail}</p>
          <p className="text-xs text-rose-800">
            Microsoft documentation prohibits deleting the default Azure MFA authentication method outright. Safe containment operations remain intact, and the account MFA cleanup state is recorded as partial/exception rather than complete.
          </p>
        </div>
      </div>
    </div>
  );
}

export function OperationResultBanner({
  result,
  onPoll,
  polling,
  onDismiss,
}: {
  result: OperationResponseEnvelope;
  onPoll?: (operationId: string) => void;
  polling?: boolean;
  onDismiss?: () => void;
}) {
  const isSuccess = result.status === "COMPLETED" || result.status === "ALREADY_IN_DESIRED_STATE";
  const isAccepted = result.status === "ACCEPTED";

  return (
    <div
      data-testid="operation-result-banner"
      className={`rounded-lg border p-4 text-sm shadow-sm ${
        isSuccess
          ? "border-emerald-300 bg-emerald-50 text-emerald-950"
          : isAccepted
            ? "border-amber-300 bg-amber-50 text-amber-950"
            : "border-rose-300 bg-rose-50 text-rose-950"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          {isSuccess ? (
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" />
          ) : isAccepted ? (
            <Info className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
          ) : (
            <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-700" />
          )}
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge tone={toneForOperationStatus(result.status)} testId="op-result-status">
                {result.status}
              </StatusBadge>
              <span className="font-mono text-xs font-semibold">{result.message_code}</span>
              <span className="text-xs opacity-80">outcome={result.outcome}</span>
              {result.error_provenance && (
                <span className="rounded bg-white/70 px-1.5 py-0.5 font-mono text-xs">
                  {result.error_provenance}
                </span>
              )}
            </div>
            {result.detail && <p>{result.detail}</p>}
            <div className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-xs opacity-80">
              <span>op: {result.operation_id}</span>
              <span>exec: {result.execution_id}</span>
              {result.exception_record_id && <span>exception: {result.exception_record_id}</span>}
            </div>
            {result.limitations && result.limitations.length > 0 && (
              <ul className="mt-1 list-disc pl-5 text-xs opacity-90">
                {result.limitations.map((lim, i) => (
                  <li key={i}>{lim}</li>
                ))}
              </ul>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {isAccepted && onPoll && (
            <button
              type="button"
              onClick={() => onPoll(result.operation_id)}
              disabled={polling}
              className="inline-flex items-center gap-1.5 rounded border border-amber-400 bg-white px-2.5 py-1 text-xs font-medium text-amber-900 hover:bg-amber-100 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${polling ? "animate-spin" : ""}`} />
              Poll Operation
            </button>
          )}
          {onDismiss && (
            <button
              type="button"
              onClick={onDismiss}
              className="rounded px-2 py-1 text-xs font-medium underline hover:opacity-80"
            >
              Dismiss
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 bg-white p-8 text-center">
      <div className="text-sm font-semibold text-slate-800">{title}</div>
      <p className="mt-1 text-xs text-slate-500">{description}</p>
    </div>
  );
}

export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-2 rounded-lg border border-slate-200 bg-white p-4">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-6 animate-pulse rounded bg-slate-100" />
      ))}
    </div>
  );
}
