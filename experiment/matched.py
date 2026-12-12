"""Within-scenario timing and precision controls for the first v3 Full pilot.

Every callback in this file is a fixture. No text is sent to a language model.
Scripted arms are kept outside all vLLM analyses.
"""
import argparse, json, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from contextlib import contextmanager

from activation import independent
from analyze_online import by_id, audit, save_table
from controls import rounded_rule
from diagnostics import SEEDS, model
from evaluate import ROOT, OPP, read, write, need, launch, sha

R = ROOT / "results"
ORIGIN = R / "network"
SCENARIO = 1000000
MODES = ("recorded", "rule", "push")
LAGS = (5, 15, 30)


def visible(q):
    """The final user turn of sidecar/fewShot; tested against all archived payloads."""
    base = (f"{q['blue_hp']},{q['red_hp']},{q['blue_alive']},{q['red_alive']},"
            f"{q['distance']:.0f},{q['pad_distance']:.0f}")
    if q["history"]:
        base += f"; trend {q['hp_swing']:+d},{q['closing']:+.0f}"
    return base


def choose(mode, message):
    """No access to seed, opponent, archived tag, tick, unrounded values or object IDs."""
    current, trend = message.split("; trend ")
    b, r, nb, nr, distance, pad = map(int, current.split(","))
    swing, closing = map(int, trend.split(","))
    need(0 < nb <= 5 and 0 < nr <= 5 and 0 < b <= nb*100 and 0 < r <= nr*100,
         "observation outside the game")
    need(0 <= distance <= 40 and -1 <= pad <= 40 and abs(swing) <= 1000 and abs(closing) <= 40,
         "bad range")
    if mode == "push":
        return "Push"
    need(mode == "rule", "unknown selector")
    if b*100 < r*65 and distance < 5:
        return "Retreat"
    if distance > 10 or b > r+70:
        return "Push"
    if 0 <= pad < 3.6:
        return "Hold"
    if distance < 5:
        return "Surround"
    return "Flank"


def records(path):
    return [json.loads(x) for x in (path/"rpc.jsonl").read_text(encoding="utf-8-sig").splitlines()]


def load_archive():
    full = {}
    n = 0
    for seed in SEEDS:
        for row in records(ORIGIN / f"seed{seed}"):
            q = row["query"]
            msg = row["wire"]["messages"][-1]
            need(not row["error"] and row["reply"]["backend"] == "vllm", "not a measured request")
            need(msg["role"] == "user" and msg["content"] == visible(q), f"v3 serialization {q}")
            n += 1
            if q["episode"].endswith("_Full"):
                key = (q["episode"], q["request_id"])
                need(key not in full and choose("rule", msg["content"]) == rounded_rule(q, 0), "rule mismatch")
                full[key] = row
    need(n == 957 and len(full) == 205, "unexpected archive")
    return full


def select(mode, q, reference):
    if mode == "recorded":
        old = reference[q["episode"], q["request_id"]]
        need(old["query"] == q, f"query mismatch {old['query']} vs {q}")
        return old["reply"]["tag"]
    return choose(mode, visible(q))


@contextmanager
def scripted_service(path, mode, archive):
    import grpc
    with (path/"rpc.jsonl").open("x", encoding="utf-8") as log, ThreadPoolExecutor(max_workers=1) as pool:
        def callback(q, ctx):
            started = time.perf_counter_ns()
            try:
                tag = select(mode, q, archive)
                r = {k: q[k] for k in ("episode", "request_id", "snapshot_tick")}
                r.update(backend="fixture", tag=tag, prompt_tokens=0, completion_tokens=0,
                         inference_ms=(time.perf_counter_ns()-started)/1e6)
                item = dict(query=q, reply=r, error="", selector=mode,
                            wire={"messages": [{"role": "user", "content": visible(q)}]})
                log.write(json.dumps(item, ensure_ascii=False, allow_nan=False)+"\n")
                log.flush()
                return r
            except Exception as exc:
                (path/"failed.txt").write_text(str(exc), encoding="utf-8")
                ctx.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))

        service = grpc.server(pool, options=[("grpc.max_receive_message_length", 8192)])
        handler = grpc.unary_unary_rpc_method_handler(callback, request_deserializer=json.loads,
                                                    response_serializer=lambda r: json.dumps(r).encode())
        service.add_generic_rpc_handlers((grpc.method_handlers_generic_handler("lab.Selector", {"Select": handler}),))
        port = service.add_insecure_port("127.0.0.1:0")
        need(port > 0, "loopback unavailable")
        service.start()
        try:
            yield port
        finally:
            service.stop(0).wait(10)


def plan(seed, mode):
    return dict(selector=mode, seed=seed, scenario=SCENARIO, arms=["Full"], styles=OPP, lags=list(LAGS),
                theta=.266, prompt="v3", backend="fixture", clock="controlled", capacity=16,
                service="local Python gRPC, scripted, zero LLM calls", actor_sha256=sha(model(seed)))


def collect(dest, mode, seed, archive):
    path = dest / mode / f"seed{seed}"
    path.mkdir(parents=True, exist_ok=False)
    config = plan(seed, mode)
    write(path/"plan.json", config)
    print("fixture", mode, seed, flush=True)
    with scripted_service(path, mode, archive if mode == "recorded" else {}) as port:
        args = ["--backend", "fixture", "--clock", "controlled", "--arms", "Full", "--theta", str(config["theta"]),
                "--opponents", ",".join(OPP), "--lags", "5,15,30", "--port", str(port), "--capacity", "16"]
        launch(path/"unit", "online", SCENARIO, 1, model(seed), args)
    launch(path/"replay", "replay", SCENARIO, 1, model(seed), ["--trace", str((path/"unit/steps.csv").resolve())])


def reference_check(path, seed):
    old = ORIGIN / f"seed{seed}/unit"
    def rows(root, table, omit):
        return [{k:v for k,v in r.items() if k != "backend" and k not in omit}
                for r in read(root, table) if r["group"] == "Full"]
    for name, omit in (("steps", ("frame","ai_ms","wall_ms")),
                       ("calls", ("prompt_tokens","completion_tokens","inference_ms")),
                       ("online", ("prompt_tokens","completion_tokens","wall_ms"))):
        a, b = rows(old,name,omit), rows(path/"unit",name,omit)
        need(len(a)==len(b), f"recorded {name} row count")
        for i,(x,y) in enumerate(zip(a,b),2):
            need(x==y, f"recorded {name} changed at {i} {x} {y}")
    original = [r for r in read(R / f"verified-replay/network-{seed}","replay") if r["episode"].endswith("_Full")]
    need(read(path/"replay","replay")==original, "replayed Full coordinates or actions changed")


def inspect_cell(path, mode, seed, archive):
    need(json.loads((path/"plan.json").read_text()) == plan(seed, mode), "settings changed")
    for folder in ("unit","replay"):
        meta = json.loads((path/folder/"runtime.json").read_text())
        need(meta["actor"] == sha(model(seed)) and meta["seed"]==seed and meta["start"]==SCENARIO and meta["n"]==1,
             "wrong actor or scenario")
    matches, calls, steps, _ = audit(path)
    snapshots = by_id(read(path/"replay","replay"))
    payloads = defaultdict(dict)
    for row in records(path):
        q = row["query"]
        need(row["selector"] == mode and row["wire"]["messages"] == [dict(role="user", content=visible(q))],
             "visible text mismatch")
        need(row["reply"]["tag"] == select(mode, q, archive) and row["reply"]["backend"]=="fixture",
             "scripted callback differs")
        if mode=="rule":
            need(rounded_rule(q,0) == row["reply"]["tag"], "inconsistent rounding")
        payloads[q["episode"]][q["request_id"]] = row
    need(set(payloads)==set(snapshots)==set(steps), "replay keys")
    if mode=="recorded":
        reference_check(path, seed)
    cells = {}
    for m in matches:
        e = m["episode"]
        verified = independent(m, snapshots[e], calls[e], steps[e], payloads[e])
        active = [x for x in verified if x["actual"]]
        m.update(selector=mode, activated=len(active), invalid=sum(r["invalid"] for r in active),
                 relaxed=sum(r["relaxed_invalid"] for r in active), deferred=sum(r["wait_after_accept"]>0 for r in active))
        cells[e] = (m, verified, steps[e], snapshots[e], payloads[e])
    return cells


def pair(reference, alternative):
    """Compare at like times only up to the first changed event of each kind."""
    a, ac, steps, states, messages = reference
    b, bc, other, frames, replies = alternative
    need(a["episode"]==b["episode"] and states[0]==frames[0], "pairing or starting state")
    need(a["selector"]=="recorded" and b["selector"] in MODES[1:], "comparison direction")
    first=None
    for left,right in zip(ac,bc):
        rid = left["request_id"]
        need(rid == right["request_id"] and messages[rid]["query"] == replies[rid]["query"],
             "states diverged before first changed suggestion")
        if left["proposal"] != right["proposal"]:
            first=(left,right)
            break
    acted = next((int(x["tick"]) for x,y in zip(steps,other) if int(x["micro_count"])>0
                  and int(y["micro_count"])>0 and x["active"]!=y["active"]), None)
    state = next((int(x["tick"]) for x,y in zip(states,frames) if x["trace"]!=y["trace"]),None)
    if first is None:
        need(len(ac)==len(bc) and acted is None and state is None, "same suggestions but different execution")
    if acted is not None:
        need(first is not None and first[0]["receive_tick"] is not None and acted >= first[0]["receive_tick"],
             "posture diverged before advice")
    if state is None:
        need(a["digest"]==b["digest"] and a["result"]==b["result"] and a["ticks"]==b["ticks"],
             "equal trace prefix ended inconsistently")
    else:
        need(acted is not None and state>=acted+5, "world diverged without different effective postures")
    left,right=first if first else ({},{})
    outcome=("same_advice" if not first else "same_trace" if state is None else
             "same_outcome" if a["result"]==b["result"] else "changed_outcome")
    return dict(episode=a["episode"], train_seed=a["train_seed"], scenario=a["scenario"], opponent=a["opponent"],
                lag=a["lag"], control=b["selector"], full_result=a["result"], control_result=b["result"],
                category=outcome, first_request=left.get("request_id"), first_proposal_tick=left.get("snapshot_tick"),
                first_receive_tick=left.get("receive_tick"), full_tag=left.get("proposal"), control_tag=right.get("proposal"),
                full_verdict=left.get("verdict"), control_verdict=right.get("verdict"),
                first_effective_difference=acted, first_state_difference=state, full_digest=a["digest"],
                control_digest=b["digest"], full_requests=a["issued"], control_requests=b["issued"],
                full_activated=a["activated"], control_activated=b["activated"])


def analyze(dest, run=False):
    archive = load_archive()
    cells = {m:{} for m in MODES}
    games=[]; calls=[]; summaries=[]; pairs=[]; changes=[]
    columns = ("selector","episode","train_seed","scenario","opponent","lag","result","ticks","issued","accepted",
               "rejected","unapplied","activated","deferred","invalid","relaxed","startup_ticks","fallback_ticks",
               "switches","first_switch","response_event","response_time_s","recovery_event","recovery_time_s","digest")
    assemblies=set()
    for mode in MODES:
        for seed in SEEDS:
            path=dest / mode / f"seed{seed}"
            if run:
                collect(dest, mode, seed, archive)
            batch = inspect_cell(path, mode, seed, archive)
            need(len(batch)==12 and not cells[mode].keys() & batch.keys(), "unbalanced pilot")
            cells[mode].update(batch)
            for folder in ("unit","replay"):
                assemblies.add(json.loads((path/folder/"runtime.json").read_text())["assembly"])
            for item,events,*_ in batch.values():
                games.append({k:item[k] for k in columns})
                calls.extend(dict(selector=mode, **r) for r in events)
        group = [g for g in games if g["selector"]==mode]
        need(len(group)==36, "incomplete mode")
        if mode=="recorded":
            need(sum(int(g["issued"]) for g in group)==205, "full observation count")
        else:
            need(cells["recorded"].keys()==cells[mode].keys(), "incomplete pairs")
            pairs.extend(pair(cells["recorded"][k], x) for k,x in cells[mode].items())
        for lag in [*LAGS,0]:
            subset=[g for g in group if not lag or int(g["lag"])==lag]
            def total(k):
                return sum(int(x[k] or 0) for x in subset)
            results=Counter(int(g["result"]) for g in subset)
            count=total("ticks")
            summaries.append(dict(selector=mode,lag=lag or "all",games=len(subset),wins=results[1],draws=results[0],
                losses=results[-1],issued=total("issued"),rejected=total("rejected"),ended=total("unapplied"),
                accepted=total("accepted"),activated=total("activated"),deferred=total("deferred"),invalid=total("invalid"),
                relaxed=total("relaxed"),zero_activation=sum(g["activated"]==0 for g in subset),
                startup_fraction=total("startup_ticks")/count,fallback_fraction=total("fallback_ticks")/count,
                switched=sum(int(g["first_switch"])>=0 for g in subset),response=total("response_event"),
                recovery=total("recovery_event")))
            if mode=="recorded":
                continue
            rows=[p for p in pairs if p["control"]==mode and (not lag or int(p["lag"])==lag)]
            need(len(rows)==len(subset),"missing matched comparison")
            types=Counter(x["category"] for x in rows)
            changes.append(dict(control=mode,lag=lag or "all",n=len(rows),
                full_wins=sum(p["full_result"]=="1" for p in rows),control_wins=results[1],
                only_full=sum(p["full_result"]=="1"!=p["control_result"] for p in rows),
                only_control=sum(p["control_result"]=="1"!=p["full_result"] for p in rows),
                same_advice=types["same_advice"],different_advice_same_trace=types["same_trace"],
                different_trace_same_result=types["same_outcome"],different_result=types["changed_outcome"],
                effective_difference=sum(p["first_effective_difference"] is not None for p in rows),
                state_difference=sum(p["first_state_difference"] is not None for p in rows)))
    need(len(assemblies)==1,"multiple runtime versions")
    need(len(games)==108 and len(pairs)==72 and all(x["tokens"]==0 for x in calls), "invalid fixture data")
    return {"episodes":games, "calls":calls, "summary":summaries, "pairs":pairs, "differences":changes}


def cli():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--task",choices=("collect","derive","audit"),default="collect")
    args=parser.parse_args()
    dest=args.folder.resolve()
    if args.task!="audit":
        need(not dest.is_relative_to(R), "write new runs outside results")
    if args.task=="collect":
        dest.mkdir(parents=True, exist_ok=False)
    tables=analyze(dest,run=args.task=="collect")
    if args.task!="audit":
        need(all(not (dest/f"{k}.csv").exists() for k in tables),"existing summary")
        for name, rows in tables.items():
            save_table(dest/f"{name}.csv",rows)
    for name, rows in tables.items():
        need(read(dest,name)==[{k:"" if v is None else str(v) for k,v in r.items()} for r in rows],
             f"inconsistent table: {name}")
    for x in tables["differences"]:
        print(x)
    print("PASS: 957 messages, 36 reproduced Full games, 72 scripted controls. No model inference.")


if __name__=="__main__":
    cli()
