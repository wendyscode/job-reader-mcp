# 에이전트 팀: 몰티(OpenClaw) + Hermes

텔레그램으로 일을 시키면 OpenClaw가 Hermes에게 맡기고, 결과를 검토해서 답하는 개인용 에이전트 팀입니다. 실제로 쓰는 설정과 규칙에서 개인정보를 빼고 정리했습니다.

## 구조

```
사용자(텔레그램)
   ↓ ↑
몰티 (OpenClaw) ── ACP ──→ Hermes
   │                       조사, 초안
   └── MCP ──→ job-reader-mcp
               공고 읽기, 지원 이력 확인
```

| 이름 | 역할 | 규칙이 있는 곳 |
|---|---|---|
| 몰티 (OpenClaw) | 일 맡기기, 사실 확인, 검토, 보고 | [molty/AGENTS.md](molty/AGENTS.md) |
| Hermes | 조사, 초안 작성 | [hermes/task-prompt.md](hermes/task-prompt.md) |
| 사용자 | 일 시키기, 최종 판단 | |

- **ACP**는 에이전트가 다른 에이전트에게 일을 맡기는 연결이고, **MCP**는 에이전트가 도구를 쓰는 연결입니다.
- 모델은 OpenRouter의 DeepSeek V4 Flash를 썼습니다.
- 공고 한 건을 판정하는 일은 몰티가 MCP 도구로 직접 합니다. [비교 평가](../README.md#비교-평가)도 몰티에게 직접 물어서 쟀고, 팀으로 나눈 효과를 잰 것은 아닙니다.

## 쓰면서 고친 것

| 문제 | 바꾼 것 | 결과 |
|---|---|---|
| 상세요강을 못 읽고 필수 조건을 놓침 | iframe까지 읽는 `get_job_detail` 도구를 만들고 항상 쓰게 함 | 공고 10건 비교에서 정확도는 비슷, 토큰 중앙값 72~76% 감소 |
| 마감된 공고를 "모집 중"으로 보고함 | 마감 문구와 회사 홈페이지를 둘 다 확인하게 함 | 따로 재지 않음 |
| 지원 목록을 통째로 읽어야 함 | 회사 이름만 비교하는 `check_applied` 도구를 만듦 | 두 도구를 함께 써서 판정하는 것 확인 |
| 원문에 없는 말을 사실처럼 씀 | 원문에 없으면 "추측"이라고 쓰게 함 | 따로 재지 않음 |
| 작업이 언제 끝나는지 알 수 없음 | 시작, 단계, 종료 때 보고하고 걸린 시간을 기록하게 함 | 따로 재지 않음 |

## 연결하기

OpenClaw 2026.12.21과 macOS에서 썼습니다. OpenClaw와 Hermes를 먼저 설치하고 각각 모델을 연결해야 합니다.

```bash
# Hermes가 ACP로 일을 받을 수 있는지 확인
hermes acp --check

# OpenClaw에 Hermes 등록
openclaw plugins install @openclaw/acpx
openclaw config set plugins.entries.acpx.enabled true
openclaw config set plugins.entries.acpx.config.agents.hermes.command "$(which hermes)"
openclaw config set plugins.entries.acpx.config.agents.hermes.args '["acp"]'
openclaw config set acp.enabled true
openclaw config set acp.dispatch.enabled true
openclaw config set acp.backend acpx
openclaw config set acp.allowedAgents '["hermes"]'
openclaw config validate
openclaw gateway restart
```

그다음 OpenClaw 채팅에서 `/acp doctor`로 연결을 확인합니다. 일을 맡긴 뒤 `/acp sessions`에 `hermes`가 보이면 실제로 Hermes가 실행된 것입니다.

설정이 들어간 모습은 [openclaw.example.json](openclaw.example.json)에 있습니다. 필요한 부분만 담았으니 기존 설정 파일을 이 파일로 덮어쓰지 마세요. MCP 도구 연결은 [저장소 README](../README.md#실행하기)에 있습니다.

## 한계

- 검토하는 에이전트도 틀립니다. [실제 예시](examples/npu-gpu-review.md)에서 두 에이전트가 모두 놓친 내용이 있었습니다.
- 에이전트를 나눈 것이 혼자 할 때보다 나은지는 비교하지 않았습니다.
- 규칙은 글로 적은 지시라서 항상 지켜진다고 보장할 수 없습니다.

API 키, 봇 토큰, 사용자 정보, 대화 기록, 지원한 회사 목록은 올리지 않았습니다.

규칙과 문서는 Claude의 도움을 받아 작성했습니다.
