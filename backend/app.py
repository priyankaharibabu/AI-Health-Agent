from flask import Flask, request, jsonify
from flask_cors import CORS
import numpy as np
import joblib
import os
import requests
from dotenv import load_dotenv

# ================= LOAD ENV =================
load_dotenv()
HF_API_KEY = os.getenv("HF_API_KEY")
print("HF KEY LOADED:", bool(HF_API_KEY))

# ================= INIT APP =================
app = Flask(__name__)
CORS(app)

# ================= HUGGING FACE CONFIG =================
HF_MODEL_URL = "https://api-inference.huggingface.co/models/google/flan-t5-base"

HF_HEADERS = {
    "Authorization": f"Bearer {HF_API_KEY}"
}

# ================= LOAD ML MODEL =================
model = joblib.load("model/health_agent_model.pkl")
scaler = joblib.load("model/health_agent_scaler.pkl")

# ================= GLOBAL STATE =================
tracking_state = {"active": False}
latest_stats = {}
latest_health = {}

# ================= TRACKING =================
@app.route("/start_tracking", methods=["POST"])
def start_tracking():
    tracking_state["active"] = True
    return jsonify({"status": "tracking_started"})

@app.route("/stop_tracking", methods=["POST"])
def stop_tracking():
    tracking_state["active"] = False
    return jsonify({"status": "tracking_stopped"})

@app.route("/tracking_status", methods=["GET"])
def tracking_status():
    return jsonify(tracking_state)

# ================= ANALYZE (ML) =================
@app.route("/analyze", methods=["POST"])
def analyze():
    global latest_stats, latest_health

    data = request.json
    latest_stats = data

    X = np.array([[  
        data["total_screen_time_min"],
        data["longest_continuous_session_min"],
        data["break_count"],
        data["idle_time_min"],
        data["night_usage_min"],
        data["session_count"]
    ]])

    scaled = scaler.transform(X)
    score = model.decision_function(scaled)[0]
    burnout = 1 / (1 + np.exp(score * 5))

    if burnout < 0.4:
        status, cognitive = "Normal", "Low"
    elif burnout < 0.7:
        status, cognitive = "Warning", "Medium"
    else:
        status, cognitive = "High Risk", "High"

    break_freq = "Low" if data["break_count"] < 2 else "Good"

    tips = []
    if data["break_count"] == 0:
        tips.append("Take a 5-minute break every hour")
    if data["longest_continuous_session_min"] > 90:
        tips.append("Follow the 20-20-20 rule for eyes")
    if data["night_usage_min"] > 30:
        tips.append("Avoid screens late at night")

    if not tips:
        tips.append("Maintain your healthy screen habits")

    latest_health = {
        "burnout_probability": float(burnout),
        "status": status,
        "cognitive_load": cognitive,
        "break_frequency": break_freq,
        "tips": tips
    }

    # ================= HF AI EXPLANATION =================
    try:
        prompt = f"""
You are a preventive AI health assistant.

Health Status: {status}
Cognitive Load: {cognitive}
Break Frequency: {break_freq}

Explain simply and give 2 preventive tips.
"""

        response = requests.post(
            HF_MODEL_URL,
            headers=HF_HEADERS,
            json={"inputs": prompt},
            timeout=30
        )

        result = response.json()

        if isinstance(result, list):
            explanation = result[0]["generated_text"].split("tips.")[-1].strip()
        else:
            explanation = "AI explanation warming up."

        latest_health["llm_explanation"] = explanation

    except Exception as e:
        print("HF ERROR:", e)
        latest_health["llm_explanation"] = "AI explanation unavailable."

    return jsonify(latest_health)

# ================= FETCH =================
@app.route("/latest_stats", methods=["GET"])
def latest_stats_api():
    return jsonify(latest_stats)

@app.route("/health_status", methods=["GET"])
def health_status_api():
    return jsonify(latest_health)

# ================= CHAT (HF REAL BOT) =================
@app.route("/chat", methods=["POST"])
def chat():
    try:
        msg = request.json.get("message")

        prompt = f"""
You are a preventive AI health assistant.
User question: {msg}
Answer clearly, friendly, no medical diagnosis.
"""

        response = requests.post(
            HF_MODEL_URL,
            headers=HF_HEADERS,
            json={"inputs": prompt},
            timeout=30
        )

        result = response.json()

        if isinstance(result, list):
            reply = result[0]["generated_text"].split("Answer")[-1].strip()
        else:
            reply = "AI is warming up, please try again."

        return jsonify({"reply": reply})

    except Exception as e:
        print("CHAT ERROR:", e)
        return jsonify({"reply": "AI chat temporarily unavailable."})

# ================= RUN =================
if __name__ == "__main__":
    app.run(debug=True)
