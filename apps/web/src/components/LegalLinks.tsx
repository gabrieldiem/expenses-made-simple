import { Link } from 'react-router';

import { useI18n } from '../i18n/context';
import styles from './LegalLinks.module.css';

/** The terms and privacy links, wherever someone can sign in. */
export function LegalLinks() {
  const { t } = useI18n();
  return (
    <p className={styles.links}>
      {t('legal_notice')} <Link to="/terms">{t('legal_terms')}</Link> {t('legal_and')}{' '}
      <Link to="/privacy">{t('legal_privacy')}</Link>.
    </p>
  );
}
