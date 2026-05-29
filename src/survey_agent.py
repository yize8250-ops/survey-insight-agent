from __future__ import annotations

import csv
import html
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any


TEXT_STOPWORDS = {
    "的",
    "了",
    "和",
    "是",
    "我",
    "也",
    "都",
    "很",
    "有",
    "在",
    "就",
    "不",
    "还",
    "比较",
    "可以",
    "the",
    "and",
    "is",
    "to",
    "a",
    "of",
    "for",
    "with",
}


@dataclass
class QuestionAnalysis:
    name: str
    kind: str
    total: int
    filled: int
    summary: dict[str, Any]


def load_csv(path: str | Path) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = [{key: (value or "").strip() for key, value in row.items()} for row in reader]
    if not rows:
        raise ValueError("文件中没有可分析的数据行")
    if not reader.fieldnames:
        raise ValueError("文件缺少表头")
    return rows


def analyze_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    if not rows:
        raise ValueError("没有可分析的数据")

    columns = list(rows[0].keys())
    analyses = [analyze_column(col, [row.get(col, "") for row in rows]) for col in columns]
    overview = build_overview(rows, analyses)
    recommendations = build_recommendations(analyses)
    return {
        "row_count": len(rows),
        "column_count": len(columns),
        "questions": [analysis.__dict__ for analysis in analyses],
        "overview": overview,
        "recommendations": recommendations,
    }


def analyze_column(name: str, values: list[str]) -> QuestionAnalysis:
    clean = [v.strip() for v in values if v and v.strip()]
    kind = detect_kind(clean)
    if kind == "rating":
        summary = summarize_rating(clean)
    elif kind == "multiple_choice":
        summary = summarize_multiple_choice(clean)
    elif kind == "single_choice":
        summary = summarize_single_choice(clean)
    else:
        summary = summarize_text(clean)
    return QuestionAnalysis(name=name, kind=kind, total=len(values), filled=len(clean), summary=summary)


def detect_kind(values: list[str]) -> str:
    if not values:
        return "empty"

    numeric = []
    for value in values:
        try:
            numeric.append(float(value))
        except ValueError:
            pass

    if len(numeric) >= max(3, math.ceil(len(values) * 0.75)):
        if all(0 <= n <= 10 for n in numeric):
            return "rating"

    if any((";" in v or "；" in v or "," in v or "，" in v) for v in values):
        return "multiple_choice"

    unique_ratio = len(set(values)) / max(len(values), 1)
    avg_len = mean(len(v) for v in values)
    if len(set(values)) <= 12 and unique_ratio <= 0.8 and avg_len <= 18:
        return "single_choice"

    return "text"


def summarize_rating(values: list[str]) -> dict[str, Any]:
    nums = [float(v) for v in values if _is_number(v)]
    avg = round(mean(nums), 2) if nums else 0
    distribution = Counter(str(int(n)) if float(n).is_integer() else str(n) for n in nums)
    return {
        "average": avg,
        "min": min(nums) if nums else None,
        "max": max(nums) if nums else None,
        "distribution": dict(sorted(distribution.items(), key=lambda item: float(item[0]))),
        "positive_rate": round(sum(1 for n in nums if n >= 4) / len(nums) * 100, 1) if nums else 0,
    }


def summarize_single_choice(values: list[str]) -> dict[str, Any]:
    counts = Counter(values)
    total = sum(counts.values())
    return {
        "counts": dict(counts.most_common()),
        "top": counts.most_common(1)[0][0] if counts else "",
        "top_rate": round(counts.most_common(1)[0][1] / total * 100, 1) if counts else 0,
    }


def summarize_multiple_choice(values: list[str]) -> dict[str, Any]:
    choices: list[str] = []
    for value in values:
        choices.extend([part.strip() for part in re.split(r"[;,，；]", value) if part.strip()])
    counts = Counter(choices)
    return {
        "counts": dict(counts.most_common()),
        "top": counts.most_common(1)[0][0] if counts else "",
    }


def summarize_text(values: list[str]) -> dict[str, Any]:
    words: list[str] = []
    for value in values:
        words.extend(tokenize(value))
    keywords = Counter(words).most_common(12)
    examples = sorted(values, key=len, reverse=True)[:3]
    return {
        "keywords": dict(keywords),
        "examples": examples,
        "avg_length": round(mean(len(v) for v in values), 1) if values else 0,
    }


def tokenize(text: str) -> list[str]:
    chinese = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    english = re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", text.lower())
    tokens = chinese + english
    return [token for token in tokens if token not in TEXT_STOPWORDS]


def build_overview(rows: list[dict[str, str]], analyses: list[QuestionAnalysis]) -> str:
    filled_rates = [a.filled / a.total for a in analyses if a.total]
    completion = round(mean(filled_rates) * 100, 1) if filled_rates else 0
    ratings = [a for a in analyses if a.kind == "rating"]
    texts = [a for a in analyses if a.kind == "text"]

    parts = [f"本次共回收 {len(rows)} 份问卷，平均填写完整度约为 {completion}%。"]
    if len(ratings) == 1:
        only = ratings[0]
        parts.append(f"评分题“{only.name}”平均分为 {only.summary.get('average')}。")
    elif ratings:
        weakest = min(ratings, key=lambda a: a.summary.get("average", 0))
        strongest = max(ratings, key=lambda a: a.summary.get("average", 0))
        parts.append(
            f"评分题中，'{strongest.name}' 得分最高，平均 {strongest.summary.get('average')}；"
            f"'{weakest.name}' 得分最低，平均 {weakest.summary.get('average')}。"
        )
    if texts:
        parts.append(f"开放题共 {len(texts)} 个，适合进一步提取高频意见和具体改进点。")
    return "".join(parts)


def build_recommendations(analyses: list[QuestionAnalysis]) -> list[str]:
    recs: list[str] = []
    for analysis in analyses:
        if analysis.kind == "rating" and analysis.summary.get("average", 0) < 4:
            recs.append(f"优先改进“{analysis.name}”，该项平均分偏低，应结合开放反馈定位原因。")
        if analysis.kind == "single_choice" and analysis.summary.get("top_rate", 0) >= 70:
            recs.append(f"“{analysis.name}”选项集中度较高，可围绕主流选择优化资源配置。")
        if analysis.kind == "text" and analysis.summary.get("keywords"):
            top = next(iter(analysis.summary["keywords"]))
            recs.append(f"开放反馈“{analysis.name}”中高频词包括“{top}”，建议人工复核典型意见。")
    if not recs:
        recs.append("整体数据未出现明显异常，建议结合样本来源继续扩大收集范围。")
    return recs[:6]


def render_html_report(result: dict[str, Any], title: str = "问卷结果分析报告") -> str:
    question_cards = "\n".join(render_question(q) for q in result["questions"])
    recs = "\n".join(f"<li>{html.escape(item)}</li>" for item in result["recommendations"])
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="../web/styles.css">
</head>
<body>
  <main class="report">
    <section class="hero">
      <div>
        <p class="eyebrow">SurveyInsight Agent</p>
        <h1>{html.escape(title)}</h1>
        <p>{html.escape(result["overview"])}</p>
      </div>
      <div class="metrics">
        <div><strong>{result["row_count"]}</strong><span>问卷数</span></div>
        <div><strong>{result["column_count"]}</strong><span>题目数</span></div>
      </div>
    </section>
    <section>
      <h2>智能体建议</h2>
      <ul class="recommendations">{recs}</ul>
    </section>
    <section>
      <h2>逐题分析</h2>
      <div class="question-grid">{question_cards}</div>
    </section>
  </main>
</body>
</html>"""


def render_question(question: dict[str, Any]) -> str:
    kind_name = {
        "rating": "评分题",
        "single_choice": "单选题",
        "multiple_choice": "多选题",
        "text": "开放题",
        "empty": "空题",
    }.get(question["kind"], question["kind"])
    summary = question["summary"]

    if question["kind"] in {"single_choice", "multiple_choice", "rating"}:
        counts = summary.get("counts") or summary.get("distribution") or {}
        body = render_bars(counts)
        if question["kind"] == "rating":
            body = f"<p class='score'>平均分 <strong>{summary.get('average')}</strong></p>{body}"
    elif question["kind"] == "text":
        keywords = ", ".join(summary.get("keywords", {}).keys()) or "暂无"
        examples = "".join(f"<blockquote>{html.escape(e)}</blockquote>" for e in summary.get("examples", []))
        body = f"<p>关键词：{html.escape(keywords)}</p>{examples}"
    else:
        body = "<p>该列缺少有效数据。</p>"

    return f"""<article class="question-card">
      <div class="card-head"><h3>{html.escape(question["name"])}</h3><span>{kind_name}</span></div>
      <p class="muted">有效填写 {question["filled"]}/{question["total"]}</p>
      {body}
    </article>"""


def render_bars(counts: dict[str, int]) -> str:
    if not counts:
        return "<p>暂无统计数据。</p>"
    max_count = max(counts.values())
    bars = []
    for label, count in counts.items():
        width = int(count / max_count * 100) if max_count else 0
        bars.append(
            f"<div class='bar-row'><span>{html.escape(str(label))}</span>"
            f"<div class='bar'><i style='width:{width}%'></i></div><b>{count}</b></div>"
        )
    return "\n".join(bars)


def _is_number(value: str) -> bool:
    try:
        float(value)
        return True
    except ValueError:
        return False
