import { useEffect, useRef } from 'react';

import { useMe, useUpdateMe } from '../api/hooks';
import { useI18n } from '../i18n/context';
import type { Language } from '../i18n/translate';

/** Follow the profile's language and number format whenever they change (sign-in, another
 * device, settings). */
export function useProfileLanguage(): void {
  const { setLang, setNumbers } = useI18n();
  const me = useMe().data;
  const language = me?.language;
  const numbers = me?.number_format;
  const applied = useRef<Language | undefined>(undefined);
  useEffect(() => {
    if (!language || language === applied.current) return;
    applied.current = language;
    setLang(language);
  }, [language, setLang]);
  useEffect(() => {
    if (numbers) setNumbers(numbers);
  }, [numbers, setNumbers]);
}

/** Switch the UI language and store it on the profile. */
export function useChangeLanguage(): (lang: Language) => void {
  const { setLang } = useI18n();
  const update = useUpdateMe();
  return (lang) => {
    setLang(lang);
    update.mutate({ language: lang });
  };
}
