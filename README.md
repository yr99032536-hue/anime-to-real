# Any2Real Studio

영상에서 장면 전환 후보를 찾고 대표 프레임을 검토하는 로컬 프로토타입입니다. Vite 화면에서 영상을 업로드하면 FastAPI 서버가 OpenCV로 프레임을 추출합니다. 적응형 분석과 24fps 분석을 선택할 수 있습니다.

현재 백엔드가 처리하는 범위는 장면 추출과 작업 상태 조회입니다. 외부 모델을 이용한 이미지·동영상 생성과 최종 영상 재조립은 [확장 설계](docs/ARCHITECTURE.md)에 정리했습니다.

## 설치

Node.js와 npm, Python 3.11 또는 3.12를 준비하세요. 저장소 루트에서 아래 명령을 실행합니다.

```bash
npm ci
python -m venv .venv
```

가상환경에 API 패키지를 설치합니다. 운영체제에 맞는 명령 하나만 실행하세요.

| 환경 | 명령 |
|---|---|
| Windows PowerShell | `.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt` |
| Linux 또는 macOS | `.venv/bin/python -m pip install -r backend/requirements.txt` |

## 실행

두 터미널 모두 저장소 루트에서 엽니다.

1. 첫 번째 터미널에서 `npm run api`를 실행합니다. [API 상태 확인](http://127.0.0.1:8008/api/health)에서 `{"status":"ok"}`가 나오면 준비된 상태입니다.
2. 두 번째 터미널에서 `npm run dev`를 실행하고 [작업 화면](http://127.0.0.1:5178)을 엽니다.
3. 영상을 고르고 분석 방식을 선택한 뒤 **장면 프레임 추출**을 누릅니다.

API는 8008번, 개발 화면은 5178번 포트를 사용합니다. 다른 프로그램이 사용 중인 경우 먼저 해당 포트를 비워 주세요.

## 작업 파일

원본 영상과 대표 프레임은 `storage/jobs/<작업 ID>/`에 남습니다. 이 폴더는 Git 추적 대상에서 제외됩니다. 서버를 재시작하면 메모리에 보관한 작업 상태는 초기화됩니다. 대용량 영상의 동기화를 피하려면 저장소를 클라우드 동기화 폴더 밖에 두세요.
