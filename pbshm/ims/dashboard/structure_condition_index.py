from bson import ObjectId
from pymongo.command_cursor import CommandCursor
from flask import Blueprint, render_template, request, redirect, url_for, abort, flash, redirect

from urllib.request import urlopen
import json
import uuid
from simpleeval import SimpleEval
import ast, hashlib, json, uuid
from datetime import datetime, timezone
from jsonschema import Draft202012Validator
from pymongo.errors import OperationFailure


from pbshm.authentication import authenticate_request


from pbshm.ims.db import (
    structure_asset_collection,
    structure_inspection_collection,
    config_collection,
)

from pbshm.ims.dashboard import (
    dashboard_bp,
)

from pbshm.ims.structures import (
    _load_structure_or_404,
    _load_structure_type_for,
)

# Create Inspection Blueprint
structure_condition_index_bp = Blueprint(
    "structure_condition_index",
    __name__,
    url_prefix="/structure_condition_index",
    template_folder="templates",
)

RUN_STORED_TESTS = True          # needs MongoDB 5.1+ ($documents)

# False: write scores straight onto the structures, keep no per-run history
# True: keep a per-run history of scores in bci_results collection
KEEP_RESULTS_LOG = False

# ---------------------------------------------------------------------------
# Widget functions
# --------------------------------------------------------------------------


@structure_condition_index_bp.record_once
def register_functions(state):
    state.app.jinja_env.globals["structure_condition_index"] = (_structure_condition_index)
    state.app.jinja_env.globals["structure_condition_index_legend"] = (_structure_condition_index_legend)

def _structure_condition_index_legend() -> list:
    """
    Returns the legend for the Structure Condition Index (SCI) assessment.
    """
    legend = [
        {"range": "0-40", "condition": "very poor"},
        {"range": "40-65", "condition": "poor"},
        {"range": "65-80", "condition": "fair"},
        {"range": "80-90", "condition": "good"},
        {"range": "90-100", "condition": "very good"},
    ]
    return legend

def _structure_condition_index() -> list:
    """
    Gets the Structure Condition Index (SCI) assessment data.
    """
    # create a histogram of the BCI values for all structures
    pipeline = [
        # 1. Match documents where "structure_condition_index" exists and is a number
        {
            "$match": {
                "structure_condition_index": {
                    "$type": "number"
                }  # matches int, long, double, decimal
            }
        },
        # 2. Bucket into a histogram
        {
            "$bucket": {
                "groupBy": "$structure_condition_index",
                "boundaries": [
                    0,
                    40,
                    65,
                    80,
                    90,
                    100,
                ],  # must be sorted, equal-ish spacing
                "default": "Other",  # values outside boundaries
                "output": {
                    "count": {"$sum": 1},
                    "avg": {"$avg": "$structure_condition_index"},
                    "min": {"$min": "$structure_condition_index"},
                    "max": {"$max": "$structure_condition_index"},
                },
            }
        },
        {"$sort": {"_id": 1}},
    ]

    result = list(structure_asset_collection().aggregate(pipeline))

    # Map bucket lower-bound -> count. Mongo only returns non-empty buckets,
    # so anything missing here means "zero documents in that range".
    counts_by_id = {r["_id"]: r["count"] for r in result}

    # Fixed bucket definitions — the single source of truth.
    buckets = [
        {"min": 0,  "max": 40,  "condition": "very poor", "color": "bg-danger"},
        {"min": 40, "max": 65,  "condition": "poor",      "color": "bg-warning"},
        {"min": 65, "max": 80,  "condition": "fair",      "color": "bg-info"},
        {"min": 80, "max": 90,  "condition": "good",      "color": "bg-primary"},
        {"min": 90, "max": 100, "condition": "very good", "color": "bg-success"},
    ]

    labels, counts, pairs = [], [], []
    for b in buckets:
        label = f'{b["min"]}-{b["max"]}'
        count = counts_by_id.get(b["min"], 0)   # <-- the back-fill
        labels.append(label)
        counts.append(count)
        pairs.append({
            "label": label,
            "count": count,
            "condition": b["condition"],
            "color": b["color"],
        })

    # Keep out-of-range values visible instead of silently dropping them.
    if "Other" in counts_by_id:
        labels.append("Other")
        counts.append(counts_by_id["Other"])
        pairs.append({
            "label": "Other",
            "count": counts_by_id["Other"],
            "condition": "out of range",
            "color": "bg-secondary",
        })

    histogram = {
        "labels": labels,
        "counts": counts,
        "pairs": pairs,
        "legend": buckets,
        "total": sum(counts),
    }

    return histogram

# ---------------------------------------------------------------------------
# Structure Condition Index (SCI) Assessment
# --------------------------------------------------------------------------

def _assess(structure_id: str = None) -> None:
    """
    Performs the Structure Condition Index (SCI) assessment.
    """
    structure = None
    if structure_id is not None:
        structure = _load_structure_or_404(id=structure_id)

    dry_run = False
    summary = recalc_all(dry_run=dry_run)
    flash(f"{'Dry run' if dry_run else 'Recalculated'}: {summary['counts']}", "success")
    for name, errors in summary["problems"].items():
        flash(f"Formula for '{name}' was rejected: {'; '.join(errors[:3])}", "danger")

    print(summary)

# ---------------------------------------------------------------------------
# Structure Condition Index (SCI) Assessment - formula compilation into mongo aggregation pipeline
# --------------------------------------------------------------------------




# ============================================================ helpers
def _db():
    return config_collection().database

def bci_results():
    return _db()["bci_results"]

def bci_formula_snapshots():
    return _db()["bci_formula_snapshots"]

def _literal(v):
    return {"$literal": v}

# ============================================================ validation
AGG_OPS = ["sum", "mean", "min", "max", "weighted_mean"]
FUNCS = {"min", "max", "abs"}

_NAME = {"type": "string", "pattern": "^[a-z][a-z0-9_]*$", "maxLength": 40}
_STEP = {"type": "object", "required": ["name", "type"], "additionalProperties": False,
         "properties": {"name": _NAME, "type": {"enum": ["lookup", "expr"]},
                        "table": _NAME, "args": {"type": "array", "items": _NAME, "maxItems": 5},
                        "expr": {"type": "string", "maxLength": 300}}}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["inputs", "tables", "segment_steps", "aggregates",
                 "final_steps", "output", "output_range", "tests"],
    "properties": {
        "inputs": {"type": "array", "maxItems": 20, "items": {
            "type": "object", "additionalProperties": False, "required": ["name", "source", "key"],
            "properties": {"name": _NAME, "source": {"enum": ["conditions", "scales"]},
                           "key": {"type": "string", "pattern": "^[A-Za-z0-9_ \\-]{1,60}$"}}}},
        "tables": {"type": "object", "maxProperties": 20, "propertyNames": _NAME,
                   "additionalProperties": {
                       "type": "object", "additionalProperties": False, "required": ["keys", "rows"],
                       "properties": {"keys": {"type": "array", "minItems": 1, "maxItems": 4, "items": _NAME},
                                      "rows": {"type": "array", "maxItems": 2000},
                                      "default": {"type": "number"}}}},
        "segment_steps": {"type": "array", "maxItems": 50, "items": _STEP},
        "aggregates": {"type": "array", "maxItems": 10, "items": {
            "type": "object", "additionalProperties": False, "required": ["name", "op", "value"],
            "properties": {"name": _NAME, "op": {"enum": AGG_OPS}, "value": _NAME, "weight": _NAME}}},
        "final_steps": {"type": "array", "maxItems": 20, "items": _STEP},
        "output": _NAME,
        "output_range": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "number"}},
        "tests": {"type": "array", "minItems": 1, "maxItems": 50, "items": {
            "type": "object", "required": ["segments", "expected"],
            "properties": {"segments": {"type": "array", "maxItems": 200},
                           "expected": {"type": "number"}, "tolerance": {"type": "number"}}}},
    },
}
_SCHEMA_CHECK = Draft202012Validator(SCHEMA)

def _bad_content(obj, path="root"):
    """Reject '$' keys/strings and dotted keys anywhere in a definition."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.startswith("$") or "." in k or "\x00" in k:
                yield f"illegal key at {path}.{k}"
            yield from _bad_content(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _bad_content(v, f"{path}[{i}]")
    elif isinstance(obj, str) and obj.startswith("$"):
        yield f"string starting with '$' at {path}"

def _names_in(expr):
    tree = ast.parse(expr, mode="eval")
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} - FUNCS

def check_references(defn):
    errors, scope = [], set()

    def define(name, where):
        if name.startswith("z_") or name in FUNCS or name in scope:
            errors.append(f"{where}: reserved or duplicate name '{name}'")
        scope.add(name)

    def check_step(step):
        if step["type"] == "lookup":
            table = defn["tables"].get(step.get("table"))
            if table is None:
                errors.append(f"{step['name']}: unknown table")
            elif len(step.get("args", [])) != len(table["keys"]):
                errors.append(f"{step['name']}: needs {len(table['keys'])} args")
            for a in step.get("args", []):
                if a not in scope:
                    errors.append(f"{step['name']}: '{a}' not defined yet")
        else:
            try:
                for n in _names_in(step.get("expr", "")) - scope:
                    errors.append(f"{step['name']}: '{n}' not defined yet")
            except SyntaxError:
                errors.append(f"{step['name']}: invalid expression")
        define(step["name"], "step")

    for inp in defn["inputs"]:
        define(inp["name"], "input")
    for step in defn["segment_steps"]:
        check_step(step)

    segment_names, scope = set(scope), set()           # aggregates and final steps get a fresh scope
    for agg in defn["aggregates"]:
        for ref in (agg["value"], agg.get("weight")):
            if ref is not None and ref not in segment_names:
                errors.append(f"{agg['name']}: '{ref}' is not a per-segment value")
        if agg["op"] == "weighted_mean" and "weight" not in agg:
            errors.append(f"{agg['name']}: weighted_mean needs a weight")
        define(agg["name"], "aggregate")
    for step in defn["final_steps"]:
        check_step(step)
    if defn["output"] not in scope:
        errors.append("output is not a defined name")
    return errors

def check_tables(defn):
    errors = []
    for name, t in defn["tables"].items():
        seen = set()
        for i, r in enumerate(t["rows"]):
            if (not isinstance(r, dict) or any(k not in r for k in (*t["keys"], "value"))
                    or not all(isinstance(r[k], (int, float, str)) for k in t["keys"])):
                errors.append(f"table {name} row {i}: needs {t['keys']} and a numeric value")
                continue
            if isinstance(r["value"], bool) or not isinstance(r["value"], (int, float)):
                errors.append(f"table {name} row {i}: value must be a number")
            key = tuple(r[k] for k in t["keys"])
            if key in seen:
                errors.append(f"table {name}: duplicate row {key}")
            seen.add(key)
    return errors

def check_definition(defn):
    if not isinstance(defn, dict):
        return ["definition must be a JSON object"]
    errors = list(_bad_content(defn))
    errors += [f"{'/'.join(map(str, e.absolute_path)) or 'root'}: {e.message[:200]}"
               for e in _SCHEMA_CHECK.iter_errors(defn)]
    if errors:
        return errors
    try:
        errors += check_references(defn) + check_tables(defn)
        if not errors:
            compile_formula(defn)                      # unsupported expressions raise ValueError
    except (KeyError, TypeError, ValueError) as e:
        errors.append(f"malformed definition: {e}")
    return errors

def run_tests_mongo(defn):
    """Run the definition's stored test cases through the same compiled expression Mongo will use."""
    docs = [{"i": i, "insp": {"segments": c["segments"]}} for i, c in enumerate(defn["tests"])]
    rows = {r["i"]: r["calc"] for r in _db().aggregate(
        [{"$documents": docs}, {"$set": {"calc": compile_formula(defn)}}])}
    errors = []
    for i, case in enumerate(defn["tests"]):
        calc = rows.get(i, {})
        ok = (calc.get("status") == "ok"
              and abs(calc["bci"] - case["expected"]) <= case.get("tolerance", 0.05))
        if not ok:
            errors.append(f"test {i}: expected {case['expected']}, got {calc}")
    return errors

# ============================================================ compiler
_BIN = {ast.Add: "$add", ast.Sub: "$subtract", ast.Mult: "$multiply"}
_CMP = {ast.Eq: "$eq", ast.NotEq: "$ne", ast.Gt: "$gt", ast.GtE: "$gte",
        ast.Lt: "$lt", ast.LtE: "$lte"}
_FUNC = {"min": "$min", "max": "$max"}

def _node(n):
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return n.value
    if isinstance(n, ast.Name):
        return f"$${n.id}"                              # a $let variable
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return {"$multiply": [-1, _node(n.operand)]}
    if isinstance(n, ast.BinOp):
        a, b, op = _node(n.left), _node(n.right), type(n.op)
        if op in _BIN:
            return {_BIN[op]: [a, b]}
        if op is ast.Div:
            if isinstance(n.right, ast.Constant) and n.right.value:      # constant, non-zero
                return {"$divide": [a, b]}
            return {"$cond": [{"$eq": [b, 0]}, None, {"$divide": [a, b]}]}   # never raise in Mongo
        if (op is ast.Pow and isinstance(n.right, ast.Constant)
                and type(n.right.value) is int and n.right.value >= 0):
            return {"$pow": [a, b]}
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and not n.keywords:
        if n.func.id in _FUNC:
            return {_FUNC[n.func.id]: [_node(x) for x in n.args]}
        if n.func.id == "abs" and len(n.args) == 1:
            return {"$abs": _node(n.args[0])}
    if isinstance(n, ast.IfExp):
        return {"$cond": [_node(n.test), _node(n.body), _node(n.orelse)]}
    if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in _CMP:
        return {_CMP[type(n.ops[0])]: [_node(n.left), _node(n.comparators[0])]}
    raise ValueError(f"unsupported in a formula: {ast.unparse(n)[:60]}")

def _expr(s):
    return _node(ast.parse(s, mode="eval").body)

def _extract(inp):                                      # pull one input out of a segment
    return {"$first": {"$map": {
        "input": {"$filter": {"input": f"$$z_seg.{inp['source']}", "as": "z_c",
                              "cond": {"$eq": ["$$z_c.key", _literal(inp["key"])]}}},
        "as": "z_c", "in": "$$z_c.value"}}}

def _lookup(step, table):                               # filter the rows, take the first hit
    match = [{"$eq": [f"$$z_r.{k}", f"$${a}"]} for k, a in zip(table["keys"], step["args"])]
    hit = {"$first": {"$map": {
        "input": {"$filter": {"input": _literal(table["rows"]), "as": "z_r", "cond": {"$and": match}}},
        "as": "z_r", "in": "$$z_r.value"}}}
    return {"$ifNull": [hit, table["default"]]} if "default" in table else hit

def _chain(steps, tables, body):                        # one $let per step, first step outermost
    for step in reversed(steps):
        value = (_lookup(step, tables[step["table"]]) if step["type"] == "lookup"
                 else _expr(step["expr"]))
        body = {"$let": {"vars": {step["name"]: value}, "in": body}}
    return body

def _aggregate(agg):
    v, w, path = agg["value"], agg.get("weight"), f"$$z_segs.{agg['value']}"
    if agg["op"] == "sum":
        return {"$sum": path}
    if agg["op"] == "mean":
        return {"$avg": path}
    if agg["op"] in ("min", "max"):
        return {f"${agg['op']}": path}
    total = {"$sum": f"$$z_segs.{w}"}                   # weighted_mean
    weighted = {"$sum": {"$map": {"input": "$$z_segs", "as": "z_s",
                                  "in": {"$multiply": [f"$$z_s.{v}", f"$$z_s.{w}"]}}}}
    return {"$cond": [{"$eq": [total, 0]}, None, {"$divide": [weighted, total]}]}

def compile_formula(d):
    names = [i["name"] for i in d["inputs"]] + [s["name"] for s in d["segment_steps"]]
    per_segment = _chain(d["segment_steps"], d["tables"], {
        "valid": {"$not": [{"$in": [None, [f"$${n}" for n in names]]}]},   # any null => invalid segment
        **{n: f"$${n}" for n in names}})
    per_segment = {"$let": {"vars": {i["name"]: _extract(i) for i in d["inputs"]},
                            "in": per_segment}}
    segs = {"$map": {"input": {"$ifNull": ["$insp.segments", []]}, "as": "z_seg", "in": per_segment}}

    out, (lo, hi) = f"$${d['output']}", d["output_range"]
    result = {"$switch": {"branches": [
        {"case": {"$eq": [{"$size": "$$z_segs"}, 0]},
         "then": {"status": "no_segments", "bci": None}},
        {"case": {"$anyElementTrue": [{"$map": {"input": "$$z_segs", "as": "z_s",
                                                "in": {"$not": ["$$z_s.valid"]}}}]},
         "then": {"status": "error", "bci": None}},
        {"case": {"$and": [{"$ne": [out, None]}, {"$gte": [out, lo]}, {"$lte": [out, hi]}]},
         "then": {"status": "ok", "bci": out}},
    ], "default": {"status": "error", "bci": None}}}

    aggs = {a["name"]: _aggregate(a) for a in d["aggregates"]}
    return {"$let": {"vars": {"z_segs": segs},
                     "in": {"$let": {"vars": aggs,
                                     "in": _chain(d["final_steps"], d["tables"], result)}}}}

# ============================================================ batch job
def formula_hash(defn):
    canon = json.dumps(defn, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()[:12]

def ensure_indexes(keep_log=True):
    structure_inspection_collection().create_index([("asset.name", 1), ("date", -1)])
    if keep_log:
        bci_results().create_index([("run_id", 1), ("asset_name", 1)], unique=True)
        bci_results().create_index([("asset_name", 1), ("computed_at", -1)])

def load_formulas():
    """Read each structure type's formula from the config collection, validate, test, compile."""
    formulas, problems = {}, {}
    for doc in config_collection().find({"inspections.formula": {"$type": "object"}}):
        name, defn = doc["name"], doc["inspections"]["formula"]
        try:
            errors = check_definition(defn)
            if not errors and RUN_STORED_TESTS:
                errors = run_tests_mongo(defn)
            if not errors:
                formulas[name] = {"hash": formula_hash(defn), "definition": defn,
                                  "expr": compile_formula(defn)}
        except (KeyError, TypeError, ValueError, OperationFailure) as e:
            errors = [str(e)]
        if errors:
            problems[name] = errors
    return formulas, problems

def build_pipeline(formulas, run_id, keep_log=True):
    branches = [{
        "case": {"$eq": ["$structure_type", _literal(name)]},
        "then": {"$mergeObjects": [{"formula_hash": _literal(f["hash"])}, f["expr"]]},
    } for name, f in formulas.items()]

    head = [
        {"$lookup": {"from": structure_inspection_collection().name,
                     "localField": "asset.name", "foreignField": "asset.name",
                     "pipeline": [{"$sort": {"date": -1}}, {"$limit": 1}], "as": "insp"}},
        {"$set": {"insp": {"$first": "$insp"}, "structure_type": "$type.name"}},
        {"$set": {"calc": {"$switch": {"branches": [
            {"case": {"$eq": [{"$ifNull": ["$insp", None]}, None]},
             "then": {"status": "no_inspection", "bci": None}},
            *branches,
        ], "default": {"status": "no_formula", "bci": None}}}}},
    ]

    if keep_log:                                   # log rows now, publish to structures afterwards
        tail = [
            {"$project": {"_id": 0, "run_id": _literal(run_id), "asset_name": "$asset.name",
                          "structure_id": "$_id",
                          "inspection_id": "$insp._id", "inspection_date": "$insp.date",
                          "structure_type": 1, "formula_hash": "$calc.formula_hash",
                          "status": "$calc.status", "bci": "$calc.bci", "computed_at": "$$NOW"}},
            {"$merge": {"into": bci_results().name, "on": ["run_id", "asset_name"],
                        "whenMatched": "fail", "whenNotMatched": "insert"}},
        ]
    else:                                          # no log: score goes straight onto the structure
        tail = [
            {"$project": {"structure_condition_index": "$calc.bci"}},    # _id is kept automatically
            {"$merge": {"into": structure_asset_collection().name, "on": "_id",
                        "whenMatched": "merge", "whenNotMatched": "discard"}},
        ]
    return head + tail

def publish_scores(run_id):
    """Copy this run's scores onto each structure document as structure_condition_index."""
    list(bci_results().aggregate([
        {"$match": {"run_id": run_id}},
        {"$project": {"_id": "$structure_id", "structure_condition_index": "$bci"}},
        {"$merge": {"into": structure_asset_collection().name, "on": "_id",
                    "whenMatched": "merge", "whenNotMatched": "discard"}},
    ]))

def recalc_all(dry_run=False):
    run_id, started = uuid.uuid4().hex, datetime.now(timezone.utc)
    formulas, problems = load_formulas()
    by_status = {"$group": {"_id": "$status", "n": {"$sum": 1}}}

    if dry_run:                                    # always the full version, so it can count by status
        pipeline = build_pipeline(formulas, run_id, keep_log=True)
        pipeline[-1] = by_status
        counts = {r["_id"]: r["n"] for r in structure_asset_collection().aggregate(pipeline)}

    elif KEEP_RESULTS_LOG:
        ensure_indexes(keep_log=True)
        snaps = bci_formula_snapshots()
        for name, f in formulas.items():
            snaps.update_one({"_id": f["hash"]},
                             {"$setOnInsert": {"structure_type": name,
                                               "definition": f["definition"], "first_seen": started}},
                             upsert=True)
        list(structure_asset_collection().aggregate(build_pipeline(formulas, run_id, keep_log=True)))
        publish_scores(run_id)
        counts = {r["_id"]: r["n"] for r in bci_results().aggregate(
            [{"$match": {"run_id": run_id}}, by_status])}

    else:                                          # logging off: one aggregation, nothing else written
        ensure_indexes(keep_log=False)
        list(structure_asset_collection().aggregate(build_pipeline(formulas, run_id, keep_log=False)))
        scored = structure_asset_collection().count_documents({"structure_condition_index": {"$ne": None}})
        counts = {"scored": scored,
                  "not_scored": structure_asset_collection().count_documents({}) - scored}

    return {"run_id": run_id, "dry_run": dry_run, "counts": counts, "problems": problems}

# ---------------------------------------------------------------------------
# Structure Condition Index (SCI) Assessment - endpoints
# --------------------------------------------------------------------------



@structure_condition_index_bp.route("/assess", defaults={"id": None}, methods=["GET"])
@structure_condition_index_bp.route("/<id>/assess", methods=["GET"])
@authenticate_request("dashboard-structure_condition_index-assess")
def assess(id):

    _assess()

    # redirect to the structures catalogue page after assessment
    return redirect(url_for(f"dashboard.{dashboard_bp.name}.dashboard"))

