import { ButtonLink, Card, Container, SectionHeading } from '@/components/ui';
import { repoFile, site } from '@/lib/site';

const ways = [
  {
    title: 'No Google account needed',
    text: 'The tests use fake Gmail and Sheets services, so you can contribute without credentials.',
  },
  {
    title: 'Tasks for every level',
    text: 'Beginner, intermediate and experienced tasks, each with acceptance criteria and testing notes.',
  },
  {
    title: 'Docs, tests and code',
    text: 'A clearer guide or a new regression test is as welcome as a feature.',
  },
];

export function Community() {
  return (
    <section aria-labelledby="community" className="py-20">
      <Container>
        <SectionHeading
          id="community"
          eyebrow="Open source"
          title="Built in the open, by volunteers"
          intro={
            <p>
              Polyspan is free software under the {site.licence} licence. New to open source? You are welcome here.
            </p>
          }
        />
        <ul className="grid gap-6 md:grid-cols-3">
          {ways.map((way) => (
            <Card as="li" key={way.title}>
              <h3 className="text-lg">{way.title}</h3>
              <p className="mt-2 text-muted">{way.text}</p>
            </Card>
          ))}
        </ul>

        <div className="mt-14 flex flex-col gap-6 rounded-xl border-2 border-ink bg-lime p-8 shadow-hard-lg sm:p-10 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-2xl sm:text-3xl">Pounce could use a hand.</h2>
            <p className="mt-2 max-w-xl text-lg">
              Pick a good first issue, ask to be assigned, and open a pull request. The contributing guide explains
              every step.
            </p>
          </div>
          <div className="flex flex-wrap gap-4">
            <ButtonLink href="/contributing/" variant="dark">
              How to contribute
            </ButtonLink>
            <ButtonLink href={repoFile('docs/contributors/GOOD_FIRST_ISSUES.md')} variant="secondary">
              Good first issues
            </ButtonLink>
          </div>
        </div>
      </Container>
    </section>
  );
}
