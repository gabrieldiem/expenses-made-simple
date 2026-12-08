import type { MessageKey } from '../../i18n/en';

type Env = { env?: Record<string, string | undefined> };
type Node = { process?: Env };

/**
 * Where people write about their data, set when building (VITE_CONTACT_EMAIL) by whoever runs this
 * copy. The code never names anyone itself. It's read two ways because vite.config.ts imports this
 * file too, before Vite's own variables exist.
 */
export const CONTACT_EMAIL: string =
  (import.meta as unknown as Env).env?.VITE_CONTACT_EMAIL ??
  (globalThis as unknown as Node).process?.env?.VITE_CONTACT_EMAIL ??
  '';

type Section = { heading: MessageKey; body: MessageKey };
export type LegalContent = { title: MessageKey; intro: MessageKey; sections: Section[] };

export const PRIVACY_PAGE: LegalContent = {
  title: 'legal_privacy',
  intro: 'privacy_intro',
  // Google's privacy policy requirements for OAuth verification come first.
  sections: [
    { heading: 'privacy_google_h', body: 'privacy_google' },
    { heading: 'privacy_collect_h', body: 'privacy_collect' },
    { heading: 'privacy_statements_h', body: 'privacy_statements' },
    { heading: 'privacy_ai_h', body: 'privacy_ai' },
    { heading: 'privacy_use_h', body: 'privacy_use' },
    { heading: 'privacy_who_h', body: 'privacy_who' },
    { heading: 'privacy_protect_h', body: 'privacy_protect' },
    { heading: 'privacy_keep_h', body: 'privacy_keep' },
    { heading: 'privacy_limited_h', body: 'privacy_limited' },
    { heading: 'privacy_cookies_h', body: 'privacy_cookies' },
    { heading: 'privacy_rights_h', body: 'privacy_rights' },
    { heading: 'privacy_kids_h', body: 'privacy_kids' },
    { heading: 'privacy_changes_h', body: 'privacy_changes' },
  ],
};

export const TERMS_PAGE: LegalContent = {
  title: 'legal_terms',
  intro: 'terms_intro',
  sections: [
    { heading: 'terms_accept_h', body: 'terms_accept' },
    { heading: 'terms_service_h', body: 'terms_service' },
    { heading: 'terms_ai_h', body: 'terms_ai' },
    { heading: 'terms_advice_h', body: 'terms_advice' },
    { heading: 'terms_account_h', body: 'terms_account' },
    { heading: 'terms_keys_h', body: 'terms_keys' },
    { heading: 'terms_yours_h', body: 'terms_yours' },
    { heading: 'terms_fair_h', body: 'terms_fair' },
    { heading: 'terms_warranty_h', body: 'terms_warranty' },
    { heading: 'terms_liability_h', body: 'terms_liability' },
    { heading: 'terms_law_h', body: 'terms_law' },
    { heading: 'terms_end_h', body: 'terms_end' },
    { heading: 'terms_changes_h', body: 'terms_changes' },
  ],
};
