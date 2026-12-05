import Link from 'next/link';
import type { ComponentPropsWithoutRef, ReactNode } from 'react';

/** Joins class names, skipping empty values. */
export function cx(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(' ');
}

const isExternal = (href: string) => /^https?:\/\//.test(href);

/** Arrow shown after links that leave the site. */
export function ExternalMark() {
  return (
    <svg aria-hidden="true" viewBox="0 0 12 12" className="ml-1 inline-block size-[0.7em] align-baseline">
      <path d="M3.5 2.5h6v6M9.5 2.5 2.5 9.5" fill="none" stroke="currentColor" strokeWidth="1.8" />
    </svg>
  );
}

type SmartLinkProps = Omit<ComponentPropsWithoutRef<'a'>, 'href'> & { href: string };

/** An internal link (client-side navigation) or an external link, marked as such. */
export function SmartLink({ href, children, ...rest }: SmartLinkProps) {
  if (isExternal(href)) {
    return (
      <a href={href} {...rest}>
        {children}
        <ExternalMark />
      </a>
    );
  }
  return (
    <Link href={href} {...rest}>
      {children}
    </Link>
  );
}

export function Container({ className, children }: { className?: string; children: ReactNode }) {
  return <div className={cx('mx-auto w-full max-w-6xl px-5 sm:px-8', className)}>{children}</div>;
}

type ButtonVariant = 'primary' | 'secondary' | 'dark';

const buttonVariants: Record<ButtonVariant, string> = {
  primary: 'bg-lime text-ink',
  secondary: 'bg-paper text-ink',
  dark: 'bg-ink text-paper',
};

/** A link styled as a button: 2px border, hard shadow, presses down when clicked. */
export function ButtonLink({
  href,
  variant = 'primary',
  className,
  children,
}: {
  href: string;
  variant?: ButtonVariant;
  className?: string;
  children: ReactNode;
}) {
  return (
    <SmartLink
      href={href}
      className={cx(
        'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border-2 border-ink px-5 py-2.5',
        'font-display text-base font-bold shadow-hard transition-[transform,box-shadow] duration-100',
        'motion-safe:hover:-translate-x-px motion-safe:hover:-translate-y-px motion-safe:hover:shadow-hard-lg',
        'motion-safe:active:translate-x-[3px] motion-safe:active:translate-y-[3px] active:shadow-none',
        buttonVariants[variant],
        className,
      )}
    >
      {children}
    </SmartLink>
  );
}

type Tone = 'paper' | 'lime' | 'lavender' | 'deep';

const tones: Record<Tone, string> = {
  paper: 'bg-paper',
  lime: 'bg-lime',
  lavender: 'bg-lavender',
  deep: 'bg-paper-deep',
};

export function Card({
  tone = 'paper',
  className,
  children,
  as: Tag = 'div',
}: {
  tone?: Tone;
  className?: string;
  children: ReactNode;
  as?: 'div' | 'li' | 'article' | 'section';
}) {
  return (
    <Tag className={cx('rounded-xl border-2 border-ink p-6 shadow-hard', tones[tone], className)}>{children}</Tag>
  );
}

export type Status = 'working' | 'tested' | 'draft' | 'planned';

const statusStyles: Record<Status, { label: string; dot: string }> = {
  working: { label: 'Working and tested', dot: 'bg-ok' },
  tested: { label: 'Tested, not used yet', dot: 'bg-ok' },
  draft: { label: 'Draft, untested', dot: 'bg-warn' },
  planned: { label: 'Planned, no code', dot: 'bg-lavender' },
};

/** A status label. The colour is never the only signal: the text always says the state. */
export function StatusPill({ status, label }: { status: Status; label?: string }) {
  const s = statusStyles[status];
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border-2 border-ink bg-paper px-3 py-0.5 text-sm font-semibold">
      <span aria-hidden="true" className={cx('size-2.5 rounded-full border border-ink', s.dot)} />
      {label ?? s.label}
    </span>
  );
}

export function Eyebrow({ children }: { children: ReactNode }) {
  return (
    <p className="mb-3 inline-block rounded-md border-2 border-ink bg-lavender px-2.5 py-0.5 font-mono text-xs font-semibold tracking-wide uppercase">
      {children}
    </p>
  );
}

export function SectionHeading({
  id,
  eyebrow,
  title,
  intro,
}: {
  id: string;
  eyebrow?: string;
  title: string;
  intro?: ReactNode;
}) {
  return (
    <div className="mb-10 max-w-3xl">
      {eyebrow ? <Eyebrow>{eyebrow}</Eyebrow> : null}
      <h2 id={id} className="text-3xl sm:text-4xl">
        {title}
      </h2>
      {intro ? <div className="mt-4 text-lg text-muted">{intro}</div> : null}
    </div>
  );
}

/** A terminal-style code block. `label` names the shell; lines starting with "#" are comments. */
export function CodeBlock({ code, label, className }: { code: string; label?: string; className?: string }) {
  return (
    <div
      className={cx(
        'on-dark overflow-hidden rounded-xl border-2 border-ink bg-ink text-paper shadow-hard',
        className,
      )}
    >
      {label ? (
        <div className="flex items-center gap-2 border-b-2 border-paper/20 px-4 py-2 font-mono text-xs text-paper/80">
          <span aria-hidden="true" className="size-2.5 rounded-full bg-lime" />
          <span aria-hidden="true" className="size-2.5 rounded-full bg-lavender" />
          <span className="ml-1">{label}</span>
        </div>
      ) : null}
      <pre tabIndex={0} className="overflow-x-auto p-4 text-sm leading-relaxed" aria-label={label ? `${label} commands` : 'Commands'}>
        <code>
          {code.split('\n').map((line, i) => (
            <span key={i} className={cx('block', line.trimStart().startsWith('#') && 'text-paper/70')}>
              {line.length ? line : ' '}
            </span>
          ))}
        </code>
      </pre>
    </div>
  );
}

type CalloutTone = 'note' | 'warning';

export function Callout({ tone = 'note', title, children }: { tone?: CalloutTone; title: string; children: ReactNode }) {
  return (
    <aside
      className={cx(
        'rounded-xl border-2 border-ink p-5 shadow-hard-sm',
        tone === 'warning' ? 'bg-warn' : 'bg-lavender',
      )}
    >
      <p className="font-display font-bold">{title}</p>
      <div className="mt-1 [&_code]:rounded [&_code]:bg-paper/70 [&_code]:px-1">{children}</div>
    </aside>
  );
}

export function PageHeader({ eyebrow, title, intro }: { eyebrow: string; title: string; intro: ReactNode }) {
  return (
    <header className="border-b-2 border-ink bg-paper-deep">
      <Container className="py-14 sm:py-20">
        <Eyebrow>{eyebrow}</Eyebrow>
        <h1 className="max-w-3xl text-4xl sm:text-5xl">{title}</h1>
        <div className="mt-5 max-w-2xl text-lg text-muted">{intro}</div>
      </Container>
    </header>
  );
}

/** Renders text in which `backticks` mark inline code (commands, settings, file names). */
export function Rich({ text }: { text: string }) {
  return (
    <>
      {text.split('`').map((part, i) =>
        i % 2 === 1 ? (
          <code key={i} className="rounded border border-current/25 bg-current/5 px-1 py-px text-[0.875em] [overflow-wrap:anywhere]">
            {part}
          </code>
        ) : (
          part
        ),
      )}
    </>
  );
}
