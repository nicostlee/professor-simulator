"""Semester settlement: Python statistics + LLM Task 4 (semester review), and writing the output files."""
import json
import os
from collections import Counter

import prompts
from game_state import run_dir
from students import favor_label

STAT_NAMES = {"favor": "整體好感度", "quality": "教學品質", "stress": "教授壓力"}


def impact_of(record):
    return sum(abs(v) for v in record["applied"]["stats"].values()) + sum(
        abs(v) for v in record["applied"]["students"].values())


def compute_stats(state, rules, students):
    history = state["history"]
    counts = Counter(h["stance"] for h in history)
    total = max(1, len(history))
    shares = {k: counts.get(k, 0) / total for k in rules["stances"]}

    per_student = {}
    for sid, student in students.items():
        talks = [h for h in history if h["speaker_id"] == sid]
        per_student[sid] = {
            "name": student["name"], "type": student["type"], "favor": state["student_favor"][sid],
            "label": favor_label(state["student_favor"][sid]), "visits": len(talks),
        }
    ranked = sorted(per_student.values(), key=lambda s: s["favor"], reverse=True)
    biggest = max(history, key=impact_of) if history else None
    major = sorted(history, key=impact_of, reverse=True)[:3]
    return {
        "counts": {rules["stances"][k]["label"]: counts.get(k, 0) for k in rules["stances"]},
        "shares": shares,
        "most_used": rules["stances"][counts.most_common(1)[0][0]]["label"] if history else "（沒有）",
        "compromise_rate": round(shares.get("compromise", 0) * 100),
        "principle_rate": round(shares.get("principle", 0) * 100),
        "per_student": per_student,
        "favorite": ranked[0] if ranked else None,
        "least_favorite": ranked[-1] if ranked else None,
        "biggest": biggest,
        "major_events": major,
        "weeks_played": len(history),
    }


def title_for(state, stats):
    ending = state["ending"] or {}
    if ending.get("special"):
        return {"burnout": "過勞的教學戰士", "revolt": "全班公敵", "takeover": "被收回課程的教授"}.get(
            ending.get("key"), "提早下課的教授")
    f, q, s = (state["stats"][k] for k in ("favor", "quality", "stress"))
    share = stats["shares"]
    if f >= 80 and q >= 75:
        return "學生心中的神"
    if share.get("compromise", 0) >= 0.45:
        return "佛系撈撈教授"
    if share.get("principle", 0) >= 0.45 and q >= 75:
        return "鐵面無私包青天"
    if s >= 80:
        return "行政地獄生還者"
    if share.get("humor", 0) >= 0.3:
        return "打太極大師"
    if share.get("conditional", 0) >= 0.35:
        return "談判桌上的教授"
    if share.get("delegate", 0) >= 0.3:
        return "流程至上公務員"
    return "平凡但盡責的教授"


def history_log(state):
    lines = []
    for h in state["history"]:
        deltas = "、".join(f"{STAT_NAMES[k]}{v:+d}" for k, v in h["applied"]["stats"].items() if v) or "無"
        lines.append(
            f"第{h['week']}週［{h['category_label']}］「{h['title']}」— {h['speaker_name']}（{h['speaker_type']}）說：「{h['dialogue']}」"
            f" 教授：「{h['choice_text']}」（{h['stance_label']}） {h['speaker_name']}：「{h['reaction']}」（{h['mood']}）"
            f" 數值：{deltas}"
        )
    return "\n".join(lines)


def _fallback_review(state, stats):
    fav, least, big = stats["favorite"], stats["least_favorite"], stats["biggest"]
    return {
        "professor_comment": f"這學期你最常用的方式是「{stats['most_used']}」，一共處理了 {stats['weeks_played']} 件事。"
                             + (f"第{big['week']}週「{big['title']}」是影響最大的一刻。" if big else ""),
        "decision_pattern": f"妥協 {stats['compromise_rate']}%、堅持原則 {stats['principle_rate']}%。",
        "most_used_style": stats["most_used"],
        "principle_vs_compromise": "妥協比較多。" if stats["compromise_rate"] > stats["principle_rate"] else "堅持原則比較多。",
        "favorite_student": {"name": fav["name"], "reason": f"好感度 {fav['favor']}"} if fav else {"name": "", "reason": ""},
        "least_favorite_student": {"name": least["name"], "reason": f"好感度 {least['favor']}"} if least else {"name": "", "reason": ""},
        "biggest_decision": {"week": big["week"] if big else 0, "reason": big["choice_text"] if big else ""},
        "memorable_moments": [f"第{h['week']}週「{h['title']}」" for h in stats["major_events"]],
        "student_evaluations": [],
        "nickname": "",
        "source": "fallback",
    }


def semester_review(llm, state, rules, students):
    stats = compute_stats(state, rules, students)
    names = {s["name"] for s in students.values()}
    visited = {h["speaker_name"] for h in state["history"] if not h["is_npc"]}

    stance_stats = "\n".join(f"- {label}：{n} 次" for label, n in stats["counts"].items())
    stance_stats += f"\n妥協比例 {stats['compromise_rate']}%，堅持原則比例 {stats['principle_rate']}%"
    student_stats = "\n".join(
        f"- {s['name']}（{s['type']}）：{s['favor']}/100，{s['label']}，來找教授 {s['visits']} 次"
        for s in stats["per_student"].values())
    big = stats["biggest"]
    biggest = (f"第{big['week']}週「{big['title']}」，{big['speaker_name']}，教授選「{big['choice_text']}」"
               if big else "（沒有）")
    ending = state["ending"] or {}

    prompt = prompts.SEMESTER_REVIEW.substitute(
        ending=f"{ending.get('title', '')}：{ending.get('text', '')}",
        favor=state["stats"]["favor"], quality=state["stats"]["quality"], stress=state["stats"]["stress"],
        stance_stats=stance_stats, student_stats=student_stats, biggest=biggest, log=history_log(state),
        style_rules=prompts.STYLE_RULES,
    )

    def validate(d):
        for key in ("professor_comment", "decision_pattern", "most_used_style", "principle_vs_compromise"):
            if not str(d.get(key, "")).strip():
                return None
        for key in ("favorite_student", "least_favorite_student"):
            person = d.get(key)
            if not isinstance(person, dict) or person.get("name") not in names:
                return None
        if not isinstance(d.get("biggest_decision"), dict):
            return None
        d["memorable_moments"] = [str(m) for m in d.get("memorable_moments", []) if str(m).strip()][:3]
        d["student_evaluations"] = [
            e for e in d.get("student_evaluations", [])
            if isinstance(e, dict) and e.get("name") in names and str(e.get("comment", "")).strip()
        ]
        d["nickname"] = str(d.get("nickname", "")).strip()
        d["source"] = "llm"
        return d

    review = llm.chat_json("task4_semester_review", prompt, validate=validate, max_tokens=2000, effort="low")
    if review is None:
        state["llm_failures"] += 1
        review = _fallback_review(state, stats)

    # only keep evaluations from students who actually showed up this semester
    if visited:
        review["student_evaluations"] = [e for e in review["student_evaluations"] if e["name"] in visited] \
            or review["student_evaluations"]
    review["title"] = title_for(state, stats)
    review["stats"] = {
        "counts": stats["counts"], "compromise_rate": stats["compromise_rate"],
        "principle_rate": stats["principle_rate"], "most_used": stats["most_used"],
        "student_favor": {s["name"]: s["favor"] for s in stats["per_student"].values()},
        "major_events": [{"week": h["week"], "title": h["title"], "speaker": h["speaker_name"],
                          "choice": h["choice_text"], "impact": impact_of(h)} for h in stats["major_events"]],
    }
    return review


def write_outputs(output_dir, state):
    """Save the final state, the review as JSON, and a readable Markdown record of the whole semester."""
    folder = run_dir(output_dir, state)
    review = state["review"] or {}
    with open(os.path.join(folder, "review.json"), "w", encoding="utf8") as f:
        json.dump(review, f, ensure_ascii=False, indent=2)

    ending = state["ending"] or {}
    md = [f"# 教授模擬器：學期紀錄 {state['run_id']}", "",
          f"**結局：{ending.get('title', '')}**　{ending.get('text', '')}", "",
          f"**稱號：{review.get('title', '')}**　學生私下叫你：{review.get('nickname', '')}", "",
          f"最終數值：學生整體好感度 {state['stats']['favor']}／教學品質 {state['stats']['quality']}／教授壓力 {state['stats']['stress']}", "",
          "## 教授評語", "", review.get("professor_comment", ""), "",
          "## 決策模式", "", review.get("decision_pattern", ""), "",
          f"- 最常用的方式：{review.get('most_used_style', '')}",
          f"- 妥協還是堅持：{review.get('principle_vs_compromise', '')}"]
    fav, least = review.get("favorite_student", {}), review.get("least_favorite_student", {})
    big = review.get("biggest_decision", {})
    md += [f"- 最喜歡你的學生：{fav.get('name', '')}，{fav.get('reason', '')}",
           f"- 最不喜歡你的學生：{least.get('name', '')}，{least.get('reason', '')}",
           f"- 影響最大的決定：第{big.get('week', '')}週，{big.get('reason', '')}", "",
           "## 難忘時刻", ""]
    md += [f"- {m}" for m in review.get("memorable_moments", [])]
    md += ["", "## 學生對教授的評價", ""]
    md += [f"- **{e['name']}**：{e['comment']}" for e in review.get("student_evaluations", [])]
    md += ["", "## 每週事件紀錄", ""]
    for h in state["history"]:
        deltas = "、".join(f"{STAT_NAMES[k]} {v:+d}" for k, v in h["applied"]["stats"].items() if v) or "無變化"
        md += [f"### 第 {h['week']} 週［{h['category_label']}］{h['title']}", "",
               f"{h['background']}", "",
               f"> **{h['speaker_name']}**：{h['dialogue']}", ">",
               f"> **教授**：{h['choice_text']}（{h['stance_label']}）", ">",
               f"> **{h['speaker_name']}**：{h['reaction']}（{h['mood']}）", "",
               f"- 數值：{deltas}（本週固定壓力 +{h['weekly_stress']}）",
               f"- 決策分析：{h['analysis']['fairness']} {h['analysis']['workload']}",
               f"- 教授內心 OS：{h['analysis']['inner_voice']}", ""]
    with open(os.path.join(folder, "review.md"), "w", encoding="utf8") as f:
        f.write("\n".join(md))
    return folder
