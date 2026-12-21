from __future__ import annotations

import argparse
import csv
import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

from hybridkg.reasoner import HybridReasoner

METHODS = [
    'retrieval_only', 'astar_lexical', 'mcts_semantic', 'ga_semantic',
    'hybrid_no_ga', 'hybrid_no_calibration', 'hybrid_full',
]


def safe_std(values: list[float]) -> float:
    return statistics.stdev(values) if len(values) > 1 else 0.0


def evaluate_seed(reasoner: HybridReasoner, seed: int) -> tuple[list[dict], dict]:
    records = []
    for query in reasoner.queries:
        if query['split'] != 'test':
            continue
        for method in METHODS:
            result = reasoner.answer(query, method=method, seed=seed)
            answer_correct = bool(not result['abstained'] and result['answer'] == query['answer'])
            path = result.get('path')
            path_correct = bool(path and path['relations'] == query['gold_relations'] and result['answer'] == query['answer'])
            unsupported_prediction = bool(not result['abstained'] and result['answer'] and not result['supported'])
            records.append({
                'seed': seed, 'query_id': query['id'], 'question': query['question'], 'hops': query['hops'],
                'gold_answer': query['answer'], 'gold_relations': query['gold_relations'], 'method': method,
                'predicted_answer': result['answer'], 'answer_correct': answer_correct, 'path_correct': path_correct,
                'abstained': result['abstained'], 'supported': result['supported'],
                'unsupported_prediction': unsupported_prediction, 'confidence': result['confidence'],
                'expanded_nodes': result['expanded_nodes'], 'candidate_count': result['candidate_count'],
                'runtime_ms': result['runtime_ms'], 'predicted_relations': path['relations'] if path else [],
                'path_entities': path['entities'] if path else [],
            })
    summary = {}
    for method in METHODS:
        rows = [r for r in records if r['method'] == method]
        n = len(rows)
        answered = sum(not r['abstained'] for r in rows)
        summary[method] = {
            'answer_accuracy': sum(r['answer_correct'] for r in rows) / n,
            'selective_accuracy': sum(r['answer_correct'] for r in rows) / answered if answered else 0.0,
            'path_accuracy': sum(r['path_correct'] for r in rows) / n,
            'abstention_rate': sum(r['abstained'] for r in rows) / n,
            'unsupported_prediction_rate': sum(r['unsupported_prediction'] for r in rows) / n,
            'coverage': answered / n,
            'mean_confidence': sum(r['confidence'] for r in rows) / n,
            'mean_expanded_nodes': sum(r['expanded_nodes'] for r in rows) / n,
            'mean_runtime_ms': sum(r['runtime_ms'] for r in rows) / n,
            'query_count': n,
        }
    return records, summary


def aggregate(seed_summaries: list[dict]) -> dict:
    metrics = ['answer_accuracy', 'selective_accuracy', 'path_accuracy', 'abstention_rate',
               'unsupported_prediction_rate', 'coverage', 'mean_confidence', 'mean_expanded_nodes', 'mean_runtime_ms']
    aggregated = {}
    for method in METHODS:
        item = {}
        for metric in metrics:
            values = [summary[method][metric] for summary in seed_summaries]
            item[metric] = statistics.mean(values)
            item[f'{metric}_std'] = safe_std(values)
        item['query_count'] = seed_summaries[0][method]['query_count']
        aggregated[method] = item
    return aggregated


def main() -> None:
    parser = argparse.ArgumentParser(description='Run reproducible HybridKG experiments.')
    parser.add_argument('--seeds', nargs='+', type=int, default=[20261221, 42, 7])
    parser.add_argument('--output', default='experiments')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    data_dir = root / 'data'
    output_dir = root / args.output
    output_dir.mkdir(parents=True, exist_ok=True)
    reasoner = HybridReasoner(data_dir)
    calibrator = reasoner.fit_calibrator()
    (output_dir / 'calibrator.json').write_text(json.dumps(calibrator.to_dict(), ensure_ascii=False, indent=2), encoding='utf-8')
    all_records, seed_summaries = [], []
    for seed in args.seeds:
        records, summary = evaluate_seed(reasoner, seed)
        all_records.extend(records)
        seed_summaries.append(summary)
        print(f'seed={seed}: ' + ', '.join(f"{method}={summary[method]['answer_accuracy']:.3f}" for method in METHODS))
    aggregated = aggregate(seed_summaries)
    metadata = json.loads((data_dir / 'dataset_metadata.json').read_text(encoding='utf-8'))
    result = {
        'experiment': 'HybridKG reasoning comparison and ablation',
        'created_at_utc': datetime.now(timezone.utc).isoformat(), 'seeds': args.seeds,
        'repeat_count': len(args.seeds), 'dataset': metadata, 'methods': METHODS, 'aggregated': aggregated,
        'per_seed': {str(seed): summary for seed, summary in zip(args.seeds, seed_summaries)},
        'metric_definitions': {
            'answer_accuracy': '正确答案数 / 全部测试问题数；拒答计为未答对。',
            'selective_accuracy': '正确答案数 / 实际作答问题数，用于观察拒答后的作答可靠性。',
            'path_accuracy': '答案正确且关系序列与标注完全一致的问题数 / 全部测试问题数。',
            'abstention_rate': '拒答问题数 / 全部测试问题数。',
            'unsupported_prediction_rate': '输出无有效图谱或检索证据支持的答案数 / 全部测试问题数。',
            'coverage': '非拒答问题数 / 全部测试问题数。',
            'mean_expanded_nodes': '每次查询的搜索扩展或基因组评估次数均值，跨方法仅作实现级效率参考。',
            'mean_runtime_ms': '本机单线程 Python 运行的墙钟时间均值，不含模型训练。',
        },
        'reproducibility': {
            'calibrator_train_query_ids': calibrator.train_queries, 'calibrator_train_rows': calibrator.train_rows,
            'calibrator_positive_rows': calibrator.train_positive_rows, 'python_standard_library_only': True,
            'online_llm_call_during_experiment': False,
        },
    }
    (output_dir / 'results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    (output_dir / 'predictions.json').write_text(json.dumps(all_records, ensure_ascii=False, indent=2), encoding='utf-8')
    with (output_dir / 'summary.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        fields = ['method', 'answer_accuracy', 'answer_accuracy_std', 'selective_accuracy', 'selective_accuracy_std',
                  'path_accuracy', 'path_accuracy_std', 'abstention_rate', 'unsupported_prediction_rate',
                  'coverage', 'mean_expanded_nodes', 'mean_runtime_ms']
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for method in METHODS:
            writer.writerow({'method': method, **{key: aggregated[method][key] for key in fields if key != 'method'}})
    with (output_dir / 'predictions.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        fields = list(all_records[0])
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_records)
    print(json.dumps(aggregated, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
