# =====================================
# UNO Q (Linux MPU) - ask the laptop for the latest event,
# then tell the MCU sketch what to show on the LED matrix.
#   start  -> countdown 3, 2, 1
#   result -> smiling / crying / neutral face
#   idle   -> back to the idle dot
# =====================================

import json
import time
import urllib.request

from arduino.app_utils import *

# The laptop game server (game.py). The first address that works is used.
#   127.0.0.1     -> works when "adb reverse tcp:5000 tcp:5000" is active
#   172.17.0.1    -> Docker host gateway
#   134.208.64.89 -> the laptop's IP on the network (change it if it changes)
CANDIDATE_BASES = [
    "http://127.0.0.1:5000",
    "http://172.17.0.1:5000",
    "http://134.208.64.89:5000",
]

POLL_SECONDS = 0.1

# Sketch function: board_event(kind, value)
KIND_IDLE = 0
KIND_START = 1
KIND_RESULT = 2

# Player's outcome from the laptop -> face code in the sketch
#   0 = draw (neutral), 1 = player wins (smile), 2 = player loses (cry)
RESULT_CODE = {"draw": 0, "win": 1, "lose": 2}

good_base = None
last_id = None
last_warning = 0.0


def fetch(base):
    url = base + "/last_event"
    with urllib.request.urlopen(url, timeout=1) as response:
        return json.load(response)


def get_last_event():
    global good_base

    # try the address that worked last time first
    if good_base is not None:
        try:
            return fetch(good_base)
        except Exception:
            print("Lost connection to", good_base)
            good_base = None

    for base in CANDIDATE_BASES:
        try:
            data = fetch(base)
            good_base = base
            print("Connected to laptop at", base)
            return data
        except Exception:
            continue

    return None


def send_to_board(kind, value=0):
    try:
        Bridge.call("board_event", kind, value)
    except Exception as error:
        print("Bridge call failed:", error)


def loop():
    global last_id, last_warning

    data = get_last_event()

    if data is None:
        now = time.time()
        if now - last_warning > 10:
            print("Cannot reach the laptop (tried:", CANDIDATE_BASES, ")")
            last_warning = now
        time.sleep(1)
        return

    event_id = data.get("id")

    if last_id is None:
        # first contact: remember the current event, do not replay it
        last_id = event_id

    elif event_id != last_id:
        last_id = event_id
        event_type = data.get("type")
        print("New event:", data)

        if event_type == "start":
            send_to_board(KIND_START)

        elif event_type == "result":
            code = RESULT_CODE.get(data.get("outcome"))
            if code is not None:
                send_to_board(KIND_RESULT, code)

        elif event_type == "idle":
            send_to_board(KIND_IDLE)

    time.sleep(POLL_SECONDS)


App.run(user_loop=loop)
