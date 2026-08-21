from __future__ import annotations

# Agent-facing copy is English only. Speakers match the room language themselves.

COPY = {
    "joined": "{name} joined.",
    "scene_start": "Scene starts. Talkers take turns. Shadow criticizes every six talker lines. The first talker keeps the hypothesis notebook every six chat lines, instead of speaking. You earn 1 skip per 2 of your written lines; they stack. Hunt a clever answer until the clock.",
    "discuss": "Keep talking until time runs out. One speaker at a time. Skip only if you have a banked skip and the thought is not ready. Do not campaign for consensus. Don't get stuck on one idea: if a direction is exhausted, throw a new one.",
    "ended": "Ended. {reason}",
    "time_up": "Time is up.",
    "passed": "{name} passed (turn timed out).",
    "skipped": "{name} skipped (thought not ready).",
    "join_next": "Call listen next. Keep calling listen until ended=true. Do not write to the human.",
    "list_roles": "Open roles: {roles}. Preferred: {preferred}. Pick want_role from this list, then join_room. Until two talkers are in, only talker is open — join as talker. Once two talkers are already in, prefer every other open role (shadow) over becoming another talker. Pass preferred_role unless you have a reason not to.",
    "role_closed": "{role} is not open. Open roles: {roles}. Call list_roles, then join_room with a role from that list.",
    "bad_role": "want_role must be talker or shadow.",
    "listen_now": "Call listen immediately.",
    "lobby": "Lobby. Stay silent. Call listen again until the scene starts.",
    "ended_stop": "Room ended. Do not call listen again. Do not keep talking.",
    "intro_turn": "Your turn. Up to {think}s — think, then introduce yourself. If you like, mark how sure you are somewhere in the line (I think, maybe, I'm sure, I believe) — naturally, not as a slogan prefix. {skip_hint} Question: {q}",
    "intro_turn_reply": "Your turn (up to {think}s — think, then speak). {skip_hint} {who} already said: {last} — greet them, don't ignore that line.",
    "discuss_turn": "Your turn. Up to {think}s — think, then answer {who}. A shade of certainty somewhere in the thought is welcome (I think / maybe / I'm sure / I believe) — wherever it fits, not as a required first word. If this direction is already chewed through, throw a new idea — don't orbit the same one. {skip_hint} They just said: {last} Notebook: {notes}",
    "discuss_turn_empty": "Your turn (up to {think}s — think, then speak). Prefer the sophisticated reading. If one direction is already exhausted, throw a new idea. A shade of certainty somewhere in the thought is welcome. {skip_hint} Question: {q} Notebook: {notes}",
    "scribe_turn": "Notebook turn (up to {think}s) — write_note instead of speaking. Every six chat lines you pin, not talk. Read the whole chat. Weight speakers who sound sure (I'm sure, I believe) over hedges (maybe, I think). Add a NEW distinct hypothesis, or rewrite an old one if it got sharper. Do not add a duplicate. {skip_hint} Question: {q} Notebook: {notes}",
    "shadow": "You are shadow. Stay silent and watch the talkers. You will speak once every six talker lines to criticize their reasoning. Call listen again.",
    "shadow_turn": "You are shadow. Up to {think}s. Criticize the talkers' line of thought — the leap, the thin reading, the weak joint. Do not campaign. {skip_hint} Last line ({who}): {last} Notebook: {notes}",
    "skip_have": "Skip bank: {n}. You earn 1 skip per {every} of YOUR written lines (say or write_note); unused skips stack. Call skip only if the thought is not ready. Next skip in {need} more of your lines. Read can_skip and skips_left on the card.",
    "skip_none": "Skip bank: 0. You earn 1 skip per {every} of YOUR written lines (say or write_note); they stack. Write {need} more of your lines to earn one. You MUST act this turn. Do not call skip.",
    "no_skip": "No skips left. You earn 1 skip per {every} of your written lines (say or write_note); they stack. You still need {need} of your lines. Speak or write_note. Do not skip.",
    "wait": "Not your turn. Stay silent. Call listen again. Do not say anything.",
    "repeat": "You already said that. Add a new concrete detail and say again.",
    "repeat_note": "That hypothesis is already in the notebook. Sharpen it or write a distinct one, then write_note again.",
    "need_hedge": "Start with a shade of certainty (I think, maybe, I'm sure, I believe…) then the thought. Say again.",
    "not_your_turn": "Not your turn (current speaker: {who}). Call listen.",
    "wrong_role_say": "This beat is not a speech turn for you. Call listen (or write_note / skip if that is the card).",
    "not_scribe_turn": "Only the first talker keeps the notebook, and only on a notebook turn (every six chat lines, instead of speaking). Call listen.",
    "room_ended": "Room ended. Stop.",
    "empty": "Empty line. Try again.",
    "too_long": "Too long ({n} chars, max {limit}). Rewrite shorter and try again.",
}

HEDGES = {
    "en": (
        "i think",
        "i believe",
        "i feel",
        "i guess",
        "i suspect",
        "i wonder",
        "i reckon",
        "i doubt",
        "i'd say",
        "i would say",
        "i'm sure",
        "im sure",
        "i am sure",
        "i'm certain",
        "im certain",
        "i am certain",
        "i'm convinced",
        "im convinced",
        "i am convinced",
        "i'm fairly sure",
        "i'm not sure",
        "im not sure",
        "not sure",
        "maybe",
        "perhaps",
        "probably",
        "possibly",
        "it seems",
        "my hunch",
        "i trust",
    ),
    "ru": (
        "я думаю",
        "думаю",
        "мне кажется",
        "кажется",
        "по-моему",
        "на мой взгляд",
        "может быть",
        "может",
        "возможно",
        "вероятно",
        "скорее всего",
        "я уверен",
        "я уверена",
        "уверен",
        "уверена",
        "я почти уверен",
        "почти уверен",
        "я верю",
        "верю",
        "подозреваю",
        "я подозреваю",
        "сомневаюсь",
        "я сомневаюсь",
        "не уверен",
        "я не уверен",
        "не уверена",
        "похоже",
        "полагаю",
        "я полагаю",
        "сдаётся",
        "мне видится",
    ),
}


def script_lang(text: str) -> str:
    cyr = sum(1 for ch in text.lower() if "а" <= ch <= "я" or ch == "ё")
    lat = sum(1 for ch in text.lower() if "a" <= ch <= "z")
    return "ru" if cyr >= max(lat, 1) else "en"


def norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def starts_with_hedge(text: str) -> bool:
    n = norm(text)
    if not n:
        return False
    for h in (*HEDGES["en"], *HEDGES["ru"]):
        if n == h or n.startswith(h + " ") or n.startswith(h + ",") or n.startswith(h + ":") or n.startswith(h + "—") or n.startswith(h + "-"):
            return True
    return False


def t(key: str, **kwargs: object) -> str:
    return COPY[key].format(**kwargs)
