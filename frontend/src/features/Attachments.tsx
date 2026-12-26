import AttachFileIcon from "@mui/icons-material/AttachFile";
import DeleteIcon from "@mui/icons-material/Delete";
import { Button, IconButton, Stack, Typography } from "@mui/material";
import { api } from "../api/client";
import { useAction, useGet } from "../api/hooks";
import { Page, Receipt } from "../api/types";
import ReceiptImage from "./ReceiptImage";

export default function Attachments({ transactionId }: { transactionId: number }) {
  const receipts = useGet<Page<Receipt>>("/receipts/", { transaction: transactionId }).data?.results ?? [];
  const attach = useAction((file: File) => {
    const body = new FormData();
    body.append("image", file);
    body.append("transaction", String(transactionId));
    return api.post("/receipts/", body);
  }, { success: "Receipt attached." });
  const remove = useAction((id: number) => api.delete(`/receipts/${id}/`), { success: "Receipt removed." });
  const busy = attach.isPending || remove.isPending;

  return (
    <div>
      <Stack direction="row" justifyContent="space-between" alignItems="center">
        <Typography variant="h3">Receipts</Typography>
        <Button component="label" size="small" startIcon={<AttachFileIcon />} disabled={busy}>
          {attach.isPending ? "Attaching…" : "Attach photo"}
          <input hidden type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) attach.mutate(file);
            event.target.value = "";
          }} />
        </Button>
      </Stack>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        {receipts.map((receipt) => (
          <Stack key={receipt.id} alignItems="center">
            <ReceiptImage id={receipt.id} height={110} />
            <IconButton size="small" disabled={busy} onClick={() => remove.mutate(receipt.id)} aria-label={`Remove ${receipt.original_name}`}>
              <DeleteIcon fontSize="small" />
            </IconButton>
          </Stack>
        ))}
      </Stack>
    </div>
  );
}
