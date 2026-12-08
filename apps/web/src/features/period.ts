import { useSearchParams } from 'react-router';

import { useMe } from '../api/hooks';

/**
 * The month and currency the pages show, kept in the URL (?month=2026-11&cur=USD) so a view can
 * be bookmarked or shared. No month means the current one; no currency means the main one.
 */
export function usePeriod() {
  const [params, setParams] = useSearchParams();
  const me = useMe().data;
  const month = params.get('month');
  const currency = params.get('cur') ?? me?.main_currency ?? null;

  const update = (key: string, value: string | null) =>
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous);
        if (value) next.set(key, value);
        else next.delete(key);
        return next;
      },
      { replace: true },
    );

  return {
    month,
    currency,
    setMonth: (value: string | null) => update('month', value),
    setCurrency: (value: string) => update('cur', value === me?.main_currency ? null : value),
  };
}
