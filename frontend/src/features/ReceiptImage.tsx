import { Box, Skeleton, Typography } from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "../api/client";

/** Receipts are private, so the image is fetched with the session rather than linked to. */
export default function ReceiptImage({ id, height }: { id: number; height: number }) {
  const { data, isError } = useQuery({
    queryKey: ["receipt-image", id],
    queryFn: async () => (await api.get<Blob>(`/receipts/${id}/image/`, { responseType: "blob" })).data,
    staleTime: Infinity,
  });
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    if (!data) return;
    const next = URL.createObjectURL(data);
    // eslint-disable-next-line react-hooks/set-state-in-effect -- object URLs must be created and revoked as a pair
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [data]);
  if (isError) return <Typography variant="caption" color="text.secondary">The image could not be loaded.</Typography>;
  if (!url) return <Skeleton variant="rounded" height={height} />;
  return (
    <a href={url} target="_blank" rel="noreferrer" aria-label="Open the receipt at full size">
      <Box component="img" src={url} alt="Receipt" sx={{ height, maxWidth: "100%", objectFit: "contain", borderRadius: 1.5,
        border: 1, borderColor: "divider", display: "block" }} />
    </a>
  );
}
