from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
DATA.mkdir(exist_ok=True)

RELATIONS = {
    'proposed_by': {'name': '提出者', 'description': '某方法、模型或理论的提出者或主要作者', 'aliases': ['谁提出', '作者', '提出人']},
    'published_in': {'name': '发表于', 'description': '论文或方法正式发表的会议、期刊或出版物', 'aliases': ['发表', '出版', '会议']},
    'uses': {'name': '使用', 'description': '方法运行或建模过程中直接采用的技术、机制或工具', 'aliases': ['采用', '利用', '借助']},
    'depends_on': {'name': '依赖', 'description': '实现某技术所需的基础概念、表示或先决条件', 'aliases': ['依靠', '需要', '基础']},
    'belongs_to': {'name': '属于', 'description': '实体所属的技术类别、研究范式或上位概念', 'aliases': ['归属', '类别', '范式', '哪种']},
    'applied_to': {'name': '应用于', 'description': '技术或方法的典型应用任务与使用场景', 'aliases': ['用于', '应用', '场景', '任务']},
    'combines': {'name': '结合', 'description': '一个框架显式组合的模块、模型或技术', 'aliases': ['融合', '组合', '集成']},
    'includes': {'name': '包含', 'description': '整体结构中包含的组成部分、算子或要素', 'aliases': ['含有', '组成', '构成']},
    'mitigates': {'name': '缓解', 'description': '方法针对并减轻的风险、缺陷或问题', 'aliases': ['减轻', '抑制', '解决']},
    'evaluated_by': {'name': '评价指标', 'description': '衡量方法性能或结果质量所使用的指标', 'aliases': ['评估', '度量', '指标']},
}

TRIPLES = [
    ('知识图谱', 'depends_on', '知识表示', '知识图谱以结构化知识表示为基础'),
    ('知识表示', 'belongs_to', '符号智能', '知识表示是符号人工智能的重要基础'),
    ('知识图谱', 'uses', '图结构', '知识图谱以节点和边组织实体及关系'),
    ('图结构', 'applied_to', '多跳问答', '图结构支持沿多条边进行多跳问答'),
    ('知识图谱', 'applied_to', '多跳问答', '知识图谱可用于多跳知识问答'),
    ('多跳问答', 'depends_on', '路径搜索', '多跳问答需要在候选路径中搜索答案'),
    ('路径搜索', 'evaluated_by', '路径准确率', '路径准确率用于衡量推理路径是否正确'),
    ('知识图谱', 'includes', '关系三元组', '知识图谱通常由头实体、关系和尾实体组成三元组'),
    ('关系三元组', 'belongs_to', '结构化数据', '关系三元组是一种结构化数据'),
    ('TransE', 'belongs_to', '知识图谱嵌入', 'TransE 是经典知识图谱嵌入模型'),
    ('知识图谱嵌入', 'depends_on', '向量表示', '知识图谱嵌入将实体和关系映射为向量'),
    ('TransE', 'proposed_by', 'Bordes 等', 'TransE 由 Bordes 等提出'),
    ('TransE', 'published_in', 'NeurIPS 2013', 'TransE 论文发表于 NeurIPS 2013'),
    ('NeurIPS 2013', 'belongs_to', '机器学习会议', 'NeurIPS 是机器学习领域学术会议'),
    ('向量表示', 'applied_to', '语义检索', '向量表示可支持语义相似度检索'),
    ('A*', 'uses', '启发函数', 'A* 使用启发函数估计后续搜索代价'),
    ('启发函数', 'belongs_to', '启发式信息', '启发函数提供问题相关的启发式信息'),
    ('A*', 'belongs_to', '启发式搜索', 'A* 是经典启发式图搜索算法'),
    ('启发式搜索', 'applied_to', '路径规划', '启发式搜索可用于路径规划'),
    ('A*', 'proposed_by', 'Hart 等', 'A* 的形式化基础由 Hart、Nilsson 和 Raphael 等建立'),
    ('MCTS', 'uses', 'UCB', 'MCTS 的 UCT 形式使用 UCB 平衡探索与利用'),
    ('UCB', 'belongs_to', '多臂老虎机方法', 'UCB 是多臂老虎机问题的经典方法'),
    ('MCTS', 'belongs_to', '启发式搜索', 'MCTS 可视为由采样引导的启发式搜索'),
    ('启发式搜索', 'applied_to', '游戏智能', '启发式搜索广泛应用于游戏决策'),
    ('MCTS', 'uses', '搜索树', 'MCTS 在选择、扩展和回传过程中维护搜索树'),
    ('搜索树', 'belongs_to', '图结构', '搜索树是图结构的一种组织形式'),
    ('遗传算法', 'proposed_by', 'Holland', '遗传算法的早期系统化工作由 Holland 开展'),
    ('遗传算法', 'belongs_to', '进化计算', '遗传算法属于进化计算'),
    ('进化计算', 'applied_to', '全局优化', '进化计算适用于复杂空间的全局优化'),
    ('遗传算法', 'includes', '选择算子', '选择算子保留适应度较高的候选'),
    ('选择算子', 'belongs_to', '进化算子', '选择是遗传算法的基本进化算子'),
    ('遗传算法', 'includes', '交叉算子', '交叉算子组合不同个体的基因'),
    ('交叉算子', 'belongs_to', '进化算子', '交叉是遗传算法的基本进化算子'),
    ('遗传算法', 'includes', '变异算子', '变异算子维持种群多样性'),
    ('变异算子', 'belongs_to', '进化算子', '变异是遗传算法的基本进化算子'),
    ('RAG', 'proposed_by', 'Lewis 等', 'RAG 由 Lewis 等系统化提出'),
    ('RAG', 'published_in', 'NeurIPS 2020', 'RAG 论文发表于 NeurIPS 2020'),
    ('NeurIPS 2020', 'belongs_to', '机器学习会议', 'NeurIPS 是机器学习领域学术会议'),
    ('RAG', 'combines', '信息检索', 'RAG 将非参数检索与参数化生成结合'),
    ('RAG', 'combines', '生成模型', 'RAG 使用生成模型根据检索内容作答'),
    ('信息检索', 'applied_to', '开放域问答', '信息检索是开放域问答的重要组成'),
    ('RAG', 'applied_to', '知识密集型任务', 'RAG 面向知识密集型自然语言处理任务'),
    ('知识密集型任务', 'depends_on', '外部知识', '知识密集型任务通常需要可访问的外部知识'),
    ('BERT', 'proposed_by', 'Devlin 等', 'BERT 由 Devlin 等提出'),
    ('BERT', 'published_in', 'NAACL 2019', 'BERT 论文发表于 NAACL 2019'),
    ('NAACL 2019', 'belongs_to', '计算语言学会议', 'NAACL 是计算语言学领域学术会议'),
    ('BERT', 'uses', 'Transformer', 'BERT 使用 Transformer 编码器'),
    ('Transformer', 'uses', '自注意力', 'Transformer 的核心机制是自注意力'),
    ('Transformer', 'proposed_by', 'Vaswani 等', 'Transformer 由 Vaswani 等提出'),
    ('Transformer', 'belongs_to', '神经网络架构', 'Transformer 是一种神经网络架构'),
    ('神经网络架构', 'applied_to', '自然语言处理', '多种神经网络架构应用于自然语言处理'),
    ('ResNet', 'proposed_by', '何恺明等', 'ResNet 由何恺明等提出'),
    ('ResNet', 'published_in', 'CVPR 2016', 'ResNet 论文发表于 CVPR 2016'),
    ('CVPR 2016', 'belongs_to', '计算机视觉会议', 'CVPR 是计算机视觉领域学术会议'),
    ('ResNet', 'uses', '残差连接', 'ResNet 通过残差连接改善深层网络训练'),
    ('残差连接', 'mitigates', '网络退化', '残差学习用于缓解深层网络退化问题'),
    ('ResNet', 'applied_to', '图像分类', 'ResNet 被用于图像分类'),
    ('图像分类', 'depends_on', '视觉特征', '图像分类依赖有效视觉特征'),
    ('YOLO', 'proposed_by', 'Redmon 等', 'YOLO 由 Redmon 等提出'),
    ('YOLO', 'belongs_to', '单阶段检测器', 'YOLO 是单阶段目标检测器'),
    ('单阶段检测器', 'applied_to', '实时目标检测', '单阶段检测器适合实时目标检测'),
    ('YOLO', 'applied_to', '目标检测', 'YOLO 面向目标检测任务'),
    ('目标检测', 'evaluated_by', 'mAP', '目标检测通常使用 mAP 等指标评估'),
    ('ID3', 'proposed_by', 'Quinlan', 'ID3 决策树算法由 Quinlan 提出'),
    ('ID3', 'uses', '信息增益', 'ID3 使用信息增益选择划分属性'),
    ('信息增益', 'depends_on', '信息熵', '信息增益根据划分前后的信息熵变化计算'),
    ('信息熵', 'proposed_by', 'Shannon', '信息熵概念源于 Shannon 的信息论工作'),
    ('ID3', 'belongs_to', '决策树', 'ID3 是决策树学习算法'),
    ('决策树', 'belongs_to', '监督学习', '决策树分类属于监督学习'),
    ('SVM', 'uses', '核函数', 'SVM 可通过核函数处理非线性划分'),
    ('核函数', 'belongs_to', '非线性建模工具', '核方法是常见的非线性建模工具'),
    ('SVM', 'uses', '最大间隔', 'SVM 以最大间隔原则构造分类边界'),
    ('最大间隔', 'belongs_to', '统计学习原则', '最大间隔是统计学习中的重要原则'),
    ('KMeans', 'uses', '欧氏距离', '常见 KMeans 实现使用欧氏距离分配样本'),
    ('欧氏距离', 'belongs_to', '距离度量', '欧氏距离是一种距离度量'),
    ('KMeans', 'belongs_to', '无监督学习', 'KMeans 属于无监督聚类方法'),
    ('无监督学习', 'applied_to', '聚类分析', '无监督学习可用于聚类分析'),
    ('Q学习', 'uses', '时序差分', 'Q学习使用时序差分更新动作价值'),
    ('时序差分', 'belongs_to', '强化学习方法', '时序差分是强化学习方法'),
    ('Q学习', 'belongs_to', '强化学习', 'Q学习属于无模型强化学习'),
    ('强化学习', 'uses', '马尔可夫决策过程', '强化学习通常以马尔可夫决策过程建模环境'),
    ('马尔可夫决策过程', 'includes', '奖励函数', '马尔可夫决策过程包含奖励函数'),
    ('奖励函数', 'belongs_to', '决策建模要素', '奖励函数是序贯决策建模的重要要素'),
    ('监督对比学习', 'proposed_by', 'Khosla 等', '监督对比学习由 Khosla 等提出'),
    ('监督对比学习', 'uses', '同类正样本', '监督对比学习将同类样本视为正样本'),
    ('同类正样本', 'belongs_to', '对比监督信号', '同类正样本构成对比学习的监督信号'),
    ('温度缩放', 'proposed_by', 'Guo 等', 'Guo 等系统研究了现代神经网络校准与温度缩放'),
    ('温度缩放', 'applied_to', '置信度校准', '温度缩放是常用的置信度校准方法'),
    ('置信度校准', 'uses', '概率分数', '置信度校准调整模型输出的概率分数'),
    ('概率分数', 'belongs_to', '不确定性信息', '概率分数提供预测的不确定性信息'),
    ('对比式检索', 'uses', '难负样本', '对比式检索利用难负样本提高证据区分能力'),
    ('难负样本', 'belongs_to', '干扰证据', '难负样本是与正确证据相似的干扰证据'),
    ('证据核验', 'mitigates', '生成幻觉', '核验外部证据可减少无依据的生成内容'),
    ('生成幻觉', 'belongs_to', '事实性风险', '生成幻觉属于事实性风险'),
    ('证据核验', 'uses', '关系三元组', '证据核验可检查答案是否有关系三元组支持'),
    ('对比式检索', 'applied_to', '幻觉抑制', '正负证据对比可用于幻觉抑制'),
]

ENTITIES = {}
for s, r, o, evidence in TRIPLES:
    ENTITIES.setdefault(s, {'name': s})
    ENTITIES.setdefault(o, {'name': o})

kg = {
    'name': '人工智能课程多跳推理教学知识图谱', 'version': '1.0',
    'description': '围绕人工智能课程经典方法构建的小规模教学图谱。所有检索噪声与真值图谱分离存储。',
    'relations': RELATIONS, 'entities': ENTITIES,
    'triples': [{'id': f't{i:03d}', 's': s, 'r': r, 'o': o, 'evidence': evidence, 'weight': 1.0}
                for i, (s, r, o, evidence) in enumerate(TRIPLES, 1)],
}

QUESTIONS = [
    ('q01', '知识图谱所依赖的知识表示属于哪种人工智能范式？', '知识图谱', ['depends_on', 'belongs_to'], '符号智能', ['depends_on', 'belongs_to']),
    ('q02', '知识图谱使用的图结构可以应用于哪类问答任务？', '知识图谱', ['uses', 'applied_to'], '多跳问答', ['uses', 'applied_to']),
    ('q03', 'TransE 所属的知识图谱嵌入依赖哪种表示？', 'TransE', ['belongs_to', 'depends_on'], '向量表示', ['belongs_to', 'depends_on']),
    ('q04', 'TransE 发表的 NeurIPS 2013 属于哪类学术会议？', 'TransE', ['published_in', 'belongs_to'], '机器学习会议', ['published_in', 'belongs_to']),
    ('q05', 'A* 使用的启发函数属于哪类信息？', 'A*', ['uses', 'belongs_to'], '启发式信息', ['uses', 'belongs_to']),
    ('q06', 'A* 所属的启发式搜索可以应用于什么规划任务？', 'A*', ['belongs_to', 'applied_to'], '路径规划', ['belongs_to', 'applied_to']),
    ('q07', 'MCTS 使用的 UCB 属于哪类方法？', 'MCTS', ['uses', 'belongs_to'], '多臂老虎机方法', ['uses', 'belongs_to']),
    ('q08', 'MCTS 使用的搜索树属于哪种数据结构？', 'MCTS', ['uses', 'belongs_to'], '图结构', ['uses', 'belongs_to']),
    ('q09', '遗传算法所属的进化计算可应用于哪类优化？', '遗传算法', ['belongs_to', 'applied_to'], '全局优化', ['belongs_to', 'applied_to']),
    ('q10', '遗传算法包含的选择算子属于哪类算子？', '遗传算法', ['includes', 'belongs_to'], '进化算子', ['includes', 'belongs_to']),
    ('q11', 'RAG 结合的信息检索可以应用于哪类问答？', 'RAG', ['combines', 'applied_to'], '开放域问答', ['combines', 'applied_to']),
    ('q12', 'RAG 应用的知识密集型任务依赖什么知识来源？', 'RAG', ['applied_to', 'depends_on'], '外部知识', ['applied_to', 'depends_on']),
    ('q13', 'BERT 使用的 Transformer 使用什么核心机制？', 'BERT', ['uses', 'uses'], '自注意力', ['uses']),
    ('q14', 'BERT 发表的 NAACL 2019 属于哪类会议？', 'BERT', ['published_in', 'belongs_to'], '计算语言学会议', ['published_in', 'belongs_to']),
    ('q15', 'ResNet 使用的残差连接可以缓解什么问题？', 'ResNet', ['uses', 'mitigates'], '网络退化', ['uses', 'mitigates']),
    ('q16', 'ResNet 发表的 CVPR 2016 属于哪类会议？', 'ResNet', ['published_in', 'belongs_to'], '计算机视觉会议', ['published_in', 'belongs_to']),
    ('q17', 'YOLO 所属的单阶段检测器适合什么应用？', 'YOLO', ['belongs_to', 'applied_to'], '实时目标检测', ['belongs_to', 'applied_to']),
    ('q18', 'ID3 使用的信息增益依赖哪个信息量？', 'ID3', ['uses', 'depends_on'], '信息熵', ['uses', 'depends_on']),
    ('q19', 'ID3 所属的决策树属于哪种学习方式？', 'ID3', ['belongs_to', 'belongs_to'], '监督学习', ['belongs_to']),
    ('q20', 'SVM 使用的核函数属于哪类建模工具？', 'SVM', ['uses', 'belongs_to'], '非线性建模工具', ['uses', 'belongs_to']),
    ('q21', 'KMeans 使用的欧氏距离属于什么度量？', 'KMeans', ['uses', 'belongs_to'], '距离度量', ['uses', 'belongs_to']),
    ('q22', 'Q学习所属的强化学习使用的马尔可夫决策过程包含什么函数？', 'Q学习', ['belongs_to', 'uses', 'includes'], '奖励函数', ['belongs_to', 'uses', 'includes']),
    ('q23', '监督对比学习使用的同类正样本属于什么监督信号？', '监督对比学习', ['uses', 'belongs_to'], '对比监督信号', ['uses', 'belongs_to']),
    ('q24', '温度缩放应用的置信度校准使用什么分数？', '温度缩放', ['applied_to', 'uses'], '概率分数', ['applied_to', 'uses']),
    ('q25', '对比式检索使用的难负样本属于哪类证据？', '对比式检索', ['uses', 'belongs_to'], '干扰证据', ['uses', 'belongs_to']),
    ('q26', '证据核验缓解的生成幻觉属于哪类风险？', '证据核验', ['mitigates', 'belongs_to'], '事实性风险', ['mitigates', 'belongs_to']),
    ('q27', 'Q学习使用的时序差分属于哪类学习方法？', 'Q学习', ['uses', 'belongs_to'], '强化学习方法', ['uses', 'belongs_to']),
    ('q28', 'RAG 发表的 NeurIPS 2020 属于哪类会议？', 'RAG', ['published_in', 'belongs_to'], '机器学习会议', ['published_in', 'belongs_to']),
    ('q29', 'KMeans 所属的无监督学习可以应用于什么分析？', 'KMeans', ['belongs_to', 'applied_to'], '聚类分析', ['belongs_to', 'applied_to']),
    ('q30', '知识图谱包含的关系三元组属于哪类数据？', '知识图谱', ['includes', 'belongs_to'], '结构化数据', ['includes', 'belongs_to']),
]

TRAIN_IDS = {'q01', 'q04', 'q06', 'q09', 'q12', 'q15', 'q18', 'q24'}
queries = []
for qid, question, start, path, answer, salient in QUESTIONS:
    relation_scores = {rid: 0.06 for rid in RELATIONS}
    for rank, rid in enumerate(salient):
        relation_scores[rid] = max(relation_scores[rid], 0.97 - 0.04 * rank)
    for rid in RELATIONS:
        if rid not in salient:
            if rid == 'uses' and ('使用' not in question):
                relation_scores[rid] = 0.18
            elif rid == 'applied_to' and ('应用' not in question and '用于' not in question):
                relation_scores[rid] = 0.15
            elif rid == 'belongs_to' and not any(w in question for w in ['属于', '哪种', '哪类']):
                relation_scores[rid] = 0.16
            elif rid == 'proposed_by' and '提出' not in question:
                relation_scores[rid] = 0.08
    queries.append({
        'id': qid, 'question': question, 'start': start, 'gold_relations': path, 'answer': answer,
        'hops': len(path), 'split': 'train' if qid in TRAIN_IDS else 'test', 'relation_scores': relation_scores,
        'prior_provenance': 'LLM-offline-relation-semantic-prior; no answer or path-order field',
    })

rng = random.Random(20261221)
objects = sorted({t['o'] for t in kg['triples']})
docs = []
for t in kg['triples']:
    positive_text = f"{t['s']} {RELATIONS[t['r']]['name']} {t['o']}。{t['evidence']}"
    docs.append({'id': f"pos_{t['id']}", 'triple_id': t['id'], 's': t['s'], 'r': t['r'], 'o': t['o'],
                 'text': positive_text, 'valid': True, 'retrieval_bias': 1.0})
    wrong = rng.choice([x for x in objects if x != t['o']])
    negative_text = f"{t['s']} {RELATIONS[t['r']]['name']} {wrong}。该片段为检索压力测试注入的尾实体替换噪声。"
    docs.append({'id': f"neg_{t['id']}", 'triple_id': None, 's': t['s'], 'r': t['r'], 'o': wrong,
                 'text': negative_text, 'valid': False, 'corruption_of': t['id'], 'retrieval_bias': 1.03})

metadata = {
    'dataset_type': 'self-built teaching dataset', 'entity_count': len(ENTITIES), 'triple_count': len(kg['triples']),
    'query_count': len(queries), 'train_count': sum(q['split'] == 'train' for q in queries),
    'test_count': sum(q['split'] == 'test' for q in queries),
    'two_hop_count': sum(q['hops'] == 2 for q in queries), 'three_hop_count': sum(q['hops'] == 3 for q in queries),
    'retrieval_document_count': len(docs), 'negative_document_count': sum(not d['valid'] for d in docs), 'seed': 20261221,
    'limitations': ['领域与规模有限，不能替代公开大规模知识图谱基准。',
                    '关系语义先验为离线缓存，不评估在线大模型调用的延迟和泛化。',
                    '问题采用明确中文模板，主要用于算法对照与系统演示。'],
}

(DATA / 'kg.json').write_text(json.dumps(kg, ensure_ascii=False, indent=2), encoding='utf-8')
(DATA / 'queries.json').write_text(json.dumps(queries, ensure_ascii=False, indent=2), encoding='utf-8')
(DATA / 'retrieval_docs.json').write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding='utf-8')
(DATA / 'dataset_metadata.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(metadata, ensure_ascii=False, indent=2))
