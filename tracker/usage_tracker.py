import time
import psutil
import requests
from datetime import datetime

# ================= CONFIG =================
BACKEND_URL = "http://127.0.0.1:5000/analyze"
TRACKING_STATUS_URL = "http://127.0.0.1:5000/tracking_status"

SEND_INTERVAL = 60        # send every 1 minute (demo)
IDLE_THRESHOLD = 300      # 5 min idle = break
CPU_IDLE_LIMIT = 5        # %

# ================= STATE =================
total_screen_time = 0
idle_time = 0
break_count = 0
session_count = 1
current_session = 0
longest_session = 0
night_usage = 0

last_check = time.time()
last_sent = time.time()
was_idle = False

print("🟢 AI Health Agent Usage Tracker started")
print("🧠 Waiting for Start Screen Time command...")

# ================= HELPERS =================
def is_tracking_active():
    try:
        res = requests.get(TRACKING_STATUS_URL, timeout=3)
        return res.json().get("active", False)
    except:
        return False


def is_idle():
    return psutil.cpu_percent(interval=1) < CPU_IDLE_LIMIT


def is_night_time():
    hour = datetime.now().hour
    return hour >= 22 or hour < 6


def reset_counters():
    global total_screen_time, idle_time, break_count
    global session_count, current_session, longest_session, night_usage

    total_screen_time = 0
    idle_time = 0
    break_count = 0
    session_count = 1
    current_session = 0
    longest_session = 0
    night_usage = 0


def send_to_backend():
    payload = {
        "total_screen_time_min": int(total_screen_time / 60),
        "longest_continuous_session_min": int(longest_session / 60),
        "break_count": break_count,
        "idle_time_min": int(idle_time / 60),
        "night_usage_min": int(night_usage / 60),
        "session_count": session_count
    }

    try:
        res = requests.post(BACKEND_URL, json=payload, timeout=5)
        print("📤 Sent:", payload)
        print("🤖 AI:", res.json())
    except Exception as e:
        print("⚠ Backend unreachable:", e)


# ================= MAIN LOOP =================
try:
    while True:
        if not is_tracking_active():
            time.sleep(2)
            continue

        now = time.time()
        elapsed = now - last_check
        last_check = now

        idle = is_idle()

        if idle:
            idle_time += elapsed

            if not was_idle and current_session > 0:
                break_count += 1
                session_count += 1
                longest_session = max(longest_session, current_session)
                current_session = 0

        else:
            total_screen_time += elapsed
            current_session += elapsed

            if is_night_time():
                night_usage += elapsed

        was_idle = idle

        # Send every interval
        if now - last_sent >= SEND_INTERVAL:
            longest_session = max(longest_session, current_session)
            send_to_backend()
            reset_counters()
            last_sent = now

        time.sleep(1)

except KeyboardInterrupt:
    print("\n🛑 Usage Tracker stopped safely")
