import { useCallback } from 'react';

import { useI18n } from '../../i18n/context';
import { formatMoney } from '../../i18n/format';

/** Money formatters for one currency, written the profile's way. */
export function useMoney(currency: string) {
  const { numbers } = useI18n();
  const full = useCallback(
    (minor: number) => formatMoney(minor, currency, numbers),
    [currency, numbers],
  );
  const compact = useCallback(
    (minor: number) => formatMoney(minor, currency, numbers, { compact: true }),
    [currency, numbers],
  );
  const cents = useCallback(
    (minor: number) => formatMoney(minor, currency, numbers, { cents: true }),
    [currency, numbers],
  );
  return { full, compact, cents };
}
