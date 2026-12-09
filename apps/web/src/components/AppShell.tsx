import { LogOut, Moon, Plus, Sun, Upload } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router';

import {
  useCatalog,
  useCategories,
  useHealth,
  useLogout,
  useMemory,
  useOverview,
  useUploadStatement,
} from '../api/hooks';
import { AddExpenseSheet } from '../features/transactions/AddExpenseSheet';
import { DropOverlay } from '../features/import/DropOverlay';
import { usePeriod } from '../features/period';
import { useProfileLanguage } from '../features/useProfileLanguage';
import { useI18n } from '../i18n/context';
import { monthName } from '../i18n/format';
import type { MessageKey } from '../i18n/en';
import styles from './AppShell.module.css';
import { Button } from './Button';
import { registerCategories } from './categoryColor';
import { cx } from './cx';
import { NavRail } from './NavRail';
import { Segmented } from './Segmented';
import { ShellContext } from './shell';
import { useTheme } from './useTheme';
import { useToast } from './toast';
import { errorMessageKey } from '../api/errors';
import { holdFile } from '../features/import/heldFiles';

const TITLES: Record<string, MessageKey> = {
  overview: 'nav_overview',
  transactions: 'nav_transactions',
  import: 'nav_import',
  merchants: 'nav_merchants',
  settings: 'nav_settings',
  admin: 'nav_admin',
};
const PERIOD_PAGES = ['overview', 'transactions'];

export function AppShell() {
  useProfileLanguage();
  const { t, lang } = useI18n();
  const location = useLocation();
  const navigate = useNavigate();
  const toast = useToast();
  const page = location.pathname.split('/')[1] ?? 'overview';
  const catalog = useCatalog().data;
  const [adding, setAdding] = useState(false);
  const [staged, setStaged] = useState<File | null>(null);
  const { mutate: upload } = useUploadStatement();
  const { month, currency, setMonth, setCurrency } = usePeriod();
  // "All months" is the Transactions page's own; the overview stays on one month.
  const overview = useOverview(month === 'all' ? null : month, currency).data;
  const review = useMemory().data?.review.length ?? 0;

  // Idempotent: category colors and names follow their own list (or the catalog until it
  // arrives) before anything below renders one.
  const categories = useCategories().data;
  if (categories) registerCategories(categories);
  else if (catalog) registerCategories(catalog.categories);

  const openAddExpense = useCallback(() => setAdding(true), [setAdding]);
  // Choosing or dropping a file only stages it: nothing leaves the browser until the person
  // presses the button that sends it.
  const stageImport = useCallback(
    (file: File) => {
      setStaged(file);
      navigate('/import');
    },
    [navigate],
  );
  const clearStaged = useCallback(() => setStaged(null), []);
  const startImport = useCallback(
    (file: File, options: { password?: string; note?: string } = {}) => {
      setStaged(null);
      navigate('/import');
      upload(
        { file, ...options },
        {
          onSuccess: (item) => {
            holdFile(item.id, file);
            navigate(`/import?id=${item.id}`);
          },
          onError: (error) => toast(t(errorMessageKey(error))),
        },
      );
    },
    [navigate, upload, toast, t],
  );

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const typing = /INPUT|TEXTAREA|SELECT/.test((event.target as HTMLElement).tagName);
      if (event.key === 'n' && !typing && !event.metaKey && !event.ctrlKey) {
        event.preventDefault();
        setAdding(true);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const shell = useMemo(
    () => ({ openAddExpense, staged, stageImport, clearStaged, startImport }),
    [openAddExpense, staged, stageImport, clearStaged, startImport],
  );
  const showPeriod = PERIOD_PAGES.includes(page) && overview && catalog;

  return (
    <ShellContext.Provider value={shell}>
      <div className={styles.app}>
        <NavRail review={review} footer={<RailFooter />} />
        <main id="main" className={styles.main}>
          <header className={styles.top}>
            <h1 className={styles.title}>{t(TITLES[page] ?? 'nav_overview')}</h1>
            {showPeriod && (
              <div className={styles.pickers}>
                <Segmented
                  label={t('month_picker')}
                  value={month === 'all' && page === 'transactions' ? 'all' : overview.month}
                  onChange={(value) => setMonth(value === overview.months.at(-1) ? null : value)}
                  options={[
                    ...overview.months.map((m) => ({
                      value: m,
                      label: monthName(m, lang, 'short'),
                    })),
                    ...(page === 'transactions'
                      ? [{ value: 'all', label: t('tx_all_months_short') }]
                      : []),
                  ]}
                />
                <Segmented
                  label={t('currency_picker')}
                  value={currency ?? overview.currency}
                  onChange={setCurrency}
                  options={catalog.currencies
                    .filter(
                      (c) =>
                        c === 'USD' ||
                        c === currency ||
                        overview.rates[c] !== undefined ||
                        c === overview.currency,
                    )
                    .map((c) => ({ value: c, label: c }))}
                />
              </div>
            )}
            <div className={styles.actions}>
              <Button icon={Plus} onClick={openAddExpense} aria-keyshortcuts="n">
                <span className={styles.label}>{t('add_expense')}</span>
              </Button>
              {page !== 'import' && (
                <Button icon={Upload} variant="primary" onClick={() => navigate('/import')}>
                  <span className={styles.label}>{t('import_statement')}</span>
                </Button>
              )}
            </div>
          </header>
          <div key={page} className={styles.view}>
            <Outlet />
          </div>
        </main>
        {adding && <AddExpenseSheet onClose={() => setAdding(false)} />}
        <DropOverlay onFile={stageImport} />
      </div>
    </ShellContext.Provider>
  );
}

function RailFooter() {
  const { t } = useI18n();
  const [theme, toggle] = useTheme();
  const logout = useLogout();
  const health = useHealth();
  const online = health.data?.database === 'up';
  return (
    <div className={styles.footer}>
      <p className={cx(styles.health, !online && health.isFetched && styles.down)} role="status">
        <i aria-hidden="true" />
        {online || !health.isFetched ? t('server_online') : t('server_offline')}
      </p>
      <button type="button" className={styles.footerButton} onClick={toggle}>
        {theme === 'dark' ? <Sun aria-hidden="true" /> : <Moon aria-hidden="true" />}
        {theme === 'dark' ? t('theme_light') : t('theme_dark')}
      </button>
      <button type="button" className={styles.footerButton} onClick={() => logout.mutate()}>
        <LogOut aria-hidden="true" />
        {t('log_out')}
      </button>
    </div>
  );
}
