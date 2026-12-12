# Any2Real Studio Architecture

## 원칙

프로젝트 소스코드는 동기화 드라이브 밖의 로컬 개발 디렉터리에 둔다.

```text
<repository>
```

Google Drive에는 기획 노트, 회의록, 산출물 백업만 둔다. 실행 중인 앱, `node_modules`, 빌드 결과물, 임시 영상 프레임은 동기화 폴더에 두지 않는다.

## 현재 구조

```text
any2real-studio/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   └── scene_extractor.py
│   └── requirements.txt
├── docs/
│   └── ARCHITECTURE.md
├── src/
│   ├── main.js
│   └── styles.css
├── index.html
├── package.json
├── package-lock.json
├── README.md
└── .gitignore
```

## 권장 확장 구조

현재 `backend/`의 FastAPI 서버와 `src/`의 Vite 화면을 별도 앱으로 나눌 때 다음 구조를 사용할 수 있다.

```text
any2real-studio/
├── apps/
│   ├── web/       # Vite/React 또는 현재 SPA
│   └── api/       # FastAPI
├── packages/
│   └── contracts/ # provider schema, job schema
├── storage/       # git 제외, 로컬 미디어/프레임/cache
└── docs/
```

## 처리 파이프라인

현재 1~2단계는 FastAPI와 OpenCV로 구현했다. 3~6단계는 향후 연동 계획이다.

1. Upload: 원본 애니메이션 파일 저장
2. Scene Extract: OpenCV로 컷 후보와 키프레임 생성
3. Character Refs: 인물별 실사화 기준 이미지/LoRA/IP-Adapter 설정 저장
4. Keyframe Realization: 이미지 생성 API로 키프레임 실사화
5. Video Generation: Runway/Kling/Luma 계열 provider로 구간별 영상 생성
6. Conform: FFmpeg로 원본 타이밍, 컷 길이, 오디오 트랙에 맞춰 재조립

## Provider 설계

Provider는 공통 capability를 가진 어댑터로 분리한다.

```text
ImageToImageProvider
ImageToVideoProvider
VideoToVideoProvider
```

각 provider는 다음 속성을 가져야 한다.

- name
- endpoint
- auth type
- supported inputs
- output type
- polling strategy
- estimated cost
- rate limit

## 저장 위치

개발 중 대용량 파일은 아래처럼 로컬 전용 폴더에 둔다.

```text
<repository>\storage
```

`storage/`는 Git과 Google Drive에 올리지 않는다.
