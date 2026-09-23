"""Build a reproducible, allowlisted skill archive without task content."""
import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/'skills/bukio-pdf-capture'
FILES = (
    'SKILL.md','requirements.txt','agents/openai.yaml',
    'references/capture.md','references/compression.md','references/installation.md',
    'scripts/assemble_pdf.py','scripts/compress_pdf.py',
)


def build(destination, version):
    if not version or any(c not in '0123456789.-abcdefghijklmnopqrstuvwxyz' for c in version):
        raise ValueError('Use a simple version identifier')
    payload = io.BytesIO()
    with zipfile.ZipFile(payload,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in FILES:
            source = SKILL/name
            if not source.is_file() or source.is_symlink():
                raise ValueError(f'Missing or symbolic-link package source: {source}')
            info = zipfile.ZipInfo(f'bukio-pdf-capture/{name}',date_time=(2026,9,23,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info,source.read_bytes())
    blob = payload.getvalue()
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == {f'bukio-pdf-capture/{name}' for name in FILES}
    destination.mkdir(parents=True,exist_ok=True)
    names = [f'bukio-pdf-capture-{version}{ext}' for ext in ('.skill','.zip')]
    checksum = hashlib.sha256(blob).hexdigest()
    outputs = {name:blob for name in names}
    outputs['SHA256SUMS.txt'] = ''.join(f'{checksum}  {name}\n' for name in names).encode('ascii')
    for name,data in outputs.items():
        path=destination/name
        if path.exists() and path.read_bytes()!=data:
            raise FileExistsError(f'Choose a new version/destination; refusing to replace {path}')
    for name,data in outputs.items():
        path=destination/name
        if not path.exists():
            with path.open('xb') as f:
                f.write(data)
    print(f'{len(FILES)} files; {len(blob):,} bytes; SHA-256 {checksum}')
    for name in names:
        print(destination/name)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=ROOT/'dist')
    parser.add_argument('--version',default='1.1.0')
    args=parser.parse_args()
    build(args.output_dir.resolve(),args.version)
