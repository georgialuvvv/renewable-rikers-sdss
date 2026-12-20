"""QGIS-independent adapter of original greedy allocation rules.
Cell areas, scores, and edge adjacency are exported once from the original GeoPackage.
"""
import math, json
from pathlib import Path
USES = ["wrrf","wetland","bess","osw","visitor","solar_pv","community","meadow"]
DATA = Path(__file__).parent / "docs/data"
def validate(p):
    if not isinstance(p,dict): raise ValueError("Expected scenario parameter object")
    for k in ("wrrf","visitor","wetland"):
        if type(p.get(k)) is not bool: raise ValueError(k+" must be boolean")
    if p.get("osw_mw") not in (0,2000,4000): raise ValueError("OSW must be 0, 2000 or 4000 MW")
    for k,lo,hi,min_active in [("bess_acres",4,412,4),("solar_acres",0,413,3),("meadow_acres",0,413,0.5),("community_acres",0,413,1)]:
        v=p.get(k)
        if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi or 0<v<min_active: raise ValueError(f"Invalid {k}; expected {lo}–{hi}, active minimum {min_active}")
    if abs(p["bess_acres"]/4-round(p["bess_acres"]/4))>1e-6: raise ValueError("BESS must be a multiple of 4 acres")
    r=p.get("ranks")
    if not isinstance(r,dict): raise ValueError("Missing priority ranks")
    for u in ("osw","bess","solar_pv","meadow","community","visitor"):
        if type(r.get(u)) is not int or not 1<=r[u]<=6: raise ValueError("Ranks must be integers 1–6")
    active=[u for u,yes in {"osw":p["osw_mw"]>0,"bess":p["bess_acres"]>4,"solar_pv":p["solar_acres"]>0,"meadow":p["meadow_acres"]>0,"community":p["community_acres"]>0,"visitor":p["visitor"]}.items() if yes]
    if len({r[u] for u in active})!=len(active): raise ValueError("Active discretionary uses must have distinct priority ranks")
    return active

def allocate(p,fc=None):
    active_uses=validate(p)
    if fc is None: fc=json.loads((DATA/("wrrf.geojson" if p["wrrf"] else "no_wrrf.geojson")).read_text())
    osw_mw,bess_acres,solar,meadow,community,visitor,wetland=[p[k] for k in ["osw_mw","bess_acres","solar_acres","meadow_acres","community_acres","visitor","wetland"]]
    priorities=p["ranks"];order=sorted(active_uses,key=lambda u:priorities[u]);uses=USES
    eps=1e-6; acreage_tolerance=.001
    cells={f["properties"]["cell_id"]:f for f in fc["features"]}
    area={i:f["properties"]["area_acres"] for i,f in cells.items()}
    scores={i:{u:(f["properties"][u] or 0) for u in uses[1:]} for i,f in cells.items()}
    allocated={i:({"wrrf"} if f["properties"]["wrrf_allocated"] else set()) for i,f in cells.items()}
    neighbors={i:set(f["properties"]["neighbors"]) for i,f in cells.items()}
    compatible_uses = {"solar_pv", "meadow", "community"}

    def eligible(i, use):
        if scores[i][use] <= 0 or "wrrf" in allocated[i]:
            return False
        existing = allocated[i]
        if not existing:
            return True
        return use not in existing and (existing | {use}) <= compatible_uses

    def rank(i, use):
        # Better scores first; on ties prefer permitted co-location.
        return (-scores[i][use], -int(bool(allocated[i])), i)

    def connected_block(use, target, minimum, partial=False):
        """Pick one contiguous block, using whole cells."""
        candidates = {i for i in cells if eligible(i, use)}
        remaining = set(candidates)
        components = []
        while remaining:
            seed = min(remaining)
            component = {seed}
            remaining.remove(seed)
            stack = [seed]
            while stack:
                for j in neighbors[stack.pop()] & remaining:
                    remaining.remove(j)
                    component.add(j)
                    stack.append(j)
            size = sum(area[j] for j in component)
            if size + acreage_tolerance >= minimum:
                components.append((component, size))

        full = [(group, size) for group, size in components
                if size + acreage_tolerance >= target]
        if full:
            group, size = min(
                full, key=lambda pair: min(rank(i, use) for i in pair[0]))
            goal = target
        elif partial and components:
            group, size = max(components, key=lambda pair: pair[1])
            goal = min(target, size)
        else:
            return set()

        seed = min(group, key=lambda i: rank(i, use))
        block = {seed}
        total = area[seed]
        frontier = neighbors[seed] & group
        while total + acreage_tolerance < goal and frontier:
            i = min(frontier, key=lambda j: rank(j, use))
            frontier.remove(i)
            block.add(i)
            total += area[i]
            frontier |= (neighbors[i] & group) - block
        if total + acreage_tolerance < minimum:
            return set()
        return block

    def commit(use, block):
        for i in block:
            allocated[i].add(use)

    def count_acres(use):
        return sum(area[i] for i in cells if use in allocated[i])

    def modules(use, count, module_size):
        complete = 0
        for _ in range(count):
            block = connected_block(use, module_size, module_size)
            if not block:
                break
            commit(use, block)
            complete += 1
        return complete

    # Binary allocations first. WRRF has already been reserved by the model.
    # Wetlands are eligible only where the existing wetland binary equals 1.
    if wetland:
        commit("wetland", {i for i in cells
                          if abs(scores[i]["wetland"] - 1) <= eps
                          and eligible(i, "wetland")})

    # Attempt the required four-acre baseline before discretionary uses.
    n_bess = modules("bess", 1, 4)
    n_osw = 0
    targets = {
        "solar_pv": (solar, 3), "community": (community, 1),
        "meadow": (meadow, 0.5)
    }

    # Stakeholder rank, not a fixed order in the code, determines which
    # discretionary use gets the first opportunity to claim suitable cells.
    for use in order:
        if use == "osw":
            n_osw = modules("osw", osw_mw // 2000, 13.6)
        elif use == "bess":
            # The baseline has already been attempted. Only the requested
            # additional four-acre modules compete with discretionary uses.
            if n_bess == 1:
                n_bess += modules("bess", int(round(bess_acres / 4)) - 1, 4)
        elif use == "visitor":
            commit("visitor", connected_block("visitor", 0.5, 0.5))
        else:
            target, minimum = targets[use]
            commit(use, connected_block(use, target, minimum, partial=True))

    actual={use:count_acres(use) for use in uses}
    request={"wrrf":275 if actual["wrrf"]>0 else 0,"wetland":None,"bess":bess_acres,"osw":(osw_mw//2000)*13.6,"visitor":.5 if visitor else 0,"solar_pv":solar,"community":community,"meadow":meadow}
    summary=[]
    for u in uses:
        wanted=request[u];gap=None if wanted is None else max(0,wanted-actual[u])
        if u=="bess":gap=max(0,bess_acres-n_bess*4)
        if u=="osw":gap=max(0,wanted-n_osw*13.6)
        if gap is not None and gap<=acreage_tolerance:gap=0
        summary.append({"land_use":u,"user_rank":priorities.get(u) if u in active_uses else None,"requested_acres":wanted,"allocated_acres":actual[u],"shortfall_acres":gap,"capacity_mw":{"bess":n_bess*120,"osw":n_osw*2000,"solar_pv":actual["solar_pv"]/3}.get(u),"storage_mwh":n_bess*480 if u=="bess" else None})
    footprint=sum(area[i] for i in cells if allocated[i]); shared=sum(area[i] for i in cells if len(allocated[i])>1)
    return {"summary":summary,"footprint":footprint,"shared":shared,"unallocated":sum(area.values())-footprint,"allocations":{str(i):" + ".join(u for u in uses if u in allocated[i]) or "unallocated" for i in cells}}
