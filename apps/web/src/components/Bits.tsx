/** Small pieces shown next to merchants and purchases. */
import { Check, HelpCircle, PenLine, Sparkles } from 'lucide-react';

import { logoUrl } from '../api/hooks';
import type { MerchantLook, Trust } from '../api/types';
import { useI18n } from '../i18n/context';
import { categoryKey } from '../i18n/format';
import { cx } from './cx';
import ui from './ui.module.css';
import { categoryColor } from './categoryColor';

type AvatarProps = {
  name: string;
  category: string;
  /** The merchant, when known: its logo wins, then its emoji, then the first letter. */
  merchantId?: string;
  look?: MerchantLook;
  size?: 'normal' | 'large';
};

/** A merchant's face: its logo, its emoji, or its first letter, on the category's color. */
export function Avatar({ name, category, merchantId, look, size = 'normal' }: AvatarProps) {
  const letter = (name.match(/[\p{L}\p{N}]/u)?.[0] ?? '?').toUpperCase();
  const logo = merchantId && look?.logo_version ? logoUrl(merchantId, look.logo_version) : null;
  return (
    <span
      className={cx(ui.avatar, size === 'large' && ui.avatarLarge, logo && ui.avatarLogo)}
      style={{ ['--cc' as string]: categoryColor(category) }}
      aria-hidden="true"
    >
      {logo ? (
        <img src={logo} alt="" loading="lazy" decoding="async" />
      ) : look?.emoji ? (
        <span className={ui.avatarEmoji}>{look.emoji}</span>
      ) : (
        letter
      )}
    </span>
  );
}

export function CategoryTag({ category }: { category: string }) {
  const { t } = useI18n();
  return (
    <span className={ui.tag}>
      <i className="swatch" style={{ background: categoryColor(category) }} aria-hidden="true" />
      {t(categoryKey(category))}
    </span>
  );
}

type TrustProps = { trust: Trust; confidence?: number; manual?: boolean };

/** Who identified a purchase: you, the AI (and how sure), or nobody yet. */
export function TrustBadge({ trust, confidence, manual }: TrustProps) {
  const { t } = useI18n();
  if (manual)
    return (
      <span className={cx(ui.badge, ui.badgeYou)}>
        <PenLine aria-hidden="true" />
        {t('trust_manual')}
      </span>
    );
  if (trust === 'you')
    return (
      <span className={cx(ui.badge, ui.badgeYou)}>
        <Check aria-hidden="true" />
        {t('trust_you')}
      </span>
    );
  if (trust === 'review')
    return (
      <span className={cx(ui.badge, ui.badgeReview)}>
        <HelpCircle aria-hidden="true" />
        {t('trust_review')}
      </span>
    );
  return (
    <span className={ui.badge}>
      <Sparkles aria-hidden="true" />
      {t('trust_ai', { pct: confidence ?? 0 })}
    </span>
  );
}
