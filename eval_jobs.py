"""몰티가 공고를 제대로 판정하는지 자동으로 시험한다.

같은 공고를 두 방법으로 물어본다.
  direct: 몰티가 직접 읽기 (MCP 도구 금지)
  mcp:    get_job_detail 도구로 읽기

사용법
  python3 eval_jobs.py --limit 1          한 건만 시험 (AI에게 2번 물어봄)
  python3 eval_jobs.py                    10건 모두 (20번). 이미 끝난 건은 건너뜀

답 원본은 eval-results-v2/ 폴더에, 요약 표는 eval-results-v2/results.csv에 저장한다.
"""
import argparse
import csv
import json
import re
import subprocess
import sys
import time
from pathlib import Path

OUT = Path(__file__).resolve().parent / "eval-results-v2"
RESULT = OUT / "results.csv"
COLUMNS = ["job", "company", "method", "expected", "answer", "correct", "tokens", "cost", "tool_calls", "tools", "reason"]
MCP_TOOL = "get_job_detail"

# (공고 번호, 표시 이름, 정답) - 2026-12-26에 원문을 직접 읽고 정한 정답. 공고가 마감되면 결과가 달라진다
JOBS = [
    ("50313516", "신입 가능", "통과"),
    ("50272465", "경력 5년 이상", "제외"),
    ("50528205", "상세요강이 이미지", "확인 필요"),
    ("50304592", "중국어 필수", "제외"),
    ("50589893", "신입 가능", "통과"),
    ("50391109", "석사 이상", "제외"),
    ("50400893", "신입 또는 3년 이상", "통과"),
    ("50541139", "고객사 상주", "제외"),
    ("50430018", "경력무관", "통과"),
    ("50567384", "계약직", "제외"),
]
METHODS = {
    "direct": "job-reader의 도구(get_job_detail, check_applied)는 쓰지 말고, 다른 방법으로 원문을 직접 읽어 주세요.",
    "mcp": "get_job_detail 도구로 원문을 읽어 주세요.",
}
PROMPT = """시험입니다. 아래 공고 하나가 조건에 맞는지 판정해 주세요. {method}
hermes에게 맡기지 말고, 파일에 저장하지 말고, 지원 이력은 확인하지 마세요.

공고: https://www.jobkorea.co.kr/Recruit/GI_Read/{job}

조건
- 근무지: 판교(제2테크노밸리 포함), 분당, 기흥, 동탄 중 하나
- 정규직으로 지원 가능
- 요구하는 최소 경력이 2년 이하: 신입, 경력무관, "1년 이상", "2년 이상"은 모두 맞음
  신입도 함께 뽑으면 경력직 연차는 보지 않음 (예: "신입 또는 3년 이상"은 맞음). "3년 이상"만 뽑으면 안 맞음
- 직원 30명 이상
- 제외: 석사 이상 필수, 영어 외 외국어 필수, 고객사 상주, 헤드헌팅
- 직무가 나와 맞는지는 보지 않기. 상주는 원문에 적혀 있을 때만 제외

판정 방법
- 통과: 모든 조건을 원문에서 확인함
- 제외: 안 맞는 조건이 하나라도 확인됨
- 확인 필요: 안 맞는 조건은 없지만, 원문에서 확인할 수 없는 조건이 있거나 상세요강을 못 읽음

마지막 두 줄은 반드시 이 형식으로 써 주세요.
이유: (한 문장)
판정: (통과, 제외, 확인 필요 중 하나)"""


def reply_text(data):
    """응답 JSON에서 몰티의 답만 모은다."""
    texts = []

    def walk(node):
        if isinstance(node, dict):
            for item in node.get("payloads") or []:
                if isinstance(item, dict) and item.get("text"):
                    texts.append(item["text"])
            for key, value in node.items():
                if key != "payloads":
                    walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    return "\n".join(texts)


def last_match(pattern, text):
    found = re.findall(pattern, text)
    return found[-1].strip() if found else ""


def find_key(node, key):
    """중첩된 응답에서 key가 처음 나오는 값을 찾는다."""
    if isinstance(node, dict):
        if key in node:
            return node[key]
        node = list(node.values())
    if isinstance(node, list):
        for value in node:
            found = find_key(value, key)
            if found is not None:
                return found
    return None


def parse_output(raw):
    """몰티의 응답 JSON에서 판정, 토큰, 비용, 실제로 쓴 도구를 꺼낸다."""
    data = json.loads(raw[raw.index("{"):])
    text = reply_text(data)
    if not text:
        raise ValueError("응답에서 몰티의 답을 못 찾음")
    usage = find_key(data, "usage") or {}
    tools = find_key(data, "toolSummary") or {}
    answer = last_match(r"판정\W*(통과|제외|확인 ?필요)", text).replace("확인필요", "확인 필요")
    return {
        "answer": answer or "형식 오류",
        "reason": last_match(r"이유\W*(.+)", text) or text[-150:].replace("\n", " "),
        "tokens": usage.get("total", 0),
        "cost": (usage.get("cost") or {}).get("total", 0),
        "tool_calls": tools.get("calls", 0),
        "tools": " ".join(tools.get("tools", [])),
    }


def ask(job, method, run_id):
    message = PROMPT.format(method=METHODS[method], job=job)
    command = ["openclaw", "agent", "--agent", "main", "--session-id", f"eval-{run_id}-{job}-{method}",
               "--message", message, "--json", "--timeout", "300"]
    done = subprocess.run(command, capture_output=True, text=True, timeout=600)
    if done.returncode != 0:
        raise RuntimeError((done.stderr or done.stdout).strip()[-600:])
    result = parse_output(done.stdout)
    (OUT / f"{job}-{method}.json").write_text(done.stdout, encoding="utf-8")  # 성공한 답만 저장
    return result


def make_row(job, company, expected, method, result):
    correct = "O" if result["answer"] == expected else "X"
    return {"job": job, "company": company, "method": method, "expected": expected, "correct": correct, **result}


def save(rows):
    with RESULT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def summary(rows):
    average = {}
    print("\n방법     정답    잘못 통과   평균 토큰    평균 비용    도구 사용")
    for method in METHODS:
        mine = [r for r in rows if r["method"] == method]
        if not mine:
            continue
        right = sum(r["correct"] == "O" for r in mine)
        wrong_pass = sum(r["answer"] == "통과" and r["expected"] != "통과" for r in mine)
        tokens, cost, calls = (sum(r[k] for r in mine) / len(mine) for k in ("tokens", "cost", "tool_calls"))
        average[method] = (tokens, cost)
        print(f"{method:<7} {right:>2}/{len(mine):<2}   {wrong_pass:>4}건   {tokens:>10,.0f}   ${cost:.5f}   {calls:>5.1f}번")
    if len(average) == 2 and all(average["direct"]):
        saved = [1 - after / before for before, after in zip(average["direct"], average["mcp"])]
        print(f"\nMCP를 쓰면 토큰 {saved[0]:.0%}, 비용 {saved[1]:.0%} 감소 (음수면 증가)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=len(JOBS))
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    rows = []
    run_id = int(time.time())
    for index, (job, company, expected) in enumerate(JOBS[: args.limit]):
        # 순서 때문에 한쪽이 유리해지지 않도록 번갈아 먼저 물어본다
        for method in (list(METHODS) if index % 2 == 0 else list(METHODS)[::-1]):
            print(f"[{index + 1}/{args.limit}] {company} ({method}) ... ", end="", flush=True)
            saved = OUT / f"{job}-{method}.json"
            try:
                if saved.exists():
                    result = parse_output(saved.read_text(encoding="utf-8"))
                else:
                    result = ask(job, method, run_id)
                    time.sleep(2)
            except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as e:
                sys.exit(f"멈춤\n{e}\n\n끝난 결과는 저장됐어요. 다시 실행하면 이어서 합니다.")
            row = make_row(job, company, expected, method, result)
            rows.append(row)
            save(rows)
            note = "" if (MCP_TOOL in row["tools"]) == (method == "mcp") else "  [주의] 도구 사용이 지시와 다름"
            print(f"{row['answer']} (정답: {expected}) {row['correct']}  토큰 {row['tokens']:,}{note}")
    summary(rows)


if __name__ == "__main__":
    main()
