import { createContext, useContext } from 'react';

/** What any page can ask of the shell: open the add-expense sheet, start an import. */
export type Shell = {
  openAddExpense: () => void;
  /** Upload a statement; `note` tells the AI something about a previous reading of it. */
  startImport: (file: File, options?: { password?: string; note?: string }) => void;
};

export const ShellContext = createContext<Shell>({
  openAddExpense: () => {},
  startImport: () => {},
});

export function useShell(): Shell {
  return useContext(ShellContext);
}
