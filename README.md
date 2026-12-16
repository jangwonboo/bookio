# web2ebook

사용자가 열람할 수 있는 Kindle·Aladin·Bookio 등 웹 리더를 TXT·Markdown·HTML·EPUB 또는 화면 PDF로 저장하는 단일 Codex 스킬입니다. 설치·호출 이름은 `$web2ebook`입니다.

## 출력 선택과 저장 설정

| 경로 | 저장된 기본값 |
|---|---|
| 텍스트·그림 추출 | 읽기 순서와 문단·제목·강조를 원본과 검수한 뒤 TXT·Markdown·HTML·EPUB 생성 |
| Bookio PDF | 요청한 전권 또는 전호, 가변 본문 포함, 300dpi 원본과 JPEG Q85 `_sm` 사본 |
| Kindle PDF | 현재 위치부터 10화면, 현재 창·배율·글꼴 유지, 200dpi와 3:4 사방 여백 |
| Aladin·기타 화면 PDF | 실제 리더에서 범위와 화면 크기를 확인한 뒤 이미지 PDF 생성 |

사용자의 명시적 범위·형식·DPI·파일명 지정이 저장된 기본값보다 우선합니다. Kindle 전권 요청은 10화면 기본값을 대체합니다. 최종 산출물은 작업 PC의 `web2ebook/output/<책이름>/`에 둡니다. [완성본 목록](docs/output-index.md)을 참고하세요. 도서 본문·캡처·인증 상태는 저장소와 스킬 패키지에 포함하지 않습니다.

텍스트·그림을 직접 추출할 수 없어 화면 캡처나 OCR을 사용하는 경우, Markdown·EPUB만 요청했더라도 **요청한 전체 범위의 캡처 PDF를 함께 생성·검증해 최종 책 폴더에 보관**합니다. PDF 검증 전에는 원본 캡처를 삭제하지 않으며, 정리할 때도 최종 PDF는 남깁니다. DPI·여백은 사용자 지정 또는 기존 사이트별 기본값을 따릅니다.

## 설치와 사용

[web2ebook 2.0.3 패키지](dist/web2ebook-2.0.3.skill)를 대상 환경의 Codex skills 폴더(보통 `~/.codex/skills/`)에 풀어 `web2ebook/SKILL.md`가 보이도록 합니다. 동일 내용의 [ZIP](dist/web2ebook-2.0.3.zip)과 [SHA-256](dist/web2ebook-2.0.3.sha256)도 있습니다. 새 세션에서 `$web2ebook`을 호출합니다. 기존 Bookio·Kindle 개별 스킬 대신 이 스킬에서 사이트별 경로를 선택합니다.

```text
$web2ebook 현재 열린 Kindle 책을 현재 창 설정으로 10화면 PDF 캡처해줘.
$web2ebook 로그인된 스켑틱 전권을 300dpi PDF와 Q85 _sm 사본으로 저장해줘.
$web2ebook 현재 Aladin 책의 텍스트와 그림을 검수해 EPUB으로 만들어줘.
```

스킬 원본은 [skills/web2ebook](skills/web2ebook/SKILL.md)에 있습니다. Bookio·Kindle의 화면 측정과 캡처 조건은 스킬의 각 사이트별 참고 문서에 있습니다. 브라우저 연결이 리더를 닫는 경우 일반 탭의 화면·입력 방식으로 진행하고, 그 방식에서 확인할 수 없는 DOM 상태는 주장하지 않습니다.

## 로컬 도구와 문서

작업용 가상환경에 [의존성](skills/web2ebook/requirements.txt)을 설치합니다. Bookio PDF 압축에는 `skills/web2ebook/scripts/compress_pdf.py`, Kindle 여백 PDF에는 `skills/web2ebook/scripts/build_kindle_pdf.py`, 검수된 Markdown의 EPUB 변환에는 `skills/web2ebook/scripts/build_ebook.py`를 사용합니다. PDF DPI는 캡처 픽셀과 용지 크기의 관계를 정하며 원본에 없던 세부를 만들지 않습니다.

기존 브라우저 캡처 소스는 [web2ebook](web2ebook/README.md)에 있습니다. 상세 기록은 [Bookio 워크플로](docs/bookio-workflow.md), [검증 기록](docs/bookio-validation.md), [작업 요약](docs/2026-09-24-web2ebook-summary.md), [최신 handoff](docs/2026-12-16-handoff.md)을 참고하세요. 스킬 패키지는 `python scripts/package_skill.py`로 재현하며, 회귀 검사는 `tests/`와 `web2ebook/tests/`에 남겨 둡니다.
