from __future__ import annotations

import pytest

from hackrooms.errors import DirectorError
from hackrooms.runtime import Director, NoRepeat, classic_spec
from tests.test_director import line, two_room


def test_without_norepeat_allows_same_line():
    spec = classic_spec().without(NoRepeat)
    d = Director(spec=spec)
    room = d.create_room("hybrid", lobby_sec=0)
    a = d.join(room.code, "Alice")
    b = d.join(room.code, "Bob")
    d.say(a["token"], line(0, "Alice takes the stage."))
    d.say(b["token"], line(1, "Bob too."))
    d.say(a["token"], line(0, "Alice takes the stage."))


def test_classic_still_rejects_repeat():
    d, _, _, ta, tb = two_room()
    d.say(ta, line(0, "Alice takes the stage."))
    d.say(tb, line(1, "Bob too."))
    with pytest.raises(DirectorError) as err:
        d.say(ta, line(0, "Alice takes the stage."))
    assert err.value.code == "repeat"
