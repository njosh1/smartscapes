import json
import os
import re
import uuid
from typing import Dict

from flask import Flask, jsonify, redirect, render_template, request, url_for

app = Flask(__name__)

app.config["JSON_SORT_KEYS"] = False

GAME_SESSIONS: Dict[str, Dict[str, Dict[str, str]]] = {}

FALLBACK_QUESTIONS = {
    "csci1301_lock1": [
        {
            "question": "In Python, what symbol starts a single-line comment?",
            "answer": "#",
            "hint": "It is the hash sign.",
        },
        {
            "question": "What built-in Python function displays text to the console?",
            "answer": "print",
            "hint": "You use it to output messages.",
        },
    ],
    "csci1301_lock2": [
        {
            "question": "What keyword begins a conditional branch in Python?",
            "answer": "if",
            "hint": "It checks whether a condition is True.",
        },
        {
            "question": "Which keyword handles the alternate branch of an if statement?",
            "answer": "else",
            "hint": "It runs when the condition is False.",
        },
    ],
    "csci1301_lock3": [
        {
            "question": "What keyword defines a function in Python?",
            "answer": "def",
            "hint": "It appears before the function name.",
        },
        {
            "question": "Which statement sends a value back from a function?",
            "answer": "return",
            "hint": "It exits the function with a result.",
        },
    ],
    "csci1301_lock4": [
        {
            "question": "What method adds one item to the end of a list in Python?",
            "answer": "append",
            "hint": "It is a list method used with dot notation.",
        },
        {
            "question": "What does len([10, 20, 30]) evaluate to?",
            "answer": "3",
            "hint": "Count how many elements are in the list.",
        },
    ],
    "default": [
        {
            "question": "What Python function converts input text to an integer?",
            "answer": "int",
            "hint": "It casts to a whole-number type.",
        },
        {
            "question": "What loop repeats while a condition stays True?",
            "answer": "while",
            "hint": "It checks the condition before each iteration.",
        },
    ],
}

CSCI1301_ROOMS = {
    1: {
        "title": "Room 1: Foundations Terminal",
        "scene": "csci1301_lock1",
        "topic": "comments, variables, input/output",
        "story": "You enter the fourth-floor lobby. A frozen terminal says: 'Prove Python basics to restore the hallway lights.'",
        "image": "3.png",
        "base_hint": "Look for the most basic Python keyword or symbol used in starter code.",
    },
    2: {
        "title": "Room 2: Control Flow Corridor",
        "scene": "csci1301_lock2",
        "topic": "if/elif/else and loops",
        "story": "The corridor AI opens a branching gate. You must choose the correct control-flow idea to continue.",
        "image": "4.png",
        "base_hint": "Think about how Python decides between two paths.",
    },
    3: {
        "title": "Room 3: Function Vault",
        "scene": "csci1301_lock3",
        "topic": "def, parameters, return values",
        "story": "You reach a vault marked 'modularity'. The lock expects function-level reasoning.",
        "image": "8.png",
        "base_hint": "Focus on function structure: define it, then return useful output.",
    },
    4: {
        "title": "Room 4: Data Exit Chamber",
        "scene": "csci1301_lock4",
        "topic": "lists, indexing, len, append",
        "story": "Final chamber. The exit door only unlocks if you manipulate list data correctly.",
        "image": "14.png",
        "base_hint": "Use list fundamentals only: count elements or add an item.",
    },
}


def _normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _simplify_text(value: str) -> str:
    return re.sub(r"\s+", "", value.strip().lower())


def _answers_match(expected: str, received: str) -> bool:
    expected_norm = _normalize_text(expected)
    received_norm = _normalize_text(received)

    if expected_norm and received_norm:
        return expected_norm == received_norm

    # Handles symbol answers like "#", which normalize to empty strings.
    return _simplify_text(expected) == _simplify_text(received) and bool(_simplify_text(received))


def _pick_fallback_question(scene: str) -> Dict[str, str]:
    scene_key = scene
    if scene_key not in FALLBACK_QUESTIONS:
        scene_key = "default"

    candidates = FALLBACK_QUESTIONS[scene_key]
    return candidates[uuid.uuid4().int % len(candidates)]


def _build_ai_prompt(scene: str, player_context: str) -> str:
    return (
        "You are designing one short, solvable CSCI 1301 review puzzle for an escape room at UGA. "
        "Return JSON only with keys: question, answer, hint. "
        "Constraints: question must be under 30 words, answer under 20 characters, "
        "hint under 20 words. Use only basic Python topics: print, variables, if/else, loops, functions, and lists. "
        "Question difficulty must be very easy, single-step, and suitable for beginners in week 1-4. "
        "Keep content beginner-friendly and strictly Python/programming-fundamentals focused. "
        f"Scene name: {scene}. "
        f"Player context: {player_context or 'none provided'}."
    )


def _generate_ai_question(scene: str, player_context: str) -> Dict[str, str]:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return _pick_fallback_question(scene)

    try:
        from openai import OpenAI
    except ImportError:
        return _pick_fallback_question(scene)

    try:
        client = OpenAI(api_key=api_key)
        response = client.responses.create(
            model=os.getenv("SMARTSCAPES_MODEL", "gpt-4.1-mini"),
            input=[
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": _build_ai_prompt(scene, player_context)}],
                }
            ],
            temperature=0.2,
        )
        raw_text = response.output_text.strip()
        json_match = re.search(r"\{.*\}", raw_text, flags=re.DOTALL)
        if not json_match:
            return _pick_fallback_question(scene)
        parsed = json.loads(json_match.group(0))
        question = str(parsed.get("question", "")).strip()
        answer = str(parsed.get("answer", "")).strip()
        hint = str(parsed.get("hint", "")).strip()
        if not question or not answer:
            return _pick_fallback_question(scene)
        return {"question": question, "answer": answer, "hint": hint or "Try one smaller step."}
    except Exception:
        return _pick_fallback_question(scene)


def _get_or_create_session(session_id: str) -> Dict[str, Dict[str, str]]:
    if session_id not in GAME_SESSIONS:
        GAME_SESSIONS[session_id] = {}
    return GAME_SESSIONS[session_id]


@app.post("/api/question")
def api_question():
    payload = request.get_json(silent=True) or {}
    scene = str(payload.get("scene", "unknown")).strip().lower() or "unknown"
    player_context = str(payload.get("context", "")).strip()
    session_id = str(payload.get("session_id", "")).strip() or str(uuid.uuid4())

    session_state = _get_or_create_session(session_id)
    existing = session_state.get(scene)
    if existing:
        return jsonify(
            {
                "session_id": session_id,
                "scene": scene,
                "question": existing["question"],
                "hint": existing.get("hint", ""),
                "status": "existing",
            }
        )

    generated = _generate_ai_question(scene, player_context)
    session_state[scene] = generated
    return jsonify(
        {
            "session_id": session_id,
            "scene": scene,
            "question": generated["question"],
            "hint": generated.get("hint", ""),
            "status": "new",
        }
    )


@app.post("/api/question/check")
def api_question_check():
    payload = request.get_json(silent=True) or {}
    session_id = str(payload.get("session_id", "")).strip()
    scene = str(payload.get("scene", "unknown")).strip().lower() or "unknown"
    user_answer = str(payload.get("answer", "")).strip()

    if not session_id or session_id not in GAME_SESSIONS:
        return jsonify({"ok": False, "message": "Start a question first."}), 400

    state = GAME_SESSIONS[session_id].get(scene)
    if not state:
        return jsonify({"ok": False, "message": "No active question for this room."}), 404

    is_correct = _answers_match(state["answer"], user_answer)

    if is_correct:
        GAME_SESSIONS[session_id].pop(scene, None)

    return jsonify(
        {
            "ok": is_correct,
            "message": "Correct. System unlock increased." if is_correct else "Not quite. Try again or request a hint.",
            "hint": "" if is_correct else state.get("hint", ""),
        }
    )


@app.post("/api/question/reveal")
def api_question_reveal():
    payload = request.get_json(silent=True) or {}
    session_id = str(payload.get("session_id", "")).strip()
    scene = str(payload.get("scene", "unknown")).strip().lower() or "unknown"

    if not session_id or session_id not in GAME_SESSIONS:
        return jsonify({"ok": False, "message": "Start a question first."}), 400

    state = GAME_SESSIONS[session_id].get(scene)
    if not state:
        return jsonify({"ok": False, "message": "No active question for this room."}), 404

    return jsonify({"ok": True, "answer": state["answer"]})


@app.get("/api/health")
def api_health():
    return jsonify(
        {
            "ok": True,
            "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
            "active_sessions": len(GAME_SESSIONS),
        }
    )

@app.route('/')
def home():
    # This should be the page for the consent form to
    # begin the app
    return render_template('index.html')

@app.route('/csci1301_escape')
def csci1301_escape():
    run_token = uuid.uuid4().hex
    return redirect(url_for("csci1301_room", room_id=1, run=run_token))

@app.route('/csci1301_escape/room/<int:room_id>')
def csci1301_room(room_id: int):
    if room_id not in CSCI1301_ROOMS:
        return redirect(url_for("csci1301_room", room_id=1))

    room = CSCI1301_ROOMS[room_id]
    run_token = request.args.get("run", "").strip() if room_id == 1 else ""
    return render_template(
        "csci1301-room.html",
        room_id=room_id,
        total_rooms=len(CSCI1301_ROOMS),
        room_title=room["title"],
        room_story=room["story"],
        room_scene=room["scene"],
        room_topic=room["topic"],
        room_image=room["image"],
        room_base_hint=room["base_hint"],
        run_token=run_token,
        prev_room_url=url_for("csci1301_room", room_id=room_id - 1) if room_id > 1 else None,
        next_room_url=url_for("csci1301_room", room_id=room_id + 1) if room_id < len(CSCI1301_ROOMS) else None,
    )

@app.route('/one_back')
def one_back():
    return render_template('1-b.html')

@app.route('/opening_premise')
def opening_premise():
    return render_template('op.html')

@app.route('/two')
def two():
    return render_template('2.html')

@app.route('/three_a')
def three_a():
    return render_template('3-a.html')

@app.route('/three_back')
def three_b():
    return render_template('3-b.html') 
 
@app.route('/three_left')
def three_l():
    return render_template('3-l.html') 

@app.route('/three_right')
def three_r():
    return render_template('3-r.html') 

@app.route('/three')
def three():
    return render_template('3.html') 

@app.route('/four_left_with_janitor')
def four_left_with_janitor():
    return render_template('4-l-with-janitor.html')

@app.route('/four_right')
def four_right():
    return render_template('4-r.html')

@app.route('/four')
def four():
    return render_template('4.html')

@app.route('/five_left')
def five_left():
    return render_template('5-l.html')

@app.route('/five_left_a')
def five_left_a():
    return render_template('5-la.html')

@app.route('/five_right')
def five_right():
    return render_template('5-r.html')

@app.route('/five_right_left')
def five_right_left():
    return render_template('5-rl.html')

@app.route('/five_right_left_a')
def five_right_left_a():
    return render_template('5-rla.html')

@app.route('/five_right_left_b_left_to5_left')
def five_right_left_b_left_to5_left():
    return render_template('5-rlb-l-to5-l.html')

@app.route('/five_right_right')
def five_right_right():
    return render_template('5-rr.html')

@app.route('/five_with_wepa')
def five_with_wepa():
    return render_template('5-with-wepa.html')

@app.route('/six')
def six():
    return render_template('6.html')

@app.route('/seven')
def seven():
    return render_template('7.html')

@app.route('/eight_left')
def eight_left():
    return render_template('8-l.html')

@app.route('/eight')
def eight():
    return render_template('8.html')

@app.route('/eight_right')
def eight_right():
    return render_template('8-r.html')

@app.route('/nine')
def nine():
    return render_template('9.html')

@app.route('/ten')
def ten():
    return render_template('10.html')

@app.route('/eleven_a')
def eleven_a():
    return render_template('11a.html')

@app.route('/eleven_b')
def eleven_b():
    return render_template('11b.html')

@app.route('/twelve')
def twelve():
    return render_template('12.html')

@app.route('/thirteen')
def thirteen():
    return render_template('13.html')

@app.route('/thirteen_left_right')
def thirteen_left_right():
    return render_template('13-lr.html')

@app.route('/thirteen_left_with_janitor')
def thirteen_left_with_janitor():
    return render_template('13-l-with-janitor.html')

@app.route('/thirteen_right')
def thirteen_right():
    return render_template('13-r.html')

@app.route('/fourteen')
def fourteen():
    return render_template('14.html')

@app.route('/fourteen_a')
def fourteen_a():
    return render_template('14-a.html')

@app.route('/fourteen_right')
def fourteen_right():
    return render_template('14-r.html')

@app.route('/fourteen_with_janitor')
def fourteen_with_janitor():
    return render_template('14-with-janitor.html')

@app.route('/fifteen')
def fifteen():
    return render_template('15.html')

@app.route('/fifteen_b')
def fifteen_b():
    return render_template('15-b.html')

@app.route('/fifteen_left')
def fifteen_left():
    return render_template('15-l.html')

@app.route('/fifteen_right')
def fifteen_right():
    return render_template('15-r.html')

@app.route('/sixteen')
def sixteen():
    return render_template('16.html')

@app.route('/seventeen')
def seventeen():
    return render_template('17.html')

@app.route('/seventeen_alt')
def seventeen_alt():
    return render_template('17-alt.html')

@app.route('/eighteen')
def eighteen():
    return render_template('18.html')

@app.route('/eighteen_alt')
def eighteen_alt():
    return render_template('18-alt.html')

if __name__ == '__main__':
    app.run(debug=True)
