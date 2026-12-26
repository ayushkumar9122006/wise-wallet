import { Box, Card, Stack, SxProps, Theme, Typography } from "@mui/material";
import { ReactNode, useEffect } from "react";

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  useEffect(() => {
    document.title = `${title} · WiseWallet`;
  }, [title]);
  return (
    <Stack direction={{ xs: "column", sm: "row" }} justifyContent="space-between" alignItems={{ sm: "center" }}
      spacing={2} mb={3}>
      <Box minWidth={0}>
        <Typography variant="h1">{title}</Typography>
        {subtitle && <Typography variant="body2" color="text.secondary" mt={0.5}>{subtitle}</Typography>}
      </Box>
      {actions && <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>{actions}</Stack>}
    </Stack>
  );
}

export function Section({ title, subtitle, action, children, sx }: {
  title?: ReactNode;
  subtitle?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  sx?: SxProps<Theme>;
}) {
  return (
    <Card component="section" sx={{ p: { xs: 2, sm: 2.5 }, minWidth: 0, ...sx }}>
      {title && (
        <Stack direction="row" justifyContent="space-between" alignItems="flex-start" spacing={1} mb={2}>
          <Box minWidth={0}>
            <Typography variant="h2">{title}</Typography>
            {subtitle && <Typography variant="caption" color="text.secondary">{subtitle}</Typography>}
          </Box>
          {action}
        </Stack>
      )}
      {children}
    </Card>
  );
}

/** Columns as wide as ``min`` allows, and a single one on narrow screens. */
export function Columns({ min = 320, children }: { min?: number; children: ReactNode }) {
  return (
    <Box sx={{ display: "grid", gap: 2, gridTemplateColumns: `repeat(auto-fit, minmax(min(${min}px, 100%), 1fr))` }}>
      {children}
    </Box>
  );
}
