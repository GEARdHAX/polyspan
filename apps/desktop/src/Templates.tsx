import { useCallback, useState } from "react";
import { Query } from "./Query.tsx";

const limit = 50;

export default function Templates() {
  const [search, setSearch] = useState("");
  const [cursor, setCursor] = useState(0);
  const read = useCallback(() => window.polyspan.listTemplates({ limit, cursor, search }), [cursor, search]);
  return <>
    <form role="search" onSubmit={event => {
      event.preventDefault();
      setSearch(String(new FormData(event.currentTarget).get("search")).trim());
      setCursor(0);
    }}>
      <input type="search" name="search" maxLength={200} aria-label="Search templates"
        placeholder="Search names and subjects" />
      <button>Search</button>
    </form>
    <Query read={read}>{({ items, total, next_cursor }) => <section>
      {items.length === 0 ? <h2>{cursor ? "No more results" : search ? "No matching templates" : "No templates yet"}</h2> :
        <table>
          <thead><tr><th>Name</th><th>Subject</th><th>Variables</th><th>Last changed</th></tr></thead>
          <tbody>{items.map(item => <tr key={item.name}>
            <td>{item.name}</td><td>{item.subject}</td><td>{item.variable_count}</td><td>{item.updated_at}</td>
          </tr>)}</tbody>
        </table>}
      <footer>
        <span>{items.length ? (cursor + 1) + "–" + (cursor + items.length) + " of " + total : "0 results"}</span>
        <button disabled={!cursor} onClick={() => setCursor(Math.max(0, cursor - limit))}>Previous</button>
        <button disabled={next_cursor === null} onClick={() => setCursor(next_cursor ?? cursor)}>Next</button>
      </footer>
    </section>}</Query>
  </>;
}
