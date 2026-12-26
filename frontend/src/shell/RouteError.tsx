import { Box, Button } from "@mui/material";
import { useEffect } from "react";
import { Link, useRouteError } from "react-router-dom";
import { EmptyState } from "../components/feedback";

export function NotFound() {
  return (
    <EmptyState title="Page not found" action={<Button component={Link} to="/" variant="contained">Go to overview</Button>}>
      The address may be wrong, or the page may have moved.
    </EmptyState>
  );
}

export default function RouteError() {
  const error = useRouteError();
  useEffect(() => console.error(error), [error]);
  return (
    <Box role="alert" pt={8}>
      <EmptyState title="Something went wrong" action={
        <Button variant="contained" onClick={() => window.location.reload()}>Reload the page</Button>}>
        The page could not be shown. If WiseWallet was just updated, reloading fixes this.
      </EmptyState>
    </Box>
  );
}
