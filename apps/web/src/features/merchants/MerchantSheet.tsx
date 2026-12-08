import { ImagePlus, Merge, Trash2 } from 'lucide-react';
import { useRef, useState, type FormEvent } from 'react';

import { errorMessageKey } from '../../api/errors';
import { useMergeMerchant, usePatchMerchant, useRemoveLogo, useUploadLogo } from '../../api/hooks';
import type { Merchant } from '../../api/types';
import { Avatar } from '../../components/Bits';
import { Button } from '../../components/Button';
import { categoryColor, categoryOrder } from '../../components/categoryColor';
import { cx } from '../../components/cx';
import { Sheet } from '../../components/Sheet';
import { useToast } from '../../components/toast';
import ui from '../../components/ui.module.css';
import { useI18n } from '../../i18n/context';
import { categoryKey } from '../../i18n/format';
import styles from './Merchants.module.css';

const EMOJIS = ['🛒', '💊', '☕', '🍔', '🍕', '🚕', '⛽', '🎬', '🎮', '📦', '💡', '🏠', '✈️', '👕'];
const LOGO_TYPES = 'image/png,image/jpeg,image/webp,image/gif';

type Props = { merchant: Merchant; others: Merchant[]; onClose: () => void };

/** Everything about one merchant: its name, category and look, every way the bank prints it,
 * and merging it into another merchant. */
export function MerchantSheet({ merchant, others, onClose }: Props) {
  const { t } = useI18n();
  const toast = useToast();
  const patch = usePatchMerchant();
  const upload = useUploadLogo();
  const removeLogo = useRemoveLogo();
  const file = useRef<HTMLInputElement>(null);
  const [name, setName] = useState(merchant.name);
  const [category, setCategory] = useState(merchant.category);
  const [emoji, setEmoji] = useState(merchant.emoji ?? '');
  const error = patch.error ?? upload.error ?? removeLogo.error;

  const save = (event: FormEvent) => {
    event.preventDefault();
    const changes: { name?: string; category?: string; emoji?: string | null } = {};
    if (name.trim() && name.trim() !== merchant.name) changes.name = name.trim();
    if (category !== merchant.category && category !== 'unsorted') changes.category = category;
    const nextEmoji = emoji.trim() || null;
    if (nextEmoji !== merchant.emoji) changes.emoji = nextEmoji;
    if (Object.keys(changes).length === 0) return onClose();
    patch.mutate(
      { id: merchant.id, ...changes },
      {
        onSuccess: () => {
          toast(t('saved'));
          onClose();
        },
      },
    );
  };

  return (
    <Sheet title={t('mer_edit_title')} onClose={onClose}>
      <form onSubmit={save}>
        <div className={styles.look}>
          <Avatar
            name={name || merchant.name}
            category={category}
            merchantId={merchant.id}
            look={{ emoji: emoji.trim() || null, logo_version: merchant.logo_version }}
            size="large"
          />
          <div className={styles.lookButtons}>
            <input
              ref={file}
              type="file"
              accept={LOGO_TYPES}
              hidden
              aria-label={t('mer_logo_upload')}
              onChange={(event) => {
                const chosen = event.target.files?.[0];
                event.target.value = '';
                if (chosen) upload.mutate({ id: merchant.id, file: chosen });
              }}
            />
            <Button
              size="small"
              icon={ImagePlus}
              disabled={upload.isPending}
              onClick={() => file.current?.click()}
            >
              {t(merchant.logo_version ? 'mer_logo_change' : 'mer_logo_upload')}
            </Button>
            {merchant.logo_version !== null && (
              <Button
                size="small"
                variant="quiet"
                icon={Trash2}
                disabled={removeLogo.isPending}
                onClick={() => removeLogo.mutate(merchant.id)}
              >
                {t('mer_logo_remove')}
              </Button>
            )}
          </div>
        </div>
        <p className={styles.help}>{t('mer_logo_help')}</p>

        <label className={ui.field} htmlFor="merchant-name">
          {t('mer_call_it')}
        </label>
        <input
          id="merchant-name"
          className={ui.input}
          maxLength={80}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />

        <label className={ui.field} htmlFor="merchant-emoji">
          {t('mer_emoji')}
        </label>
        <div className={styles.emojiRow}>
          <input
            id="merchant-emoji"
            className={cx(ui.input, styles.emojiInput)}
            maxLength={16}
            value={emoji}
            placeholder="🙂"
            onChange={(event) => setEmoji(event.target.value)}
          />
          <div className={styles.emojiPicks} role="group" aria-label={t('mer_emoji')}>
            {EMOJIS.map((e) => (
              <button
                key={e}
                type="button"
                className={cx(styles.emojiPick, e === emoji && styles.emojiOn)}
                aria-pressed={e === emoji}
                onClick={() => setEmoji(e === emoji ? '' : e)}
              >
                {e}
              </button>
            ))}
          </div>
        </div>

        <span className={ui.field} id="merchant-category">
          {t('mer_category')}
        </span>
        <div
          className={cx(ui.chips, styles.chipsSmall)}
          role="radiogroup"
          aria-labelledby="merchant-category"
        >
          {categoryOrder().map((id) => (
            <button
              key={id}
              type="button"
              role="radio"
              aria-checked={id === category}
              className={cx(ui.chip, id === category && ui.chipOn)}
              onClick={() => setCategory(id)}
            >
              <i className="swatch" style={{ background: categoryColor(id) }} aria-hidden="true" />
              {t(categoryKey(id))}
            </button>
          ))}
        </div>

        <span className={ui.field}>
          {t('mer_descriptors', { count: merchant.descriptors.length })}
        </span>
        {merchant.descriptors.length === 0 ? (
          <p className={styles.help}>{t('mer_typed')}</p>
        ) : (
          <ul className={styles.descriptorList}>
            {merchant.descriptors.map((d) => (
              <li key={d.id}>
                <code>{d.descriptor}</code>
              </li>
            ))}
          </ul>
        )}
        <p className={styles.help}>{t('mer_descriptors_help')}</p>

        {error && <p className={cx(styles.help, styles.bad)}>{t(errorMessageKey(error))}</p>}
        <div className={styles.sheetFoot}>
          <Button onClick={onClose}>{t('cancel')}</Button>
          <Button type="submit" variant="primary" disabled={patch.isPending}>
            {t('save')}
          </Button>
        </div>
      </form>
      {others.length > 0 && <MergeBlock merchant={merchant} others={others} onDone={onClose} />}
    </Sheet>
  );
}

/** Two steps, since a merge can't be undone: pick the merchant, then confirm. */
function MergeBlock({
  merchant,
  others,
  onDone,
}: {
  merchant: Merchant;
  others: Merchant[];
  onDone: () => void;
}) {
  const { t } = useI18n();
  const toast = useToast();
  const merge = useMergeMerchant();
  const [into, setInto] = useState('');
  const [sure, setSure] = useState(false);
  const target = others.find((m) => m.id === into);
  const sorted = [...others].sort((a, b) => a.name.localeCompare(b.name));
  return (
    <div className={styles.merge}>
      <label className={ui.field} htmlFor="merge-into">
        {t('mer_merge_title')}
      </label>
      <p className={styles.help}>{t('mer_merge_help')}</p>
      <div className={styles.mergeRow}>
        <select
          id="merge-into"
          className={ui.input}
          value={into}
          onChange={(event) => {
            setInto(event.target.value);
            setSure(false);
          }}
        >
          <option value="">{t('mer_merge_pick')}</option>
          {sorted.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
        {!sure ? (
          <Button icon={Merge} disabled={!target} onClick={() => setSure(true)}>
            {t('mer_merge')}
          </Button>
        ) : (
          <Button
            variant="danger"
            icon={Merge}
            disabled={merge.isPending}
            onClick={() =>
              target &&
              merge.mutate(
                { id: merchant.id, into: target.id },
                {
                  onSuccess: () => {
                    toast(t('mer_merged', { name: merchant.name, into: target.name }));
                    onDone();
                  },
                },
              )
            }
          >
            {t('mer_merge_confirm')}
          </Button>
        )}
      </div>
      {sure && target && (
        <p className={styles.help} role="status">
          {t('mer_merge_warning', {
            name: merchant.name,
            into: target.name,
            count: merchant.purchases,
          })}
        </p>
      )}
      {merge.isError && (
        <p className={cx(styles.help, styles.bad)}>{t(errorMessageKey(merge.error))}</p>
      )}
    </div>
  );
}
