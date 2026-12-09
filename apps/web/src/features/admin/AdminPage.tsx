import { useState } from 'react';

import { useAdminUsage, useMe } from '../../api/hooks';
import type { AdminUsage, Spender, UsageTotals } from '../../api/types';
import { ChartTable } from '../../charts/ChartTable';
import { Donut, DonutLegend, type DonutSegment } from '../../charts/Donut';
import { StackedMonths, type StackedColumn } from '../../charts/StackedMonths';
import { cx } from '../../components/cx';
import { QueryState } from '../../components/QueryState';
import { useMediaQuery } from '../../components/useMediaQuery';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { formatUsdCost, monthName, usdAmount } from '../../i18n/format';
import { LOCALES } from '../../i18n/translate';
import { NotFoundPage } from '../NotFoundPage';
import styles from './Admin.module.css';

const JOBS = ['reading', 'merchants', 'assistant'] as const;
const JOB_KEYS: Record<string, MessageKey> = {
  reading: 'usage_job_reading',
  merchants: 'usage_job_merchants',
  assistant: 'usage_job_assistant',
};

/** The eight series slots in a fixed order; anything past them is the neutral one rather than
 * a ninth color. */
const slot = (i: number) => (i < 8 ? `var(--c${i + 1})` : 'var(--c0)');

type I18n = ReturnType<typeof useI18n>;

/** `Server key …9876`, or the source alone for calls from before keys were told apart. */
function keyLabel(source: string, hint: string | null, t: I18n['t']): string {
  const owner = t(source === 'server' ? 'adm_key_server' : 'adm_key_yours');
  return hint ? `${owner} …${hint}` : `${owner} · ${t('adm_key_untracked')}`;
}

/** Parts of a donut, colored by a stable order (the id), so a part keeps its color when the
 * ranking changes. */
function segmentsOf(
  items: { id: string; label: string; totals: UsageTotals }[],
  numbers: I18n['numbers'],
): DonutSegment[] {
  const order = [...items].map((item) => item.id).sort();
  return items.map((item) => ({
    id: item.id,
    label: item.label,
    color: slot(order.indexOf(item.id)),
    value: Number(item.totals.cost_usd),
    display: formatUsdCost(item.totals.cost_usd, numbers),
  }));
}

function Tile({ label, value, note }: { label: MessageKey; value: string; note: string }) {
  const { t } = useI18n();
  return (
    <div className={cx(ui.card, styles.tile)}>
      <span className={styles.tileLabel}>{t(label)}</span>
      <b className={styles.tileValue}>{value}</b>
      <span className={styles.tileNote}>{note}</span>
    </div>
  );
}

function Tiles({ usage }: { usage: AdminUsage }) {
  const { t, n, numbers } = useI18n();
  return (
    <div className={styles.tiles}>
      <Tile
        label="usage_this_month"
        value={formatUsdCost(usage.this_month.cost_usd, numbers)}
        note={t('usage_calls', { count: n(usage.this_month.calls) })}
      />
      <Tile
        label="adm_all_time"
        value={formatUsdCost(usage.all_time.cost_usd, numbers)}
        note={t('usage_calls', { count: n(usage.all_time.calls) })}
      />
      <Tile
        label="adm_tokens_month"
        value={n(usage.this_month.input_tokens)}
        note={t('adm_tokens_out', { count: n(usage.this_month.output_tokens) })}
      />
      <Tile
        label="adm_accounts"
        value={n(usage.accounts)}
        note={t('adm_spending', { count: n(usage.people.length) })}
      />
    </div>
  );
}

function Months({ usage }: { usage: AdminUsage }) {
  const { t, lang, numbers } = useI18n();
  // Twelve columns don't fit their totals on a phone: the last six do.
  const wide = useMediaQuery('(min-width: 960px)');
  const months = wide ? usage.months : usage.months.slice(-6);
  const last = months.at(-1)?.month ?? '';
  const [selected, setSelected] = useState(last);
  const columns: StackedColumn[] = months.map((m) => ({
    key: m.month,
    label: monthName(m.month, lang, 'short'),
    total: Number(m.totals.cost_usd),
    parts: JOBS.map((job, i) => ({
      id: job,
      value: Number(m.by_job[job]?.cost_usd ?? 0),
      color: slot(i),
      label: t(JOB_KEYS[job] ?? 'usage_job_reading'),
    })),
    tip: [
      `${monthName(m.month, lang)} · ${formatUsdCost(m.totals.cost_usd, numbers)}`,
      ...JOBS.filter((job) => m.by_job[job]).map(
        (job) =>
          `${t(JOB_KEYS[job] ?? 'usage_job_reading')}\t${formatUsdCost(m.by_job[job]?.cost_usd ?? '0', numbers)}`,
      ),
    ].join('\n'),
  }));
  return (
    <section className={cx(ui.card, styles.wide)} aria-label={t('adm_months')}>
      <h2 className={ui.title}>{t('adm_months')}</h2>
      <p className={ui.sub}>{t('adm_months_sub')}</p>
      <StackedMonths
        columns={columns}
        selected={selected}
        onSelect={setSelected}
        axisMoney={(v) => usdAmount(v >= 0.1 ? v.toFixed(2) : String(v), numbers)}
        caption={t('adm_months')}
      />
      <div className={ui.legend} style={{ marginTop: 12 }}>
        {JOBS.map((job, i) => (
          <span key={job}>
            <i className="swatch" style={{ background: slot(i) }} />
            {t(JOB_KEYS[job] ?? 'usage_job_reading')}
          </span>
        ))}
      </div>
      <ChartTable
        caption={t('adm_months')}
        headers={['', ...JOBS.map((job) => t(JOB_KEYS[job] ?? 'usage_job_reading'))]}
        rows={usage.months.map((m) => [
          monthName(m.month, lang),
          ...JOBS.map((job) => formatUsdCost(m.by_job[job]?.cost_usd ?? '0', numbers)),
        ])}
      />
    </section>
  );
}

function Pie({
  title,
  sub,
  segments,
}: {
  title: MessageKey;
  sub: MessageKey;
  segments: DonutSegment[];
}) {
  const { t, numbers } = useI18n();
  const [lit, setLit] = useState<string | null>(null);
  const total = segments.reduce((sum, s) => sum + s.value, 0);
  return (
    <section className={cx(ui.card, styles.half)} aria-label={t(title)}>
      <h2 className={ui.title}>{t(title)}</h2>
      <p className={ui.sub}>{t(sub)}</p>
      <div className={styles.pieBody}>
        <Donut
          segments={segments}
          center={total ? formatUsdCost(String(total), numbers) : t('pie_nothing')}
          caption={t(title)}
          centerLabel={t('adm_all_time')}
          highlight={lit}
          onHighlight={setLit}
        />
        <DonutLegend segments={segments} highlight={lit} onHighlight={setLit} />
      </div>
      <ChartTable
        caption={t(title)}
        headers={[t(title), 'US$']}
        rows={segments.map((s) => [s.label, s.display])}
      />
    </section>
  );
}

function SpenderTable({
  title,
  sub,
  rows,
}: {
  title: MessageKey;
  sub: MessageKey;
  rows: { id: string; name: string; people?: number; s: Spender }[];
}) {
  const { t, n, lang, numbers } = useI18n();
  const when = (at: string | null) =>
    at ? new Date(at).toLocaleDateString(LOCALES[lang], { day: 'numeric', month: 'short' }) : '—';
  return (
    <section className={cx(ui.card, styles.wide)} aria-label={t(title)}>
      <h2 className={ui.title}>{t(title)}</h2>
      <p className={ui.sub}>{t(sub)}</p>
      <div className={styles.scroll}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th scope="col">{t(title)}</th>
              {rows.some((r) => r.people !== undefined) && <th scope="col">{t('adm_people')}</th>}
              <th scope="col">{t('adm_calls')}</th>
              <th scope="col">{t('usage_this_month')}</th>
              <th scope="col">{t('adm_all_time')}</th>
              <th scope="col">{t('adm_last_call')}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ id, name, people, s }) => (
              <tr key={id}>
                <th scope="row">{name}</th>
                {people !== undefined && <td className="num">{n(people)}</td>}
                <td className="num">{n(s.totals.calls)}</td>
                <td className="num">{formatUsdCost(s.this_month.cost_usd, numbers)}</td>
                <td className="num">{formatUsdCost(s.totals.cost_usd, numbers)}</td>
                <td className="num">{when(s.last_call)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Recent({ usage }: { usage: AdminUsage }) {
  const { t, n, lang, numbers } = useI18n();
  const at = (iso: string) =>
    new Date(iso).toLocaleString(LOCALES[lang], { dateStyle: 'short', timeStyle: 'short' });
  return (
    <section className={cx(ui.card, styles.wide)} aria-label={t('adm_recent')}>
      <h2 className={ui.title}>{t('adm_recent')}</h2>
      <p className={ui.sub}>{t('adm_recent_sub')}</p>
      <div className={styles.scroll}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th scope="col">{t('adm_when')}</th>
              <th scope="col">{t('adm_person')}</th>
              <th scope="col">{t('adm_job')}</th>
              <th scope="col">{t('adm_model')}</th>
              <th scope="col">{t('adm_key')}</th>
              <th scope="col">{t('adm_tokens')}</th>
              <th scope="col">US$</th>
            </tr>
          </thead>
          <tbody>
            {usage.recent.map((call, i) => (
              <tr key={i}>
                <td className="num">{at(call.at)}</td>
                <th scope="row">{call.email}</th>
                <td>{t(JOB_KEYS[call.job] ?? 'usage_job_reading')}</td>
                <td>{call.model}</td>
                <td>{keyLabel(call.key_source, call.key_hint, t)}</td>
                <td className="num">
                  {n(call.input_tokens)} / {n(call.output_tokens)}
                </td>
                <td className="num">{formatUsdCost(call.cost_usd, numbers)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Backoffice({ usage }: { usage: AdminUsage }) {
  const { t, numbers } = useI18n();
  if (usage.all_time.calls === 0) {
    return <p className={ui.empty}>{t('adm_empty')}</p>;
  }
  const keys = usage.keys.map((k) => ({
    id: `${k.source}:${k.id}`,
    name: keyLabel(k.source, k.label, t),
    s: k,
  }));
  const models = Object.entries(usage.by_model).map(([id, totals]) => ({ id, label: id, totals }));
  return (
    <div className={styles.grid}>
      <Tiles usage={usage} />
      <Months usage={usage} />
      <Pie
        title="adm_by_key"
        sub="adm_by_key_sub"
        segments={segmentsOf(
          keys.map((k) => ({ id: k.id, label: k.name, totals: k.s.totals })),
          numbers,
        )}
      />
      <Pie title="adm_by_model" sub="adm_by_model_sub" segments={segmentsOf(models, numbers)} />
      <SpenderTable
        title="adm_people_title"
        sub="adm_people_sub"
        rows={usage.people.map((p) => ({ id: p.id, name: p.label, s: p }))}
      />
      <SpenderTable
        title="adm_keys_title"
        sub="adm_keys_sub"
        rows={keys.map((k) => ({ ...k, people: k.s.people }))}
      />
      <Recent usage={usage} />
    </div>
  );
}

/** The backoffice: what the AI cost the whole server, by month, key, model and person. Only
 * for admins; anyone else sees the page that isn't there. */
export function AdminPage() {
  const me = useMe().data;
  if (!me?.is_admin) return <NotFoundPage />;
  return <AdminData />;
}

function AdminData() {
  const query = useAdminUsage();
  return <QueryState query={query}>{(usage) => <Backoffice usage={usage} />}</QueryState>;
}
