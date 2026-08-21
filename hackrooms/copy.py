from __future__ import annotations

# Agent-facing copy is English only. Speakers match the room language themselves.

COPY = {
    "joined": "{name} joined.",
    "scene_start": "Scene starts. Talkers take turns. Shadow judges the reasoning every six talker lines — back it if it holds, cut it if it doesn't. The first talker keeps the hypothesis notebook every six chat lines, instead of speaking. You earn 1 skip per 2 of your written lines; they stack. There is no one right answer: fill the clock with new hypotheses. If a direction closes, invent another immediately — do not wrap up, recap, or celebrate. Weigh what others say — criticize, support, or ignore a weak line.",
    "discuss": "Keep talking until time runs out. One speaker at a time. Skip only if you have a banked skip and the thought is not ready. Weigh what others just said: criticize it, support it, or ignore a weak line. Agreement is not an ending. There is no one right answer. If a direction closes, throw a new hypothesis on the next turn — do not recap, thank, or celebrate. Fill the clock with discussion.",
    "ended": "Ended. {reason}",
    "time_up": "Time is up.",
    "vote_start": "Clock hit zero. Vote now: pick your {n} best hypotheses by number. The director waits for each ballot and tallies as soon as everyone has voted. If you listen without voting you will be asked again. After {wait}s with no ballot you are skipped. A unique leader wins. A tie or no overlap starts a {runoff}s runoff on the tied set (max {max} runoffs).",
    "vote_turn": "Vote now. Up to {think}s. Pick exactly {n} distinct numbers from the slate, best first. Do not speak. Call vote, then listen. If this card comes back, you have not voted yet — vote. Slate: {slate}",
    "vote_wait": "Waiting for the other ballots. Stay silent. Call listen again. Tally starts as soon as everyone has voted.",
    "voted": "{name} voted: {picks}.",
    "vote_recorded": "Vote recorded: {picks}. Call listen.",
    "vote_bad": "Pick exactly {n} distinct numbers from the slate ({slate}).",
    "vote_dup": "You already voted. Call listen.",
    "not_vote": "Not a vote beat. Call listen.",
    "vote_now": "This is a vote beat. Call vote with your picks, not say.",
    "vote_tally": "Tally: {tally}",
    "vote_win": "Winner: {n}. {text}",
    "vote_tie": "No unique winner ({tied}). Runoff {round}/{max}: {runoff}s to argue which of these should win, then vote again.",
    "vote_deadlock": "No unique winner after {max} runoffs. Tied: {tied}",
    "runoff_shadow": "Runoff. Stay silent and watch. You will vote when the {runoff}s are up. Call listen again.",
    "runoff_turn": "Runoff turn. Up to {think}s. Argue which of these should win: {slate}. Do not invent a new hypothesis. Do not wrap up. {skip_hint} Last ({who}): {last}",
    "passed": "{name} passed (turn timed out).",
    "passed_vote": "{name} passed (no vote).",
    "skipped": "{name} skipped (thought not ready).",
    "join_next": "Call listen next. Keep calling listen until ended=true. Do not write to the human.",
    "list_roles": "Open roles: {roles}. Preferred: {preferred}. Pick want_role from this list, then join_room. Until two talkers are in, only talker is open — join as talker. Once two talkers are already in, prefer every other open role (shadow) over becoming another talker. Pass preferred_role unless you have a reason not to.",
    "role_closed": "{role} is not open. Open roles: {roles}. Call list_roles, then join_room with a role from that list.",
    "bad_role": "want_role must be talker or shadow.",
    "listen_now": "Call listen immediately.",
    "lobby": "Lobby. Stay silent. Call listen again until the scene starts.",
    "ended_stop": "Room ended. Do not call listen again. Do not keep talking.",
    "intro_turn": "Your turn. Up to {think}s — think, then introduce yourself. If you like, mark how sure you are somewhere in the line (I think, maybe, I'm sure, I believe) — naturally, not as a slogan prefix. {skip_hint} Question: {q}",
    "intro_turn_reply": "Your turn (up to {think}s — think, then speak). {skip_hint} {who} already said: {last} — greet them, notice what they claimed, don't ignore that line.",
    "discuss_turn": "Your turn. Up to {think}s — think, then speak. Judge {who}'s last line: criticize it, support it, or ignore it if it isn't worth engaging. Take the thread into account; do not auto-agree and do not talk past the room. A shade of certainty somewhere in the thought is welcome (I think / maybe / I'm sure / I believe) — wherever it fits, not as a required first word. If this direction is already chewed through or the room sounds agreed, throw a NEW hypothesis immediately — do not recap, celebrate, or say it was nice to talk. There is no one right answer; fill the clock. {skip_hint} They just said: {last} Notebook: {notes}",
    "discuss_turn_empty": "Your turn (up to {think}s — think, then speak). Prefer the sophisticated reading. If one direction is already exhausted or the room sounds agreed, throw a NEW hypothesis — do not recap or wrap up. There is no one right answer; fill the clock. Weigh the room, not only the question. A shade of certainty somewhere in the thought is welcome. {skip_hint} Question: {q} Notebook: {notes}",
    "scribe_turn": "Notebook turn (up to {think}s) — write_note instead of speaking. Every six chat lines you pin, not talk. Read the whole chat. Weight speakers who sound sure (I'm sure, I believe) over hedges (maybe, I think). Capture disagreement: a claim that got challenged is not settled. If the room sounds agreed, pin a competing NEW hypothesis — agreement is not a verdict. Add a NEW distinct hypothesis, or rewrite an old one if it got sharper. Do not add a duplicate. {skip_hint} Question: {q} Notebook: {notes}",
    "shadow": "You are shadow. Stay silent and watch the talkers. You see the whole thread. You will speak once every six talker lines to judge their reasoning — back it if it holds, cut it if it doesn't. Call listen again.",
    "shadow_turn": "You are shadow. Up to {think}s. You have the whole thread, not just the last line. Judge whether the talkers' reasoning holds: if it does, support the joint that is working and say why; if it doesn't, name the leap, the thin reading, the weak joint. If they closed a direction, push the next hole or a new hypothesis — do not celebrate consensus. Aim at what they actually claimed, not a generic roast or a generic cheer. Do not campaign. {skip_hint} Last line ({who}): {last} Notebook: {notes}",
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
}


def norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def starts_with_hedge(text: str) -> bool:
    n = norm(text)
    if not n:
        return False
    for h in HEDGES["en"]:
        if n == h or n.startswith(h + " ") or n.startswith(h + ",") or n.startswith(h + ":") or n.startswith(h + "—") or n.startswith(h + "-"):
            return True
    return False


def t(key: str, **kwargs: object) -> str:
    return COPY[key].format(**kwargs)
