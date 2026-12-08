import { BookOpenCheck, LayoutDashboard, List, Upload, UserRound } from 'lucide-react';
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { NavLink, useLocation } from 'react-router';

import { useI18n } from '../i18n/context';
import type { MessageKey } from '../i18n/en';
import styles from './AppShell.module.css';
import { cx } from './cx';

const TABS: { to: string; label: MessageKey; icon: typeof List }[] = [
  { to: '/overview', label: 'nav_overview', icon: LayoutDashboard },
  { to: '/transactions', label: 'nav_transactions', icon: List },
  { to: '/import', label: 'nav_import', icon: Upload },
  { to: '/merchants', label: 'nav_merchants', icon: BookOpenCheck },
  { to: '/settings', label: 'nav_settings', icon: UserRound },
];

/** Side rail on desktop, a dock at the bottom on phones. The highlight slides to the tab. */
export function NavRail({ review, footer }: { review: number; footer: ReactNode }) {
  const { t } = useI18n();
  const location = useLocation();
  const nav = useRef<HTMLElement>(null);
  const [mark, setMark] = useState<{ x: number; y: number; w: number; h: number } | null>(null);

  useLayoutEffect(() => {
    const place = () => {
      const active = nav.current?.querySelector<HTMLElement>('[aria-current="page"]');
      setMark(
        active
          ? {
              x: active.offsetLeft,
              y: active.offsetTop,
              w: active.offsetWidth,
              h: active.offsetHeight,
            }
          : null,
      );
    };
    place();
    window.addEventListener('resize', place);
    return () => window.removeEventListener('resize', place);
  }, [location.pathname, review]);

  return (
    <aside className={styles.rail}>
      <div className={styles.brand}>
        <span className={styles.brandMark} aria-hidden="true">
          <svg
            viewBox="0 0 16 16"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          >
            <path d="M3 12V8M8 12V4M13 12V9" />
          </svg>
        </span>
        <span>
          {t('brand')} <span className={styles.brandRest}>{t('brand_rest')}</span>
        </span>
      </div>
      <nav ref={nav} className={styles.nav} aria-label={t('nav_main')}>
        {mark && (
          <span
            className={styles.navMark}
            aria-hidden="true"
            style={{
              width: mark.w,
              height: mark.h,
              transform: `translate(${mark.x}px, ${mark.y}px)`,
            }}
          />
        )}
        {TABS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => cx(styles.navLink, isActive && styles.navOn)}
          >
            <Icon aria-hidden="true" />
            <span className={styles.navText}>{t(label)}</span>
            {to === '/merchants' && review > 0 && (
              <span key={review} className={styles.badge}>
                {review}
              </span>
            )}
          </NavLink>
        ))}
      </nav>
      {footer}
    </aside>
  );
}
