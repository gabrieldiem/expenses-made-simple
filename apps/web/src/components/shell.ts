import { createContext, useContext } from 'react';

/** What any page can ask of the shell: open the add-expense sheet, start an import. */
export type Shell = {
  openAddExpense: () => void;
  startImport: (file: File, password?: string) => void;
};

export const ShellContext = createContext<Shell>({
  openAddExpense: () => {},
  startImport: () => {},
});

export function useShell(): Shell {
  return useContext(ShellContext);
}
