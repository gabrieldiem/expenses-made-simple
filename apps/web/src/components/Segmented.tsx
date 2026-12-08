import { useLayoutEffect, useRef, useState } from 'react';

import { cx } from './cx';
import styles from './Segmented.module.css';

type Option<T extends string> = { value: T; label: string };

type Props<T extends string> = {
  label: string;
  options: Option<T>[];
  value: T;
  onChange: (value: T) => void;
  className?: string;
};

/** A row of choices with a thumb that slides to the chosen one. */
export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
  className,
}: Props<T>) {
  const track = useRef<HTMLDivElement>(null);
  const [thumb, setThumb] = useState<{ x: number; w: number } | null>(null);

  useLayoutEffect(() => {
    const place = () => {
      const chosen = track.current?.querySelector<HTMLElement>('[aria-checked="true"]');
      if (chosen) setThumb({ x: chosen.offsetLeft, w: chosen.offsetWidth });
    };
    place();
    const observer = new ResizeObserver(place);
    if (track.current) observer.observe(track.current);
    return () => observer.disconnect();
  }, [value, options.length]);

  return (
    <div ref={track} role="radiogroup" aria-label={label} className={cx(styles.track, className)}>
      {thumb && (
        <span
          className={styles.thumb}
          style={{ width: thumb.w, transform: `translateX(${thumb.x}px)` }}
          aria-hidden="true"
        />
      )}
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={option.value === value}
          className={cx(styles.option, option.value === value && styles.on)}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
