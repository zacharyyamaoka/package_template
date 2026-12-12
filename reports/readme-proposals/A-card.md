# robot-diagnostics

![ServoDiagnostics: one verdict per 1 Hz tick](assets/hero.png)

**A part's robot_msgs readings in → live diagnostics out; offline checks over recorded runs.**

📖 **[Docs](https://zacharyyamaoka.github.io/robot_diagnostics/)** · [Gallery](https://zacharyyamaoka.github.io/robot_diagnostics/gallery/) · [API](https://zacharyyamaoka.github.io/robot_diagnostics/reference/) · [Decisions](https://zacharyyamaoka.github.io/robot_diagnostics/peps/)

## Quick start

```bash
pip install "robot-diagnostics @ git+https://github.com/zacharyyamaoka/robot_diagnostics"
```

```python
from robot_diagnostics import ServoDiagnostics, diagnose, initial_state, observe

spec = ServoDiagnostics()
dx_state = initial_state(spec)
for reading in servo_readings:                      # every read: aggregate
    dx_state = observe(spec, dx_state, reading, reading.header.stamp)
for record in diagnose(spec, dx_state, now, path="bench.j1"):   # 1 Hz: judge
    print(record.level, record.path, record.code)
```

```text
warn bench.j1.temperature Temperature.MaxAboveWarnLimit
ok   bench.j1.voltage
```

## Built on

| Part | Used for |
|---|---|
| [robot-msgs](https://github.com/zacharyyamaoka/robot_msgs) | the readings in, the `DiagnosticRecord` out |
| [robot-metrics](https://github.com/zacharyyamaoka/robot_metrics) · [sim2real](https://github.com/zacharyyamaoka/sim2real) · [numpy](https://numpy.org/) | offline checks only (`[analysis]` extra) |

## Used by

[robot_components](https://github.com/zacharyyamaoka/robot_components) · [robot_drivers](https://github.com/zacharyyamaoka/robot_drivers) · [io-monitor](https://github.com/zacharyyamaoka/io-monitor) · [driver_moteus](https://github.com/zacharyyamaoka/driver_moteus) · [driver_realsense](https://github.com/zacharyyamaoka/driver_realsense) · [robot_sdk](https://github.com/zacharyyamaoka/robot_sdk)

MIT
