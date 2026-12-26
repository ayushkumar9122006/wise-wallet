import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import { Box, Button, Skeleton, Stack, Typography } from "@mui/material";
import { UseQueryResult } from "@tanstack/react-query";
import { ReactNode } from "react";
import { errorMessage } from "../api/client";

export function EmptyState({ icon, title, children, action }: {
  icon?: ReactNode;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <Stack alignItems="center" textAlign="center" spacing={1} py={4} px={2}>
      {icon && <Box sx={{ color: "text.secondary", "& svg": { fontSize: 36 } }}>{icon}</Box>}
      <Typography variant="h3" component="p">{title}</Typography>
      {children && <Typography variant="body2" color="text.secondary" maxWidth={420}>{children}</Typography>}
      {action && <Box pt={1}>{action}</Box>}
    </Stack>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <Box role="alert">
      <EmptyState icon={<ErrorOutlineIcon />} title="This could not be loaded"
        action={onRetry && <Button variant="outlined" size="small" onClick={onRetry}>Try again</Button>}>
        {errorMessage(error)}
      </EmptyState>
    </Box>
  );
}

export function Lines({ count = 4, height = 40 }: { count?: number; height?: number }) {
  return (
    <Stack spacing={1} role="status" aria-label="Loading">
      {Array.from({ length: count }, (_, i) => <Skeleton key={i} variant="rounded" height={height} />)}
    </Stack>
  );
}

/** Loading, error and loaded states of one request, so that every screen handles all three. */
export function Loaded<T>({ query, loading = <Lines />, children }: {
  query: UseQueryResult<T>;
  loading?: ReactNode;
  children: (data: T) => ReactNode;
}) {
  if (query.data !== undefined) return <>{children(query.data)}</>;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  return <>{loading}</>;
}
