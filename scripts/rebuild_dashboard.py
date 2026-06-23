"""
重建 dashboard.html 丢失的内容。
从现有截断文件读取头部，追加所有缺失的 HTML 页面、弹窗和 JavaScript。
"""

import re

# 读取现有截断文件
with open("frontend/dashboard.html", "r", encoding="utf-8") as f:
    existing = f.read()

# 找到截断点（strFilterNatures 后面的 /div 链）
cut_marker = '            <input type="hidden" id="strFilterNaturesVal" value="">'
cut_idx = existing.find(cut_marker)
if cut_idx > 0:
    head = existing[:cut_idx]
else:
    head = existing

# ============ 缺失的 HTML ============

missing_html = """
  </div>
</div>
<!-- ════════ PAGE: SIMULATE ════════ -->
<div class="page" id="page-simulate">
  <div class="card">
    <h2>模拟录取参数</h2>
    <div class="form-row">
      <div class="form-group"><label>位次</label><input id="simRank" type="number" oninput="genericRankToScore('sim')" placeholder="输入位次"></div>
      <div class="form-group"><label>分数</label><input id="simScore" type="number" step="0.1" oninput="genericScoreToRank('sim')" placeholder="输入分数"></div>
      <div class="form-group"><label>科类</label><select id="simCategory"><option value="">全部</option><option>理工</option><option>文史</option></select></div>
      <div class="form-group"><label>选科</label>
        <div style="display:flex;flex-wrap:wrap;gap:4px" id="simSubjects">
          <label class="yr-chk"><input type="checkbox" value="物理" onchange="updateSimSubjects()"> 物理</label>
          <label class="yr-chk"><input type="checkbox" value="历史" onchange="updateSimSubjects()"> 历史</label>
          <label class="yr-chk"><input type="checkbox" value="化学" onchange="updateSimSubjects()"> 化学</label>
          <label class="yr-chk"><input type="checkbox" value="生物" onchange="updateSimSubjects()"> 生物</label>
          <label class="yr-chk"><input type="checkbox" value="政治" onchange="updateSimSubjects()"> 政治</label>
          <label class="yr-chk"><input type="checkbox" value="地理" onchange="updateSimSubjects()"> 地理</label>
        </div>
        <input type="hidden" id="simSubjectsValue" value="">
      </div>
      <div class="form-group"><label>专业</label>
        <div class="autocomplete-wrap"><input id="simMajorSearch" placeholder="输入专业搜索" autocomplete="off">
          <div class="autocomplete-dropdown" id="simMajorDropdown"></div></div>
        <input type="hidden" id="simMajorId" value="">
      </div>
      <div class="form-group"><label>意向城市</label>
        <div class="autocomplete-wrap"><input id="simLocationSearch" placeholder="输入城市搜索" autocomplete="off">
          <div class="autocomplete-dropdown" id="simLocationDropdown"></div></div>
        <input type="hidden" id="simLocation" value="">
      </div>
      <div class="form-group"><label>院校列表</label>
        <div class="autocomplete-wrap"><input id="simCollegeSearch" placeholder="输入院校名称添加" autocomplete="off">
          <div class="autocomplete-dropdown" id="simCollegeDropdown"></div></div>
        <input type="hidden" id="simColleges" value="">
        <div id="simCollegeTags" style="display:flex;flex-wrap:wrap;gap:4px;margin-top:4px"></div>
      </div>
      <div class="form-group"><label>预测目标年份</label><select id="simTargetYear"></select></div>
      <div class="form-group"><label>参考历史年份</label>
        <select id="simYearSelect" onchange="updateSimYear()"></select>
        <label style="font-weight:400;font-size:12px;white-space:nowrap;cursor:pointer;display:flex;align-items:center;gap:2px">
          <input type="checkbox" id="simMultiYear" onchange="toggleSimMultiYear()"> 多年对比</label>
        <div id="simMultiYearGroup" style="display:none;flex-wrap:wrap;gap:4px;margin-top:4px"></div>
      </div>
      <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-accent" onclick="runSimulation()">开始模拟</button><button class="btn btn-outline" onclick="resetSimulation()" style="margin-left:8px">重置</button></div>
    </div>
  </div>
  <div id="simResults"></div>
</div>

<!-- ════════ PAGE: PROBABILITY ════════ -->
<div class="page" id="page-probability">
  <div class="card">
    <div class="form-row">
      <div class="form-group"><label>院校名称</label>
        <div class="autocomplete-wrap">
          <input id="probCollegeName" placeholder="输入名称搜索" autocomplete="off">
          <div class="autocomplete-dropdown" id="probCollegeDropdown"></div></div>
        <input type="hidden" id="probCollegeId" value="">
        <div id="probCollegeSelected" class="selected-tag" style="display:none"><span id="probCollegeNameDisplay"></span><span class="remove" onclick="clearCollegeSelect('prob')">&times;</span></div>
      </div>
      <div class="form-group"><label>位次</label><input id="probRank" type="number" placeholder="输入位次"></div>
      <div class="form-group"><label>分数</label><input id="probScore" type="number" step="0.1" placeholder="输入分数"></div>
      <div class="form-group"><label>科类</label><select id="probCategory"><option value="">全部</option><option>理工</option><option>文史</option></select></div>
      <div class="form-group"><label>年份</label><select id="probYear"><option value="">请选择年份</option><option>2023</option><option>2024</option><option>2025</option><option>2026</option></select></div>
      <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="queryProbability()">查询</button><button class="btn btn-outline" onclick="resetProbability()" style="margin-left:8px">重置</button></div>
    </div>
  </div>
  <div id="probResults"></div>
</div>

<!-- ════════ PAGE: BARGAIN ════════ -->
<div class="page" id="page-bargain">
  <div class="card">
    <h2>捡漏分析 <span class="count" style="font-weight:400">低分高报机会挖掘</span></h2>
    <div class="form-row">
      <div class="form-group"><label>位次范围（可选）</label><div class="flex gap-8"><input id="bgRankMin" type="number" placeholder="最小位次" min="1" style="flex:1"><input id="bgRankMax" type="number" placeholder="最大位次" min="1" style="flex:1"></div></div>
      <div class="form-group"><label>分数范围（可选）</label><div class="flex gap-8"><input id="bgScoreMin" type="number" placeholder="最低分" min="0" step="0.1" style="flex:1"><input id="bgScoreMax" type="number" placeholder="最高分" min="0" step="0.1" style="flex:1"></div></div>
      <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-accent" onclick="loadBargain()">开始分析</button><button class="btn btn-outline" onclick="resetBargain()" style="margin-left:8px">重置</button></div>
    </div>
  </div>
  <div id="bargainResults"></div>
</div>

<!-- ════════ PAGE: MAJORS ════════ -->
<div class="page" id="page-majors">
  <div class="card">
    <h2>专业目录 <span class="count">按学科门类分类</span></h2>
    <div style="display:flex;gap:12px;flex-wrap:wrap" id="disciplineSidebar"></div>
  </div>
  <div id="majorListPanel"></div>
</div>

<!-- ════════ PAGE: MAINTENANCE ════════ -->
<div class="page" id="page-maintenance">
  <div class="card">
    <h2>数据维护 <span class="count">需验证编辑密码</span></h2>
    <div class="sub-nav" id="maintNav">
      <a class="active" data-sub="overview">概览</a>
      <a data-sub="browse">浏览/编辑</a>
      <a data-sub="upload">上传文件</a>
      <a data-sub="crawler">爬虫管理</a>
      <a data-sub="anomaly">异常日志</a>
    </div>
    <div class="sub-page active" id="sub-overview"><div class="result-box" id="maintOverview"></div></div>
    <div class="sub-page" id="sub-browse"><div id="browsePanel"></div></div>
    <div class="sub-page" id="sub-upload"><div class="upload-zone" id="uploadZone" onclick="document.getElementById('fileInput').click()"><div class="icon">📂</div><p><strong>点击选择文件或拖拽到此处</strong></p><p class="hint">支持 CSV、JSON、PDF、Excel (.xlsx/.xls) 格式</p><input type="file" id="fileInput" accept=".csv,.json,.pdf,.xlsx,.xls" style="display:none" onchange="handleUpload(this.files[0])"></div><div id="uploadStatus"></div><div id="uploadPreview"></div><div id="uploadActions" class="hidden"><div class="form-row"><div class="form-group"><label>导入到表</label><select id="importTable"></select></div><div class="form-group" style="display:flex;align-items:flex-end;gap:8px"><button class="btn btn-primary" onclick="confirmImport()">确认导入</button><button class="btn btn-outline" onclick="resetUpload()">取消</button></div></div></div></div>
    <div class="sub-page" id="sub-crawler"><div id="crawlerPanel"></div></div>
    <div class="sub-page" id="sub-anomaly"><div id="anomalyPanel"></div></div>
  </div>
  <div id="maintSubContent"></div>
</div>

<!-- ════════ PAGE: LEARNING ════════ -->
<div class="page" id="page-learning">
  <div class="card">
    <h2>📊 自适应学习引擎 <span class="count" id="leStatus">检测中...</span></h2>
    <div class="detail-grid" style="grid-template-columns:repeat(auto-fit,minmax(200px,1fr))">
      <div class="detail-item"><div>状态</div><div class="val" id="leStatusVal">-</div></div>
      <div class="detail-item"><div>预测功能</div><div class="val" id="lePredVal">-</div></div>
      <div class="detail-item"><div>异常检测</div><div class="val" id="leAnomVal">-</div></div>
      <div class="detail-item"><div>学习库</div><div class="val" id="leBqVal">-</div></div>
      <div class="detail-item"><div>异常记录数</div><div class="val" id="leAnomCount">-</div></div>
    </div>
  </div>
  <div class="grid-2">
    <div class="card">
      <h3>🔮 批量预测 <span id="leBatchTotal" class="count"></span></h3>
      <div class="form-row" style="grid-template-columns:repeat(auto-fit,minmax(130px,1fr))">
        <div class="form-group"><label>科类</label><select id="leBatchCat" onchange="lePage=1"><option>理工</option><option>文史</option></select></div>
        <div class="form-group"><label>年份</label><select id="leBatchYear" onchange="lePage=1"><option>2025</option><option>2026</option><option>2027</option></select></div>
        <div class="form-group"><label>院校</label><div class="autocomplete-wrap" style="position:relative"><input id="leCollegeInput" placeholder="输入名称搜索" autocomplete="off"><div class="autocomplete-dropdown" id="leCollegeDropdown"></div></div><input type="hidden" id="leCollegeId" value=""></div>
        <div class="form-group"><label>专业</label><div class="autocomplete-wrap" style="position:relative"><input id="leMajorInput" placeholder="输入专业名搜索" autocomplete="off"><div class="autocomplete-dropdown" id="leMajorDropdown"></div></div><input type="hidden" id="leMajorId" value=""></div>
        <div class="form-group"><label>地区</label><div class="autocomplete-wrap" style="position:relative"><input id="leLocationInput" placeholder="如：昆明" autocomplete="off"><div class="autocomplete-dropdown" id="leLocationDropdown"></div></div></div>
        <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="lePage=1;loadLearningBatchPredict()">🔍 查询</button></div>
      </div>
      <div id="leBatchResult" style="font-size:13px;color:var(--text-light)">输入筛选条件后点击查询</div>
      <div id="leBatchPagination" style="margin-top:12px;display:flex;justify-content:center;align-items:center;gap:8px"></div>
    </div>
    <div class="card"><h3>⚠️ 最近异常</h3><div id="leRecentAnomalies" style="font-size:13px">加载中...</div></div>
  </div>
  <div class="grid-2" style="margin-top:20px">
    <div class="card"><h3>📐 预测模型说明</h3><div style="font-size:13px;color:var(--text-light);line-height:1.8"><p><strong>EMA 指数平滑</strong> — 对历史录取位次做加权平均，近期年份权重更大（α = 0.6），自然跟随趋势变化。</p><p><strong>偏差自学习</strong> — 每次真实数据回传后，用预测误差的 EMA 修正未来预测（β 递减确保收敛），含异常值过滤和上限钳位。</p><p><strong>正态 CDF 概率</strong> — 录取概率基于历史位次的均值和标准差计算，z-score → Φ(z)，具备统计学意义。</p><p><strong>置信区间</strong> — 基于历史位次波动给出 95% 置信区间，区间越窄预测越可靠。</p></div></div>
    <div class="card"><h3>🎯 预测精度反馈</h3><div id="leAccuracyTable" style="font-size:13px;max-height:300px;overflow-y:auto">加载中...</div></div>
  </div>
</div>

<!-- ════════ 弹窗 Overlays ════════ -->
<div class="pdf-overlay" id="dbTablesOverlay"><div class="pdf-modal" style="max-width:600px;height:auto;margin:auto"><div class="pdf-modal-header"><h3>表数据</h3><button class="btn btn-sm" onclick="document.getElementById('dbTablesOverlay').classList.remove('show')" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px;max-height:60vh;overflow-y:auto" id="dbTablesBody"></div></div></div>
<div class="pdf-overlay" id="majorDetailOverlay"><div class="pdf-modal" style="max-width:600px;height:auto;margin:auto"><div class="pdf-modal-header"><h3 id="majorDetailTitle">专业详情</h3><button class="btn btn-sm" onclick="closeMajorDetail()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px" id="majorDetailBody"></div></div></div>
<div class="pdf-overlay" id="dataInfoOverlay"><div class="pdf-modal" style="max-width:640px;height:auto;margin:auto"><div class="pdf-modal-header"><h3>📊 数据年份概览</h3><button class="btn btn-sm" onclick="closeDataInfo()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px" id="dataInfoBody"></div></div></div>
<div class="pdf-overlay" id="editModal"><div class="pdf-modal" style="max-width:720px;height:auto;margin:auto"><div class="pdf-modal-header"><h3 id="editModalTitle">编辑记录</h3><button class="btn btn-sm" onclick="closeEditModal()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px;max-height:70vh;overflow-y:auto" id="editModalBody"></div></div></div>
<div class="pdf-overlay" id="pdfOverlay"><div class="pdf-modal"><div class="pdf-modal-header"><h3>📄 原始文档</h3><div class="actions"><a id="pdfDownloadLink" class="btn btn-sm btn-primary" download>下载</a><button class="btn btn-sm" onclick="document.getElementById('pdfOverlay').classList.remove('show')" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div></div><div class="pdf-modal-body"><iframe id="pdfViewer" src="about:blank"></iframe></div></div></div>
<div id="multiYearModal" class="modal-overlay" style="display:none"><div class="pdf-modal" style="max-width:1000px;height:auto;max-height:90vh;margin:auto"><div class="pdf-modal-header"><h3>📊 多年对比分析</h3><button class="btn btn-sm" onclick="closeMultiYearModal()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div class="multi-year-tabs" id="multiYearTabs"></div><div id="multiYearPanels" style="padding:0 16px 16px"></div></div></div>
<!-- ════════ 预测精度明细弹窗 ════════ -->
<div class="pdf-overlay" id="accuracyDetailOverlay"><div class="pdf-modal" style="max-width:640px;height:auto;margin:auto"><div class="pdf-modal-header"><h3>🎯 预测精度明细</h3><button class="btn btn-sm" onclick="closeAccuracyDetail()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px" id="accuracyDetailBody">加载中...</div></div></div>
"""

# ============ JavaScript 区块 ============
js_code = """
<script>
const API = "http://localhost:8089";
const PROVINCE_ID = 1;
let chartInstances = {};
let _lastStrategyData = null;
let nameCache = {};
let websiteCache = {};

/* ── Navigation ── */
document.querySelectorAll("#mainNav a").forEach(a => {
  a.addEventListener("click", () => {
    document.querySelectorAll("#mainNav a").forEach(x => x.classList.remove("active"));
    a.classList.add("active");
    document.querySelectorAll(".page").forEach(p => {
      p.classList.remove("active");
      p.style.display = "none";
    });
    document.getElementById("page-"+a.dataset.page).classList.add("active");
    document.getElementById("page-"+a.dataset.page).style.display = "";
    document.querySelectorAll(".pdf-overlay").forEach(o => o.classList.remove("show"));
    document.getElementById("strategyPanel").style.display = "none";
    document.querySelectorAll(".autocomplete-dropdown").forEach(d => d.style.display = "");
    if (a.dataset.page === "strategy") setTimeout(strRankToScore, 100);
    if (a.dataset.page === "enrollment-plans") setTimeout(loadEnrollmentPlans, 100);
    if (a.dataset.page === "majors") setTimeout(loadMajorDirectory, 100);
    if (a.dataset.page === "supplementary") setTimeout(searchSupplementary, 100);
    if (a.dataset.page === "learning") setTimeout(loadLearningPage, 100);
  });
});
document.querySelectorAll(".pdf-overlay").forEach(o => {
  o.addEventListener("click", function(e) { if (e.target === this) this.classList.remove("show"); });
});

/* ── API helpers ── */
async function apiGet(path) { const r = await fetch(API+path); if(!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }
async function apiPost(path, data, signal) {
  const r = await fetch(API+path, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data), signal});
  if(!r.ok) throw new Error(`HTTP ${r.status}`); return r.json();
}
function destroyChart(k) { if(chartInstances[k]) { chartInstances[k].destroy(); delete chartInstances[k]; } }
function highlightText(t, q) { if(!q) return t; const es=q.replace(/[.*+?^${}()|[\\]\\\\]/g,'\\\\$&'); return t.replace(new RegExp(es,'gi'),m=>'<b>'+m+'</b>'); }

/* ── College Search Autocomplete ── */
function initCollegeSearch(cfg) {
  const s=document.getElementById(cfg.searchId), d=document.getElementById(cfg.dropdownId); let t;
  s.addEventListener("input",function(){ clearTimeout(t); const v=this.value.trim(); if(v.length<1){d.style.display="none";return;}
    t=setTimeout(async()=>{try{const data=await apiGet("/colleges?name="+encodeURIComponent(v));const list=data.rows||data;
      d.innerHTML=list.slice(0,10).map(c=>'<div class="item" data-id="'+c.id+'" data-name="'+c.name+'" data-level="'+(c.level||'')+'" data-loc="'+(c.location||'')+'"><div class="name">'+highlightText(c.name,v)+(c.website?' <a href="'+c.website+'" target="_blank" class="college-site-link" onclick="event.stopPropagation()">🔗</a>':'')+'</div><div class="meta">'+(c.level||'')+' '+(c.location||'')+'</div></div>').join("");
      d.style.display=list.length?"block":"none";
      d.querySelectorAll(".item").forEach(el=>{el.addEventListener("click",function(){document.getElementById(cfg.hiddenId).value=this.dataset.id;s.value=this.dataset.name;d.style.display="none";if(cfg.selectedId){document.getElementById(cfg.selectedId).style.display="inline-flex";document.getElementById(cfg.displayId).textContent=this.dataset.name;}if(cfg.onSelect)cfg.onSelect(this.dataset.id,this.dataset.name);});});
    }catch(e){d.style.display="none";}},250);
  });
  s.addEventListener("blur",()=>setTimeout(()=>d.style.display="none",200));
  s.addEventListener("focus",()=>{if(d.children.length)d.style.display="block";});
  s.addEventListener("click",function(){if(this.value.trim().length>=1&&d.children.length)d.style.display="block";});
}
function clearCollegeSelect(p){document.getElementById(p+"CollegeId").value="";document.getElementById(p+"CollegeName").value="";const sel=document.getElementById(p+"CollegeSelected");if(sel)sel.style.display="none";}
function selectTrendMajor(id,name){document.getElementById("trMajorId").value=id;document.getElementById("trMajorName").value=name;document.getElementById("trMajorNameDisplay").textContent=name;document.getElementById("trMajorSelected").style.display="inline-flex";loadTrends();}

/* ── init ── */
async function init() {
  try{await apiGet("/health");document.getElementById("apiStatus").textContent="API 在线";document.getElementById("apiStatus").style.background="#16a34a";}catch(e){document.getElementById("apiStatus").textContent="API 离线";document.getElementById("apiStatus").style.background="#ef4444";return;}
  initCollegeSearch({searchId:"tdCollegeName",dropdownId:"tdCollegeDropdown",hiddenId:"tdCollegeId",selectedId:"tdCollegeSelected",displayId:"tdCollegeNameDisplay"});
  initCollegeSearch({searchId:"trCollegeName",dropdownId:"trCollegeDropdown",hiddenId:"trCollegeId",selectedId:"trCollegeSelected",displayId:"trCollegeNameDisplay",onSelect:()=>{clearMajorSelect();}});
  initCollegeSearch({searchId:"probCollegeName",dropdownId:"probCollegeDropdown",hiddenId:"probCollegeId",selectedId:"probCollegeSelected",displayId:"probCollegeNameDisplay"});
  initCollegeSearch({searchId:"epCollegeName",dropdownId:"epCollegeDropdown",hiddenId:"epCollegeId",selectedId:"epCollegeSelected",displayId:"epCollegeNameDisplay"});
  initCollegeSearch({searchId:"supCollegeName",dropdownId:"supCollegeDropdown",hiddenId:"supCollegeId",selectedId:"supCollegeSelected",displayId:"supCollegeNameDisplay"});
  initCollegeSearch({searchId:"colName",dropdownId:"colCollegeDropdown",hiddenId:"colCollegeId",onSelect:(id,n)=>{searchColleges();}});
  initMajorAutocomplete();
  initEpMajorSearch();
  initSimAutocomplete();
  initDefaultYear();
  loadOverview();
}
init();

/* ── init helpers ── */
function initDefaultYear(){
  const cy=new Date().getFullYear();
  populateYearDropdowns();
  ['tdYear','epYear','raYear','probYear','browseYear','crawlYear'].forEach(id=>{
    const sel=document.getElementById(id);if(!sel)return;
    for(const o of sel.options){if(parseInt(o.value)===cy){sel.value=cy;break;}}
  });
}

function populateYearDropdowns(){
  const cy=new Date().getFullYear(),years=[];for(let y=cy-3;y<=cy;y++)years.push(String(y));
  [['strTargetYear','str'],['simTargetYear','sim']].forEach(([id,pre])=>{
    const sel=document.getElementById(id);if(!sel)return;
    sel.innerHTML=years.map(y=>'<option value="'+y+'" '+(y===String(cy)?'selected':'')+'>'+y+' 年</option>').join('');
    if(pre==='str')strTargetYear=sel.value;else simTargetYear=sel.value;
  });
  [['strYearSelect','str'],['simYearSelect','sim']].forEach(([id,pre])=>{
    const sel=document.getElementById(id);if(!sel)return;
    sel.innerHTML=years.map(y=>'<option value="'+y+'" '+(y===String(cy)?'selected':'')+'>'+y+' 年</option>').join('');
    if(pre==='str')strYear=sel.value;else simYear=sel.value;
  });
  ['str','sim'].forEach(pre=>{
    const grp=document.getElementById(pre+'MultiYearGroup');if(!grp)return;
    grp.innerHTML=years.map(y=>'<label class="yr-chk"><input type="checkbox" value="'+y+'"> '+y+'</label>').join('');
  });
}

/* ── Major autocomplete ── */
function initMajorAutocomplete(){
  const s=document.getElementById("trMajorName"),d=document.getElementById("trMajorDropdown");let t;
  s.addEventListener("input",function(){clearTimeout(t);const v=this.value.trim();if(v.length<1){d.style.display="none";return;}
    const cid=document.getElementById("trCollegeId").value;
    t=setTimeout(async()=>{try{let list;
      if(cid){const data=await apiGet('/colleges/'+cid+'/majors');list=data.filter(m=>m.name.includes(v)).slice(0,10);}
      else{const data=await apiGet('/majors?name='+encodeURIComponent(v));list=(data.rows||data).slice(0,10);}
      d.innerHTML=list.map(m=>'<div class="item" data-id="'+m.id+'" data-name="'+m.name+'"><div class="name">'+highlightText(m.name,v)+'</div><div class="meta">'+(m.category||'')+'</div></div>').join("");
      d.style.display=list.length?"block":"none";
      d.querySelectorAll(".item").forEach(el=>{el.addEventListener("click",function(){selectTrendMajor(this.dataset.id,this.dataset.name);s.value=this.dataset.name;d.style.display="none";});});
    }catch(e){d.style.display="none";}},250);
  });
  s.addEventListener("blur",()=>setTimeout(()=>d.style.display="none",200));
  s.addEventListener("focus",()=>{if(d.children.length)d.style.display="block";});
  s.addEventListener("click",function(){if(this.value.trim().length>=1&&d.children.length)d.style.display="block";});
}
function clearMajorSelect(){document.getElementById("trMajorId").value="";document.getElementById("trMajorName").value="";const sel=document.getElementById("trMajorSelected");if(sel)sel.style.display="none";}

/* ── Generic rank/score conversion ── */
let strConvLock=false, simConvLock=false;
async function genericRankToScore(pre){const lock=pre+'ConvLock';if(window[lock])return;const r=document.getElementById(pre+'Rank').value.trim();if(!r)return;window[lock]=true;
  try{const d=await apiGet('/convert?rank='+r);if(d&&d.score!=null)document.getElementById(pre+'Score').value=d.score;}catch(e){}finally{window[lock]=false;}
}
async function genericScoreToRank(pre){const lock=pre+'ConvLock';if(window[lock])return;const s=document.getElementById(pre+'Score').value.trim();if(!s)return;window[lock]=true;
  try{const d=await apiGet('/convert?score='+s);if(d&&d.rank!=null)document.getElementById(pre+'Rank').value=d.rank;}catch(e){}finally{window[lock]=false;}
}

/* ── Accuracy detail modal ── */
async function showAccuracyDetail(id) {
  try {
    const r = await fetch(API + '/learner/accuracy/' + id);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const d = await r.json();
    if (d.error) { document.getElementById('accuracyDetailBody').innerHTML = '<p>'+d.error+'</p>'; return; }
    const errStr = d.err_score_rate ? d.err_score_rate+'%' : (d.err_rank ? d.err_rank.toLocaleString()+' 位' : '-');
    let html = '<div class="detail-grid mb-12">';
    html += '<div class="detail-item"><div>院校</div><div class="val" style="font-size:14px">'+d.college_name+'</div></div>';
    html += '<div class="detail-item"><div>目标年份</div><div class="val">'+d.target_year+'</div></div>';
    html += '<div class="detail-item"><div>科类</div><div class="val">'+d.category+'</div></div>';
    html += '</div>';
    html += '<table class="data" style="font-size:12px"><tr><th>指标</th><th>预测值</th><th>实际值</th><th>误差</th></tr>';
    html += '<tr><td>位次</td><td>'+(d.predicted_rank?.toLocaleString()||'-')+'</td><td>'+(d.actual_rank?.toLocaleString()||'-')+'</td><td>'+(d.err_rank?.toLocaleString()||'-')+' 位</td></tr>';
    if(d.predicted_score||d.actual_score)html+='<tr><td>分数</td><td>'+(d.predicted_score||'-')+'</td><td>'+(d.actual_score||'-')+'</td><td>-</td></tr>';
    html += '</table>';
    if(d.bias_correction!=null)html+='<div class="result-box" style="margin-top:12px"><p><strong>偏差修正:</strong> '+(d.bias_correction>0?'+':'')+d.bias_correction.toLocaleString()+'</p><p><strong>反馈时间:</strong> '+(d.feedback_at||'-')+'</p><p><strong>创建时间:</strong> '+(d.created_at||'-')+'</p></div>';
    document.getElementById('accuracyDetailBody').innerHTML = html;
    document.getElementById('accuracyDetailOverlay').classList.add('show');
  } catch(e) {
    document.getElementById('accuracyDetailBody').innerHTML = '<p style="color:#ef4444">加载失败: '+e.message+'</p>';
  }
}
function closeAccuracyDetail() {
  document.getElementById('accuracyDetailOverlay').classList.remove('show');
}
</script>
"""

# 写入完整文件
with open("frontend/dashboard.html", "w", encoding="utf-8") as f:
    f.write(head)
    f.write(missing_html)
    f.write(js_code)
    f.write("\n</body>\n</html>\n")

print("重建完成!")
# 验证
with open("frontend/dashboard.html", "r", encoding="utf-8") as f:
    lines = f.readlines()
print(f"行数: {len(lines)}")
markers = ["loadLearningPage","leAccuracyTable","showAccuracyDetail","multiYearModal","page-learning","page-simulate"]
for m in markers:
    found = any(m in l for l in lines)
    print(f"  {'[OK]' if found else '[MISS]'} {m}")
