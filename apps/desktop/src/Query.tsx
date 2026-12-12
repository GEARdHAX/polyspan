import { useEffect, useState, type ReactNode } from "react";

export function Query<T>({ read, children }: { read: () => Promise<T>; children: (data: T) => ReactNode }) {
  const [state, setState] = useState<{ value: T } | "error" | "loading">("loading");
  const [revision, update] = useState(0);
  const refresh = () => update(n => n + 1);
  useEffect(() => {
    let active = true;
    setState("loading");
    Promise.resolve().then(read).then(
      value => { if (active) setState({ value }); },
      () => { if (active) setState("error"); },
    );
    window.addEventListener("focus", refresh);
    return () => {
      active = false;
      window.removeEventListener("focus", refresh);
    };
  }, [read, revision]);
  if (state === "loading") return <p role="status">Loading…</p>;
  if (state === "error") return <section role="alert">
    <h2>Couldn’t load this view</h2>
    <p>Check that Python is available and the database is set up.</p>
    <button onClick={refresh}>Try again</button>
  </section>;
  return <><button className="refresh" onClick={refresh}>Refresh</button>{children(state.value)}</>;
}
