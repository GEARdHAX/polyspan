import { Container, Rich, SectionHeading, SmartLink, StatusPill } from '@/components/ui';
import { notYet, statusRows } from '@/lib/content';
import { repoFile } from '@/lib/site';

export function Status() {
  return (
    <section aria-labelledby="status" className="py-20">
      <Container>
        <SectionHeading
          id="status"
          eyebrow="Project status"
          title="Honest about what exists"
          intro={
            <p>
              Polyspan is in active development. You need to be comfortable with a terminal and with creating your own
              Google API credentials.
            </p>
          }
        />
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-[1.5fr_1fr] [&>*]:min-w-0">
          <div className="overflow-x-auto rounded-xl border-2 border-ink shadow-hard">
            <table className="w-full border-collapse text-left">
              <caption className="sr-only">Status of each part of Polyspan</caption>
              <thead className="bg-paper-deep">
                <tr>
                  <th scope="col" className="border-b-2 border-ink px-4 py-3 font-display">
                    Area
                  </th>
                  <th scope="col" className="border-b-2 border-ink px-4 py-3 font-display">
                    Status
                  </th>
                </tr>
              </thead>
              <tbody>
                {statusRows.map((row) => (
                  <tr key={row.area} className="border-b border-ink/20 last:border-b-0">
                    <td className="px-4 py-3 align-top">
                      <Rich text={row.area} />
                      {row.note ? <span className="mt-0.5 block text-sm text-muted"><Rich text={row.note} /></span> : null}
                    </td>
                    <td className="px-4 py-3 align-top">
                      <StatusPill status={row.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div>
            <h3 className="text-xl">What Polyspan does not do</h3>
            <ul className="mt-4 space-y-3">
              {notYet.map((item) => (
                <li key={item} className="flex gap-3">
                  <span aria-hidden="true" className="mt-2 size-2 shrink-0 rounded-full border border-ink bg-lavender" />
                  <span><Rich text={item} /></span>
                </li>
              ))}
            </ul>
            <p className="mt-6">
              Details:{' '}
              <SmartLink href={repoFile('docs/IMPLEMENTATION_STATUS.md')} className="link">
                implementation status
              </SmartLink>
              .
            </p>
          </div>
        </div>
      </Container>
    </section>
  );
}
