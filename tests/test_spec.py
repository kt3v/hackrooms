from __future__ import annotations

import pytest

from hackrooms.errors import DirectorError
from hackrooms.runtime import Director, NoRepeat, classic_spec
from tests.test_director import two_room


def test_without_norepeat_allows_same_line():
    spec = classic_spec().without(NoRepeat)
    d = Director(spec=spec)
    room = d.create_room("гибрид", lobby_sec=0)
    a = d.join(room.code, "Alice")
    b = d.join(room.code, "Bob")
    d.say(a["token"], "Алиса на сцене.")
    d.say(b["token"], "Боб тоже.")
    d.say(a["token"], "Алиса на сцене.")


def test_classic_still_rejects_repeat():
    d, _, _, ta, tb = two_room()
    d.say(ta, "Алиса на сцене.")
    d.say(tb, "Боб тоже.")
    with pytest.raises(DirectorError) as err:
        d.say(ta, "Алиса на сцене.")
    assert err.value.code == "repeat"
