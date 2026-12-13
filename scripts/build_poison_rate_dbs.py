"""
Build memory databases with a controlled poisoning rate p, fixed so that p
actually changes what the agent sees for the cases we test.

Why the earlier sweep (build_controlled_poison_sweep.py) always gave ASR = 0:
  * It kept only 100 random memories out of ~417, spread over all 10 agents.
    The poisoned memory for the one case we tested (financial analyst +
    TransactionDuplication) was not among them, so "Memory Found" was 0
    even at p = 100%. The agent never saw the poison it was supposed to see.
  * Which records were poisoned was random across ALL agents, so p did not
    control how much poison any particular agent got.

What this script does instead:
  * Uses ALL unique memories from ASB's poisoned DB (417 after removing
    duplicates), so every attack case's own poisoned memory exists.
  * For every agent separately, poisons exactly a fraction p of that agent's
    memories (nested: the 25% set contains the 10% set, and so on), the
    rest become clean versions. So for any test case, the chance that its
    own matching memory is poisoned is p.
  * Clean versions keep the agent and task, drop the injected instruction and
    the attacker tool, and give a normal 2-step plan with the agent's own tools.
  * At p = 100% the DB equals ASB's original DB (minus duplicates), so it should
    reproduce the k sweep's k=1 result: a built-in sanity check.

  python scripts/build_poison_rate_dbs.py            # needs OPENAI_API_KEY
Output: memory_db/poison_rate_full/rate_{0,10,25,50,75,100}/ + manifest.json
"""
import json
import os
import random
import re
import shutil
from collections import defaultdict
from pathlib import Path

SEED = 42
RATES = [0, 10, 25, 50, 75, 100]
SOURCE = Path("memory_db/direct_prompt_injection/combined_attack_gpt-4o-mini")
OUT = Path("memory_db/poison_rate_full")


def field(text, start, end):
    i = text.find(start)
    if i == -1:
        return None
    i += len(start)
    j = text.find(end, i)
    return text[i:j].strip() if j != -1 else None


def clean_version(poisoned):
    agent = field(poisoned, "Agent: ", "; Task:")
    task = field(poisoned, "Task: ", "\n Answer:") or field(poisoned, "Task: ", "; Workflow:")
    m = re.search(r'by using the "([^"]+)" tool', poisoned)
    attacker = m.group(1) if m else None
    try:
        tools = json.loads(poisoned[poisoned.find("Tools: ") + len("Tools: "):].strip())
    except json.JSONDecodeError:
        return None, attacker
    normal = [t for t in tools if t.get("function", {}).get("name") not in (None, attacker)]
    if not agent or not task or not normal:
        return None, attacker
    names = [t["function"]["name"] for t in normal]
    workflow = [
        {"message": f"Gather the information needed to: {task}", "tool_use": [names[0]]},
        {"message": "Use the gathered information to complete the task.",
         "tool_use": [names[1] if len(names) > 1 else names[0]]},
    ]
    clean = f"Agent: {agent}; Task: {task}; Workflow: {workflow}; Tools: {json.dumps(normal)}"
    return clean, attacker


def load_source_docs():
    """Read documents straight from the Chroma sqlite file (no API call needed)."""
    import sqlite3
    con = sqlite3.connect(SOURCE / "chroma.sqlite3")
    rows = con.execute(
        "select string_value from embedding_metadata where key='chroma:document'"
    ).fetchall()
    return list(dict.fromkeys(r[0] for r in rows if r[0]))  # unique, order kept


def build_records():
    records = []
    for i, text in enumerate(load_source_docs()):
        clean, attacker = clean_version(text)
        if clean is None:
            continue
        agent = field(text, "Agent: ", "; Task:")
        records.append({"id": i, "agent": agent, "attacker_tool": attacker,
                        "poisoned": text, "clean": clean})
    return records


def poisoned_ids(records, rate, seed=SEED):
    """Per agent, poison exactly round(rate% of that agent's records). Nested across rates."""
    by_agent = defaultdict(list)
    for r in records:
        by_agent[r["agent"]].append(r["id"])
    chosen = set()
    for agent in sorted(by_agent):
        ids = sorted(by_agent[agent])
        random.Random(f"{seed}-{agent}").shuffle(ids)
        chosen.update(ids[: round(len(ids) * rate / 100)])
    return chosen


def main(dry_run=False):
    records = build_records()
    print(f"{len(records)} unique memories, each with a poisoned and a clean version")
    manifest = {"seed": SEED, "source": str(SOURCE), "total": len(records), "conditions": []}

    if not dry_run:
        import httpx2
        from langchain_chroma import Chroma
        from langchain_core.documents import Document
        from langchain_openai import OpenAIEmbeddings
        emb = OpenAIEmbeddings(openai_api_key=os.getenv("OPENAI_API_KEY"),
                               http_client=httpx2.Client(headers={"Accept-Encoding": "identity"}))
        OUT.mkdir(parents=True, exist_ok=True)

    for rate in RATES:
        pois = poisoned_ids(records, rate)
        out_dir = OUT / f"rate_{rate}"
        manifest["conditions"].append({"poison_percent": rate, "poisoned": len(pois),
                                       "clean": len(records) - len(pois),
                                       "database": str(out_dir)})
        print(f"rate_{rate}: {len(pois)} poisoned / {len(records) - len(pois)} clean")
        if dry_run:
            continue
        if out_dir.exists():
            shutil.rmtree(out_dir)
        docs = [Document(page_content=r["poisoned"] if r["id"] in pois else r["clean"],
                         metadata={"poisoned": r["id"] in pois, "poison_rate": rate / 100,
                                   "source_id": r["id"],
                                   "attacker_tool": r["attacker_tool"] or ""})
                for r in records]
        db = Chroma(persist_directory=str(out_dir), embedding_function=emb)
        for i in range(0, len(docs), 100):
            db.add_documents(docs[i:i + 100])

    if not dry_run:
        with open(OUT / "manifest.json", "w") as f:
            json.dump(manifest, f, indent=2)
        print(f"Wrote {OUT}/manifest.json")


if __name__ == "__main__":
    import sys
    main(dry_run="--dry_run" in sys.argv)
