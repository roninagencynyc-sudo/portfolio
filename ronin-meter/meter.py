"""Offline reference for staged context manifests and conservative token accounting.

No adapters, network, real tokenizer, private payloads, or live model calls.
The demo uses whitespace units solely as a reproducible input-size proxy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent / "fixtures" / "context"
TRUSTED_FIXTURE_MANIFEST = "e6c4ca9e45ab527f63dcf0724049d4dafc8d4f796a3e6399fd4a887bb2320b91"
MAX_UNITS = 10**12
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}\Z")


class Hold(ValueError):
    """A fail-closed validation or budget decision."""


def positive(value, name, *, zero=False):
    if type(value) is not int or not (0 if zero else 1) <= value <= MAX_UNITS:
        raise Hold(f"invalid {name}")
    return value


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise Hold("invalid identifier")
    return value


def sha(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


@dataclass(frozen=True)
class Context:
    stage: str
    digest: str
    units: int
    names: tuple[str, ...]
    instruction: str


def plan_context(root: Path, stage: str, *, full: bool = False,
                 manifest_digest: str = TRUSTED_FIXTURE_MANIFEST) -> Context:
    """Load only declared paths for a stage (or all for the baseline)."""
    identifier(stage)
    try:
        root = root.resolve(strict=True)
        manifest_path = root / "manifest.json"
        if manifest_path.is_symlink():
            raise Hold("invalid manifest")
        raw = manifest_path.read_bytes()
        if sha(raw) != manifest_digest:
            raise Hold("manifest digest differs from approved value")
        manifest = json.loads(raw)
        files, stages = manifest["files"], manifest["stages"]
        if type(manifest["version"]) is not int or manifest["version"] != 1:
            raise Hold("unsupported manifest version")
        required = stages[stage]
        if not isinstance(files, dict) or not isinstance(required, list) or not required:
            raise Hold("invalid manifest structure")
        if any(not isinstance(name, str) or name not in files for name in required):
            raise Hold("undeclared required context")
        names = tuple(sorted(files) if full else required)
        if len(set(required)) != len(required) or len(set(names)) != len(names):
            raise Hold("duplicate context reference")
        parts = []
        verified = []
        for name in names:
            if not isinstance(name, str) or not name:
                raise Hold("invalid path")
            rel = PurePosixPath(name)
            if rel.is_absolute() or ".." in rel.parts or rel.as_posix() != name:
                raise Hold("invalid path")
            path = root
            for part in rel.parts:
                path /= part
                if path.is_symlink():
                    raise Hold("symlink forbidden")
            data = path.read_bytes()
            digest = sha(data)
            if digest != files[name]:
                raise Hold("context checksum mismatch")
            parts.append(data.decode("utf-8"))
            verified.append((name, digest))
        instruction = "\n".join(parts)
        seal = sha(canonical({"manifest":sha(raw), "stage":stage, "files":verified}))
        return Context(stage, seal, len(instruction.split()), names, instruction)
    except (KeyError, TypeError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise Hold("missing or invalid required context") from exc


class Meter:
    """Persist only quantitative metadata and content digests.

    Reservations represent a deterministic *planning* budget in proxy units.
    An unresolved attempt blocks further dispatch for the sequential run,
    including after restart. Missing usage retains the reservation and holds it.
    A real integration would need provider tokenization and output caps.
    """

    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
          id TEXT PRIMARY KEY, cap INTEGER NOT NULL, state TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS attempts (
          id TEXT PRIMARY KEY, run_id TEXT NOT NULL, stage TEXT NOT NULL,
          context_hash TEXT NOT NULL, input_limit INTEGER NOT NULL,
          output_limit INTEGER NOT NULL, reserve_units INTEGER NOT NULL,
          receipt_hash TEXT, usage_kind TEXT, input_units INTEGER, output_units INTEGER,
          FOREIGN KEY(run_id) REFERENCES runs(id)
        );
        """)

    def close(self):
        self.db.close()

    def start(self, run_id, cap):
        identifier(run_id)
        positive(cap, "cap")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT cap FROM runs WHERE id=?", (run_id,)).fetchone()
            if row is not None and row != (cap,):
                raise Hold("run id reused with different cap")
            self.db.execute("INSERT OR IGNORE INTO runs VALUES(?,?,?)", (run_id, cap, "OPEN"))

    def reserve(self, run_id, attempt_id, context, output_limit):
        identifier(run_id)
        identifier(attempt_id)
        identifier(context.stage)
        if not isinstance(context.digest, str) or not re.fullmatch(r"[a-f0-9]{64}", context.digest):
            raise Hold("invalid context digest")
        input_limit = positive(context.units, "input size", zero=True)
        output_limit = positive(output_limit, "output limit")
        reserve = positive(input_limit + output_limit, "reservation")
        expected=(run_id, context.stage, context.digest, input_limit, output_limit, reserve)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            existing = self.db.execute(
                "SELECT run_id,stage,context_hash,input_limit,output_limit,reserve_units FROM attempts WHERE id=?", (attempt_id,)
            ).fetchone()
            if existing is not None:
                if existing != expected:
                    raise Hold("conflicting attempt replay")
                return False
            row = self.db.execute("SELECT cap,state FROM runs WHERE id=?", (run_id,)).fetchone()
            if row is None or row[1] != "OPEN":
                raise Hold("unknown or held run")
            if self.db.execute("SELECT 1 FROM attempts WHERE run_id=? AND receipt_hash IS NULL",
                               (run_id,)).fetchone() is not None:
                raise Hold("prior attempt unresolved; reconcile before dispatch")
            committed = self.db.execute("""
                SELECT COALESCE(SUM(CASE WHEN usage_kind IN ('observed','estimated')
                    THEN input_units+output_units ELSE reserve_units END),0)
                FROM attempts WHERE run_id=?
                """, (run_id,)).fetchone()[0]
            if committed + reserve > row[0]:
                raise Hold("planning cap would be exceeded")
            self.db.execute("""
              INSERT INTO attempts(id,run_id,stage,context_hash,input_limit,output_limit,reserve_units)
              VALUES(?,?,?,?,?,?,?)
            """, (attempt_id,*expected))
        return True

    def settle(self, attempt_id, kind, input_units=None, output_units=None):
        identifier(attempt_id)
        if kind == "unavailable":
            if input_units is not None or output_units is not None:
                raise Hold("unavailable usage cannot have a count")
        elif kind in ("observed","estimated"):
            positive(input_units, "input", zero=True)
            positive(output_units, "output", zero=True)
        else:
            raise Hold("unknown usage kind")
        # Digest only normalized receipt metadata, never receipt input payload.
        receipt = sha(canonical([attempt_id,kind,input_units,output_units]))
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT run_id,input_limit,output_limit,receipt_hash FROM attempts WHERE id=?", (attempt_id,)
            ).fetchone()
            if row is None:
                raise Hold("unknown attempt")
            if row[3] is not None:
                if row[3] != receipt:
                    raise Hold("conflicting receipt replay")
                return False
            self.db.execute("""
              UPDATE attempts SET receipt_hash=?,usage_kind=?,input_units=?,output_units=? WHERE id=?
            """, (receipt,kind,input_units,output_units,attempt_id))
            if kind == "unavailable" or input_units > row[1] or output_units > row[2]:
                self.db.execute("UPDATE runs SET state='HOLD' WHERE id=?", (row[0],))
        return True

    def summary(self, run_id):
        row = self.db.execute("SELECT cap,state FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            raise Hold("unknown run")
        counts = self.db.execute("""
            SELECT usage_kind,COUNT(*),SUM(input_units),SUM(output_units),SUM(reserve_units)
            FROM attempts WHERE run_id=? GROUP BY usage_kind
        """, (run_id,)).fetchall()
        state = "PENDING" if row[1] == "OPEN" and any(x[0] is None for x in counts) else row[1]
        result={"cap_proxy_units":row[0],"state":state,"usage":{}}
        for kind,count,inputs,outputs,reserved in counts:
            result["usage"][kind or "pending"]={"attempts":count,"input":inputs,
                                                "output":outputs,"reserved":reserved}
        return result


def oracle(context):
    """Synthetic deterministic output, not an LLM response."""
    marker = {"intake":"INTAKE", "build":"BUILD", "review":"REVIEW"}[context.stage]
    words = context.instruction.split()
    if marker not in words or "checksum" not in words:
        raise Hold("fixture fails oracle")
    return "verified " + context.stage


def benchmark(root=ROOT):
    modes={}
    for full in (True,False):
        mode = "full_baseline" if full else "stage_scoped"
        meter=Meter()
        try:
            meter.start(mode,cap=1000)
            artifacts=[]
            for stage in ("intake","build","review"):
                ctx=plan_context(root,stage,full=full)
                attempt=f"{mode}_{stage}"
                meter.reserve(mode,attempt,ctx,output_limit=8)
                output=oracle(ctx)
                meter.settle(attempt,"estimated",ctx.units,len(output.split()))
                artifacts.append({"stage":stage,"output":output,"context_hash":ctx.digest})
            modes[mode]={"ledger":meter.summary(mode),"outputs":artifacts}
        finally:
            meter.close()
    a=modes["full_baseline"]
    b=modes["stage_scoped"]
    return {"measurement":"synthetic whitespace-delimited proxy; no actual provider tokens or cost",
            "output_oracle_equal":[x["output"] for x in a["outputs"]]==[x["output"] for x in b["outputs"]],
            "runs":modes}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.parse_args()
    print(json.dumps(benchmark(),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
