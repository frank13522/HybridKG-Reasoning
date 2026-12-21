from __future__ import annotations
import os
import subprocess
import sys
import time
from pathlib import Path
packages = os.environ.get('PLAYWRIGHT_PACKAGES')
if packages:
    sys.path.insert(0, packages)
from playwright.sync_api import sync_playwright
from imageio_ffmpeg import get_ffmpeg_exe
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'demo'
OUT.mkdir(exist_ok=True)
VIDEO = OUT / 'HybridKG_DEMO.webm'

def caption(page, text: str) -> None:
    page.evaluate("(text) => {\n      let node = document.getElementById('demoCaption');\n      if (!node) {\n        node = document.createElement('div');\n        node.id = 'demoCaption';\n        node.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:99999;background:rgba(15,54,45,.94);color:white;padding:12px 24px;border-radius:8px;font:600 17px Microsoft YaHei;letter-spacing:.5px;box-shadow:0 10px 35px rgba(0,0,0,.2);max-width:82vw;text-align:center;pointer-events:none';\n        document.body.appendChild(node);\n      }\n      node.textContent = text;\n    }", text)

def run_current(page) -> None:
    with page.expect_response('**/api/reason'):
        page.locator('#runButton').click()
    page.wait_for_timeout(400)

def main() -> None:
    started = time.monotonic()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        context = browser.new_context(viewport={'width': 1440, 'height': 900}, device_scale_factor=1, record_video_dir=str(OUT), record_video_size={'width': 1440, 'height': 900})
        page = context.new_page()
        page.goto('http://127.0.0.1:8000', wait_until='networkidle')
        page.evaluate('window.scrollTo(0, 0)')
        caption(page, 'HybridKG：知识图谱多跳推理与幻觉抑制原型')
        page.wait_for_timeout(3500)
        caption(page, '01  正确推理：输出答案、两跳路径和逐跳证据')
        page.locator('#reasoning').scroll_into_view_if_needed()
        page.select_option('#sampleSelect', 'q08')
        page.select_option('#methodSelect', 'hybrid_full')
        page.wait_for_timeout(1800)
        run_current(page)
        assert page.locator('#answerText').inner_text() == '图结构'
        page.wait_for_timeout(2600)
        page.locator('#pathViz').scroll_into_view_if_needed()
        page.wait_for_timeout(2800)
        page.locator('#evidenceList').scroll_into_view_if_needed()
        page.wait_for_timeout(2300)
        caption(page, '02  消融对照：去掉特征校准后，竞争路径被误选')
        page.locator('#reasoning').scroll_into_view_if_needed()
        page.select_option('#methodSelect', 'hybrid_no_calibration')
        run_current(page)
        assert page.locator('#answerText').inner_text() == '多臂老虎机方法'
        page.locator('#answerText').scroll_into_view_if_needed()
        page.wait_for_timeout(3200)
        caption(page, '03  恢复完整框架：校准器重排候选，纠正为“图结构”')
        page.locator('#reasoning').scroll_into_view_if_needed()
        page.select_option('#methodSelect', 'hybrid_full')
        run_current(page)
        assert page.locator('#answerText').inner_text() == '图结构'
        page.locator('#answerText').scroll_into_view_if_needed()
        page.wait_for_timeout(2800)
        caption(page, '04  风险控制：Q29 置信度低于阈值时选择拒答')
        page.locator('#reasoning').scroll_into_view_if_needed()
        page.select_option('#sampleSelect', 'q29')
        run_current(page)
        assert page.locator('#answerText').inner_text() == '暂不作答'
        page.locator('#answerText').scroll_into_view_if_needed()
        page.wait_for_timeout(3000)
        caption(page, '05  三种子对比与消融实验：准确率、拒答率和无依据输出率')
        page.locator('#experiments').scroll_into_view_if_needed()
        page.wait_for_timeout(4300)
        caption(page, '研究边界：自建教学数据集，结果不冒充公开大规模基准结论')
        page.locator('#architecture').scroll_into_view_if_needed()
        page.wait_for_timeout(3500)
        video = page.video
        context.close()
        video.save_as(str(VIDEO))
        browser.close()
    mp4 = VIDEO.with_suffix('.mp4')
    subprocess.run([get_ffmpeg_exe(), '-y', '-i', str(VIDEO), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(mp4)], check=True, capture_output=True)
    elapsed = time.monotonic() - started
    print(f'video={mp4}')
    print(f'elapsed_seconds={elapsed:.2f}')
if __name__ == '__main__':
    main()
