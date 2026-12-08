import { BarChart3, FileScan, Sparkles } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router';

import { googleSignInUrl, useAuthOptions, useDevLogin } from '../../api/hooks';
import { errorMessageKey } from '../../api/errors';
import { Button } from '../../components/Button';
import { LegalLinks } from '../../components/LegalLinks';
import { Segmented } from '../../components/Segmented';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { Language } from '../../i18n/translate';
import styles from './LoginPage.module.css';

export function LoginPage() {
  const { t, lang, setLang } = useI18n();
  const [params] = useSearchParams();
  const options = useAuthOptions().data;
  const login = useDevLogin();
  const [email, setEmail] = useState('');
  const authError = params.get('auth_error');

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (email.trim()) login.mutate({ email: email.trim(), language: lang });
  };

  return (
    <main className={styles.page}>
      <div className={styles.lang}>
        <Segmented<Language>
          label="Language"
          value={lang}
          onChange={setLang}
          options={[
            { value: 'en', label: 'EN' },
            { value: 'es', label: 'ES' },
          ]}
        />
      </div>
      <section className={styles.panel}>
        <div className={styles.logo} aria-hidden="true">
          <BarChart3 />
        </div>
        <h1 className={styles.title}>
          {t('brand')} <span>{t('brand_rest')}</span>
        </h1>
        <p className={styles.tagline}>{t('login_tagline')}</p>
        <ul className={styles.points}>
          <li>
            <FileScan aria-hidden="true" />
            {t('login_point1')}
          </li>
          <li>
            <Sparkles aria-hidden="true" />
            {t('login_point2')}
          </li>
          <li>
            <BarChart3 aria-hidden="true" />
            {t('login_point3')}
          </li>
        </ul>
        {authError && (
          <p className={ui.error} role="alert">
            {t(authError === 'closed' ? 'auth_error_closed' : 'auth_error_google')}
          </p>
        )}
        {options?.google && (
          <a className={`${ui.button} ${ui.primary} ${styles.wide}`} href={googleSignInUrl(lang)}>
            {t('login_google')}
          </a>
        )}
        {options?.dev_login && (
          <form className={styles.dev} onSubmit={submit}>
            <p className={ui.sub}>{t('login_dev')}</p>
            <label className={ui.field} htmlFor="login-email">
              {t('login_email')}
            </label>
            <div className={styles.row}>
              <input
                id="login-email"
                className={ui.input}
                type="email"
                autoComplete="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="demo@example.com"
              />
              <Button
                type="submit"
                variant={options.google ? 'ghost' : 'primary'}
                disabled={login.isPending}
              >
                {t('login_submit')}
              </Button>
            </div>
            {login.isError && (
              <p className={styles.formError} role="alert">
                {t(errorMessageKey(login.error))}
              </p>
            )}
            <p className={ui.sub}>{t('login_demo_hint')}</p>
          </form>
        )}
        <LegalLinks />
      </section>
    </main>
  );
}
