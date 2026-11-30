# Deploying to Railway (what you need to run once)

Needs your login, so it is not done automatically.

1. `npm i -g @railway/cli` then `railway login`
2. In the Railway dashboard: **New Project → Deploy from GitHub repo** (this repo), then **+ New → Database → MySQL**.
3. In the app service → **Variables**:
   - `DATABASE_URL` = `${{MySQL.MYSQL_URL}}` (the app rewrites `mysql://` to `mysql+pymysql://`)
   - `READONLY_DATABASE_URL` = same format with the read-only user (step 5)
   - `ANTHROPIC_API_KEY` = your key, `LLM_MODEL` = `claude-sonnet-5-5`
4. The Dockerfile runs `alembic upgrade head` on every boot (creates tables, view, procedures). Generate a public domain under **Settings → Networking**.
5. Populate and create the read-only user from your machine, using the **public** MySQL URL (Variables → `MYSQL_PUBLIC_URL`):
   ```bash
   export DATABASE_URL="mysql+pymysql://root:<pw>@<host>:<port>/railway"
   alembic upgrade head
   python scripts/seed_lookup.py && python scripts/import_wiki.py
   mysql -h <host> -P <port> -uroot -p railway -e "CREATE USER 'aot_ro'@'%' IDENTIFIED BY '<strong pw>'; GRANT SELECT ON railway.* TO 'aot_ro'@'%';"
   ```
   Then set `READONLY_DATABASE_URL=mysql+pymysql://aot_ro:<strong pw>@<internal host>:3306/railway`.
6. Check `https://<domain>/api/health`, `/docs`, the GUI, then re-run screenshots against the live URL:
   `NODE_PATH=$(npm root -g) node scripts/evidence.js https://<domain>`
7. Put the URL in `README.md` and `scripts/build_slides.py` (`LIVE_URL`), then `python scripts/build_slides.py`.
