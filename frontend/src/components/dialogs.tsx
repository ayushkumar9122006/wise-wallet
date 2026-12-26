import CloseIcon from "@mui/icons-material/Close";
import {
  Alert, Button, CircularProgress, Dialog, DialogActions, DialogContent, DialogContentText, DialogTitle, IconButton,
  Stack, useMediaQuery, useTheme,
} from "@mui/material";
import { FormEvent, ReactNode, useId } from "react";

interface FormDialogProps {
  title: string;
  onClose: () => void;
  onSubmit?: (event: FormEvent) => void;
  submitLabel?: string;
  busy?: boolean;
  error?: string;
  /** Extra buttons on the left of the footer */
  extra?: ReactNode;
  wide?: boolean;
  children: ReactNode;
}

export function FormDialog({ title, onClose, onSubmit, submitLabel = "Save", busy, error, extra, wide, children }: FormDialogProps) {
  const id = useId();
  const small = useMediaQuery(useTheme().breakpoints.down("sm"));
  return (
    <Dialog open fullWidth maxWidth={wide ? "md" : "sm"} fullScreen={small} onClose={busy ? undefined : onClose}
      aria-labelledby={id}>
      <Stack component="form" noValidate onSubmit={onSubmit} sx={{ minHeight: 0, flex: 1 }}>
        <Stack direction="row" justifyContent="space-between" alignItems="center" pr={1.5}>
          <DialogTitle id={id} sx={{ fontSize: "1.125rem", fontWeight: 650 }}>{title}</DialogTitle>
          <IconButton onClick={onClose} disabled={busy} aria-label="Close"><CloseIcon /></IconButton>
        </Stack>
        <DialogContent sx={{ pt: "8px !important" }}>
          <Stack spacing={2}>
            {error && <Alert severity="error">{error}</Alert>}
            {children}
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, pb: 2.5 }}>
          {extra}
          <span style={{ flex: 1 }} />
          <Button onClick={onClose} disabled={busy} color="inherit">{onSubmit ? "Cancel" : "Close"}</Button>
          {onSubmit && (
            <Button type="submit" variant="contained" disabled={busy}
              startIcon={busy ? <CircularProgress size={16} color="inherit" /> : undefined}>{submitLabel}</Button>
          )}
        </DialogActions>
      </Stack>
    </Dialog>
  );
}

export function ConfirmDialog({ title, children, confirmLabel = "Delete", busy, onConfirm, onClose }: {
  title: string;
  children: ReactNode;
  confirmLabel?: string;
  busy?: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const id = useId();
  return (
    <Dialog open onClose={busy ? undefined : onClose} aria-labelledby={id} maxWidth="xs" fullWidth>
      <DialogTitle id={id} sx={{ fontSize: "1.125rem", fontWeight: 650 }}>{title}</DialogTitle>
      <DialogContent><DialogContentText component="div">{children}</DialogContentText></DialogContent>
      <DialogActions sx={{ px: 3, pb: 2.5 }}>
        <Button onClick={onClose} disabled={busy} color="inherit" autoFocus>Cancel</Button>
        <Button onClick={onConfirm} disabled={busy} color="error" variant="contained">{confirmLabel}</Button>
      </DialogActions>
    </Dialog>
  );
}
