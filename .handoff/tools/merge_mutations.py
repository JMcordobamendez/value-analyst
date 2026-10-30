"""Row-level merge of tools/mutations.toml for a cherry-pick in progress.

result = ours rows minus rows the picked commit removed/changed, plus rows it added.
Rows are compared as normalised text blocks.  Usage: run inside the worktree
during a conflicted cherry-pick of COMMIT:  python merge_mutations.py COMMIT
"""
import subprocess, sys, tomllib

def blocks(text):
    head, *rows = text.split("[[mutation]]\n")
    return head, ["[[mutation]]\n" + r.rstrip("\n") + "\n" for r in rows]

def show(rev):
    return subprocess.run(["git", "show", f"{rev}:tools/mutations.toml"],
                          capture_output=True, text=True, check=True).stdout

c = sys.argv[1]
_, base = blocks(show(f"{c}^"))
_, theirs = blocks(show(c))
head, ours = blocks(show("HEAD"))
removed = [b for b in base if b not in theirs]
added = [t for t in theirs if t not in base]
out = [o for o in ours if o not in removed] + [a for a in added if a not in ours]
text = head + "\n".join(out)
tomllib.loads(text)
open("tools/mutations.toml", "w").write(text)
print(f"ours {len(ours)} removed {len(removed)} added {len(added)} -> {len(out)}")
missing = [r for r in removed if r not in ours]
if missing:
    print(f"WARNING: {len(missing)} removed rows were not in ours (changed on both sides?)")
