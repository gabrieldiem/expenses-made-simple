import { useState } from 'react';
import { useNavigate } from 'react-router';

import type { Overview } from '../../api/types';
import { Avatar, CategoryTag } from '../../components/Bits';
import { categoryColor, categoryLabel } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import ui from '../../components/ui.module.css';
import { ChartTable } from '../../charts/ChartTable';
import { Donut, DonutLegend, type DonutSegment } from '../../charts/Donut';
import { Heatmap } from '../../charts/Heatmap';
import { StackedMonths } from '../../charts/StackedMonths';
import { WeekBars } from '../../charts/WeekBars';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { daysBetween, formatDay, formatMoney, monthName, weekdayNames } from '../../i18n/format';
import { usePeriod } from '../period';
import styles from './Overview.module.css';
import { useMoney } from './useMoney';

type CardProps = { data: Overview };

function Card({
  title,
  sub,
  className,
  index,
  children,
  right,
}: {
  title: string;
  sub?: string;
  className: string | undefined;
  index: number;
  children: React.ReactNode;
  right?: React.ReactNode;
}) {
  return (
    <section
      className={cx(ui.card, className)}
      style={{ ['--i' as string]: index }}
      aria-label={title}
    >
      <div className={ui.cardHead}>
        <div>
          <h2 className={ui.title}>{title}</h2>
          {sub && <p className={ui.sub}>{sub}</p>}
        </div>
        {right}
      </div>
      {children}
    </section>
  );
}

type PieProps = {
  month: string;
  title: string;
  sub: string;
  index: number;
  segments: DonutSegment[];
  center: string;
  keepEmpty?: boolean;
  onSelect?: (id: string) => void;
};

function PieCard({ month, title, sub, index, segments, center, keepEmpty, onSelect }: PieProps) {
  const { t } = useI18n();
  const [lit, setLit] = useState<string | null>(null);
  const total = segments.reduce((sum, s) => sum + s.value, 0);
  return (
    <section
      className={cx(ui.card, styles.pie, styles.s3)}
      style={{ ['--i' as string]: index }}
      aria-label={title}
    >
      <h2 className={ui.title}>{title}</h2>
      <p className={ui.sub}>{sub}</p>
      <div className={styles.pieBody}>
        <Donut
          segments={segments}
          center={total ? center : t('pie_nothing')}
          caption={title}
          centerLabel={month}
          highlight={lit}
          onHighlight={setLit}
          {...(onSelect ? { onSelect } : {})}
        />
        <DonutLegend
          segments={segments}
          highlight={lit}
          onHighlight={setLit}
          keepEmpty={keepEmpty ?? false}
        />
      </div>
      <ChartTable
        caption={title}
        headers={[title, '%']}
        rows={segments
          .filter((s) => s.value)
          .map((s) => [`${s.label}: ${s.display}`, Math.round((s.value / (total || 1)) * 100)])}
      />
    </section>
  );
}

export function PieCards({ data }: CardProps) {
  const { t, lang, numbers } = useI18n();
  const money = useMoney(data.currency);
  const navigate = useNavigate();
  const totalLabel = money.compact(data.total);
  const currencyColors: Record<string, string> = {
    ARS: 'var(--c1)',
    USD: 'var(--c6)',
    EUR: 'var(--c7)',
    BRL: 'var(--c3)',
  };
  const methods = data.payment_methods.map((s, i) => ({
    id: s.key,
    label: s.label ?? t('pm_none'),
    color: s.key === 'none' ? 'var(--c0)' : `var(--c${[1, 2, 3][i % 3]})`,
    value: s.value,
    display: money.full(s.value),
  }));
  const trustLabels: Record<string, MessageKey> = {
    you: 'trust_slice_you',
    ai: 'trust_slice_ai',
    review: 'trust_slice_review',
  };
  const trustColors: Record<string, string> = {
    you: 'var(--accent)',
    ai: 'var(--accent-soft)',
    review: 'var(--c0)',
  };
  return (
    <>
      <PieCard
        month={monthName(data.month, lang, 'short')}
        index={6}
        title={t('pie_currency_title')}
        sub={t('pie_currency_sub')}
        center={totalLabel}
        segments={data.charged_in.map((s) => ({
          id: s.key,
          label: s.key,
          color: currencyColors[s.key] ?? 'var(--c0)',
          value: s.value,
          display: formatMoney(s.original ?? 0, s.key, numbers),
        }))}
      />
      <PieCard
        month={monthName(data.month, lang, 'short')}
        index={7}
        title={t('pie_card_title')}
        sub={t('pie_card_sub')}
        center={totalLabel}
        segments={methods}
      />
      <PieCard
        month={monthName(data.month, lang, 'short')}
        index={8}
        title={t('pie_fixed_title')}
        sub={t('pie_fixed_sub')}
        keepEmpty
        center={totalLabel}
        segments={data.fixed.map((s) => ({
          id: s.key,
          label: t(s.key === 'recurring' ? 'fixed_recurring' : 'fixed_everyday'),
          color: s.key === 'recurring' ? 'var(--c7)' : 'var(--c3)',
          value: s.value,
          display: money.full(s.value),
        }))}
      />
      <PieCard
        month={monthName(data.month, lang, 'short')}
        index={9}
        title={t('pie_trust_title')}
        sub={t('pie_trust_sub')}
        keepEmpty
        onSelect={(id) => id === 'review' && navigate('/merchants')}
        center={totalLabel}
        segments={data.trust.map((s) => ({
          id: s.key,
          label: t(trustLabels[s.key] ?? 'trust_slice_you'),
          color: trustColors[s.key] ?? 'var(--c0)',
          value: s.value,
          display: money.full(s.value),
        }))}
      />
    </>
  );
}

export function CategoriesCard({ data }: CardProps) {
  const { t, lang } = useI18n();
  const money = useMoney(data.currency);
  const navigate = useNavigate();
  const [lit, setLit] = useState<string | null>(null);
  const shares = data.categories.filter((c) => c.value > 0);
  const max = Math.max(...shares.map((c) => c.value), 1);
  const open = (category: string) =>
    navigate(
      `/transactions?${new URLSearchParams({ ...(data.month !== data.months.at(-1) ? { month: data.month } : {}), category })}`,
    );
  const segments: DonutSegment[] = shares.map((c) => ({
    id: c.category,
    label: categoryLabel(c.category, t),
    color: categoryColor(c.category),
    value: c.value,
    display: money.compact(c.value),
  }));
  const previous = data.previous_month ? monthName(data.previous_month, lang, 'short') : '';
  return (
    <Card
      index={10}
      className={styles.s7}
      title={t('cats_title')}
      sub={t('cats_sub', { count: shares.length })}
    >
      <div className={styles.side}>
        <Donut
          segments={segments}
          center={money.compact(data.total)}
          caption={monthName(data.month, lang)}
          size={208}
          thickness={26}
          highlight={lit}
          onHighlight={setLit}
          onSelect={open}
        />
        <div
          className={styles.ranked}
          style={{ height: shares.length * 42 }}
          onMouseLeave={() => setLit(null)}
        >
          {shares.map((c, i) => (
            <button
              key={c.category}
              type="button"
              className={cx(styles.rankRow, c.category === lit && styles.lit)}
              style={{ transform: `translateY(${i * 42}px)` }}
              onMouseEnter={() => setLit(c.category)}
              onFocus={() => setLit(c.category)}
              onClick={() => open(c.category)}
              data-tip={[
                categoryLabel(c.category, t),
                `${t('cats_share')}\t${Math.round((c.value / (data.total || 1)) * 100)}%`,
                previous
                  ? `${t('cats_previous', { month: previous })}\t${money.full(c.previous_value)}`
                  : '',
                t('cats_open'),
              ]
                .filter(Boolean)
                .join('\n')}
            >
              <span className={styles.rankName}>
                <i
                  className="swatch"
                  style={{ background: categoryColor(c.category) }}
                  aria-hidden="true"
                />
                <span className={styles.rankLabel}>{categoryLabel(c.category, t)}</span>
              </span>
              <span>
                <i
                  className={styles.rankBar}
                  style={{
                    width: `${(c.value / max) * 100}%`,
                    background: categoryColor(c.category),
                  }}
                />
              </span>
              <span className={styles.rankValue}>{money.full(c.value)}</span>
            </button>
          ))}
        </div>
      </div>
    </Card>
  );
}

export function HistoryCard({ data }: CardProps) {
  const { t, lang } = useI18n();
  const money = useMoney(data.currency);
  const { setMonth } = usePeriod();
  const ids = Object.keys(
    Object.fromEntries(data.history.flatMap((m) => Object.keys(m.by_category).map((k) => [k, 1]))),
  );
  const order = data.categories
    .map((c) => c.category)
    .concat(ids.filter((id) => !data.categories.some((c) => c.category === id)));
  const columns = data.history.map((m) => ({
    key: m.month,
    label: monthName(m.month, lang, 'short'),
    total: m.total,
    parts: order.map((id) => ({
      id,
      value: m.by_category[id] ?? 0,
      color: categoryColor(id),
      label: categoryLabel(id, t),
    })),
    tip: [
      `${monthName(m.month, lang)} · ${money.full(m.total)}`,
      ...order
        .filter((id) => m.by_category[id])
        .sort((a, b) => (m.by_category[b] ?? 0) - (m.by_category[a] ?? 0))
        .map((id) => `${categoryLabel(id, t)}\t${money.full(m.by_category[id] ?? 0)}`),
    ].join('\n'),
  }));
  return (
    <Card index={11} className={styles.s5} title={t('hist_title')} sub={t('hist_sub')}>
      <StackedMonths
        columns={columns}
        selected={data.month}
        onSelect={(m) => setMonth(m === data.months.at(-1) ? null : m)}
        axisMoney={money.compact}
        caption={t('hist_title')}
      />
      <div className={ui.legend} style={{ marginTop: 12 }}>
        {order.map((id) => (
          <span key={id}>
            <i className="swatch" style={{ background: categoryColor(id) }} />
            {categoryLabel(id, t)}
          </span>
        ))}
      </div>
      <ChartTable
        caption={t('hist_title')}
        headers={['', ...order.map((id) => categoryLabel(id, t))]}
        rows={data.history.map((m) => [
          monthName(m.month, lang),
          ...order.map((id) => money.full(m.by_category[id] ?? 0)),
        ])}
      />
    </Card>
  );
}

export function HeatmapCard({ data }: CardProps) {
  const { t, lang } = useI18n();
  const money = useMoney(data.currency);
  const { setMonth } = usePeriod();
  return (
    <Card index={12} className={styles.s7} title={t('heat_title')} sub={t('heat_sub')}>
      <Heatmap
        days={data.days}
        selectedMonth={data.month}
        monthLabel={(m) => monthName(m, lang, 'short')}
        weekdayLabels={weekdayNames(lang)}
        tip={(d) =>
          `${formatDay(d.day, lang, true)}\n${money.full(d.value)}\t${t('heat_purchases', { count: d.count })}`
        }
        onSelectMonth={(m) => setMonth(m === data.months.at(-1) ? null : m)}
        caption={t('heat_title')}
        less={t('heat_less')}
        more={t('heat_more')}
      />
    </Card>
  );
}

const TOP_SHADES = ['var(--h5)', 'var(--h4)', 'var(--h3)', 'var(--h2)', 'var(--h1)'];

export function TopMerchantsCard({ data }: CardProps) {
  const { t, lang } = useI18n();
  const money = useMoney(data.currency);
  const [lit, setLit] = useState<string | null>(null);
  const segments: DonutSegment[] = [
    ...data.top_merchants.map((m, i) => ({
      id: m.merchant_id,
      label: m.name,
      color: TOP_SHADES[i] ?? 'var(--h1)',
      value: m.value,
      display: money.full(m.value),
    })),
    {
      id: 'others',
      label: t('top_others'),
      color: 'var(--c0)',
      value: data.others,
      display: money.full(data.others),
    },
  ];
  return (
    <Card
      index={13}
      className={styles.s5}
      title={t('top_title')}
      sub={t('top_sub', { month: monthName(data.month, lang) })}
    >
      <div className={styles.side}>
        <Donut
          segments={segments}
          center={money.compact(data.total)}
          caption={monthName(data.month, lang, 'short')}
          size={176}
          thickness={22}
          highlight={lit}
          onHighlight={setLit}
        />
        <DonutLegend segments={segments} highlight={lit} onHighlight={setLit} />
      </div>
    </Card>
  );
}

export function WeekdaysCard({ data }: CardProps) {
  const { t, lang } = useI18n();
  const money = useMoney(data.currency);
  const names = weekdayNames(lang);
  return (
    <Card index={14} className={styles.s5} title={t('week_title')} sub={t('week_sub')}>
      <WeekBars
        caption={t('week_title')}
        format={money.compact}
        values={data.weekdays.map((w) => ({
          label: names[w.weekday] ?? '',
          value: w.average,
          tip: `${names[w.weekday]}\n${money.full(w.average)}\t${t('week_days', { count: w.days })}`,
        }))}
      />
    </Card>
  );
}

export function RecurringCard({ data }: CardProps) {
  const { t, lang, numbers } = useI18n();
  const money = useMoney(data.currency);
  const total = data.recurring.reduce((sum, r) => sum + (r.value ?? 0), 0);
  return (
    <Card
      index={15}
      className={styles.s7}
      title={t('rec_title')}
      sub={t('rec_sub')}
      right={
        <div>
          <p className={styles.recTotal}>{money.full(total)}</p>
          <p className={ui.sub}>{t('rec_per_month')}</p>
        </div>
      }
    >
      {data.recurring.length === 0 ? (
        <p className={ui.empty}>{t('rec_empty')}</p>
      ) : (
        <div className={styles.recurring}>
          {data.recurring.map((r, i) => {
            const days = daysBetween(data.today, r.next_on);
            const converted =
              r.currency !== data.currency && r.value !== null ? ` · ≈ ${money.full(r.value)}` : '';
            return (
              <div key={r.merchant_id} className={styles.recRow} style={{ ['--i' as string]: i }}>
                <Avatar name={r.name} category={r.category} merchantId={r.merchant_id} look={r} />
                <div>
                  <b style={{ fontWeight: 550 }}>{r.name}</b>
                  <small>
                    <CategoryTag category={r.category} /> · {t('rec_day', { day: r.day_of_month })}
                    {converted}
                  </small>
                </div>
                <span className={styles.recWhen}>
                  {t(days === 1 ? 'rec_next_tomorrow' : 'rec_next', {
                    date: formatDay(r.next_on, lang),
                    days,
                  })}
                </span>
                <span className={styles.recAmount}>
                  {formatMoney(r.amount_minor, r.currency, numbers)}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
}
