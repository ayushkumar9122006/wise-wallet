# WiseWallet frontend

React 18, TypeScript, Vite, MUI 5, TanStack Query, react-hook-form with zod, ApexCharts.

```bash
npm ci
```

```bash
npm run dev
```

The development server runs on <http://localhost:5173> and passes `/api` to `http://localhost:8000`
(`API_PROXY` changes that). `npm run lint`, `npm test` and `npm run build` check the code.

## Layout

| Folder | Contents |
|---|---|
| `src/api` | HTTP client with session renewal, response types, `useGet` and `useAction` |
| `src/auth` | Who is signed in |
| `src/shell` | Navigation, sign-in layout, error pages |
| `src/pages` | One file per screen, loaded when first opened |
| `src/features` | Parts shared by several screens, such as the transaction dialog |
| `src/components`, `src/charts` | Building blocks without knowledge of the API |
| `src/test` | Tests: the whole app against a mocked API |

## Conventions

- **Money is a decimal string** from the API to the screen. Convert to a number only to draw or format it. Totals come from the server.
- Every screen shows its loading, empty and error state; `Loaded` handles two of them.
- Changes go through `useAction`, which refreshes everything on screen, because nearly all of it derives from the same transactions.
- The access token stays in memory. Never put tokens or financial data in `localStorage`.
- Colour never carries meaning alone, and every chart is also available as a table.
