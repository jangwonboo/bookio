# web2ebook 작업 요약 — 2026-09-24

## 이름과 저장 위치

기존 `bukio-workflow-source/`를 `web2ebook/`로 옮겼다. 기존 Bookio 설명서는 `docs/bookio-workflow.md`로 보존하고 `web2ebook/README.md`를 소스 폴더의 진입점으로 남겼다. Bookio·Kindle의 사이트별 설정과 코드를 통합 스킬 `$web2ebook`으로 합쳤다. `dist/`에는 통합 스킬의 현재 패키지만 둔다.

## 완료한 결과

| 작업 | 결과 |
|---|---|
| 뉴필로소퍼 | 1–35권, 6,028쪽 300dpi PDF; 원본 보존, JPEG Q85 `_sm` 35개. 합계 11.95GB → 3.88GB, 67.53% 감소. |
| 스켑틱 | 1–47권, 가변 본문 포함; 원본 PDF와 300dpi JPEG Q85 `_sm` 각 47개. |
| Kindle 『Switch』 PDF | 표지부터 마지막 출판사 화면까지 296개 연속 리더 화면. 812×1113px 캡처, 200dpi, 3:4 여백, 69,217,142바이트 PDF. |
| Kindle Markdown 시험 | 형태가 다른 10개 화면에서 OCR·그림 분리·원본 비교. 이후 처음 20개 화면을 연속 문단과 제목·기울임·인용·그림으로 정리한 Markdown·HTML·TXT 및 감사 기록 생성. |
| Kindle EPUB 시험 | 처음 20화면 Markdown을 EPUB 3으로 변환. 기존 시험본 `web2ebook/output/kindle_switch_first20.epub`은 481,940바이트. 새 범용 변환기로 재생성한 시험본도 내부 구조와 이미지 링크를 검증했다. |

현지 완성본은 `web2ebook/output/<책이름>/`에, 원본 화면은 `web2ebook/captures/`에 있었으나 2026-12-16에 삭제했다. 이 폴더들은 Git에서 제외한다. 원본 Kindle 화면 20개에는 본문 삽화가 없어서 표지와 출판사 마크 2개만 별도 이미지로 보존했다. Kindle 텍스트는 리더 DOM의 네이티브 본문이 아니라 렌더링된 이미지에 대한 OCR과 원본 대조로 생성했다. 정확한 원본 글꼴 종류는 화면만으로 확정할 수 없고, HTML/EPUB의 Georgia는 근사치다.

## 재사용 가능한 스킬

`skills/web2ebook/`은 특정 책·사이트·화면 크기·DPI를 가정하지 않는다. 지원되는 브라우저 도구로 사용자가 열람 가능한 DOM 텍스트나 렌더링 화면을 수집하고, `draft_ocr.py`로 화면별 초안과 출처 기록을 만든다. 검수한 그림 좌표는 `crop_images.py`로 원본 픽셀 크기의 PNG로 분리한다. 문장·문단 연결, 제목 계층, 강조, 인용, 표·캡션 위치를 원본과 검토한 `reviewed.md`에서 `build_ebook.py`가 `.txt`, `.md`, `.html`, `.epub`을 생성한다. 사이트별 페이지 이동과 캡처는 관찰한 리더에 맞춰 수행해야 한다.

스킬 원본은 `skills/web2ebook/`, 설치본은 사용자 Codex skills 폴더, 현재 배포물은 `dist/web2ebook-2.0.3.skill`·`.zip`·`.sha256`에 둔다. 패키지는 허용한 스킬 파일만 담고 책 본문·캡처·인증 상태를 포함하지 않는다.

## 검증과 범위

기존 PDF 스킬의 압축·캡처·패키지 검사를 유지한다. 새 범용 스킬은 합성 자료로 DOM 초안, 그림 크롭, Markdown 이미지 링크, 텍스트·HTML·EPUB 변환, 탐색 링크, 원본 보호를 검사했다. 실제 『Switch』 처음 20화면 Markdown에도 범용 변환기를 적용해 EPUB을 생성했다. EPUB 내부 ZIP·XML·manifest·이미지·목차 링크와 브라우저에서 풀어 본 XHTML 표시를 확인했다. 별도 전자책 리더 앱별 호환성은 이 기록의 검증 범위 밖이다.

이 작업은 사용자 요청 범위의 결과물을 만든다. 자동 OCR 초안만으로 문장 연결이나 강조 복원을 완료했다고 판단하지 않는다. 기존 10~20화면 Markdown·EPUB 시험 산출물은 정리했고 전권 완성본만 `web2ebook/output/`에 남겼다.

후속 점검에서 HTML/EPUB 본문이 `<ns0:p>`처럼 접두사가 붙은 XHTML 태그로 저장되는 문제를 발견했다. `build_ebook.py`가 OPF 네임스페이스를 전역 등록한 뒤 본문을 직렬화한 것이 원인이었다. 본문과 목차를 기본 XHTML 네임스페이스로 먼저 직렬화하도록 수정하고 Aladin 전권 HTML·EPUB 두 형식을 재생성했다. 재생성한 reflow HTML과 EPUB에 단락 요소 570개가 있고, 태그에 `ns0:` 접두사가 없음을 검사했다.

Aladin 『생각을 잃어버린 사회』의 최종본은 본문을 재배치할 수 있는 reflow판으로 정했다. `web2ebook/output/aladin_thinking_society/` 바로 아래에 EPUB·HTML·Markdown·TXT와 필요한 이미지·메타데이터를 모았고, 화면 보존용 facsimile판과 빈 reflow 폴더는 정리했다.
