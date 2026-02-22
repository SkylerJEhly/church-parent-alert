import os
import logging
import threading
import uuid
from datetime import datetime

import tkinter as tk
import requests
from flask import Flask, request, render_template_string, redirect, url_for, jsonify

# -------------------- CONFIG --------------------

BASE_DIR = r"F:\Development\\Kids Notice Web App"
if not os.path.exists(BASE_DIR):
    os.makedirs(BASE_DIR)

LOG_FILE = os.path.join(BASE_DIR, "KidAlert.txt")
LOGO_URL = "https://www.hopelancaster.co.uk/wp-content/uploads/2018/05/favicon.png"

# Companion configuration
COMPANION_IP = "192.168.1.164"
COMPANION_PORT = 8000
CUSTOM_VAR_NAME = "ParentID"

TRIGGER_BOOLEAN_VAR = "shouldTrigger"

CUSTOM_VAR_URL = (
    f"http://{COMPANION_IP}:{COMPANION_PORT}"
    f"/api/custom-variable/{CUSTOM_VAR_NAME}/value"
)

SHOULD_TRIGGER_URL = (
    f"http://{COMPANION_IP}:{COMPANION_PORT}"
    f"/api/custom-variable/{TRIGGER_BOOLEAN_VAR}/value"
)

# -------------------- APP CONFIG --------------------

LOG_FILE = "KidAlert.txt"
LOGO_URL = "https://www.hopelancaster.co.uk/wp-content/uploads/2018/05/favicon.png"

submissions = {}

# -------------------- HTML TEMPLATES --------------------

HTML_FORM = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body { font-family: Arial, sans-serif; padding: 20px; background:#f2f2f2; text-align:center; }
input { width:80%; padding:12px; margin:8px 0; font-size:16px; }
button { padding:14px 28px; font-size:16px; border:none; border-radius:8px;
         background:#4CAF50; color:white; }
.logo { margin-top:30px; width:90%; max-width:400px; height:auto; }
</style>
</head>
<body>
<h2>Parent Notice Alert</h2>
<form method="POST">
    <input name="name" placeholder="Your Name" required><br>
    <input type="number" name="num" placeholder="Parent ID" required><br>
    <button type="submit">Submit</button>
</form>
<img class="logo" src="{{ logo_url }}">
</body>
</html>
"""

HTML_WAITING = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body { font-family: Arial, sans-serif; padding:20px; background:#fff3cd; text-align:center; }
#timer { font-weight:bold; font-size:18px; }
.logo { margin-top:30px; width:90%; max-width:400px; height:auto; }
</style>
<script>
var id = "{{ submission_id }}";
var start = new Date({{ timestamp }} * 1000);

function tick() {
  var d = Math.floor((new Date() - start)/1000);
  document.getElementById("timer").innerText =
    Math.floor(d/60)+"m "+(d%60)+"s";
}

function poll() {
  fetch("/status_check/" + id)
    .then(r => r.json())
    .then(d => {
      if (d.state !== "waiting") {
        location.href = "/status/" + id;
      } else {
        setTimeout(poll, 1000);
      }
    });
}

window.onload = function() {
  setInterval(tick, 1000);
  poll();
};
</script>
</head>
<body>
<h2>Waiting for approval…</h2>
<p>Time elapsed: <span id="timer">0m 0s</span></p>
<img class="logo" src="{{ logo_url }}">
</body>
</html>
"""

HTML_RESULT = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body { font-family: Arial, sans-serif; padding:20px; background:#d1ecf1; text-align:center; }
button { padding:12px 24px; font-size:16px; border:none; border-radius:8px;
         background:#17a2b8; color:white; }
.logo { margin-top:30px; width:90%; max-width:400px; height:auto; }
</style>
</head>
<body>
<h2>Request {{ status }}</h2>
<p><b>Name:</b> {{ name }}</p>
<p><b>Number:</b> {{ number }}</p>

<form action="/" method="GET">
  <button type="submit">Submit Again</button>
</form>

<img class="logo" src="{{ logo_url }}">
</body>
</html>
"""

# -------------------- POPUP --------------------

def popup_window(sub_id, name, number):

    def accept():
        submissions[sub_id]["state"] = "accepted"

        with open(LOG_FILE, "w") as f:
            f.write(f"{datetime.now()} - {name} - {number}\n")

        # Companion v4 custom variable POST
        try:
            requests.post(
                CUSTOM_VAR_URL,
                params={"value": number},
                timeout=2
            )
        except Exception as e:
            print("Companion error:", e)

        # Companion v4 shouldTrigger variable set to TRUE
        # This activates the trigger
        try:
            requests.post(
                SHOULD_TRIGGER_URL,
                params={"value": 1},
                timeout=2
            )
        except Exception as e:
            print("Companion error:", e)

        # Companion v4 shouldTrigger variable set to False
        # This gets the trigger ready for the next user
        try:
            requests.post(
                SHOULD_TRIGGER_URL,
                params={"value": 0},
                timeout=2
            )
        except Exception as e:
            print("Companion error:", e)

        root.destroy()

    def deny():
        submissions[sub_id]["state"] = "denied"
        root.destroy()

    root = tk.Tk()
    root.title("Parent Alert")
    root.attributes("-topmost", True)
    root.geometry("320x120")

    tk.Label(
        root,
        text=f"Name: {name}\nNumber: {number}",
        font=("Arial", 12),
        justify="center"
    ).pack(pady=20)

    frame = tk.Frame(root)
    frame.pack()

    tk.Button(frame, text="Accept", width=10, command=accept).pack(side="left", padx=10)
    tk.Button(frame, text="Deny", width=10, command=deny).pack(side="right", padx=10)

    root.mainloop()

# -------------------- ROUTES --------------------

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        sid = str(uuid.uuid4())
        submissions[sid] = {
            "state": "waiting",
            "name": request.form["name"],
            "number": request.form["num"],
            "timestamp": datetime.utcnow().timestamp()
        }

        threading.Thread(
            target=popup_window,
            args=(sid, submissions[sid]["name"], submissions[sid]["number"]),
            daemon=True
        ).start()

        return render_template_string(
            HTML_WAITING,
            submission_id=sid,
            timestamp=submissions[sid]["timestamp"],
            logo_url=LOGO_URL
        )

    return render_template_string(HTML_FORM, logo_url=LOGO_URL)

@app.route("/status_check/<sid>")
def status_check(sid):
    return jsonify({"state": submissions.get(sid, {}).get("state", "unknown")})

@app.route("/status/<sid>")
def status_page(sid):
    if sid not in submissions:
        return redirect(url_for("index"))

    data = submissions.pop(sid)
    return render_template_string(
        HTML_RESULT,
        status=data["state"].upper(),
        name=data["name"],
        number=data["number"],
        logo_url=LOGO_URL
    )

# -------------------- START --------------------

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
