import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, fmtInstant } from "../api";
import { Badge, Button, Card, ErrorBox, inputCls, Page, Table } from "../components/ui";

export default function Audit() {
  const [f, setF] = useState({ action: "", actor: "", target: "", outcome: "" });
  const [offset, setOffset] = useState(0);
  const qs = new URLSearchParams({ limit: "50", offset: String(offset), ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)) });
  const q = useQuery({ queryKey: ["audit", qs.toString()], queryFn: () => api(`/audit-events?${qs}`) });
  const [open, setOpen] = useState<number | null>(null);
  return (
    <Page title="Audit log" subtitle="Append-only, hash-chained record of every change, denial and sign-in.">
      {q.data && (
        <p className={`text-sm ${q.data.chain.valid ? "text-green-700" : "font-semibold text-red-700"}`} data-testid="chain-status">
          Hash chain {q.data.chain.valid ? "verified" : `BROKEN at #${q.data.chain.broken_at_id}`} ({q.data.chain.checked} most recent entries checked).
        </p>
      )}
      <div className="grid gap-2 sm:grid-cols-4">
        {(["action", "actor", "target"] as const).map((k) => <input key={k} aria-label={`Filter ${k}`} placeholder={k} className={inputCls} value={f[k]} onChange={(e) => { setOffset(0); setF({ ...f, [k]: e.target.value }); }} />)}
        <select aria-label="Filter outcome" className={inputCls} value={f.outcome} onChange={(e) => { setOffset(0); setF({ ...f, outcome: e.target.value }); }}>
          <option value="">Any outcome</option><option>SUCCESS</option><option>DENIED</option><option>FAILURE</option>
        </select>
      </div>
      <ErrorBox error={q.error} />
      <Table rows={q.data?.data} rowKey={(r) => String(r.id)} cols={[
        { key: "logical_at", label: "Logical time", render: (r) => fmtInstant(r.logical_at) }, { key: "action", label: "Action" },
        { key: "actor", label: "Actor", hideSm: true }, { key: "surface", label: "Surface", hideSm: true }, { key: "target", label: "Target", hideSm: true },
        { key: "outcome", label: "Outcome", render: (r) => <Badge value={r.outcome === "SUCCESS" ? "SUCCEEDED" : r.outcome} /> },
        { key: "x", label: "", render: (r) => <Button variant="secondary" onClick={() => setOpen(open === r.id ? null : r.id)}>{open === r.id ? "Hide" : "Detail"}</Button> },
      ]} />
      {open && <Card title={`Audit #${open}`}><pre className="overflow-auto text-xs">{JSON.stringify(q.data?.data.find((a: any) => a.id === open), null, 2)}</pre></Card>}
      <div className="flex gap-2">
        <Button variant="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))}>Previous</Button>
        <Button variant="secondary" disabled={!q.data || offset + 50 >= q.data.total} onClick={() => setOffset(offset + 50)}>Next</Button>
        {q.data && <span className="self-center text-sm text-ink-soft">{q.data.total} entries</span>}
      </div>
    </Page>
  );
}
