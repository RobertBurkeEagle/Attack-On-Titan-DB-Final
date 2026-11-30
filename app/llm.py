"""'Ask the Wiki': natural-language question -> one MySQL SELECT -> rows -> grounded answer.

Safety layers:
  1. Executes through a separate MySQL account that only has GRANT SELECT.
  2. sqlglot validates a single SELECT/WITH(UNION) statement, no write/DDL nodes.
  3. LIMIT is forced to <= 200; MAX_EXECUTION_TIME = 5s; session is READ ONLY.
  4. Answer is generated only from the returned rows (0 rows -> fixed 'not in database' reply).
"""
from __future__ import annotations

import datetime as dt
import decimal
import json
import os
import re
from functools import lru_cache

import sqlglot
from sqlglot import exp
from sqlalchemy import inspect, text

from .db import get_readonly_engine

MAX_ROWS = 200
FORBIDDEN = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command,
             exp.TruncateTable, exp.Merge, exp.Grant, exp.Set, exp.Use, exp.Into, exp.Lock)


class AskError(Exception):
    def __init__(self, message: str, status: int = 400, sql: str | None = None):
        super().__init__(message)
        self.message, self.status, self.sql = message, status, sql


def model_name() -> str:
    return os.getenv("LLM_MODEL", "claude-sonnet-5-5")


def _client():
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        raise AskError("The LLM is not configured on this server (ANTHROPIC_API_KEY missing).", 503)
    import anthropic
    return anthropic.Anthropic(api_key=key, timeout=45.0, max_retries=1)


@lru_cache(maxsize=1)
def schema_prompt() -> str:
    eng = get_readonly_engine()
    insp = inspect(eng)
    lines = []
    for t in sorted(x for x in insp.get_table_names() if x != "alembic_version"):
        cols = ", ".join(f"{c['name']} {str(c['type']).split('(')[0]}" for c in insp.get_columns(t))
        fks = "; ".join(f"{','.join(fk['constrained_columns'])} -> {fk['referred_table']}.{','.join(fk['referred_columns'])}"
                        for fk in insp.get_foreign_keys(t))
        lines.append(f"TABLE {t}({cols})" + (f"\n  FKs: {fks}" if fks else ""))
    lines.append("VIEW vw_character_profile(character_id, name, slug, gender, status, species, birthplace, "
                 "primary_organization, primary_rank, titans_held, episode_appearances, chapter_appearances)")
    lines.append("PROCEDURES (not callable here, for reference): sp_titan_lineage(titan_name), sp_character_appearances(character_id)")
    with eng.connect() as c:
        def vals(sql):
            return [str(r[0]) for r in c.execute(text(sql))]
        samples = {
            "species.name": vals("SELECT name FROM species"),
            "characters.status": ["Alive", "Deceased", "Unknown"],
            "characters.gender": ["Male", "Female"],
            "nine_titans.name": vals("SELECT name FROM nine_titans"),
            "organizations.name (sample)": vals("SELECT name FROM organizations ORDER BY name LIMIT 20"),
            "seasons.number": vals("SELECT number FROM seasons ORDER BY number"),
            "relationship_types.name (sample)": vals("SELECT name FROM relationship_types ORDER BY name LIMIT 15"),
            "voice_actors.language": ["Japanese", "English"],
        }
    lines.append("SAMPLE VALUES: " + json.dumps(samples, ensure_ascii=False))
    return "\n".join(lines)


SQL_SYSTEM = """You translate questions about the Attack on Titan wiki database into ONE MySQL 8 SELECT statement.
Rules:
- Output only the SQL inside a ```sql fenced block. No explanation.
- Exactly one SELECT (CTEs/UNION allowed). Never write INSERT/UPDATE/DELETE/DDL.
- Use only tables, columns and views in the schema below. Prefer readable columns (names, not ids).
- Use LIKE for fuzzy name matching. Add ORDER BY and a LIMIT of at most 200.
- If the question cannot be answered from this schema, output: SELECT 'unanswerable' AS note;

SCHEMA:
{schema}
"""

ANSWER_SYSTEM = """You answer questions about the Attack on Titan wiki database.
Use ONLY the JSON rows provided; never add outside knowledge about the series.
Be concise (1-4 sentences or a short list). If rows are truncated, say the list is partial.
If the rows do not actually answer the question, say the database does not contain that."""


def _text(resp) -> str:
    return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()


def extract_sql(raw: str) -> str:
    m = re.search(r"```(?:sql)?\s*(.*?)```", raw, re.S | re.I)
    return (m.group(1) if m else raw).strip().rstrip(";")


def validate_sql(sql: str) -> str:
    """Return a safe, LIMIT-capped version of `sql` or raise AskError."""
    try:
        stmts = sqlglot.parse(sql, read="mysql")
    except sqlglot.errors.ParseError as e:
        raise AskError(f"Generated SQL could not be parsed: {e}", 422, sql)
    stmts = [s for s in stmts if s is not None]
    if len(stmts) != 1:
        raise AskError("Only a single SQL statement is allowed.", 422, sql)
    tree = stmts[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.With)) and not (
            isinstance(tree, exp.Subquery)):
        raise AskError("Only SELECT statements are allowed.", 422, sql)
    if any(tree.find(f) for f in FORBIDDEN) or tree.find(exp.Anonymous) and any(
            str(a.this).upper() in {"SLEEP", "BENCHMARK", "LOAD_FILE"} for a in tree.find_all(exp.Anonymous)):
        raise AskError("The generated SQL contains a forbidden operation.", 422, sql)
    limit = tree.args.get("limit")
    try:
        cur = int(limit.expression.name) if limit is not None else None
    except (ValueError, AttributeError):
        cur = None
    if cur is None or cur > MAX_ROWS:
        tree = tree.limit(MAX_ROWS)
    return tree.sql(dialect="mysql")


def _jsonable(v):
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    return v


def run_select(sql: str) -> tuple[list[str], list[list]]:
    eng = get_readonly_engine()
    with eng.connect() as c:
        c.exec_driver_sql("SET SESSION TRANSACTION READ ONLY")
        c.exec_driver_sql(f"SET SESSION MAX_EXECUTION_TIME={5000}")
        res = c.exec_driver_sql(sql)
        cols = list(res.keys())
        rows = [[_jsonable(v) for v in r] for r in res.fetchmany(MAX_ROWS)]
    return cols, rows


def ask(question: str) -> dict:
    client = _client()
    model = model_name()
    msgs = [{"role": "user", "content": question}]
    sql = None
    last_err = None
    for attempt in range(2):  # one repair attempt if the SQL fails
        resp = client.messages.create(model=model, max_tokens=700,
                                      system=SQL_SYSTEM.format(schema=schema_prompt()), messages=msgs)
        raw = _text(resp)
        try:
            sql = validate_sql(extract_sql(raw))
            cols, rows = run_select(sql)
            last_err = None
            break
        except AskError:
            raise
        except Exception as e:  # SQL error from MySQL (bad column, timeout, ...)
            last_err = str(getattr(e, "orig", e))[:300]
            msgs = msgs + [{"role": "assistant", "content": raw},
                           {"role": "user", "content": f"That SQL failed with: {last_err}\nReturn a corrected single SELECT."}]
    if last_err:
        raise AskError(f"The generated SQL failed to run: {last_err}", 422, sql)
    if rows and cols == ["note"] and rows[0][0] == "unanswerable":
        rows = []
    if not rows:
        return {"question": question, "sql": sql, "columns": cols, "rows": [],
                "answer": "The database doesn't contain that information.", "model": model}
    payload = json.dumps({"columns": cols, "rows": rows}, ensure_ascii=False)[:24000]
    ans = client.messages.create(
        model=model, max_tokens=500, system=ANSWER_SYSTEM,
        messages=[{"role": "user", "content": f"Question: {question}\n\nRows (JSON, {len(rows)} rows):\n{payload}"}])
    return {"question": question, "sql": sql, "columns": cols, "rows": rows,
            "answer": _text(ans), "model": model}
