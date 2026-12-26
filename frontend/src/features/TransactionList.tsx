import AttachFileIcon from "@mui/icons-material/AttachFile";
import DeleteIcon from "@mui/icons-material/Delete";
import EditIcon from "@mui/icons-material/Edit";
import EventRepeatIcon from "@mui/icons-material/EventRepeat";
import {
  Box, Chip, IconButton, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Tooltip, Typography,
  useMediaQuery, useTheme,
} from "@mui/material";
import { useState } from "react";
import { api } from "../api/client";
import { useAction } from "../api/hooks";
import { Transaction } from "../api/types";
import { Dot } from "../components/data";
import { ConfirmDialog } from "../components/dialogs";
import { useFormat } from "../format";
import { PAYMENT_METHODS } from "../labels";
import { useTransactionDialog } from "./transactionDialogContext";

function Amount({ transaction: t }: { transaction: Transaction }) {
  const format = useFormat();
  // Money in is marked with a plus sign, so that colour is not the only difference
  const incoming = t.type !== "TRANSFER" && (t.type === "EARNING") !== t.is_refund;
  return (
    <Typography component="span" variant="body2" fontWeight={600} whiteSpace="nowrap" color={incoming && t.type ? "primary.main" : undefined}>
      {t.type === "TRANSFER" || !t.type ? format.money(t.amount) : `${incoming ? "+" : "−"}${format.money(t.amount)}`}
    </Typography>
  );
}

function Tags({ transaction: t }: { transaction: Transaction }) {
  return (
    <>
      {t.needs_review && <Chip size="small" label="Needs review" color="warning" variant="outlined" />}
      {t.is_refund && <Chip size="small" label={t.type === "EARNING" ? "Returned" : "Refund"} variant="outlined" />}
      {t.recurring && <Tooltip title="Created by a recurring payment"><EventRepeatIcon sx={{ fontSize: 16, color: "text.secondary" }} /></Tooltip>}
      {t.receipt_count > 0 && <Tooltip title="Has a receipt"><AttachFileIcon sx={{ fontSize: 16, color: "text.secondary" }} /></Tooltip>}
    </>
  );
}

function CategoryName({ transaction: t }: { transaction: Transaction }) {
  if (t.type === "TRANSFER") return <>{t.account_name} → {t.transfer_account_name}</>;
  if (!t.category_detail) return <>Uncategorised</>;
  return (
    <Stack component="span" direction="row" alignItems="center" spacing={1}>
      <Dot color={t.category_detail.color} /><span>{t.category_detail.name}</span>
    </Stack>
  );
}

export default function TransactionList({ transactions, brief }: { transactions: Transaction[]; brief?: boolean }) {
  const format = useFormat();
  const small = useMediaQuery(useTheme().breakpoints.down("md"));
  const { open } = useTransactionDialog();
  const [deleting, setDeleting] = useState<Transaction>();
  const remove = useAction((id: number) => api.delete(`/transactions/${id}/`), { success: "Transaction deleted." });

  const actions = (t: Transaction) => (
    <Stack direction="row" justifyContent="flex-end">
      <IconButton size="small" onClick={() => open({ transaction: t })} aria-label={`Edit ${t.title}`}><EditIcon fontSize="small" /></IconButton>
      <IconButton size="small" onClick={() => setDeleting(t)} aria-label={`Delete ${t.title}`}><DeleteIcon fontSize="small" /></IconButton>
    </Stack>
  );

  return (
    <>
      {small || brief ? (
        <Stack component="ul" sx={{ listStyle: "none", p: 0, m: 0 }}>
          {transactions.map((t) => (
            <Stack component="li" key={t.id} direction="row" alignItems="center" spacing={1.5}
              sx={{ py: 1.25, borderBottom: 1, borderColor: "divider", "&:last-of-type": { borderBottom: 0 } }}>
              <Box flex={1} minWidth={0}>
                <Stack direction="row" alignItems="center" spacing={0.75}>
                  <Typography variant="body2" fontWeight={500} noWrap>{t.title}</Typography><Tags transaction={t} />
                </Stack>
                <Typography variant="caption" color="text.secondary" component="div" sx={{ display: "flex", gap: 0.75, flexWrap: "wrap" }}>
                  <CategoryName transaction={t} /> · {format.dayMonth(t.date)}
                </Typography>
              </Box>
              <Amount transaction={t} />
              {!brief && actions(t)}
            </Stack>
          ))}
        </Stack>
      ) : (
        <TableContainer>
          <Table size="small" aria-label="Transactions">
            <TableHead>
              <TableRow>
                <TableCell>Date</TableCell><TableCell>Title</TableCell><TableCell>Category</TableCell>
                <TableCell>Account</TableCell><TableCell>Method</TableCell><TableCell align="right">Amount</TableCell>
                <TableCell><Box component="span" sx={{ position: "absolute", clip: "rect(0 0 0 0)" }}>Actions</Box></TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {transactions.map((t) => (
                <TableRow key={t.id} hover>
                  <TableCell sx={{ whiteSpace: "nowrap", color: "text.secondary" }}>{format.date(t.date)}</TableCell>
                  <TableCell sx={{ maxWidth: 320 }}>
                    <Stack direction="row" alignItems="center" spacing={1}>
                      <Typography variant="body2" fontWeight={500} noWrap title={t.title}>{t.title}</Typography><Tags transaction={t} />
                    </Stack>
                    {t.notes && <Typography variant="caption" color="text.secondary" noWrap component="div">{t.notes}</Typography>}
                  </TableCell>
                  <TableCell><CategoryName transaction={t} /></TableCell>
                  <TableCell>{t.type === "TRANSFER" ? "Transfer" : t.account_name}</TableCell>
                  <TableCell>{PAYMENT_METHODS[t.payment_method] ?? "–"}</TableCell>
                  <TableCell align="right"><Amount transaction={t} /></TableCell>
                  <TableCell sx={{ width: 90 }}>{actions(t)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      {deleting && (
        <ConfirmDialog title="Delete this transaction?" busy={remove.isPending} onClose={() => setDeleting(undefined)}
          onConfirm={() => remove.mutate(deleting.id, { onSettled: () => setDeleting(undefined) })}>
          “{deleting.title}”, {format.money(deleting.amount)} on {format.date(deleting.date)}. This also removes its receipts
          and cannot be undone.
        </ConfirmDialog>
      )}
    </>
  );
}
