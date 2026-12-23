import { lazy, Suspense, useState } from "react";
import { createRoot } from "react-dom/client";
import "./app.css";

const screens = {
  Status: lazy(() => import("./Status.tsx")),
  "Set-up": lazy(() => import("./Setup.tsx")),
  Templates: lazy(() => import("./Templates.tsx")),
};

function App() {
  const [route, select] = useState<keyof typeof screens>("Status");
  const Screen = screens[route];
  return <>
    <aside>
      <strong className="brand"><img src="./assets/polyspan-logo.png" alt="Polyspan" /></strong>
      <nav aria-label="Workspace">
        {(["Status", "Set-up", "Templates"] as const).map(name =>
          <button key={name} aria-current={name === route ? "page" : undefined}
            onClick={() => select(name)}>{name}</button>)}
      </nav>
      <small>Read-only workspace</small>
    </aside>
    <main>
      <h1>{route}</h1>
      <Suspense fallback={<p role="status">Opening {route}…</p>}><Screen /></Suspense>
    </main>
  </>;
}

createRoot(document.getElementById("root")!).render(<App />);
