import { Box, Button, CircularProgress } from "@mui/material";
import { EmptyState } from "../components/feedback";
import { useAuth } from "../auth/context";

/** Shown while it is not yet known whether someone is signed in. */
export default function Restoring() {
  const { offline, restore } = useAuth();
  return (
    <Box sx={{ minHeight: "100vh", display: "grid", placeItems: "center" }}>
      {offline ? (
        <EmptyState title="WiseWallet cannot be reached"
          action={<Button variant="contained" onClick={restore}>Try again</Button>}>
          Check your connection. You are still signed in.
        </EmptyState>
      ) : <CircularProgress aria-label="Loading" />}
    </Box>
  );
}
