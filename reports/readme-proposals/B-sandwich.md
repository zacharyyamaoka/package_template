# robot-diagnostics

![ServoDiagnostics: one verdict per 1 Hz tick](assets/hero.png)

**A part's robot_msgs readings in → live diagnostics out; offline checks over recorded runs.**

| Built on | | **robot-diagnostics** | | Used by |
|---|:-:|:-:|:-:|---|
| [robot-msgs](https://github.com/zacharyyamaoka/robot_msgs) — readings in, records out<br>[robot-metrics](https://github.com/zacharyyamaoka/robot_metrics), [sim2real](https://github.com/zacharyyamaoka/sim2real), [numpy](https://numpy.org/) — offline checks | → | live specs per reading type · `observe` → `diagnose` · 35 offline checks | → | [robot_components](https://github.com/zacharyyamaoka/robot_components)<br>[robot_drivers](https://github.com/zacharyyamaoka/robot_drivers) + 6 drivers<br>[io-monitor](https://github.com/zacharyyamaoka/io-monitor) (RobotDx)<br>[robot_sdk](https://github.com/zacharyyamaoka/robot_sdk) |

```bash
pip install "robot-diagnostics @ git+https://github.com/zacharyyamaoka/robot_diagnostics"
```

```python
from robot_diagnostics import ServoDiagnostics, diagnose, initial_state, observe

spec = ServoDiagnostics()
dx_state = initial_state(spec)
for reading in servo_readings:
    dx_state = observe(spec, dx_state, reading, reading.header.stamp)
print(diagnose(spec, dx_state, now, path="bench.j1")[0].code)   # Temperature.MaxAboveWarnLimit
```

**[📖 Docs](https://zacharyyamaoka.github.io/robot_diagnostics/)** — tutorial, gallery, how-to, API, decisions · MIT
