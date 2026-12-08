import { useMemo, useState, type FormEvent } from 'react';

import { errorMessageKey } from '../../api/errors';
import {
  useAddTransaction,
  useCatalog,
  useMe,
  useMemory,
  usePaymentMethods,
  useRates,
} from '../../api/hooks';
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

/** Type in one purchase: amount and currency first, then where, what and how it was paid. */
export function AddExpenseSheet({ onClose }: { onClose: () => void }) {
  const { t, numbers } = useI18n();
  const toast = useToast();
  const me = useMe().data;
  const catalog = useCatalog().data;
  const methods = usePaymentMethods().data ?? [];
  const rates = useRates().data ?? [];
  const known = useMemory().data;
  const add = useAddTransaction();
  const [currency, setCurrency] = useState(me?.main_currency ?? 'ARS');
  const [amount, setAmount] = useState('');
  const [name, setName] = useState('');
  const [category, setCategory] = useState('groceries');
  const [day, setDay] = useState(todayIso());
  const [method, setMethod] = useState('');
  const [note, setNote] = useState('');
  const [problem, setProblem] = useState<'amount' | 'name' | null>(null);
  const [attempt, setAttempt] = useState(0);

  const names = useMemo(() => [...new Set((known?.known ?? []).map((m) => m.name))], [known]);
  const minor = parseAmount(amount, numbers);
  const hint = conversionHint(minor, currency, day, rates, numbers, t);

  const pickName = (value: string) => {
    setName(value);
    const match = known?.known.find((m) => m.name.toLowerCase() === value.trim().toLowerCase());
    if (match && match.category !== 'unsorted') setCategory(match.category);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setAttempt((n) => n + 1);
    if (minor <= 0) return setProblem('amount');
    if (!name.trim()) return setProblem('name');
    setProblem(null);
    add.mutate(
      {
        occurred_on: day,
        amount_minor: minor,
        currency,
        category,
        merchant_name: name.trim(),
        ...(method ? { payment_method_id: method } : {}),
        note,
      },
      {
        onSuccess: () => {
          toast(
            t('add_done', { amount: formatMoney(minor, currency, numbers), name: name.trim() }),
          );
          onClose();
        },
      },
    );
  };

  return (
    <Sheet title={t('add_title')} onClose={onClose}>
      <form onSubmit={submit} noValidate>
        <div
          className={cx(styles.amountRow, problem === 'amount' && 'shake')}
          key={problem === 'amount' ? attempt : 'amount'}
        >
          <Segmented
            label={t('add_currency')}
            value={currency}
            onChange={setCurrency}
            options={(catalog?.currencies ?? ['ARS', 'USD'])
              .slice(0, 4)
              .map((c) => ({ value: c, label: `${currencySymbol(c)} ${c}` }))}
          />
          <input
            className={styles.amountInput}
            inputMode="decimal"
            placeholder="0"
            aria-label={t('add_amount')}
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            autoFocus
          />
        </div>
        <p className={styles.conversion} aria-live="polite">
          {problem === 'amount' ? t('add_need_amount') : hint}
        </p>
        <label className={ui.field} htmlFor="add-where">
          {t('add_where')}
        </label>
        <input
          id="add-where"
          className={cx(ui.input, problem === 'name' && 'shake')}
          list="add-where-names"
          placeholder={t('add_where_placeholder')}
          value={name}
          onChange={(event) => pickName(event.target.value)}
          aria-invalid={problem === 'name'}
        />
        <datalist id="add-where-names">
          {names.map((n) => (
            <option key={n} value={n} />
          ))}
        </datalist>
        {problem === 'name' && <p className={styles.problem}>{t('add_need_where')}</p>}
        <span className={ui.field} id="add-category">
          {t('add_category')}
        </span>
        <div className={ui.chips} role="radiogroup" aria-labelledby="add-category">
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
            <label className={ui.field} htmlFor="add-date">
              {t('add_date')}
            </label>
            <input
              id="add-date"
              className={ui.input}
              type="date"
              max={todayIso()}
              value={day}
              onChange={(event) => setDay(event.target.value)}
            />
          </div>
          <div>
            <label className={ui.field} htmlFor="add-method">
              {t('add_paid_with')}
            </label>
            <select
              id="add-method"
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
        <label className={ui.field} htmlFor="add-note">
          {t('add_note')}
        </label>
        <input
          id="add-note"
          className={ui.input}
          maxLength={200}
          value={note}
          onChange={(event) => setNote(event.target.value)}
        />
        {add.isError && (
          <p className={styles.problem} role="alert">
            {t(errorMessageKey(add.error))}
          </p>
        )}
        <div className={styles.sheetFoot}>
          <Button onClick={onClose}>{t('cancel')}</Button>
          <Button type="submit" variant="primary" disabled={add.isPending}>
            {t('add_expense')}
          </Button>
        </div>
      </form>
    </Sheet>
  );
}

type RateRow = { month: string; currency: string; per_usd: string };

/** Pesos ↔ dollars at the rate of the purchase's month (or the closest one before it). */
function conversionHint(
  minor: number,
  currency: string,
  day: string,
  rates: RateRow[],
  numbers: NumberFormat,
  t: (key: 'add_conversion', vars: Record<string, string>) => string,
): string {
  if (!minor || !['ARS', 'USD'].includes(currency)) return '';
  const pesos = rates.filter((r) => r.currency === 'ARS');
  const rate = Number(
    (pesos.filter((r) => r.month <= day.slice(0, 7)).at(-1) ?? pesos[0])?.per_usd,
  );
  if (!rate) return '';
  const target = currency === 'ARS' ? 'USD' : 'ARS';
  const converted = currency === 'ARS' ? minor / rate : minor * rate;
  return t('add_conversion', {
    amount: formatMoney(Math.round(converted), target, numbers),
    rate: formatMoney(Math.round(rate * 100), 'ARS', numbers),
  });
}
