# Annie sync and mirror

## How the game bundle sync runs

Game content authored in Annie is synced into this repository by
[`.github/workflows/story-sync.yml`](../../.github/workflows/story-sync.yml) running
[`scripts/story-sync.mjs`](../../scripts/story-sync.mjs):

- **Schedule and triggers:** runs daily at `05:00 UTC` (`0 5 * * *`), on manual
  `workflow_dispatch`, and on `repository_dispatch` (`types: [annie-export]`, so Annie can
  trigger a sync after a save).
- **What it writes:** fetches `GET https://annie.interstellarai.net/api/projects/<ANNIE_PROJECT_ID>/game/export`
  and writes files according to [`.annie-bundle`](../../.annie-bundle) (`content/`, `assets/models.json`,
  `characters/`), pruning stale `.json` files in directory-mapped folders while leaving code
  (such as `index.ts`) and symlinks untouched. If Annie refuses the export (for example, on
  lint errors), the workflow prints Annie's error, fails, and writes nothing.
- **Branch, PR, and auto-merge:** when nothing changed, nothing is pushed and no PR is opened.
  When files change, the workflow commits to `story/annie-sync` (building on top of the branch
  while its PR is open so fix-up commits survive, or starting fresh from `main` otherwise),
  opens or updates one PR to `main`, and enables auto-merge (`gh pr merge --auto --squash`) so
  the PR lands automatically once CI is green.

### Triggering a sync by hand

From GitHub Actions: open **Actions → Story sync from Annie → Run workflow**, or run:

```bash
gh workflow run story-sync.yml -R alexsiri7/punland
```

To test the bundle writer locally without pushing:

```bash
ANNIE_API_TOKEN=<token> ANNIE_PROJECT_ID=<project-id> node scripts/story-sync.mjs
```

### Repository secrets

- **`ANNIE_PROJECT_ID` and `ANNIE_API_TOKEN`** (shared with `annie-snapshots.yml`): authenticate
  the export request to Annie. If either is unset, the workflow prints a notice and exits `0`.
  Because Annie's `snapshots` personal API token scope only reaches snapshot upload routes while
  `/game/export` requires a `game-export` token, you may set an optional **`ANNIE_EXPORT_TOKEN`**
  secret with `game-export` scope (it takes precedence over `ANNIE_API_TOKEN` when present).
- **`STORY_SYNC_TOKEN` (required for CI on sync PRs):** a PR opened with the default
  `GITHUB_TOKEN` does not trigger GitHub Actions CI workflows, so auto-merge will wait forever
  on required checks. Add a fine-grained personal access token named `STORY_SYNC_TOKEN` with
  `Contents: Read and write` and `Pull requests: Read and write` on `alexsiri7/punland`; the
  workflow uses it for checkout, push, PR creation, and auto-merge, falling back to
  `GITHUB_TOKEN` when unset.

---

## Annie is trusted

Production depends on Annie's security, and that is accepted. The owner decided on 8 December 2026
([#525](https://github.com/alexsiri7/punland/issues/525#issuecomment-7511798960)) that story sync
pull requests merge once CI is green, with no owner gate. So whoever can change the game in Annie,
or control the export Annie serves, can change what players see and the character sheets the
dialogue AI is prompted with, without anyone here reviewing it first. Protecting Annie's accounts,
tokens and server is part of protecting this game.

What stands between Annie and production:

- **CI, for the folders a sync pull request changes.** The required `ci` check runs the content
  validators, unit and e2e tests when `frontend/` changes, and the backend's tests when `backend/`
  does. A sync of character sheets alone changes only `backend/`, so it gets only the backend's
  tests. All of these catch a story that is broken, not one that is hostile.
- **The bundle writer, where [`scripts/story-sync.mjs`](../../scripts/story-sync.mjs) is what
  writes the export.** It writes only to the places [`.annie-bundle`](../../.annie-bundle) maps, and
  refuses the whole bundle, before writing anything, if a path would leave them, enter `.git` or go
  to a symlink. It does not follow redirects when fetching. It limits where files go, not their type
  or what they say: the mapped folders also hold code, so the trust is not limited to story text.

The Claude scheduled task that
[`.github/workflows/annie-watch.yml`](../../.github/workflows/annie-watch.yml) starts has its
instructions outside this repository. Don't count on the bundle writer's checks for its pull
requests: nothing here enforces them.

---

## Story bible mirror (`story/annie/`, read-only)

The files in this directory are a read-only mirror of the game's story bible in Annie,
previously written by `ops/cron/story-sync.sh` from a read-only database session. Annie does
not currently expose a token-accessible HTTP endpoint for the structured story bible mirror
or open snapshot annotation IDs, so `.github/workflows/story-sync.yml` leaves this directory
untouched. Change the story in Annie rather than editing these files by hand.

`story/CANON.md` is the curated story the game implements. Anything tentative, hedged or
tagged `open` goes to `story/PENDING.md` instead.

A location can also carry:

- `location/<slug>/<NN>-<kind>.webp`: its images (reference, mood or sketch), in
  Annie's order. The location's Markdown file lists them with their captions.
- `location/<slug>.map.json`: its top-down map. `widthM` × `heightM` metres;
  each item has a `kind` (object, character, exit, area, note), a `label`, a
  `description`, its centre `x`, `y` and size `w`, `h` in metres from the map's
  top-left corner (y down), `rotation` in degrees clockwise, an area's `points`
  relative to its centre, and an optional `link` to a story object by `name` and
  `slug` (the path of its file here, without `.md`; `null` when the linked
  object was deleted). `background` is the image the map is drawn over, `null`
  when the map has none.
- `location/<slug>.review.md`: notes and name or description changes the owner
  made on game snapshots of the location and that are not resolved yet. Regions
  are in the snapshot's screenshot pixels; the screenshot itself is not here,
  the block names its build and sha256, or says `pruned` when that snapshot is
  gone.
