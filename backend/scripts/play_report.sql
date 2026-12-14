-- Where players get stuck: read-only queries over play_events and feedback (telemetry.py).
-- Run them in the punland schema (prod) or punland_staging, e.g. through Supabase's SQL editor.
-- site = 'prod' is the live game; 'dev' is the dev site (Annie's collaborators playtesting).

-- 1. Players and active minutes, by day.
SELECT date_trunc('day', at) AS day, count(DISTINCT account) AS players,
       count(*) FILTER (WHERE kind = 'active') AS active_minutes
FROM play_events WHERE site = 'prod' GROUP BY 1 ORDER BY 1 DESC LIMIT 30;

-- 2. The goal funnel: how many players reached each goal.
SELECT data->>'goal' AS goal, count(DISTINCT account) AS players
FROM play_events WHERE site = 'prod' AND kind = 'goal' GROUP BY 1 ORDER BY 2 DESC;

-- 3. Stuck: active minutes spent with each goal open (from the heartbeats), per player.
SELECT goal, count(DISTINCT account) AS players,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY mins) AS median_minutes,
       max(mins) AS most_minutes
FROM (
  SELECT account, g AS goal, count(*) AS mins
  FROM play_events, jsonb_array_elements_text(data->'goals') AS g
  WHERE site = 'prod' AND kind = 'active'
  GROUP BY account, g
) per_player GROUP BY goal ORDER BY median_minutes DESC;

-- 4. Where players stopped: the act, room and open goals of each player's last heartbeat,
--    for players not seen in 3 days.
SELECT data->>'act' AS act, data->>'room' AS room, data->'goals' AS open_goals, count(*) AS players
FROM (
  SELECT DISTINCT ON (account) account, at, data FROM play_events
  WHERE site = 'prod' AND kind = 'active' ORDER BY account, at DESC
) last WHERE at < now() - interval '3 days'
GROUP BY 1, 2, 3 ORDER BY players DESC LIMIT 30;

-- 5. Things players try that come to nothing: an item on a hotspot with no progress after.
SELECT data->>'item' AS item, data->>'hotspot' AS hotspot, count(*) AS tries,
       count(DISTINCT account) AS players
FROM play_events
WHERE site = 'prod' AND kind = 'interact' AND data ? 'item'
  AND NOT (data->'came' ?| array['used', 'goalReached', 'itemAdded', 'triggerFired', 'conversationStarted'])
GROUP BY 1, 2 ORDER BY tries DESC LIMIT 30;

-- 6. Hints asked, by what they were about.
SELECT data->>'target' AS about, count(*) AS asked, count(DISTINCT account) AS players
FROM play_events WHERE site = 'prod' AND kind = 'hint' GROUP BY 1 ORDER BY 2 DESC;

-- 7. Page errors.
SELECT data->>'message' AS message, count(*) AS times, count(DISTINCT account) AS players, max(at) AS last
FROM play_events WHERE kind = 'error' GROUP BY 1 ORDER BY 2 DESC LIMIT 20;

-- 8. Feedback, newest first.
SELECT at, site, context->>'act' AS act, context->>'room' AS room, message
FROM feedback ORDER BY at DESC LIMIT 50;

-- 9. Eye-button hints pressed, by room and target (strongest "what do I do next?" friction signal).
SELECT data->>'room' AS room,
       coalesce(data->>'targetKind', 'none') || ':' || coalesce(data->>'targetId', '') AS target,
       count(*) AS presses,
       count(DISTINCT account) AS players
FROM play_events WHERE site = 'prod' AND kind = 'eyeHint'
GROUP BY 1, 2 ORDER BY presses DESC LIMIT 30;

-- 10. Puzzle completion & time-to-solve (goalAdded -> goal reached, per session).
WITH added AS (
  SELECT session, data->>'goal' AS goal, min(at) AS started_at
  FROM play_events WHERE site = 'prod' AND kind = 'goalAdded'
  GROUP BY 1, 2
),
reached AS (
  SELECT session, data->>'goal' AS goal, min(at) AS reached_at
  FROM play_events WHERE site = 'prod' AND kind = 'goal'
  GROUP BY 1, 2
)
SELECT a.goal,
       count(*) AS sessions_seen,
       count(r.reached_at) AS sessions_reached,
       round(100.0 * count(r.reached_at) / nullif(count(*), 0), 1) AS pct_reached,
       round(percentile_cont(0.5) WITHIN GROUP (
         ORDER BY extract(epoch FROM (r.reached_at - a.started_at)) / 60.0
       )::numeric, 2) AS median_minutes
FROM added a
LEFT JOIN reached r USING (session, goal)
GROUP BY a.goal
ORDER BY pct_reached ASC, median_minutes DESC NULLS LAST;
