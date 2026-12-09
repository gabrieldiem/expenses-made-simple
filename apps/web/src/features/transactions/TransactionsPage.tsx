import { Pencil, Search, Trash2, X } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router';

import {
  useChangeTransaction,
  useChangeTransactions,
  useDeleteTransaction,
  useDeleteTransactions,
  usePaymentMethods,
  useTransactions,
} from '../../api/hooks';
import type { PaymentMethod, Transaction, TransactionList } from '../../api/types';
import { Avatar, TrustBadge } from '../../components/Bits';
import { Button } from '../../components/Button';
import { categoryColor, categoryLabel, categoryOrder } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { QueryState } from '../../components/QueryState';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import { formatDay, formatMoney, monthName } from '../../i18n/format';
import { usePeriod } from '../period';
import { EditPurchaseSheet } from './EditPurchaseSheet';
import styles from './Transactions.module.css';

const ANY = 'any';
const NO_CARD = 'none';

export function TransactionsPage() {
  const { month, currency } = usePeriod();
  const query = useTransactions(month, currency);
  return (
    <QueryState query={query} rows={8}>
      {(data) => <TransactionsView data={data} />}
    </QueryState>
  );
}

function useFilters(data: TransactionList) {
  const [params, setParams] = useSearchParams();
  const [text, setText] = useState('');
  const category = params.get('category') ?? 'all';
  const card = params.get('card') ?? ANY;
  const query = text.trim().toLowerCase();
  const rows = data.items.filter(
    (item) =>
      (category === 'all' || item.category === category) &&
      (card === ANY || (item.payment_method_id ?? NO_CARD) === card) &&
      (!query ||
        [item.merchant.name, item.descriptor ?? '', item.note]
          .join(' ')
          .toLowerCase()
          .includes(query)),
  );
  const set = (key: string, value: string, none: string) =>
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      if (value === none) next.delete(key);
      else next.set(key, value);
      return next;
    });
  return {
    rows,
    text,
    setText,
    category,
    pickCategory: (id: string) => set('category', id, 'all'),
    card,
    pickCard: (id: string) => set('card', id, ANY),
  };
}

function TransactionsView({ data }: { data: TransactionList }) {
  const { t, lang, numbers } = useI18n();
  const methods = usePaymentMethods().data ?? [];
  const filters = useFilters(data);
  const { rows } = filters;
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState<Transaction | null>(null);
  // Only what's on screen can be chosen: a filter that hides a row also lets go of it.
  const selected = rows.filter((r) => chosen.has(r.id)).map((r) => r.id);
  const everyone = rows.length > 0 && selected.length === rows.length;

  const counts = useMemo(() => {
    const out: Record<string, number> = {};
    for (const item of data.items) out[item.category] = (out[item.category] ?? 0) + 1;
    return out;
  }, [data.items]);
  const total = rows.reduce((sum, item) => sum + (item.value ?? 0), 0);
  const chips = ['all', ...categoryOrder(), 'unsorted'].filter(
    (id) => id === 'all' || counts[id] || id === filters.category,
  );
  const toggle = (id: string) =>
    setChosen((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const period = data.month
    ? `${monthName(data.month, lang)} ${data.month.slice(0, 4)}`
    : t('tx_all_months');

  return (
    <>
      <div className={styles.toolbar}>
        <label className={styles.search}>
          <Search aria-hidden="true" />
          <input
            value={filters.text}
            onChange={(event) => filters.setText(event.target.value)}
            placeholder={t('tx_search')}
            aria-label={t('tx_search')}
          />
        </label>
        <select
          className={cx(ui.input, styles.cardFilter)}
          aria-label={t('tx_card_filter')}
          value={filters.card}
          onChange={(event) => filters.pickCard(event.target.value)}
        >
          <option value={ANY}>{t('tx_card_any')}</option>
          <option value={NO_CARD}>{t('tx_card_none')}</option>
          {methods.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
        <div className={ui.chips} role="radiogroup" aria-label={t('tx_head_category')}>
          {chips.map((id) => (
            <button
              key={id}
              type="button"
              role="radio"
              aria-checked={id === filters.category}
              className={cx(ui.chip, id === filters.category && ui.chipOn)}
              onClick={() => filters.pickCategory(id)}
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
          month: period,
        })}
      </p>
      <div className={cx(ui.card, styles.table)} role="table" aria-label={t('nav_transactions')}>
        <div className={styles.head} role="row">
          <span role="columnheader">
            <input
              type="checkbox"
              className={styles.check}
              aria-label={t('tx_select_all')}
              checked={everyone}
              ref={(box) => {
                if (box) box.indeterminate = selected.length > 0 && !everyone;
              }}
              onChange={() => setChosen(everyone ? new Set() : new Set(rows.map((r) => r.id)))}
            />
          </span>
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
            <Row
              key={item.id}
              item={item}
              index={i}
              currency={data.currency}
              withYear={data.month === null}
              selected={chosen.has(item.id)}
              onToggle={() => toggle(item.id)}
              onEdit={() => setEditing(item)}
            />
          ))
        )}
      </div>
      {selected.length > 0 && (
        <BulkBar ids={selected} methods={methods} onDone={() => setChosen(new Set())} />
      )}
      {editing && <EditPurchaseSheet item={editing} onClose={() => setEditing(null)} />}
    </>
  );
}

/** What to do with every chosen purchase at once: what paid, the category, or delete them. */
function BulkBar({
  ids,
  methods,
  onDone,
}: {
  ids: string[];
  methods: PaymentMethod[];
  onDone: () => void;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const change = useChangeTransactions();
  const remove = useDeleteTransactions();
  const busy = change.isPending || remove.isPending;
  const done = (message: string) => {
    toast(message);
    onDone();
  };
  const setCard = (value: string) =>
    change.mutate(
      { ids, payment_method_id: value === NO_CARD ? null : value },
      {
        onSuccess: ({ count }) =>
          done(t(value === NO_CARD ? 'tx_bulk_card_cleared' : 'tx_bulk_card_done', { count })),
      },
    );
  const setCategory = (value: string) =>
    change.mutate(
      { ids, category: value },
      { onSuccess: ({ count }) => done(t('tx_bulk_category_done', { count })) },
    );
  const deleteAll = () => {
    if (!window.confirm(t('tx_bulk_delete_confirm', { count: ids.length }))) return;
    remove.mutate(ids, { onSuccess: ({ count }) => done(t('tx_bulk_deleted', { count })) });
  };

  return (
    <div className={styles.bulk} role="region" aria-label={t('tx_selected', { count: ids.length })}>
      <b className={styles.bulkCount}>{t('tx_selected', { count: ids.length })}</b>
      <select
        className={ui.input}
        aria-label={t('tx_bulk_card')}
        value=""
        disabled={busy}
        onChange={(event) => setCard(event.target.value)}
      >
        <option value="" disabled>
          {t('tx_bulk_card')}
        </option>
        {methods.map((m) => (
          <option key={m.id} value={m.id}>
            {m.name}
          </option>
        ))}
        <option value={NO_CARD}>{t('pm_none')}</option>
      </select>
      <select
        className={ui.input}
        aria-label={t('tx_bulk_category')}
        value=""
        disabled={busy}
        onChange={(event) => setCategory(event.target.value)}
      >
        <option value="" disabled>
          {t('tx_bulk_category')}
        </option>
        {categoryOrder().map((id) => (
          <option key={id} value={id}>
            {categoryLabel(id, t)}
          </option>
        ))}
      </select>
      <Button icon={Trash2} size="small" disabled={busy} onClick={deleteAll}>
        {t('tx_bulk_delete')}
      </Button>
      <button
        type="button"
        className={styles.iconButton}
        aria-label={t('tx_bulk_clear')}
        onClick={onDone}
      >
        <X aria-hidden="true" />
      </button>
    </div>
  );
}

type RowProps = {
  item: Transaction;
  index: number;
  currency: string;
  withYear: boolean;
  selected: boolean;
  onToggle: () => void;
  onEdit: () => void;
};

function Row({ item, index, currency, withYear, selected, onToggle, onEdit }: RowProps) {
  const { t, lang, numbers } = useI18n();
  const toast = useToast();
  const change = useChangeTransaction();
  const remove = useDeleteTransaction();
  const amount = formatMoney(item.amount_minor, item.currency, numbers);
  const sub = item.descriptor ?? item.note;
  return (
    <div
      className={cx(styles.row, selected && styles.rowOn)}
      role="row"
      style={{ ['--i' as string]: index }}
    >
      <span role="cell">
        <input
          type="checkbox"
          className={styles.check}
          aria-label={t('tx_select', { name: item.merchant.name, amount })}
          checked={selected}
          onChange={onToggle}
        />
      </span>
      <span className={styles.date} role="cell">
        {formatDay(item.occurred_on, lang)}
        {withYear && <small>{item.occurred_on.slice(0, 4)}</small>}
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
      <span className={styles.rowActions} role="cell">
        <button
          type="button"
          className={styles.iconButton}
          aria-label={t('tx_edit', { name: item.merchant.name })}
          onClick={onEdit}
        >
          <Pencil aria-hidden="true" />
        </button>
        <button
          type="button"
          className={cx(styles.iconButton, styles.deleteButton)}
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
