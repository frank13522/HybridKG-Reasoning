from __future__ import annotations

import argparse
import json
import mimetypes
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from hybridkg.reasoner import FewShotCalibrator, HybridReasoner

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
DATA = ROOT / 'data'
EXPERIMENTS = ROOT / 'experiments'


def build_reasoner() -> HybridReasoner:
    calibrator_path = EXPERIMENTS / 'calibrator.json'
    if calibrator_path.exists():
        calibrator = FewShotCalibrator.from_dict(json.loads(calibrator_path.read_text(encoding='utf-8')))
        return HybridReasoner(DATA, calibrator)
    reasoner = HybridReasoner(DATA)
    reasoner.fit_calibrator()
    return reasoner


REASONER = build_reasoner()


class Handler(BaseHTTPRequestHandler):
    server_version = 'HybridKG/1.0'

    def send_json(self, payload: dict | list, status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def send_file(self, path: Path) -> None:
        if not path.exists() or not path.is_file():
            self.send_json({'error': '资源不存在'}, 404)
            return
        data = path.read_bytes()
        content_type = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
        if content_type.startswith('text/') or path.suffix in {'.js', '.css', '.html'}:
            content_type += '; charset=utf-8'
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        route = urlparse(self.path).path
        if route == '/api/health':
            self.send_json({
                'status': 'ok', 'system': 'HybridKG Reasoning', 'version': '1.0',
                'entity_count': len(self.server.reasoner.graph.entities),
                'triple_count': len(self.server.reasoner.graph.triples),
                'query_count': len(self.server.reasoner.queries),
                'calibrator_train_queries': self.server.reasoner.calibrator.train_queries,
                'online_llm_required': False,
            })
            return
        if route == '/api/samples':
            samples = [
                {
                    'id': q['id'], 'question': q['question'], 'start': q['start'],
                    'hops': q['hops'], 'split': q['split'], 'answer': q['answer'],
                }
                for q in self.server.reasoner.queries
            ]
            self.send_json(samples)
            return
        if route == '/api/results':
            path = EXPERIMENTS / 'results.json'
            if not path.exists():
                self.send_json({'error': '尚未运行实验，请先执行 run_experiments.py'}, 404)
                return
            self.send_json(json.loads(path.read_text(encoding='utf-8')))
            return
        if route == '/api/graph':
            graph = self.server.reasoner.graph
            self.send_json({
                'name': graph.name,
                'relations': graph.relations,
                'entities': list(graph.entities),
                'triples': [t.__dict__ for t in graph.triples],
            })
            return
        files = {'/': 'index.html', '/index.html': 'index.html', '/app.js': 'app.js', '/style.css': 'style.css'}
        if route in files:
            self.send_file(WEB / files[route])
            return
        self.send_json({'error': '接口或页面不存在'}, 404)

    def do_POST(self) -> None:
        route = urlparse(self.path).path
        if route != '/api/reason':
            self.send_json({'error': '接口不存在'}, 404)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            payload = json.loads(self.rfile.read(length).decode('utf-8'))
            query_id = str(payload['query_id'])
            method = str(payload.get('method', 'hybrid_full'))
            seed = int(payload.get('seed', 20261221))
            query = self.server.reasoner.query_by_id[query_id]
            result = self.server.reasoner.answer(query, method=method, seed=seed)
            result['question'] = query['question']
            result['gold_answer'] = query['answer']
            result['gold_relations'] = query['gold_relations']
            result['answer_correct'] = bool(not result['abstained'] and result['answer'] == query['answer'])
            self.send_json(result)
        except (KeyError, ValueError, json.JSONDecodeError) as exc:
            self.send_json({'error': f'请求参数错误：{exc}'}, 400)
        except Exception as exc:
            self.send_json({'error': f'推理失败：{exc}'}, 500)

    def log_message(self, format_string: str, *args) -> None:
        print(f'[{self.log_date_time_string()}] {format_string % args}')


def main() -> None:
    parser = argparse.ArgumentParser(description='Start the HybridKG web demo.')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--open', action='store_true', help='Open the demo in the default browser.')
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.reasoner = REASONER
    url = f'http://{args.host}:{args.port}'
    print(f'HybridKG running at {url}', flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
