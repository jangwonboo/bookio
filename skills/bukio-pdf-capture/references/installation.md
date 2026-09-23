# Install in another session

The `.skill` file is a ZIP archive with a single top-level `bukio-pdf-capture/` directory. A `.zip` copy with identical contents is provided for ordinary archive tools. Use either one, not both.

Extract that directory into the target environment's Codex skills directory, normally `~/.codex/skills/` or the `skills/` directory under `CODEX_HOME`. The result must be `<skills-directory>/bukio-pdf-capture/SKILL.md`, not an extra nested copy. If the skill already exists, compare/back up that installation before replacing only this skill's files.

Start a new Codex session so it discovers the updated skill. Example requests:

```text
$bukio-pdf-capture 이 로그인된 뉴필로소퍼 전자책을 전권 PDF로 저장해줘.
$bukio-pdf-capture 이 폴더의 캡처 PDF를 300dpi JPEG Q85로 압축하고 원본은 보존해줘. 압축본에는 _sm을 붙여줘.
```

For local Python helpers, create a virtual environment in the working directory and install the included `requirements.txt` using that environment's Python. Python 3.10 or newer is required. Compression needs no login or browser tools. Browser capture needs a supported browser tool and the user's accessible book session in that browser; credentials are never packaged.

The archive has no book content, generated PDF, absolute task path, installed dependencies or browser state. The repository's build script creates the archive from an explicit list of skill files and writes a SHA-256 manifest for transfer verification.
