import { describe, expect, it } from 'vitest';

import { en } from '../src/i18n/en';
import { es } from '../src/i18n/es';
import { formatMoney, parseAmount } from '../src/i18n/format';
import { detectLanguage, translate } from '../src/i18n/translate';

const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

describe('catalogs', () => {
  it('Spanish has exactly the English keys', () => {
    expect(Object.keys(es).sort()).toEqual(Object.keys(en).sort());
  });

  it('every Spanish string keeps the English placeholders', () => {
    for (const key of Object.keys(en) as (keyof typeof en)[]) {
      expect(placeholders(es[key]), key).toEqual(placeholders(en[key]));
    }
  });

  it('fills variables and formats numbers in the language', () => {
    expect(translate('es', 'tx_count', { count: 1200, total: '$ 3', month: 'dic' })).toBe(
      '1.200 compras · $ 3 · dic',
    );
    expect(detectLanguage('es-AR')).toBe('es');
    expect(detectLanguage('pt-BR')).toBe('en');
  });
});

describe('money', () => {
  it('shows pesos without cents and dollars with them when there are any', () => {
    expect(formatMoney(84_700_000, 'ARS', 'es')).toBe('$ 847.000');
    expect(formatMoney(84_700_000, 'ARS', 'en')).toBe('$ 847,000');
    expect(formatMoney(999, 'USD', 'es')).toBe('US$ 9,99');
    expect(formatMoney(2_000, 'USD', 'en')).toBe('US$ 20');
  });

  it('compacts big numbers for axes and donuts', () => {
    expect(formatMoney(84_700_000, 'ARS', 'es', { compact: true })).toBe('$ 847 k');
    expect(formatMoney(361_584_100, 'ARS', 'en', { compact: true })).toBe('$ 3.6 M');
  });

  it('reads amounts typed either way', () => {
    expect(parseAmount('12.500')).toBe(1_250_000);
    expect(parseAmount('12.500,50')).toBe(1_250_050);
    expect(parseAmount('42.99')).toBe(4_299);
    expect(parseAmount('1,234.5')).toBe(123_450);
    expect(parseAmount('abc')).toBe(0);
  });
});
