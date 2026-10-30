import sys,tomllib,subprocess
rev=sys.argv[1]
def show(rev,path):
    return subprocess.run(["git","show",f"{rev}:{path}"],capture_output=True,text=True).stdout
rows=tomllib.loads(show(rev,"tools/mutations.toml"))["mutation"]
cache={}
bad=0
for r in rows:
    f=r["file"]; cache.setdefault(f,show(rev,f))
    n=cache[f].count(r["old"])
    if n!=1: bad+=1; print(n, r.get("task"), f, r.get("note","")[:70])
print(rev,"rows",len(rows),"bad",bad)
