"""Resolve every conflict hunk in FILE by keeping ours then theirs (both sides only add code).
Function-level hunks get two blank lines between the sides; others none."""
import re, sys
p = sys.argv[1]; s = open(p).read()
def join(m):
    ours, theirs = m.group(1), m.group(2)
    sep = "\n\n" if re.match(r"(def |class |@)", theirs) else ""
    return ours + sep + theirs
s, n = re.subn(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", join, s, flags=re.S)
assert "<<<<<<<" not in s and ">>>>>>>" not in s
open(p, "w").write(s); print(f"{p}: {n} hunks kept both")
