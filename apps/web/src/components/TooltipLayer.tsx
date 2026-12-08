import { useEffect, useRef } from 'react';

import styles from './TooltipLayer.module.css';

/**
 * One tooltip for the whole app. Any element with `data-tip` (plain text, lines split by \n,
 * "label\tvalue" pairs shown as a row) shows it on hover. Tooltips add detail; every value is
 * also in the element's accessible name or a table view.
 */
export function TooltipLayer() {
  const tip = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = tip.current;
    if (!element) return;
    let shown = '';
    const hide = () => element.classList.remove(styles.on ?? '');
    const move = (event: MouseEvent) => {
      const target = (event.target as Element | null)?.closest?.('[data-tip]');
      const text = target?.getAttribute('data-tip');
      if (!text) return hide();
      if (text !== shown) {
        shown = text;
        element.replaceChildren(...render(text));
      }
      const { offsetWidth: w, offsetHeight: h } = element;
      let x = event.clientX + 16;
      let y = event.clientY - h - 14;
      if (x + w > window.innerWidth - 10) x = event.clientX - w - 16;
      if (y < 10) y = event.clientY + 18;
      element.style.transform = `translate(${Math.max(8, x)}px, ${y}px)`;
      element.classList.add(styles.on ?? '');
    };
    document.addEventListener('mousemove', move);
    document.addEventListener('scroll', hide, true);
    return () => {
      document.removeEventListener('mousemove', move);
      document.removeEventListener('scroll', hide, true);
    };
  }, []);

  return <div ref={tip} className={styles.tip} aria-hidden="true" />;
}

function render(text: string): HTMLElement[] {
  const [title, ...lines] = text.split('\n');
  const head = document.createElement('strong');
  head.textContent = title ?? '';
  return [
    head,
    ...lines.map((line) => {
      const row = document.createElement('div');
      const [label, value] = line.split('\t');
      const left = document.createElement('span');
      left.textContent = label ?? '';
      row.append(left);
      if (value !== undefined) {
        const right = document.createElement('b');
        right.textContent = value;
        row.append(right);
      }
      return row;
    }),
  ];
}
