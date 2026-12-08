import type { LucideIcon } from 'lucide-react';
import type { ButtonHTMLAttributes, ReactNode } from 'react';

import { cx } from './cx';
import ui from './ui.module.css';

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'ghost' | 'quiet' | 'danger';
  size?: 'small' | 'normal';
  icon?: LucideIcon;
  children?: ReactNode;
};

/** Every button in the app. The icon is decorative: the label names the action. */
export function Button({
  variant = 'ghost',
  size = 'normal',
  icon: Icon,
  children,
  className,
  ...rest
}: Props) {
  return (
    <button
      type="button"
      {...rest}
      className={cx(
        ui.button,
        variant === 'primary' && ui.primary,
        variant === 'quiet' && ui.quiet,
        variant === 'danger' && ui.danger,
        size === 'small' && ui.small,
        className,
      )}
    >
      {Icon && <Icon aria-hidden="true" />}
      {children}
    </button>
  );
}
