import random
import string
from pyscript import document, when, window
from pyodide.ffi import create_proxy
from hangman_words import word_bank
from hangman_art import logo, stages, win_art

word_list = word_bank
hangman = stages
streak = 0

STYLE = """
html, body { height:100%; margin:0; }
body { box-sizing:border-box; height:100dvh; padding:12px; background:#151515; color:#fff; font-family:'Segoe UI',Arial,sans-serif; overflow:hidden; }
pre { font-family:Consolas,'Courier New',monospace; margin:0; line-height:1.1; }
#main { height:100%; display:grid; grid-template-columns:1fr 1fr; grid-template-rows:minmax(0,1fr); gap:12px; }
.panel { background:#262626; border-radius:16px; padding:14px; min-height:0; min-width:0; box-sizing:border-box; display:flex; flex-direction:column; gap:10px; overflow:hidden; box-shadow:0 8px 24px rgba(0,0,0,.4); }
#logo-box { flex:none; text-align:center; overflow:hidden; }
#art-box { flex:1; min-height:0; display:flex; align-items:center; justify-content:center; overflow:hidden; }
#art.win { color:#6fdc8c; }
#right { text-align:center; }
#streak { color:#ffd700; font-size:1.25rem; font-weight:700; text-shadow:0 0 8px rgba(255,215,0,.45); }
#status { display:flex; justify-content:space-between; font-size:1.1rem; font-weight:600; }
#lives.low { color:#ff6b6b; }
#display { white-space:nowrap; font-size:min(6vh,7vw,3rem); font-weight:700; letter-spacing:.25em; }
#message { min-height:1.3em; color:#6fdc8c; }
#message.lose { color:#ff6b6b; }
#hint { flex:1; min-height:0; overflow:auto; display:flex; flex-wrap:wrap; gap:6px; justify-content:center; align-content:flex-start; }
.chip { background:#333; border-radius:999px; padding:3px 12px; font-size:.85rem; color:#ccc; }
#letters { flex:none; display:grid; grid-template-columns:repeat(13,1fr); gap:6px; }
button { border:none; border-radius:8px; color:#fff; font-size:1rem; cursor:pointer; }
.letter { background:#1e6fd9; padding:10px 0; min-width:0; text-transform:uppercase; }
.letter:disabled { background:#666; color:#fff; cursor:default; }
#controls { flex:none; display:flex; gap:10px; justify-content:center; }
.action { background:#4caf50; padding:10px 18px; }
#reset-btn { background:#555; }

/* Tablet / Phone: Stack The Panels (Hangman On Top, Game Controls Below) */
@media (max-width:900px) {
  #main { grid-template-columns:1fr; grid-template-rows:minmax(0,34fr) minmax(0,66fr); }
  #letters { grid-template-columns:repeat(7,1fr); }
  .letter { padding:9px 0; font-size:.95rem; }
  .panel { padding:10px; gap:8px; }
  #status { font-size:1rem; }
  #streak { font-size:1.1rem; }
  .chip { font-size:.8rem; padding:2px 10px; }
}

/* Short Landscape Phones: Keep Side By Side, Tighter Buttons */
@media (max-height:500px) and (min-width:901px) {
  #letters { grid-template-columns:repeat(13,1fr); }
  .letter, .action { padding:5px 0; }
  .panel { padding:8px; gap:6px; }
}
"""

#Clears Any Old Markup/Styles In index.html (Keeps The <script> Tags) So Duplicate ids Cannot Clash
for child in list(document.body.children):
    if child.tagName != "SCRIPT":
        child.remove()
for old_style in list(document.head.querySelectorAll("style")):
    old_style.remove()

#UI_Setup: Creates The Elements And Appends Them To 'parent' (Page Body If None)
def make(tag, element_id="", text="", parent=None, css_class=""):
    element = document.createElement(tag)
    element.id = element_id
    element.className = css_class
    element.textContent = text
    (parent or document.body).appendChild(element)
    return element

style = document.createElement("style")
style.textContent = STYLE
document.head.appendChild(style)

main = make("div", "main")

left = make("div", "left", parent=main, css_class="panel")
logo_box = make("div", "logo-box", parent=left)
logo_pre = make("pre", "logo", parent=logo_box)
art_box = make("div", "art-box", parent=left)
art = make("pre", "art", parent=art_box)

right = make("div", "right", parent=main, css_class="panel")
make("div", "streak", parent=right)
status = make("div", "status", parent=right)
lives_el = make("span", "lives", parent=status)
make("span", "wrong", parent=status)
make("div", "display", parent=right)
message_el = make("div", "message", parent=right)
make("div", "hint", parent=right)
letters = make("div", "letters", parent=right)
letter_buttons = {l: make("button", "", l, letters, "letter") for l in string.ascii_lowercase}
controls = make("div", "controls", parent=right)
make("button", "reset-btn", "Reset", controls, "action")
again = make("button", "again-btn", "Play Again", controls, "action")

logo_text = "\n".join(l for l in logo.splitlines() if l.strip("* "))

def show(element_id, text):
    document.querySelector("#" + element_id).textContent = text

#Scales The Logo To The Width Of The Left Panel
def fit_logo():
    lines = logo_text.splitlines()
    cols = max(len(l) for l in lines)
    logo_pre.style.fontSize = str(min(14, logo_box.clientWidth / (cols * 0.6))) + "px"
    logo_pre.textContent = logo_text

#Scales The ASCII Art So It Always Fits Inside The Remaining Left Panel Space
def fit_art(text):
    global current_art
    current_art = text.strip("\n")
    lines = current_art.splitlines()
    rows, cols = len(lines), max(len(l) for l in lines)
    size = min(art_box.clientHeight / (rows * 1.1), art_box.clientWidth / (cols * 0.6))
    art.style.fontSize = str(size) + "px"
    art.textContent = current_art

def show_hint(words):
    document.querySelector("#hint").innerHTML = "".join('<span class="chip">' + w + "</span>" for w in words)

def new_round():
    global chosen_word, lives, correct_guesses, wrong_guesses, display, playing
    chosen_word = random.choice(word_list)
    lives = 6
    correct_guesses = set()
    wrong_guesses = set()
    display = "_" * len(chosen_word)
    playing = True
    message_el.className = ""
    show("message", "Guess A Letter!")
    render()

def display_guess():
    return "".join(l if l in correct_guesses else "_" for l in chosen_word)

#Hint: Words That Still Fit The Current Pattern And Contain No Wrong Letters
def remaining_choices():
    return [
        w for w in word_list
        if len(w) == len(display)
        and all(d == c if d != "_" else c not in correct_guesses for d, c in zip(display, w))
        and not wrong_guesses & set(w)
    ]

#Hint_Shown: Remaining Words Plus One Impossible Decoy (Same Length Preferred) That Never Goes Away
def hint_choices():
    valid = remaining_choices()
    decoys = [w for w in word_list if w not in valid]
    same_length = [w for w in decoys if len(w) == len(chosen_word)]
    pool = same_length or decoys
    if pool:
        valid.append(random.choice(pool))
    return sorted(valid)

def render():
    won = display == chosen_word
    fit_art(win_art if won else hangman[lives])
    art.className = "win" if won else ""
    show("streak", "🔥 Streak: " + str(streak))
    show("display", " ".join(display))
    show("lives", "Lives: " + str(lives))
    lives_el.className = "low" if lives <= 2 else ""
    show("wrong", "Wrong: " + (", ".join(sorted(wrong_guesses)) or "-"))
    show_hint(hint_choices())
    for letter, button in letter_buttons.items():
        button.disabled = (not playing) or letter in correct_guesses | wrong_guesses
    again.style.display = "none" if playing else ""

def guess_letter(guess):
    global lives, display, playing, streak
    if not playing or guess in correct_guesses | wrong_guesses:
        return

    if guess in chosen_word:
        correct_guesses.add(guess)
    else:
        wrong_guesses.add(guess)
        lives -= 1

    display = display_guess()
    if display == chosen_word:
        playing = False
        streak += 1
        show("message", "You Win!")
    elif lives == 0:
        playing = False
        streak = 0
        message_el.className = "lose"
        show("message", "You Lose! The Word Was: " + chosen_word)
    else:
        show("message", "")
    render()

@when("click", ".letter")
def letter_click(event):
    guess_letter(event.target.textContent.lower())

@when("keydown", "body")
def key_press(event):
    key = event.key.lower()
    if len(key) == 1 and key.isalpha() and not (event.ctrlKey or event.metaKey):
        guess_letter(key)

@when("click", "#reset-btn, #again-btn")
def restart(event):
    global streak
    if playing and (correct_guesses or wrong_guesses):
        streak = 0
    new_round()

def on_resize(event):
    fit_logo()
    fit_art(current_art)

window.addEventListener("resize", create_proxy(on_resize))

fit_logo()
new_round()