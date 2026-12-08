import { Check } from 'lucide-react';
import { useCallback, useRef, useState, type ReactNode } from 'react';

import { ToastContext } from './toast';
import styles from './Toast.module.css';

export function ToastProvider({ children }: { children: ReactNode }) {
  const [message, setMessage] = useState<{ text: string; id: number } | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const show = useCallback((text: string) => {
    setMessage({ text, id: Date.now() });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setMessage(null), 3200);
  }, []);

  return (
    <ToastContext.Provider value={show}>
      {children}
      <div className={styles.region} role="status" aria-live="polite">
        {message && (
          <div key={message.id} className={styles.toast}>
            <Check aria-hidden="true" />
            {message.text}
          </div>
        )}
      </div>
    </ToastContext.Provider>
  );
}
