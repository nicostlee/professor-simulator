"""The four LLM tasks.

| Task | Function              | Input                                                        | Output (JSON)                                   |
|------|-----------------------|--------------------------------------------------------------|-------------------------------------------------|
| 1    | generate_event        | week, stats, character profile + memory, template, follow-up | title, type, background, dialogue, 3-4 choices  |
| 2    | student_reaction      | character profile + memory, event, professor's choice        | reaction line, mood                             |
| 3    | analyze_decision      | event, choice, reaction, Python-computed deltas              | feelings / fairness / workload / follow-up hint |
| 4    | semester_review       | full game log + Python statistics            (see review.py) | comment, pattern, favourites, evaluations, ...  |

Every task validates the JSON and falls back to safe content, so one failed call never stops the game.
"""
import prompts
from events import CATEGORY_LABELS, VALID_STANCES, validate_event, fallback_event, week_note
from students import profile_text, memory_text, favor_label

MOODS = ("開心", "感動", "鬆一口氣", "無奈", "尷尬", "不爽", "傻眼")

# plain-language meaning of each stance, so the analysis can't misread a refusal as a concession
DECISION_PLAIN = {
    "principle": "教授拒絕了他的要求，照規定處理，沒有開特例。",
    "compromise": "教授直接答應了他的要求，等於開了特例。",
    "conditional": "教授答應了，但要他付出代價或附帶條件。",
    "delegate": "教授沒有自己決定，把事情交給系辦、助教或正式程序。",
    "humor": "教授沒有正面回答，用開玩笑帶過。",
}

FALLBACK_REACTIONS = {
    "principle": ("好啦……我知道了。", "無奈"),
    "compromise": ("真的嗎！謝謝教授！", "開心"),
    "conditional": ("好，那我試試看。", "鬆一口氣"),
    "delegate": ("喔……那我再去問問看。", "無奈"),
    "humor": ("欸教授你很壞欸。", "傻眼"),
}


def recent_events_text(state, limit=4):
    recent = state["history"][-limit:]
    if not recent:
        return "（學期剛開始，還沒有）"
    return "；".join(f"第{h['week']}週 {h['speaker_name']}「{h['title']}」→ 教授{h['stance_label']}" for h in recent)


# ---------------------------------------------------------------------------
# Task 1
# ---------------------------------------------------------------------------
def generate_event(llm, state, template, speaker, followup):
    person_favor = (
        state["student_favor"].get(speaker["id"], "（教職員，沒有個別好感度）")
        if not speaker.get("is_npc") else "（教職員，沒有個別好感度）"
    )
    # the 4th response style comes from the hand-written template (delegate or humor)
    template_stances = [c["stance"] for c in template["choices"]]
    extra_stance = "delegate" if "delegate" in template_stances else "humor"

    followup_note = ""
    if followup:
        followup_note = f"這個事件是之前決定的後續發展：{followup['hint']}（源自第{followup['from_week']}週「{followup['from_title']}」），請把它寫進事件裡。"

    prompt = prompts.EVENT_GENERATION.substitute(
        week=state["week"], total_weeks=state["total_weeks"], week_note=week_note(state["week"], state["total_weeks"]),
        favor=state["stats"]["favor"], quality=state["stats"]["quality"], stress=state["stats"]["stress"],
        recent_events=recent_events_text(state), profile=profile_text(speaker), person_favor=person_favor,
        memory=memory_text(state, speaker["id"]), category=template["category"],
        category_label=CATEGORY_LABELS[template["category"]], template_title=template["title"],
        template_background=template["background"], template_dialogue=template["dialogue"],
        followup_note=followup_note, person_name=speaker["name"],
        extra_stance=extra_stance, extra_desc=prompts.EXTRA_STANCE_DESC[extra_stance],
        style_rules=prompts.STYLE_RULES,
    )
    event = llm.chat_json(
        "task1_event_generation", prompt, validate=lambda d: validate_event(d, template, speaker), max_tokens=700,
        # with "minimal" reasoning gpt-5-nano often wrote a refusal under "compromise"; "low" fixed it (~3.5 s)
        effort="low",
    )
    if event is None:
        state["llm_failures"] += 1
        event = fallback_event(template, speaker)
    event["followup_from"] = followup
    return event


# ---------------------------------------------------------------------------
# Task 2
# ---------------------------------------------------------------------------
def student_reaction(llm, state, event, speaker, choice, stance_label):
    if speaker.get("is_npc"):
        favor_text, label = "（教職員）", "普通"
    else:
        favor_text = state["student_favor"][speaker["id"]]
        label = favor_label(favor_text)

    prompt = prompts.STUDENT_REACTION.substitute(
        profile=profile_text(speaker), person_favor=favor_text, favor_label=label,
        memory=memory_text(state, speaker["id"]), event_title=event["event_title"], background=event["background"],
        student_dialogue=event["student_dialogue"], choice_text=choice["text"], stance_label=stance_label,
        style_rules=prompts.STYLE_RULES,
    )

    def validate(d):
        reaction = str(d.get("reaction", "")).strip()
        if not reaction:
            return None
        mood = str(d.get("mood", "")).strip()
        return {"reaction": reaction, "mood": mood if mood in MOODS else "無奈", "source": "llm"}

    result = llm.chat_json("task2_student_dialogue", prompt, validate=validate, max_tokens=300)
    if result is None:
        state["llm_failures"] += 1
        line, mood = FALLBACK_REACTIONS[choice["stance"]]
        result = {"reaction": line, "mood": mood, "source": "fallback"}
    return result


# ---------------------------------------------------------------------------
# Task 3
# ---------------------------------------------------------------------------
def delta_text(applied, students, npcs):
    names = {"favor": "整體好感度", "quality": "教學品質", "stress": "教授壓力"}
    parts = [f"{names[k]} {v:+d}" for k, v in applied["stats"].items() if v]
    for sid, v in applied["students"].items():
        parts.append(f"{students[sid]['name']}好感度 {v:+d}")
    return "、".join(parts) or "數值沒有變化"


def analyze_decision(llm, state, event, speaker, choice, stance_label, reaction, applied, students, npcs):
    prompt = prompts.DECISION_ANALYSIS.substitute(
        week=state["week"], event_title=event["event_title"], category_label=CATEGORY_LABELS[event["event_type"]],
        person_name=speaker["name"], person_type=speaker["type"], student_dialogue=event["student_dialogue"],
        choice_text=choice["text"], stance_label=stance_label, decision_plain=DECISION_PLAIN[choice["stance"]],
        reaction=reaction["reaction"], delta_text=delta_text(applied, students, npcs), precedents=state["precedents"],
    )

    def validate(d):
        out = {}
        for key in ("student_feeling", "fairness", "workload", "inner_voice"):
            value = str(d.get(key, "")).strip()
            if not value:
                return None
            out[key] = value
        f = d.get("followup") if isinstance(d.get("followup"), dict) else {}
        category = str(f.get("category", "")).strip()
        out["followup"] = {
            "will_happen": bool(f.get("will_happen")) and category in CATEGORY_LABELS,
            "category": category if category in CATEGORY_LABELS else "social",
            "hint": str(f.get("hint", "")).strip(),
        }
        out["source"] = "llm"
        return out

    result = llm.chat_json("task3_decision_analysis", prompt, validate=validate, max_tokens=500, effort="low")
    if result is None:
        state["llm_failures"] += 1
        result = {
            "student_feeling": "他心裡怎麼想，只有他自己知道。",
            "fairness": "這個決定會不會開先例，要看之後怎麼處理。",
            "workload": "工作量大概差不多。",
            "inner_voice": "今天也是努力活下來的一天。",
            "followup": {"will_happen": False, "category": "social", "hint": ""},
            "source": "fallback",
        }
    return result
