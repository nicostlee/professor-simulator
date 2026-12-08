"""Prompt templates for the four LLM tasks. Placeholders use string.Template syntax (${name})."""
from string import Template

STYLE_RULES = """說話風格規則（非常重要）：
- 用台灣大學生和老師平常講話的繁體中文，口語、自然、簡短，每段話 1～3 句。
- 不要書面語、不要公文腔、不要「首先、其次、此外、綜上所述」、不要「深刻理解」「諸多挑戰」這種詞。
- 可以有抱怨、無奈、尷尬、猶豫、小幽默，幽默來自情境，不要硬講冷笑話。
- 每個角色照自己的說話風格講話，不要每個人都同一種語氣。
- 不好的例子：「教授您好，我深刻理解學術評量制度對於維持教育公平性的重要性，但由於我個人近期面臨諸多挑戰……」
- 好的例子：「教授拜託啦，我真的只差一分欸。」「可是你上次也說只差一分。」「這次是真的！」"""

STANCE_GUIDE = """回應立場（stance）只能用這五種英文代號：
- principle：堅持原則、照規定
- compromise：直接答應、妥協
- conditional：有條件通融（答應但要付出代價或附條件）
- delegate：交給制度處理（系辦、助教、正式程序）
- humor：打哈哈、吐槽、轉移話題"""

# ---------------------------------------------------------------------------
# Task 1: event generation
# ---------------------------------------------------------------------------
EVENT_GENERATION = Template("""你是校園模擬遊戲《教授模擬器：這學期又要活下來了》的劇情企劃。玩家扮演大學教授，請生成本週的事件。

現在是第 ${week} 週（共 ${total_weeks} 週）。${week_note}
教授目前狀態：學生整體好感度 ${favor}/100、教學品質 ${quality}/100、教授壓力 ${stress}/100
最近發生的事件：${recent_events}

這週來找教授的人：
${profile}
他對教授的好感度：${person_favor}
${memory}

事件類型：${category_label}（${category}）
事件靈感：「${template_title}」——${template_background}
參考台詞：${template_dialogue}
${followup_note}
要求：
- 依照靈感改寫成這個角色會發生的具體事件，要符合他的個性和目前週數，不要照抄參考台詞。
- 如果他之前找過教授，要自然地提到或呼應之前的事，不要像第一次見面。
- student_dialogue 是他開口跟教授講的話，1～3 句，要有他的說話習慣。
- responses 是教授的 4 種回應，每種都是教授會講出口的一句話（口語、簡短、像平常講話，不要像公告）：
  - principle：拒絕他的要求，照規定來。
  - compromise：直接答應他的要求。
  - conditional：答應，但要他付出代價或附上條件。
  - ${extra_stance}：${extra_desc}
  每一種都要符合它的意思，不能把答應寫在 principle 裡，也不能把拒絕寫在 compromise 裡。

${style_rules}

只輸出 JSON，不要其他文字：
{"event_title": "事件標題（12字內）", "event_type": "${category}", "student_name": "${person_name}", "background": "事件背景，1～2句", "student_dialogue": "他說的話", "responses": {"principle": "...", "compromise": "...", "conditional": "...", "${extra_stance}": "..."}}""")

EXTRA_STANCE_DESC = {
    "delegate": "不自己決定，把事情交給系辦、助教或正式程序處理。",
    "humor": "不正面回答，用吐槽或開玩笑的方式回應。",
}

# ---------------------------------------------------------------------------
# Task 2: student dialogue
# ---------------------------------------------------------------------------
STUDENT_REACTION = Template("""你在幫校園模擬遊戲寫角色台詞。

角色資料：
${profile}
他現在對教授的好感度：${person_favor}（${favor_label}）
${memory}

這週的事件「${event_title}」：${background}
他對教授說：「${student_dialogue}」
教授回答：「${choice_text}」（教授的立場：${stance_label}）

請寫出他聽到教授回答後的反應。
- 1～2 句，完全照他的說話風格，可以有情緒（開心、無奈、尷尬、不爽、傻眼都可以）。
- 要對教授說的話有反應，不要講空泛的客套話。
- 如果之前有互動，可以順便提一下。

${style_rules}

只輸出 JSON，不要其他文字：
{"reaction": "他說的話", "mood": "開心、感動、鬆一口氣、無奈、尷尬、不爽、傻眼 其中一個"}""")

# ---------------------------------------------------------------------------
# Task 3: decision analysis
# ---------------------------------------------------------------------------
DECISION_ANALYSIS = Template("""你是校園模擬遊戲的「決策分析師」，要幫玩家（教授）分析剛剛的決定會帶來什麼影響。

第 ${week} 週，事件「${event_title}」（${category_label}）
來的人：${person_name}（${person_type}）
他說：「${student_dialogue}」
教授回答：「${choice_text}」（${stance_label}）
也就是說：${decision_plain}
他的反應：「${reaction}」
遊戲規則算出來的數值變化：${delta_text}
這學期教授已經妥協過 ${precedents} 次。

請分析這個決定。
- student_feeling：他心裡真正的感受，1 句。
- fairness：對其他同學公不公平、會不會開先例，1 句。提示：拒絕或照規定通常是維持公平；直接答應特例才會讓其他人覺得不公平或開先例；交給制度則是把公平交給程序。
- workload：對教授工作量和壓力的影響，1 句。
- inner_voice：教授的內心 OS，1 句，可以好笑。
- followup：這個決定之後可能引發什麼事。will_happen 是 true 或 false，category 只能是 grade、course、attendance、social、admin、special 其中一個，hint 用 1 句描述後續可能的劇情。

用口語、簡短的繁體中文，不要書面語。

只輸出 JSON，不要其他文字：
{"student_feeling": "...", "fairness": "...", "workload": "...", "inner_voice": "...", "followup": {"will_happen": true, "category": "social", "hint": "..."}}""")

# ---------------------------------------------------------------------------
# Task 4: semester review
# ---------------------------------------------------------------------------
SEMESTER_REVIEW = Template("""你是校園模擬遊戲《教授模擬器：這學期又要活下來了》的學期回顧作者。下面是玩家（教授）這學期的完整紀錄和統計，請根據「真的發生過」的內容寫回顧，不要寫通用的總結，也不要編造紀錄裡沒有的事。

結局：${ending}
最終數值：學生整體好感度 ${favor}/100、教學品質 ${quality}/100、教授壓力 ${stress}/100

處理方式統計：
${stance_stats}

每位學生的最終好感度：
${student_stats}

遊戲判定影響最大的決定：
${biggest}

完整事件紀錄：
${log}

請輸出：
所有欄位都用第二人稱「你」稱呼教授（例如「你第 3 週讓筱晴自己一組」），不要用「我」。
- professor_comment：給教授的整體評語，4～6 句，要提到具體的週數和事件，語氣像很懂這門課的學長姐在幫你做學期回顧，口語、有點幽默。
- decision_pattern：教授整學期的決策模式，2～3 句，要說出趨勢（例如前半學期很硬、後來開始心軟）。
- most_used_style：最常用的處理方式和你的看法，1 句。
- principle_vs_compromise：教授比較常妥協還是堅持原則，舉一個實際例子，1～2 句。
- favorite_student / least_favorite_student：最喜歡和最不喜歡教授的學生（要用上面好感度的名字），reason 要引用實際發生的事。
- biggest_decision：影響最大的決定，week 是週數，reason 說明為什麼影響大。
- memorable_moments：2～3 個最有趣、具體、真的發生過的片段，每個 1 句。
- student_evaluations：每位出現過的學生在期末教學評量裡給教授的留言，1～2 句，用他自己的說話風格，要評價「教授這個人」，並提到他跟教授之間實際發生的事（例如「教授人很好，第16週真的有撈我，拜託下學期也開課啦」），不要只是重複他當初的要求。好感度高的會稱讚，好感度低的會抱怨。
- nickname：學生私底下給教授取的綽號，要跟這學期發生的事有關。

${style_rules}

只輸出 JSON，不要其他文字：
{"professor_comment": "...", "decision_pattern": "...", "most_used_style": "...", "principle_vs_compromise": "...", "favorite_student": {"name": "...", "reason": "..."}, "least_favorite_student": {"name": "...", "reason": "..."}, "biggest_decision": {"week": 1, "reason": "..."}, "memorable_moments": ["..."], "student_evaluations": [{"name": "...", "comment": "..."}], "nickname": "..."}""")
