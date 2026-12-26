import { Box, Stack, Typography } from "@mui/material";

export default function Logo() {
  return (
    <Stack direction="row" alignItems="center" spacing={1.25}>
      <Box component="img" src="/favicon.svg" alt="" width={28} height={28} />
      <Typography component="span" sx={{ fontWeight: 700, fontSize: "1.0625rem", letterSpacing: "-0.02em" }}>WiseWallet</Typography>
    </Stack>
  );
}
