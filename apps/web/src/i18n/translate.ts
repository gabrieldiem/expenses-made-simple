import { en, type MessageKey, type Messages } from './en';
import { es } from './es';

export const LANGUAGES = ['en', 'es'] as const;
export type Language = (typeof LANGUAGES)[number];
export type Vars = Record<string, string | number>;

const CATALOGS: Record<Language, Messages> = { en, es };
export const LOCALES: Record<Language, string> = { en: 'en-US', es: 'es-AR' };

/** How numbers are written, apart from the UI language: Argentina writes `1.234,50`. */
export const NUMBER_FORMATS = ['es-AR', 'en-US'] as const;
export type NumberFormat = (typeof NUMBER_FORMATS)[number];

export function isNumberFormat(value: unknown): value is NumberFormat {
  return typeof value === 'string' && (NUMBER_FORMATS as readonly string[]).includes(value);
}

export function isLanguage(value: unknown): value is Language {
  return typeof value === 'string' && (LANGUAGES as readonly string[]).includes(value);
}

/** `es-AR` → `es`. Anything that is not Spanish falls back to English. */
export function detectLanguage(browserLanguage: string | undefined): Language {
  return browserLanguage?.toLowerCase().startsWith('es') ? 'es' : 'en';
}

export function formatNumber(numbers: NumberFormat, value: number): string {
  return new Intl.NumberFormat(numbers, { useGrouping: 'always' }).format(value);
}

/** Look up `key` and replace `{name}` placeholders. Numbers are written the profile's way. */
export function translate(
  lang: Language,
  key: MessageKey,
  vars: Vars = {},
  numbers: NumberFormat = 'es-AR',
): string {
  return CATALOGS[lang][key].replace(/\{(\w+)\}/g, (placeholder, name: string) => {
    const value = vars[name];
    if (value === undefined) return placeholder;
    return typeof value === 'number' ? formatNumber(numbers, value) : value;
  });
}
