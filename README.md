# Any2Real Studio

Google Drive 동기화 폴더 밖에 둔 표준 Vite 프론트엔드 프로토타입입니다.

## 위치

```text
C:\Users\임영래\Projects\any2real-studio
```

## 실행

```bash
npm install
npm run api
npm run dev
```

프론트엔드 개발 서버는 `http://127.0.0.1:5178`입니다.
백엔드 API 서버는 `http://127.0.0.1:8008`입니다.

Python 의존성은 처음 한 번 아래처럼 설치합니다.

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
```

## 구조

```text
any2real-studio/
├── index.html
├── package.json
├── README.md
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   └── scene_extractor.py
│   └── requirements.txt
└── src/
    ├── main.js
    └── styles.css
```

## 설계 원칙

- 소스코드는 Google Drive, OneDrive 같은 동기화/가상 드라이브 밖에 둡니다.
- Git 저장소는 로컬 프로젝트 폴더에서 관리합니다.
- Google Drive에는 기획 문서, 산출물, 백업 압축본만 보관합니다.
- 프론트엔드는 Vite로 실행하고, 이후 FastAPI 백엔드는 별도 `backend/` 폴더로 분리합니다.
- 디자인은 Mintlify 스타일 토큰을 기반으로 구성했습니다.
