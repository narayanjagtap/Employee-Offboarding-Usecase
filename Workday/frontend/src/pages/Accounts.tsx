import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, fmtInstant } from "../api";
import { useAuth } from "../auth";
import { Badge, Button, Confirm, ErrorBox, Field, inputCls, Page, Table } from "../components/ui";

export default function Accounts() {
  const { hasRole } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["accounts"], queryFn: () => api("/workday-accounts?limit=200") });
  const [act, setAct] = useState<null | { kind: "disable" | "enable" | "expire"; acc: any }>(null);
  const [expires, setExpires] = useState("");
  const m = useMutation({
    mutationFn: () => act!.kind === "expire"
      ? api(`/workday-accounts/${act!.acc.wid}/expiration`, { method: "PUT", body: { account_expires_at: expires ? new Date(expires).toISOString() : null } })
      : api(`/workday-accounts/${act!.acc.wid}/${act!.kind}`, { method: "POST" }),
    onSuccess: () => { setAct(null); qc.invalidateQueries(); },
  });
  const admin = hasRole("SECURITY_ADMIN");
  return (
    <Page title="Workday accounts" subtitle="Workday sign-in accounts only. Microsoft Entra ID / Active Directory are separate systems and are not changed here.">
      <ErrorBox error={q.error} />
      <Table testId="accounts-table" rows={q.data?.data} rowKey={(r) => r.wid} cols={[
        { key: "user_name", label: "User name" }, { key: "worker_name", label: "Worker", render: (r) => `${r.worker_name} (${r.worker_id})` },
        { key: "state", label: "State", render: (r) => <Badge value={r.state} /> },
        { key: "account_expires_at", label: "Expires", hideSm: true, render: (r) => fmtInstant(r.account_expires_at) },
        { key: "last_changed_by_event_id", label: "Changed by event", hideSm: true, render: (r) => r.last_changed_by_event_id ?? "—" },
        ...(admin ? [{ key: "a", label: "Actions", render: (r: any) => (
          <div className="flex flex-wrap gap-1">
            {r.account_disabled ? <Button variant="secondary" onClick={() => setAct({ kind: "enable", acc: r })}>Enable</Button>
              : <Button variant="danger" onClick={() => setAct({ kind: "disable", acc: r })}>Disable</Button>}
            <Button variant="secondary" onClick={() => setAct({ kind: "expire", acc: r })}>Expiration</Button>
          </div>) }] : []),
      ]} />
      {act && (
        <Confirm title={`${act.kind === "expire" ? "Set expiration" : act.kind === "disable" ? "Disable" : "Enable"} ${act.acc.user_name}`}
          body="This changes the simulated Workday account only and is audited." confirmLabel="Apply" danger={act.kind === "disable"}
          onCancel={() => setAct(null)} onConfirm={() => m.mutate()}>
          {act.kind === "expire" && <Field label="Expires at (your local time; empty clears)"><input type="datetime-local" className={inputCls} value={expires} onChange={(e) => setExpires(e.target.value)} /></Field>}
          <ErrorBox error={m.error} />
        </Confirm>
      )}
    </Page>
  );
}
