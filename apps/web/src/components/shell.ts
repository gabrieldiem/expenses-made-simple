import { createContext, useContext } from 'react';

/** What any page can ask of the shell: open the add-expense sheet, start an import. */
export type Shell = {
  openAddExpense: () => void;
  /** A chosen or dropped file waits here, in this tab only, until the person sends it. */
  staged: File | null;
  stageImport: (file: File) => void;
  clearStaged: () => void;
  /** Upload a statement now; `note` tells the AI something the person wants it to know. */
  startImport: (file: File, options?: { password?: string; note?: string }) => void;
};

export const ShellContext = createContext<Shell>({
  openAddExpense: () => {},
  staged: null,
  stageImport: () => {},
  clearStaged: () => {},
  startImport: () => {},
});

export function useShell(): Shell {
  return useContext(ShellContext);
}
