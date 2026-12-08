import { useCallback } from 'react';

import { useI18n } from '../../i18n/context';
import { formatMoney } from '../../i18n/format';

/** Money formatters for one currency in the UI language. */
export function useMoney(currency: string) {
  const { lang } = useI18n();
  const full = useCallback((minor: number) => formatMoney(minor, currency, lang), [currency, lang]);
  const compact = useCallback(
    (minor: number) => formatMoney(minor, currency, lang, { compact: true }),
    [currency, lang],
  );
  const cents = useCallback(
    (minor: number) => formatMoney(minor, currency, lang, { cents: true }),
    [currency, lang],
  );
  return { full, compact, cents };
}
