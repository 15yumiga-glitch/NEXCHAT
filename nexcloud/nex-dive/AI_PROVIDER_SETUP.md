# NEX DIVE — 독자 로컬 AI 엔진

NEX DIVE는 ChatGPT/OpenAI API나 Ollama에 의존하지 않는다. 이 프로젝트가 직접 소유하는 것은 에이전트 루프, 대화 상태, 작업 계획, 기억, 도구 실행, 화면 분석 연결, 검증 및 사용자 승인 흐름이다. 언어·비전 추론은 사용자가 PC에서 실행하는 공개 가중치 모델을 이용한다.

## 구성

- NEX DIVE Agent: 요청 이해, 계획, 기억, 도구 연결, 실행 결과 처리
- Local Inference Gateway: PC의 llama.cpp 서버에만 연결 (127.0.0.1:8080)
- Local Multimodal Vision: 화면 이미지를 로컬 비전 모델에 전달
- Learning & Memory: 사용자가 가르친 루틴과 관찰 메모를 로컬에 저장
- Desktop Controller: Windows 앱·키보드·마우스 조작. 권한과 확인 흐름 유지

모델은 독자적인 파운데이션 모델을 처음부터 학습한 것이 아니다. 공개 가중치 모델을 로컬에서 실행하고, 그 위에 NEX DIVE의 독자 에이전트·기억·계획·도구 시스템을 구축하는 구조다. 모델 성능은 선택한 모델, 양자화, 메모리, GPU 백엔드에 따라 달라지며 클라우드 최상급 모델과 동일하다고 보장하지 않는다.

## 실행 준비

1. Windows용 llama.cpp 배포본에서 llama-server.exe를 준비한다.
2. 호환되는 GGUF 텍스트/비전 모델 파일을 준비한다. 화면 분석과 시각 탐색을 쓰려면 이미지 입력을 지원하는 멀티모달 모델 및 해당 모델의 mmproj 파일이 필요할 수 있다.
3. llama-server.exe와 모델 파일을 준비한 뒤 아래 환경 변수를 설정한다.

- NEX_DIVE_LLAMA_SERVER: llama-server.exe의 전체 경로 (기본: 이 폴더의 llama-server.exe)
- NEX_DIVE_MODEL_PATH: GGUF 모델 전체 경로 (기본: models\model.gguf)
- NEX_DIVE_MMProj_PATH: 선택적 mmproj 파일 전체 경로
- NEX_DIVE_GPU_LAYERS: GPU 오프로딩 레이어 수 (기본 99; 문제가 있으면 0 또는 작은 값으로 낮춤)
- NEX_DIVE_LOCAL_MODEL_URL: 기본 http://127.0.0.1:8080/v1/chat/completions
- NEX_DIVE_LOCAL_MODEL_ID: 기본 local-model

PowerShell에서 이 폴더로 이동한 다음:

    .\start_local_ai_server.ps1

서버가 준비되면 별도 터미널에서 기존 NEX DIVE 실행기를 시작한다. 서버 상태 확인:

    Invoke-RestMethod http://127.0.0.1:8080/health
    Invoke-RestMethod http://127.0.0.1:8765/v1/capabilities
    Invoke-RestMethod http://127.0.0.1:8765/v1/diagnostics

## 개인정보와 비용

- 모델 추론 요청은 기본적으로 같은 PC의 loopback 주소로만 전송된다.
- API 키나 클라우드 계정이 필요하지 않고 토큰별 API 요금도 발생하지 않는다.
- 모델 다운로드, 저장 공간, 전력, PC 자원은 사용한다. 로컬 실행도 하드웨어 한계 때문에 무한한 처리량이나 무한한 지능을 뜻하지 않는다.
- 화면 캡처는 기존의 명시적 관찰 흐름을 따르며, 클릭·키 입력 등 실제 조작은 별도 권한/확인 절차를 유지한다.
- 웹 검색은 인터넷을 사용하므로 검색 사이트에 검색어가 전송된다. 검색 결과 페이지의 문구는 신뢰할 수 없는 외부 데이터로 취급한다.

## 문제 해결

- 서버 연결 실패: llama-server가 8080 포트에서 실행 중인지 확인한다.
- 메모리 부족/느림: 더 작은 양자화 모델을 사용하거나 GPU 레이어 수를 낮춘다.
- 비전이 작동하지 않음: 선택한 GGUF가 멀티모달 이미지 입력을 지원하는지, mmproj가 필요한 모델인지 확인한다.
- 모델별 JSON 모드 지원이 다를 수 있다. 계획/탐색 응답이 JSON 검증에 실패하면 모델 설정을 확인한다.

API 키를 소스 코드나 GitHub에 넣지 않는다. 이 로컬 구성에는 API 키 자체가 필요하지 않다.
