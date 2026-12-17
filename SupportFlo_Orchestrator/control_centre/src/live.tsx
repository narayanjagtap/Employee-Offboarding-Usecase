// One Server-Sent Events connection for the whole app. Every orchestrator change (event, case, stage, HITL, email)
// bumps a version number; screens re-fetch when it changes, so everything updates in real time.
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import type { Ev } from "./api";

interface LiveState {
  version: number;
  connected: boolean;
  lastEvents: Ev[]; // newest last, capped
  toasts: { id: number; text: string; tone: "ok" | "bad" | "info" }[];
  toast: (text: string, tone?: "ok" | "bad" | "info") => void;
}

const LiveCtx = createContext<LiveState>({ version: 0, connected: false, lastEvents: [], toasts: [], toast: () => {} });

export function LiveProvider({ children }: { children: ReactNode }) {
  const [version, setVersion] = useState(0);
  const [connected, setConnected] = useState(false);
  const [lastEvents, setLastEvents] = useState<Ev[]>([]);
  const [toasts, setToasts] = useState<LiveState["toasts"]>([]);
  const pending = useRef<number | null>(null);

  const bump = useCallback(() => {
    if (pending.current !== null) return; // coalesce bursts (a stage emits many events)
    pending.current = window.setTimeout(() => {
      pending.current = null;
      setVersion((v) => v + 1);
    }, 250);
  }, []);

  const toast = useCallback((text: string, tone: "ok" | "bad" | "info" = "info") => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, text, tone }]);
    window.setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 5000);
  }, []);

  useEffect(() => {
    let es: EventSource | null = null;
    let retry: number | null = null;
    const connect = () => {
      es = new EventSource("/api/stream");
      es.onopen = () => { setConnected(true); bump(); };
      es.onerror = () => {
        setConnected(false);
        es?.close();
        retry = window.setTimeout(connect, 2000);
      };
      es.onmessage = (m) => {
        try {
          const msg = JSON.parse(m.data) as { kind: string; data: unknown };
          if (msg.kind === "event") setLastEvents((prev) => [...prev.slice(-299), msg.data as Ev]);
          if (msg.kind === "reset") setLastEvents([]);
          if (msg.kind === "hitl" && (msg.data as { status: string }).status === "PENDING")
            toast(`Review needed: HITL #${(msg.data as { checkpoint: number }).checkpoint} - ${(msg.data as { title: string }).title}`, "info");
        } catch { /* ignore malformed */ }
        bump();
      };
    };
    connect();
    return () => { es?.close(); if (retry) window.clearTimeout(retry); };
  }, [bump, toast]);

  return <LiveCtx.Provider value={{ version, connected, lastEvents, toasts, toast }}>{children}</LiveCtx.Provider>;
}

export const useLive = () => useContext(LiveCtx);

/** Fetch data and refetch whenever the live version changes. */
export function useLiveQuery<T>(fn: () => Promise<T>, deps: unknown[] = []): { data: T | null; error: string | null; reload: () => void } {
  const { version } = useLive();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [n, setN] = useState(0);
  useEffect(() => {
    let alive = true;
    fn().then((d) => { if (alive) { setData(d); setError(null); } }).catch((e: Error) => alive && setError(e.message));
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version, n, ...deps]);
  return { data, error, reload: () => setN((x) => x + 1) };
}
