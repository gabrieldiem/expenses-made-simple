import { Check, Pencil } from 'lucide-react';
import { useState, type FormEvent } from 'react';

import { useConfirmMerchant, useMemory } from '../../api/hooks';
import type { Memory, Merchant } from '../../api/types';
import { Avatar, CategoryTag, TrustBadge } from '../../components/Bits';
import { Button } from '../../components/Button';
import { categoryColor, categoryLabel, categoryOrder } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { QueryState } from '../../components/QueryState';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import { formatMoney } from '../../i18n/format';
import { MerchantSheet } from './MerchantSheet';
import styles from './Merchants.module.css';

/** `FARMACITY 215 · FARMACITY SUC 98 · +2`: how the bank printed it, a couple of ways. */
export function DescriptorLine({ merchant }: { merchant: Merchant }) {
  const { t } = useI18n();
  const shown = merchant.descriptors.slice(0, 2);
  const more = merchant.descriptors.length - shown.length;
  if (shown.length === 0) return <small className={styles.descriptors}>{t('mer_typed')}</small>;
  return (
    <small className={styles.descriptors}>
      {shown.map((d) => (
        <code key={d.id}>{d.descriptor}</code>
      ))}
      {more > 0 && <span>{t('mer_more', { count: more })}</span>}
    </small>
  );
}

export function MerchantsPage() {
  const query = useMemory();
  return (
    <QueryState query={query} rows={6}>
      {(data) => <MemoryView data={data} />}
    </QueryState>
  );
}

function MemoryView({ data }: { data: Memory }) {
  const { t, numbers } = useI18n();
  const [editing, setEditing] = useState<string | null>(null);
  const all = [...data.review, ...data.known];
  const open = all.find((m) => m.id === editing) ?? null;
  const how = [
    ['mer_how1_title', 'mer_how1_body'],
    ['mer_how2_title', 'mer_how2_body'],
    ['mer_how3_title', 'mer_how3_body'],
  ] as const;
  return (
    <>
      <p className="muted" style={{ marginBottom: 14 }}>
        {t('mer_sub')}
      </p>
      <div className={styles.how}>
        {how.map(([title, body], i) => (
          <section
            key={title}
            className={cx(ui.card, styles.howCard)}
            style={{ ['--i' as string]: i }}
          >
            <span className={styles.n}>{i + 1}</span>
            <div>
              <h3 className={ui.title}>{t(title)}</h3>
              <p>{t(body)}</p>
            </div>
          </section>
        ))}
      </div>
      <div className={styles.section}>
        <h2>{t('mer_review_title')}</h2>
        {data.review.length > 0 && (
          <span className="muted">
            {t('mer_review_count', { count: data.review.length, pct: data.ask_below })}
          </span>
        )}
      </div>
      <div className={styles.queue}>
        {data.review.length === 0 ? (
          <p className={cx(ui.card, ui.empty)} style={{ gridColumn: '1 / -1' }}>
            {t('mer_caught_up')}
          </p>
        ) : (
          data.review.map((merchant, i) => (
            <ReviewCard key={merchant.id} merchant={merchant} index={i} currency={data.currency} />
          ))
        )}
      </div>
      <div className={styles.section}>
        <h2>{t('mer_known_title')}</h2>
        <span className="muted">{t('mer_known_count', { count: data.known.length })}</span>
      </div>
      <div className={cx(ui.card, styles.table)} role="table" aria-label={t('mer_known_title')}>
        <div className={styles.head} role="row">
          <span role="columnheader">{t('mer_head_means')}</span>
          <span role="columnheader">{t('tx_head_category')}</span>
          <span role="columnheader">{t('tx_head_source')}</span>
          <span role="columnheader" className={styles.right}>
            {t('mer_head_purchases')}
          </span>
          <span role="columnheader" className={styles.right}>
            {t('mer_head_total')}
          </span>
          <span role="columnheader" className="sr-only">
            {t('mer_edit')}
          </span>
        </div>
        {data.known.map((m, i) => (
          <div key={m.id} className={styles.row} role="row" style={{ ['--i' as string]: i }}>
            <span role="cell" className={styles.who}>
              <Avatar name={m.name} category={m.category} merchantId={m.id} look={m} />
              <span>
                <b>{m.name}</b>
                <DescriptorLine merchant={m} />
              </span>
            </span>
            <span role="cell">
              <CategoryTag category={m.status === 'unknown' ? 'unsorted' : m.category} />
            </span>
            <span role="cell">
              <TrustBadge trust={m.trust} confidence={m.confidence} />
            </span>
            <span role="cell" className={styles.right}>
              {m.purchases}
            </span>
            <span role="cell" className={styles.right}>
              {formatMoney(m.total, data.currency, numbers)}
            </span>
            <span role="cell">
              <button
                type="button"
                className={styles.edit}
                aria-label={t('mer_edit_name', { name: m.name })}
                onClick={() => setEditing(m.id)}
              >
                <Pencil aria-hidden="true" />
              </button>
            </span>
          </div>
        ))}
      </div>
      {open && (
        <MerchantSheet
          merchant={open}
          others={all.filter((m) => m.id !== open.id)}
          onClose={() => setEditing(null)}
        />
      )}
    </>
  );
}

function ReviewCard({
  merchant,
  index,
  currency,
}: {
  merchant: Merchant;
  index: number;
  currency: string;
}) {
  const { t, numbers } = useI18n();
  const toast = useToast();
  const confirm = useConfirmMerchant();
  const [name, setName] = useState(merchant.name);
  const [category, setCategory] = useState(
    merchant.category === 'unsorted' ? 'shopping' : merchant.category,
  );
  const [learned, setLearned] = useState(false);
  const circumference = 2 * Math.PI * 7;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const finalName = name.trim() || merchant.name;
    setLearned(true);
    confirm.mutate(
      { id: merchant.id, name: finalName, category },
      {
        onSuccess: () => toast(t('mer_learned', { name: finalName, count: merchant.purchases })),
        onError: () => setLearned(false),
      },
    );
  };

  return (
    <form
      className={cx(ui.card, styles.review, learned && styles.learned)}
      style={{ ['--i' as string]: index }}
      onSubmit={submit}
      aria-label={merchant.descriptors[0]?.descriptor ?? merchant.name}
    >
      <div className={styles.top}>
        <code className={styles.raw}>{merchant.descriptors[0]?.descriptor ?? merchant.name}</code>
        <span className={styles.confidence}>
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <circle cx="10" cy="10" r="7" stroke="var(--surface-3)" />
            <circle
              cx="10"
              cy="10"
              r="7"
              stroke="var(--accent)"
              strokeLinecap="round"
              strokeDasharray={`${(circumference * merchant.confidence) / 100} ${circumference}`}
            />
          </svg>
          {t('mer_sure', { pct: merchant.confidence })}
        </span>
      </div>
      {merchant.descriptors.length > 1 && (
        <p className={styles.alsoAs}>
          {t('mer_also_as', {
            list: merchant.descriptors
              .slice(1)
              .map((d) => d.descriptor)
              .join(' · '),
          })}
        </p>
      )}
      <p className={styles.why}>{merchant.reason}</p>
      <label className={ui.field} htmlFor={`name-${merchant.id}`}>
        {t('mer_call_it')}
      </label>
      <input
        id={`name-${merchant.id}`}
        className={ui.input}
        style={{ fontWeight: 550 }}
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <span className={ui.field} id={`cat-${merchant.id}`}>
        {t('mer_category')}
      </span>
      <div
        className={cx(ui.chips, styles.chipsSmall)}
        role="radiogroup"
        aria-labelledby={`cat-${merchant.id}`}
      >
        {categoryOrder().map((id) => (
          <button
            key={id}
            type="button"
            role="radio"
            aria-checked={id === category}
            className={cx(ui.chip, id === category && ui.chipOn)}
            onClick={() => setCategory(id)}
          >
            <i className="swatch" style={{ background: categoryColor(id) }} aria-hidden="true" />
            {categoryLabel(id, t)}
          </button>
        ))}
      </div>
      <div className={styles.foot}>
        <span className="muted num" style={{ fontSize: 12.5 }}>
          {t('mer_purchases', {
            count: merchant.purchases,
            total: formatMoney(merchant.total, currency, numbers),
          })}
        </span>
        <Button type="submit" variant="primary" icon={Check} disabled={confirm.isPending}>
          {t('mer_confirm')}
        </Button>
      </div>
    </form>
  );
}
