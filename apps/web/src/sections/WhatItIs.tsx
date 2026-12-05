import { Card, Container, SectionHeading } from '@/components/ui';

const points = [
  {
    title: 'You bring the list',
    text: 'Your contacts live in your own Google Sheet. Polyspan does not find, scrape or buy contacts; it works with the list you give it.',
    tone: 'lime' as const,
  },
  {
    title: 'It runs on your computer',
    text: 'Polyspan is a command-line tool written in Python. It has no server of its own: it talks to Google from your machine, with your own credentials.',
    tone: 'paper' as const,
  },
  {
    title: 'It does the dull part',
    text: 'Filling in names, remembering who was emailed, noticing replies and bounces. You keep the part that matters: the conversations.',
    tone: 'lavender' as const,
  },
];

export function WhatItIs() {
  return (
    <section aria-labelledby="what" className="py-20">
      <Container>
        <SectionHeading
          id="what"
          eyebrow="What it is"
          title="Personalised outreach from a spreadsheet, without the copy and paste"
          intro={
            <p>
              Sending a few dozen tailored emails sounds simple until you do it by hand every day. Polyspan turns rows
              in your sheet into personalised emails, sends them carefully, and keeps score. Pounce is its automation
              personality: the sleepy cat that does the busywork so you don&rsquo;t have to.
            </p>
          }
        />
        <ul className="grid gap-6 md:grid-cols-3">
          {points.map((point) => (
            <Card as="li" key={point.title} tone={point.tone}>
              <h3 className="text-xl">{point.title}</h3>
              <p className="mt-2">{point.text}</p>
            </Card>
          ))}
        </ul>
      </Container>
    </section>
  );
}
