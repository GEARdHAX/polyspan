import { Callout, Container, Rich } from '@/components/ui';
import { safeguards } from '@/lib/content';

export function Safety() {
  return (
    <section aria-labelledby="safety" className="border-y-2 border-ink bg-ink py-20 text-paper">
      <Container>
        <div className="mb-10 max-w-3xl">
          <p className="mb-3 inline-block rounded-md border-2 border-paper bg-lime px-2.5 py-0.5 font-mono text-xs font-semibold tracking-wide text-ink uppercase">
            Safety by design
          </p>
          <h2 id="safety" className="text-3xl sm:text-4xl">
            Lazy about busywork. Never lazy about your inbox.
          </h2>
          <p className="mt-4 text-lg text-paper/85">
            Polyspan sends real email from your account, so it is built to fail safe. Sending needs two settings{' '}
            <em>and</em> a sending command.
          </p>
        </div>

        <div className="mb-10 flex flex-wrap items-center gap-3 font-mono text-sm" aria-label="Both locks must be open to send">
          <span className="rounded-lg border-2 border-paper bg-paper px-3 py-2 text-ink">DRY_RUN=false</span>
          <span className="font-display text-lg font-bold">and</span>
          <span className="rounded-lg border-2 border-paper bg-paper px-3 py-2 text-ink">ENABLE_EMAIL_SENDING=true</span>
          <span className="font-sans text-paper/85">The defaults are the opposite, so nothing is sent.</span>
        </div>

        <ul className="grid gap-4 sm:grid-cols-2">
          {safeguards.map((item) => (
            <li key={item.title} className="rounded-xl border-2 border-paper/30 p-5">
              <h3 className="flex items-center gap-2 text-lg">
                <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4 shrink-0 text-lime">
                  <path d="M2.5 8.5 6 12l7.5-8" fill="none" stroke="currentColor" strokeWidth="2.4" />
                </svg>
                {item.title}
              </h3>
              <p className="mt-1.5 text-paper/85"><Rich text={item.text} /></p>
            </li>
          ))}
        </ul>

        <div className="mt-10 max-w-3xl text-ink">
          <Callout tone="warning" title="One command to know about">
            <p>
              <code>python run.py send</code> sends every ready row with no typed confirmation. Prefer{' '}
              <code>python run.py daily --send</code>.
            </p>
          </Callout>
        </div>
      </Container>
    </section>
  );
}
