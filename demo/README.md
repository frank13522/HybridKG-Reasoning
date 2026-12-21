# DEMO 说明

课程提交包中的 `HybridKG_DEMO.mp4` 为真实网页运行录屏，36.04 秒、1440×900、25 fps、H.264。

画面按顺序展示：Q08 完整框架正确推理、无校准版本误选、恢复校准后的纠正、Q29 低置信度拒答，以及三种子实验界面。`system_reasoning.png` 为 Q08 的实际运行截图。

重新录制时，先启动 `python run.py --port 8000`，再执行 `python record_demo.py`。Playwright 只负责浏览器操作与录制，不替代或模拟推理结果。
