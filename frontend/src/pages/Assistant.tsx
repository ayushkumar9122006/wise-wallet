import AddCommentIcon from "@mui/icons-material/AddComment";
import AutoAwesomeIcon from "@mui/icons-material/AutoAwesome";
import DeleteIcon from "@mui/icons-material/Delete";
import LightbulbIcon from "@mui/icons-material/Lightbulb";
import SendIcon from "@mui/icons-material/Send";
import {
  Alert, Box, Button, Card, Chip, IconButton, List, ListItem, ListItemButton, ListItemText, MenuItem, Stack, TextField, Typography,
} from "@mui/material";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, statusOf } from "../api/client";
import { useAction, useGet } from "../api/hooks";
import { AssistantStatus, ChatMessage, Conversation, Fact, Page } from "../api/types";
import { ConfirmDialog } from "../components/dialogs";
import { ErrorState, Lines } from "../components/feedback";
import { PageHeader } from "../components/layout";
import { useFormat } from "../format";

function FactCard({ fact }: { fact: Fact }) {
  const format = useFormat();
  const show = (row: Fact["rows"][number]) =>
    row.value === null ? "–" : row.kind === "money" ? format.money(row.value) : row.kind === "percent" ? format.percent(row.value)
      : row.kind === "date" ? format.date(row.value) : row.value;
  return (
    <Card sx={{ p: 2 }}>
      <Typography variant="h3">{fact.title}</Typography>
      {fact.subtitle && <Typography variant="caption" color="text.secondary">{fact.subtitle}</Typography>}
      <Stack component="dl" spacing={0.75} my={1}>
        {fact.rows.map((row, i) => (
          <Stack key={i} direction="row" justifyContent="space-between" spacing={2}>
            <Box component="dt" minWidth={0}>
              <Typography variant="body2">{row.label}</Typography>
              {row.hint && <Typography variant="caption" color="text.secondary" component="div">{row.hint}</Typography>}
            </Box>
            <Typography component="dd" variant="body2" fontWeight={600} m={0} whiteSpace="nowrap">{show(row)}</Typography>
          </Stack>
        ))}
      </Stack>
      {fact.note && <Typography variant="caption" color="text.secondary">{fact.note}</Typography>}
    </Card>
  );
}

function Message({ message, last, onAsk, busy }: { message: ChatMessage; last: boolean; onAsk: (text: string) => void; busy: boolean }) {
  const { content, payload } = message;
  if (message.role === "USER") {
    return (
      <Box sx={{ alignSelf: "flex-end", maxWidth: "85%", bgcolor: "action.selected", borderRadius: 3, borderBottomRightRadius: 4, px: 2, py: 1.25 }}>
        <Typography variant="body2" whiteSpace="pre-wrap" sx={{ overflowWrap: "anywhere" }}>{content}</Typography>
      </Box>
    );
  }
  return (
    <Stack spacing={1.5} sx={{ maxWidth: 640 }}>
      {payload.notice && <Alert severity="info">{payload.notice}</Alert>}
      <Typography variant="body1" whiteSpace="pre-wrap">{content}</Typography>
      {payload.facts?.map((fact, i) => <FactCard key={i} fact={fact} />)}
      {Boolean(payload.suggestions?.length) && (
        <Card sx={{ p: 2 }}>
          <Typography variant="h3" sx={{ display: "flex", alignItems: "center", gap: 1 }}><LightbulbIcon fontSize="small" />AI suggestions</Typography>
          <Box component="ul" sx={{ pl: 2.5, my: 1 }}>{payload.suggestions!.map((s) => <Typography key={s} component="li" variant="body2" mb={0.5}>{s}</Typography>)}</Box>
          <Typography variant="caption" color="text.secondary">Ideas from an AI model, not financial advice. The cards above are calculated from your data.</Typography>
        </Card>
      )}
      <Typography variant="caption" color="text.secondary">
        {payload.source === "AI" ? "Written by AI. Its figures were checked against your data." : "Calculated from your data, without AI."}
      </Typography>
      {last && Boolean(payload.follow_ups?.length) && (
        <Stack direction="row" flexWrap="wrap" useFlexGap spacing={1}>
          {payload.follow_ups!.map((q) => <Chip key={q} label={q} variant="outlined" onClick={() => onAsk(q)} disabled={busy} />)}
        </Stack>
      )}
    </Stack>
  );
}

export default function Assistant() {
  const [search, setSearch] = useSearchParams();
  const id = search.get("c");
  const select = (next: number | null) => setSearch(next ? { c: String(next) } : {});
  const status = useGet<AssistantStatus>("/assistant/status/").data;
  const conversations = useGet<Page<Conversation>>("/assistant/", { page_size: 50 }).data?.results ?? [];
  const conversation = useGet<Conversation & { messages: ChatMessage[] }>(`/assistant/${id}/`, undefined, { enabled: Boolean(id) });
  const [text, setText] = useState("");
  const [clearing, setClearing] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  const ask = useAction(async (question: string) =>
    (await api.post<{ conversation: Conversation }>("/assistant/ask/", { question, conversation: id ? Number(id) : null })).data);
  const remove = useAction((target: number) => api.delete(`/assistant/${target}/`), { success: "Conversation deleted." });
  const clear = useAction(() => api.post("/assistant/clear/"), { success: "All conversations deleted." });

  const messages = id && conversation.data && String(conversation.data.id) === id ? conversation.data.messages : [];
  const send = (question: string) => {
    if (!question.trim() || ask.isPending) return;
    ask.mutate(question.trim(), {
      onSuccess: (result) => { setText(""); if (String(result.conversation.id) !== id) select(result.conversation.id); },
    });
  };
  useEffect(() => { bottom.current?.scrollIntoView({ block: "end" }); }, [messages.length, ask.isPending]);

  return (
    <>
      <PageHeader title="Assistant" subtitle="Ask about your spending, budgets, goals and forecasts." actions={
        <Button startIcon={<AddCommentIcon />} variant="outlined" onClick={() => select(null)}>New conversation</Button>} />
      <Stack direction="row" spacing={2} alignItems="flex-start">
        <Card component="aside" sx={{ width: 240, flexShrink: 0, display: { xs: "none", lg: "block" } }}>
          <Typography variant="h3" component="h2" p={2} pb={1}>History</Typography>
          {conversations.length === 0 && <Typography variant="body2" color="text.secondary" px={2} pb={2}>Your conversations appear here.</Typography>}
          <List dense sx={{ maxHeight: 420, overflowY: "auto", pt: 0 }}>
            {conversations.map((c) => (
              <ListItem key={c.id} disablePadding secondaryAction={
                <IconButton edge="end" size="small" aria-label={`Delete ${c.title}`} disabled={remove.isPending}
                  onClick={() => { if (String(c.id) === id) select(null); remove.mutate(c.id); }}><DeleteIcon fontSize="small" /></IconButton>}>
                <ListItemButton selected={String(c.id) === id} onClick={() => select(c.id)}>
                  <ListItemText primary={c.title} primaryTypographyProps={{ noWrap: true, fontSize: "0.8125rem" }} />
                </ListItemButton>
              </ListItem>
            ))}
          </List>
          {conversations.length > 0 && <Button size="small" color="error" sx={{ m: 1 }} onClick={() => setClearing(true)}>Clear all</Button>}
        </Card>
        <Card sx={{ flex: 1, minWidth: 0, display: "flex", flexDirection: "column", minHeight: "calc(100vh - 210px)" }}>
          {conversations.length > 0 && (
            <Stack direction="row" spacing={1} p={2} pb={0} display={{ lg: "none" }}>
              <TextField select value={id ?? ""} SelectProps={{ displayEmpty: true }} inputProps={{ "aria-label": "Conversation" }} onChange={(e) => select(Number(e.target.value) || null)}>
                <MenuItem value="">New conversation</MenuItem>
                {conversations.map((c) => <MenuItem key={c.id} value={String(c.id)}>{c.title}</MenuItem>)}
              </TextField>
              <Button color="error" onClick={() => setClearing(true)} sx={{ whiteSpace: "nowrap" }}>Clear all</Button>
            </Stack>
          )}
          <Stack spacing={3} sx={{ flex: 1, p: { xs: 2, sm: 3 } }} role="log" aria-label="Conversation">
            {id && conversation.isError && statusOf(conversation.error) !== 404 && <ErrorState error={conversation.error} onRetry={() => void conversation.refetch()} />}
            {id && conversation.isLoading && <Lines count={3} />}
            {messages.map((m, i) => <Message key={m.id} message={m} last={i === messages.length - 1} onAsk={send} busy={ask.isPending} />)}
            {!messages.length && !ask.isPending && !(id && conversation.isLoading) && (
              <Stack alignItems="center" justifyContent="center" spacing={2} flex={1} textAlign="center">
                <AutoAwesomeIcon color="primary" sx={{ fontSize: 36 }} />
                <Typography variant="h2">What would you like to know?</Typography>
                <Stack direction="row" flexWrap="wrap" useFlexGap spacing={1} justifyContent="center" maxWidth={620}>
                  {status?.suggested_questions.map((q) => <Chip key={q} label={q} variant="outlined" onClick={() => send(q)} />)}
                </Stack>
              </Stack>
            )}
            {ask.isPending && (
              <>
                <Message message={{ id: 0, role: "USER", content: ask.variables, payload: {} }} last={false} onAsk={send} busy />
                <Typography role="status" variant="body2" color="text.secondary" sx={{ "@keyframes pulse": { "50%": { opacity: 0.4 } }, animation: "pulse 1.4s infinite" }}>
                  Looking at your data…
                </Typography>
              </>
            )}
            <div ref={bottom} />
          </Stack>
          <Box component="form" onSubmit={(event) => { event.preventDefault(); send(text); }}
            sx={{ p: 2, borderTop: 1, borderColor: "divider", position: "sticky", bottom: 0, bgcolor: "background.paper" }}>
            <Stack direction="row" spacing={1} alignItems="flex-end">
              <TextField multiline maxRows={5} placeholder="Ask a question" value={text} onChange={(event) => setText(event.target.value)}
                inputProps={{ "aria-label": "Your question", maxLength: 1000 }}
                onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); send(text); } }} />
              <IconButton type="submit" color="primary" disabled={!text.trim() || ask.isPending} aria-label="Send"><SendIcon /></IconButton>
            </Stack>
            {status && (
              <Typography variant="caption" color="text.secondary" component="p" mt={1}>
                {status.ai_enabled
                  ? `Your question and the figures needed to answer it are sent to ${status.provider}. AI can be wrong, so check the cards.`
                  : "Answers are calculated on this server. No AI provider is connected, so nothing is sent elsewhere."}
              </Typography>
            )}
          </Box>
        </Card>
      </Stack>
      {clearing && (
        <ConfirmDialog title="Delete all conversations?" confirmLabel="Delete all" busy={clear.isPending} onClose={() => setClearing(false)}
          onConfirm={() => { select(null); clear.mutate(undefined, { onSuccess: () => setClearing(false) }); }}>This cannot be undone.</ConfirmDialog>
      )}
    </>
  );
}
