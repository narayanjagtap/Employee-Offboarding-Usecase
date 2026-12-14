import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { entraApi } from "../api/client";
import {
  EmptyState,
  ExceptionPanel,
  LoadingSkeleton,
  OperationResultBanner,
} from "../components/FeedbackPanels";
import { StatusBadge, toneForOperationStatus } from "../components/StatusBadge";
import type {
  ExceptionRecordItem,
  OperationResponseEnvelope,
  UiOperationItem,
} from "../types/entra";

export function OperationsPage() {
  const [ops, setOps] = useState<UiOperationItem[]>([]);
  const [exceptions, setExceptions] = useState<ExceptionRecordItem[]>([]);
  const [polledResult, setPolledResult] = useState<OperationResponseEnvelope | null>(null);
  const [pollingId, setPollingId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [oRes, eRes] = await Promise.all([
        entraApi.listOperations(),
        entraApi.listExceptions(),
      ]);
      setOps(oRes.items);
      setExceptions(eRes.items);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handlePoll(opId: string) {
    setPollingId(opId);
    try {
      const res = await entraApi.getOperationStatus(opId);
      setPolledResult(res);
      await load();
    } finally {
      setPollingId(null);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Async Operations & Exception Records
          </h1>
          <p className="text-sm text-slate-600">
            Canonical SupportFlo §11.2 execution ledger and durable `DEC-02` exceptions
          </p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh Ledger
        </button>
      </div>

      {polledResult && (
        <OperationResultBanner result={polledResult} onDismiss={() => setPolledResult(null)} />
      )}

      {exceptions.length > 0 && (
        <section className="space-y-2">
          <h2 className="text-sm font-semibold text-slate-900">
            Open Exception Records (`DEC-02`)
          </h2>
          {exceptions.map((ex) => (
            <ExceptionPanel
              key={ex.exception_id}
              exceptionRecordId={ex.exception_id}
              messageCode={ex.exception_code}
              detail={`${ex.user_display_name || ex.account_id}: ${ex.detail}`}
            />
          ))}
        </section>
      )}

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : ops.length === 0 ? (
        <EmptyState
          title="No canonical operations executed in this scenario yet"
          description="Containment mutations appear here with operation IDs, delayed propagation windows, and verification status."
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">Operation ID</th>
                <th className="px-4 py-3">Operation</th>
                <th className="px-4 py-3">Case / Task</th>
                <th className="px-4 py-3">Status / Outcome</th>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3 text-right">Poll</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ops.map((op) => (
                <tr key={op.operation_id}>
                  <td className="px-4 py-3 font-mono text-slate-800">{op.operation_id}</td>
                  <td className="px-4 py-3 font-medium text-slate-900">{op.operation_type}</td>
                  <td className="px-4 py-3 font-mono text-slate-600">
                    <div>{op.case_id}</div>
                    <div>{op.task_id}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-1.5">
                      <StatusBadge tone={toneForOperationStatus(op.status)}>{op.status}</StatusBadge>
                      <span className="text-slate-500">outcome={op.outcome}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono">{op.message_code}</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      disabled={pollingId === op.operation_id}
                      onClick={() => void handlePoll(op.operation_id)}
                      className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      <RefreshCw
                        className={`h-3 w-3 ${pollingId === op.operation_id ? "animate-spin" : ""}`}
                      />
                      Poll
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
