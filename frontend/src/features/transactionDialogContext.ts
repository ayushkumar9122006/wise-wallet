import { createContext, useContext } from "react";
import { Receipt, Transaction } from "../api/types";

export interface DialogOptions {
  transaction?: Transaction;
  /** A scanned receipt whose details should be checked and saved */
  receipt?: Receipt;
}

export const TransactionDialogContext = createContext<{ open: (options?: DialogOptions) => void }>({ open: () => {} });

/** Adding a transaction is possible from every page, so the dialog lives in the shell. */
export const useTransactionDialog = () => useContext(TransactionDialogContext);
