const sampleCsv = `满意度评分,使用频率,喜欢的功能,改进建议,是否愿意推荐
5,每周多次,统计图表;自动报告,希望支持更多模板,愿意
4,每周一次,自动报告;关键词总结,界面可以更简洁,愿意
3,偶尔使用,统计图表,希望分析速度更快,不确定
5,每周多次,关键词总结;自动报告,报告内容很清楚,愿意
4,每月一次,统计图表,希望增加导出PDF,愿意
2,偶尔使用,关键词总结,有些建议不够具体,不确定
5,每周多次,自动报告;统计图表,非常适合课程反馈分析,愿意
4,每周一次,关键词总结,希望能自动识别异常数据,愿意`;

const stopwords = new Set(["的", "了", "和", "是", "我", "也", "都", "很", "有", "在", "就", "不", "还", "比较", "可以"]);

document.getElementById("fileInput").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  const text = await file.text();
  runAnalysis(text, file.name);
});

document.getElementById("loadSample").addEventListener("click", () => {
  runAnalysis(sampleCsv, "示例课程满意度问卷");
});

function runAnalysis(csvText, filename) {
  const rows = parseCsv(csvText);
  if (!rows.length) {
    alert("没有读取到有效数据，请检查 CSV 表头和内容。");
    return;
  }
  const result = analyze(rows);
  render(result, filename);
}

function parseCsv(text) {
  const lines = text.trim().split(/\r?\n/).filter(Boolean);
  if (lines.length < 2) return [];
  const headers = splitCsvLine(lines[0]);
  return lines.slice(1).map((line) => {
    const cells = splitCsvLine(line);
    return Object.fromEntries(headers.map((h, index) => [h.trim(), (cells[index] || "").trim()]));
  });
}

function splitCsvLine(line) {
  const cells = [];
  let current = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (char === '"' && line[i + 1] === '"') {
      current += '"';
      i += 1;
    } else if (char === '"') {
      inQuotes = !inQuotes;
    } else if (char === "," && !inQuotes) {
      cells.push(current);
      current = "";
    } else {
      current += char;
    }
  }
  cells.push(current);
  return cells;
}

function analyze(rows) {
  const columns = Object.keys(rows[0]);
  const questions = columns.map((name) => analyzeColumn(name, rows.map((row) => row[name] || "")));
  const ratingQuestions = questions.filter((q) => q.kind === "rating");
  const textQuestions = questions.filter((q) => q.kind === "text");
  const completion = Math.round(questions.reduce((sum, q) => sum + q.filled / q.total, 0) / questions.length * 1000) / 10;

  let overview = `本次共回收 ${rows.length} 份问卷，平均填写完整度约为 ${completion}%。`;
  if (ratingQuestions.length === 1) {
    overview += `评分题“${ratingQuestions[0].name}”平均分为 ${ratingQuestions[0].summary.average}。`;
  } else if (ratingQuestions.length) {
    const strongest = ratingQuestions.reduce((a, b) => a.summary.average > b.summary.average ? a : b);
    const weakest = ratingQuestions.reduce((a, b) => a.summary.average < b.summary.average ? a : b);
    overview += `评分题中，“${strongest.name}”得分最高，平均 ${strongest.summary.average}；“${weakest.name}”得分最低，平均 ${weakest.summary.average}。`;
  }
  if (textQuestions.length) overview += `开放题共 ${textQuestions.length} 个，可继续提取高频意见和典型问题。`;

  return {
    rowCount: rows.length,
    questionCount: columns.length,
    overview,
    questions,
    recommendations: buildRecommendations(questions)
  };
}

function analyzeColumn(name, values) {
  const clean = values.map((v) => v.trim()).filter(Boolean);
  const kind = detectKind(clean);
  let summary;
  if (kind === "rating") summary = summarizeRating(clean);
  else if (kind === "multiple_choice") summary = summarizeMultiple(clean);
  else if (kind === "single_choice") summary = summarizeSingle(clean);
  else summary = summarizeText(clean);
  return { name, kind, total: values.length, filled: clean.length, summary };
}

function detectKind(values) {
  if (!values.length) return "empty";
  const nums = values.map(Number).filter((n) => !Number.isNaN(n));
  if (nums.length >= Math.max(3, Math.ceil(values.length * 0.75)) && nums.every((n) => n >= 0 && n <= 10)) return "rating";
  if (values.some((v) => /[;,，；]/.test(v))) return "multiple_choice";
  const unique = new Set(values);
  const avgLen = values.reduce((sum, v) => sum + v.length, 0) / values.length;
  if (unique.size <= 12 && unique.size / values.length <= 0.8 && avgLen <= 18) return "single_choice";
  return "text";
}

function summarizeRating(values) {
  const nums = values.map(Number).filter((n) => !Number.isNaN(n));
  const average = Math.round(nums.reduce((sum, n) => sum + n, 0) / nums.length * 100) / 100;
  const distribution = countValues(nums.map((n) => String(n)));
  return { average, min: Math.min(...nums), max: Math.max(...nums), distribution };
}

function summarizeSingle(values) {
  const counts = countValues(values);
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  return { counts, top: entries[0]?.[0] || "", topRate: Math.round((entries[0]?.[1] || 0) / values.length * 1000) / 10 };
}

function summarizeMultiple(values) {
  const parts = values.flatMap((v) => v.split(/[;,，；]/).map((item) => item.trim()).filter(Boolean));
  const counts = countValues(parts);
  const top = Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0] || "";
  return { counts, top };
}

function summarizeText(values) {
  const words = [];
  values.forEach((value) => {
    const tokens = [...value.matchAll(/[\u4e00-\u9fff]{2,}|[A-Za-z][A-Za-z0-9_-]{2,}/g)].map((m) => m[0].toLowerCase());
    tokens.forEach((token) => {
      if (!stopwords.has(token)) words.push(token);
    });
  });
  const keywords = Object.fromEntries(Object.entries(countValues(words)).sort((a, b) => b[1] - a[1]).slice(0, 10));
  return { keywords, examples: [...values].sort((a, b) => b.length - a.length).slice(0, 3) };
}

function countValues(values) {
  return values.reduce((acc, value) => {
    acc[value] = (acc[value] || 0) + 1;
    return acc;
  }, {});
}

function buildRecommendations(questions) {
  const recs = [];
  questions.forEach((q) => {
    if (q.kind === "rating" && q.summary.average < 4) recs.push(`优先改进“${q.name}”，该项平均分偏低，应结合开放反馈定位原因。`);
    if (q.kind === "single_choice" && q.summary.topRate >= 70) recs.push(`“${q.name}”选项集中度较高，可围绕主流选择优化资源配置。`);
    if (q.kind === "text" && Object.keys(q.summary.keywords).length) recs.push(`开放反馈“${q.name}”中出现了高频意见，建议人工复核典型样本。`);
  });
  return recs.length ? recs.slice(0, 6) : ["整体数据未出现明显异常，建议结合样本来源继续扩大收集范围。"];
}

function render(result, filename) {
  document.getElementById("emptyState").classList.add("hidden");
  document.getElementById("dashboard").classList.remove("hidden");
  document.getElementById("overviewTitle").textContent = filename;
  document.getElementById("overviewText").textContent = result.overview;
  document.getElementById("rowCount").textContent = result.rowCount;
  document.getElementById("questionCount").textContent = result.questionCount;
  document.getElementById("recommendations").innerHTML = result.recommendations.map((r) => `<li>${escapeHtml(r)}</li>`).join("");
  document.getElementById("questionGrid").innerHTML = result.questions.map(renderQuestion).join("");
}

function renderQuestion(q) {
  const kindName = { rating: "评分题", single_choice: "单选题", multiple_choice: "多选题", text: "开放题", empty: "空题" }[q.kind] || q.kind;
  let body = "";
  if (q.kind === "rating") {
    body = `<p class="score">平均分 <strong>${q.summary.average}</strong></p>${renderBars(q.summary.distribution)}`;
  } else if (q.kind === "single_choice" || q.kind === "multiple_choice") {
    body = renderBars(q.summary.counts);
  } else if (q.kind === "text") {
    const keywords = Object.keys(q.summary.keywords).join("、") || "暂无";
    body = `<p>关键词：${escapeHtml(keywords)}</p>${q.summary.examples.map((e) => `<blockquote>${escapeHtml(e)}</blockquote>`).join("")}`;
  } else {
    body = "<p>该列缺少有效数据。</p>";
  }
  return `<article class="question-card">
    <div class="card-head"><h3>${escapeHtml(q.name)}</h3><span>${kindName}</span></div>
    <p class="muted">有效填写 ${q.filled}/${q.total}</p>
    ${body}
  </article>`;
}

function renderBars(counts) {
  const entries = Object.entries(counts);
  if (!entries.length) return "<p>暂无统计数据。</p>";
  const max = Math.max(...entries.map(([, count]) => count));
  return entries.map(([label, count]) => {
    const width = Math.round(count / max * 100);
    return `<div class="bar-row"><span>${escapeHtml(label)}</span><div class="bar"><i style="width:${width}%"></i></div><b>${count}</b></div>`;
  }).join("");
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[char]));
}
