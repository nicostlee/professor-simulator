"""Event templates: choosing this week's event, validating LLM-generated events, and safe fallbacks."""
import json
import os

CATEGORY_LABELS = {
    "grade": "成績相關",
    "course": "課程相關",
    "attendance": "出席相關",
    "social": "人際相關",
    "admin": "行政相關",
    "special": "特殊事件",
}
VALID_STANCES = ("principle", "compromise", "conditional", "delegate", "humor")


def load_templates(data_dir):
    with open(os.path.join(data_dir, "events.json"), "r", encoding="utf8") as f:
        templates = json.load(f)
    return {t["id"]: t for t in templates}


def week_note(week, total_weeks):
    if week <= 2:
        return "現在是開學初，加退選期間。"
    if week in (8, 9):
        return "現在是期中考週。"
    if week >= total_weeks - 2:
        return "現在是期末考週，大家都很崩潰。"
    if week >= total_weeks - 5:
        return "期末快到了。"
    return ""


def pick_template(state, templates, rng):
    """Pick an unused template that fits this week; prefer a due follow-up's category; avoid repeating categories."""
    week = state["week"]
    used = set(state["used_templates"])
    last_category = state["history"][-1]["category"] if state["history"] else None

    followup = None
    for f in state["followups"]:
        if f["due_week"] <= week:
            followup = f
            break

    def candidates(require_week=True, category=None):
        result = []
        for t in templates.values():
            if t["id"] in used:
                continue
            if require_week and not (t["weeks"][0] <= week <= t["weeks"][1]):
                continue
            if category and t["category"] != category:
                continue
            result.append(t)
        return result

    pool = []
    if followup:
        pool = candidates(True, followup["category"]) or candidates(False, followup["category"])
        if pool:
            state["followups"].remove(followup)
        else:
            followup = None
    if not pool:
        pool = candidates(True)
        varied = [t for t in pool if t["category"] != last_category]
        pool = varied or pool
    if not pool:
        pool = candidates(False)
    if not pool:  # every template used: allow repeats, least recently used first
        order = {tid: i for i, tid in enumerate(state["used_templates"])}
        pool = sorted(templates.values(), key=lambda t: order.get(t["id"], -1))[:5]

    def distance(t):  # 0 inside the template's week window, otherwise weeks away from it
        low, high = t["weeks"]
        return 0 if low <= week <= high else min(abs(week - low), abs(week - high))

    if any(distance(t) for t in pool):  # nothing fits this week: use the closest windows only
        nearest = min(distance(t) for t in pool)
        pool = [t for t in pool if distance(t) == nearest]
    # inside the window, templates whose window is about to close are more urgent
    pool.sort(key=lambda t: t["weeks"][1])
    weights = [1.0 / (1 + max(0, t["weeks"][1] - week)) + 0.2 for t in pool]
    template = rng.choices(pool, weights=weights, k=1)[0]
    return template, followup


def pick_speaker(state, template, students, npcs, rng):
    """Choose who brings this event; avoid the same student two weeks in a row."""
    last_speaker = state["history"][-1]["speaker_id"] if state["history"] else None
    options = [sid for sid in template["speakers"] if sid in students or sid in npcs]
    if not options:
        options = list(students)
    fresh = [sid for sid in options if sid != last_speaker]
    sid = rng.choice(fresh or options)
    return students.get(sid) or npcs.get(sid)


def fallback_event(template, speaker):
    """A safe, hand-written event used when the LLM fails."""
    return {
        "template_id": template["id"],
        "event_title": template["title"],
        "event_type": template["category"],
        "speaker_id": speaker["id"],
        "student_name": speaker["name"],
        "background": template["background"],
        "student_dialogue": template["dialogue"],
        "choices": [
            {"id": i + 1, "text": c["text"], "stance": c["stance"]}
            for i, c in enumerate(template["choices"])
        ],
        "source": "fallback",
    }


def validate_event(data, template, speaker):
    """Turn raw LLM JSON into a safe event, or return None if it is unusable."""
    title = str(data.get("event_title", "")).strip()
    dialogue = str(data.get("student_dialogue", "")).strip()
    background = str(data.get("background", "")).strip() or template["background"]
    raw_choices = data.get("choices")
    # preferred format: {"responses": {"principle": "...", "compromise": "...", ...}}
    # the stance is the key, so the model can't put a "yes" under "principle"
    if isinstance(data.get("responses"), dict):
        raw_choices = [{"text": text, "stance": stance} for stance, text in data["responses"].items()]
    if not title or not dialogue or not isinstance(raw_choices, list):
        return None

    choices, seen = [], set()
    for c in raw_choices:
        if not isinstance(c, dict):
            continue
        text = str(c.get("text", "")).strip()
        stance = str(c.get("stance", "")).strip().lower()
        if not text or stance not in VALID_STANCES or stance in seen:
            continue
        seen.add(stance)
        choices.append({"id": len(choices) + 1, "text": text, "stance": stance})
        if len(choices) == 4:
            break
    # repair instead of reject: every event must offer both "principle" and "compromise",
    # so missing ones are filled in from the hand-written template
    for needed in ("principle", "compromise"):
        if needed in seen:
            continue
        backup = next((c for c in template["choices"] if c["stance"] == needed), None)
        if backup is None:
            continue
        if len(choices) == 4:
            drop = next(c for c in reversed(choices) if c["stance"] not in ("principle", "compromise"))
            choices.remove(drop)
            seen.discard(drop["stance"])
        choices.append({"text": backup["text"], "stance": needed})
        seen.add(needed)
    choices.sort(key=lambda c: VALID_STANCES.index(c["stance"]))
    choices = [{"id": i + 1, "text": c["text"], "stance": c["stance"]} for i, c in enumerate(choices)]
    if len(choices) < 3:
        return None

    return {
        "template_id": template["id"],
        "event_title": title[:20],
        # Python decides the category and the speaker; the LLM can't change them
        "event_type": template["category"],
        "speaker_id": speaker["id"],
        "student_name": speaker["name"],
        "background": background,
        "student_dialogue": dialogue,
        "choices": choices,
        "source": "llm",
    }
