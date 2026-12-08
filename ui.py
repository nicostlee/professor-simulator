"""Web UI for 《教授模擬器：這學期又要活下來了》.

    streamlit run ui.py
"""
import html
import os

import streamlit as st

from game import Game, list_runs
from llm import LLMClient

st.set_page_config(page_title="教授模擬器：這學期又要活下來了", page_icon="🎓", layout="wide")

MOOD_EMOJI = {"開心": "😄", "感動": "🥹", "鬆一口氣": "😮‍💨", "無奈": "😑", "尷尬": "😅", "不爽": "😤", "傻眼": "😳"}
STANCE_COLOR = {"principle": "#2E6FBF", "compromise": "#E08A1E", "conditional": "#2E7D4F",
                "delegate": "#7B61A8", "humor": "#C2416B"}
STAT_META = [("favor", "學生好感度", "#E0607E"), ("quality", "教學品質", "#3B82C4"), ("stress", "教授壓力", "#E0533D")]
CATEGORY_EMOJI = {"grade": "💯", "course": "📚", "attendance": "🕘", "social": "👥", "admin": "🗂️", "special": "⭐"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Press+Start+2P&family=Noto+Sans+TC:wght@400;700;900&display=swap');
html, body, [class*="css"], .stMarkdown, button, input { font-family: 'Noto Sans TC', sans-serif; }
.block-container { padding-top: 1.2rem; max-width: 1280px; }
.pixel { font-family: 'Press Start 2P', 'Noto Sans TC', monospace; letter-spacing: 1px; }
.card { background: #FFFDF6; border: 3px solid #2B2B2B; box-shadow: 5px 5px 0 #2B2B2B; padding: 16px 18px; margin-bottom: 18px; }
.hero { background: #2E5E45; color: #FFF8E7; border: 4px solid #1D3B2C; box-shadow: 6px 6px 0 #1D3B2C; padding: 28px 30px; margin-bottom: 22px; }
.hero h1 { color: #FFE27A; font-weight: 900; font-size: 2.3rem; margin: 0 0 6px 0; }
.hero p { margin: 0; font-size: 1.05rem; opacity: .95; }
.statusbar { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; background: #2E5E45; color: #FFF8E7;
  border: 3px solid #1D3B2C; box-shadow: 5px 5px 0 #1D3B2C; padding: 12px 16px; margin-bottom: 18px; }
.weekbadge { background: #FFE27A; color: #2B2B2B; border: 3px solid #1D3B2C; padding: 8px 10px; font-size: .8rem; }
.meter { flex: 1; min-width: 170px; }
.meter .lbl { font-size: .85rem; font-weight: 700; display: flex; justify-content: space-between; }
.meter .bar { height: 14px; background: #1D3B2C; border: 2px solid #1D3B2C; margin-top: 4px; }
.meter .fill { height: 100%; }
.avatar { width: 96px; height: 96px; display: flex; align-items: center; justify-content: center; font-size: 52px;
  border: 3px solid #2B2B2B; box-shadow: 4px 4px 0 #2B2B2B; image-rendering: pixelated; flex-shrink: 0; }
.who { display: flex; gap: 16px; align-items: center; }
.who .name { font-size: 1.35rem; font-weight: 900; }
.tag { display: inline-block; font-size: .78rem; font-weight: 700; padding: 2px 8px; border: 2px solid #2B2B2B; margin-right: 6px; background: #FFE27A; }
.evtitle { font-size: 1.5rem; font-weight: 900; margin: 14px 0 4px 0; }
.bg { color: #6B5E4B; font-size: .95rem; margin-bottom: 10px; }
.bubble { position: relative; background: #FFFFFF; border: 3px solid #2B2B2B; padding: 12px 16px; margin: 10px 0 6px 0; font-size: 1.08rem; }
.bubble.prof { background: #E6F2EA; margin-left: 12%; }
.bubble .spk { font-size: .78rem; font-weight: 700; color: #6B5E4B; display: block; margin-bottom: 2px; }
.chip { display: inline-block; font-weight: 700; font-size: .85rem; padding: 3px 9px; margin: 3px 6px 3px 0; border: 2px solid #2B2B2B; background: #FFFDF6; }
.chip.up { color: #1E7B45; } .chip.down { color: #B3261E; }
.analysis { background: #FFF3C9; border: 3px dashed #B8922C; padding: 12px 16px; margin-top: 10px; font-size: .95rem; }
.analysis b { color: #7A5B00; }
.roster-row { display: flex; align-items: center; gap: 10px; margin-bottom: 9px; }
.roster-ava { width: 36px; height: 36px; font-size: 20px; display: flex; align-items: center; justify-content: center; border: 2px solid #2B2B2B; flex-shrink: 0; }
.roster-info { flex: 1; font-size: .85rem; }
.minibar { height: 8px; background: #E5DCC8; border: 1px solid #2B2B2B; margin-top: 3px; }
.minibar div { height: 100%; background: #E0607E; }
.logitem { font-size: .82rem; border-bottom: 1px dotted #B9AD94; padding: 5px 0; }
.stance { display: inline-block; color: #FFF; font-size: .72rem; font-weight: 700; padding: 1px 6px; }
.section-h { font-weight: 900; font-size: 1.05rem; margin: 0 0 10px 0; }
.ending { background: #3B2B5E; color: #FFF8E7; border: 4px solid #22183A; box-shadow: 6px 6px 0 #22183A; padding: 24px 28px; margin-bottom: 20px; }
.ending h1 { color: #FFE27A; font-weight: 900; margin: 0 0 6px 0; }
.titlebadge { display: inline-block; background: #FFE27A; color: #2B2B2B; font-weight: 900; font-size: 1.2rem; padding: 6px 14px; border: 3px solid #22183A; margin-top: 12px; }
.evalcard { display: flex; gap: 12px; align-items: flex-start; margin-bottom: 12px; }
div.stButton > button { border: 3px solid #2B2B2B !important; border-radius: 0 !important; box-shadow: 3px 3px 0 #2B2B2B;
  font-weight: 700; padding: .6rem 1rem; text-align: left; width: 100%; background: #FFFDF6; }
div.stButton > button:hover { background: #FFE27A !important; color: #2B2B2B !important; transform: translate(-1px, -1px); }
div.stButton > button[kind="primary"] { background: #2E7D4F; color: #FFFFFF; text-align: center; }
div.stButton > button[kind="primary"] p { font-weight: 900; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("screen", "home")
ss.setdefault("game", None)
ss.setdefault("pending_choice", None)
ss.setdefault("api_key", os.environ.get("OPENAI_API_KEY", ""))


def esc(text):
    return html.escape(str(text))


# ---------------------------------------------------------------------------
# shared widgets
# ---------------------------------------------------------------------------

def status_bar(state):
    meters = ""
    for key, label, color in STAT_META:
        value = state["stats"][key]
        meters += (f'<div class="meter"><div class="lbl"><span>{label}</span><span>{value}/100</span></div>'
                   f'<div class="bar"><div class="fill" style="width:{value}%;background:{color}"></div></div></div>')
    # while a week's result is on screen, keep showing that week (the engine has already moved on)
    week = state["last_result"]["week"] if state.get("last_result") else state["week"]
    week = min(week, state["total_weeks"])
    st.markdown(f'<div class="statusbar"><div class="weekbadge pixel">WEEK {week} / {state["total_weeks"]}</div>{meters}</div>',
                unsafe_allow_html=True)


def avatar(person, size=96, font=52, mood=None):
    badge = f'<span style="position:absolute;right:-10px;bottom:-10px;font-size:28px">{MOOD_EMOJI.get(mood, "")}</span>' if mood else ""
    return (f'<div class="avatar" style="width:{size}px;height:{size}px;font-size:{font}px;background:{person["color"]}33;'
            f'position:relative">{person["emoji"]}{badge}</div>')


def delta_chips(game, record):
    names = {"favor": "學生好感", "quality": "教學品質", "stress": "教授壓力"}
    chips = ""
    for key, value in record["applied"]["stats"].items():
        if value:
            good = value > 0 if key != "stress" else value < 0
            chips += f'<span class="chip {"up" if good else "down"}">{names[key]} {value:+d}</span>'
    for sid, value in record["applied"]["students"].items():
        chips += f'<span class="chip {"up" if value > 0 else "down"}">{esc(game.students[sid]["name"])} 好感 {value:+d}</span>'
    chips += f'<span class="chip down">本週固定壓力 +{record["weekly_stress"]}</span>'
    return chips


def sidebar_panel(game):
    state = game.state
    done = len(state["history"])
    with st.container(border=False):
        st.markdown('<div class="section-h">📅 學期進度</div>', unsafe_allow_html=True)
        st.progress(done / state["total_weeks"], text=f"已處理 {done} / {state['total_weeks']} 週")

        rows = ""
        for sid, s in game.students.items():
            favor = state["student_favor"][sid]
            rows += (f'<div class="roster-row"><div class="roster-ava" style="background:{s["color"]}33">{s["emoji"]}</div>'
                     f'<div class="roster-info"><b>{esc(s["name"])}</b>　<span style="color:#6B5E4B">{esc(s["type"])}</span>'
                     f'<span style="float:right">{favor}</span><div class="minibar"><div style="width:{favor}%"></div></div></div></div>')
        st.markdown(f'<div class="card"><div class="section-h">🧑‍🎓 學生名單</div>{rows}</div>', unsafe_allow_html=True)

        items = ""
        for h in reversed(state["history"]):
            color = STANCE_COLOR[h["stance"]]
            items += (f'<div class="logitem"><b>W{h["week"]}</b> {CATEGORY_EMOJI[h["category"]]} {esc(h["speaker_name"])}「{esc(h["title"])}」'
                      f' <span class="stance" style="background:{color}">{esc(h["stance_label"])}</span></div>')
        items = items or '<div class="logitem">還沒有事件，學期才剛開始。</div>'
        st.markdown(f'<div class="card"><div class="section-h">📒 事件紀錄</div>'
                    f'<div style="max-height:360px;overflow-y:auto">{items}</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# callbacks
# ---------------------------------------------------------------------------

def start_new_game():
    LLMClient.set_api_key(ss.api_key)
    game = Game()
    game.new_game()
    ss.game, ss.screen, ss.pending_choice = game, "game", None


def open_run(path):
    LLMClient.set_api_key(ss.api_key)
    game = Game()
    game.load(path)
    ss.game = game
    ss.screen = "end" if game.state["ended"] else "game"


def pick_choice(choice_id):
    ss.pending_choice = choice_id


def next_week():
    game = ss.game
    game.state["last_result"] = None
    game.save()
    if game.state["ended"]:
        ss.screen = "end"


def back_home():
    ss.screen, ss.game = "home", None


# ---------------------------------------------------------------------------
# screens
# ---------------------------------------------------------------------------

def home_screen():
    st.markdown('<div class="hero"><div class="pixel" style="font-size:.75rem;color:#BFE3C9;margin-bottom:10px">'
                'PROFESSOR SIMULATOR</div><h1>🎓 教授模擬器：這學期又要活下來了</h1>'
                '<p>求撈、加簽、延期、組員擺爛、系辦催公文……你要撐過 18 週，還要讓學生、課程品質和自己的肝都活下來。</p></div>',
                unsafe_allow_html=True)
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown("""<div class="card"><div class="section-h">📜 遊戲規則</div>
<p>你是一位大學教授。每一週都會有學生、助教或系辦來找你，提出各種要求，你要從 3～4 個回應裡選一個。</p>
<p><b>三個數值（0～100）</b></p>
<ul>
<li><b>學生好感度</b>：學生對你的整體評價，歸零就會被全班聯名申訴。</li>
<li><b>教學品質</b>：課程的公平和水準，歸零會被系主任接管課程。</li>
<li><b>教授壓力</b>：每週都會自然增加，考試週加更多，滿 100 你就會爆肝送醫。</li>
</ul>
<p><b>回應的五種立場</b>：堅持原則、妥協答應、有條件通融、交給制度、打哈哈。數值完全由遊戲規則計算：妥協讓學生開心但傷害公平，堅持原則提升品質但學生會不爽，而且其他重視公平的同學也在看。</p>
<p><b>每位學生都有自己的好感度和記憶</b>，會記得你之前怎麼對他。你的決定也可能引發後續事件。</p>
<p>撐完第 18 週，或觸發特殊結局後，會生成一份學期回顧：你的決策模式、最愛你和最討厭你的學生，還有學生私下幫你取的綽號。</p>
</div>""", unsafe_allow_html=True)
        cards = "".join(
            f'<div class="roster-row"><div class="roster-ava" style="background:{s["color"]}33">{s["emoji"]}</div>'
            f'<div class="roster-info"><b>{esc(s["name"])}</b>　{esc(s["type"])}<br><span style="color:#6B5E4B">{esc(s["background"])}</span></div></div>'
            for s in Game().students.values())
        st.markdown(f'<div class="card"><div class="section-h">🧑‍🎓 這學期的修課學生</div>{cards}</div>', unsafe_allow_html=True)
    with right:
        st.markdown('<div class="section-h">▶ 開始</div>', unsafe_allow_html=True)
        if not os.environ.get("OPENAI_API_KEY"):
            ss.api_key = st.text_input("OpenAI API Key", value=ss.api_key, type="password",
                                       help="只存在這次瀏覽的記憶體裡，不會寫進檔案。也可以先設定環境變數 OPENAI_API_KEY。")
        st.button("🎓 開始新學期", on_click=start_new_game, disabled=not ss.api_key, type="primary")
        if not ss.api_key:
            st.caption("請先輸入 API Key。")

        runs = list_runs(Game().config.output_dir)
        unfinished = [r for r in runs if not r["ended"]]
        finished = [r for r in runs if r["ended"]]
        if unfinished:
            st.markdown('<div class="section-h" style="margin-top:22px">⏸ 未完成的學期</div>', unsafe_allow_html=True)
            r = unfinished[0]
            st.button(f"繼續 {r['run_id']}（第 {r['week']} 週）", on_click=open_run, args=(r["path"],),
                      disabled=not ss.api_key)
        if finished:
            st.markdown('<div class="section-h" style="margin-top:22px">🏁 過去的學期</div>', unsafe_allow_html=True)
            options = {r["run_id"]: r["path"] for r in finished}
            pick = st.selectbox("選一個紀錄", list(options), label_visibility="collapsed")
            st.button("查看學期結算", on_click=open_run, args=(options[pick],))


def game_screen():
    game = ss.game
    state = game.state
    status_bar(state)

    # resolve a clicked choice (LLM Task 2 + Task 3)
    if ss.pending_choice is not None and state["current_event"]:
        with st.spinner("學生正在消化你的回答……"):
            game.choose(ss.pending_choice)
        ss.pending_choice = None
        st.rerun()

    # generate this week's event (LLM Task 1)
    if not state["ended"] and not state["current_event"] and not state["last_result"]:
        with st.spinner(f"第 {state['week']} 週……有人在敲研究室的門"):
            game.next_event()
        st.rerun()

    main, side = st.columns([2.3, 1], gap="large")
    with side:
        sidebar_panel(game)
    with main:
        record = state["last_result"]
        event = state["current_event"]
        if record:
            speaker = game.person(record["speaker_id"])
            title, category, bg, dialogue = record["title"], record["category"], record["background"], record["dialogue"]
            mood = record["mood"]
        elif event:
            speaker = game.person(event["speaker_id"])
            title, category, bg, dialogue = event["event_title"], event["event_type"], event["background"], event["student_dialogue"]
            mood = None
        else:
            st.info("這學期已經結束了。")
            st.button("看學期結算 ▶", on_click=next_week)
            return

        from events import CATEGORY_LABELS
        favor = f'個人好感 {state["student_favor"][speaker["id"]]}' if not speaker.get("is_npc") else "教職員"
        st.markdown(
            f'<div class="card"><div class="who">{avatar(speaker, mood=mood)}<div>'
            f'<div class="name">{esc(speaker["name"])}</div>'
            f'<span class="tag">{esc(speaker["type"])}</span><span class="tag" style="background:#E6F2EA">{favor}</span>'
            f'<div style="color:#6B5E4B;font-size:.9rem;margin-top:6px">{esc(speaker["personality"])}</div></div></div>'
            f'<div class="evtitle">{CATEGORY_EMOJI[category]} {esc(title)}</div>'
            f'<span class="tag" style="background:#F3E9D2">{CATEGORY_LABELS[category]}</span>'
            f'<div class="bg" style="margin-top:8px">{esc(bg)}</div>'
            f'<div class="bubble"><span class="spk">{esc(speaker["name"])}</span>{esc(dialogue)}</div></div>',
            unsafe_allow_html=True)

        if not record:
            st.markdown('<div class="section-h">你要怎麼回？</div>', unsafe_allow_html=True)
            for c in event["choices"]:
                st.button(f"「{c['text']}」", key=f"choice_{state['week']}_{c['id']}", on_click=pick_choice, args=(c["id"],))
            return

        a = record["analysis"]
        followup = (f'<div style="margin-top:6px">⚠️ <b>可能的後續：</b>{esc(record["followup_scheduled"]["hint"])}</div>'
                    if record["followup_scheduled"] else "")
        color = STANCE_COLOR[record["stance"]]
        st.markdown(
            f'<div class="card">'
            f'<div class="bubble prof"><span class="spk">教授（你）<span class="stance" style="background:{color};margin-left:6px">'
            f'{esc(record["stance_label"])}</span></span>{esc(record["choice_text"])}</div>'
            f'<div class="bubble"><span class="spk">{esc(speaker["name"])} {MOOD_EMOJI.get(record["mood"], "")} {esc(record["mood"])}</span>'
            f'{esc(record["reaction"])}</div>'
            f'<div style="margin-top:10px">{delta_chips(game, record)}</div>'
            f'<div class="analysis"><div class="section-h" style="margin-bottom:6px">🔍 決策影響分析</div>'
            f'<b>他的感受：</b>{esc(a["student_feeling"])}<br><b>公平性：</b>{esc(a["fairness"])}<br>'
            f'<b>工作量：</b>{esc(a["workload"])}<br><b>教授內心 OS：</b>{esc(a["inner_voice"])}{followup}</div></div>',
            unsafe_allow_html=True)
        if state["ended"]:
            ending = state["ending"]
            st.warning(f"**{ending['title']}**　{ending['text']}")
            st.button("看學期結算 ▶", on_click=next_week, type="primary")
        else:
            st.button(f"下一週（第 {state['week']} 週）▶", on_click=next_week, type="primary")


def end_screen():
    game = ss.game
    state = game.state
    if not state.get("review"):
        with st.spinner("期末了……學生們正在填教學評量"):
            game.finish()
        st.rerun()
    else:
        game.finish()  # (re)writes review.md / review.json
    review, ending = state["review"], state["ending"]

    st.markdown(
        f'<div class="ending"><div class="pixel" style="font-size:.7rem;color:#C9B8F0;margin-bottom:10px">SEMESTER COMPLETE</div>'
        f'<h1>{esc(ending["title"])}</h1><div>{esc(ending["text"])}</div>'
        f'<div class="titlebadge">🏅 {esc(review["title"])}</div>'
        + (f'<div style="margin-top:10px">學生私下都叫你：<b style="color:#FFE27A">「{esc(review["nickname"])}」</b></div>' if review.get("nickname") else "")
        + '</div>', unsafe_allow_html=True)
    status_bar(state)

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown(f'<div class="card"><div class="section-h">📝 教授評語</div>{esc(review["professor_comment"])}</div>',
                    unsafe_allow_html=True)
        fav, least, big = review["favorite_student"], review["least_favorite_student"], review["biggest_decision"]
        st.markdown(
            f'<div class="card"><div class="section-h">🧭 你的決策模式</div>{esc(review["decision_pattern"])}'
            f'<ul style="margin-top:10px"><li><b>最常用的方式：</b>{esc(review["most_used_style"])}</li>'
            f'<li><b>妥協還是堅持：</b>{esc(review["principle_vs_compromise"])}</li>'
            f'<li><b>最喜歡你的學生：</b>{esc(fav["name"])}，{esc(fav["reason"])}</li>'
            f'<li><b>最不喜歡你的學生：</b>{esc(least["name"])}，{esc(least["reason"])}</li>'
            f'<li><b>影響最大的決定（第 {esc(big.get("week", ""))} 週）：</b>{esc(big.get("reason", ""))}</li></ul></div>',
            unsafe_allow_html=True)
        moments = "".join(f"<li>{esc(m)}</li>" for m in review.get("memorable_moments", []))
        majors = "".join(f'<li>第 {m["week"]} 週「{esc(m["title"])}」— {esc(m["speaker"])}，你選了「{esc(m["choice"])}」</li>'
                         for m in review["stats"]["major_events"])
        st.markdown(f'<div class="card"><div class="section-h">🎞️ 難忘時刻</div><ul>{moments}</ul>'
                    f'<div class="section-h" style="margin-top:12px">💥 本學期重大事件</div><ul>{majors}</ul></div>',
                    unsafe_allow_html=True)
    with right:
        evals = ""
        for e in review.get("student_evaluations", []):
            person = next((s for s in game.students.values() if s["name"] == e["name"]), None)
            if not person:
                continue
            evals += (f'<div class="evalcard">{avatar(person, size=48, font=26)}<div><b>{esc(e["name"])}</b>'
                      f'<span style="color:#6B5E4B;font-size:.8rem">　好感 {state["student_favor"][person["id"]]}</span>'
                      f'<div class="bubble" style="margin:4px 0 0 0;font-size:.95rem">{esc(e["comment"])}</div></div></div>')
        st.markdown(f'<div class="card"><div class="section-h">💬 學生對教授的評價</div>{evals or "（沒有學生留言）"}</div>',
                    unsafe_allow_html=True)
        total = max(1, sum(review["stats"]["counts"].values()))
        bars = "".join(
            f'<div style="font-size:.85rem;margin-bottom:6px">{esc(label)} {n} 次'
            f'<div class="minibar"><div style="width:{n / total * 100:.0f}%;background:#2E7D4F"></div></div></div>'
            for label, n in review["stats"]["counts"].items())
        st.markdown(f'<div class="card"><div class="section-h">📊 處理方式統計</div>{bars}</div>', unsafe_allow_html=True)
        folder = os.path.join(game.config.output_dir, "runs", state["run_id"])
        with open(os.path.join(folder, "review.md"), "r", encoding="utf8") as f:
            st.download_button("下載完整學期紀錄（Markdown）", f.read(), file_name=f"professor_{state['run_id']}.md")
        st.caption(f"紀錄存放在 output/runs/{state['run_id']}/")
    st.button("🏠 回主畫面", on_click=back_home)


if ss.screen == "home" or ss.game is None:
    home_screen()
elif ss.screen == "game":
    game_screen()
else:
    end_screen()
