/** Money, months and days in the UI language. Money arrives as integer minor units. */
import type { MessageKey } from './en';
import { LOCALES, type Language, type NumberFormat } from './translate';

const SYMBOLS: Record<string, string> = { ARS: '$', USD: 'US$', EUR: '€', BRL: 'R$' };

export function currencySymbol(currency: string): string {
  return SYMBOLS[currency] ?? currency;
}

type MoneyOptions = { cents?: boolean; compact?: boolean };

/** `$ 1.234.567` / `US$ 12,50` (es-AR) or `$ 1,234,567` / `US$ 12.50` (en-US), whatever the UI
 * language. Cents only when asked for, and always for dollars and euros when they have any. */
export function formatMoney(
  minor: number,
  currency: string,
  numbers: NumberFormat,
  { cents, compact }: MoneyOptions = {},
): string {
  const major = minor / 100;
  const symbol = currencySymbol(currency);
  if (compact && Math.abs(major) >= 10_000) {
    const millions = Math.abs(major) >= 1_000_000;
    const value = new Intl.NumberFormat(numbers, {
      maximumFractionDigits: millions ? 1 : 0,
    }).format(millions ? major / 1_000_000 : major / 1_000);
    return `${symbol} ${value} ${millions ? 'M' : 'k'}`;
  }
  const showCents = cents ?? (currency !== 'ARS' && Math.round(minor) % 100 !== 0);
  const value = new Intl.NumberFormat(numbers, {
    minimumFractionDigits: showCents ? 2 : 0,
    maximumFractionDigits: showCents ? 2 : 0,
    useGrouping: 'always',
  }).format(showCents ? major : Math.round(major));
  return `${symbol} ${value}`;
}

/** An AI cost in US dollars, as the api sends it (`0.00420000`) → `0,0042`: tiny amounts keep up
 * to four decimals so they don't read as 0. */
export function usdAmount(text: string, numbers: NumberFormat): string {
  return new Intl.NumberFormat(numbers, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  }).format(Number(text));
}

/** `US$ 0,0042`. */
export function formatUsdCost(text: string, numbers: NumberFormat): string {
  return `US$ ${usdAmount(text, numbers)}`;
}

/** Parse what someone typed as an amount into minor units: `12.500`, `12.500,50`, `42.99`. A
 * lone separator with one or two digits after it is the decimal one; in the profile's own
 * decimal separator (`,` for es-AR) it is decimal whatever follows, unless it repeats. */
export function parseAmount(text: string, numbers: NumberFormat = 'es-AR'): number {
  const cleaned = text.replace(/[^\d.,]/g, '');
  if (!cleaned) return 0;
  const dot = cleaned.lastIndexOf('.');
  const comma = cleaned.lastIndexOf(',');
  const own = numbers === 'es-AR' ? ',' : '.';
  const lone = (sep: string, at: number) =>
    [1, 2].includes(cleaned.length - at - 1) ||
    (sep === own && cleaned.indexOf(sep) === at && cleaned.length - at - 1 !== 3);
  let decimal = '';
  if (dot >= 0 && comma >= 0) decimal = dot > comma ? '.' : ',';
  else if (comma >= 0) decimal = lone(',', comma) ? ',' : '';
  else if (dot >= 0) decimal = lone('.', dot) ? '.' : '';
  const thousands = decimal === '.' ? ',' : decimal === ',' ? '.' : /[.,]/g;
  let normalized = cleaned.split(thousands).join('');
  if (decimal) normalized = normalized.replace(decimal, '.');
  const value = Number(normalized);
  return Number.isFinite(value) ? Math.round(value * 100) : 0;
}

function parseIsoDay(day: string): Date {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(y ?? 1970, (m ?? 1) - 1, d ?? 1);
}

/** `2026-12` → `December` (or `diciembre`). */
export function monthName(month: string, lang: Language, style: 'long' | 'short' = 'long'): string {
  const name = new Intl.DateTimeFormat(LOCALES[lang], { month: style }).format(
    parseIsoDay(`${month}-01`),
  );
  return lang === 'es' && style === 'short' ? name.replace('.', '') : name;
}

export function monthYear(month: string): { year: string } {
  return { year: month.slice(0, 4) };
}

/** `2026-12-05` → `Dec 5` / `5 dic`, with the weekday when asked. */
export function formatDay(day: string, lang: Language, weekday = false): string {
  return new Intl.DateTimeFormat(LOCALES[lang], {
    month: 'short',
    day: 'numeric',
    ...(weekday ? { weekday: 'short' } : {}),
  })
    .format(parseIsoDay(day))
    .replace('.', '');
}

/** Monday-first short weekday names. */
export function weekdayNames(lang: Language): string[] {
  const monday = new Date(2026, 0, 5);
  return Array.from({ length: 7 }, (_, i) =>
    new Intl.DateTimeFormat(LOCALES[lang], { weekday: 'short' })
      .format(new Date(monday.getTime() + i * 86_400_000))
      .replace('.', ''),
  );
}

export function daysBetween(from: string, to: string): number {
  return Math.round((parseIsoDay(to).getTime() - parseIsoDay(from).getTime()) / 86_400_000);
}

export function categoryKey(id: string): MessageKey {
  return `cat_${id}` as MessageKey;
}

export function todayIso(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}
