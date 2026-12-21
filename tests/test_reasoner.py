from __future__ import annotations

import unittest
from pathlib import Path
from hybridkg.reasoner import HybridReasoner, astar_search

ROOT = Path(__file__).resolve().parents[1]


class HybridKGTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.reasoner = HybridReasoner(ROOT / 'data')
        cls.calibrator = cls.reasoner.fit_calibrator()

    def test_dataset_integrity(self) -> None:
        self.assertEqual(len(self.reasoner.queries), 30)
        self.assertEqual(sum(q['split'] == 'train' for q in self.reasoner.queries), 8)
        self.assertEqual(sum(q['split'] == 'test' for q in self.reasoner.queries), 22)
        for query in self.reasoner.queries:
            paths = self.reasoner.graph.enumerate_paths(query['start'], query['hops'])
            matching = [c for c in paths if c.relations == query['gold_relations'] and c.answer == query['answer']]
            self.assertTrue(matching, query['id'])
            self.assertEqual(len(matching[0].triples), query['hops'], query['id'])

    def test_gold_path_is_enumerable(self) -> None:
        for query in self.reasoner.queries:
            paths = self.reasoner.graph.enumerate_paths(query['start'], query['hops'])
            keys = {(tuple(c.relations), c.answer) for c in paths}
            self.assertIn((tuple(query['gold_relations']), query['answer']), keys, query['id'])

    def test_calibrator_uses_only_train_queries(self) -> None:
        self.assertEqual(len(self.calibrator.train_queries), 8)
        self.assertEqual(self.calibrator.train_positive_rows, 8)
        for qid in self.calibrator.train_queries:
            self.assertEqual(self.reasoner.query_by_id[qid]['split'], 'train')

    def test_astar_deterministic(self) -> None:
        query = self.reasoner.query_by_id['q18']
        score_fn = self.reasoner.scorer.function(query, 'combined')
        first, _ = astar_search(self.reasoner.graph, query, score_fn)
        second, _ = astar_search(self.reasoner.graph, query, score_fn)
        self.assertEqual([c.key for c in first], [c.key for c in second])

    def test_answer_contract_and_support(self) -> None:
        query = self.reasoner.query_by_id['q18']
        for method in ['retrieval_only', 'astar_lexical', 'mcts_semantic', 'ga_semantic', 'hybrid_full']:
            result = self.reasoner.answer(query, method=method, seed=42)
            self.assertIn('answer', result)
            self.assertIn('supported', result)
            self.assertIn('runtime_ms', result)
            if method != 'retrieval_only' and result['answer']:
                self.assertTrue(result['supported'])
                self.assertEqual(len(result['path']['entities']), query['hops'] + 1)

    def test_full_reasoner_returns_verified_evidence(self) -> None:
        query = self.reasoner.query_by_id['q18']
        result = self.reasoner.answer(query, method='hybrid_full', seed=42)
        self.assertTrue(result['path'])
        self.assertEqual(len(result['verified_evidence']), query['hops'])
        for evidence in result['verified_evidence']:
            self.assertTrue(evidence['valid'])

    def test_genetic_search_handles_single_valid_genome(self) -> None:
        query = self.reasoner.query_by_id['q13']
        result = self.reasoner.answer(query, method='ga_semantic', seed=42)
        self.assertEqual(result['answer'], '自注意力')
        self.assertGreater(result['expanded_nodes'], 0)


if __name__ == '__main__':
    unittest.main()
