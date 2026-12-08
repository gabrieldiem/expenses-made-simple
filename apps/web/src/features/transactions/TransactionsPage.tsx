import { Search, Trash2 } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router';

import { useChangeTransaction, useDeleteTransaction, useTransactions } from '../../api/hooks';
import type { Transaction, TransactionList } from '../../api/types';
import { Avatar, TrustBadge } from '../../components/Bits';
import { categoryColor, categoryLabel, categoryOrder } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { QueryState } from '../../components/QueryState';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import { formatDay, formatMoney, monthName } from '../../i18n/format';
import { usePeriod } from '../period';
import styles from './Transactions.module.css';

export function TransactionsPage() {
  const { month, currency } = usePeriod();
  const query = useTransactions(month, currency);
  return (
    <QueryState query={query} rows={8}>
      {(data) => <TransactionsView data={data} />}
    </QueryState>
  );
}

function TransactionsView({ data }: { data: TransactionList }) {
  const { t, lang, numbers } = useI18n();
  const [params, setParams] = useSearchParams();
  const [text, setText] = useState('');
  const category = params.get('category') ?? 'all';

  const counts = useMemo(() => {
    const out: Record<string, number> = {};
    for (const item of data.items) out[item.category] = (out[item.category] ?? 0) + 1;
    return out;
  }, [data.items]);
  const query = text.trim().toLowerCase();
  const rows = data.items.filter(
    (item) =>
      (category === 'all' || item.category === category) &&
      (!query ||
        [item.merchant.name, item.descriptor ?? '', item.note]
          .join(' ')
          .toLowerCase()
          .includes(query)),
  );
  const total = rows.reduce((sum, item) => sum + (item.value ?? 0), 0);
  const chips = ['all', ...categoryOrder(), 'unsorted'].filter(
    (id) => id === 'all' || counts[id] || id === category,
  );

  const pick = (id: string) =>
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      if (id === 'all') next.delete('category');
      else next.set('category', id);
      return next;
    });

  return (
    <>
      <div className={styles.toolbar}>
        <label className={styles.search}>
          <Search aria-hidden="true" />
          <input
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder={t('tx_search')}
            aria-label={t('tx_search')}
          />
        </label>
        <div className={ui.chips} role="radiogroup" aria-label={t('tx_head_category')}>
          {chips.map((id) => (
            <button
              key={id}
              type="button"
              role="radio"
              aria-checked={id === category}
              className={cx(ui.chip, id === category && ui.chipOn)}
              onClick={() => pick(id)}
            >
              {id !== 'all' && (
                <i
                  className="swatch"
                  style={{ background: categoryColor(id) }}
                  aria-hidden="true"
                />
              )}
              {id === 'all' ? t('tx_all') : categoryLabel(id, t)}
            </button>
          ))}
        </div>
      </div>
      <p className={styles.summary} aria-live="polite">
        {t('tx_count', {
          count: rows.length,
          total: formatMoney(total, data.currency, numbers),
          month: `${monthName(data.month, lang)} ${data.month.slice(0, 4)}`,
        })}
      </p>
      <div className={cx(ui.card, styles.table)} role="table" aria-label={t('nav_transactions')}>
        <div className={styles.head} role="row">
          <span role="columnheader">{t('tx_head_date')}</span>
          <span role="columnheader">{t('tx_head_merchant')}</span>
          <span role="columnheader">{t('tx_head_category')}</span>
          <span role="columnheader">{t('tx_head_source')}</span>
          <span role="columnheader" className={styles.amount}>
            {t('tx_head_amount')}
          </span>
          <span />
        </div>
        {rows.length === 0 ? (
          <p className={ui.empty}>{t('tx_empty')}</p>
        ) : (
          rows.map((item, i) => (
            <Row key={item.id} item={item} index={i} currency={data.currency} />
          ))
        )}
      </div>
    </>
  );
}

function Row({ item, index, currency }: { item: Transaction; index: number; currency: string }) {
  const { t, lang, numbers } = useI18n();
  const toast = useToast();
  const change = useChangeTransaction();
  const remove = useDeleteTransaction();
  const amount = formatMoney(item.amount_minor, item.currency, numbers);
  const sub = item.descriptor ?? item.note;
  return (
    <div className={styles.row} role="row" style={{ ['--i' as string]: index }}>
      <span className={styles.date} role="cell">
        {formatDay(item.occurred_on, lang)}
      </span>
      <span className={styles.who} role="cell">
        <Avatar
          name={item.merchant.name}
          category={item.category}
          merchantId={item.merchant.id}
          look={item.merchant}
        />
        <div>
          <b>{item.merchant.name}</b>
          {sub && <small>{sub}</small>}
        </div>
      </span>
      <span role="cell">
        <select
          className={styles.categorySelect}
          aria-label={t('tx_change_category')}
          value={item.category}
          onChange={(event) =>
            change.mutate(
              { id: item.id, category: event.target.value },
              { onSuccess: () => toast(t('tx_category_changed')) },
            )
          }
        >
          {item.category === 'unsorted' && <option value="unsorted">{t('cat_unsorted')}</option>}
          {categoryOrder().map((id) => (
            <option key={id} value={id}>
              {categoryLabel(id, t)}
            </option>
          ))}
        </select>
      </span>
      <span role="cell">
        <TrustBadge
          trust={item.trust}
          confidence={item.merchant.confidence}
          manual={item.source === 'manual'}
        />
      </span>
      <span className={styles.amount} role="cell">
        {amount}
        {item.currency !== currency && item.value !== null && (
          <small>≈ {formatMoney(item.value, currency, numbers)}</small>
        )}
      </span>
      <span role="cell">
        <button
          type="button"
          className={styles.iconButton}
          aria-label={t('tx_delete')}
          onClick={() => {
            if (window.confirm(t('tx_delete_confirm', { amount, name: item.merchant.name }))) {
              remove.mutate(item.id, { onSuccess: () => toast(t('tx_deleted')) });
            }
          }}
        >
          <Trash2 aria-hidden="true" />
        </button>
      </span>
    </div>
  );
}
