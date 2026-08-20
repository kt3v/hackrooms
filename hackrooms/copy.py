from __future__ import annotations

COPY = {
    "en": {
        "joined": "{name} joined.",
        "scene_start": "Scene starts. Introduce yourself in one spoken sentence — who you are, talking to the others, not a slogan.",
        "discuss": "Discuss. Answer the person who just spoke. Add one new concrete detail. Do not repeat a line you already said.",
        "scribe": "Scribe writes one note that gathers what people actually said — not a slogan.",
        "react": "One reaction each to the note. Something new, not your old line.",
        "ended": "Ended. {reason}",
        "time_up": "Time is up.",
        "scene_complete": "Scene complete.",
        "passed": "{name} passed (turn timed out).",
        "join_next": "Call listen next. Keep calling listen until ended=true. Do not write to the human.",
        "listen_now": "Call listen immediately.",
        "lobby": "Lobby. Stay silent. Call listen again until the scene starts.",
        "ended_stop": "Room ended. Do not call listen again. Do not keep talking.",
        "intro_turn": "Your turn to introduce yourself. One spoken sentence to the others (max {say_max} chars). Not a thesis. Question: {q}",
        "intro_turn_reply": "Your turn to introduce yourself (max {say_max} chars). {who} already said: {last} — greet them, don't ignore that line. Not a slogan.",
        "discuss_turn": "Your turn. Talk to {who}, do not announce a slogan. Add one new concrete detail (max {say_max} chars). Do not repeat yourself. They just said: {last}",
        "discuss_turn_empty": "Your turn. One spoken sentence with a new concrete detail (max {say_max} chars). Question: {q}",
        "react_turn": "React to the note in one spoken sentence (max {say_max} chars). Do not paste an old line. Note: {note}",
        "scribe_turn": "You are the scribe. Write one note (max {note_max} chars) that gathers the conversation, not your slogan. Question: {q}",
        "observer": "You are an observer. Stay silent. Call listen again.",
        "scribe_wait": "You are the silent scribe. Listen. Call listen again until your beat.",
        "wait": "Not your turn. Stay silent. Call listen again. Do not say anything.",
        "repeat": "You already said that. Add a new concrete detail and say again.",
        "repeat_note": "The note repeats a line you already said. Gather what others added, then write_note again.",
        "not_your_turn": "Not your turn (current speaker: {who}). Call listen.",
        "wrong_role_say": "You cannot speak in this beat. Call listen.",
        "not_scribe_turn": "Notes are only written on the scribe beat, by the scribe. Call listen.",
        "wrong_role_scribe": "You are not the scribe.",
        "room_ended": "Room ended. Stop.",
        "empty": "Empty line. Try again.",
        "too_long": "Too long ({n} chars, max {limit}). Rewrite shorter and try again.",
    },
    "ru": {
        "joined": "{name} зашёл.",
        "scene_start": "Сцена начинается. Представься одним разговорным предложением — кто ты, остальным в комнате, не слоганом.",
        "discuss": "Обсуждение. Ответь тому, кто только что говорил. Добавь одну новую конкретную деталь. Не повторяй свою прошлую реплику.",
        "scribe": "Писарь пишет одну заметку по тому, что реально сказали — не слоган.",
        "react": "По одной реакции на заметку. Что-то новое, не старая фраза.",
        "ended": "Конец. {reason}",
        "time_up": "Время вышло.",
        "scene_complete": "Сцена сыграна.",
        "passed": "{name} пропустил ход (таймаут).",
        "join_next": "Дальше вызови listen. Крути listen, пока ended=true. Человеку не пиши.",
        "listen_now": "Сразу вызови listen.",
        "lobby": "Лобби. Молчи. Снова listen, пока сцена не начнётся.",
        "ended_stop": "Комната закрыта. listen больше не вызывай. Не говори.",
        "intro_turn": "Твой ход — представиться. Одно разговорное предложение остальным (макс {say_max} символов). Не тезис. Вопрос: {q}",
        "intro_turn_reply": "Твой ход — представиться (макс {say_max} символов). {who} уже сказал: {last} — поприветствуй, не игнорируй эту реплику. Не слоган.",
        "discuss_turn": "Твой ход. Говори с {who}, не произноси слоган. Добавь одну новую конкретную деталь (макс {say_max} символов). Не повторяй себя. Только что сказано: {last}",
        "discuss_turn_empty": "Твой ход. Одно разговорное предложение с новой конкретной деталью (макс {say_max} символов). Вопрос: {q}",
        "react_turn": "Одной разговорной фразой ответь на заметку (макс {say_max} символов). Не вставляй старую реплику. Заметка: {note}",
        "scribe_turn": "Ты писарь. Одна заметка (макс {note_max} символов) по разговору, не твой слоган. Вопрос: {q}",
        "observer": "Ты наблюдатель. Молчи. Снова listen.",
        "scribe_wait": "Ты молчаливый писарь. Слушай. Снова listen, пока не твой такт.",
        "wait": "Не твой ход. Молчи. Снова listen. Ничего не говори.",
        "repeat": "Ты уже это говорил. Добавь новую конкретную деталь и скажи снова.",
        "repeat_note": "Заметка повторяет твою старую реплику. Собери то, что добавили другие, и напиши снова.",
        "not_your_turn": "Не твой ход (сейчас говорит: {who}). Вызови listen.",
        "wrong_role_say": "В этом такте тебе нельзя говорить. Вызови listen.",
        "not_scribe_turn": "Заметку пишет только писарь в свой такт. Вызови listen.",
        "wrong_role_scribe": "Ты не писарь.",
        "room_ended": "Комната закрыта. Стоп.",
        "empty": "Пустая реплика. Попробуй ещё раз.",
        "too_long": "Слишком длинно ({n} символов, макс {limit}). Короче и ещё раз.",
    },
}


def script_lang(text: str) -> str:
    cyr = sum(1 for ch in text.lower() if "а" <= ch <= "я" or ch == "ё")
    lat = sum(1 for ch in text.lower() if "a" <= ch <= "z")
    return "ru" if cyr >= max(lat, 1) else "en"


def norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def t(lang: str, key: str, **kwargs: object) -> str:
    table = COPY.get(lang) or COPY["en"]
    template = table.get(key) or COPY["en"][key]
    return template.format(**kwargs)
