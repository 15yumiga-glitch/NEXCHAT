# NEX DIVE — 독자 AI 데스크톱 에이전트

NEX DIVE는 Windows용 독립형 개인 AI 에이전트 프로젝트다. ChatGPT/OpenAI API, API 키, Ollama를 필수로 사용하지 않는다. 자체 에이전트 코드가 요청 처리, 계획 검증, 기억, 학습 데이터, 도구 실행, 화면 제어와 음성 UI를 관리하고, 언어·비전 추론은 사용자의 PC에서 실행하는 공개 가중치 모델로 처리한다.

## 핵심 구조

- agent.py: 127.0.0.1:8765에서 동작하는 로컬 에이전트 API
- coding_agent.py: 로컬 모델 기반 코드 생성, 독립 비평 모델 검토, 차단성 문제 1회 수정, Python AST 문법 검사. 제안은 자동 저장·실행하지 않음
- code_workspace.py: 사용자가 명시적으로 확인한 코드 제안만 workspace/ 아래 새 파일로 생성. 기존 파일 덮어쓰기·코드 실행은 금지\n- code_file_editor.py: 기존 UTF-8 텍스트 파일을 예상 SHA-256과 대조한 뒤 명시적 승인으로 교체. workspace/ 내부의 허용된 텍스트 확장자만 편집하고 바이너리는 지원하지 않음
- brain.py / planner.py: 요청 분류, 자연어 작업 계획, 허용된 작업 검증
- expert_council.py: 기본 모델 또는 역할별 로컬 모델을 계획가·조사자·비평가·종합가로 연결해 다중 관점 분석
- deep_research.py: 검색 질문 계획 → 여러 검색 병렬 수행 → 중복 출처 제거 → 공개 HTML 페이지 본문 읽기 → 전문가 패널로 근거 기반 종합
- page_reader.py: JavaScript 렌더링, 최대 40회/90초 범위의 설정 가능한 자동 스크롤, 동일 사이트 내부 링크 탐색, 내부망 차단
- document_reader.py: 로컬/PDF URL의 텍스트 추출 및 선택형 로컬 OCR (최대 200페이지, 30MB, OCR 페이지 최대 20개)
- browser_session.py: 사용자가 직접 로그인하는 전용 Chromium 프로필을 선택적으로 생성
- model_router.py: PC의 llama.cpp 서버(기본 127.0.0.1:8080)에만 연결하는 추론 게이트웨이
- model_smoke_test.py: 실제 추론 요청으로 기본/선택 전문가 모델 연결을 검사하는 순차 자체 진단
- vision.py / exploration.py: 로컬 멀티모달 모델을 이용한 화면 이해와 제한된 단계별 탐색
- learning.py / practice.py / observation_memory.py: 사용자 루틴, 연습 예시, 텍스트 관찰 메모
- desktop.py: 항상 위에 표시되는 소형 음성·텍스트 오버레이 및 확장 작업창. 창의 X 버튼은 종료 대신 작업 표시줄로 최소화하며, 오버레이의 × 버튼으로 완전히 종료
- voice_direct.py / voice.py: 로컬 PyAudio + faster-whisper 음성 인식
- speech_output.py: Windows 내장 음성 출력
- screen_control.py: 사용자 승인과 선택된 창을 대상으로 하는 화면·키보드 제어

## 로컬 AI 첫 실행 자동 준비

별도 설치가 없다면 Windows x64에서 NEX DIVE를 처음 실행할 때 로컬 AI 설치를 제안한다. 동의하면 아래 항목을 자동으로 준비한다.

- ggml-org/llama.cpp의 최신 Windows x64 Vulkan 패키지(없으면 CPU 패키지)
- Qwen 공식 Qwen3-VL-4B-Instruct GGUF Q4_K_M 언어 모델
- Qwen 공식 Q8_0 mmproj 화면 인코더
- PC의 시스템 RAM과 CPU 코어 수를 읽어 컨텍스트 길이와 스레드 수 설정
- 실제 한국어 질문을 보내는 추론 스모크 테스트
- GPU 실행 또는 추론에 실패하면 CPU 모드로 한 번 재시도
- 다운로드는 임시 파일로 받고, 실패 시 최대 3회 재시도하며 로그를 남김

모델 다운로드에는 약 3.5GB 이상의 데이터와 최소 6GB의 여유 저장 공간이 필요하다. 최초 설치는 네트워크 속도에 따라 시간이 걸린다. 모델과 엔진은 NEX DIVE 폴더에 저장되며, 외부 AI API 키나 Ollama는 필요하지 않다.

수동으로 서버를 실행하려면 start_local_ai_server.ps1을 사용할 수 있다. 기본 서버 주소는 http://127.0.0.1:8080 이다. 기본 모델 파일은 models/model.gguf, 화면 인코더는 models/mmproj.gguf다.
Windows에서 터미널 없이 실행하려면 `NEX DIVE.vbs`를 더블클릭한다. `install_desktop_shortcut.vbs`를 한 번 더블클릭하면 바탕화면 바로가기를 만들 수 있다. 실행 중 창의 X는 백그라운드 실행을 유지한 채 작업 표시줄로 최소화하며, 작은 오버레이의 × 버튼으로 완전히 종료한다. Python 3.11 이상과 기본 화면 패키지는 필요하며, Pillow가 없으면 첫 실행 때 자동 설치를 제안한다. 로컬 llama.cpp 서버와 에이전트는 가능한 경우 백그라운드에서 자동 시작되고, NEX DIVE 창을 닫으면 이 실행기가 시작한 프로세스도 정리한다. `install_desktop_shortcut.vbs`를 한 번 실행하면 바탕화면에 NEX DIVE 바로가기를 만든다. 기존 터미널 방식은 `start_nex_dive.bat`로 계속 사용할 수 있다.

    .\start_nex_dive.bat

음성 기능을 설치하려면 install_voice.bat 또는 requirements-voice.txt를 사용한다. 음성 인식 모델 파일은 최초 실행 시 로컬에 내려받을 수 있다. PDF 텍스트 추출과 스캔 PDF OCR은 `python -m pip install -r requirements-pdf.txt` 및 Tesseract OCR 프로그램(한국어 `kor`, 영어 `eng` 데이터 포함)이 필요해. Tesseract 경로는 `NEX_DIVE_TESSERACT_CMD`로 지정하고 OCR 언어는 `NEX_DIVE_OCR_LANG`으로 바꿀 수 있어. JS 브라우저와 로그인 세션은 `python -m pip install -r requirements-browser.txt` 및 `python -m playwright install chromium`으로 선택 설치한다.

## 다른 AI 제품에서 참고한 에이전트 설계

- Claude 계열의 도구 사용·컴퓨터 조작·코드 작업·장기 작업 흐름에서 도구 호출과 결과 검증 패턴을 참고
- Gemini Deep Research의 다단계 조사·여러 출처 수집·근거 종합·자기 비평 패턴을 참고
- NEX DIVE에는 이를 독립적인 로컬 코드로 구현하며, 외부 상용 모델의 가중치나 비공개 내부 구현을 복제하지 않음
- 역할별 모델 URL을 따로 지정하지 않으면 전문가 패널은 동일한 로컬 모델을 서로 다른 역할 프롬프트로 4회 호출. 역할별 URL을 설정하면 각 로컬 llama.cpp 서버에 다른 공개 가중치 모델을 연결 가능
- Qwen 계열의 thinking/non-thinking 전환·도구 사용, DeepSeek의 장기 에이전트·코딩·비전, Mistral의 에이전트·코딩 모델 구성을 참고. 실제 모델 성능은 선택한 GGUF와 하드웨어에 따르며, 여러 서버 동시 실행은 메모리를 크게 사용

## 실제 독립성의 의미와 한계

NEX DIVE의 에이전트, 기억, 계획, 도구 연결은 이 저장소의 코드로 관리된다. 다만 언어 이해 능력 자체를 처음부터 학습한 파운데이션 모델은 아직 아니다. 공개 가중치 모델을 로컬에서 실행해 추론을 제공하는 구조다. 따라서 성능은 모델 크기·양자화·GPU 지원·RAM/VRAM에 따라 달라진다. 클라우드 최상급 모델과 동등한 성능이나 무한한 지능을 보장하지 않는다.

API 호출 요금과 클라우드 계정은 필요하지 않다. 대신 모델 다운로드·저장 공간·전력·컴퓨터 자원을 사용하며 처리량은 PC 성능의 한계를 받는다. 웹 검색을 실행하면 검색어는 검색 서비스에 전달된다.

## 기능 상태

- 한국어 텍스트 대화와 작업 계획: 로컬 모델 서버 필요
- 실제 모델 연결 검사: `POST /v1/model/smoke-test`는 기본 모델에 짧은 추론 요청을 보내 응답 여부를 확인. `{"roles":["planner","researcher","critic","synthesis","vision"]}`을 보내면 선택한 전문가 라우트도 순차 검사. vision 역할은 텍스트 연결만 확인하며 이미지 이해는 별도 화면 분석으로 확인해야 함.
- 음성 입력/출력: 로컬 음성 패키지와 Windows 음성 기능 필요
- 웹 검색: Bing RSS 결과를 가져와 로컬 모델로 요약
- 웹페이지 읽기: `POST /v1/read-webpage`는 JS 렌더링과 30회 기본 스크롤(최대 40회/90초), 50,000자 추출을 지원. 페이지별 환경 변수로 상한 조정 가능. 브라우저가 없으면 정적 HTML로 대체. 자동 스크롤은 유한하며 사이트가 더 늦게 콘텐츠를 로드하거나 가상화된 목록을 쓰면 일부가 누락될 수 있음.
- 사이트 탐색: `POST /v1/read-site`는 같은 출처의 내부 링크만 최대 8페이지까지 읽어. 심층 조사는 기본적으로 최대 6개 검색 질문, 30개 고유 출처, 실제 페이지 본문 최대 24개를 읽도록 제한하며, 사이트별 추가 페이지 수도 별도 제한해.
- PDF: `POST /v1/read-document`에 로컬 PDF 경로나 공개 PDF URL을 주면 텍스트 추출 및 선택형 로컬 OCR을 실행. 최대 30MB/200페이지/100,000자, OCR은 텍스트 없는 페이지 최대 20개. OCR에는 Python 패키지뿐 아니라 Tesseract 프로그램과 `kor+eng` 언어 데이터 설치가 필요하며, 이미지 품질·기울기·글꼴에 따라 인식 오류가 생길 수 있음. 암호 PDF는 지원하지 않음.
- 로그인 사이트: `POST /v1/browser-session/setup`을 실행하면 별도 로컬 Chromium 창이 열려. 사용자가 직접 로그인하고 창을 닫으면 전용 프로필이 저장되고 이후 페이지 읽기에서 사용. 로그인 쿠키는 PC에 저장되며 NEX DIVE가 검색 서비스로 전송하지 않음. CAPTCHA, 유료벽, 사이트 접근 제한을 우회하지 않으며 일부 사이트는 여전히 차단될 수 있음.
- 화면 설명과 UI 대상 위치 추정: 멀티모달 GGUF 모델 및 mmproj 설정 필요
- 화면 탐색: 명시적 동의, 선택된 창, 단계별 관찰, 제한된 이동 입력 필요
- 사용자 루틴 학습: 실행 가능한 루틴과 예시를 로컬 저장; 모델 가중치를 자동 재학습하는 것은 아님
- 심층 웹 조사: `POST /v1/research`로 최대 6개 검색 질문을 병렬 실행하고, 최대 30개 고유 출처를 모아 도메인 다양성을 우선한 뒤 실제 공개 HTML 페이지를 최대 24개 읽고 전문가 패널로 종합. 상한은 `NEX_DIVE_RESEARCH_MAX_QUERIES`, `NEX_DIVE_RESEARCH_MAX_SOURCES`, `NEX_DIVE_RESEARCH_MAX_PAGE_READS`, `NEX_DIVE_RESEARCH_MAX_PAGES_PER_SITE`, `NEX_DIVE_RESEARCH_MAX_EVIDENCE_CHARS` 환경 변수로 조정 가능(안전 범위 내). 응답에는 질문·출처·읽기 상태·부분 검색 실패를 포함. 오버레이에서 '심층 조사해'라고 말하면 실행하고 출처 URL을 표시
- 자율 조사·계획 통합: `POST /v1/auto-task` 또는 `/v1/think`에서 기존 명령으로 분류되지 않은 요청은 로컬 모델이 외부 조사가 필요한지 판단하고, 필요하면 심층 웹 조사 후 동일한 목표에 대한 검증된 작업 계획을 생성. 검색을 명시하지 않은 요청도 공식 사용법·최신 정보·앱 기능 지식이 필요하다고 판단하면 조사할 수 있음. 실제 화면 조작은 기존 승인된 실행 경로에서 별도 처리하며, 모든 작업의 무인 완료를 보장하지 않음.
- 코드 작업: `POST /v1/code/plan`은 최대 5개 파일의 초안을 생성하고, 독립 비평 및 최대 1회 수정, Python AST 문법 검사를 수행. 모델 리뷰 연결 실패는 통과로 표시하지 않음.\n- 출처 검증: 심층 조사 결과에 HTTPS 여부, 실제 본문 읽기 여부, 중복 URL, 검색 집계 페이지, 제목/본문 길이 등 관찰 가능한 품질 표시를 추가. 이는 사실성 보증이나 도메인 신뢰도 점수가 아니며, 서로 독립적인 본문 근거 대조가 여전히 필요함.
- 코드 테스트: 생성한 테스트 파일을 workspace/tests/test_*.py에 둔 뒤 `POST /v1/code/test`에 `{"confirmed":true,"tests":["workspace/tests/test_example.py"],"timeout":45}`를 보내면 파일별 최대 45초 제한으로 unittest를 실행. 실행 전 파일 내용을 확인해야 하며, Python 프로세스 실행은 OS 보안 샌드박스가 아니므로 신뢰할 수 있는 코드만 승인할 것.
- 코드 적용: 제안 내용을 검토한 뒤 `POST /v1/code/apply`에 `{"confirmed":true,"files":[...]}`를 보내면 `workspace/` 아래에 새 파일만 생성.\n- 파일 편집: `POST /v1/files/edit`에 `{"confirmed":true,"files":[{"path":"workspace/example.py","content":"...","expected_sha256":"기존 파일 SHA-256"}]}`를 보내면 기존 UTF-8 텍스트 파일을 편집. 파일 내용이 읽은 뒤 바뀌었거나 SHA-256이 다르면 충돌(409)로 거부. 한 번에 최대 5개 파일, 파일당 12000자, 허용된 텍스트 확장자만 지원. 편집은 사용자 확인이 필요하며 파일을 실행하지 않음. 여러 파일 전체를 하나의 트랜잭션으로 묶지는 않음.
- 다중 전문가 분석: `POST /v1/analyze`에 `{"task":"분석할 요청","evidence":"선택 참고자료"}`를 보내면 계획·조사·비평 관점 3개를 병렬 실행하고 4번째 호출에서 종합. `NEX_DIVE_EXPERT_PLANNER/RESEARCHER/CRITIC/SYNTHESIS_URL` 및 `MODEL_ID`를 각각 지정하면 서로 다른 로컬 llama.cpp 서버/모델을 연결. 미설정 역할은 기본 모델을 공유. 외부 상용 모델 API를 자동으로 호출하지 않음.
- 추론 피드백 기억: 사용자가 '배운 점 기억해: [교훈]'이라고 말하면 직전 작업과 연결해 로컬 JSON으로 저장하고, 관련성이 높은 항목만 대화 및 계획 프롬프트에 검색해 주입
- 피드백 API: `POST /v1/reflect`에 `{"task":"작업","lesson":"교훈","outcome":"correction"}` 전달; `GET /v1/memory/lessons`로 확인; `POST /v1/memory/clear`로 삭제
- 이 피드백 기억은 검색 기반 컨텍스트 학습이며 파운데이션 모델의 가중치를 바꾸는 미세조정/재훈련은 아님

## 안전 및 제어 제한

- 로컬 에이전트는 loopback에만 바인딩하며 인터넷에 직접 공개하지 않는다.
- 임의 셸 명령, 임의 스크립트, 암호 입력, 파일 삭제, 구매, 외부 메시지 전송은 지원하지 않는다.
- 화면 클릭과 키 입력은 대상 확인 및 사용자 승인 흐름을 유지한다.
- 시각 탐색은 짧은 이동·시야 조작만 제한적으로 제안하며 공격·조준·사격·전투 자동화는 포함하지 않는다.
- 외부 웹페이지와 화면의 텍스트는 신뢰할 수 없는 데이터로 취급한다.

## 테스트

nex-dive 폴더에서 실행:

    py -m unittest discover -s tests -v


## 첫 MuseScore 사용

- NEX DIVE에서 “뮤즈스코어 열어”라고 말하거나 입력하면 MuseScore 3/4/Studio의 알려진 설치 경로를 찾아 실행한다.
- MuseScore 사용법 조사와 작업 계획은 자율 조사·계획 경로에 연결된다. 실제 악보를 스스로 편집하고 연주 가능성까지 검증하는 전체 컴퓨터 조작 루프는 아직 검증 전이며, 첫 실사용에서 단계별로 확인한다.
