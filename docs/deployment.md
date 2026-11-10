# Deploying to Vercel

The evening job runs on Vercel and keeps its runs and files in Supabase
([decisions](current-decisions.md#evening-job)). Do every step in a shell that never starts Claude
Code, and never paste a key, password, token or secret into a chat or an issue.

## 1. Accounts

Turn on two-factor authentication for the Vercel and the Supabase account first.

## 2. Supabase

1. New project, region **Americas**. Before **Create**, under Security, untick **Automatically
   expose new tables**. Note the region it gets: Americas gives `us-east-1` or another one, such
   as `us-west-2`.
2. Project Settings → Data API: turn the Data API **off**. Postgres then logs
   `schema "pg_pgrst_no_exposed_schemas" does not exist` every 32 seconds and the Logs page's
   success rate drops; Supabase documents this as harmless.
3. Project Settings → Database → SSL Configuration → **Download certificate**. It must be the
   committed `certs/supabase-root-2021-ca.crt`, so this prints
   `sha256 Fingerprint=80:70:25:AD:50:D4:ED:21:9D:2C:9C:7D:29:9C:00:4F:82:4E:B0:0C:F7:F6:5A:FE:F6:07:D0:7B:72:E6:CA:FA`:

   ```sh
   openssl x509 -in <downloaded file> -noout -fingerprint -sha256
   ```

4. **Connect** → Session pooler: note the host (`aws-…-<region>.pooler.supabase.com`) and the
   user (`postgres.<ref>`). Project Settings → API Keys: note the project URL
   (`https://<ref>.supabase.co`) and the publishable key (`sb_publishable_…`).
5. Storage: three **private** buckets, `evenings`, `raw` and `inputs`. Upload the fetch's seven
   files to the root of `inputs`: `instruments.csv`, `identifier_history.csv`,
   `sector_membership.csv`, `index_membership.csv`, `note.md`, `claim.json`, `config.json`
   ([Fetching real data](development.md#fetching-real-data)); replace a file there to change it.
6. Authentication → Users → Add user: the job user, an email you control, a generated password,
   Auto Confirm on. Copy its UID, then in the SQL editor:

   ```sql
   create policy "job adds objects" on storage.objects for insert to authenticated
     with check (bucket_id in ('evenings', 'raw') and (select auth.uid()) = '<job user id>');
   create policy "job reads objects" on storage.objects for select to authenticated
     using (bucket_id in ('evenings', 'raw', 'inputs') and (select auth.uid()) = '<job user id>');
   ```

   No policy grants UPDATE or DELETE. The secret key bypasses every policy and is never the job's.
   Never delete the job user: without it the job's sign-in fails and no evening is stored. Its
   email is neither account's of section 9.

## 3. Vercel

Create a token (Account Settings → Tokens) with the shortest expiry, scoped to the project when
Hobby offers it, and the project once:

```sh
read -rs VERCEL_TOKEN
VERCEL_TOKEN=$VERCEL_TOKEN vercel project create tradedss-evening
unset VERCEL_TOKEN
```

Project → Settings → Build and Deployment → Framework Preset: **FastAPI**; without it a deploy
fails with `app.py doesn't match any Serverless Functions inside api`.

When the Supabase region is not `us-east-1`, put its Vercel region in `vercel.json` (`regions`)
and commit that first. Project → Settings → Environment Variables, environment **Production**; a
team's Shared variable reaches the job only once it is linked to this project:

| Name | Value | Type |
|---|---|---|
| `CRON_SECRET` | 64 random hex characters | Secret |
| `APCA_API_KEY_ID`, `APCA_API_SECRET_KEY` | the paper-only key pair | Secret |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` | the pooler host, `5432`, `postgres`, `postgres.<ref>` | Config |
| `POSTGRES_PASSWORD` | the database password | Secret |
| `POSTGRES_SSLROOTCERT` | `certs/supabase-root-2021-ca.crt` | Config |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | the project URL, the publishable key | Config |
| `SUPABASE_JOB_EMAIL` | the job user's email | Config |
| `SUPABASE_JOB_PASSWORD` | the job user's password | Secret |

A deployment keeps the variables it was built with: after changing one, Project → Deployments →
the production deployment's menu → **Redeploy**.

## 4. Deploy

From a clean checkout of the commit to deploy:

```sh
read -rs VERCEL_TOKEN
VERCEL_TOKEN=$VERCEL_TOKEN uv run --frozen --offline python scripts/deploy_vercel.py tradedss-evening
unset VERCEL_TOKEN
```

It refuses a dirty checkout, deploys an export of HEAD with its commit and `uv.lock` hash baked
in, and exits with the CLI's status (0 deployed, 1 failed, 2 a usage error or no token).

## 5. Logs

Project → Logs, filtered on `/evening`: each fire prints one
[status line](current-decisions.md#evening-job), for example
`evening d=2026-10-19 fetch=0 demo=0 publish=ok candidates=31 events=0 market=open`; a failed
step's line names its exit, with an `evening: <step>: …` line above it. Hobby keeps a runtime log
one hour; for 12 hours Observability → Vercel Functions still shows each invocation's error,
timeout and CPU, and a stored run shows in Supabase's `calculation_run` table and `evenings`
bucket.

## 6. A missed morning

Before the next session opens, against the project's production domain (Project → Settings →
Domains):

```sh
read -rs CRON_SECRET
printf 'header = "Authorization: Bearer %s"\n' "$CRON_SECRET" | curl -sS --max-time 330 -K - https://<production domain>/evening
unset CRON_SECRET
```

or Project → Settings → Cron Jobs → **Run**. It answers the status line; a fire for an evening
already stored skips. `curl -K -` reads the header from the pipe, so the secret is on no command
line.

## 7. Usage

Supabase → the organization's Usage page: Free holds 500 MB of database and 1 GB of storage, an
evening adds about 1 MB and 9 MB. After the first evening stored in Supabase, delete the local
real data, `.local/alpaca` and `.local/raw`.

## 8. The first morning

From the function log of the first scheduled fire, record on the issue:

- the minute the cron fired, the log line's time;
- `fetch=` and `demo=`, the two exit codes;
- `candidates=`, `events=` and `market=`, the counts and the gate state.

## 9. The site and its sign-in

The web project `tradedss` serves the production build of `web/` and the API's function at
`tradedss.com` ([decisions](current-decisions.md#web-app)); two accounts, yours and Fuat's, open the
evening views.

1. Create the project once, with its own token made as in step 3: `vercel project create tradedss`.
   Leave its Root Directory empty; `web/vercel.json` sets the build whatever preset it starts with.
2. Project → Settings → Domains → **Add Domain** `tradedss.com`, and of the choices it offers,
   redirect `www.tradedss.com` to `tradedss.com`. A domain bought through Vercel needs no DNS
   record, and the HTTPS certificate is issued on its own. Project → Analytics → **Enable**, and
   Project → Speed Insights → **Enable**; the next deploy serves both scripts that
   `web/index.html` loads.
3. Project → Settings → Environment Variables, environment **Production**, on this project's tab:
   `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY`, the values of step 2.4, type Config. The project
   holds no secret: what a token may read is the policy's to decide.
4. Supabase → Authentication → Sign In / Providers: **Confirm email** off (the built-in mail reaches
   only the organization's members, twice an hour); **Allow new users to sign up** stays off.
5. From a clean checkout of the commit to deploy:

   ```sh
   read -rs VERCEL_TOKEN
   VERCEL_TOKEN=$VERCEL_TOKEN uv run --frozen --offline python scripts/deploy_vercel.py --web tradedss
   unset VERCEL_TOKEN
   ```

   It deploys HEAD's `web/` tree beside the API's function and its Python project, and exits as the
   job's deploy does. It refuses `--web` with any other project and `tradedss` without `--web`
   (exit 2): the job's project given the site would lose its function and cron, and `tradedss`
   given the job would get them.
6. Turn **Allow new users to sign up** on, open both accounts at
   `https://tradedss.com/#/login?signup`, each with a generated password, and turn it off again.
7. Authentication → Users: copy both UIDs, then in the SQL editor:

   ```sql
   create policy "accounts read evenings" on storage.objects for select to authenticated
     using (bucket_id = 'evenings' and (select auth.uid()) in ('<your id>', '<Fuat id>'));
   ```

8. Record on the issue, outcomes only:
   - a further sign-up shows "Sign-up is closed.";
   - both accounts sign in and see the newest evening, and the next day, the browser closed in
     between, the evenings open without the form;
   - this query lists SELECT on `evenings` as the only grant to the two accounts:

     ```sql
     select policyname, cmd, roles, qual from pg_policies where schemaname = 'storage' and tablename = 'objects';
     ```

   - the first listing after 15 minutes without a request: its time (under 5 s) and the number of
     sets;
   - the job project's next fire is unaffected.

## 10. The alarm

Each fire pings a check at Healthchecks.io, outside the job, which emails you when a fire fails or
stays silent ([decisions](current-decisions.md#evening-job)).

1. Sign up at `healthchecks.io`, free, with the address the alarm should reach.
2. **Add Check**, named `tradedss-evening`. On its page, Schedule → **Change Schedule** → **Cron**:
   Cron Expression `0 11 * * *`, Server's Time Zone `UTC`, Grace Time `65` `minutes`. Notification
   Methods: your email on.
3. Copy the ping URL from **How To Ping**. It is a secret, like a key. On the job project, Project →
   Settings → Environment Variables, environment **Production**, on this project's tab:
   `EVENING_ALARM_URL`, that URL, type Secret.
4. Deploy as in section 4. The dashboard's **Redeploy** rebuilds the old upload, without the alarm's
   code.
5. Test it and arm it from your shell: a new check goes late only after its first ping. Paste the
   URL at the prompt, which shows nothing:

   ```sh
   read -rs ALARM_URL
   ```

   The fail ping prints `OK`; the check goes down and the email arrives:

   ```sh
   printf 'url = "%s/fail"\n' "$ALARM_URL" | curl -sS --max-time 10 --data 'a test of the alarm' -K -
   ```

   The success ping prints `OK` and the check is back up:

   ```sh
   printf 'url = "%s"\n' "$ALARM_URL" | curl -sS --max-time 10 -K -
   ```

6. Test the deadline: set the schedule to `* * * * *` with a Grace Time of `1` `minutes`. Within some
   minutes the check goes down and the email arrives. Set it back to `0 11 * * *` and `65` `minutes`,
   then send the success ping again, since a check that is down stays down, without a second email,
   until one comes. Then:

   ```sh
   unset ALARM_URL
   ```

7. Record on the issue, outcomes only:
   - the fail ping's email arrived, on the free plan, and whether it shows the ping's text;
   - the success ping brought the check back up;
   - the deadline test's email arrived and the schedule is restored;
   - the check's log shows the first scheduled fire's success ping at that fire's minute;
   - the deadline's time, with its margin before 13:30Z and 14:30Z.

**An alarm email** means the morning's fire failed or no healthy ping came by 12:05Z. The check's
log keeps a fail ping's lines; read the function's log within the hour (section 5). Press **Run**
(section 6) before the next session opens, 13:30Z under US daylight saving and 14:30Z in winter, and
note the email's time. Never delete the check: a deleted check alarms nobody, and the job only prints
`the ping failed: the watcher did not take it`.
