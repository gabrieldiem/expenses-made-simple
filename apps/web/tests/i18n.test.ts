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

  it('fills variables and writes numbers the profile’s way, whatever the language', () => {
    expect(translate('es', 'tx_count', { count: 1200, total: '$ 3', month: 'dic' })).toBe(
      '1.200 compras · $ 3 · dic',
    );
    expect(translate('en', 'tx_count', { count: 1200, total: '$ 3', month: 'Dec' })).toContain(
      '1.200',
    );
    expect(
      translate('en', 'tx_count', { count: 1200, total: '$ 3', month: 'Dec' }, 'en-US'),
    ).toContain('1,200');
    expect(detectLanguage('es-AR')).toBe('es');
    expect(detectLanguage('pt-BR')).toBe('en');
  });
});

describe('money', () => {
  it('shows pesos without cents and dollars with them when there are any', () => {
    expect(formatMoney(84_700_000, 'ARS', 'es-AR')).toBe('$ 847.000');
    expect(formatMoney(84_700_000, 'ARS', 'en-US')).toBe('$ 847,000');
    expect(formatMoney(999, 'USD', 'es-AR')).toBe('US$ 9,99');
    expect(formatMoney(2_000, 'USD', 'en-US')).toBe('US$ 20');
  });

  it('compacts big numbers for axes and donuts', () => {
    expect(formatMoney(84_700_000, 'ARS', 'es-AR', { compact: true })).toBe('$ 847 k');
    expect(formatMoney(361_584_100, 'ARS', 'en-US', { compact: true })).toBe('$ 3.6 M');
  });

  it('reads a lone comma as decimal in Argentina, and a lone dot in the US', () => {
    expect(parseAmount('1500,5', 'es-AR')).toBe(150_050);
    expect(parseAmount('1500.5', 'en-US')).toBe(150_050);
    expect(parseAmount('1.234', 'en-US')).toBe(123_400);
  });

  it('reads amounts typed either way', () => {
    expect(parseAmount('12.500')).toBe(1_250_000);
    expect(parseAmount('12.500,50')).toBe(1_250_050);
    expect(parseAmount('42.99')).toBe(4_299);
    expect(parseAmount('1,234.5')).toBe(123_450);
    expect(parseAmount('abc')).toBe(0);
  });
});
