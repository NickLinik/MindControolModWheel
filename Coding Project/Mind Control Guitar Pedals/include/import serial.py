import serial
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from collections import deque

PORT = "/dev/cu.usbmodem1CDBD4B7ED8C2"   # replace if needed
BAUD = 115200

ser = serial.Serial(PORT, BAUD, timeout=1)

max_points = 300
raw_vals = deque(maxlen=max_points)
att_vals = deque(maxlen=max_points)
med_vals = deque(maxlen=max_points)

fig, ax = plt.subplots()
line_raw, = ax.plot([], [], label="RawWave")
line_att, = ax.plot([], [], label="Attention")
line_med, = ax.plot([], [], label="Meditation")

ax.legend()
ax.set_title("Force Trainer II Live Data")

def update(frame):
    try:
        line = ser.readline().decode("utf-8", errors="ignore").strip()
        if not line or line.startswith("poorSignal"):
            return line_raw, line_att, line_med

        parts = line.split(",")
        if len(parts) != 12:
            return line_raw, line_att, line_med

        poor = int(parts[0])
        att = int(parts[1])
        med = int(parts[2])
        raw = int(parts[3])

        raw_vals.append(raw)
        att_vals.append(att)
        med_vals.append(med)

        line_raw.set_data(range(len(raw_vals)), raw_vals)
        line_att.set_data(range(len(att_vals)), att_vals)
        line_med.set_data(range(len(med_vals)), med_vals)

        ax.relim()
        ax.autoscale_view()

    except Exception:
        pass

    return line_raw, line_att, line_med

ani = FuncAnimation(fig, update, interval=50, blit=False)
plt.show()