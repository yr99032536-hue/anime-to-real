<h1 align="center">Any2Real Studio</h1>
<p align="center"><strong>Vite · FastAPI · OpenCV</strong></p>

브라우저에서 영상을 선택하면 OpenCV가 장면 전환 지점을 찾아 대표 프레임과 미리보기를 저장합니다. 분석은 로컬에서 실행되며, 작업 ID로 진행률과 결과를 조회할 수 있습니다.

## 장면 추출 과정

```mermaid
flowchart TD
  UI["브라우저에서 영상 선택"] --> API["FastAPI가 작업 ID 발급"]
  API --> F["OpenCV 분석"]
  F --> A["적응형 샘플링"]
  F --> B["24fps 모드"]
  A --> R["대표 프레임과 미리보기 저장"]
  B --> R
  R --> UI2["브라우저에서 결과 검토"]
  API -.-> P["작업 ID로 진행률 조회"]
  P -.-> UI2
```

| 기능 | 구현 |
|---|---|
| 영상 업로드 및 진행률 표시 | [화면과 API 호출](src/main.js) |
| 작업 생성 및 상태 관리 | [작업 생성·조회 API](backend/app/main.py) |
| 장면 전환 검출 | [프레임 샘플링과 비교](backend/app/scene_extractor.py) |

외부 모델을 이용한 이미지·영상 생성과 최종 편집 계획은 [확장 설계](docs/ARCHITECTURE.md)에 정리했습니다.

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
