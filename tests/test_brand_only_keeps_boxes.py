"""Found in our own test walk: with only the brands typed, "Type the brand and the model of both boxes." showed on a screen
with no boxes. The message now stands under the four boxes, which keep what was typed; an empty box is caught
before anything is sent."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "app" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
SAY = "Type the brand and the model of both boxes."


def test_the_form_has_its_own_message_line():
    form = HTML[HTML.index('<form class="ask"'):HTML.index("</form>")]
    assert '<p class="ask-error" id="askerr" role="alert" hidden></p>' in form


def test_an_empty_box_is_caught_before_sending():
    body = JS[JS.index('$("ask").onsubmit'):JS.index("async function openExample")]
    assert "askError(" in body and body.index("askError(") < body.index("send(null)")


def test_the_servers_refusal_goes_back_to_the_boxes():
    assert 'if (res.state === "bad_ask") return askError(' in JS
    fn = JS[JS.index("function askError("):]
    fn = fn[:fn.index("\n  }\n")]
    assert "showFirst(" in fn and SAY in JS and '$("askerr")' in fn
