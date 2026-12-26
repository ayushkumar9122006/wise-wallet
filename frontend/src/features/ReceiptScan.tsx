import PhotoCameraIcon from "@mui/icons-material/PhotoCamera";
import { Alert, Button, CircularProgress, Stack, Typography } from "@mui/material";
import { api, errorMessage } from "../api/client";
import { useAction, useGet } from "../api/hooks";
import { Receipt } from "../api/types";
import { FormDialog } from "../components/dialogs";

export default function ReceiptScan({ onScanned, onClose }: { onScanned: (receipt: Receipt) => void; onClose: () => void }) {
  const canRead = useGet<{ ocr: boolean }>("/receipts/capabilities/").data?.ocr ?? true;
  const { mutate, isPending, error } = useAction(async (file: File) => {
    const body = new FormData();
    body.append("image", file);
    return (await api.post<Receipt>("/receipts/scan/", body)).data;
  }, { handlesError: true });

  return (
    <FormDialog title="Scan a receipt" onClose={onClose} busy={isPending} error={error ? errorMessage(error) : undefined}>
      {!canRead && (
        <Alert severity="info">This server cannot read receipts. You can still attach the photo and fill in the details yourself.</Alert>
      )}
      <Stack alignItems="center" spacing={2} sx={{ border: 1, borderStyle: "dashed", borderColor: "divider", borderRadius: 2, p: 4 }}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          const file = event.dataTransfer.files[0];
          if (file && !isPending) mutate(file, { onSuccess: onScanned });
        }}>
        {isPending ? <><CircularProgress /><Typography variant="body2" role="status">Reading the receipt…</Typography></> : (
          <>
            <Button component="label" variant="contained" startIcon={<PhotoCameraIcon />}>
              Choose a photo
              <input hidden type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) mutate(file, { onSuccess: onScanned });
                event.target.value = "";
              }} />
            </Button>
            <Typography variant="caption" color="text.secondary" textAlign="center">
              JPEG, PNG or WebP, up to 5 MB. Nothing is added to your transactions until you check and save it.
            </Typography>
          </>
        )}
      </Stack>
    </FormDialog>
  );
}
