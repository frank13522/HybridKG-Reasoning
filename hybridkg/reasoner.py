from __future__ import annotations
import heapq
import json
import math
import random
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

@dataclass(frozen=True)
class Triple:
    id: str
    s: str
    r: str
    o: str
    evidence: str
    weight: float = 1.0

@dataclass
class Candidate:
    triples: tuple[Triple, ...]
    features: dict[str, float] = field(default_factory=dict)
    raw_score: float = 0.0
    probability: float = 0.0

    @property
    def key(self) -> tuple[str, ...]:
        return tuple((t.id for t in self.triples))

    @property
    def relations(self) -> list[str]:
        return [t.r for t in self.triples]

    @property
    def answer(self) -> str:
        return self.triples[-1].o if self.triples else ''

    @property
    def entities(self) -> list[str]:
        if not self.triples:
            return []
        return [self.triples[0].s] + [t.o for t in self.triples]

    def to_dict(self) -> dict:
        return {'triple_ids': list(self.key), 'entities': self.entities, 'relations': self.relations, 'answer': self.answer, 'raw_score': round(self.raw_score, 6), 'probability': round(self.probability, 6), 'features': {k: round(v, 6) for k, v in self.features.items()}, 'evidence': [{'id': t.id, 's': t.s, 'r': t.r, 'o': t.o, 'text': t.evidence} for t in self.triples]}

class KnowledgeGraph:

    def __init__(self, payload: dict):
        self.name = payload['name']
        self.relations = payload['relations']
        self.entities = payload['entities']
        self.triples = [Triple(**item) for item in payload['triples']]
        self.by_id = {t.id: t for t in self.triples}
        self.outgoing: dict[str, list[Triple]] = defaultdict(list)
        for triple in self.triples:
            self.outgoing[triple.s].append(triple)
        for values in self.outgoing.values():
            values.sort(key=lambda t: t.id)
        self.valid_keys = {(t.s, t.r, t.o) for t in self.triples}

    def actions(self, entity: str, visited: set[str]) -> list[Triple]:
        return [t for t in self.outgoing.get(entity, []) if t.o not in visited]

    def enumerate_paths(self, start: str, hops: int, max_paths: int=10000) -> list[Candidate]:
        results: list[Candidate] = []

        def visit(entity: str, prefix: list[Triple], visited: set[str]) -> None:
            if len(results) >= max_paths:
                return
            if len(prefix) == hops:
                results.append(Candidate(tuple(prefix)))
                return
            for triple in self.actions(entity, visited):
                visited.add(triple.o)
                prefix.append(triple)
                visit(triple.o, prefix, visited)
                prefix.pop()
                visited.remove(triple.o)
        visit(start, [], {start})
        return results

    def decode_relations(self, start: str, relations: Iterable[str]) -> Optional[Candidate]:
        entity = start
        visited = {start}
        triples = []
        for relation in relations:
            options = [t for t in self.actions(entity, visited) if t.r == relation]
            if not options:
                return None
            triple = sorted(options, key=lambda t: (-t.weight, t.id))[0]
            triples.append(triple)
            entity = triple.o
            visited.add(entity)
        return Candidate(tuple(triples))

def char_ngrams(text: str, n: int=2) -> set[str]:
    compact = ''.join((ch for ch in text if not ch.isspace()))
    if len(compact) < n:
        return {compact} if compact else set()
    return {compact[i:i + n] for i in range(len(compact) - n + 1)}

def dice(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return 2.0 * len(a & b) / (len(a) + len(b))

class SemanticScorer:

    def __init__(self, relations: dict):
        self.relations = relations
        self._lex_cache: dict[tuple[str, str], float] = {}

    def lexical(self, query: dict, relation: str) -> float:
        cache_key = (query['id'], relation)
        if cache_key in self._lex_cache:
            return self._lex_cache[cache_key]
        question = query['question']
        info = self.relations[relation]
        labels = [info['name']] + info.get('aliases', [])
        exact = max((1.0 if label in question else 0.0 for label in labels))
        qgrams = char_ngrams(question)
        similarity = max((dice(qgrams, char_ngrams(label)) for label in labels))
        score = max(exact, min(0.88, similarity * 1.35))
        self._lex_cache[cache_key] = score
        return score

    def semantic(self, query: dict, relation: str) -> float:
        return float(query.get('relation_scores', {}).get(relation, 0.05))

    def combined(self, query: dict, relation: str) -> float:
        return 0.68 * self.semantic(query, relation) + 0.32 * self.lexical(query, relation)

    def function(self, query: dict, mode: str) -> Callable[[str], float]:
        if mode == 'lexical':
            return lambda relation: self.lexical(query, relation)
        if mode == 'semantic':
            return lambda relation: self.semantic(query, relation)
        if mode == 'combined':
            return lambda relation: self.combined(query, relation)
        raise ValueError(f'Unknown score mode: {mode}')
ScoreFunction = Callable[[str], float]

def candidate_score(candidate: Candidate, score_fn: ScoreFunction) -> float:
    if not candidate.triples:
        return 0.0
    relation_part = sum((score_fn(t.r) for t in candidate.triples)) / len(candidate.triples)
    graph_part = sum((t.weight for t in candidate.triples)) / len(candidate.triples)
    return 0.96 * relation_part + 0.04 * graph_part

def astar_search(graph: KnowledgeGraph, query: dict, score_fn: ScoreFunction, top_k: int=6, max_expansions: int=3000) -> tuple[list[Candidate], int]:
    start = query['start']
    hops = query['hops']
    max_relation_score = max((score_fn(rid) for rid in graph.relations))
    min_future_cost = max(0.0, 1.0 - max_relation_score)
    queue = []
    counter = 0
    heapq.heappush(queue, (hops * min_future_cost, 0.0, counter, ()))
    completed: dict[tuple[str, ...], Candidate] = {}
    expansions = 0
    while queue and len(completed) < top_k and (expansions < max_expansions):
        _, cost, _, prefix = heapq.heappop(queue)
        depth = len(prefix)
        entity = prefix[-1].o if prefix else start
        if depth == hops:
            candidate = Candidate(prefix)
            candidate.raw_score = candidate_score(candidate, score_fn)
            completed[candidate.key] = candidate
            continue
        visited = {start} | {t.o for t in prefix}
        actions = graph.actions(entity, visited)
        if not actions:
            continue
        expansions += 1
        for triple in actions:
            new_prefix = prefix + (triple,)
            new_cost = cost + (1.0 - score_fn(triple.r))
            remaining = hops - len(new_prefix)
            heuristic = remaining * min_future_cost
            counter += 1
            heapq.heappush(queue, (new_cost + heuristic, new_cost, counter, new_prefix))
    return (sorted(completed.values(), key=lambda c: c.raw_score, reverse=True), expansions)

@dataclass
class MCTSNode:
    prefix: tuple[Triple, ...]
    parent: Optional['MCTSNode'] = None
    untried: list[Triple] = field(default_factory=list)
    children: list['MCTSNode'] = field(default_factory=list)
    visits: int = 0
    value: float = 0.0

def mcts_search(graph: KnowledgeGraph, query: dict, score_fn: ScoreFunction, top_k: int=6, iterations: int=100, seed: int=20261221) -> tuple[list[Candidate], int]:
    rng = random.Random(seed)
    start = query['start']
    hops = query['hops']
    root = MCTSNode(())
    root.untried = list(graph.actions(start, {start}))
    completed: dict[tuple[str, ...], Candidate] = {}
    expansions = 0

    def rollout(prefix: tuple[Triple, ...]) -> tuple[float, Optional[Candidate]]:
        current = list(prefix)
        entity = current[-1].o if current else start
        visited = {start} | {t.o for t in current}
        while len(current) < hops:
            actions = graph.actions(entity, visited)
            if not actions:
                return (0.0, None)
            weights = [math.exp(score_fn(t.r) * 5.0) for t in actions]
            triple = rng.choices(actions, weights=weights, k=1)[0]
            current.append(triple)
            visited.add(triple.o)
            entity = triple.o
        candidate = Candidate(tuple(current))
        candidate.raw_score = candidate_score(candidate, score_fn)
        completed[candidate.key] = candidate
        return (candidate.raw_score, candidate)
    for _ in range(iterations):
        node = root
        trajectory = [node]
        while len(node.prefix) < hops and (not node.untried) and node.children:
            parent_visits = max(1, node.visits)
            node = max(node.children, key=lambda child: (child.value / child.visits if child.visits else 0.0) + 1.15 * math.sqrt(math.log(parent_visits + 1) / max(1, child.visits)))
            trajectory.append(node)
        if len(node.prefix) < hops and node.untried:
            weights = [math.exp(score_fn(t.r) * 4.0) for t in node.untried]
            chosen = rng.choices(node.untried, weights=weights, k=1)[0]
            node.untried.remove(chosen)
            child = MCTSNode(node.prefix + (chosen,), parent=node)
            entity = chosen.o
            visited = {start} | {t.o for t in child.prefix}
            if len(child.prefix) < hops:
                child.untried = list(graph.actions(entity, visited))
            node.children.append(child)
            node = child
            trajectory.append(node)
            expansions += 1
        reward, _ = rollout(node.prefix)
        for item in trajectory:
            item.visits += 1
            item.value += reward
    return (sorted(completed.values(), key=lambda c: c.raw_score, reverse=True)[:top_k], expansions)

def genetic_search(graph: KnowledgeGraph, query: dict, score_fn: ScoreFunction, seed_candidates: list[Candidate] | None=None, top_k: int=6, population_size: int=18, generations: int=14, seed: int=20261221) -> tuple[list[Candidate], int]:
    rng = random.Random(seed)
    start = query['start']
    hops = query['hops']
    relation_ids = list(graph.relations)
    evaluated: dict[tuple[str, ...], Candidate] = {}
    genome_cache: dict[tuple[str, ...], tuple[float, Optional[Candidate], tuple[str, ...]]] = {}

    def random_valid_genome() -> tuple[str, ...]:
        entity = start
        visited = {start}
        genes = []
        for _ in range(hops):
            actions = graph.actions(entity, visited)
            if not actions:
                return tuple((rng.choice(relation_ids) for _ in range(hops)))
            weights = [math.exp(score_fn(t.r) * 2.5) for t in actions]
            triple = rng.choices(actions, weights=weights, k=1)[0]
            genes.append(triple.r)
            entity = triple.o
            visited.add(entity)
        return tuple(genes)

    def evaluate(genome: tuple[str, ...]) -> tuple[float, Optional[Candidate], tuple[str, ...]]:
        if genome in genome_cache:
            return genome_cache[genome]
        entity = start
        visited = {start}
        triples = []
        repaired = []
        for depth in range(hops):
            actions = graph.actions(entity, visited)
            if not actions:
                return (0.0, None, tuple(repaired))
            options = [t for t in actions if t.r == genome[depth]]
            if options:
                relation = genome[depth]
            else:
                available = sorted({t.r for t in actions})
                weights = [math.exp(score_fn(r) * 3.0) for r in available]
                relation = rng.choices(available, weights=weights, k=1)[0]
                options = [t for t in actions if t.r == relation]
            repaired.append(relation)
            triple = max(options, key=lambda t: score_fn(t.r) + 0.02 * t.weight + (0.35 if t.o in query['question'] else 0.0))
            triples.append(triple)
            entity = triple.o
            visited.add(entity)
        candidate = Candidate(tuple(triples))
        candidate.raw_score = candidate_score(candidate, score_fn)
        evaluated[candidate.key] = candidate
        result = (candidate.raw_score, candidate, tuple(repaired))
        genome_cache[genome] = result
        return result
    population: list[tuple[str, ...]] = []
    for candidate in seed_candidates or []:
        genome = tuple(candidate.relations)
        if genome not in population:
            population.append(genome)
    while len(population) < population_size:
        population.append(random_valid_genome())
    for _ in range(generations):
        scored = [(evaluate(genome)[0], genome) for genome in population]
        scored.sort(reverse=True)
        elites = [genome for _, genome in scored[:2]]
        next_population = list(elites)
        while len(next_population) < population_size:
            tournament = rng.sample(scored, k=min(3, len(scored)))
            parent_a = max(tournament)[1]
            tournament = rng.sample(scored, k=min(3, len(scored)))
            parent_b = max(tournament)[1]
            cut = rng.randint(1, hops - 1) if hops > 1 else 1
            child = list(parent_a[:cut] + parent_b[cut:])
            for index in range(hops):
                if rng.random() < 0.22:
                    child[index] = rng.choice(relation_ids)
            _, _, repaired = evaluate(tuple(child))
            if len(repaired) == hops:
                child = list(repaired)
            next_population.append(tuple(child))
        population = next_population
    ranked = sorted(evaluated.values(), key=lambda c: c.raw_score, reverse=True)
    return (ranked[:top_k], len(genome_cache))
FEATURE_NAMES = ['semantic_mean', 'semantic_min', 'lexical_mean', 'lexical_min', 'combined_mean', 'entity_overlap', 'evidence_support', 'contrastive_margin', 'graph_weight', 'hop_count']

class ContrastiveRetriever:

    def __init__(self, documents: list[dict], graph: KnowledgeGraph, scorer: SemanticScorer):
        self.graph = graph
        self.scorer = scorer
        self.by_triple: dict[str, list[dict]] = defaultdict(list)
        self.by_subject: dict[str, list[dict]] = defaultdict(list)
        for doc in documents:
            self.by_subject[doc['s']].append(doc)
            if doc.get('triple_id'):
                self.by_triple[doc['triple_id']].append(doc)
            if doc.get('corruption_of'):
                self.by_triple[doc['corruption_of']].append(doc)
        self.documents = documents

    def doc_score(self, query: dict, doc: dict) -> float:
        question = query['question']
        subject_hit = 1.0 if doc['s'] in question else 0.0
        object_hit = 1.0 if doc['o'] in question else 0.0
        semantic = self.scorer.semantic(query, doc['r'])
        lexical = self.scorer.lexical(query, doc['r'])
        text_similarity = dice(char_ngrams(question), char_ngrams(doc['text']))
        return doc.get('retrieval_bias', 1.0) * (0.34 * semantic + 0.2 * lexical + 0.28 * subject_hit + 0.08 * object_hit + 0.1 * text_similarity)

    def path_features(self, query: dict, candidate: Candidate) -> tuple[float, float, list[dict]]:
        margins = []
        support = []
        evidence = []
        for triple in candidate.triples:
            docs = self.by_triple.get(triple.id, [])
            positives = [d for d in docs if d['valid']]
            negatives = [d for d in docs if not d['valid']]
            pos = max((self.doc_score(query, d) for d in positives), default=0.0)
            neg = max((self.doc_score(query, d) for d in negatives), default=0.0)
            margins.append(pos - neg)
            support.append(1.0 if positives else 0.0)
            if positives:
                best = max(positives, key=lambda d: self.doc_score(query, d))
                evidence.append({'id': best['id'], 'text': best['text'], 'valid': True, 'score': round(self.doc_score(query, best), 6)})
        return (min(support, default=0.0), sum(margins) / max(1, len(margins)), evidence)

    def retrieve_answer(self, query: dict) -> dict:
        candidates = self.by_subject.get(query['start'], [])
        if not candidates:
            return {'answer': '', 'supported': False, 'doc': None, 'confidence': 0.0}
        ranked = sorted(candidates, key=lambda d: self.doc_score(query, d), reverse=True)
        best = ranked[0]
        return {'answer': best['o'], 'supported': bool(best['valid']), 'doc': best, 'confidence': round(self.doc_score(query, best), 6)}

def make_features(query: dict, candidate: Candidate, scorer: SemanticScorer, retriever: ContrastiveRetriever) -> dict[str, float]:
    relations = candidate.relations
    semantic = [scorer.semantic(query, r) for r in relations]
    lexical = [scorer.lexical(query, r) for r in relations]
    combined = [scorer.combined(query, r) for r in relations]
    support, margin, _ = retriever.path_features(query, candidate)
    intermediates = candidate.entities[1:]
    overlap = sum((1 for entity in intermediates if entity in query['question'])) / max(1, len(intermediates))
    values = [sum(semantic) / len(semantic), min(semantic), sum(lexical) / len(lexical), min(lexical), sum(combined) / len(combined), overlap, support, margin, sum((t.weight for t in candidate.triples)) / len(candidate.triples), float(len(candidate.triples))]
    return dict(zip(FEATURE_NAMES, values))

class FewShotCalibrator:

    def __init__(self, epochs: int=700, learning_rate: float=0.12, l2: float=0.006):
        self.epochs = epochs
        self.learning_rate = learning_rate
        self.l2 = l2
        self.mean = [0.0] * len(FEATURE_NAMES)
        self.scale = [1.0] * len(FEATURE_NAMES)
        self.weights = [0.0] * len(FEATURE_NAMES)
        self.bias = 0.0
        self.train_queries: list[str] = []
        self.train_rows = 0
        self.train_positive_rows = 0

    def _standardize_fit(self, rows: list[dict[str, float]]) -> list[list[float]]:
        matrix = [[float(row[name]) for name in FEATURE_NAMES] for row in rows]
        for j in range(len(FEATURE_NAMES)):
            values = [row[j] for row in matrix]
            self.mean[j] = sum(values) / len(values)
            variance = sum(((v - self.mean[j]) ** 2 for v in values)) / len(values)
            self.scale[j] = math.sqrt(variance) if variance > 1e-10 else 1.0
        return [[(row[j] - self.mean[j]) / self.scale[j] for j in range(len(row))] for row in matrix]

    def _transform(self, row: dict[str, float]) -> list[float]:
        return [(float(row[name]) - self.mean[j]) / self.scale[j] for j, name in enumerate(FEATURE_NAMES)]

    def fit(self, rows: list[dict[str, float]], labels: list[int], query_ids: list[str]) -> None:
        if not rows or len(rows) != len(labels):
            raise ValueError('Calibration rows and labels must be non-empty and aligned')
        x = self._standardize_fit(rows)
        n = len(x)
        positives = max(1, sum(labels))
        negatives = max(1, n - sum(labels))
        pos_weight = n / (2.0 * positives)
        neg_weight = n / (2.0 * negatives)
        self.weights = [0.0] * len(FEATURE_NAMES)
        self.bias = 0.0
        for _ in range(self.epochs):
            grad_w = [0.0] * len(self.weights)
            grad_b = 0.0
            for row, label in zip(x, labels):
                z = self.bias + sum((w * v for w, v in zip(self.weights, row)))
                z = max(-30.0, min(30.0, z))
                probability = 1.0 / (1.0 + math.exp(-z))
                weight = pos_weight if label else neg_weight
                error = (probability - label) * weight
                for j, value in enumerate(row):
                    grad_w[j] += error * value
                grad_b += error
            for j in range(len(self.weights)):
                grad_w[j] = grad_w[j] / n + self.l2 * self.weights[j]
                self.weights[j] -= self.learning_rate * grad_w[j]
            self.bias -= self.learning_rate * grad_b / n
        self.train_queries = sorted(set(query_ids))
        self.train_rows = n
        self.train_positive_rows = sum(labels)

    def predict(self, row: dict[str, float]) -> float:
        values = self._transform(row)
        z = self.bias + sum((w * v for w, v in zip(self.weights, values)))
        z = max(-30.0, min(30.0, z))
        return 1.0 / (1.0 + math.exp(-z))

    def to_dict(self) -> dict:
        return {'feature_names': FEATURE_NAMES, 'mean': self.mean, 'scale': self.scale, 'weights': self.weights, 'bias': self.bias, 'epochs': self.epochs, 'learning_rate': self.learning_rate, 'l2': self.l2, 'train_queries': self.train_queries, 'train_rows': self.train_rows, 'train_positive_rows': self.train_positive_rows}

    @classmethod
    def from_dict(cls, payload: dict) -> 'FewShotCalibrator':
        model = cls(payload['epochs'], payload['learning_rate'], payload['l2'])
        model.mean = payload['mean']
        model.scale = payload['scale']
        model.weights = payload['weights']
        model.bias = payload['bias']
        model.train_queries = payload.get('train_queries', [])
        model.train_rows = payload.get('train_rows', 0)
        model.train_positive_rows = payload.get('train_positive_rows', 0)
        return model

class HybridReasoner:

    def __init__(self, data_dir: str | Path, calibrator: FewShotCalibrator | None=None):
        data_dir = Path(data_dir)
        self.graph = KnowledgeGraph(json.loads((data_dir / 'kg.json').read_text(encoding='utf-8')))
        self.queries = json.loads((data_dir / 'queries.json').read_text(encoding='utf-8'))
        self.query_by_id = {q['id']: q for q in self.queries}
        documents = json.loads((data_dir / 'retrieval_docs.json').read_text(encoding='utf-8'))
        self.scorer = SemanticScorer(self.graph.relations)
        self.retriever = ContrastiveRetriever(documents, self.graph, self.scorer)
        self.calibrator = calibrator

    def fit_calibrator(self) -> FewShotCalibrator:
        rows, labels, query_ids = ([], [], [])
        for query in self.queries:
            if query['split'] != 'train':
                continue
            paths = self.graph.enumerate_paths(query['start'], query['hops'])
            for candidate in paths:
                features = make_features(query, candidate, self.scorer, self.retriever)
                label = int(candidate.relations == query['gold_relations'] and candidate.answer == query['answer'])
                rows.append(features)
                labels.append(label)
                query_ids.append(query['id'])
        self.calibrator = FewShotCalibrator()
        self.calibrator.fit(rows, labels, query_ids)
        return self.calibrator

    def _candidate_pool(self, query: dict, mode: str, method: str, seed: int) -> tuple[list[Candidate], int]:
        score_fn = self.scorer.function(query, mode)
        if method == 'astar':
            return astar_search(self.graph, query, score_fn, top_k=8)
        if method == 'mcts':
            return mcts_search(self.graph, query, score_fn, top_k=8, seed=seed)
        if method == 'ga':
            return genetic_search(self.graph, query, score_fn, top_k=8, seed=seed)
        if method == 'hybrid':
            astar, expanded_a = astar_search(self.graph, query, score_fn, top_k=6)
            mcts, expanded_m = mcts_search(self.graph, query, score_fn, top_k=6, seed=seed)
            genetic, evaluated_g = genetic_search(self.graph, query, score_fn, seed_candidates=astar + mcts, top_k=8, seed=seed)
            unique = {}
            for candidate in astar + mcts + genetic:
                unique.setdefault(candidate.key, candidate)
            ranked = sorted(unique.values(), key=lambda c: c.raw_score, reverse=True)
            return (ranked, expanded_a + expanded_m + evaluated_g)
        if method == 'hybrid_no_ga':
            astar, expanded_a = astar_search(self.graph, query, score_fn, top_k=8)
            mcts, expanded_m = mcts_search(self.graph, query, score_fn, top_k=8, seed=seed)
            unique = {}
            for candidate in astar + mcts:
                unique.setdefault(candidate.key, candidate)
            ranked = sorted(unique.values(), key=lambda c: c.raw_score, reverse=True)
            return (ranked, expanded_a + expanded_m)
        raise ValueError(method)

    def answer(self, query: dict, method: str='hybrid_full', seed: int=20261221) -> dict:
        started = time.perf_counter()
        if method == 'retrieval_only':
            result = self.retriever.retrieve_answer(query)
            elapsed = (time.perf_counter() - started) * 1000
            return {'query_id': query['id'], 'method': method, 'answer': result['answer'], 'abstained': False, 'supported': result['supported'], 'confidence': result['confidence'], 'path': None, 'top_candidates': [], 'expanded_nodes': 0, 'candidate_count': 0, 'runtime_ms': round(elapsed, 4), 'retrieved_document': result['doc']}
        settings = {'astar_lexical': ('lexical', 'astar', False), 'mcts_semantic': ('semantic', 'mcts', False), 'ga_semantic': ('semantic', 'ga', False), 'hybrid_raw': ('combined', 'hybrid', False), 'hybrid_no_ga': ('combined', 'hybrid_no_ga', True), 'hybrid_no_calibration': ('combined', 'hybrid', False), 'hybrid_full': ('combined', 'hybrid', True)}
        if method not in settings:
            raise ValueError(f'Unsupported method: {method}')
        mode, search_method, calibrated = settings[method]
        candidates, expanded = self._candidate_pool(query, mode, search_method, seed)
        for candidate in candidates:
            candidate.features = make_features(query, candidate, self.scorer, self.retriever)
        if calibrated:
            if self.calibrator is None:
                raise RuntimeError('Calibrator is not fitted')
            for candidate in candidates:
                candidate.probability = self.calibrator.predict(candidate.features)
            ranked = sorted(candidates, key=lambda c: c.probability, reverse=True)
        else:
            ranked = sorted(candidates, key=lambda c: c.raw_score, reverse=True)
            for candidate in ranked:
                candidate.probability = candidate.raw_score
        best = ranked[0] if ranked else None
        threshold = 0.43
        abstained = best is None or (calibrated and best.probability < threshold)
        if abstained:
            answer = ''
            supported = False
            confidence = best.probability if best else 0.0
        else:
            answer = best.answer
            supported = all(((t.s, t.r, t.o) in self.graph.valid_keys for t in best.triples))
            confidence = best.probability if calibrated else best.raw_score
        elapsed = (time.perf_counter() - started) * 1000
        evidence = self.retriever.path_features(query, best)[2] if best else []
        return {'query_id': query['id'], 'method': method, 'answer': answer, 'abstained': abstained, 'supported': supported, 'confidence': round(confidence, 6), 'path': best.to_dict() if best else None, 'verified_evidence': evidence, 'top_candidates': [c.to_dict() for c in ranked[:5]], 'expanded_nodes': expanded, 'candidate_count': len(candidates), 'runtime_ms': round(elapsed, 4), 'retrieved_document': None}
