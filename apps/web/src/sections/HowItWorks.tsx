import { Container, SectionHeading } from '@/components/ui';
import { steps } from '@/lib/content';

export function HowItWorks() {
  return (
    <section aria-labelledby="how" className="border-y-2 border-ink bg-paper-deep py-20">
      <Container>
        <SectionHeading
          id="how"
          eyebrow="How it works"
          title="Preview. Send when you say so. Refresh."
          intro={
            <p>
              Your sheet holds the contacts, your templates hold the words, and a local SQLite database is the record
              of what was sent. Your sheet shows the same information where you work.
            </p>
          }
        />
        <ol className="grid gap-6 md:grid-cols-3">
          {steps.map((step, index) => (
            <li key={step.title} className="relative rounded-xl border-2 border-ink bg-paper p-6 shadow-hard">
              <span
                aria-hidden="true"
                className="absolute -top-4 left-5 grid size-9 place-items-center rounded-lg border-2 border-ink bg-lime font-display font-bold"
              >
                {index + 1}
              </span>
              <h3 className="mt-3 text-xl">
                <span className="sr-only">Step {index + 1}: </span>
                {step.title}
              </h3>
              <p className="mt-2">{step.text}</p>
              <p className="mt-4">
                <code className="inline-block rounded-md border-2 border-ink bg-ink px-2 py-1 text-sm text-paper">
                  {step.command}
                </code>
              </p>
            </li>
          ))}
        </ol>
        <div
          className="mt-12 grid items-center gap-3 text-center font-mono text-sm sm:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr]"
          aria-label="Data flow: your Google Sheet and templates go into the Polyspan command-line tool, which sends through Gmail and records everything in a local database"
          role="img"
        >
          <FlowBox>Google Sheet + templates</FlowBox>
          <Arrow />
          <FlowBox tone="lime">Polyspan CLI</FlowBox>
          <Arrow />
          <FlowBox>Gmail API (your account)</FlowBox>
          <Arrow />
          <FlowBox tone="lavender">Local SQLite history</FlowBox>
        </div>
      </Container>
    </section>
  );
}

function FlowBox({ children, tone }: { children: string; tone?: 'lime' | 'lavender' }) {
  const bg = tone === 'lime' ? 'bg-lime' : tone === 'lavender' ? 'bg-lavender' : 'bg-paper';
  return <div className={`rounded-lg border-2 border-ink px-3 py-3 font-semibold shadow-hard-sm ${bg}`}>{children}</div>;
}

function Arrow() {
  return (
    <span aria-hidden="true" className="font-display text-xl font-bold">
      <span className="hidden sm:inline">&rarr;</span>
      <span className="sm:hidden">&darr;</span>
    </span>
  );
}
