# punland-api

FastAPI backend for Tune Story. See the repository's `CLAUDE.md` for commands and deploy.

## Sign-in

Every save and chat turn is a signed-in Google account's (`auth.py`; openspec `accounts`).

- `GET /auth/config` answers `{"google_client_id"}`: the public OAuth client id, or null while
  sign-in isn't set up (the game then says so and offers nothing to play).
- `POST /auth/google` `{"code", "nonce"}` takes the authorization code Google sent the site back
  with (to `<site>/auth/callback`, the only redirect URIs registered; the `Origin` must be one of
  the CORS origins), trades it with the client secret for the ID token, checks that against
  Google's keys (signature, `aud`, `iss`, `exp`, the nonce, `email_verified`) and answers `{"token", "expires_at", "name", "email", "site"}`. The token is
  the API's own session: send it as `Authorization: Bearer <token>`. It holds only the account's
  `sub` and the site; the database keys saves by a UUID derived from `sub`, never the email.
- `POST /auth/google/idtoken` `{"credential", "nonce"}` is the Android app's sign-in: the ID token
  itself, checked and answered the same way. The token must also be one an Android app asked for:
  one whose `azp` is missing or is the web client, as from a website's sign-in, gets 401. Each
  refused token logs why (`id token sign-in refused: ...`). Each Google sign-in gives a session
  here once; one already used here or at `/auth/google` gets 401. The used ones are kept in
  memory, so the API
  must stay one process, and ID tokens issued before it started or in the minute after are refused
  too (`SETTLE` in `auth.py`, tied to `healthcheckTimeout` in `railway.toml`): for up to a minute
  after a start, signing in from the Android app can fail and has to be tried again.
- From dev origins (`PUNLAND_DEV_ORIGINS`, default `https://punland-dev.pages.dev` and the dev
  Android app `https://punland-dev-app.interstellarai.net`, told by the `Origin` header) only
  Annie's collaborators sign in (both via `/auth/google` and native Android `/auth/google/idtoken`): the API passes the
  ID token to Annie's `POST /api/auth/google/collaborator`, which answers whether that account is
  on its `ALLOWED_EMAILS` (fails closed). Anyone else gets 403 `dev-collaborators-only`. Dev
  sessions work only from dev origins, production ones only elsewhere, and each site has its own
  saves.
- `GOOGLE_CLIENT_ID` (public), `GOOGLE_CLIENT_SECRET` (Annie's client's, copied from Annie's
  Railway service) and `PUNLAND_SESSION_SECRET` (32+ random bytes) turn it on; with any unset
  nobody can sign in, and `/saves` and `/dialogue/turn` answer 401. A session secret that is set but
  shorter than 32 bytes stops the API from starting (`openssl rand -hex 32` makes one).
  `PUNLAND_SESSION_HOURS` (168) is how long a session lasts. For local development,
  `PUNLAND_TEST_LOGIN=1` opens `POST /auth/test` `{"sub"}` (a session with no Google), which the
  Vite dev server offers as "Test sign-in"; it is off on Railway and with `PUNLAND_ENV=production`
  whatever the variable says. `scripts/setup-google-login.sh`
  sets them up.

## Saves

`GET`, `PUT` and `DELETE /saves?slot=<n>` keep the signed-in account's autosave (slot 0 by
default). The save is an opaque JSON object; `GET` answers 204 when there is none.
`POST /saves/import` `{"player": <old anonymous id>, "game": <its save, optional>}` brings a game
played before sign-in (keyed by the browser's old `X-Player-Id`) into the account, with its
conversations.

- `DATABASE_URL` is the Postgres URL, authenticating as the app's own role (`punland`, or
  `punland_staging` on staging) through the session pooler on port 5432. Don't add
  `options=-c search_path=...`: the role's own search path picks its schema.
- Without `DATABASE_URL`, or when it is malformed, the database is down or a migration fails at
  startup, `/saves` answers 503 and the rest of the API keeps running. The game falls back to the
  save in the browser.
- Migrations (Alembic) live in `src/punland_api/migrations/versions/` and run at startup. To add
  one, copy `0002_conversations.py`, chain `revision`/`down_revision`, and change the table in
  `saves.py` to match (a test checks each migrated table against it). Use unqualified table names
  and plain `import a.b as c` lines: the unsafe-change check reads every added line under
  `migrations/` as SQL.

## Account data

A signed-in player's own data (`account_data.py`; openspec `accounts`, "Your data"), for the whole
Google account: both sites and every save slot.

- `GET /account/data` streams one JSON object: `exported_at`, the opaque `account` id, then a list
  per table, and `conversations_not_stored` (those held only in memory). Saves and conversations say
  their `site` and `slot`. 503 when the database is unusable.
- `DELETE /account/data` deletes all of it in one transaction (204), after waiting for the player's
  running chat turns. A turn (or restore) that overlaps the deletion is answered, but its
  conversation is not stored. The day's counts in `model_calls` stay until the UTC day ends, so deleting
  doesn't hand out a new daily allowance.
- `?player=<old anonymous id>` (a UUIDv4, else 422) includes a game from before sign-in, on either.
- Tables are found in `saves.metadata`: by a `player_id` column (`Account.player`) or an `account`
  column (`Account.id`). Key a new table one of those ways and both routes cover it.
- Slots are those `PUNLAND_SAVE_SLOTS` allows now: after lowering it, rows in the slots above are
  no longer reached.

## Dialogue

`POST /dialogue/turn` (signed in, body `{"game", "character", "reply", "carrying", "state"}`,
`game` the id of the bundle game being played, absent or null for Tune Story, `reply`
null to start, `carrying` the item ids the cat carries, for the character's `must_say` lines) answers `{"line", "options": [{"text"}], "ended"}`, plus `"fired"`
when the character set off one of its triggers (dialogue spec, "Objectives and triggers"). A sheet's
`triggers` (id, plain-words `condition`, engine `when`, `line`) that the turn's `state.plan` names
and that are not in its `fired` are offered to the model as the `fire_trigger` tool; a call
of it is followed by a second call (`tool_choice: none`) for the line. The game checks a fired
trigger again before running its effects, which only the game's content holds.

`state.plan` (`facts.PromptPlan`) names what applies now, worked out by the game: this backend
checks a condition's shape when it loads a sheet, but never whether it holds. A sheet's entries are
named by `facts.part_id`, a hash of their `when`; those without one are always told. An id the
sheet, `says.json` or the hints don't have answers 400
(`{"message": "unknown plan ids", "unknown": {"<field>": [ids], "deals": [ids]}}`), before any
allowance is taken. `state` without a plan, from a page older than it, gets the canned line with
`reason: "unavailable"` here and 400 from the two AI lab routes below.

Tune Story's character sheets are content data in `src/punland_api/content/characters/<id>.json`.
Another game's are the `characters/<id>.json` its bundle's manifest lists, read from
`https://punland.interstellarai.net/bundles/<game>/` and kept for 5 minutes (`bundles.py`).

- `REQUESTY_API_KEY` is the Requesty key (server-side only); `PUNLAND_DIALOGUE_MODEL` overrides
  the model. The privacy policy (`frontend/public/privacy.html`) names each model's provider: before
  this or `PUNLAND_CAT_OPTIONS_MODEL` moves to another provider, update it there.
  Without a key, or when the model fails, the character answers without the model
  (`conversation.scripted`: a just-fired Show trigger/deal line, or its canned / `notYet` line with
  `ended: true`, no options), and the game panel offers what the character can still do without the
  AI.
- `REQUESTY_API_KEY_DEV` is the dev site's own Requesty key: the chats, songs and boards of
  sessions signed in on the dev site (`PUNLAND_DEV_ORIGINS`) go out on it, so -dev's spend shows
  apart from the live game's. Unset, the dev site uses `REQUESTY_API_KEY` too. Agents' evals and
  scripts use a third key of their own, never either of these.
- Each Google account gets `PUNLAND_ACCOUNT_TURNS_PER_DAY` (500) model-backed turns per UTC day,
  shared across every character. The live site's are kept in the database, so a restart doesn't
  reset them; the dev site's are counted apart, `PUNLAND_DEV_LIMIT_FACTOR` times as many, in memory.
  Past that, characters answer without the model until the day turns over.
- Conversations are kept per player and character in the `conversations` table (a bundle
  game's character under `<game>/<character>`, a character of a game played from Annie under
  `annie/<digest of project and character>`), next to the save;
  `DELETE /saves` (New game) clears them. Without a usable database they are kept in memory.
- Dev-only AI lab & device-play routes (`POST /dialogue/prompt` and `POST /dialogue/evaluate`,
  allowed only for dev sessions or local `PUNLAND_TEST_LOGIN=1` servers outside production; 403 on
  production): `/dialogue/prompt` takes the same body as `/dialogue/turn` plus stateless `history`
  and `settled` (or `use_store: true` to read the player's stored conversation) and returns the
  exact `messages` and `tools` `conversation.prepare` builds without calling the model or storing
  anything; `/dialogue/evaluate` takes `raw_text` and `tool_calls` from an on-device model and
  runs them through `parse_answer`, `fired_triggers`, and `conclude`/`scripted` so device replies
  are judged by the same rules as server replies (with `record: true`, cleanly parsed turns are
  persisted in `DialogueStore` while unparseable replies leave the store untouched for fallback).
- Prompt snapshots (`tests/snapshots/<character>/<state>.txt`, checked by
  `tests/test_prompt_snapshots.py`) pin what each key Act 1 character is told across states
  (`build_npc_messages`, `build_cat_options_messages`, `build_messages`, and `fire_tool`) against
  a frozen copy of the story in `tests/snapshots/story/` so routine story syncs don't break CI.
  When engine prompt building changes, run `python tests/prompt_snapshots.py` (from `backend/`)
  to rewrite the `.txt` files, and review `git diff tests/snapshots` in the PR. To refresh the
  frozen story copy from `src/punland_api/content/` as well, run
  `python tests/prompt_snapshots.py --take-story`; if a story change alters flags or adds deals,
  update the `facts` in `tests/snapshots/<character>/<state>.json` to match.
  What applies in each state is in `<state>.plan.json`, written by the engine. After changing the
  facts, or the frozen story (with `--take-story` too), run
  `npx vitest run tests/unit/content/prompt-snapshots.test.ts -u` (from `frontend/`), then
  `python tests/prompt_snapshots.py` again to render the `.txt` files from the new plans.
  `deal-fixture/` is the doorman of `frontend/tests/fixtures/prompt/doorman.json`, once per state of
  a deal: `npx vitest run tests/unit/deal-prompts.test.ts -u` writes its `.json` files, and
  `python tests/prompt_snapshots.py` after it the `.txt` files.

## Limits

Counted per client address (`limits.py`). IPv6 addresses count per /48, so people who share one
share its limits, as behind one IPv4 address. Request rates and the counts per address are in memory,
and a restart resets them. The live site's model calls for everyone together and each account's
model calls and chat turns are kept in the database (`usage.py`): written every minute and on
shutdown, and read back at startup.

Off Railway the address is the socket's. On Railway, with `PUNLAND_PROXY_KEY` set:

- a request with that key in `X-Punland-Proxy-Key` came through our own Cloudflare zone, and counts
  by its `CF-Connecting-IP`;
- one without it that carries `CF-Connecting-IP` counts with all others like it, as one client;
- one with neither counts by the `X-Real-IP` Railway's edge sets.

While `PUNLAND_PROXY_KEY` is unset, the address is `X-Real-IP`, or `CF-Connecting-IP` when that is
any Cloudflare address, so a request through somebody else's Cloudflare zone is believed too. The
log warns of it at startup.

To set the key up:

1. Make one with `openssl rand -hex 32`. It never goes in the repository.
2. In Cloudflare, zone `interstellarai.net`, add a Modify Request Header transform rule: when the
   hostname equals `punland-api.interstellarai.net`, **set static** `X-Punland-Proxy-Key` to the
   key (set, not add, so it replaces any copy the caller sent).
3. Then set `PUNLAND_PROXY_KEY` to the same value in Doppler (`shared/prd_punland`), synced to
   Railway.

With the variable set and the rule missing or different, all players share one client's limits, and
the log warns once ("without the proxy key"): unset the variable until the rule is right. To turn it
off, unset the variable first, then remove the rule. To rotate the key, unset the variable, change
the rule, then set the new value.

The limits:

- Requests: `POST /dialogue/turn` 20 at once then 20 a minute; `PUT`/`DELETE /saves` and
  `GET /saves` 30 at once then 30 a minute each; `GET` and `DELETE /account/data` 5 a minute
  together. Past that, 429.
- Model calls per UTC day: `PUNLAND_DAILY_MODEL_CALLS` (5000) for everyone together and
  `PUNLAND_CLIENT_MODEL_CALLS` (1200) per address. Each call counts, so a turn that calls the
  model twice counts twice. Past either, the character says its canned line, as when the model
  is unavailable.
- Storage: at most `PUNLAND_MAX_SAVES` (10000) saves and `PUNLAND_MAX_STORAGE_MB` (50) MB in
  the `saves` and `conversations` tables together. Past either, a new player's save answers 507
  and stays in the browser, and a new conversation is kept in memory; players already stored keep
  saving. One address starts at most 20 new players' saves a day (429 past that).
- Play events and feedback (constants in `telemetry.py`), apart from `PUNLAND_MAX_STORAGE_MB`, so
  they never cost a player their save. Per UTC day: 5000 events and 30 reports from one account,
  20,000 events and 100 reports from everyone together, counted in the database with the rows
  stored, so a restart doesn't reset them. In total: about 100 MB of events and 50 MB of feedback,
  measured at least hourly while they come in. Past any of these, events are dropped (204) and
  feedback answers 429 for the day's limits or 507 when its storage is full; the log warns when
  storage or a day's limit for everyone is full. Events are pruned after 180 days, feedback after
  365.
- Per Google account, whatever the address: `PUNLAND_ACCOUNT_TURNS_PER_DAY` (500) chat turns a
  day (above), save writes `PUNLAND_ACCOUNT_SAVE_BURST` (10) at once then
  `PUNLAND_ACCOUNT_SAVES_PER_MINUTE` (20) a minute (429 past that), saves of at most
  `PUNLAND_MAX_SAVE_KB` (512) KiB (413), and `PUNLAND_SAVE_SLOTS` (1) save slots (422 for others).
  `POST /auth/google` is limited to 10 a minute per address and `POST /saves/import` to 5.
- Every response carries `Strict-Transport-Security` (with `includeSubDomains`),
  `X-Content-Type-Options: nosniff` and `Content-Security-Policy: frame-ancestors 'none'`. Those
  under `/auth/` and `/saves` also carry `Cache-Control: no-store`. The one exception is the bare
  500 "Internal Server Error" of an unhandled exception, which carries none of these.
- Improv chat lengths (read at startup): a typed reply is at most `PUNLAND_REPLY_MAX_CHARS` (300)
  characters (422 past that; the game's input stops there too and counts them); a character's line
  is at most `PUNLAND_LINE_MAX_CHARS` (280), cut at its last full sentence; each model call is sent
  the last `PUNLAND_HISTORY_EXCHANGES` (10) exchanges of the conversation; and the model is asked
  for at most `PUNLAND_DIALOGUE_MAX_TOKENS` (300) tokens, which covers the line, three suggested
  replies and the JSON around them; a call that offers a character's triggers gets
  `PUNLAND_TRIGGER_MAX_TOKENS` (1024), room for Haiku 5.5's own thinking before its answer. The game's reply box stops at 300 characters whatever the
  backend's setting, so a lower `PUNLAND_REPLY_MAX_CHARS` refuses some typed replies.
