# web2ebook 소스와 작업 파일

이 폴더에는 웹 리더에서 사용자가 열람할 수 있는 화면을 캡처하고 PDF 또는 검수한 전자책으로 변환하는 소스가 있습니다. 사이트별 캡처 코어와 이전 작업 자료를 보존하며, 공통 출력 선택과 브라우저 연결/일반 탭 전환 절차는 [skills/web2ebook](../skills/web2ebook/SKILL.md)에 있습니다.

- [Bookio 초기 캡처 워크플로](../docs/bookio-workflow.md)
- [Bookio 검증 기록](../docs/bookio-validation.md)
- [통합 웹 리더 스킬](../skills/web2ebook/SKILL.md)
- [루트 사용 안내](../README.md)
- [현재까지 작업 요약](../docs/2026-09-24-web2ebook-summary.md)

`captures/`, `output/`, `work/`와 `.venv/`는 로컬 작업 자료이며 Git과 재사용 스킬 패키지에서 제외합니다. 완성본은 `output/<책이름>/`에 있고 [책별 목록](../docs/output-index.md)에 링크가 있습니다. 전자책 본문·이미지·로그인 상태를 스킬 패키지에 넣지 않습니다.
