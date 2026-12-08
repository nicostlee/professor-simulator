"""Student and staff characters, and each character's memory of past interactions."""
import json
import os


def load_characters(data_dir):
    with open(os.path.join(data_dir, "students.json"), "r", encoding="utf8") as f:
        data = json.load(f)
    students = {s["id"]: dict(s, is_npc=False) for s in data["students"]}
    npcs = {n["id"]: dict(n, is_npc=True) for n in data["npcs"]}
    return students, npcs


def profile_text(person):
    lines = [
        f"姓名：{person['name']}（{person['type']}）",
        f"個性：{person['personality']}",
        f"背景：{person['background']}",
        f"說話風格：{person['speech_style']}",
    ]
    if person.get("request_habit"):
        lines.append(f"常見的要求：{person['request_habit']}")
    return "\n".join(lines)


def memory_text(state, person_id, limit=3):
    """Summarise the last few interactions with this character so they never act like it's the first meeting."""
    past = [h for h in state["history"] if h["speaker_id"] == person_id][-limit:]
    if not past:
        return "這是這學期第一次來找教授。"
    lines = []
    for h in past:
        lines.append(
            f"- 第{h['week']}週「{h['title']}」：他說「{h['dialogue']}」，"
            f"教授回「{h['choice_text']}」（{h['stance_label']}），他的反應是「{h['reaction']}」"
        )
    return "之前跟教授的互動：\n" + "\n".join(lines)


def favor_label(value):
    if value >= 80:
        return "超喜歡教授"
    if value >= 60:
        return "對教授印象不錯"
    if value >= 40:
        return "普通"
    if value >= 20:
        return "對教授有點不爽"
    return "很討厭教授"
