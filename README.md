# bookio

사용자가 열람할 수 있는 buk.io·뉴필로소퍼 전자책을 화면 캡처로 PDF에 저장하고, 원본을 보존하면서 작은 PDF 사본을 만드는 도구와 Codex 스킬입니다.

## 이번 작업 결과

- 뉴필로소퍼 1–35권, 6,028쪽 캡처·PDF 생성·검수 완료
- 300dpi, 2650×3600px, JPEG Q85로 전권 압축
- 원본 11.95GB → 별도 압축본 3.88GB, **67.53% 감소**
- 원본 PDF 보존, 압축본 이름은 `newphilosopher_vol01_sm.pdf` 형식

도서 본문·캡처 이미지·PDF·로그인 정보는 저장소와 스킬 패키지에 포함하지 않습니다. 실제 PDF는 작업 PC의 `bukio-workflow-source/pdfs/`에 있습니다.

## 다른 세션에서 스킬 사용

1. [`dist/bukio-pdf-capture-1.1.0.zip`](dist/bukio-pdf-capture-1.1.0.zip) 또는 [`.skill` 패키지](dist/bukio-pdf-capture-1.1.0.skill)를 받습니다. 둘은 동일한 ZIP 내용입니다.
2. 내부의 `bukio-pdf-capture` 폴더를 대상 환경의 Codex skills 폴더(일반적으로 `~/.codex/skills/`)에 넣습니다.
3. 새 Codex 세션에서 `$bukio-pdf-capture`를 호출합니다.

기존 스킬이 있다면 먼저 비교·백업합니다. 자세한 내용은 [설치 안내](skills/bukio-pdf-capture/references/installation.md), 전송 무결성은 [SHA256SUMS](dist/SHA256SUMS.txt)를 참고하세요.

```text
$bukio-pdf-capture 이 폴더의 캡처 PDF를 300dpi JPEG Q85로 압축해줘.
원본은 보존하고 신규 파일에 _sm을 붙여줘.
```

## CLI로 PDF 압축

Python 3.10 이상에서 작업용 가상환경을 만들고 `skills/bukio-pdf-capture/requirements.txt`를 설치합니다. 활성화한 가상환경의 Python으로 실행합니다.

```text
python skills/bukio-pdf-capture/scripts/compress_pdf.py --input-dir PATH/TO/PDFS --pattern "newphilosopher_vol*.pdf" --quality 85 --suffix _sm --jobs 2
```

픽셀 수와 용지 크기를 유지합니다. `_sm` 파일은 입력에서 제외하고, 같은 이름의 출력이나 QA 폴더가 있으면 덮어쓰지 않고 중단합니다. 이 도구는 페이지 전체가 하나의 RGB JPEG인 캡처 PDF용입니다. 일반 문서·벡터 PDF를 자동으로 평탄화하지 않습니다.

자세한 옵션과 재개 방법은 [압축 지침](skills/bukio-pdf-capture/references/compression.md)을 참고하세요. 최초 캡처 코어와 사용법은 [기존 워크플로](bukio-workflow-source/README.md)에 있습니다.

## 구성과 검증

- `skills/bukio-pdf-capture/`: 다른 세션에 설치 가능한 스킬 원본
- `bukio-workflow-source/`: 기존 브라우저 캡처·이미지 정규화·PDF 조립 코드
- `scripts/package_skill.py`: 명시된 8개 파일만 담는 재현 가능한 패키지 빌드
- `tests/test_compression.py`: 원본 보존·중복 이미지·페이지 규격·덮어쓰기 방지 검사
- [작업 기록](docs/2026-09-23-work-log.md): 캡처, 압축 비교, 전권 처리, 패키징 검증

```text
python tests/test_compression.py
python tests/test_package.py
node bukio-workflow-source/tests/test_capture_engine.cjs
python bukio-workflow-source/tests/smoke_test.py --work-dir work/smoke-test
python scripts/package_skill.py
```

브라우저 캡처에는 지원되는 브라우저 도구와 해당 브라우저의 사용자 로그인 세션이 필요합니다. 기존 PDF 압축은 브라우저나 로그인 없이 실행됩니다.
