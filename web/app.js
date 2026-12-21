const $ = (selector) => document.querySelector(selector);
const labels = {
  uses:'使用', belongs_to:'属于', depends_on:'依赖', combines:'结合', applied_to:'应用于',
  includes:'包含', published_in:'发表于', mitigates:'缓解', evaluated_by:'评价指标', proposed_by:'提出者'
};
const methodNames = {
  retrieval_only:'单步检索基线', astar_lexical:'词法引导 A*', mcts_semantic:'语义引导 MCTS',
  ga_semantic:'语义引导遗传算法', hybrid_no_ga:'混合框架（无 GA）',
  hybrid_no_calibration:'混合框架（无校准）', hybrid_full:'完整混合框架'
};

async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || '请求失败');
  return data;
}

function pct(value) { return `${(100 * value).toFixed(2)}%`; }
function metric(value, digits=3) { return Number(value || 0).toFixed(digits); }

async function initialize() {
  const [health, samples] = await Promise.all([api('/api/health'), api('/api/samples')]);
  $('#health').textContent = '本地服务已连接 · 无需在线模型';
  $('#entityCount').textContent = health.entity_count;
  $('#tripleCount').textContent = health.triple_count;
  $('#queryCount').textContent = health.query_count;
  const testSamples = samples.filter(q => q.split === 'test');
  $('#querySelect').innerHTML = testSamples.map(q => `<option value="${q.id}">${q.id.toUpperCase()} · ${q.question}</option>`).join('');
  $('#querySelect').value = 'q08';
  updateQuestion(samples);
  $('#querySelect').addEventListener('change', () => updateQuestion(samples));
  loadExperiments();
}

function updateQuestion(samples) {
  const query = samples.find(q => q.id === $('#querySelect').value);
  $('#questionText').textContent = query ? `${query.question}（${query.hops} 跳）` : '';
}

async function runReasoning() {
  const button = $('#runButton');
  button.disabled = true;
  button.innerHTML = '正在搜索与核验…';
  try {
    const result = await api('/api/reason', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({query_id:$('#querySelect').value, method:$('#methodSelect').value, seed:Number($('#seedInput').value)})
    });
    renderResult(result);
  } catch (error) { alert(error.message); }
  finally { button.disabled = false; button.innerHTML = '运行推理 <span>→</span>'; }
}

function renderResult(result) {
  $('#emptyState').hidden = true;
  $('#resultContent').hidden = false;
  $('#runtime').textContent = `${result.runtime_ms.toFixed(2)} ms · ${result.expanded_nodes} 次扩展/评估`;
  $('#answer').textContent = result.abstained ? '暂不回答' : (result.answer || '未找到路径');
  $('#confidence').textContent = pct(result.confidence);
  $('#confidenceBar').style.width = `${Math.min(100, result.confidence * 100)}%`;
  $('#abstention').hidden = !result.abstained;
  if (result.path) {
    const path = result.path;
    $('#entityPath').innerHTML = path.entities.map((entity, index) => {
      const node = `<span class="node">${entity}</span>`;
      if (index === path.entities.length - 1) return node;
      return node + `<span class="edge">${labels[path.relations[index]] || path.relations[index]}</span>`;
    }).join('');
  } else if (result.retrieved_document) {
    $('#entityPath').innerHTML = `<span class="node">${result.retrieved_document.s}</span><span class="edge">${labels[result.retrieved_document.r] || result.retrieved_document.r}</span><span class="node">${result.retrieved_document.o}</span>`;
  } else { $('#entityPath').innerHTML = '<span class="node">无可用路径</span>'; }
  let evidence = result.verified_evidence || [];
  if (!evidence.length && result.retrieved_document) evidence = [result.retrieved_document];
  $('#evidenceList').innerHTML = evidence.length ? evidence.map((e, i) => `<div class="evidence"><b>证据 ${i+1} · ${e.valid ? '已核验' : '未通过核验'}</b>${e.text}</div>`).join('') : '<div class="evidence">无有效证据</div>';
  $('#candidateRows').innerHTML = (result.top_candidates || []).map(c => `<tr><td>${c.answer}</td><td>${c.relations.map(r => labels[r] || r).join(' → ')}</td><td>${metric(c.probability)}</td><td>${metric(c.features.semantic_mean)}</td><td>${metric(c.features.entity_overlap)}</td><td>${metric(c.features.contrastive_margin)}</td></tr>`).join('') || '<tr><td colspan="6">单步检索基线不生成候选路径</td></tr>';
}

async function loadExperiments() {
  try {
    const results = await api('/api/results');
    $('#experimentRows').innerHTML = results.methods.map(method => {
      const m = results.aggregated[method];
      const std = m.answer_accuracy_std ? ` ± ${pct(m.answer_accuracy_std)}` : '';
      return `<tr><td>${methodNames[method] || method}</td><td>${pct(m.answer_accuracy)}${std}</td><td>${pct(m.selective_accuracy)}</td><td>${pct(m.abstention_rate)}</td><td>${pct(m.unsupported_prediction_rate)}</td><td>${m.mean_runtime_ms.toFixed(2)}</td></tr>`;
    }).join('');
  } catch (_) { $('#experimentRows').innerHTML = '<tr><td colspan="6">请先运行 run_experiments.py</td></tr>'; }
}

document.querySelectorAll('.tabs button').forEach(button => button.addEventListener('click', () => {
  document.querySelectorAll('.tabs button').forEach(b => b.classList.toggle('active', b === button));
  document.querySelectorAll('.panel').forEach(p => p.classList.toggle('active', p.id === button.dataset.panel));
}));
$('#runButton').addEventListener('click', runReasoning);
initialize().catch(error => { $('#health').textContent = `连接失败：${error.message}`; });
