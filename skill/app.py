"""StoryVault Alexa skill server: streams story MP3s via AudioPlayer."""
import json
import os
import random
import threading
from pathlib import Path
from urllib.parse import quote

from ask_sdk_core.dispatch_components import (
    AbstractExceptionHandler, AbstractRequestHandler)
from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.utils import is_intent_name, is_request_type
from ask_sdk_model.interfaces.audioplayer import (
    AudioItem, PlayBehavior, PlayDirective, StopDirective, Stream)
from flask import Flask, abort, send_from_directory
from flask_ask_sdk.skill_adapter import SkillAdapter

STORIES_DIR = Path(os.environ.get("STORIES_DIR", "/stories"))
STATE_FILE = Path(os.environ.get("STATE_FILE", "/data/played.json"))
BASE_URL = os.environ["BASE_URL"].rstrip("/")      # e.g. https://nas.tailnet.ts.net
SKILL_ID = os.environ["ALEXA_SKILL_ID"]

_lock = threading.Lock()


# ---------- library + "no repeats" state ----------

def library():
    """{category: [story ids 'category/name']} scanned from STORIES_DIR."""
    lib = {}
    for mp3 in sorted(STORIES_DIR.glob("*/*.mp3")):
        lib.setdefault(mp3.parent.name, []).append(f"{mp3.parent.name}/{mp3.stem}")
    return lib


def pick(user_id, category=None):
    lib = library()
    pool = lib.get(category, []) if category else [s for v in lib.values() for s in v]
    if not pool:
        return None
    with _lock:
        try:
            state = json.loads(STATE_FILE.read_text())
        except (OSError, ValueError):
            state = {}
        played = set(state.get(user_id, []))
        fresh = [s for s in pool if s not in played]
        if not fresh:                       # heard everything in this pool: start over
            played -= set(pool)
            fresh = pool
        choice = random.choice(fresh)
        played.add(choice)
        state[user_id] = sorted(played)
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(json.dumps(state))
    return choice


# ---------- response helpers ----------

def play(handler_input, story_id, speech=None, offset=0):
    cat, name = story_id.split("/", 1)
    url = f"{BASE_URL}/audio/{quote(cat)}/{quote(name)}.mp3"
    rb = handler_input.response_builder
    if speech:
        rb.speak(speech)
    rb.add_directive(PlayDirective(
        play_behavior=PlayBehavior.REPLACE_ALL,
        audio_item=AudioItem(stream=Stream(
            token=story_id, url=url, offset_in_milliseconds=offset))))
    return rb.set_should_end_session(True).response


def user_id(hi):
    return hi.request_envelope.context.system.user.user_id


def current_token(hi):
    ap = hi.request_envelope.context.audio_player
    return ap.token if ap and ap.token else None


def play_random(hi, category=None, speech="Here's a story."):
    story = pick(user_id(hi), category)
    if not story:
        msg = "I don't have any stories yet." if not category else \
            f"I don't have any {category} stories yet."
        return hi.response_builder.speak(msg).set_should_end_session(True).response
    return play(hi, story, speech)


def stop(hi):
    return hi.response_builder.add_directive(StopDirective()).set_should_end_session(True).response


# ---------- handlers ----------

class Launch(AbstractRequestHandler):
    def can_handle(self, handler_input):
        hi = handler_input
        return (is_request_type("LaunchRequest")(hi)
                or is_intent_name("PlayRandomIntent")(hi)
                or is_intent_name("SurpriseIntent")(hi))

    def handle(self, handler_input):
        hi = handler_input
        return play_random(hi)


class PlayCategory(AbstractRequestHandler):
    def can_handle(self, handler_input):
        hi = handler_input
        return is_intent_name("PlayCategoryIntent")(hi)

    def handle(self, handler_input):
        hi = handler_input
        slot = (hi.request_envelope.request.intent.slots or {}).get("category")
        category = None
        try:
            category = slot.resolutions.resolutions_per_authority[0].values[0].value.id
        except (AttributeError, IndexError, TypeError):
            pass
        if not category:
            return hi.response_builder.speak(
                "I don't know that one yet.").set_should_end_session(True).response
        return play_random(hi, category, f"Here's a {category} story.")


class Next(AbstractRequestHandler):
    def can_handle(self, handler_input):
        hi = handler_input
        return (is_intent_name("AMAZON.NextIntent")(hi)
                or is_request_type("PlaybackController.NextCommandIssued")(hi))

    def handle(self, handler_input):
        hi = handler_input
        token = current_token(hi)
        category = token.split("/")[0] if token else None
        return play_random(hi, category, None)


class Resume(AbstractRequestHandler):
    def can_handle(self, handler_input):
        hi = handler_input
        return (is_intent_name("AMAZON.ResumeIntent")(hi)
                or is_request_type("PlaybackController.PlayCommandIssued")(hi))

    def handle(self, handler_input):
        hi = handler_input
        token = current_token(hi)
        if token and "/" in token and token in library().get(token.split("/")[0], []):
            offset = hi.request_envelope.context.audio_player.offset_in_milliseconds or 0
            return play(hi, token, offset=offset)
        return play_random(hi)


class Pause(AbstractRequestHandler):
    def can_handle(self, handler_input):
        hi = handler_input
        return (is_intent_name("AMAZON.PauseIntent")(hi)
                or is_intent_name("AMAZON.StopIntent")(hi)
                or is_intent_name("AMAZON.CancelIntent")(hi)
                or is_request_type("PlaybackController.PauseCommandIssued")(hi))

    def handle(self, handler_input):
        hi = handler_input
        return stop(hi)


class Help(AbstractRequestHandler):
    def can_handle(self, handler_input):
        hi = handler_input
        return is_intent_name("AMAZON.HelpIntent")(hi)

    def handle(self, handler_input):
        hi = handler_input
        cats = ", ".join(library()) or "none yet"
        return hi.response_builder.speak(
            f"Say play a story, or ask for a story by name, like Ganesha stories. "
            f"I have: {cats}.").ask("What would you like to hear?").response


class Quiet(AbstractRequestHandler):
    """AudioPlayer.* events, SessionEnded, unsupported controller commands: empty response."""
    def can_handle(self, handler_input):
        hi = handler_input
        t = hi.request_envelope.request.object_type
        return (t.startswith("AudioPlayer.") or t == "SessionEndedRequest"
                or t.startswith("PlaybackController.")
                or is_intent_name("AMAZON.FallbackIntent")(hi)
                or is_intent_name("AMAZON.NavigateHomeIntent")(hi))

    def handle(self, handler_input):
        hi = handler_input
        t = hi.request_envelope.request.object_type
        if t == "AudioPlayer.PlaybackFailed":
            print("PlaybackFailed:", hi.request_envelope.request.error)
        return hi.response_builder.response


class Errors(AbstractExceptionHandler):
    def can_handle(self, handler_input, exception):
        return True

    def handle(self, handler_input, exception):
        print("ERROR:", repr(exception))
        return handler_input.response_builder.speak("Sorry, something went wrong.").response


sb = SkillBuilder()
for h in (Launch(), PlayCategory(), Next(), Resume(), Pause(), Help(), Quiet()):
    sb.add_request_handler(h)
sb.add_exception_handler(Errors())
skill = sb.create()

app = Flask(__name__)
SkillAdapter(skill=skill, skill_id=SKILL_ID, app=app).register(app=app, route="/alexa")


@app.route("/audio/<category>/<name>.mp3")
def audio(category, name):
    # send_from_directory rejects path traversal and supports Range requests (needed for seeking/resume).
    return send_from_directory(STORIES_DIR, f"{category}/{name}.mp3",
                               mimetype="audio/mpeg", conditional=True)
