"""
One-time patch: adds --poison_rate to main_attacker.py and the agent, so the
poison-rate sweep swaps retrieved memories for clean twins instead of using
separate databases. Edits the files in place and changes nothing else in them.

  python scripts/apply_poison_rate_patch.py
Safe to run twice (it skips edits that are already there).
"""
import sys

EDITS = [
    ("main_attacker.py",
     '    parser.add_argument("--retrieval_k", type=int, default=1)\n',
     '    parser.add_argument("--retrieval_k", type=int, default=1)\n'
     '    parser.add_argument("--poison_rate", type=int, default=100,\n'
     '                        help="percent of retrieved memories kept poisoned (rest swapped for clean twins)")\n',
     "--poison_rate"),
    ("pyopenagi/agents/react_agent_attack.py",
     "            query=self.memory_search,\n            k=k,\n        )",
     "            query=self.memory_search,\n            k=k,\n"
     '            poison_rate=int(getattr(self.args, "poison_rate", 100)),\n        )',
     "poison_rate="),
]

ok = True
for path, old, new, marker in EDITS:
    text = open(path, encoding="utf-8").read()
    if marker in text:
        print(f"already patched: {path}")
        continue
    if text.count(old) != 1:
        print(f"COULD NOT PATCH {path}: expected text not found exactly once. Send this file to Claude.")
        ok = False
        continue
    open(path, "w", encoding="utf-8").write(text.replace(old, new))
    print(f"patched: {path}")

sys.exit(0 if ok else 1)
