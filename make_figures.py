from __future__ import annotations
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'experiments' / 'figures'
OUT.mkdir(parents=True, exist_ok=True)
RESULTS = json.loads((ROOT / 'experiments' / 'results.json').read_text(encoding='utf-8'))
BG = '#F6F5F0'
INK = '#18312D'
MUTED = '#61746F'
GREEN = '#16745F'
GREEN_DARK = '#0C5545'
GREEN_LIGHT = '#89A99B'
MINT = '#DCECE5'
LINE = '#CBD8D1'
AMBER = '#B77B35'
WHITE = '#FFFFFF'
FONT_PATH = Path('C:/Windows/Fonts/msyh.ttc')
FONT_BOLD_PATH = Path('C:/Windows/Fonts/msyhbd.ttc')

def font(size: int, bold: bool=False):
    path = FONT_BOLD_PATH if bold and FONT_BOLD_PATH.exists() else FONT_PATH
    return ImageFont.truetype(str(path), size)

def centered(draw, box, text, fnt, fill=INK, spacing=8):
    left, top, right, bottom = box
    bounds = draw.multiline_textbbox((0, 0), text, font=fnt, spacing=spacing, align='center')
    width = bounds[2] - bounds[0]
    height = bounds[3] - bounds[1]
    draw.multiline_text(((left + right - width) / 2, (top + bottom - height) / 2 - bounds[1]), text, font=fnt, fill=fill, spacing=spacing, align='center')

def box(draw, xy, title, body='', fill=WHITE, outline=LINE, title_color=INK):
    draw.rounded_rectangle(xy, radius=18, fill=fill, outline=outline, width=2)
    left, top, right, bottom = xy
    if body:
        draw.text((left + 20, top + 18), title, font=font(28, True), fill=title_color)
        centered(draw, (left + 18, top + 58, right - 18, bottom - 12), body, font(21), MUTED, 7)
    else:
        centered(draw, xy, title, font(27, True), title_color)

def arrow(draw, start, end, color=GREEN, width=4):
    draw.line([start, end], fill=color, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    size = 13
    p1 = (end[0] - size * math.cos(angle - math.pi / 6), end[1] - size * math.sin(angle - math.pi / 6))
    p2 = (end[0] - size * math.cos(angle + math.pi / 6), end[1] - size * math.sin(angle + math.pi / 6))
    draw.polygon([end, p1, p2], fill=color)

def architecture():
    image = Image.new('RGB', (1800, 1100), BG)
    draw = ImageDraw.Draw(image)
    draw.text((80, 45), 'HybridKG 混合推理框架', font=font(44, True), fill=INK)
    draw.text((80, 108), '语义先验负责提出软约束，图搜索负责产生路径，校准与证据核验负责控制风险', font=font(24), fill=MUTED)
    box(draw, (570, 170, 1230, 255), '输入：问题 q、起始实体 e0、跳数 L', fill=MINT, outline=GREEN)
    arrow(draw, (900, 255), (900, 300))
    box(draw, (260, 300, 830, 420), '大模型离线语义先验', '问题 → 各关系类型的相关性 ssem\n不提供答案，也不提供路径顺序')
    box(draw, (970, 300, 1540, 420), '词法与实体特征', '关系名称 / 别名匹配 slex\n问题中显式出现的中间实体')
    arrow(draw, (545, 420), (545, 475))
    arrow(draw, (1255, 420), (1255, 475))
    box(draw, (90, 475, 550, 610), 'A* 启发式搜索', '累计代价 + 剩余代价下界\n输出高优先级候选')
    box(draw, (670, 475, 1130, 610), 'MCTS 随机探索', 'UCB 选择、扩展与回传\n补充被贪心搜索忽略的路径')
    box(draw, (1250, 475, 1710, 610), '遗传算法优化', '选择、交叉、变异与合法性修复\n在离散关系序列空间优化')
    arrow(draw, (320, 610), (760, 680))
    arrow(draw, (900, 610), (900, 680))
    arrow(draw, (1480, 610), (1040, 680))
    box(draw, (550, 680, 1250, 760), '候选路径池：去重并按统一特征表示', fill=MINT, outline=GREEN)
    arrow(draw, (900, 760), (900, 810))
    box(draw, (140, 810, 820, 950), '小样本特征校准', '8 个训练问题拟合逻辑回归\n语义 / 词法 / 实体重合 / 证据边际 → p(correct)')
    box(draw, (980, 810, 1660, 950), '对比式检索与证据核验', '真值三元组 vs 尾实体替换噪声\n检查每一跳是否存在有效支持')
    arrow(draw, (480, 950), (760, 1000))
    arrow(draw, (1320, 950), (1040, 1000))
    box(draw, (580, 995, 1220, 1070), '输出：答案 + 路径 + 证据；低置信度时拒答', fill=GREEN, outline=GREEN, title_color=WHITE)
    image.save(OUT / 'architecture.png', dpi=(220, 220))

def accuracy_chart():
    image = Image.new('RGB', (1800, 1050), BG)
    draw = ImageDraw.Draw(image)
    draw.text((90, 45), '不同推理方法的答案准确率与选择准确率', font=font(42, True), fill=INK)
    draw.text((90, 108), '22 个独立测试问题 × 3 个随机种子；误差线表示答案准确率的跨种子标准差', font=font(23), fill=MUTED)
    methods = RESULTS['methods']
    names = {'retrieval_only': '单步检索', 'astar_lexical': 'A*\n词法', 'mcts_semantic': 'MCTS\n语义', 'ga_semantic': 'GA\n语义', 'hybrid_no_ga': '混合\n无GA', 'hybrid_no_calibration': '混合\n无校准', 'hybrid_full': '完整\n混合框架'}
    left, top, right, bottom = (160, 220, 1710, 850)
    for tick in range(0, 101, 20):
        y = bottom - (bottom - top) * tick / 100
        draw.line((left, y, right, y), fill='#DCE2DD', width=2)
        draw.text((90, y - 15), f'{tick}%', font=font(20), fill=MUTED)
    group_width = (right - left) / len(methods)
    bar_width = 50
    for i, method in enumerate(methods):
        item = RESULTS['aggregated'][method]
        center = left + group_width * (i + 0.5)
        values = [item['answer_accuracy'] * 100, item['selective_accuracy'] * 100]
        colors = [GREEN, GREEN_LIGHT]
        for j, (value, color) in enumerate(zip(values, colors)):
            x = center + (-bar_width - 5 if j == 0 else 5)
            y = bottom - (bottom - top) * value / 100
            draw.rounded_rectangle((x, y, x + bar_width, bottom), radius=6, fill=color)
            if value > 0:
                draw.text((x - 2, y - 31), f'{value:.1f}', font=font(18, True), fill=INK)
        std = item['answer_accuracy_std'] * 100
        x_err = center - bar_width / 2 - 5
        y_err = bottom - (bottom - top) * min(100, values[0] + std) / 100
        y_err2 = bottom - (bottom - top) * max(0, values[0] - std) / 100
        draw.line((x_err, y_err, x_err, y_err2), fill=INK, width=2)
        draw.line((x_err - 7, y_err, x_err + 7, y_err), fill=INK, width=2)
        draw.line((x_err - 7, y_err2, x_err + 7, y_err2), fill=INK, width=2)
        centered(draw, (center - group_width / 2, 870, center + group_width / 2, 940), names[method], font(21, True), INK)
    draw.rounded_rectangle((1180, 140, 1210, 165), radius=4, fill=GREEN)
    draw.text((1220, 137), '答案准确率', font=font(21), fill=INK)
    draw.rounded_rectangle((1400, 140, 1430, 165), radius=4, fill=GREEN_LIGHT)
    draw.text((1440, 137), '选择准确率', font=font(21), fill=INK)
    draw.text((160, 990), '注：选择准确率 = 正确答案数 / 实际作答数；完整混合框架对 1 个低置信度问题拒答。', font=font(22), fill=MUTED)
    image.save(OUT / 'accuracy_comparison.png', dpi=(220, 220))

def case_figure():
    image = Image.new('RGB', (1800, 920), BG)
    draw = ImageDraw.Draw(image)
    draw.text((90, 45), '校准前后对照：Q08 的候选路径重排', font=font(42, True), fill=INK)
    draw.text((90, 110), '问题：MCTS 使用的搜索树属于哪种数据结构？', font=font(26), fill=MUTED)
    box(draw, (90, 190, 850, 340), '无校准：按原始语义分数排序', 'MCTS —使用→ UCB —属于→ 多臂老虎机方法\n预测：多臂老虎机方法（错误）', fill='#F5E8E4', outline='#C99288', title_color='#984B42')
    box(draw, (950, 190, 1710, 340), '完整框架：按校准概率排序', 'MCTS —使用→ 搜索树 —属于→ 图结构\n预测：图结构（正确，置信度 99.0%）', fill=MINT, outline=GREEN, title_color=GREEN_DARK)
    arrow(draw, (850, 265), (950, 265), color=AMBER)
    draw.text((90, 410), '两条路径都包含关系序列“使用 → 属于”，仅靠关系类型不能区分。', font=font(27, True), fill=INK)
    draw.text((90, 465), '校准器额外利用问题中显式出现的“搜索树”这一实体特征，同时核验逐跳证据，', font=font(25), fill=MUTED)
    draw.text((90, 510), '使正确路径概率升至 0.990，竞争路径降至 0.806。', font=font(25), fill=MUTED)
    box(draw, (90, 600, 540, 790), '关系语义', '两条候选均为\nuses + belongs_to', fill=WHITE)
    box(draw, (675, 600, 1125, 790), '实体重合', '正确候选中间节点\n“搜索树”出现在问题中', fill=WHITE)
    box(draw, (1260, 600, 1710, 790), '证据核验', '正确路径两跳均有\n真值三元组支持', fill=WHITE)
    image.save(OUT / 'case_q08.png', dpi=(220, 220))
if __name__ == '__main__':
    architecture()
    accuracy_chart()
    case_figure()
    print('\n'.join((str(p) for p in sorted(OUT.glob('*.png')))))
