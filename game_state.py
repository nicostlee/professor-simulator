"""Game state and all numeric rules. Only Python changes the numbers; the LLM never does."""
import json
import os
import random
import time

STAT_KEYS = ("favor", "quality", "stress")


def clamp(value, low=0, high=100):
    return max(low, min(high, int(round(value))))


def load_rules(data_dir):
    with open(os.path.join(data_dir, "rules.json"), "r", encoding="utf8") as f:
        return json.load(f)


def new_state(rules, students, weeks, seed=None):
    run_id = time.strftime("%Y%m%d_%H%M%S") + f"_{random.randint(100, 999)}"
    return {
        "run_id": run_id,
        "seed": seed if seed is not None else random.randint(0, 10 ** 6),
        "week": 1,
        "total_weeks": weeks,
        "stats": {k: rules["stats"][k]["initial"] for k in STAT_KEYS},
        "student_favor": {sid: rules["student_initial_favor"] for sid in students},
        "history": [],            # one record per finished event
        "current_event": None,     # event waiting for the professor's choice
        "last_result": None,       # result of the last choice (shown until "next week")
        "used_templates": [],
        "followups": [],           # follow-up events scheduled from the decision analysis
        "precedents": 0,           # how many times the professor compromised
        "ended": False,
        "ending": None,
        "review": None,
        "llm_failures": 0,
    }


def compute_effects(rules, stance, category, speaker, students, bias=None):
    """Deterministic effect of one decision. Returns per-stat deltas and per-student favor deltas."""
    base = rules["stances"][stance]
    mult = rules["category_multipliers"].get(category, {})
    deltas = {
        "favor": base["favor"] * mult.get("favor", 1.0),
        "quality": base["quality"] * mult.get("quality", 1.0),
        "stress": base["stress"] * mult.get("stress", 1.0),
    }
    for key, value in (bias or {}).items():
        if key in deltas:
            deltas[key] += value

    student_deltas = {}
    if not speaker.get("is_npc"):
        value = base["student"] * mult.get("student", 1.0)
        modifier = rules["type_modifiers"].get(speaker["type"], {})
        value += modifier.get(stance, 0)
        value *= modifier.get("scale", 1.0)
        student_deltas[speaker["id"]] = value

        # classmates who care about fairness react to special treatment of others
        watch = rules["fairness_watch"]
        if category in watch["categories"]:
            for sid, student in students.items():
                if sid == speaker["id"] or not student.get("values_fairness"):
                    continue
                if stance == "compromise":
                    student_deltas[sid] = student_deltas.get(sid, 0) + watch["compromise_penalty"]
                elif stance == "principle":
                    student_deltas[sid] = student_deltas.get(sid, 0) + watch["principle_bonus"]

    return {
        "stats": {k: int(round(v)) for k, v in deltas.items()},
        "students": {k: int(round(v)) for k, v in student_deltas.items() if int(round(v)) != 0},
    }


def weekly_stress(rules, week):
    extra = rules["exam_week_extra_stress"] if week in rules["exam_weeks"] else 0
    return rules["weekly_stress"] + extra


def apply_effects(state, effects):
    """Apply deltas with clamping; return the deltas that were actually applied."""
    applied = {"stats": {}, "students": {}}
    for key, delta in effects["stats"].items():
        old = state["stats"][key]
        state["stats"][key] = clamp(old + delta)
        applied["stats"][key] = state["stats"][key] - old
    for sid, delta in effects["students"].items():
        if sid not in state["student_favor"]:
            continue
        old = state["student_favor"][sid]
        state["student_favor"][sid] = clamp(old + delta)
        applied["students"][sid] = state["student_favor"][sid] - old
    return applied


def check_special_ending(rules, state):
    for key, rule in rules["endings"].items():
        value = state["stats"][rule["stat"]]
        hit = value >= rule["value"] if rule["op"] == ">=" else value <= rule["value"]
        if hit:
            return {"key": key, "title": rule["title"], "text": rule["text"], "special": True}
    return None


def run_dir(output_dir, state):
    path = os.path.join(output_dir, "runs", state["run_id"])
    os.makedirs(path, exist_ok=True)
    return path


def save_state(output_dir, state):
    path = os.path.join(run_dir(output_dir, state), "state.json")
    with open(path, "w", encoding="utf8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    return path


def load_state(path):
    with open(path, "r", encoding="utf8") as f:
        return json.load(f)
