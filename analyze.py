from __future__ import annotations

import argparse
from pathlib import Path

from src.survey_agent import analyze_rows, load_csv, render_html_report


def main() -> None:
    parser = argparse.ArgumentParser(description="问卷洞察智能体：分析 CSV 问卷并生成 HTML 报告")
    parser.add_argument("input", help="问卷 CSV 文件路径")
    parser.add_argument("-o", "--output", default="reports/report.html", help="输出 HTML 报告路径")
    parser.add_argument("--title", default="问卷结果分析报告", help="报告标题")
    args = parser.parse_args()

    rows = load_csv(args.input)
    result = analyze_rows(rows)
    html = render_html_report(result, title=args.title)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    print(f"已生成报告：{output}")
    print(result["overview"])


if __name__ == "__main__":
    main()
