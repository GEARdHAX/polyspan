'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { type ReactNode, useEffect, useId, useRef, useState } from 'react';
import { nav } from '@/lib/site';

/**
 * Main navigation. On wide screens the links sit in the header; on narrow screens a disclosure button opens them.
 * This is the only interactive (client) component on the site.
 */
export function NavLinks({ repoUrl, externalMark }: { repoUrl: string; externalMark: ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const isCurrent = (href: string) =>
    href === '/docs/' ? pathname === '/docs' || pathname === '/docs/' : pathname.startsWith(href.replace(/\/$/, ''));

  // Close the menu when the page changes (adjusting state during render, as React recommends).
  const [lastPath, setLastPath] = useState(pathname);
  if (pathname !== lastPath) {
    setLastPath(pathname);
    setOpen(false);
  }

  // Escape closes the menu and returns focus to the button; a click outside closes it too.
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    const onPointer = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!menuRef.current?.contains(target) && !buttonRef.current?.contains(target)) setOpen(false);
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('pointerdown', onPointer);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('pointerdown', onPointer);
    };
  }, [open]);

  const linkClass = (href: string) =>
    [
      'rounded-md px-3 py-2 font-medium decoration-2 underline-offset-4 hover:underline',
      isCurrent(href) ? 'bg-lime outline-2 outline-ink' : '',
    ].join(' ');

  const githubClass =
    'inline-flex items-center rounded-lg border-2 border-ink bg-ink px-4 py-2 font-display font-bold text-paper shadow-hard-sm motion-safe:active:translate-x-0.5 motion-safe:active:translate-y-0.5 active:shadow-none';

  return (
    <>
      <nav aria-label="Main" className="hidden items-center gap-1 lg:flex">
        {nav.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className={linkClass(item.href)}
            aria-current={isCurrent(item.href) ? 'page' : undefined}
          >
            {item.label}
          </Link>
        ))}
        <a href={repoUrl} className={`ml-2 ${githubClass}`}>
          GitHub
          {externalMark}
        </a>
      </nav>

      <div className="lg:hidden">
        <button
          ref={buttonRef}
          type="button"
          className="inline-flex min-h-11 items-center gap-2 rounded-lg border-2 border-ink bg-paper px-3 font-display font-bold shadow-hard-sm"
          aria-expanded={open}
          aria-controls={menuId}
          onClick={() => setOpen((value) => !value)}
        >
          <svg aria-hidden="true" viewBox="0 0 20 20" className="size-5">
            {open ? (
              <path d="M5 5l10 10M15 5 5 15" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
            ) : (
              <path d="M3 6h14M3 10h14M3 14h14" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
            )}
          </svg>
          Menu
        </button>
        <div
          ref={menuRef}
          id={menuId}
          hidden={!open}
          className="absolute inset-x-0 top-full border-b-2 border-ink bg-paper shadow-hard"
        >
          <nav aria-label="Main" className="mx-auto flex max-w-6xl flex-col gap-1 px-5 py-4 sm:px-8">
            {nav.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`${linkClass(item.href)} min-h-11 text-lg`}
                aria-current={isCurrent(item.href) ? 'page' : undefined}
              >
                {item.label}
              </Link>
            ))}
            <a href={repoUrl} className={`mt-2 self-start ${githubClass}`}>
              GitHub
              {externalMark}
            </a>
          </nav>
        </div>
      </div>
    </>
  );
}
