"""실제 공고 화면의 구조를 본뜬 가짜 공고로 읽기 결과를 확인하는 시험. 인터넷 없이 돈다."""
import httpx
import job_mcp as j

def main_html(company, title, career, extra="", closed=False):
    end = '<span>마감되었습니다.</span>' if closed else ''
    ld = '' if closed else '<script type="application/ld+json">{"@type":"JobPosting"}</script>'
    return f'''<body><header><h1><a><img alt="JOBKOREA"></a></h1><nav><ul><li><a>신입·인턴</a></li></ul></nav></header><main><div><a><h2>{company}</h2></a></div><div><h1>{title}</h1></div>
<div><span>모집요강</span><div><div><div><span>모집분야</span></div><div><span>기술지원 엔지니어</span></div></div></div><div><div><span>모집인원</span><span>2<!-- -->명</span></div><div><span>고용형태</span><div><div><div><span>정규직</span><span>(수습 6개월)</span><span>, </span></div></div><div><div><span>계약직</span><span>(근무기간 2년, 정규직 전환 가능)</span></div></div></div></div><div><span>급여</span><span>연봉 4,000만원 이상 (면접 후 결정)</span></div><div><span>근무지주소</span><div><div><span>경기 성남시 분당구 가상로 1</span><button><span><span>지도보기</span></span><i></i></button></div></div></div></div></div>
<div><div>지원자격</div><div><div><span>경력</span><div>{career}</div></div><div><span>학력</span><div><span>대졸이상</span></div></div><div><span>스킬</span><span></span></div><div><span>우대조건</span><div><div><span>외국어</span><ul><li><span></span><span><span>[<!-- -->] <!-- --> </span></span></li></ul></div></div></div></div></div></main>
<div hidden id="S:4"><div><div>{end}<div><div><div><span>시작일</span></div><div><span>2026.11.06(금)</span></div></div><div><div><span>마감일</span></div><div><span><span>상시채용</span></span></div></div></div></div></div></div>
<div hidden id="S:2"><div><div><div><div></div></div><div><span>사원수</span></div><div><div>50명 이하</div> </div></div></div></div></body>{ld}'''

DETAIL = '''<body><div id="details-section"><table><tr><td><div id="detail-content"><div>유한회사 가상카메라는 시험용으로 지어낸 회사입니다. 카메라와 녹화 장비, 회의 시스템을 만들고 판매하며, 기술지원 엔지니어는 고객사의 제품 도입과 설치를 돕고 문제를 해결합니다. 모니터 &amp; 음향 장비도 다룹니다.</div><table><tr><td><span>[직무 요건]</span><table></table><span>?&nbsp; 대졸 이상, 컴퓨터 또는 IT 관련 경력 보유</span><table></table><span>?&nbsp; 한국어 및 중국어 (필수)</span><table></table><span>?&nbsp; 뛰어난 다문화 소통 능력, 표현력</span></td></tr></table></div></td></tr></table></div></body>'''
IMG = '<body><div id="detail-content"> <img src="//file2.jobkorea.co.kr/x"></div></body>'
PAGES = {
  "50322297": (main_html("유한회사 가상카메라", "카메라 기술지원 엔지니어 신입/경력", "<span>경력무관</span>"), DETAIL),
  "50394023": (main_html("가상장비", "서비스 엔지니어", "<span>경력</span><span>(3년이상)</span>"), DETAIL),
  "49948459": (main_html("가상서버㈜", "[신입] AI/HPC 엔지니어", "<span>신입</span>", closed=True), IMG),
}
def handler(req):
    if req.url.path.endswith("Comt_Ifrm"):
        return httpx.Response(200, text=PAGES[req.url.params["Gno"]][1])
    jid = req.url.path.rsplit("/", 1)[1]
    if jid == "11111111": raise httpx.ConnectTimeout("t")
    if jid == "22222222": return httpx.Response(403)
    return httpx.Response(200, text=PAGES[jid][0]) if jid in PAGES else httpx.Response(404)

real = httpx.Client
j.httpx.Client = lambda **k: real(transport=httpx.MockTransport(handler), **k)

def test_reads_required_language():
    r = j.read_job("https://www.jobkorea.co.kr/Recruit/GI_Read/50322297?Oem_Code=C1")
    assert "\n? 한국어 및 중국어 (필수)\n" in r
    assert "회사: 유한회사 가상카메라" in r and "제목: 카메라" in r and "모집 상태: 모집 중" in r
    assert "고용형태: 정규직 (수습 6개월), 계약직" in r and "경력: 경력무관" in r and "사원수: 50명 이하" in r and "마감일: 상시채용" in r
    assert "지도보기" not in r and "[경고]" not in r
    assert "스킬:" not in r and "스킬·외국어 칸 일부" in r
def test_career():
    assert "경력: 경력 (3년이상)" in j.read_job("50394023")
def test_closed_image_posting():
    r = j.read_job("49948459")
    assert "모집 상태: 마감" in r and "[경고]" in r and "이미지 1장" in r
def test_errors():
    for x in ["99999999", "11111111", "22222222", "안녕", "https://evil.com/GI_Read/50322297"]:
        r = j.read_job(x); assert r.startswith("[오류]")

LIST = """# 지원 제외 회사 목록
규칙: 아래 회사는 직무가 달라도 추천하지 않는다.
## 올해 지원한 회사
- ASML Korea
- NC(엔씨소프트)
- 카카오게임즈
- 카카오페이
- 넥슨코리아
- 크로마에이티이
- 레이
- 호리바코리아
## 추가
- 가상카메라, 가상과일 (지원 안 함, 제외한 회사)
"""
def test_check(tmp_path, monkeypatch):
    f = tmp_path / "a.md"; monkeypatch.setattr(j, "APPLIED_FILE", f)
    assert j.check_companies("카카오").startswith("[오류]")
    f.write_text("# 제목\n", encoding="utf-8"); assert "하나도 없음" in j.check_companies("카카오")
    f.write_text(LIST, encoding="utf-8")
    r = j.check_companies("(주) 가상과일, 유한회사 가상카메라, 엔씨소프트, asml korea, ㈜카카오, 카카오게임즈, 크로마에이티이㈜한국지점, 안랩, 넥슨, 레이저텍, 바레이, 가상장비")
    v = dict(l.split(": ", 1) for l in r.split("\n")[1:])
    for k in ["(주) 가상과일", "유한회사 가상카메라", "엔씨소프트", "asml korea", "카카오게임즈"]: assert v[k].startswith("있음"), k
    for k in ["㈜카카오", "크로마에이티이㈜한국지점", "넥슨", "레이저텍"]: assert v[k].startswith("확인 필요"), k
    for k in ["안랩", "바레이", "가상장비"]: assert v[k] == "목록에 없음", k
    assert j.check_companies(" , ").startswith("[오류]")

NEW = """<body><main><a><h2>㈜가상인프라</h2></a><h1>[외국계] IT Infra Engineer SE 주니어(분당판교)</h1><section id="details-section"><section id="position-section"><h2>총 <span>1</span>개의 포지션</h2><ul><li><h3><button><span><strong>IT Infra Engineer 개발팀 보조업</strong><span><span>신입·경력1년↑</span><span>정규직(수습 3개월)·계약직(협의)</span></span></span><span></span></button></h3></li></ul></section></section><section><dl><div><dt>시작일</dt><dd>2026.12.22(화)</dd></div><div><dt>마감일</dt><dd>2027.01.31(일)</dd></div></dl></section></main><div><div><div><div><div></div><a><span>지도보기</span></a></div><div><span>위치</span></div><div><div>서울 어딘가 가상로 10</div> </div></div></div></div></body><script type="application/ld+json">{"@type":"JobPosting"}</script>"""
def test_new_layout():
    PAGES["50580149"] = (NEW, DETAIL)
    r = j.read_job("50580149")
    assert "포지션: IT Infra Engineer 개발팀 보조업 | 신입·경력1년↑ | 정규직(수습 3개월)·계약직(협의)" in r
    assert "마감일: 2027.01.31(일)" in r and "위치: 서울 어딘가" in r and "[경고]" not in r and "모집 상태: 모집 중" in r
    PAGES["50580150"] = ("<main><h1>x</h1></main>", DETAIL); assert "칸을 못 읽음" in j.read_job("50580150")

def test_exact_employee_count():
    page = main_html("가상보안㈜", "필드엔지니어", "<span>신입·경력</span>") + r'<script>self.push([1,"{\\\"info\\\":{\\\"employeeCount\\\":30,\\\"x\\\":1}"])</script>'
    assert 'employeeCount' in page
    PAGES["50400893"] = (page, DETAIL)
    assert "사원수: 30명 (화면 표시: 50명 이하)" in j.read_job("50400893")
