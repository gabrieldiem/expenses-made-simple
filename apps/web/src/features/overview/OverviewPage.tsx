import { categoryLabel } from '../../components/categoryColor';
import { CalendarDays, HelpCircle, Plus, TrendingUp, Upload } from 'lucide-react';
import { Link, useNavigate } from 'react-router';

import { useOverview } from '../../api/hooks';
import type { Insight, Overview } from '../../api/types';
import { Button } from '../../components/Button';
import { CountUp } from '../../components/CountUp';
import { cx } from '../../components/cx';
import { QueryState } from '../../components/QueryState';
import { useShell } from '../../components/shell';
import ui from '../../components/ui.module.css';
import { CumulativeLine } from '../../charts/CumulativeLine';
import { Sparkline } from '../../charts/Sparkline';
import { useI18n } from '../../i18n/context';
import { formatDay, formatMoney, monthName } from '../../i18n/format';
import { usePeriod } from '../period';
import {
  CategoriesCard,
  HeatmapCard,
  HistoryCard,
  PieCards,
  RecurringCard,
  TopMerchantsCard,
  WeekdaysCard,
} from './OverviewCards';
import styles from './Overview.module.css';
import { useMoney } from './useMoney';

export function OverviewPage() {
  const { month, currency } = usePeriod();
  const query = useOverview(month, currency);
  return (
    <QueryState query={query} rows={6}>
      {(data) => <OverviewView data={data} />}
    </QueryState>
  );
}

function OverviewView({ data }: { data: Overview }) {
  const { t } = useI18n();
  const { openAddExpense } = useShell();
  const navigate = useNavigate();
  const empty = data.days.every((d) => d.count === 0);
  if (empty) {
    return (
      <div className={ui.card}>
        <div className={ui.empty}>
          <h2 style={{ fontSize: 18, marginBottom: 6 }}>{t('ov_empty_title')}</h2>
          <p>{t('ov_empty_body')}</p>
          <div className={styles.emptyActions}>
            <Button icon={Plus} onClick={openAddExpense}>
              {t('add_expense')}
            </Button>
            <Button icon={Upload} variant="primary" onClick={() => navigate('/import')}>
              {t('import_statement')}
            </Button>
          </div>
        </div>
      </div>
    );
  }
  return (
    <div className={styles.grid}>
      {data.missing_rates.length > 0 && (
        <p className={styles.notice} role="status">
          {t('ov_missing_rates', { currencies: data.missing_rates.join(', ') })}
        </p>
      )}
      <Hero data={data} />
      <Tiles data={data} />
      {data.insights.map((insight, i) => (
        <InsightCard key={insight.key} insight={insight} data={data} index={i} />
      ))}
      <PieCards data={data} />
      <CategoriesCard data={data} />
      <HistoryCard data={data} />
      <HeatmapCard data={data} />
      <TopMerchantsCard data={data} />
      <WeekdaysCard data={data} />
      <RecurringCard data={data} />
    </div>
  );
}

function Delta({ data }: { data: Overview }) {
  const { t, lang } = useI18n();
  if (data.previous_total === null || !data.previous_month) {
    return <span className={cx(styles.delta, styles.flat)}>{t('delta_first')}</span>;
  }
  const previous = monthName(data.previous_month, lang);
  const suffix = data.in_progress
    ? t('ov_vs_days', { days: data.days_counted, month: previous })
    : t('ov_vs_month', { month: previous });
  const pct = data.previous_total
    ? ((data.total - data.previous_total) / data.previous_total) * 100
    : 0;
  if (Math.abs(pct) < 0.5)
    return <span className={cx(styles.delta, styles.flat)}>{t('delta_same')}</span>;
  const up = pct > 0;
  return (
    <span>
      <span className={cx(styles.delta, up ? styles.up : styles.down)}>
        {t(up ? 'delta_more' : 'delta_less', { pct: Math.round(Math.abs(pct)) })}
      </span>{' '}
      <span className="muted" style={{ fontSize: 12.5 }}>
        {suffix}
      </span>
    </span>
  );
}

function Hero({ data }: { data: Overview }) {
  const { t, lang, numbers } = useI18n();
  const money = useMoney(data.currency);
  const name = monthName(data.month, lang);
  const previous = data.previous_month ? monthName(data.previous_month, lang, 'short') : '';
  const usd = data.rates.ARS;
  return (
    <section className={cx(ui.card, styles.s8)} style={{ ['--i' as string]: 0 }}>
      <div className={ui.cardHead}>
        <div>
          <p className={styles.heroLabel}>
            {t(data.in_progress ? 'ov_spent_so_far' : 'ov_spent', { month: name })}
          </p>
          <p className={styles.heroNumber}>
            <CountUp value={data.total} format={money.full} />
          </p>
          <Delta data={data} />
          <p className={styles.split}>
            {data.charged_in.map((slice, i) => (
              <span key={slice.key}>
                {i > 0 && ' + '}
                <b>{formatMoney(slice.original ?? 0, slice.key, numbers)}</b>
              </span>
            ))}
            {usd && data.charged_in.length > 1 && (
              <>
                {' '}
                ·{' '}
                {t('ov_rate', {
                  rate: formatMoney(Number(usd) * 100, 'ARS', numbers),
                  month: monthName(data.month, lang, 'short'),
                })}
              </>
            )}
          </p>
        </div>
        <div className={ui.legend}>
          <span>
            <i className={styles.lineKey} style={{ background: 'var(--accent)' }} />
            {monthName(data.month, lang, 'short')}
          </span>
          {previous && (
            <span>
              <i className={styles.lineKey} style={{ background: 'var(--axis)' }} />
              {previous}
            </span>
          )}
        </div>
      </div>
      <CumulativeLine
        current={data.cumulative}
        previous={data.previous_cumulative}
        money={money.full}
        axisMoney={money.compact}
        dayLabel={(d) => formatDay(`${data.month}-${String(d).padStart(2, '0')}`, lang)}
        labels={{
          current: monthName(data.month, lang, 'short'),
          previous,
          through: (d) => t('chart_through', { day: d }),
          difference: t('chart_difference'),
        }}
        caption={t(data.in_progress ? 'ov_spent_so_far' : 'ov_spent', { month: name })}
      />
    </section>
  );
}

function Tiles({ data }: { data: Overview }) {
  const { t, lang, numbers } = useI18n();
  const money = useMoney(data.currency);
  const index = data.tiles.findIndex((tile) => tile.month === data.month);
  const mark = index >= 0 ? index : data.tiles.length - 1;
  const current = data.tiles[mark];
  const previous = mark > 0 ? data.tiles[mark - 1] : undefined;
  const recurringCount = data.fixed.find((s) => s.key === 'recurring')?.count ?? 0;
  const tiles = [
    {
      label: t('tile_daily'),
      value: current?.daily_average ?? 0,
      series: data.tiles.map((x) => x.daily_average),
      format: money.full,
      note: deltaNote(current?.daily_average, previous?.daily_average, t),
    },
    {
      label: t('tile_purchases'),
      value: current?.purchases ?? 0,
      series: data.tiles.map((x) => x.purchases),
      format: (v: number) => Math.round(v).toLocaleString(numbers),
      note: deltaNote(current?.purchases, previous?.purchases, t),
    },
    {
      label: t('tile_largest'),
      value: data.largest?.value ?? 0,
      series: data.tiles.map((x) => x.largest),
      format: money.full,
      note: data.largest
        ? `${data.largest.merchant_name} · ${formatDay(data.largest.occurred_on, lang)}`
        : t('tile_none'),
    },
    {
      label: t('tile_recurring'),
      value: current?.recurring ?? 0,
      series: data.tiles.map((x) => x.recurring),
      format: money.full,
      note: t('tile_charges', { count: recurringCount }),
    },
  ];
  return (
    <div className={cx(styles.tiles, styles.s4)}>
      {tiles.map((tile, i) => (
        <section
          key={tile.label}
          className={cx(ui.card, styles.tile)}
          style={{ ['--i' as string]: i + 1 }}
          data-tip={[
            t('tile_by_month', { label: tile.label }),
            ...data.tiles.map(
              (x, j) => `${monthName(x.month, lang, 'short')}\t${tile.format(tile.series[j] ?? 0)}`,
            ),
          ].join('\n')}
        >
          <p className={styles.tileLabel}>{tile.label}</p>
          <p className={styles.tileValue}>
            <CountUp value={tile.value} format={tile.format} />
          </p>
          <p className={styles.tileNote}>{tile.note}</p>
          <div className={styles.tileSpark}>
            <Sparkline values={tile.series} mark={mark} width={120} />
          </div>
        </section>
      ))}
    </div>
  );
}

function deltaNote(
  now: number | undefined,
  before: number | undefined,
  t: ReturnType<typeof useI18n>['t'],
): string {
  if (now === undefined || !before) return '';
  const pct = Math.round(((now - before) / before) * 100);
  if (pct === 0) return t('delta_same');
  return t(pct > 0 ? 'delta_more' : 'delta_less', { pct: Math.abs(pct) });
}

const INSIGHT_ICONS = {
  insight_moved: TrendingUp,
  insight_first_month: TrendingUp,
  insight_unsorted: HelpCircle,
  insight_all_sorted: HelpCircle,
  insight_pace: CalendarDays,
  insight_busiest_day: CalendarDays,
};

function InsightCard({
  insight,
  data,
  index,
}: {
  insight: Insight;
  data: Overview;
  index: number;
}) {
  const { t, lang } = useI18n();
  const money = useMoney(data.currency);
  const Icon = INSIGHT_ICONS[insight.key as keyof typeof INSIGHT_ICONS] ?? TrendingUp;
  const v = insight.vars;
  const amount = typeof v.value === 'number' ? money.full(v.value) : '';
  const copy = (): [string, React.ReactNode] => {
    switch (insight.key) {
      case 'insight_moved':
        return [
          t('insight_moved_title', { category: categoryLabel(String(v.category), t) }),
          t('insight_moved_body', {
            amount,
            direction: t(v.direction === 'more' ? 'more_word' : 'less_word'),
            month: monthName(String(v.month), lang),
          }),
        ];
      case 'insight_unsorted':
        return [
          t('insight_unsorted_title', { amount }),
          <>
            {t('insight_unsorted_body', { count: Number(v.count), merchants: Number(v.merchants) })}{' '}
            <Link to="/merchants">{t('insight_unsorted_link')}</Link>
          </>,
        ];
      case 'insight_all_sorted':
        return [t('insight_all_sorted_title'), t('insight_all_sorted_body')];
      case 'insight_pace':
        return [
          t('insight_pace_title', { amount: money.full(roundAbout(Number(v.value))) }),
          t('insight_pace_body', { month: monthName(data.month, lang) }),
        ];
      case 'insight_busiest_day':
        return [
          t('insight_busiest_title', { day: formatDay(String(v.day), lang, true) }),
          t('insight_busiest_body', { amount, count: Number(v.count) }),
        ];
      default:
        return [t('insight_first_month_title'), t('insight_first_month_body')];
    }
  };
  const [title, body] = copy();
  return (
    <section
      className={cx(ui.card, styles.insight, styles.s4)}
      style={{ ['--i' as string]: index + 3 }}
    >
      <span className={styles.insightIcon} aria-hidden="true">
        <Icon />
      </span>
      <div>
        <b>{title}</b>
        <p>{body}</p>
      </div>
    </section>
  );
}

/** "About" a number: three significant digits, so a projection doesn't look more exact than it is. */
function roundAbout(minor: number): number {
  if (minor <= 0) return 0;
  const step = 10 ** Math.max(0, Math.floor(Math.log10(minor)) - 2);
  return Math.round(minor / step) * step;
}
