import { useCallback, useEffect, useState } from "react";
import type { TemplatesGetResult } from "../../../contracts/ipc.generated.ts";
import { Query } from "./Query.tsx";

const limit = 50;
const emptyMessage =
  "No templates yet. Templates are added in a later version; for now they are read from your templates folder.";

function TemplateDetail({ id, onClose }: { id: number; onClose: () => void }) {
  const [state, setState] = useState<{ value: TemplatesGetResult } | "error" | "loading">("loading");
  const [revision, retry] = useState(0);

  useEffect(() => {
    let active = true;
    setState("loading");
    Promise.resolve().then(() => window.polyspan.getTemplate({ id })).then(
      value => { if (active) setState({ value }); },
      () => { if (active) setState("error"); },
    );
    return () => { active = false; };
  }, [id, revision]);

  return <aside className="detail-panel" aria-labelledby="template-detail-heading">
    <div className="detail-header">
      <h2 id="template-detail-heading">Template details</h2>
      <button type="button" onClick={onClose}>Close</button>
    </div>
    {state === "loading" && <div role="status" className="detail-state">Loading template…</div>}
    {state === "error" && <div role="alert" className="detail-state">
      <h3>Couldn’t load this template</h3>
      <p>Check that Python is available and the database is set up.</p>
      <button type="button" onClick={() => retry(n => n + 1)}>Try again</button>
    </div>}
    {typeof state === "object" && <dl>
      <dt>Name</dt>
      <dd>{state.value.name}</dd>
      <dt>Subject</dt>
      <dd>{state.value.subject}</dd>
      <dt>Variables</dt>
      <dd>{state.value.variables.length
        ? <ul className="variable-list">{state.value.variables.map(name =>
          <li key={name}><code>{name}</code></li>)}</ul>
        : "No variables"}</dd>
      <dt>Last changed</dt>
      <dd>{state.value.updated_at}</dd>
      <dt>Body</dt>
      <dd><pre className="template-body" tabIndex={0}>{state.value.body}</pre></dd>
    </dl>}
  </aside>;
}

export default function Templates() {
  const [search, setSearch] = useState("");
  const [cursor, setCursor] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const read = useCallback(() => window.polyspan.listTemplates({ limit, cursor, search }), [cursor, search]);

  return <>
    <form role="search" onSubmit={event => {
      event.preventDefault();
      setSearch(String(new FormData(event.currentTarget).get("search")).trim());
      setCursor(0);
      setSelectedId(null);
    }}>
      <input type="search" name="search" maxLength={200} aria-label="Search templates"
        placeholder="Search names and subjects" />
      <button type="submit">Search</button>
    </form>
    <Query read={read}>{({ items, total, next_cursor }) => <div
      className={"templates-layout" + (selectedId === null ? "" : " has-detail")}>
      <section className="templates-list" aria-label="Templates">
        {items.length === 0
          ? <p className="empty-state">{cursor ? "No more results" : search ? "No matching templates" : emptyMessage}</p>
          : <table>
            <thead><tr><th>Name</th><th>Subject</th><th>Variables</th><th>Last changed</th></tr></thead>
            <tbody>{items.map(item => <tr key={item.id} className={selectedId === item.id ? "selected" : undefined}
              onClick={() => setSelectedId(item.id)}>
              <td>
                <button type="button" className="row-select" aria-pressed={selectedId === item.id}
                  onClick={event => { event.stopPropagation(); setSelectedId(item.id); }}>
                  {item.name}
                </button>
                {selectedId === item.id && <span className="selected-label">Selected</span>}
              </td>
              <td>{item.subject}</td>
              <td>{item.variable_count}</td>
              <td>{item.updated_at}</td>
            </tr>)}</tbody>
          </table>}
        <footer>
          <span>{items.length ? (cursor + 1) + "–" + (cursor + items.length) + " of " + total : "0 results"}</span>
          <button type="button" disabled={!cursor} onClick={() => {
            setCursor(Math.max(0, cursor - limit));
            setSelectedId(null);
          }}>Previous</button>
          <button type="button" disabled={next_cursor === null} onClick={() => {
            setCursor(next_cursor ?? cursor);
            setSelectedId(null);
          }}>Next</button>
        </footer>
      </section>
      {selectedId !== null && <TemplateDetail id={selectedId} onClose={() => setSelectedId(null)} />}
    </div>}
    </Query>
  </>;
}
