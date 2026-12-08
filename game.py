"""Game engine of 《教授模擬器：這學期又要活下來了》. Used by both the Streamlit UI (ui.py) and the terminal (cli.py)."""
import json
import os
import random

import game_state as gs
import llm_tasks
from events import CATEGORY_LABELS, load_templates, pick_template, pick_speaker
from llm import LLMClient
from review import semester_review, write_outputs
from students import load_characters

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class Config:
    def __init__(self, config_file=os.path.join(BASE_DIR, "config.json")):
        with open(config_file, "r", encoding="utf8") as f:
            data = json.load(f)
        self.model = data["model"]
        self.weeks = data["weeks"]
        self.data_dir = os.path.join(BASE_DIR, *data["data_dir"])
        self.output_dir = os.path.join(BASE_DIR, *data["output_dir"])
        self.seed = data.get("seed")
        os.makedirs(self.output_dir, exist_ok=True)


class Game:
    def __init__(self, config=None):
        self.config = config or Config()
        self.rules = gs.load_rules(self.config.data_dir)
        self.templates = load_templates(self.config.data_dir)
        self.students, self.npcs = load_characters(self.config.data_dir)
        self.llm = LLMClient(self.config.model)
        self.state = None

    # ----- lifecycle -----

    def new_game(self, seed=None):
        self.state = gs.new_state(self.rules, self.students, self.config.weeks,
                                  seed if seed is not None else self.config.seed)
        self._bind_trace()
        self.save()
        return self.state

    def load(self, state_path):
        self.state = gs.load_state(state_path)
        self._bind_trace()
        return self.state

    def _bind_trace(self):
        self.llm.trace_file = os.path.join(gs.run_dir(self.config.output_dir, self.state), "llm_trace.jsonl")

    def save(self):
        return gs.save_state(self.config.output_dir, self.state)

    def person(self, person_id):
        return self.students.get(person_id) or self.npcs.get(person_id)

    def rng(self):
        return random.Random(f"{self.state['seed']}-{self.state['week']}-{len(self.state['history'])}")

    # ----- one week -----

    def next_event(self):
        """Generate this week's event (LLM Task 1). Safe to call twice: returns the pending event."""
        state = self.state
        if state["ended"]:
            return None
        if state["current_event"]:
            return state["current_event"]
        rng = self.rng()
        template, followup = pick_template(state, self.templates, rng)
        speaker = pick_speaker(state, template, self.students, self.npcs, rng)
        event = llm_tasks.generate_event(self.llm, state, template, speaker, followup)
        state["current_event"] = event
        state["last_result"] = None
        self.save()
        return event

    def choose(self, choice_id):
        """Resolve the professor's choice: Python rules -> Task 2 reaction -> Task 3 analysis -> save."""
        state = self.state
        event = state["current_event"]
        if not event:
            raise RuntimeError("no pending event")
        choice = next((c for c in event["choices"] if c["id"] == choice_id), None)
        if choice is None:
            raise ValueError(f"unknown choice {choice_id}")

        template = self.templates.get(event["template_id"], {})
        speaker = self.person(event["speaker_id"])
        stance = choice["stance"]
        stance_label = self.rules["stances"][stance]["label"]

        # 1) numbers: decided by Python only
        effects = gs.compute_effects(self.rules, stance, event["event_type"], speaker, self.students,
                                     bias=template.get("bias"))
        # 2) Task 2: the character reacts (uses favor *before* the change)
        reaction = llm_tasks.student_reaction(self.llm, state, event, speaker, choice, stance_label)
        applied = gs.apply_effects(state, effects)
        # 3) Task 3: the LLM analyses the decision, given the deltas Python computed
        analysis = llm_tasks.analyze_decision(self.llm, state, event, speaker, choice, stance_label,
                                              reaction, applied, self.students, self.npcs)
        # 4) end of week: fixed workload stress
        week_stress = gs.weekly_stress(self.rules, state["week"])
        state["stats"]["stress"] = gs.clamp(state["stats"]["stress"] + week_stress)

        if stance == "compromise":
            state["precedents"] += 1
        scheduled = self._maybe_schedule_followup(analysis, stance, event)

        record = {
            "week": state["week"], "template_id": event["template_id"], "title": event["event_title"],
            "category": event["event_type"], "category_label": CATEGORY_LABELS[event["event_type"]],
            "speaker_id": speaker["id"], "speaker_name": speaker["name"], "speaker_type": speaker["type"],
            "is_npc": speaker.get("is_npc", False), "background": event["background"],
            "dialogue": event["student_dialogue"], "choices": event["choices"], "choice_id": choice_id,
            "choice_text": choice["text"], "stance": stance, "stance_label": stance_label,
            "reaction": reaction["reaction"], "mood": reaction["mood"], "analysis": analysis,
            "applied": applied, "weekly_stress": week_stress, "stats_after": dict(state["stats"]),
            "followup_from": event.get("followup_from"), "followup_scheduled": scheduled,
            "sources": {"event": event["source"], "reaction": reaction["source"], "analysis": analysis["source"]},
        }
        state["history"].append(record)
        state["used_templates"].append(event["template_id"])
        state["current_event"] = None
        state["last_result"] = record

        ending = gs.check_special_ending(self.rules, state)
        if ending:
            state["ended"], state["ending"] = True, ending
        elif state["week"] >= state["total_weeks"]:
            state["ended"] = True
            state["ending"] = self._normal_ending()
        else:
            state["week"] += 1
        self.save()
        return record

    def _maybe_schedule_followup(self, analysis, stance, event):
        f = analysis.get("followup") or {}
        cfg = self.rules["followup"]
        state = self.state
        if not f.get("will_happen") or not f.get("hint") or len(state["followups"]) >= cfg["max_pending"]:
            return None
        chance = cfg["compromise_chance"] if stance == "compromise" else cfg["base_chance"]
        chance = min(cfg["max_chance"], chance + cfg["precedent_bonus"] * state["precedents"])
        rng = self.rng()
        if rng.random() >= chance:
            return None
        followup = {
            "category": f["category"], "hint": f["hint"],
            "due_week": state["week"] + rng.choice(cfg["delay_weeks"]),
            "from_week": state["week"], "from_title": event["event_title"],
        }
        state["followups"].append(followup)
        return followup

    def _normal_ending(self):
        s = self.state["stats"]
        if s["favor"] >= 75 and s["quality"] >= 70 and s["stress"] < 70:
            text = "學生愛你、課也教得好，甚至還有時間喝咖啡。你是傳說中的那種教授。"
        elif s["stress"] >= 85:
            text = "你撐過了這學期，但黑眼圈已經掉到下巴了。寒假請好好休息。"
        elif s["favor"] < 35:
            text = "課是教完了，但學生看到你都會繞路走。"
        elif s["quality"] < 40:
            text = "大家都過得很開心，只是期末考的平均好像高得有點可疑。"
        else:
            text = "有笑有淚，有妥協也有堅持，你平安撐過了這學期。"
        return {"key": "normal", "title": "撐過這學期了！", "text": text, "special": False}

    # ----- settlement -----

    def finish(self):
        """Run LLM Task 4 and write review.json / review.md. Safe to call twice."""
        if not self.state["ended"]:
            raise RuntimeError("semester not finished")
        if not self.state.get("review"):
            self.state["review"] = semester_review(self.llm, self.state, self.rules, self.students)
            self.save()
        folder = write_outputs(self.config.output_dir, self.state)
        return self.state["review"], folder


def list_runs(output_dir):
    """All saved runs, newest first: (run_id, path, ended)."""
    root = os.path.join(output_dir, "runs")
    if not os.path.isdir(root):
        return []
    runs = []
    for run_id in sorted(os.listdir(root), reverse=True):
        path = os.path.join(root, run_id, "state.json")
        if os.path.exists(path):
            try:
                state = gs.load_state(path)
            except (OSError, json.JSONDecodeError):
                continue
            runs.append({"run_id": run_id, "path": path, "ended": state.get("ended", False),
                         "week": state.get("week"), "has_review": bool(state.get("review"))})
    return runs
