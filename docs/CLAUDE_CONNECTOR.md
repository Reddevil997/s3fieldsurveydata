# Connecting Claude (admins only)

Superroot, Admin and Assistant Admin accounts can connect their own Claude app to Field Survey.
Claude then works with survey data as that person, with exactly their permissions, inside the
chats they already have. No Anthropic API key is stored on the server.

## Prerequisites (once, on the server)

- `FS_PUBLIC_BASE_URL` is the public `https://` address (see `DEPLOY.md`). The connector's
  OAuth issuer and resource URL are derived from it, so it must match what people type in Claude.
- Caddy already forwards `/mcp`, `/oauth/*` and `/.well-known/oauth*` to the API.
- Check: `curl https://YOUR_DOMAIN/.well-known/oauth-protected-resource/mcp` returns JSON whose
  `resource` is `https://YOUR_DOMAIN/mcp`.

## Add the connector in Claude (each admin)

The app shows these steps with the exact connector URL under **Connect Claude** in the admin menu.

1. In Claude, open **Settings → Connectors → Add custom connector**. On a Team plan an owner may
   need to add it once for the organization first; members then click **Connect**.
2. Name: `Field Survey`. URL: `https://YOUR_DOMAIN/mcp`. Leave the OAuth client fields empty
   (Claude registers itself automatically).
3. Click **Connect**. A Field Survey sign-in page opens: sign in with your app username and
   password. Surveyor accounts are refused. If your account still has a temporary password,
   change it in the app first.
4. Back in a chat, enable the connector from the tools menu and ask, for example,
   "Who am I connected as in Field Survey?"

## How access works

- Access tokens last 1 hour and refresh automatically for 30 days; after that, click Connect again.
- Deactivating or deleting an account cuts off its connector on the next request.
- Every connector action is in the audit log with `via = mcp`.
- To disconnect, remove or disconnect the connector in Claude's settings.

## Tools

Read: `whoami`, users, projects, documents (`read_document_text`), surveys with answers, Field Insights,
recordings and transcripts, dashboard, live positions and coverage (full list in `docs/api/CONTRACT.md`). Write: questionnaire drafts (still need
approval in the app) and impressions (marked as from Claude until an admin reviews them).
