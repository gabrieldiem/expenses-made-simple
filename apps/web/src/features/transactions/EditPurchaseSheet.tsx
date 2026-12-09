import { Trash2 } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Link } from 'react-router';

import { errorMessageKey } from '../../api/errors';
import {
  useCatalog,
  useChangeTransaction,
  useDeleteTransaction,
  usePaymentMethods,
} from '../../api/hooks';
import type { Transaction, TransactionChanges } from '../../api/types';
import { Button } from '../../components/Button';
import { categoryColor, categoryLabel, categoryOrder } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { Segmented } from '../../components/Segmented';
import { Sheet } from '../../components/Sheet';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import { currencySymbol, formatMoney, parseAmount, todayIso } from '../../i18n/format';
import type { NumberFormat } from '../../i18n/translate';
import styles from './Transactions.module.css';

/** `1234567` → `12345,67` (es-AR) or `12345.67`: what someone would type, without grouping. */
function typedAmount(minor: number, numbers: NumberFormat): string {
  return new Intl.NumberFormat(numbers, {
    minimumFractionDigits: minor % 100 ? 2 : 0,
    maximumFractionDigits: 2,
    useGrouping: false,
  }).format(minor / 100);
}

/** Change one purchase: amount, currency, day, category, what paid and the note. Only what
 * changed is sent. Who it was is merchant memory's: renaming or merging there moves every
 * purchase. */
export function EditPurchaseSheet({ item, onClose }: { item: Transaction; onClose: () => void }) {
  const { t, numbers } = useI18n();
  const toast = useToast();
  const catalog = useCatalog().data;
  const methods = usePaymentMethods().data ?? [];
  const change = useChangeTransaction();
  const remove = useDeleteTransaction();
  const [currency, setCurrency] = useState(item.currency);
  const [amount, setAmount] = useState(typedAmount(item.amount_minor, numbers));
  const [category, setCategory] = useState(item.category);
  const [day, setDay] = useState(item.occurred_on);
  const [method, setMethod] = useState(item.payment_method_id ?? '');
  const [note, setNote] = useState(item.note);
  const [badAmount, setBadAmount] = useState(false);
  const minor = parseAmount(amount, numbers);
  const currencies = [...new Set([item.currency, ...(catalog?.currencies ?? ['ARS', 'USD'])])];

  const changes = (): TransactionChanges => ({
    ...(minor !== item.amount_minor ? { amount_minor: minor } : {}),
    ...(currency !== item.currency ? { currency } : {}),
    ...(day !== item.occurred_on ? { occurred_on: day } : {}),
    ...(category !== item.category ? { category } : {}),
    ...(method !== (item.payment_method_id ?? '') ? { payment_method_id: method || null } : {}),
    ...(note !== item.note ? { note } : {}),
  });

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (minor <= 0) return setBadAmount(true);
    setBadAmount(false);
    const body = changes();
    if (Object.keys(body).length === 0) return onClose();
    change.mutate(
      { id: item.id, ...body },
      {
        onSuccess: () => {
          toast(t('tx_edit_saved'));
          onClose();
        },
      },
    );
  };

  const deleteIt = () => {
    const shown = formatMoney(item.amount_minor, item.currency, numbers);
    if (!window.confirm(t('tx_delete_confirm', { amount: shown, name: item.merchant.name }))) {
      return;
    }
    remove.mutate(item.id, {
      onSuccess: () => {
        toast(t('tx_deleted'));
        onClose();
      },
    });
  };

  const failed = change.error ?? remove.error;
  return (
    <Sheet title={t('tx_edit_title')} onClose={onClose}>
      <form onSubmit={submit} noValidate>
        <p className={styles.editWho}>
          {t('tx_edit_at', { name: item.merchant.name })}
          {item.descriptor && <small>{item.descriptor}</small>}
        </p>
        <div className={cx(styles.amountRow, badAmount && 'shake')}>
          <Segmented
            label={t('add_currency')}
            value={currency}
            onChange={setCurrency}
            options={currencies
              .slice(0, 4)
              .map((c) => ({ value: c, label: `${currencySymbol(c)} ${c}` }))}
          />
          <input
            className={styles.amountInput}
            inputMode="decimal"
            aria-label={t('add_amount')}
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
          />
        </div>
        {badAmount && <p className={styles.problem}>{t('add_need_amount')}</p>}
        <span className={ui.field} id="edit-category">
          {t('add_category')} <small className="muted">{t('tx_edit_category_note')}</small>
        </span>
        <div className={ui.chips} role="radiogroup" aria-labelledby="edit-category">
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
        <div className={styles.two}>
          <div>
            <label className={ui.field} htmlFor="edit-date">
              {t('add_date')}
            </label>
            <input
              id="edit-date"
              className={ui.input}
              type="date"
              max={todayIso()}
              value={day}
              onChange={(event) => setDay(event.target.value)}
            />
          </div>
          <div>
            <label className={ui.field} htmlFor="edit-method">
              {t('add_paid_with')}
            </label>
            <select
              id="edit-method"
              className={ui.input}
              value={method}
              onChange={(event) => setMethod(event.target.value)}
            >
              <option value="">{t('pm_none')}</option>
              {methods.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>
        </div>
        <label className={ui.field} htmlFor="edit-note">
          {t('add_note')}
        </label>
        <input
          id="edit-note"
          className={ui.input}
          maxLength={200}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
        <p className={styles.editHint}>
          {t('tx_edit_merchant_hint')} <Link to="/merchants">{t('tx_edit_memory_link')}</Link>
        </p>
        {failed && (
          <p className={styles.problem} role="alert">
            {t(errorMessageKey(failed))}
          </p>
        )}
        <div className={styles.sheetFoot}>
          <Button icon={Trash2} onClick={deleteIt} disabled={remove.isPending}>
            {t('tx_delete')}
          </Button>
          <span className={styles.spacer} />
          <Button onClick={onClose}>{t('cancel')}</Button>
          <Button type="submit" variant="primary" disabled={change.isPending}>
            {t('tx_edit_save')}
          </Button>
        </div>
      </form>
    </Sheet>
  );
}
