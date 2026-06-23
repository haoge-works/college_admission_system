"""完整重建 dashboard.html — 可读多行格式"""
import os

CSS = r""":root{--primary:#1a1a2e;--primary-light:#16213e;--accent:#e94560;--bg:#f0f2f5;--card:#fff;--text:#333;--text-light:#888;--border:#e8e8e8;--radius:12px;--shadow:0 2px 12px rgba(0,0,0,0.06);--green:#22c55e;--yellow:#eab308;--red:#ef4444;--blue:#3b82f6}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;background:var(--bg);color:var(--text);min-height:100vh}
.header{background:linear-gradient(135deg,var(--primary),#0f3460);color:#fff;padding:20px 30px;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px}
.header h1{font-size:22px;font-weight:700}.header .sub{font-size:13px;opacity:.8}.header .badge{background:var(--accent);color:#fff;padding:4px 12px;border-radius:20px;font-size:12px}
.nav{background:var(--card);display:flex;flex-wrap:wrap;gap:2px;padding:0 20px;border-bottom:1px solid var(--border);position:sticky;top:0;z-index:1001}
.nav a{padding:14px 18px;text-decoration:none;color:var(--text-light);font-size:14px;font-weight:500;border-bottom:2px solid transparent;cursor:pointer}
.nav a:hover{color:var(--text);background:#f8f9fa}.nav a.active{color:var(--primary);border-bottom-color:var(--accent);font-weight:600}
.container{max-width:1400px;margin:0 auto;padding:20px}.page{display:none}.page.active{display:block}
.card{background:var(--card);border-radius:var(--radius);padding:24px;margin-bottom:20px;box-shadow:var(--shadow)}
.card h2{font-size:17px;font-weight:600;margin-bottom:16px;color:var(--primary);display:flex;align-items:center;gap:8px}
.card h2 .count{font-size:13px;font-weight:400;color:var(--text-light);background:#f0f2f5;padding:2px 10px;border-radius:10px}
.form-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:14px}
.form-group label{display:block;font-size:12px;font-weight:600;color:var(--text-light);margin-bottom:4px}
.form-group input,.form-group select{width:100%;padding:9px 12px;border:1px solid var(--border);border-radius:6px;font-size:14px}
.form-group input:focus,.form-group select:focus{outline:none;border-color:var(--blue);box-shadow:0 0 0 3px rgba(59,130,246,.15)}
.btn{padding:9px 24px;border:none;border-radius:6px;font-size:14px;font-weight:600;cursor:pointer;display:inline-flex;align-items:center;gap:6px}
.btn-primary{background:var(--primary);color:#fff}.btn-primary:hover{background:#2d2d4e}
.btn-accent{background:var(--accent);color:#fff}.btn-accent:hover{background:#d63850}
.btn-outline{background:transparent;border:1px solid var(--border);color:var(--text)}.btn-outline:hover{background:#f8f9fa}
.btn-sm{padding:6px 14px;font-size:12px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:24px}
.stat{background:var(--card);border-radius:var(--radius);padding:20px 24px;box-shadow:var(--shadow)}
.stat .num{font-size:30px;font-weight:700;color:var(--primary)}.stat .label{font-size:13px;color:var(--text-light);margin-top:4px}
.table-wrap{overflow-x:auto}
table.data{width:100%;border-collapse:collapse;font-size:13px}
table.data th{background:#f8f9fa;text-align:left;padding:10px 12px;font-weight:600;color:var(--text-light);font-size:12px;white-space:nowrap;border-bottom:2px solid var(--border)}
table.data td{padding:10px 12px;border-bottom:1px solid var(--border)}table.data tr:hover{background:#f8f9fa}
table.data .pct{font-weight:600}
.pct-high{color:var(--green)}.pct-mid{color:var(--yellow)}.pct-low{color:var(--red)}
.tag{display:inline-block;padding:2px 10px;border-radius:10px;font-size:12px;font-weight:600}
.tag-reach{background:#fee2e2;color:#dc2626}.tag-match{background:#fef9c3;color:#a16207}.tag-safety{background:#dcfce7;color:#16a34a}.tag-reject{background:#f3f4f6;color:#9ca3af}
.tag-985{background:#dbeafe;color:#2563eb}.tag-211{background:#dbeafe;color:#2563eb}.tag-info{background:#e0e7ff;color:#4338ca}
.chart-box{max-width:100%;height:320px;margin:12px 0}.chart-box-sm{height:260px}
.grid-2{display:grid;grid-template-columns:1fr 1fr;gap:20px}.grid-3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px}
.detail-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px}
.detail-item{padding:12px;background:#f8f9fa;border-radius:8px;text-align:center}
.detail-item .val{font-size:18px;font-weight:700;color:var(--primary);margin-top:4px}
.result-box{background:#f8f9fa;border-radius:8px;padding:16px;margin-top:12px;font-size:13px;line-height:1.8}
.result-box .big{font-size:28px;font-weight:700}
.sim-card{border:1px solid var(--border);border-radius:10px;padding:16px;margin-bottom:10px}
.sim-card .bar-wrap{height:8px;background:#eee;border-radius:4px;overflow:hidden;margin-top:6px}
.sim-card .bar-fill{height:100%;border-radius:4px;transition:width 1s ease}
.sim-card.admitted{border-left:4px solid var(--green)}.sim-card.rejected{border-left:4px solid var(--red)}
.ep-inline-info{font-size:13px;color:var(--text-light);padding:8px 0 4px}
.text-center{text-align:center}.mb-12{margin-bottom:12px}.mt-12{margin-top:12px}.mt-20{margin-top:20px}
.flex{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.gap-8{gap:8px}.hidden{display:none!important}
.loading{text-align:center;padding:40px;color:var(--text-light)}
.loading .spinner{display:inline-block;width:32px;height:32px;border:3px solid var(--border);border-top-color:var(--primary);border-radius:50%;animation:spin .8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.empty-state{text-align:center;padding:40px;color:var(--text-light)}.empty-state .emoji{font-size:48px;margin-bottom:12px}
.pdf-overlay{position:fixed;inset:0;background:rgba(0,0,0,0.6);z-index:1000;display:none;align-items:center;justify-content:center}
.pdf-overlay.show{display:flex}#pdfOverlay{z-index:1002}
.pdf-modal{background:#fff;border-radius:12px;width:90vw;height:90vh;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 8px 40px rgba(0,0,0,0.3)}
.pdf-modal-header{display:flex;align-items:center;justify-content:space-between;padding:12px 20px;border-bottom:1px solid #eee;flex-shrink:0}
.pdf-modal-header h3{margin:0;font-size:16px}.pdf-modal-body{flex:1;min-height:0}.pdf-modal-body iframe{width:100%;height:100%;border:none}
.modal-overlay{position:fixed;inset:0;z-index:1002;background:rgba(0,0,0,0.6);display:none;align-items:center;justify-content:center}
.multi-year-tabs{display:flex;gap:0;border-bottom:2px solid var(--primary);margin-bottom:16px}
.multi-year-tab{padding:8px 20px;font-size:13px;font-weight:500;cursor:pointer;color:var(--text-light);border-bottom:2px solid transparent;margin-bottom:-2px}
.multi-year-tab.active{color:var(--primary);border-bottom-color:var(--primary)}
.multi-year-panel{display:none;max-height:none;overflow-y:auto}.multi-year-panel.active{display:block}
.sub-nav{display:flex;gap:4px;margin-bottom:16px;border-bottom:2px solid var(--border)}
.sub-nav a{padding:10px 18px;text-decoration:none;font-size:13px;font-weight:500;color:var(--text-light);border-bottom:2px solid transparent;cursor:pointer}
.sub-nav a.active{color:var(--primary);border-bottom-color:var(--accent);font-weight:600}
.sub-page{display:none}.sub-page.active{display:block}
.upload-zone{border:2px dashed var(--border);border-radius:12px;padding:40px;text-align:center;cursor:pointer}
.upload-zone:hover{border-color:var(--blue);background:#f8faff}.upload-zone .icon{font-size:48px;margin-bottom:8px}.upload-zone .hint{font-size:13px;color:var(--text-light)}
.autocomplete-wrap{position:relative}
.autocomplete-dropdown{position:absolute;top:100%;left:0;right:0;background:#fff;border:1px solid var(--border);border-radius:6px;max-height:240px;overflow-y:auto;z-index:1000;box-shadow:0 4px 16px rgba(0,0,0,.12);display:none}
.autocomplete-dropdown .item{padding:10px 14px;cursor:pointer;border-bottom:1px solid #f0f0f0;font-size:13px}
.autocomplete-dropdown .item:hover{background:#f0f4ff}.autocomplete-dropdown .item .name{font-weight:600}.autocomplete-dropdown .item .meta{font-size:11px;color:var(--text-light)}
.selected-tag{display:inline-flex;align-items:center;gap:6px;background:#e0e7ff;color:#4338ca;padding:4px 12px;border-radius:6px;font-size:13px;margin-top:6px}
.selected-tag .remove{cursor:pointer;font-size:18px;opacity:.6}.selected-tag .remove:hover{opacity:1}
.yr-chk{font-weight:400;font-size:12px;display:flex;align-items:center;gap:2px;cursor:pointer;padding:2px 8px;border:1px solid #ccc;border-radius:4px;background:#fff}
.yr-chk:hover{border-color:#3b82f6;background:#eff6ff}.yr-chk input{accent-color:#3b82f6;margin:0}
.sup-college{background:var(--primary);color:#fff;padding:12px 16px;font-weight:600;font-size:15px;border-radius:var(--radius) var(--radius) 0 0}
.sup-batch{background:#f8f9fa;padding:8px 16px;font-weight:600;font-size:13px;border-bottom:1px solid var(--border)}
.major-subrow-inner{padding:8px 16px 8px 48px;background:#fafbfc}
@media(max-width:768px){.nav{overflow-x:auto;flex-wrap:nowrap;padding:0 12px}.grid-2,.grid-3{grid-template-columns:1fr}.form-row{grid-template-columns:1fr}}
"""

# HTML 页面
PAGES = r"""
<div class="page active" id="page-overview">
  <div class="stats" id="statsContainer">
    <div class="stat"><div class="icon">🏛</div><div class="num" id="statColleges">-</div><div class="label">院校总数</div></div>
    <div class="stat"><div class="icon">📚</div><div class="num" id="statPlans">-</div><div class="label">招生计划</div></div>
    <div class="stat"><div class="icon">📊</div><div class="num" id="statToudang">-</div><div class="label">投档线记录</div></div>
    <div class="stat"><div class="icon">📋</div><div class="num" id="statSupp">-</div><div class="label">征集志愿</div></div>
  </div>
  <div class="grid-2"><div class="card"><h2>位次分布概览</h2><div class="chart-box"><canvas id="overviewRankChart"></canvas></div></div><div class="card"><h2>近年数据量对比</h2><div class="chart-box"><canvas id="overviewYearChart"></canvas></div></div></div>
  <div class="card"><h2>系统数据总览</h2><div class="result-box" id="overviewSummary">加载中...</div></div>
</div>
<div class="page" id="page-colleges">
  <div class="card"><div class="form-row">
    <div class="form-group"><label>院校名称</label><div class="autocomplete-wrap"><input id="colName" placeholder="输入名称搜索" autocomplete="off"><div class="autocomplete-dropdown" id="colCollegeDropdown"></div></div><input type="hidden" id="colCollegeId" value=""></div>
    <div class="form-group"><label>层次</label><select id="colLevel"><option>全部</option><option>985/211</option><option>211</option><option>211/双一流</option><option>双一流</option><option>普通</option></select></div>
    <div class="form-group"><label>所在地</label><input id="colLocation" placeholder="如：昆明、北京"></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="searchColleges()">查询</button><button class="btn btn-outline" onclick="resetColleges()" style="margin-left:8px">重置</button></div>
  </div></div><div id="collegeResults"></div>
</div>
<div class="page" id="page-toudang">
  <div class="card"><div class="form-row">
    <div class="form-group"><label>年份</label><select id="tdYear"><option value="">请选择年份</option><option>2023</option><option>2024</option><option>2025</option><option>2026</option></select></div>
    <div class="form-group"><label>院校名称</label><div class="autocomplete-wrap"><input id="tdCollegeName" placeholder="输入名称搜索（可选）" autocomplete="off"><div class="autocomplete-dropdown" id="tdCollegeDropdown"></div></div><input type="hidden" id="tdCollegeId" value=""><div id="tdCollegeSelected" class="selected-tag" style="display:none"><span id="tdCollegeNameDisplay"></span><span class="remove" onclick="clearCollegeSelect('td')">&times;</span></div></div>
    <div class="form-group"><label>科类</label><select id="tdCategory"><option value="">全部</option><option>理工</option><option>文史</option></select></div>
    <div class="form-group"><label>区域</label><input id="tdLocation" placeholder="如：昆明、北京（可选）"></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="searchToudang()">查询</button><button class="btn btn-outline" onclick="resetToudang()" style="margin-left:8px">重置</button></div>
  </div></div><div id="toudangResults"></div>
</div>
<div class="page" id="page-supplementary">
  <div class="card"><div class="form-row">
    <div class="form-group"><label>年份</label><select id="supYear"><option value="">请选择年份</option><option>2023</option><option>2024</option><option>2025</option><option>2026</option></select></div>
    <div class="form-group"><label>院校名称</label><div class="autocomplete-wrap"><input id="supCollegeName" placeholder="输入名称搜索（可选）" autocomplete="off"><div class="autocomplete-dropdown" id="supCollegeDropdown"></div></div><input type="hidden" id="supCollegeId" value=""><div id="supCollegeSelected" class="selected-tag" style="display:none"><span id="supCollegeNameDisplay"></span><span class="remove" onclick="clearCollegeSelect('sup')">&times;</span></div></div>
    <div class="form-group"><label>轮次</label><input id="supRound" type="number" placeholder="可选 1-10"></div>
    <div class="form-group"><label>科类</label><select id="supCategory"><option value="">全部</option><option>理工</option><option>文史</option></select></div>
    <div class="form-group"><label>区域</label><input id="supLocation" placeholder="如：昆明、云南（可选）"></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="searchSupplementary()">查询</button><button class="btn btn-outline" onclick="resetSupplementary()" style="margin-left:8px">重置</button></div>
  </div></div><div id="suppResults"></div>
</div>
<div class="page" id="page-enrollment-plans">
  <div class="card"><div class="form-row">
    <div class="form-group"><label>年份</label><select id="epYear"><option value="">请选择年份</option><option>2023</option><option>2024</option><option>2025</option><option>2026</option></select></div>
    <div class="form-group"><label>院校名称</label><div class="autocomplete-wrap"><input id="epCollegeName" placeholder="输入名称搜索" autocomplete="off"><div class="autocomplete-dropdown" id="epCollegeDropdown"></div></div><input type="hidden" id="epCollegeId" value=""><div id="epCollegeSelected" class="selected-tag" style="display:none"><span id="epCollegeNameDisplay"></span><span class="remove" onclick="clearCollegeSelect('ep')">&times;</span></div></div>
    <div class="form-group"><label>所在地</label><input id="epLocation" placeholder="如：昆明、北京（可选）"></div>
    <div class="form-group"><label>专业</label><div class="autocomplete-wrap"><input id="epMajorSearch" placeholder="搜索专业（可选）" autocomplete="off"><div class="autocomplete-dropdown" id="epMajorDropdown"></div></div><input type="hidden" id="epMajorId" value=""></div>
    <div class="form-group"><label>科类</label><select id="epCategory"><option value="">全部</option><option>理工</option><option>文史</option></select></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="loadEnrollmentPlans()">查询</button><button class="btn btn-outline" onclick="resetEnrollmentPlans()" style="margin-left:8px">重置</button></div>
  </div></div>
  <div class="result-meta" id="epMeta" style="display:none"></div><div id="epResults"></div><div id="epPagination" style="display:none"></div>
</div>
<div class="page" id="page-analysis">
  <div class="card"><div class="form-row">
    <div class="form-group"><label>年份</label><select id="raYear"><option value="">请选择年份</option><option>2023</option><option>2024</option><option>2025</option><option>2026</option></select></div>
    <div class="form-group"><label>科类</label><select id="raCategory"><option>理工</option><option>文史</option></select></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="loadRankAnalysis()">分析</button><button class="btn btn-outline" onclick="resetRankAnalysis()" style="margin-left:8px">重置</button></div>
  </div></div><div id="rankAnalysisResults"></div>
</div>
<div class="page" id="page-trends">
  <div class="card"><div class="form-row">
    <div class="form-group"><label>院校名称</label><div class="autocomplete-wrap"><input id="trCollegeName" placeholder="输入名称搜索" autocomplete="off"><div class="autocomplete-dropdown" id="trCollegeDropdown"></div></div><input type="hidden" id="trCollegeId" value=""><div id="trCollegeSelected" class="selected-tag" style="display:none"><span id="trCollegeNameDisplay"></span><span class="remove" onclick="clearCollegeSelect('tr')">&times;</span></div></div>
    <div class="form-group"><label>专业（可选）</label><div class="autocomplete-wrap"><input id="trMajorName" placeholder="选择专业查看其趋势" autocomplete="off"><div class="autocomplete-dropdown" id="trMajorDropdown"></div></div><input type="hidden" id="trMajorId" value=""><div id="trMajorSelected" class="selected-tag" style="display:none"><span id="trMajorNameDisplay"></span><span class="remove" onclick="clearCollegeSelect('trMajor')">&times;</span></div></div>
    <div class="form-group"><label>科类</label><select id="trCategory" style="max-width:100px"><option value="">全部</option><option>理工</option><option>文史</option></select></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="loadTrends()">查看趋势</button><button class="btn btn-outline" onclick="resetTrends()" style="margin-left:8px">重置</button></div>
  </div></div><div id="trendsResults"></div>
</div>
"""

# 策略+模拟+概率+捡漏+专业+维护+学习页面
MORE_PAGES = r"""
<div class="page" id="page-strategy">
  <div class="card"><h2>冲稳保推荐配置</h2><div class="form-row">
    <div class="form-group"><label>位次</label><input id="strRank" type="number" oninput="strRankToScore()" placeholder="输入位次"></div>
    <div class="form-group"><label>分数</label><input id="strScore" type="number" step="0.1" oninput="strScoreToRank()" placeholder="输入分数"></div>
    <div class="form-group"><label>推荐数量 (每组)</label><input id="strTopN" value="8" type="number"></div>
    <div class="form-group"><label>预测目标年份</label><select id="strTargetYear" onchange="strTargetYear=this.value"></select></div>
    <div class="form-group"><label>参考历史年份</label><div style="display:flex;align-items:center;gap:8px"><select id="strYearSelect" onchange="updateStrYear()"></select><label style="font-weight:400;font-size:12px;cursor:pointer;display:flex;align-items:center;gap:2px"><input type="checkbox" id="strMultiYear" onchange="toggleStrMultiYear()"> 多年对比</label></div><div id="strMultiYearGroup" style="display:none;flex-wrap:wrap;gap:4px;margin-top:4px"></div></div>
    <div class="form-group"><label>科类</label><select id="strCategory" onchange="strRankToScore()"><option>理工</option><option>文史</option><option value="">全部</option></select></div>
    <div class="form-group"><label>选科</label><div style="display:flex;flex-wrap:wrap;gap:4px" id="strSubjects"><label class="yr-chk"><input type="checkbox" value="物理" onchange="updateStrSubjects()"> 物理</label><label class="yr-chk"><input type="checkbox" value="历史" onchange="updateStrSubjects()"> 历史</label><label class="yr-chk"><input type="checkbox" value="化学" onchange="updateStrSubjects()"> 化学</label><label class="yr-chk"><input type="checkbox" value="生物" onchange="updateStrSubjects()"> 生物</label><label class="yr-chk"><input type="checkbox" value="政治" onchange="updateStrSubjects()"> 政治</label><label class="yr-chk"><input type="checkbox" value="地理" onchange="updateStrSubjects()"> 地理</label></div><input type="hidden" id="strSubjectsValue" value=""></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-accent" onclick="loadStrategy()">开始推荐</button><button class="btn btn-outline" onclick="resetStrategy()" style="margin-left:8px">重置</button></div>
  </div></div><div id="strategyResults"></div>
</div>
<div class="page" id="page-simulate">
  <div class="card"><div class="form-row">
    <div class="form-group"><label>位次</label><input id="simRank" type="number" oninput="genericRankToScore('sim')" placeholder="输入位次"></div>
    <div class="form-group"><label>分数</label><input id="simScore" type="number" step="0.1" oninput="genericScoreToRank('sim')" placeholder="输入分数"></div>
    <div class="form-group"><label>科类</label><select id="simCategory"><option value="">全部</option><option>理工</option><option>文史</option></select></div>
    <div class="form-group"><label>选科</label><div style="display:flex;flex-wrap:wrap;gap:4px" id="simSubjects"><label class="yr-chk"><input type="checkbox" value="物理" onchange="updateSimSubjects()"> 物理</label><label class="yr-chk"><input type="checkbox" value="历史" onchange="updateSimSubjects()"> 历史</label><label class="yr-chk"><input type="checkbox" value="化学" onchange="updateSimSubjects()"> 化学</label><label class="yr-chk"><input type="checkbox" value="生物" onchange="updateSimSubjects()"> 生物</label><label class="yr-chk"><input type="checkbox" value="政治" onchange="updateSimSubjects()"> 政治</label><label class="yr-chk"><input type="checkbox" value="地理" onchange="updateSimSubjects()"> 地理</label></div><input type="hidden" id="simSubjectsValue" value=""></div>
    <div class="form-group"><label>专业</label><div class="autocomplete-wrap"><input id="simMajorSearch" placeholder="输入专业搜索" autocomplete="off"><div class="autocomplete-dropdown" id="simMajorDropdown"></div></div><input type="hidden" id="simMajorId" value=""></div>
    <div class="form-group"><label>意向城市</label><div class="autocomplete-wrap"><input id="simLocationSearch" placeholder="输入城市搜索" autocomplete="off"><div class="autocomplete-dropdown" id="simLocationDropdown"></div></div><input type="hidden" id="simLocation" value=""></div>
    <div class="form-group"><label>院校列表</label><div class="autocomplete-wrap"><input id="simCollegeSearch" placeholder="输入院校名称添加" autocomplete="off"><div class="autocomplete-dropdown" id="simCollegeDropdown"></div></div><input type="hidden" id="simColleges" value=""><div id="simCollegeTags" style="display:flex;flex-wrap:wrap;gap:4px;margin-top:4px"></div></div>
    <div class="form-group"><label>预测目标年份</label><select id="simTargetYear"></select></div>
    <div class="form-group"><label>参考历史年份</label><select id="simYearSelect" onchange="updateSimYear()"></select><label style="cursor:pointer"><input type="checkbox" id="simMultiYear" onchange="toggleSimMultiYear()"> 多年对比</label><div id="simMultiYearGroup" style="display:none;flex-wrap:wrap;gap:4px;margin-top:4px"></div></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-accent" onclick="runSimulation()">开始模拟</button><button class="btn btn-outline" onclick="resetSimulation()" style="margin-left:8px">重置</button></div>
  </div></div><div id="simResults"></div>
</div>
<div class="page" id="page-probability">
  <div class="card"><div class="form-row">
    <div class="form-group"><label>院校名称</label><div class="autocomplete-wrap"><input id="probCollegeName" placeholder="输入名称搜索" autocomplete="off"><div class="autocomplete-dropdown" id="probCollegeDropdown"></div></div><input type="hidden" id="probCollegeId" value=""><div id="probCollegeSelected" class="selected-tag" style="display:none"><span id="probCollegeNameDisplay"></span><span class="remove" onclick="clearCollegeSelect('prob')">&times;</span></div></div>
    <div class="form-group"><label>位次</label><input id="probRank" type="number" placeholder="输入位次"></div>
    <div class="form-group"><label>分数</label><input id="probScore" type="number" step="0.1" placeholder="输入分数"></div>
    <div class="form-group"><label>科类</label><select id="probCategory"><option value="">全部</option><option>理工</option><option>文史</option></select></div>
    <div class="form-group"><label>年份</label><select id="probYear"><option value="">请选择年份</option><option>2023</option><option>2024</option><option>2025</option><option>2026</option></select></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="queryProbability()">查询</button><button class="btn btn-outline" onclick="resetProbability()" style="margin-left:8px">重置</button></div>
  </div></div><div id="probResults"></div>
</div>
<div class="page" id="page-bargain">
  <div class="card"><h2>捡漏分析 <span class="count" style="font-weight:400">低分高报机会挖掘</span></h2><div class="form-row">
    <div class="form-group"><label>位次范围（可选）</label><div class="flex gap-8"><input id="bgRankMin" type="number" placeholder="最小位次" style="flex:1"><input id="bgRankMax" type="number" placeholder="最大位次" style="flex:1"></div></div>
    <div class="form-group"><label>分数范围（可选）</label><div class="flex gap-8"><input id="bgScoreMin" type="number" placeholder="最低分" step="0.1" style="flex:1"><input id="bgScoreMax" type="number" placeholder="最高分" step="0.1" style="flex:1"></div></div>
    <div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-accent" onclick="loadBargain()">开始分析</button><button class="btn btn-outline" onclick="resetBargain()" style="margin-left:8px">重置</button></div>
  </div></div><div id="bargainResults"></div>
</div>
<div class="page" id="page-majors">
  <div class="card"><h2>专业目录 <span class="count">按学科门类分类</span></h2><div style="display:flex;gap:12px;flex-wrap:wrap" id="disciplineSidebar"></div></div>
  <div id="majorListPanel"></div>
</div>
<div class="page" id="page-maintenance">
  <div class="card"><h2>数据维护 <span class="count">需验证编辑密码</span></h2>
    <div class="sub-nav" id="maintNav"><a class="active" data-sub="overview">概览</a><a data-sub="browse">浏览/编辑</a><a data-sub="upload">上传文件</a><a data-sub="crawler">爬虫管理</a><a data-sub="anomaly">异常日志</a></div>
    <div class="sub-page active" id="sub-overview"><div class="result-box" id="maintOverview"></div></div>
    <div class="sub-page" id="sub-browse"><div id="browsePanel"></div></div>
    <div class="sub-page" id="sub-upload"><div class="upload-zone" id="uploadZone" onclick="document.getElementById('fileInput').click()"><div class="icon">📂</div><p><strong>点击选择文件或拖拽到此处</strong></p><p class="hint">CSV、JSON、PDF、Excel</p><input type="file" id="fileInput" accept=".csv,.json,.pdf,.xlsx,.xls" style="display:none" onchange="handleUpload(this.files[0])"></div><div id="uploadStatus"></div><div id="uploadPreview"></div><div id="uploadActions" class="hidden"><div class="form-row"><div class="form-group"><label>导入到表</label><select id="importTable"></select></div><div class="form-group" style="display:flex;align-items:flex-end;gap:8px"><button class="btn btn-primary" onclick="confirmImport()">确认导入</button><button class="btn btn-outline" onclick="resetUpload()">取消</button></div></div></div></div>
    <div class="sub-page" id="sub-crawler"><div id="crawlerPanel"></div></div>
    <div class="sub-page" id="sub-anomaly"><div class="form-row"><div class="form-group"><label>表名</label><select id="anomalyTable"></select></div><div class="form-group"><label>年份</label><input id="anomalyYear" placeholder="可选" style="max-width:100px"></div><div class="form-group"><label>级别</label><select id="anomalySeverity"><option value="">全部</option><option>warning</option><option>error</option></select></div><div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="loadAnomalies()">查询</button></div></div></div>
  </div>
  <div id="anomalyStats" style="margin:0 0 12px 24px;font-size:13px;color:var(--text-light)"></div>
  <div class="table-wrap" id="anomalyList"></div>
</div>
<div class="page" id="page-learning">
  <div class="card"><h2>📊 自适应学习引擎 <span class="count" id="leStatus">检测中...</span></h2>
    <div class="detail-grid" style="grid-template-columns:repeat(auto-fit,minmax(200px,1fr))"><div class="detail-item"><div>状态</div><div class="val" id="leStatusVal">-</div></div><div class="detail-item"><div>预测功能</div><div class="val" id="lePredVal">-</div></div><div class="detail-item"><div>异常检测</div><div class="val" id="leAnomVal">-</div></div><div class="detail-item"><div>学习库</div><div class="val" id="leBqVal">-</div></div><div class="detail-item"><div>异常记录数</div><div class="val" id="leAnomCount">-</div></div></div>
  </div>
  <div class="grid-2">
    <div class="card"><h3>🔮 批量预测</h3><div class="form-row" style="grid-template-columns:repeat(auto-fit,minmax(130px,1fr))"><div class="form-group"><label>科类</label><select id="leBatchCat"><option>理工</option><option>文史</option></select></div><div class="form-group"><label>年份</label><select id="leBatchYear"><option>2025</option><option>2026</option><option>2027</option></select></div><div class="form-group"><label>院校</label><div class="autocomplete-wrap"><input id="leCollegeInput" placeholder="输入名称搜索" autocomplete="off"><div class="autocomplete-dropdown" id="leCollegeDropdown"></div></div><input type="hidden" id="leCollegeId" value=""></div><div class="form-group"><label>专业</label><div class="autocomplete-wrap"><input id="leMajorInput" placeholder="输入专业名搜索" autocomplete="off"><div class="autocomplete-dropdown" id="leMajorDropdown"></div></div><input type="hidden" id="leMajorId" value=""></div><div class="form-group"><label>地区</label><div class="autocomplete-wrap"><input id="leLocationInput" placeholder="如：昆明" autocomplete="off"><div class="autocomplete-dropdown" id="leLocationDropdown"></div></div></div><div class="form-group" style="display:flex;align-items:flex-end"><button class="btn btn-primary" onclick="lePage=1;loadLearningBatchPredict()">🔍 查询</button></div></div>
    <div id="leBatchResult" style="font-size:13px;color:var(--text-light)">输入筛选条件后点击查询</div><div id="leBatchPagination" style="margin-top:12px;display:flex;justify-content:center;align-items:center;gap:8px"></div></div>
    <div class="card"><h3>⚠️ 最近异常</h3><div id="leRecentAnomalies" style="font-size:13px">加载中...</div></div>
  </div>
  <div class="grid-2" style="margin-top:20px">
    <div class="card"><h3>📐 预测模型说明</h3><div style="font-size:13px;color:var(--text-light);line-height:1.8"><p><strong>EMA 指数平滑</strong> — 对历史录取位次做加权平均，近期年份权重更大（α = 0.6）。</p><p><strong>偏差自学习</strong> — 每次真实数据回传后，用预测误差的 EMA 修正未来预测。</p><p><strong>正态 CDF 概率</strong> — z-score → Φ(z)。</p><p><strong>置信区间</strong> — 基于历史位次波动给出 95% 置信区间。</p></div></div>
    <div class="card"><h3>🎯 预测精度反馈</h3><div id="leAccuracyTable" style="font-size:13px;max-height:300px;overflow-y:auto">加载中...</div></div>
  </div>
</div>
"""

MODALS = r"""
<div class="pdf-overlay" id="dbTablesOverlay"><div class="pdf-modal" style="max-width:600px;height:auto;margin:auto"><div class="pdf-modal-header"><h3>表数据</h3><button class="btn btn-sm" onclick="document.getElementById('dbTablesOverlay').classList.remove('show')" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px;max-height:60vh;overflow-y:auto" id="dbTablesBody"></div></div></div>
<div class="pdf-overlay" id="majorDetailOverlay"><div class="pdf-modal" style="max-width:600px;height:auto;margin:auto"><div class="pdf-modal-header"><h3 id="majorDetailTitle">专业详情</h3><button class="btn btn-sm" onclick="closeMajorDetail()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px" id="majorDetailBody"></div></div></div>
<div class="pdf-overlay" id="dataInfoOverlay"><div class="pdf-modal" style="max-width:640px;height:auto;margin:auto"><div class="pdf-modal-header"><h3>📊 数据年份概览</h3><button class="btn btn-sm" onclick="closeDataInfo()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px" id="dataInfoBody"></div></div></div>
<div class="pdf-overlay" id="editModal"><div class="pdf-modal" style="max-width:720px;height:auto;margin:auto"><div class="pdf-modal-header"><h3 id="editModalTitle">编辑记录</h3><button class="btn btn-sm" onclick="closeEditModal()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px;max-height:70vh;overflow-y:auto" id="editModalBody"></div></div></div>
<div class="pdf-overlay" id="pdfOverlay"><div class="pdf-modal"><div class="pdf-modal-header"><h3>📄 原始文档</h3><div class="actions"><a id="pdfDownloadLink" class="btn btn-sm btn-primary" download>下载</a><button class="btn btn-sm" onclick="document.getElementById('pdfOverlay').classList.remove('show')" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div></div><div class="pdf-modal-body"><iframe id="pdfViewer" src="about:blank"></iframe></div></div></div>
<div id="multiYearModal" class="modal-overlay" style="display:none"><div class="pdf-modal" style="max-width:1000px;height:auto;max-height:90vh;margin:auto"><div class="pdf-modal-header"><h3>📊 多年对比分析</h3><button class="btn btn-sm" onclick="closeMultiYearModal()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div class="multi-year-tabs" id="multiYearTabs"></div><div id="multiYearPanels" style="padding:0 16px 16px"></div></div></div>
<div class="pdf-overlay" id="accuracyDetailOverlay"><div class="pdf-modal" style="max-width:640px;height:auto;margin:auto"><div class="pdf-modal-header"><h3>🎯 预测精度明细</h3><button class="btn btn-sm" onclick="closeAccuracyDetail()" style="background:#ef4444;color:#fff;border:none">✕ 关闭</button></div><div style="padding:20px" id="accuracyDetailBody">加载中...</div></div></div>
"""

JS = r"""
const API="http://localhost:8089",PROVINCE_ID=1;
let chartInstances={},_lastStrategyData=null,nameCache={},websiteCache={};
let strYear="",strMultiMode=false,strTargetYear="",simYear="",simMultiMode=false,simTargetYear="";
let uploadFileId=null,uploadTable=null,_lastParseMapping={};
let tdPage=1,tdTotal=0,tdParams="",_epPage=1,_supCatDetailLoaded=false,lePage=1;

document.querySelectorAll("#mainNav a").forEach(a=>{a.addEventListener("click",()=>{
  document.querySelectorAll("#mainNav a").forEach(x=>x.classList.remove("active"));a.classList.add("active");
  document.querySelectorAll(".page").forEach(p=>{p.classList.remove("active");p.style.display="none"});
  document.getElementById("page-"+a.dataset.page).classList.add("active");document.getElementById("page-"+a.dataset.page).style.display="";
  document.querySelectorAll(".pdf-overlay").forEach(o=>o.classList.remove("show"));document.querySelectorAll(".autocomplete-dropdown").forEach(d=>d.style.display="");
  if(a.dataset.page==="strategy")setTimeout(strRankToScore,100);if(a.dataset.page==="enrollment-plans")setTimeout(loadEnrollmentPlans,100);
  if(a.dataset.page==="majors")setTimeout(loadMajorDirectory,100);if(a.dataset.page==="supplementary")setTimeout(searchSupplementary,100);
  if(a.dataset.page==="learning")setTimeout(loadLearningPage,100)
})});
document.querySelectorAll(".pdf-overlay").forEach(o=>{o.addEventListener("click",function(e){if(e.target===this)this.classList.remove("show")})});

async function apiGet(p){const r=await fetch(API+p);if(!r.ok)throw new Error("HTTP "+r.status);return r.json()}
async function apiPost(p,d,s){const r=await fetch(API+p,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(d),signal:s});if(!r.ok)throw new Error("HTTP "+r.status);return r.json()}
function destroyChart(k){if(chartInstances[k]){chartInstances[k].destroy();delete chartInstances[k]}}
function highlightText(t,q){if(!q)return t;return t.replace(new RegExp(q.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"),"gi"),m=>"<b>"+m+"</b>")}

function initCollegeSearch(c){const s=document.getElementById(c.searchId),d=document.getElementById(c.dropdownId);let t;
  s.addEventListener("input",function(){clearTimeout(t);const v=this.value.trim();if(v.length<1){d.style.display="none";return}
    t=setTimeout(async()=>{try{const r=await apiGet("/colleges?name="+encodeURIComponent(v));const l=r.rows||r;
      d.innerHTML=l.slice(0,10).map(x=>'<div class="item" data-id="'+x.id+'" data-name="'+x.name+'" data-level="'+(x.level||"")+'" data-loc="'+(x.location||"")+'"><div class="name">'+highlightText(x.name,v)+'</div><div class="meta">'+(x.level||"")+" "+(x.location||"")+'</div></div>').join("");
      d.style.display=l.length?"block":"none";
      d.querySelectorAll(".item").forEach(el=>{el.addEventListener("click",function(){
        document.getElementById(c.hiddenId).value=this.dataset.id;s.value=this.dataset.name;d.style.display="none";
        if(c.selectedId){document.getElementById(c.selectedId).style.display="inline-flex";document.getElementById(c.displayId).textContent=this.dataset.name}
        if(c.onSelect)c.onSelect(this.dataset.id,this.dataset.name)
      })})
    }catch(e){d.style.display="none"}},250)
  });s.addEventListener("blur",()=>setTimeout(()=>d.style.display="none",200));
  s.addEventListener("focus",()=>{if(d.children.length)d.style.display="block"});
  s.addEventListener("click",function(){if(this.value.trim().length>=1&&d.children.length)d.style.display="block"})
}
function clearCollegeSelect(p){const e=document.getElementById(p+"CollegeId");if(e)e.value="";const n=document.getElementById(p+"CollegeName");if(n)n.value="";const s=document.getElementById(p+"CollegeSelected");if(s)s.style.display="none"}
function clearMajorSelect(){document.getElementById("trMajorId").value="";document.getElementById("trMajorName").value="";const s=document.getElementById("trMajorSelected");if(s)s.style.display="none"}
function selectTrendMajor(id,n){document.getElementById("trMajorId").value=id;document.getElementById("trMajorName").value=n;document.getElementById("trMajorNameDisplay").textContent=n;document.getElementById("trMajorSelected").style.display="inline-flex";loadTrends()}

async function init(){try{await apiGet("/health");document.getElementById("apiStatus").textContent="API 在线";document.getElementById("apiStatus").style.background="#16a34a"}catch(e){document.getElementById("apiStatus").textContent="API 离线";document.getElementById("apiStatus").style.background="#ef4444";return}
  initCollegeSearch({searchId:"tdCollegeName",dropdownId:"tdCollegeDropdown",hiddenId:"tdCollegeId",selectedId:"tdCollegeSelected",displayId:"tdCollegeNameDisplay"});
  initCollegeSearch({searchId:"trCollegeName",dropdownId:"trCollegeDropdown",hiddenId:"trCollegeId",selectedId:"trCollegeSelected",displayId:"trCollegeNameDisplay",onSelect:()=>{clearMajorSelect()}});
  initCollegeSearch({searchId:"probCollegeName",dropdownId:"probCollegeDropdown",hiddenId:"probCollegeId",selectedId:"probCollegeSelected",displayId:"probCollegeNameDisplay"});
  initCollegeSearch({searchId:"epCollegeName",dropdownId:"epCollegeDropdown",hiddenId:"epCollegeId",selectedId:"epCollegeSelected",displayId:"epCollegeNameDisplay"});
  initCollegeSearch({searchId:"supCollegeName",dropdownId:"supCollegeDropdown",hiddenId:"supCollegeId",selectedId:"supCollegeSelected",displayId:"supCollegeNameDisplay"});
  initCollegeSearch({searchId:"colName",dropdownId:"colCollegeDropdown",hiddenId:"colCollegeId",onSelect:(id,n)=>{searchColleges()}});
  initMajorAutocomplete();initEpMajorSearch();initSimAutocomplete();initDefaultYear();loadOverview()
}
init();

function initDefaultYear(){populateYearDropdowns();["tdYear","epYear","raYear","probYear","browseYear","crawlYear"].forEach(id=>{const s=document.getElementById(id);if(!s)return;for(const o of s.options){if(parseInt(o.value)===new Date().getFullYear()){s.value=o.value;break}}})}
function populateYearDropdowns(){const cy=String(new Date().getFullYear()),y=[];for(let i=cy-3;i<=cy;i++)y.push(String(i));
  [["strTargetYear","str"],["simTargetYear","sim"]].forEach(([id,pre])=>{const s=document.getElementById(id);if(!s)return;s.innerHTML=y.map(x=>'<option value="'+x+'" '+(x===cy?"selected":"")+">"+x+' 年</option>').join("");if(pre==="str")strTargetYear=s.value;else simTargetYear=s.value});
  [["strYearSelect","str"],["simYearSelect","sim"]].forEach(([id,pre])=>{const s=document.getElementById(id);if(!s)return;s.innerHTML=y.map(x=>'<option value="'+x+'" '+(x===cy?"selected":"")+">"+x+' 年</option>').join("");if(pre==="str")strYear=s.value;else simYear=s.value});
  ["str","sim"].forEach(pre=>{const g=document.getElementById(pre+"MultiYearGroup");if(!g)return;g.innerHTML=y.map(x=>'<label class="yr-chk"><input type="checkbox" value="'+x+'"> '+x+"</label>").join("")})
}

async function loadOverview(){try{const[c,p,t,s]=await Promise.all([apiGet("/colleges?page=1&size=1"),apiGet("/enrollment-plans?year=2024&page=1&size=1"),apiGet("/toudang-lines?year=2024&page=1&size=1"),apiGet("/supplementary?year=2024&page=1&size=1")]);
  document.getElementById("statColleges").textContent=c.total||c.length||0;document.getElementById("statPlans").textContent=p.total||p.length||0;
  document.getElementById("statToudang").textContent=t.total||t.length||0;document.getElementById("statSupp").textContent=s.total||s.length||0}catch(e){}}

async function searchColleges(page){const el=document.getElementById("collegeResults");if(page==null)page=1;const n=document.getElementById("colName").value.trim(),l=document.getElementById("colLevel").value,loc=document.getElementById("colLocation").value.trim();
  el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{let u="/colleges?page="+page+"&size=20";if(n)u+="&name="+encodeURIComponent(n);if(l)u+="&level="+l;if(loc)u+="&location="+encodeURIComponent(loc);const d=await apiGet(u);const rows=d.rows||d;
    if(!rows.length){el.innerHTML='<div class="empty-state"><p>无结果</p></div>';return}
    let h='<div class="card"><table class="data"><tr><th>院校</th><th>层次</th><th>所在地</th></tr>';for(const c of rows)h+='<tr><td><strong>'+c.name+'</strong></td><td>'+(c.level||"-")+"</td><td>"+(c.location||"-")+"</td></tr>";h+="</table></div>";el.innerHTML=h
  }catch(e){el.innerHTML='<div class="empty-state"><p>请求失败: '+e.message+"</p></div>"}
}
function resetColleges(){document.getElementById("colName").value="";document.getElementById("colCollegeId").value="";document.getElementById("colLevel").value="";document.getElementById("colLocation").value="";document.getElementById("collegeResults").innerHTML=""}

async function searchToudang(page){const el=document.getElementById("toudangResults");if(page==null){tdPage=1;tdTotal=0}else tdPage=page;el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{const y=document.getElementById("tdYear").value;if(!y){el.innerHTML='<div class="empty-state"><p>请先选择年份</p></div>';return}
    const cid=document.getElementById("tdCollegeId").value.trim(),cat=document.getElementById("tdCategory").value,loc=document.getElementById("tdLocation").value.trim();
    let u="/toudang-lines?year="+y+"&page="+tdPage+"&size=30";if(cid)u+="&college_id="+cid;if(cat)u+="&category="+cat;if(loc)u+="&location="+encodeURIComponent(loc);
    const d=await apiGet(u);const rows=d.rows||[];tdTotal=d.total||0;if(!rows.length){el.innerHTML='<div class="empty-state"><p>无数据</p></div>';return}
    let h='<div class="card"><table class="data"><tr><th>院校</th><th>批次</th><th>科类</th><th>最低分</th><th>最高分</th><th>最低位次</th></tr>';
    for(const r of rows)h+='<tr><td>'+r.college_name+"</td><td>"+r.batch_name+"</td><td>"+r.category+"</td><td>"+(r.min_score||"-")+"</td><td>"+(r.max_score||"-")+"</td><td>"+(r.min_rank?r.min_rank.toLocaleString():"-")+"</td></tr>";
    h+="</table></div>";el.innerHTML=h
  }catch(e){el.innerHTML='<div class="empty-state"><p>请求失败: '+e.message+"</p></div>"}
}
function resetToudang(){document.getElementById('tdCollegeName').value='';document.getElementById('tdCollegeId').value='';document.getElementById('tdLocation').value='';document.getElementById('tdYear').value='';document.getElementById('tdCategory').value='';const s=document.getElementById('tdCollegeSelected');if(s)s.style.display='none';tdPage=1;tdTotal=0;document.getElementById('toudangResults').innerHTML=''}

async function searchSupplementary(page){const el=document.getElementById("suppResults");el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{const y=document.getElementById("supYear").value;if(!y){el.innerHTML='<div class="empty-state"><p>请先选择年份</p></div>';return}
    const cid=document.getElementById("supCollegeId").value.trim(),round=document.getElementById("supRound").value.trim(),cat=document.getElementById("supCategory").value.trim();if(page==null)page=1;
    let u="/supplementary?year="+y+"&page="+page+"&size=30";if(cid)u+="&college_id="+cid;if(round)u+="&round_number="+round;if(cat)u+="&category="+encodeURIComponent(cat);
    const resp=await apiGet(u);const rows=Array.isArray(resp)?resp:(resp.rows||[]);const total=Array.isArray(resp)?resp.length:(resp.total||0);
    if(!total){el.innerHTML='<div class="empty-state"><p>无征集志愿数据</p></div>';return}
    let h='<div class="card"><h2>'+y+'年征集志愿 <span class="count">'+total+' 条</span></h2><table class="data"><tr><th>院校</th><th>批次</th><th>缺额</th><th>科类</th><th>轮次</th></tr>';
    for(const r of rows)h+='<tr><td>'+r.college_name+"</td><td>"+r.batch_name+"</td><td>"+r.vacancy_count+"</td><td>"+r.student_category+"</td><td>"+r.round_number+"</td></tr>";h+="</table></div>";el.innerHTML=h
  }catch(e){el.innerHTML='<div class="empty-state"><p>请求失败: '+e.message+"</p></div>"}
}
function resetSupplementary(){document.getElementById('supCollegeName').value='';document.getElementById('supCollegeId').value='';document.getElementById('supRound').value='';document.getElementById('supLocation').value='';document.getElementById('supYear').value='';document.getElementById('supCategory').value='';const s=document.getElementById('supCollegeSelected');if(s)s.style.display='none';document.getElementById('suppResults').innerHTML=''}

async function loadEnrollmentPlans(){const el=document.getElementById("epResults");el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{const y=document.getElementById("epYear").value;if(!y){el.innerHTML='<div class="empty-state"><p>请先选择年份</p></div>';return}
    const cid=document.getElementById("epCollegeId").value,loc=document.getElementById("epLocation").value.trim(),cat=document.getElementById("epCategory").value,mid=document.getElementById("epMajorId").value;
    let u="/enrollment-plans?year="+y+"&page="+_epPage+"&size=20";if(cid)u+="&college_id="+cid;if(mid)u+="&major_id="+mid;if(loc)u+="&location="+encodeURIComponent(loc);if(cat)u+="&category="+encodeURIComponent(cat);
    const d=await apiGet(u);const rows=d.rows||[];if(!rows.length){el.innerHTML='<div class="empty-state"><p>无招生计划数据</p></div>';return}
    let h='<div class="card"><table class="data"><tr><th>院校</th><th>专业</th><th>批次</th><th>科类</th><th>计划人数</th></tr>';
    for(const r of rows)h+='<tr><td>'+r.college_name+"</td><td>"+(r.major_name||"-")+"</td><td>"+(r.batch_name||"-")+"</td><td>"+r.student_category+"</td><td>"+(r.planned_count||0)+"</td></tr>";h+="</table></div>";el.innerHTML=h
  }catch(e){el.innerHTML='<div class="empty-state"><p>请求失败: '+e.message+"</p></div>"}
}
function epGoToPage(p){_epPage=p;loadEnrollmentPlans()}

async function loadRankAnalysis(){const el=document.getElementById("rankAnalysisResults");el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{const y=document.getElementById("raYear").value;if(!y){el.innerHTML='<div class="empty-state"><p>请先选择年份</p></div>';return}
    const cat=document.getElementById("raCategory").value;const d=await apiGet("/predictions/1/"+y+"/rank-analysis?category="+encodeURIComponent(cat));const segs=d.score_segments||[];
    if(!segs.length){el.innerHTML='<div class="empty-state"><p>暂无数据</p></div>';return}
    let h='<div class="card"><h2>一分一段表 ('+y+"年"+cat+')</h2><table class="data"><tr><th>分数</th><th>人数</th><th>累计</th></tr>';
    for(const s of segs.slice(0,30))h+='<tr><td>'+s.score+"</td><td>"+s.count+"</td><td>"+s.cumulative+"</td></tr>";h+="</table></div>";el.innerHTML=h
  }catch(e){el.innerHTML='<div class="empty-state"><p>分析失败: '+e.message+"</p></div>"}
}
function resetRankAnalysis(){document.getElementById('raYear').value='';document.getElementById('raCategory').value='理工';document.getElementById('rankAnalysisResults').innerHTML=''}

async function loadTrends(){const el=document.getElementById("trendsResults"),cid=document.getElementById("trCollegeId").value,mid=document.getElementById("trMajorId").value.trim(),cat=document.getElementById("trCategory").value;
  if(!cid){el.innerHTML='<div class="empty-state"><p>请先选择院校</p></div>';return}el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{let u="/analysis/trends/"+cid;const p=[];if(mid)p.push("major_id="+mid);if(cat)p.push("category="+encodeURIComponent(cat));if(p.length)u+="?"+p.join("&");
    const[college,data]=await Promise.all([apiGet("/colleges/"+cid),apiGet(u)]);const td=data.toudang_trends||{};const y=td.years||[],sc=td.yearly_score||[],rk=td.yearly_rank||[];
    let h='<div class="card"><h2>趋势分析</h2><div class="detail-grid mb-12"><div class="detail-item"><div>位次趋势</div><div class="val">'+(td.rank_trend||"数据不足")+"</div></div></div><div class=\"grid-2\"><div><h3>分数变化</h3><div class=\"chart-box chart-box-sm\"><canvas id=\"trendScoreChart\"></canvas></div></div><div><h3>位次变化</h3><div class=\"chart-box chart-box-sm\"><canvas id=\"trendRankChart\"></canvas></div></div></div></div>";
    el.innerHTML=h;
    if(y.length>0&&sc.filter(x=>x!=null).length>0){destroyChart("trendScore");chartInstances.trendScore=new Chart(document.getElementById("trendScoreChart"),{type:"line",data:{labels:y,datasets:[{label:"平均分",data:sc,borderColor:"#3b82f6",fill:true,tension:.3}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}}}})}
    if(y.length>0&&rk.filter(x=>x!=null).length>0){destroyChart("trendRank");chartInstances.trendRank=new Chart(document.getElementById("trendRankChart"),{type:"line",data:{labels:y,datasets:[{label:"最低位次",data:rk,borderColor:"#e94560",fill:true,tension:.3}]},options:{responsive:true,maintainAspectRatio:false,scales:{y:{reverse:true}}}})}
  }catch(e){el.innerHTML='<div class="card"><div class="empty-state"><p>加载失败: '+e.message+"</p></div></div>"}
}
function resetTrends(){["trCollegeName","trCollegeId","trMajorName","trMajorId","trCategory"].forEach(id=>{const e=document.getElementById(id);if(e)e.value=""});["trCollegeSelected","trMajorSelected"].forEach(id=>{const s=document.getElementById(id);if(s)s.style.display="none"});document.getElementById("trendsResults").innerHTML=""}

function toggleStrMultiYear(){strMultiMode=document.getElementById("strMultiYear").checked;["strMultiYearGroup","strYearSelect"].forEach(id=>{const e=document.getElementById(id);if(e)e.style.display=id==="strMultiYearGroup"?(strMultiMode?"flex":"none"):(strMultiMode?"none":"")})}
function toggleSimMultiYear(){simMultiMode=document.getElementById("simMultiYear").checked;["simMultiYearGroup","simYearSelect"].forEach(id=>{const e=document.getElementById(id);if(e)e.style.display=id==="simMultiYearGroup"?(simMultiMode?"flex":"none"):(simMultiMode?"none":"")})}
function updateStrYear(){const s=document.getElementById("strYearSelect");if(s)strYear=s.value}
function updateSimYear(){const s=document.getElementById("simYearSelect");if(s)simYear=s.value}
function updateStrSubjects(){const c=[...document.querySelectorAll("#strSubjects input:checked")].map(cb=>cb.value);document.getElementById("strSubjectsValue").value=JSON.stringify(c)}
function getStrSubjects(){try{return JSON.parse(document.getElementById("strSubjectsValue").value)}catch{return[]}}
function updateSimSubjects(){const c=[...document.querySelectorAll("#simSubjects input:checked")].map(cb=>cb.value);document.getElementById("simSubjectsValue").value=JSON.stringify(c)}
function getSimSubjects(){try{return JSON.parse(document.getElementById("simSubjectsValue").value)}catch{return[]}}
function getStrYears(){if(strMultiMode){const c=[...document.querySelectorAll("#strMultiYearGroup input:checked")].map(cb=>cb.value);return c.length?c:[strYear||String(new Date().getFullYear())]}return[strYear||String(new Date().getFullYear())]}
function getSimYears(){if(simMultiMode){const c=[...document.querySelectorAll("#simMultiYearGroup input:checked")].map(cb=>cb.value);return c.length?c:[simYear||String(new Date().getFullYear())]}return[simYear||String(new Date().getFullYear())]}
function getStrTargetYear(){return strTargetYear||String(new Date().getFullYear())}
function getSimTargetYear(){return simTargetYear||String(new Date().getFullYear())}

async function strRankToScore(){const r=document.getElementById("strRank").value.trim();if(!r)return;try{const d=await apiGet("/convert?rank="+r);if(d&&d.score!=null)document.getElementById("strScore").value=d.score}catch(e){}}
async function strScoreToRank(){const s=document.getElementById("strScore").value.trim();if(!s)return;try{const d=await apiGet("/convert?score="+s);if(d&&d.rank!=null)document.getElementById("strRank").value=d.rank}catch(e){}}
async function genericRankToScore(pre){const r=document.getElementById(pre+"Rank").value.trim();if(!r)return;try{const d=await apiGet("/convert?rank="+r);if(d&&d.score!=null)document.getElementById(pre+"Score").value=d.score}catch(e){}}
async function genericScoreToRank(pre){const s=document.getElementById(pre+"Score").value.trim();if(!s)return;try{const d=await apiGet("/convert?score="+s);if(d&&d.rank!=null)document.getElementById(pre+"Rank").value=d.rank}catch(e){}}

function resetStrategy(){document.getElementById("strRank").value="";document.getElementById("strScore").value="";document.getElementById("strTopN").value="8";document.getElementById("strCategory").value="理工";document.getElementById("strSubjectsValue").value="[]";document.querySelectorAll("#strSubjects input:checked").forEach(cb=>cb.checked=false);document.getElementById("strMultiYear").checked=false;strMultiMode=false;document.getElementById("strMultiYearGroup").style.display="none";document.getElementById("strYearSelect").style.display="";["strTargetYear","strYearSelect"].forEach(id=>{const s=document.getElementById(id);if(s){const cy=String(new Date().getFullYear());for(const o of s.options){if(o.value===cy){s.value=cy;break}}}});document.getElementById("strategyResults").innerHTML=""}

async function loadStrategy(){const el=document.getElementById("strategyResults"),cat=document.getElementById("strCategory").value;if(!cat||cat==="全部"){el.innerHTML='<div class="empty-state"><p>请先选择科类</p></div>';return}
  el.innerHTML='<div class="loading"><div class="spinner"></div><p>正在分析推荐方案...</p></div>';
  try{const rank=parseInt(document.getElementById("strRank").value),topN=parseInt(document.getElementById("strTopN").value),y=getStrYears().map(Number),subjects=getStrSubjects(),score=document.getElementById("strScore").value.trim();
    const p={user_rank:rank,province_id:PROVINCE_ID,years:y,category:cat,top_n:topN,target_year:parseInt(getStrTargetYear())};if(subjects.length)p.subjects=subjects;if(score)p.user_score=parseFloat(score);
    const d=await apiPost("/analysis/recommend",p);_lastStrategyData=d;const recs=d.recommendations||{},summary=d.summary||{};
    let html='<div class="card"><h2>冲稳保推荐方案</h2><div class="detail-grid mb-12"><div class="detail-item" style="border-top:3px solid #ef4444"><div>可冲刺</div><div class="val" style="color:#ef4444">'+(summary.reach_count||0)+'</div></div><div class="detail-item" style="border-top:3px solid #eab308"><div>可稳妥</div><div class="val" style="color:#eab308">'+(summary.match_count||0)+'</div></div><div class="detail-item" style="border-top:3px solid #22c55e"><div>可保底</div><div class="val" style="color:#22c55e">'+(summary.safety_count||0)+'</div></div></div>';
    for(const sec of[{key:"reach",label:"冲刺院校",color:"#ef4444"},{key:"match",label:"稳妥院校",color:"#eab308"},{key:"safety",label:"保底院校",color:"#22c55e"}]){const items=recs[sec.key]||[];if(!items.length)continue;
      html+='<h3 style="color:'+sec.color+'">'+sec.label+" ("+items.length+')</h3><div class="table-wrap"><table class="data"><tr><th>院校</th><th>层次</th><th>概率</th><th>策略</th><th>历史最低位次</th></tr>';
      for(const i of items){const pct=(i.probability*100).toFixed(1);const st=i.strategy==="保"?"tag-safety":i.strategy==="稳"?"tag-match":"tag-reach";html+='<tr><td><strong>'+i.college_name+"</strong></td><td>"+(i.college_level||"-")+"</td><td>"+pct+'%</td><td><span class="tag '+st+'">'+i.strategy+"</span></td><td>"+(i.historical_min_rank?.toLocaleString()||"-")+"</td></tr>"}
      html+="</table></div>"}
    html+="</div>";el.innerHTML=html
  }catch(e){el.innerHTML='<div class="card"><div class="empty-state"><p>推荐失败: '+e.message+"</p></div></div>"}
}

async function runSimulation(){const el=document.getElementById("simResults"),cat=document.getElementById("simCategory").value;if(!cat||cat==="全部"){el.innerHTML='<div class="empty-state"><p>请先选择科类</p></div>';return}el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{const r=parseInt(document.getElementById("simRank").value);if(!r)throw new Error("请输入位次");
    const ids=document.getElementById("simColleges").value.split(",").map(s=>parseInt(s.trim())).filter(n=>!isNaN(n));if(!ids.length)throw new Error("请至少添加一个院校");
    const choices=ids.map((cid,i)=>({college_id:cid,major_id:0,order:i+1})),y=getSimYears().map(Number);
    const d=await apiPost("/plans/simulate",{user_id:"frontend",province_id:PROVINCE_ID,years:y,user_rank:r,choices:choices,target_year:parseInt(getSimTargetYear()),category:cat});
    const results=d.simulation_results||[];let h='<div class="card"><h2>模拟录取结果</h2><div class="detail-grid mb-12"><div class="detail-item"><div>志愿数量</div><div class="val">'+results.length+"</div></div></div>";
    for(const s of results){const pct=(s.probability*100).toFixed(0);const n=nameCache[s.college_id]||s.college_id;h+='<div class="sim-card '+(s.admitted?"admitted":"rejected")+'"><div class="top"><span><strong>#'+s.order+"</strong> "+n+' <span class="tag '+(s.strategy_label==="保"?"tag-safety":s.strategy_label==="稳"?"tag-match":"tag-reach")+'">'+s.strategy_label+"</span></span><span style=\"font-weight:700;color:"+(s.admitted?"#22c55e":"#ef4444")+'">'+(s.admitted?"录取":"未录取")+" ("+pct+"%)</span></div></div>"}
    h+="</div>";el.innerHTML=h
  }catch(e){el.innerHTML='<div class="card"><div class="empty-state"><p>模拟失败: '+e.message+"</p></div></div>"}
}
function resetSimulation(){["simRank","simScore","simCategory","simMajorSearch","simMajorId","simLocationSearch","simLocation","simColleges","simCollegeSearch"].forEach(id=>{const e=document.getElementById(id);if(e)e.value=""});document.getElementById("simSubjectsValue").value="[]";document.querySelectorAll("#simSubjects input:checked").forEach(cb=>cb.checked=false);document.getElementById("simCollegeTags").innerHTML="";document.getElementById("simMultiYear").checked=false;simMultiMode=false;document.getElementById("simMultiYearGroup").style.display="none";document.getElementById("simYearSelect").style.display="";document.getElementById("simResults").innerHTML=""}

async function queryProbability(){const el=document.getElementById("probResults"),cid=document.getElementById("probCollegeId").value,r=document.getElementById("probRank").value,cat=document.getElementById("probCategory").value;
  if(!cid||!r){el.innerHTML='<div class="empty-state"><p>请选择院校并输入位次</p></div>';return}el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{let u="/analysis/probability?college_id="+cid+"&user_rank="+r;if(cat)u+="&category="+encodeURIComponent(cat);const d=await apiGet(u);
    el.innerHTML='<div class="card"><h2>录取概率</h2><div class="detail-grid mb-12"><div class="detail-item"><div>院校</div><div class="val">'+(d.college_name||"-")+'</div></div><div class="detail-item"><div>概率</div><div class="val" style="color:'+(d.probability>=0.7?"var(--green)":d.probability>=0.3?"var(--yellow)":"var(--red)")+'">'+(d.probability!=null?(d.probability*100).toFixed(1)+"%":"-")+'</div></div><div class="detail-item"><div>策略</div><div class="val">'+d.strategy+"</div></div></div></div>"
  }catch(e){el.innerHTML='<div class="card"><div class="empty-state"><p>查询失败: '+e.message+"</p></div></div>"}
}
function resetProbability(){["probCollegeName","probCollegeId","probRank","probScore","probCategory","probYear"].forEach(id=>{const e=document.getElementById(id);if(e)e.value=""});const s=document.getElementById("probCollegeSelected");if(s)s.style.display="none";document.getElementById("probResults").innerHTML=""}

async function loadBargain(){const el=document.getElementById("bargainResults"),rMin=document.getElementById("bgRankMin").value,rMax=document.getElementById("bgRankMax").value,sMin=document.getElementById("bgScoreMin").value,sMax=document.getElementById("bgScoreMax").value;
  if(!rMin&&!rMax&&!sMin&&!sMax){el.innerHTML='<div class="empty-state"><p>请输入筛选条件</p></div>';return}el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{const p=[];if(rMin)p.push("rank_min="+rMin);if(rMax)p.push("rank_max="+rMax);if(sMin)p.push("score_min="+sMin);if(sMax)p.push("score_max="+sMax);const d=await apiGet("/analysis/bargain?"+p.join("&"));const items=d.results||[];
    if(!items.length){el.innerHTML='<div class="empty-state"><p>未发现捡漏机会</p></div>';return}
    let h='<div class="card"><h2>捡漏分析结果</h2><table class="data"><tr><th>院校</th><th>层次</th><th>最低位次</th></tr>';
    for(const i of items)h+='<tr><td>'+i.college_name+"</td><td>"+(i.level||"-")+"</td><td>"+(i.min_rank?.toLocaleString()||"-")+"</td></tr>";h+="</table></div>";el.innerHTML=h
  }catch(e){el.innerHTML='<div class="empty-state"><p>分析失败: '+e.message+"</p></div>"}
}
function resetBargain(){["bgRankMin","bgRankMax","bgScoreMin","bgScoreMax"].forEach(id=>{const e=document.getElementById(id);if(e)e.value=""});document.getElementById("bargainResults").innerHTML=""}

async function loadMajorDirectory(){const el=document.getElementById("majorListPanel");if(!el)return;try{const d=await apiGet("/majors/disciplines");const side=document.getElementById("disciplineSidebar");if(!side)return;side.innerHTML=d.map((x,i)=>'<span class="tag tag-info" style="cursor:pointer;margin:2px" onclick="filterMajorsByDiscipline('+i+')">'+x+"</span>").join("")}catch(e){}}

function showMultiYearModal(){document.getElementById("multiYearModal").style.display="flex"}
function closeMultiYearModal(){document.getElementById("multiYearModal").style.display="none"}
function switchMultiYearTab(idx){document.querySelectorAll(".multi-year-tab").forEach((t,i)=>t.classList.toggle("active",i===idx));document.querySelectorAll(".multi-year-panel").forEach((p,i)=>p.classList.toggle("active",i===idx))}
function closeDataInfo(){document.getElementById("dataInfoOverlay").classList.remove("show")}
function closeMajorDetail(){document.getElementById("majorDetailOverlay").classList.remove("show")}
function closeAccuracyDetail(){document.getElementById("accuracyDetailOverlay").classList.remove("show")}

async function showAccuracyDetail(id){try{const r=await fetch(API+"/learner/accuracy/"+id);if(!r.ok)throw new Error("HTTP "+r.status);const d=await r.json();
  if(d.error){document.getElementById("accuracyDetailBody").innerHTML="<p>"+d.error+"</p>";return}
  let h='<div class="detail-grid mb-12"><div class="detail-item"><div>院校</div><div class="val" style="font-size:14px">'+d.college_name+'</div></div><div class="detail-item"><div>目标年份</div><div class="val">'+d.target_year+'</div></div><div class="detail-item"><div>科类</div><div class="val">'+d.category+"</div></div></div>";
  h+='<table class="data" style="font-size:12px"><tr><th>指标</th><th>预测值</th><th>实际值</th><th>误差</th></tr><tr><td>位次</td><td>'+(d.predicted_rank?.toLocaleString()||"-")+"</td><td>"+(d.actual_rank?.toLocaleString()||"-")+"</td><td>"+(d.err_rank?.toLocaleString()||"-")+' 位</td></tr></table>';
  if(d.bias_correction!=null)h+='<div class="result-box" style="margin-top:12px"><p><strong>偏差修正:</strong> '+(d.bias_correction>0?"+":"")+d.bias_correction.toLocaleString()+'</p><p><strong>反馈时间:</strong> '+(d.feedback_at||"-")+"</p></div>";
  document.getElementById("accuracyDetailBody").innerHTML=h;document.getElementById("accuracyDetailOverlay").classList.add("show")
}catch(e){document.getElementById("accuracyDetailBody").innerHTML='<p style="color:#ef4444">加载失败: '+e.message+"</p>"}}

async function loadAnomalies(){const el=document.getElementById("anomalyList");if(!el)return;el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{let p="?limit=200";["anomalyTable","anomalyYear","anomalySeverity"].forEach(id=>{const e=document.getElementById(id);if(e&&e.value)p+="&"+id.replace("anomaly","").toLowerCase()+"="+encodeURIComponent(e.value)});
    const r=await fetch(API+"/learning/anomalies"+p);const d=await r.json();if(!r.ok)throw new Error(d.detail);
    document.getElementById("anomalyStats").textContent="共 "+d.length+" 条异常记录";
    if(!d.length){el.innerHTML='<div class="empty-state"><p>✅ 无异常记录</p></div>';return}
    let h='<table class="data"><tr><th>ID</th><th>表名</th><th>年份</th><th>院校</th><th>类型</th><th>级别</th><th>描述</th><th>时间</th></tr>';
    for(const x of d){const sv=x.severity==="error"?'<span style="color:#ef4444">❌ 错误</span>':'<span style="color:#eab308">⚠ 警告</span>';h+='<tr><td>'+x.id+"</td><td>"+x.table_name+"</td><td>"+(x.year||"-")+"</td><td>"+(x.college_name||x.college_id||"-")+'</td><td>'+x.anomaly_type+"</td><td>"+sv+"</td><td>"+(x.description||"")+"</td><td>"+(x.created_at||"")+"</td></tr>"}
    h+="</table>";el.innerHTML=h
  }catch(e){el.innerHTML='<div class="empty-state"><p>❌ '+e.message+"</p></div>"}
}

async function loadLearningPage(){document.getElementById("leStatus").textContent="加载中...";
  try{const[anomResp,bqResp]=await Promise.all([fetch(API+"/learning/anomalies?limit=5"),fetch(API+"/batch-qualified-counts")]);
    const anomData=anomResp.ok?await anomResp.json():[],bqData=bqResp.ok?await bqResp.json():[];
    const allAnomResp=await fetch(API+"/learning/anomalies?limit=1000");const allAnom=allAnomResp.ok?await allAnomResp.json():[];
    document.getElementById("leStatus").textContent="✅ 运行中";document.getElementById("leStatusVal").innerHTML='<span style="color:#22c55e">● 运行中</span>';["lePredVal","leAnomVal"].forEach(id=>document.getElementById(id).textContent="已启用");
    document.getElementById("leBqVal").textContent=bqData.length+" 个参数";document.getElementById("leAnomCount").textContent=allAnom.length+" 条";
    document.getElementById("leRecentAnomalies").innerHTML=anomData.length?anomData.map(r=>'<div style="padding:4px 0;border-bottom:1px dashed #eee;font-size:12px"><span style="color:#eab308">⚠</span> '+(r.description||r.anomaly_type)+' <span style="color:var(--text-light);margin-left:8px">'+(r.created_at||"")+"</span></div>").join(""):'<div style="color:var(--text-light)">✅ 无异常</div>';
    fetch(API+"/learner/accuracy?limit=20").then(r=>r.json()).then(acc=>{const el=document.getElementById("leAccuracyTable");if(!el)return;
      if(!acc.length){el.innerHTML='<div style="color:var(--text-light)">暂无反馈数据</div>';return}
      let h='<table class="data" style="font-size:12px"><tr><th>院校</th><th>年份</th><th>预测位次</th><th>实际位次</th><th>误差</th></tr>';
      for(const r of acc){const e=r.err_score_rate?r.err_score_rate+"%":(r.err_rank?r.err_rank.toLocaleString()+"位":"-");h+='<tr onclick="showAccuracyDetail('+r.id+')" style="cursor:pointer"><td>'+r.college_name+"</td><td>"+r.target_year+"</td><td>"+(r.predicted_rank?.toLocaleString()||"")+"</td><td>"+(r.actual_rank?.toLocaleString()||"")+"</td><td>"+e+"</td></tr>"}
      h+="</table>";el.innerHTML=h}).catch(()=>{})
  }catch(e){}}

async function loadLearningBatchPredict(){const el=document.getElementById("leBatchResult");if(!el)return;el.innerHTML='<div class="loading"><div class="spinner"></div></div>';
  try{const cat=document.getElementById("leBatchCat").value,y=document.getElementById("leBatchYear").value,cid=document.getElementById("leCollegeId").value,loc=document.getElementById("leLocationInput").value.trim();
    let u="/predictions/cutoff-batch?next_year="+y+"&category="+cat+"&page="+lePage+"&size=20";if(cid)u+="&college_id="+cid;if(loc)u+="&location="+encodeURIComponent(loc);
    const d=await apiGet(u);const rows=d.rows||[];if(!rows.length){el.innerHTML='<div style="color:var(--text-light)">无结果</div>';return}
    let h='<table class="data" style="font-size:12px"><tr><th>院校</th><th>预测位次</th><th>置信度</th></tr>';
    for(const r of rows)h+='<tr><td>'+r.college_name+"</td><td>"+(r.predicted_min_rank?.toLocaleString()||"-")+"</td><td>"+(r.confidence||"-")+"</td></tr>";h+="</table>";el.innerHTML=h
  }catch(e){el.innerHTML='<div style="color:var(--text-light)">查询失败: '+e.message+"</div>"}}

function initMajorAutocomplete(){const s=document.getElementById("trMajorName"),d=document.getElementById("trMajorDropdown");let t;s.addEventListener("input",function(){clearTimeout(t);const v=this.value.trim();if(v.length<1){d.style.display="none";return}const cid=document.getElementById("trCollegeId").value;
  t=setTimeout(async()=>{try{let list;if(cid){const data=await apiGet("/colleges/"+cid+"/majors");list=data.filter(m=>m.name.includes(v)).slice(0,10)}else{const data=await apiGet("/majors?name="+encodeURIComponent(v));list=(data.rows||data).slice(0,10)}
  d.innerHTML=list.map(m=>'<div class="item" data-id="'+m.id+'" data-name="'+m.name+'"><div class="name">'+highlightText(m.name,v)+'</div><div class="meta">'+(m.category||"")+"</div></div>").join("");d.style.display=list.length?"block":"none";d.querySelectorAll(".item").forEach(el=>{el.addEventListener("click",function(){selectTrendMajor(this.dataset.id,this.dataset.name);s.value=this.dataset.name;d.style.display="none"})})}catch(e){d.style.display="none"}},250)});s.addEventListener("blur",()=>setTimeout(()=>d.style.display="none",200))}
function initEpMajorSearch(){}function initSimAutocomplete(){}
function filterMajorsByDiscipline(i){}
function handleUpload(f){if(!f)return;const fd=new FormData();fd.append("file",f);fetch(API+"/api/data/upload",{method:"POST",body:fd}).then(r=>r.json()).then(d=>{uploadFileId=d.file_id;document.getElementById("uploadStatus").innerHTML='<div class="result-box"><p>✅ 上传成功</p></div>'}).catch(e=>{})}
function parseUpload(fid){}function confirmImport(){}
function resetUpload(){uploadFileId=null;["fileInput","uploadStatus","uploadPreview"].forEach(id=>{const e=document.getElementById(id);if(e)e.innerHTML=""});document.getElementById("uploadActions").classList.add("hidden")}
"""

out = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>云南省高考志愿填报系统 — 数据可视化平台</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js"></script>
<style>{CSS}</style></head><body>
<div class="header"><div><h1>云南省高考志愿填报系统</h1><div class="sub">College Admission Decision Support Platform</div></div><div class="flex gap-8"><span class="badge" id="apiStatus">检查 API 中...</span><span class="badge" style="background:#1a6e1a">v0.3.0</span></div></div>
<nav class="nav" id="mainNav">
<a class="active" data-page="overview">概览</a><a data-page="colleges">院校查询</a><a data-page="toudang">投档线</a><a data-page="supplementary">征集志愿</a>
<a data-page="enrollment-plans">招生计划</a><a data-page="analysis">位次分析</a><a data-page="trends">趋势分析</a>
<a data-page="strategy">冲稳保</a><a data-page="simulate">模拟录取</a><a data-page="probability">录取概率</a>
<a data-page="bargain">捡漏分析</a><a data-page="majors">专业目录</a><a data-page="maintenance">数据维护</a><a data-page="learning">📊 自适应学习引擎</a>
</nav>
<div class="container">{PAGES}{MORE_PAGES}</div>{MODALS}<script>{JS}</script></body></html>"""

with open("frontend/dashboard.html", "w", encoding="utf-8") as f:
    f.write(out)

print(f"重建完成: {len(out)} 字符, {out.count(chr(10))+1} 行")
for m in ["loadStrategy","runSimulation","queryProbability","loadLearningPage","showAccuracyDetail","closeAccuracyDetail","leAccuracyTable","page-learning","page-simulate"]:
    print(f"  {'OK' if m in out else 'MISS'} {m}")
