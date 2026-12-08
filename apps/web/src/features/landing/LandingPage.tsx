import { ArrowRight, Download, Eye, LogIn, ShieldCheck, Trash2 } from 'lucide-react';
import { Link, Navigate } from 'react-router';

import { googleSignInUrl, useAuthOptions, useCatalog, useMe } from '../../api/hooks';
import { categoryColor, registerCategories } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { Segmented } from '../../components/Segmented';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import type { MessageKey } from '../../i18n/en';
import { categoryKey } from '../../i18n/format';
import type { Language } from '../../i18n/translate';
import styles from './LandingPage.module.css';
import { StatementDemo } from './StatementDemo';
import { SAMPLE_MEMORY } from './sampleStatement';

const REPOSITORY_URL = 'https://github.com/gabrieldiem/expenses-made-simple';

export function BrandMark({ size = 30 }: { size?: number }) {
  return (
    <span className={styles.mark} style={{ width: size, height: size }} aria-hidden="true">
      <svg
        viewBox="0 0 16 16"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      >
        <path d="M3 12V8M8 12V4M13 12V9" />
      </svg>
    </span>
  );
}

function SignIn({ google }: { google: boolean | undefined }) {
  const { t, lang } = useI18n();
  if (google === false) {
    return (
      <Link className={cx(ui.button, ui.primary, styles.signIn)} to="/login">
        <LogIn aria-hidden="true" size={18} />
        {t('landing_log_in')}
      </Link>
    );
  }
  return (
    <a className={cx(ui.button, ui.primary, styles.signIn)} href={googleSignInUrl(lang)}>
      {t('login_google')}
    </a>
  );
}

function LanguageToggle() {
  const { lang, setLang } = useI18n();
  return (
    <Segmented<Language>
      label="Language"
      value={lang}
      onChange={setLang}
      options={[
        { value: 'en', label: 'EN' },
        { value: 'es', label: 'ES' },
      ]}
    />
  );
}

const STEPS: { title: MessageKey; body: MessageKey }[] = [
  { title: 'landing_step1_h', body: 'landing_step1' },
  { title: 'landing_step2_h', body: 'landing_step2' },
  { title: 'landing_step3_h', body: 'landing_step3' },
];

function HowItWorks() {
  const { t } = useI18n();
  return (
    <section id="how" className={styles.section} aria-labelledby="how-title">
      <h2 id="how-title" className={styles.sectionTitle}>
        {t('landing_how_title')}
      </h2>
      <p className={styles.sectionSub}>{t('landing_how_sub')}</p>
      <ol className={styles.steps}>
        {STEPS.map(({ title, body }, i) => (
          <li key={title}>
            <span className={styles.stepNumber}>{i + 1}</span>
            <h3>{t(title)}</h3>
            <p>{t(body)}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function MerchantMemory() {
  const { t } = useI18n();
  return (
    <section id="memory" className={styles.section} aria-labelledby="memory-title">
      <h2 id="memory-title" className={styles.sectionTitle}>
        {t('landing_memory_title')}
      </h2>
      <p className={styles.sectionSub}>{t('landing_memory_sub')}</p>
      <ul className={styles.memory}>
        {SAMPLE_MEMORY.map((line) => (
          <li key={line.descriptor}>
            <code>{line.descriptor}</code>
            <ArrowRight aria-hidden="true" size={16} className={styles.arrow} />
            <b>{line.merchant}</b>
            <span className={styles.chip}>
              <i className="swatch" style={{ background: categoryColor(line.category) }} />
              {t(categoryKey(line.category))}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

const CHARTS: { title: MessageKey; body: MessageKey }[] = [
  { title: 'cats_title', body: 'landing_chart_where' },
  { title: 'hist_title', body: 'landing_chart_months' },
  { title: 'heat_title', body: 'landing_chart_days' },
  { title: 'rec_title', body: 'landing_chart_recurring' },
  { title: 'top_title', body: 'landing_chart_top' },
  { title: 'pie_card_title', body: 'landing_chart_cards' },
];

function Charts() {
  const { t } = useI18n();
  return (
    <section id="charts" className={styles.section} aria-labelledby="charts-title">
      <h2 id="charts-title" className={styles.sectionTitle}>
        {t('landing_charts_title')}
      </h2>
      <p className={styles.sectionSub}>{t('landing_charts_sub')}</p>
      <ul className={styles.charts}>
        {CHARTS.map(({ title, body }) => (
          <li key={title}>
            <h3>{t(title)}</h3>
            <p>{t(body)}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

const PROMISES: { icon: typeof Eye; text: MessageKey }[] = [
  { icon: Trash2, text: 'landing_private1' },
  { icon: ShieldCheck, text: 'landing_private2' },
  { icon: Eye, text: 'landing_private3' },
  { icon: Download, text: 'landing_private4' },
];

function Private() {
  const { t } = useI18n();
  return (
    <section id="private" className={styles.section} aria-labelledby="private-title">
      <h2 id="private-title" className={styles.sectionTitle}>
        {t('landing_private_title')}
      </h2>
      <p className={styles.sectionSub}>{t('landing_private_sub')}</p>
      <ul className={styles.promises}>
        {PROMISES.map(({ icon: Icon, text }) => (
          <li key={text}>
            <Icon aria-hidden="true" />
            <span>{t(text)}</span>
          </li>
        ))}
      </ul>
      <Link className={styles.more} to="/privacy">
        {t('landing_private_more')}
        <ArrowRight aria-hidden="true" size={16} />
      </Link>
    </section>
  );
}

function AppLinks() {
  const { t } = useI18n();
  return (
    <>
      <a href="#how">{t('landing_nav_how')}</a>
      <a href="#memory">{t('landing_nav_memory')}</a>
      <a href="#charts">{t('landing_nav_charts')}</a>
      <a href="#private">{t('landing_nav_private')}</a>
    </>
  );
}

function LandingFooter() {
  const { t } = useI18n();
  return (
    <footer className={styles.footer}>
      <svg
        className={styles.skyline}
        viewBox="0 0 1200 90"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path d="M0 90V62h70V40h70v22h70V18h70v44h70V50h70V8h70v54h70V34h70v28h70V22h70v40h70V46h70V14h70v48h70V38h70v24h70V30h20v60z" />
      </svg>
      <div className={styles.footerInner}>
        <div className={styles.footerBrand}>
          <BrandMark size={40} />
          <p>{t('landing_title')}</p>
        </div>
        <nav aria-label={t('landing_footer_app')}>
          <h2>{t('landing_footer_app')}</h2>
          <AppLinks />
        </nav>
        <nav aria-label={t('landing_footer_about')}>
          <h2>{t('landing_footer_about')}</h2>
          <a href={REPOSITORY_URL} target="_blank" rel="noreferrer">
            {t('landing_source')}
          </a>
          <a href="/terms">{t('legal_terms')}</a>
          <a href="/privacy">{t('legal_privacy')}</a>
        </nav>
      </div>
      <p className={styles.legalNote}>{t('landing_legal_note')}</p>
    </footer>
  );
}

/**
 * The public home page. The hero and the demo are static, so they never wait for the api, even a
 * down one. A session, once known, moves members to the app.
 */
export function LandingPage() {
  const { t } = useI18n();
  const me = useMe();
  const options = useAuthOptions().data;
  const catalog = useCatalog().data;
  if (catalog) registerCategories(catalog.categories);
  if (me.data) return <Navigate to="/overview" replace />;

  return (
    <div className={styles.page}>
      <header className={styles.top}>
        <Link to="/" className={styles.brand}>
          <BrandMark />
          <span>
            {t('brand')} <span className={styles.brandRest}>{t('brand_rest')}</span>
          </span>
        </Link>
        <nav className={styles.topLinks} aria-label={t('landing_footer_app')}>
          <AppLinks />
        </nav>
        <div className={styles.topActions}>
          <LanguageToggle />
          <Link to="/login" className={cx(ui.button, styles.logIn)}>
            {t('landing_log_in')}
          </Link>
        </div>
      </header>
      <main>
        <div className={styles.wrap}>
          <div className={styles.hero}>
            <section className={styles.intro} aria-labelledby="page-title">
              <h1 id="page-title">{t('landing_title')}</h1>
              <p>{t('landing_intro')}</p>
              <div className={styles.introAction}>
                <SignIn google={options?.google} />
              </div>
            </section>
            <StatementDemo />
          </div>
          <HowItWorks />
          <MerchantMemory />
          <Charts />
          <Private />
        </div>
        <section className={styles.cta} aria-labelledby="cta-title">
          <div className={styles.ctaInner}>
            <h2 id="cta-title">{t('landing_cta_title')}</h2>
            <p>{t('landing_cta_sub')}</p>
            <div className={styles.ctaAction}>
              <SignIn google={options?.google} />
            </div>
          </div>
        </section>
      </main>
      <LandingFooter />
    </div>
  );
}
