# NEXCHAT

친구들과 QR 초대 링크로 입장해 실시간 대화하는 웹 채팅 앱입니다.

## 실행 방법 (Windows)

1. Node.js 18 이상을 설치합니다: https://nodejs.org/
2. 이 폴더를 압축 해제합니다.
3. 폴더 안에서 PowerShell 또는 CMD를 엽니다.
4. 아래 명령어를 차례대로 실행합니다.

```powershell
npm install
npm start
```

5. PC 브라우저에서 http://localhost:3000 을 엽니다.

## 친구와 실제로 채팅하려면

`localhost`는 내 PC에서만 열립니다. 친구가 인터넷으로 접속하려면 이 프로젝트를 온라인 Node.js 호스팅 서비스에 배포해야 합니다.

- GitHub에 프로젝트를 올립니다.
- Node.js 웹 서비스로 배포합니다.
- Build command: `npm install`
- Start command: `npm start`
- 배포된 HTTPS 주소를 `PUBLIC_URL` 환경 변수에 설정합니다. 예: `https://your-app.example`
- 배포가 끝나면 그 HTTPS 주소를 열고 방을 만든 뒤 QR/초대 링크를 친구에게 공유합니다.

호스팅 업체의 무료 요금제는 잠자기, 사용량 제한, 서비스 변경이 있을 수 있습니다. 실제 공개 배포 전에 해당 서비스의 현재 조건을 확인하세요.

## 현재 버전의 동작 및 제한

- Socket.IO 기반 실시간 텍스트 채팅
- 방 코드 7자리, QR 및 초대 링크
- 방당 최대 20명
- 닉네임 최대 20자, 메시지 최대 500자
- 메시지 전송 속도 제한
- 메시지/방 정보는 서버 메모리에만 저장되며 서버 재시작 시 사라집니다.
- 파일/사진 업로드, 계정 로그인, 영구 메시지 저장은 포함하지 않습니다.

## 안전하게 사용하기

초대 링크를 아는 사람은 방에 들어올 수 있으므로 믿을 수 있는 친구에게만 공유하세요. 실명, 전화번호, 학교, 주소, 비밀번호 등 개인정보를 채팅에 올리지 마세요. 모르는 사람이 들어오면 방을 닫고 새 방을 만드세요.

## NEXCLOUD (zero-additional-host development mode)

The NEXCLOUD control plane is mounted in the existing NEXCHAT Node.js service:

- Dashboard: `/nexcloud/`
- Health: `/nexcloud/health`
- Status API: `/nexcloud/v1/status`
- NEXCHAT settings bridge: `/api/nexcloud/status`

This reuses the current web host instead of creating a second paid service.
It is a development control plane, not a physical Korea server. The Korea
region identifier is metadata only. See [NEXCLOUD integration](./nexcloud/INTEGRATION.md)
and the [development roadmap](./nexcloud/ROADMAP.md).

## NEXCHAT 음성·영상 TURN 서버

자체 TURN 중계 서버(coturn) 구성은 [turn-server 폴더](./turn-server/README.md)를 참고하세요. 이 구성은 별도의 공개 IP와 UDP 포트를 지원하는 Linux 호스트가 필요하며, Render 웹서비스 안에서 실행되는 것은 아닙니다. 설정 파일만 저장된 상태이며 실제 서버 실행 및 통화 테스트는 아직 완료되지 않았습니다.
