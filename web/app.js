const $ = (id) => document.getElementById(id);
const methodNames = {
  retrieval_only: '单步检索基线', astar_lexical: '词法引导 A*',
  mcts_semantic: '语义引导 MCTS', ga_semantic: '语义引导遗传算法',
  hybrid_no_ga: '混合框架（无 GA）', hybrid_no_calibration: '混合框架（无校准）',
  hybrid_full: '完整混合框架'
};
const relationNames = {
  proposed_by: '提出者', published_in: '发表于', uses: '使用', depends_on: '依赖',
  belongs_to: '属于', applied_to: '应用于', combines: '结合', includes: '包含',
  mitigates: '缓解', evaluated_by: '评价指标'
};
let samples = [];

function toast(message) {
  $('toast').textContent = message;
  $('toast').classList.remove('hidden');
  setTimeout(() => $('toast').classList.add('hidden'), 4200);
}

async function fetchJSON(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `请求失败 (${response.status})`);
  return data;
}

function updateQuestion() {
  const sample = samples.find(item => item.id === $('sampleSelect').value);
  if (!sample) return;
  $('questionCard').innerHTML = `<strong>${sample.question}</strong><small>起点：${sample.start} · ${sample.hops} 跳 · ${sample.split === 'test' ? '独立测试集' : '校准训练集'}</small>`;
}

function setLoading(loading) {
  $('runButton').disabled = loading;
  $('emptyState').classList.add('hidden');
  $('resultContent').classList.toggle('hidden', loading);
  $('loadingState').classList.toggle('hidden', !loading);
}

function renderPath(result) {
  const container = $('pathViz');
  container.innerHTML = '';
  if (!result.path) {
    container.innerHTML = '<p class="control-note">该方法未形成多跳路径，仅返回单步检索结果。</p>';
    return;
  }
  const entities = result.path.entities;
  const relations = result.path.relations;
  entities.forEach((entity, index) => {
    const node = document.createElement('div');
    node.className = `entity${index === entities.length - 1 ? ' final' : ''}`;
    node.textContent = entity;
    container.appendChild(node);
    if (index < relations.length) {
      const edge = document.createElement('div');
      edge.className = 'relation';
      const label = relationNames[result.path.evidence[index].r] || result.path.evidence[index].r;
      edge.textContent = label;
      container.appendChild(edge);
    }
  });
}

function renderResult(result) {
  $('loadingState').classList.add('hidden');
  $('resultContent').classList.remove('hidden');
  $('answerText').textContent = result.abstained ? '暂不作答' : (result.answer || '未返回答案');
  const badge = $('answerBadge');
  badge.className = 'badge';
  if (result.abstained) {
    badge.textContent = '低置信度拒答'; badge.classList.add('warning');
  } else if (result.answer_correct) {
    badge.textContent = '答案与标注一致';
  } else {
    badge.textContent = '答案与标注不一致'; badge.classList.add('error');
  }
  $('confidenceValue').textContent = `${(result.confidence * 100).toFixed(1)}%`;
  $('latencyValue').textContent = `${result.runtime_ms.toFixed(2)} ms`;
  $('expandedValue').textContent = result.expanded_nodes;
  $('supportValue').textContent = result.abstained ? '证据不足' : (result.supported ? '已核验' : '未通过');
  $('goldAnswer').textContent = `标注答案：${result.gold_answer}`;
  renderPath(result);

  const evidence = result.verified_evidence || [];
  $('evidenceList').innerHTML = evidence.length ? evidence.map((item, index) => `
    <div class="evidence-item"><span class="evidence-check">✓ ${index + 1}</span><div>${item.text}<code>${item.id} · 相关性 ${(item.score * 100).toFixed(1)}%</code></div></div>
  `).join('') : '<div class="evidence-item"><span class="evidence-check">!</span><div>当前方法未提供完整的逐跳证据链。</div></div>';

  const candidates = result.top_candidates || [];
  $('candidateList').innerHTML = candidates.length ? candidates.map((candidate, index) => `
    <div class="candidate-row"><span>${index + 1}. ${candidate.entities.join(' → ')}<br><small>${candidate.relations.map(r => relationNames[r] || r).join(' / ')}</small></span><strong>${(candidate.probability * 100).toFixed(1)}%</strong></div>
  `).join('') : '<p>无候选路径</p>';
}

async function runReasoning() {
  setLoading(true);
  try {
    const result = await fetchJSON('/api/reason', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({query_id: $('sampleSelect').value, method: $('methodSelect').value})
    });
    renderResult(result);
  } catch (error) {
    $('loadingState').classList.add('hidden');
    $('emptyState').classList.remove('hidden');
    toast(error.message);
  } finally {
    $('runButton').disabled = false;
  }
}

function renderExperiments(results) {
  const methods = results.methods;
  $('accuracyChart').innerHTML = methods.map(method => {
    const item = results.aggregated[method];
    return `<div class="bar-row"><span>${methodNames[method] || method}</span><div class="bars">
      <div class="bar-track" title="答案准确率"><div class="bar-fill" style="width:${item.answer_accuracy * 100}%"></div></div>
      <div class="bar-track" title="选择准确率"><div class="bar-fill secondary" style="width:${item.selective_accuracy * 100}%"></div></div>
    </div><span class="bar-value">${(item.answer_accuracy * 100).toFixed(1)}%</span></div>`;
  }).join('');
  $('riskTable').innerHTML = methods.map(method => {
    const item = results.aggregated[method];
    return `<tr><td>${methodNames[method] || method}</td><td>${(item.abstention_rate * 100).toFixed(2)}%</td><td>${(item.unsupported_prediction_rate * 100).toFixed(2)}%</td><td>${item.mean_runtime_ms.toFixed(2)} ms</td></tr>`;
  }).join('');
  $('experimentNote').textContent = `深绿色为答案准确率，浅绿色为选择准确率。实验时间：${results.created_at_utc.slice(0, 10)}；随机种子：${results.seeds.join('、')}。本结果仅适用于随项目发布的自建教学数据集。`;
}

async function init() {
  try {
    const [health, sampleData, results] = await Promise.all([
      fetchJSON('/api/health'), fetchJSON('/api/samples'), fetchJSON('/api/results')
    ]);
    $('health').textContent = '● 本地服务已连接';
    $('health').classList.add('online');
    $('statTriples').textContent = health.triple_count;
    $('statQueries').textContent = health.query_count;
    samples = sampleData;
    const testSamples = samples.filter(item => item.split === 'test');
    $('sampleSelect').innerHTML = testSamples.map(item => `<option value="${item.id}"${item.id === 'q08' ? ' selected' : ''}>${item.id.toUpperCase()} · ${item.question}</option>`).join('');
    updateQuestion();
    renderExperiments(results);
  } catch (error) {
    $('health').textContent = '服务连接失败';
    toast(error.message);
  }
}

$('sampleSelect').addEventListener('change', updateQuestion);
$('runButton').addEventListener('click', runReasoning);
init();
