import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';

import { I18nContext, type I18n } from './context';
import type { MessageKey } from './en';
import {
  detectLanguage,
  formatNumber,
  isLanguage,
  isNumberFormat,
  translate,
  type Language,
  type NumberFormat,
  type Vars,
} from './translate';

const STORAGE_KEY = 'expenses.lang';
const NUMBERS_KEY = 'expenses.numbers';

function initialLanguage(): Language {
  const stored = localStorage.getItem(STORAGE_KEY);
  return isLanguage(stored) ? stored : detectLanguage(navigator.language);
}

function initialNumbers(): NumberFormat {
  const stored = localStorage.getItem(NUMBERS_KEY);
  return isNumberFormat(stored) ? stored : 'es-AR';
}

/** Holds the UI language and number format. Signed in, the profile's win (useProfileLanguage). */
export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Language>(initialLanguage);
  const [numbers, setNumbersState] = useState<NumberFormat>(initialNumbers);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((next: Language) => {
    localStorage.setItem(STORAGE_KEY, next);
    setLangState(next);
  }, []);

  const setNumbers = useCallback((next: NumberFormat) => {
    localStorage.setItem(NUMBERS_KEY, next);
    setNumbersState(next);
  }, []);

  const value = useMemo<I18n>(
    () => ({
      lang,
      setLang,
      numbers,
      setNumbers,
      t: (key: MessageKey, vars?: Vars) => translate(lang, key, vars, numbers),
      n: (num: number) => formatNumber(numbers, num),
    }),
    [lang, setLang, numbers, setNumbers],
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}
