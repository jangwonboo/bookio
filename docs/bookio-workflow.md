# bukio 캡처 → 규격 맞춤 → PDF 생성 워크플로

> 2026-09-23 업데이트: 이 문서는 최초 1~3권 캡처 코어의 사용법을 보존합니다. 이후 35권(6,028쪽) 캡처와 JPEG Q85 전권 압축을 완료했습니다. 재사용 가능한 압축 스킬·패키지는 [저장소 안내](../README.md), 작업 결과는 [작업 기록](2026-09-23-work-log.md)을 참고하세요.

이 패키지는 이 대화에서 뉴필로소퍼 1~3권에 사용했던 코드와 검증 결과를 정리한 것입니다. 도서 본문, 캡처 이미지, PDF, 로그인 정보는 포함하지 않습니다.

아래 상대경로와 명령은 저장소의 `web2ebook/` 폴더에서 실행하는 것을 기준으로 합니다.

## 실행 환경

- **브라우저 캡처:** Codex의 `cua_repl` 및 연결된 Chrome에서 실행합니다. 일반 브라우저 콘솔이나 `node capture_in_codex.js`로 캡처가 실행되는 방식은 아닙니다.
- **이미지 처리·PDF 생성:** Python 3.10 이상에서 실행합니다.
- 브라우저 캡처 코어는 실제 사용한 로직을 읽기 좋게 정리했고, 초기화와 저장된 파일의 재개 검사만 보강했습니다. 별도의 독립 Playwright 실행기로 포팅하지 않았습니다.
- 캡처는 화면에 표시된 이미지와 텍스트 레이어를 함께 스크린샷으로 저장합니다. 숨겨진 도서 파일 다운로드, 복호화, 로그인·접근 제한 우회 기능은 없습니다.

## 포함 파일

| 파일 | 역할 |
|---|---|
| `browser/extract_newphilosopher_urls.js` | 홈페이지의 도서명·표지 주소에서 권별 reader URL 추출 |
| `browser/capture_in_codex.js` | 페이지 준비 확인, 화면 캡처, 재시도, 진행 기록 저장 |
| `scripts/prepare_rounded_captures.py` | 원본 캡처를 리사이즈하지 않고 흰 여백으로 2650×3600에 맞춤 |
| `scripts/assemble_pdf.py` | 순서대로 PDF 생성 및 전 페이지 크기·DPI·누락·중복 검사 |
| `scripts/capture_contact_sheet.py` | 캡처를 30쪽씩 모아 육안 확인용 이미지 생성 |
| `data/newphilosopher-volumes.json`, `.csv` | 작업 당시 확인한 1~35권 URL 목록 |
| `data/newphilosopher-reference-spec.json` | 첨부된 vol35 PDF의 측정값 |
| `data/newphilosopher-capture-report.json` | 완성한 1~3권의 규격·페이지 수·검증 결과 |
| `tests/` | 브라우저 모의 검사와 합성 이미지로 PDF 생성 검사 |

## 1. 도서 URL 추출

홈페이지 목록의 `a.book-list-item`에서 도서명과 `img.sui-book-cover`의 주소를 읽습니다.

```text
https://contents.buk.io/@BOOK_ID/static/cover/300/BOOK_ID.jpg
                     ↓
https://newphilosopher.co.kr/@BOOK_ID/cover
```

`extract_newphilosopher_urls.js`는 페이지 DOM을 읽기만 하는 함수입니다. 홈페이지가 로드된 Codex 탭에서 해당 내용을 `tab.playwright.evaluate(...)`에 전달하면 결과를 얻습니다. 예전 목록을 그대로 쓰려면 `data/newphilosopher-volumes.json`을 읽습니다. 이후 사이트 변경은 다시 확인해야 합니다.

## 2. 브라우저 준비

Codex 브라우저 도구의 초기화 규칙과 현재 설명서를 먼저 읽습니다. 아래 변수는 이미 관찰하고 선택한 실제 브라우저 및 탭이어야 합니다.

```javascript
// browser: Codex에서 선택한 Chrome 브라우저
// captureTab: 사용자가 읽을 수 있는 해당 책의 탭
var viewportControl = await browser.capabilities.get('viewport');
await viewportControl.documentation();
await viewportControl.set({ width: 3000, height: 3600 });
```

실제 DOM을 확인한 다음, 옆 패널이 열려 있다면 닫고 헤더가 책 위를 덮지 않도록 합니다. 작업 당시에는 다음 버튼이 패널 닫기 버튼이었습니다.

```javascript
await captureTab.playwright.locator('button.close-button')
  .filter({ visible: true }).click();
```

닫은 직후에는 책이 아직 이전 크기로 표시될 수 있으므로 안정된 크기를 다시 확인합니다. 캡처 인덱스는 화면의 페이지 입력란을 사용합니다. `/cover`는 1쪽이며, 주소의 `/1`은 화면상 2쪽이므로 URL 숫자로 페이지 번호를 추정하지 않습니다.

큰 가상 화면을 사용하므로 실제 모니터에서는 책의 일부만 보일 수 있습니다. 종료하거나 중단할 때는 `await viewportControl.reset()`으로 복원합니다. 절전·잠금 상태에서도 계속 작동한다고 가정하지 않습니다.

## 3. 캡처 코어 실행

`browser/capture_in_codex.js`의 함수 선언을 Codex `cua_repl`에서 실행합니다. 이후 `createCaptureEngine(...)`으로 엔진을 만듭니다. 아래는 **실제 작업했던 1권의 설정 예시**입니다. 다른 책은 화면에서 페이지 수와 안정된 캡처 크기를 확인해 값을 바꿉니다.

```javascript
var capEngine = await createCaptureEngine({
  tab: captureTab,
  directory: 'C:/YOUR_WORK/captures/vol01', // 본인 작업 폴더의 절대 경로
  resume: false,
  manifest: {
    source_url: 'https://newphilosopher.co.kr/@ke5429/cover',
    title: '뉴필로소퍼 vol.1 너무 많은 접속의 시대',
    volume: 1,
    expected_pages: 168,
    capture_width: 2644,
    capture_height: 3599,
    output_width: 2650,
    output_height: 3600,
    dpi: 300,
    pages: []
  }
});

nodeRepl.write(await capEngine.state());
nodeRepl.write(await capEngine.batch(3)); // 먼저 표지와 본문 샘플을 확인
```

샘플이 정상인지 확인한 다음 작은 묶음으로 이어갑니다.

```javascript
nodeRepl.write(await capEngine.batch(20));
```

`batch(20)`은 최대 20쪽을 처리하되 약 38초 이후에는 현재 페이지 저장을 마치고 반환합니다. 따라서 보통 4~5쪽씩 진행됐습니다. 각 호출의 `saved`와 `total`을 확인합니다. `saved === total`이면 캡처가 완료된 것입니다.

한 페이지마다 다음을 확인합니다.

1. 화면 페이지 번호가 예상 번호와 일치하고 총 페이지 수가 일정함
2. 활성 이미지가 로드됐고 이전 페이지와 소스가 달라짐
3. 이미지 경계가 연속 관찰에서 안정적이며 화면 안에 완전히 들어옴
4. DPR이 1이고 패널·헤더가 책을 가리지 않음
5. 텍스트 iframe의 폰트가 준비됨
6. 캡처된 JPEG의 실제 픽셀 크기가 지정된 크기와 일치함
7. 스크린샷 전후 페이지 번호·소스·경계가 그대로임

화면 캡처가 시간 초과되면 같은 페이지에 있는지 확인하고 최대 세 번 재시도합니다. 실패했을 때 다음 페이지 버튼을 무조건 다시 누르지 않습니다.

### 저장 구조와 재개

```text
captures/vol01/
  raw/001.jpg
  raw/002.jpg
  ...
  raw-manifest.json
```

매 페이지 저장 직후 체크섬, 페이지 번호, 크기와 시각을 기록합니다. 저장된 작업을 다시 열 때는 동일한 설정에 `resume: true`를 지정합니다. 엔진은 파일 체크섬·크기·연속된 페이지 번호를 검사합니다. 브라우저는 마지막 저장 페이지 또는 그 다음 페이지를 표시해야 하며, 다르면 자동으로 추측하지 않고 중단합니다. UI로 올바른 페이지에 이동한 후 재개합니다.

## 4. Python 환경 준비

패키지 폴더를 PowerShell에서 열고 실행합니다.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt`는 기존 1~3권 생성 때 실제 사용한 버전입니다.

## 5. 캡처 화면 검사

```powershell
.\.venv\Scripts\python.exe scripts/capture_contact_sheet.py C:/YOUR_WORK/captures/vol01 --start 1 --end 168
```

`qa-captures` 폴더에 30쪽씩 모은 이미지가 생깁니다. 모든 페이지가 순서대로 있는지, 빈 화면·로딩 중 화면·팝업·잘림이 없는지 확인합니다. 표지와 본문 이미지도 원래 크기로 열어 확인합니다.

## 6. 2650×3600픽셀 맞춤

```powershell
.\.venv\Scripts\python.exe scripts/prepare_rounded_captures.py C:/YOUR_WORK/captures/vol01 --require-complete
```

- 기존 캡처: 2644×3599픽셀
- 출력 이미지: 2650×3600픽셀
- 처리: 확대·축소 없이 좌우 3픽셀, 하단 1픽셀 흰 여백 추가
- 저장: JPEG 품질 97, 색상 서브샘플링 없음, 300dpi 태그
- 새 JPEG로 저장하므로 무손실 처리는 아닙니다. 원본 `raw` 이미지는 유지합니다.

다른 책의 캡처 크기가 목표보다 크거나 필요한 여백이 12픽셀을 넘으면 중단됩니다. 자동으로 늘이거나 잘라 맞추지 않습니다. 책마다 브라우저의 안정된 크기를 먼저 확인해야 합니다.

## 7. PDF 생성·검증

```powershell
.\.venv\Scripts\python.exe scripts/assemble_pdf.py --manifest C:/YOUR_WORK/captures/vol01/manifest.json --output output/newphilosopher_vol01/newphilosopher_vol01.pdf --qa-dir C:/YOUR_WORK/captures/vol01/qa-pdf --dpi 300
```

권별 `--manifest`, `--output`, `--qa-dir`를 바꾸어 실행합니다. 파일명은 `newphilosopher_vol01.pdf`처럼 두 자리 권수를 사용합니다.

검사 항목은 페이지 누락·번호 중복, 동일 이미지 중복, 전 페이지 이미지 크기, MediaBox/CropBox 일치, 표지와 본문 크기 통일, 각 축의 실제 300dpi입니다. 같은 이름의 PDF가 이미 있으면 덮어쓰지 않고 중단합니다.

원래 같은 그림인 앞뒤 안쪽 표지도 중복으로 검출될 수 있습니다. 실제 페이지를 육안으로 확인한 경우에만 다음처럼 예외를 지정합니다.

```powershell
# 2권에서 직접 확인했던 동일 안쪽 표지: 화면 페이지 2와 171
.\.venv\Scripts\python.exe scripts/assemble_pdf.py --manifest C:/YOUR_WORK/captures/vol02/manifest.json --output output/newphilosopher_vol02/newphilosopher_vol02.pdf --qa-dir C:/YOUR_WORK/captures/vol02/qa-pdf --dpi 300 --allow-duplicate-pages 2,171
```

생성 후 `qa-pdf/verification.json`, PDF에서 렌더링한 축소 모음과 대표 페이지를 확인합니다. 자동 검사만으로 화면 내용의 정확성을 판단할 수 없으므로 육안 확인이 필요합니다.

## 실제 확인한 출력 규격

| 항목 | 값 |
|---|---|
| 페이지 이미지 | 2650×3600픽셀 |
| PDF DPI | 가로·세로 300 |
| PDF 페이지 | 636×864pt = 224.3667×304.8mm |
| 기존 첨부본보다 커진 물리 크기 | 가로 0.508mm, 세로 약 0.0847mm |
| 1권 | 168쪽 |
| 2권 | 172쪽 |
| 3권 | 192쪽 |
| 텍스트 검색 | 추가 OCR 없음, 이미지 PDF |

원본의 종횡비를 유지하지만 소수 픽셀 경계는 안쪽 정수 경계로 자릅니다. 도서에 인쇄된 디자인 여백은 제거하지 않습니다. 화면에 없는 원본 이미지의 세부 묘사를 새로 복원하는 처리는 아닙니다.

## 코드 검사

```powershell
node --check browser/capture_in_codex.js
node tests/test_capture_engine.cjs
.\.venv\Scripts\python.exe tests/smoke_test.py --work-dir work/smoke-test
```

검사는 합성 이미지와 모의 브라우저를 사용합니다. 실제 웹사이트에서 신규 도서를 캡처하지 않습니다. 원래 1~3권은 실제 사이트에서 실행한 결과이며, 패키지화하면서 추가한 초기화·재개 처리는 별도로 모의 검사합니다.
