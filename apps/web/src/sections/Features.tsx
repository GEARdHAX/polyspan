import { Card, Container, Rich, SectionHeading } from '@/components/ui';
import { features } from '@/lib/content';

export function Features() {
  return (
    <section aria-labelledby="features" className="py-20">
      <Container>
        <SectionHeading
          id="features"
          eyebrow="Features"
          title="What works today"
          intro={<p>Everything on this list is in the command-line tool today. The desktop app and campaign manager are not.</p>}
        />
        <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((feature) => (
            <Card as="li" key={feature.title} className="flex flex-col">
              <h3 className="text-lg">{feature.title}</h3>
              <p className="mt-2 text-muted"><Rich text={feature.text} /></p>
            </Card>
          ))}
        </ul>
      </Container>
    </section>
  );
}
