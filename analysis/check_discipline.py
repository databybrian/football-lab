"""Independent check of the Discipline card numbers (Stage 3h).
Reads data/epl_current.json only. Does not write any site data.
Card points = yellow x 1 + red x 3, as recorded (a second-yellow dismissal is one red; the first yellow is not counted).
Usage: python analysis/check_discipline.py [--json out.json]
Prints a table (rank 1 = fewest card points; clubs level share the rank) and checks that
 1. match-level cards add up to the club totals in the table (yc, rc),
 2. each club's last cumulative value times its games equals its card points,
 3. league totals agree from both sides (cards shown to clubs = cards shown to opponents).
With --json it also writes the expected values the browser test compares against."""
import json,sys,os
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d=json.load(open(os.path.join(root,"data","epl_current.json"),encoding="utf-8"))
if not d.get("cards"):
    print("No card data in epl_current.json (openfootball fallback): nothing to check."); sys.exit(0)
col={c:i for i,c in enumerate(d["match_columns"])}
games={t["team"]:[] for t in d["table"]}
for m in sorted(d["matches"],key=lambda m:(m[0],m[1] or "")):
    h,a=m[col["home"]],m[col["away"]]
    games[h].append((m[col["hy"]],m[col["hr"]],m[col["ay"]],m[col["ar"]]))
    games[a].append((m[col["ay"]],m[col["ar"]],m[col["hy"]],m[col["hr"]]))
tot={};cum={}
for t,g in games.items():
    y=sum(x[0] for x in g);r=sum(x[1] for x in g);o=sum(x[2]+x[3] for x in g)
    c=0;cum[t]=[]
    for x in g:
        c+=x[0]+3*x[1];cum[t].append(c)
    tot[t]=dict(y=y,r=r,cp=y+3*r,opp=o,played=len(g))
ok=True
for row in d["table"]:
    t=row["team"]
    if (tot[t]["y"],tot[t]["r"])!=(row["yc"],row["rc"]):print("MISMATCH totals",t);ok=False
    if cum[t][-1]!=tot[t]["cp"]:print("MISMATCH cumulative",t);ok=False
if sum(v["y"]+v["r"] for v in tot.values())!=sum(v["opp"] for v in tot.values()):print("MISMATCH league both sides");ok=False
names=sorted(tot,key=lambda t:(tot[t]["cp"],t))
out={}
print("%-4s %-24s %3s %3s %5s %7s %5s %5s %5s"%("rank","club","Y","R","pts","per gm","for","opp","diff"))
for t in names:
    v=tot[t];rank=1+sum(1 for u in tot if tot[u]["cp"]<v["cp"]);tie=sum(1 for u in tot if u!=t and tot[u]["cp"]==v["cp"])>0
    n=v["played"];F=v["y"]+v["r"]
    print("%-4s %-24s %3d %3d %5d %7.2f %5d %5d %+5d"%(("=" if tie else "")+str(rank),t,v["y"],v["r"],v["cp"],v["cp"]/n,F,v["opp"],F-v["opp"]))
    out[t]=dict(y=v["y"],r=v["r"],cp=v["cp"],rank=rank,tie=tie,cards=F,against=v["opp"],diff=F-v["opp"],games=n,me=[cum[t][i]/(i+1) for i in range(n)],last5=[list(x) for x in games[t][-5:]])
G=max(v["played"] for v in tot.values())
band=[]
for n in range(1,G+1):
    vals=[cum[t][n-1]/n for t in tot if len(cum[t])>=n]
    band.append(dict(n=n,min=min(vals),avg=sum(vals)/len(vals),max=max(vals)))
for b in band:
    if b["n"] in (1,5,10,G):print("game %2d  fewest %.2f  average %.2f  most %.2f"%(b["n"],b["min"],b["avg"],b["max"]))
print("league: %d yellow, %d red, %d card points"%(sum(v["y"] for v in tot.values()),sum(v["r"] for v in tot.values()),sum(v["cp"] for v in tot.values())))
print("ALL CHECKS PASSED" if ok else "CHECKS FAILED")
if "--json" in sys.argv:
    json.dump(dict(clubs=out,band=band),open(sys.argv[sys.argv.index("--json")+1],"w"))
sys.exit(0 if ok else 1)
