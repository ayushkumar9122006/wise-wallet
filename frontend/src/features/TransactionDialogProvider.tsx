import { lazy, ReactNode, Suspense, useMemo, useState } from "react";
import { DialogOptions, TransactionDialogContext } from "./transactionDialogContext";

const TransactionDialog = lazy(() => import("./TransactionDialog"));

export function TransactionDialogProvider({ children }: { children: ReactNode }) {
  const [options, setOptions] = useState<DialogOptions | null>(null);
  const value = useMemo(() => ({ open: (next: DialogOptions = {}) => setOptions(next) }), []);
  return (
    <TransactionDialogContext.Provider value={value}>
      {children}
      <Suspense>{options && <TransactionDialog {...options} onClose={() => setOptions(null)} />}</Suspense>
    </TransactionDialogContext.Provider>
  );
}
