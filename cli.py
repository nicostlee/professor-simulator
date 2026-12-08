"""Terminal version of the game (same engine as the web UI). Useful for quick testing.

    python cli.py
"""
import os
import sys

from game import Game, list_runs
from llm import LLMClient

STAT_NAMES = {"favor": "好感", "quality": "品質", "stress": "壓力"}


def status_line(state):
    s = state["stats"]
    return f"Week {state['week']}/{state['total_weeks']}｜學生好感 {s['favor']}｜教學品質 {s['quality']}｜教授壓力 {s['stress']}"


def regenerate_review(game, run_id):
    """python cli.py --review RUN_ID : rewrite the semester review of a finished run without replaying it."""
    game.load(os.path.join(game.config.output_dir, "runs", run_id, "state.json"))
    game.state["review"] = None
    review, folder = game.finish()
    print(f"稱號：{review['title']}　綽號：{review.get('nickname', '')}\n\n{review['professor_comment']}")
    for e in review.get("student_evaluations", []):
        print(f"- {e['name']}：{e['comment']}")
    print(f"\n已更新 {folder}")


def main():
    LLMClient.set_api_key(os.environ.get("OPENAI_API_KEY") or input("OpenAI API Key: ").strip())
    game = Game()
    if len(sys.argv) == 3 and sys.argv[1] == "--review":
        regenerate_review(game, sys.argv[2])
        return

    unfinished = [r for r in list_runs(game.config.output_dir) if not r["ended"]]
    if unfinished and input(f"有未完成的學期 {unfinished[0]['run_id']}，要繼續嗎？(y/n) ").strip().lower() == "y":
        game.load(unfinished[0]["path"])
    else:
        game.new_game()
    print(f"\n《教授模擬器：這學期又要活下來了》 存檔：{game.state['run_id']}")

    while not game.state["ended"]:
        print("\n" + "=" * 60 + "\n" + status_line(game.state))
        print("（學生正在走向研究室……）", flush=True)
        event = game.next_event()
        speaker = game.person(event["speaker_id"])
        print(f"\n【{event['event_title']}】{speaker['emoji']} {speaker['name']}（{speaker['type']}）")
        print(f"{event['background']}")
        print(f"\n{speaker['name']}：「{event['student_dialogue']}」\n")
        for c in event["choices"]:
            print(f"  ({c['id']}) {c['text']}")
        valid = {str(c["id"]) for c in event["choices"]}
        while True:
            pick = input("\n教授的回應： ").strip()
            if pick in valid:
                break
        print("（……）", flush=True)
        record = game.choose(int(pick))
        deltas = "  ".join(f"{STAT_NAMES[k]}{v:+d}" for k, v in record["applied"]["stats"].items() if v)
        students = "  ".join(f"{game.students[k]['name']}{v:+d}" for k, v in record["applied"]["students"].items())
        print(f"\n{speaker['name']}（{record['mood']}）：「{record['reaction']}」")
        print(f"\n數值：{deltas or '無'}  {students}  本週固定壓力 +{record['weekly_stress']}")
        print(f"決策分析：{record['analysis']['fairness']} {record['analysis']['workload']}")
        print(f"教授內心 OS：{record['analysis']['inner_voice']}")
        if record["followup_scheduled"]:
            print(f"⚠ 之後可能會有後續：{record['followup_scheduled']['hint']}")
        input("\n(按換行到下一週)... ")

    ending = game.state["ending"]
    print("\n" + "=" * 60 + f"\n學期結束：{ending['title']}\n{ending['text']}\n（正在產生學期回顧……）", flush=True)
    review, folder = game.finish()
    print(f"\n稱號：{review['title']}　學生私下叫你：{review.get('nickname', '')}")
    print(f"\n{review['professor_comment']}\n\n決策模式：{review['decision_pattern']}")
    for e in review.get("student_evaluations", []):
        print(f"- {e['name']}：{e['comment']}")
    print(f"\n完整紀錄已存到 {folder}")


if __name__ == "__main__":
    main()
    sys.exit()
