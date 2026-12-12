import { Query } from "./Query.tsx";

const labels = {
  database: "Database", google_client: "Google client", google_sign_in: "Google sign-in", tracking: "Tracking",
};
const read = () => window.polyspan.status();

export default function Status() {
  return <Query read={read}>{({ ready, checks, safety, env_file }) => <>
    <section>
      <h2>{ready ? "Workspace ready" : "Setup required"}</h2>
      {!checks.length && <p>No checks available.</p>}
      {checks.map(check => <div className="row" key={check.id}>
        <b>{labels[check.id]}</b><span>{check.message}</span>
        <span className={check.ok ? "good" : "attention"}>{check.ok ? "Passed" : "Review"}</span>
      </div>)}
    </section>
    <section>
      <h2>Safety locks</h2>
      <div className="row"><b>Dry run</b>{safety.dry_run ? "On" : "Off"}</div>
      <div className="row"><b>Email sending</b>{safety.sending_enabled ? "On" : "Off"}</div>
      <p>These can only be changed in the settings file.</p><code>{env_file}</code>
    </section>
  </>}</Query>;
}
