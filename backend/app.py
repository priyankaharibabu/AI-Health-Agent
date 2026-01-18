from flask import Flask, request, jsonify
from flask_cors import CORS
import numpy as np
import joblib
import os
from dotenv import load_dotenv
from groq import Groq

# ================= LOAD ENV =================
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
print("GROQ KEY LOADED:", bool(GROQ_API_KEY))

# ================= INIT APP =================
app = Flask(__name__)
CORS(app)

# ================= INIT GROQ =================
client = Groq(api_key=GROQ_API_KEY)

# ================= LOAD ML MODEL =================
model = joblib.load("model/health_agent_model.pkl")
scaler = joblib.load("model/health_agent_scaler.pkl")

# ================= GLOBAL STATE =================
tracking_state = {"active": False}
latest_stats = {}
latest_health = {}

# ================= GROQ HELPER =================
def groq_chat(prompt):
    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant"
,
            messages=[
                {"role": "system", "content": "You are a preventive AI health assistant. Give friendly, simple advice. No medical diagnosis."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.6,
            max_tokens=200
        )
        return completion.choices[0].message.content
    except Exception as e:
        print("GROQ ERROR:", e)
        return "AI assistant is temporarily unavailable."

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

    # ===== GROQ AI EXPLANATION =====
    prompt = f"""
Health Status: {status}
Cognitive Load: {cognitive}
Break Frequency: {break_freq}

Explain simply and give 2 preventive tips.
"""
    explanation = groq_chat(prompt)

    latest_health = {
        "burnout_probability": float(burnout),
        "status": status,
        "cognitive_load": cognitive,
        "break_frequency": break_freq,
        "tips": tips,
        "llm_explanation": explanation
    }

    return jsonify(latest_health)

# ================= FETCH =================
@app.route("/latest_stats", methods=["GET"])
def latest_stats_api():
    return jsonify(latest_stats)

@app.route("/health_status", methods=["GET"])
def health_status_api():
    return jsonify(latest_health)

# ================= CHAT =================
@app.route("/chat", methods=["POST"])
def chat():
    try:
        msg = request.json.get("message", "")

        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {
                    "role": "system",
                    "content": "You are a preventive AI health assistant. Do not give medical diagnosis."
                },
                {
                    "role": "user",
                    "content": msg
                }
            ],
            max_tokens=512
        )

        return jsonify({
            "reply": completion.choices[0].message.content
        })

    except Exception as e:
        print("GROQ ERROR:", e)
        return jsonify({
            "reply": "AI assistant is temporarily unavailable."
        })


# ================= RUN =================
if __name__ == "__main__":
    print("✅ GROQ AI READY (NO WARMUP)")
    app.run(debug=True)
