import { useState } from "react";
import { Link } from "react-router-dom";
import { Mail } from "lucide-react";
import { api, fmtDateTime } from "../api";
import { useLiveQuery } from "../live";
import { Card, Empty } from "../components";

const TEMPLATE_NAMES: Record<string, string> = {
  T1: "Notice period incomplete", T2: "KT initiation", T3: "KT not approved", T4: "Device handover pending",
  T5: "Final payment completed", T6: "Offboarding completed",
};

export default function InboxPage() {
  const { data } = useLiveQuery(() => api.emails());
  const emails = data?.emails ?? [];
  const [sel, setSel] = useState<number | null>(null);
  const m = emails.find((e) => e.id === sel) ?? emails[0];
  return (
    <div className="page">
      <div>
        <h1 className="page-title">Inbox</h1>
        <p className="page-sub">Built-in mail catcher (SMTP 127.0.0.1:2525). Every template email the workflows send lands here; nothing leaves this machine.</p>
      </div>
      <div className="grid gap-5 lg:grid-cols-[380px_1fr]">
        <Card pad={false} title={`${emails.length} messages`}>
          {emails.length === 0 ? <Empty>No emails yet.</Empty> : (
            <ul className="max-h-[calc(100vh-230px)] divide-y divide-slate-100 overflow-y-auto">
              {emails.map((e) => {
                const code = e.template?.split("_")[0] ?? "";
                return (
                  <li key={e.id}>
                    <button onClick={() => setSel(e.id)} className={`w-full px-4 py-3 text-left hover:bg-slate-50 ${m?.id === e.id ? "bg-brand-50/60" : ""}`}>
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-ink-900 px-1.5 py-0.5 font-mono text-[10px] text-white">{code || "-"}</span>
                        <span className="truncate text-xs text-slate-500">{TEMPLATE_NAMES[code] ?? e.template}</span>
                        <span className="flex-1" /><span className="text-[11px] text-slate-400">{fmtDateTime(e.ts)}</span>
                      </div>
                      <div className="mt-1 truncate text-sm font-medium text-slate-800">{e.subject}</div>
                      <div className="truncate text-xs text-slate-500">To {e.recipients.join(", ")}</div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
        <Card>
          {!m ? <Empty>Select a message.</Empty> : (
            <article>
              <div className="flex items-start gap-3 border-b border-slate-100 pb-4">
                <span className="grid h-10 w-10 place-items-center rounded-full bg-slate-100"><Mail className="h-5 w-5 text-slate-500" /></span>
                <div className="min-w-0 flex-1 text-sm">
                  <h2 className="text-base font-semibold text-slate-900">{m.subject}</h2>
                  <div className="mt-1 text-slate-600">From <span className="font-medium">{m.sender}</span></div>
                  <div className="text-slate-600">To {m.recipients.join(", ")}</div>
                  {m.cc.length > 0 && <div className="text-slate-600">CC {m.cc.join(", ")}</div>}
                  <div className="mt-1 text-xs text-slate-400">
                    {fmtDateTime(m.ts)} - {m.template}
                    {m.case_id && <> - <Link className="text-brand-600 hover:underline" to={`/cases/${m.case_id}`}>{m.case_id}</Link></>}
                  </div>
                </div>
              </div>
              <pre className="mt-4 whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-800">{m.body}</pre>
            </article>
          )}
        </Card>
      </div>
    </div>
  );
}
