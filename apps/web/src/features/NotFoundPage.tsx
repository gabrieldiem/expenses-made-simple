import { Link } from 'react-router';

import ui from '../components/ui.module.css';
import { useI18n } from '../i18n/context';

export function NotFoundPage() {
  const { t } = useI18n();
  return (
    <div className={ui.empty}>
      <h1 style={{ fontSize: 20, marginBottom: 8 }}>{t('nf_title')}</h1>
      <Link to="/overview">{t('nf_link')}</Link>
    </div>
  );
}
