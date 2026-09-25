"""Recompress full-page RGB JPEG capture PDFs without resizing or overwriting."""
import argparse
import concurrent.futures
import hashlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import time

from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream, NameObject
from assemble_bookio_pdf import render_qa


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def multiply(left, right):
    a,b,c,d,e,f = left
    A,B,C,D,E,F = right
    return (a*A+c*B,b*A+d*B,a*C+c*D,b*C+d*D,a*E+c*F+e,b*E+d*F+f)


def inspect_page(page, min_dpi):
    media = tuple(float(v) for v in page.mediabox)
    crop = tuple(float(v) for v in page.cropbox)
    require(media == crop and media[:2] == (0,0), 'Requires equal zero-origin MediaBox/CropBox')
    require(int(page.get('/Rotate',0)) % 360 == 0 and float(page.get('/UserUnit',1)) == 1,
            'Rotated/scaled PDF pages are unsupported; use original capture images')
    objects = page.get('/Resources',{}).get('/XObject')
    require(objects is not None,'Requires a page image resource')
    objects = objects.get_object()
    require(len(objects) == 1, 'Requires exactly one full-page image per page')
    ref = next(iter(objects.values()))
    image = ref.get_object()
    require(image.get('/Subtype') == '/Image' and image.get('/ColorSpace') == '/DeviceRGB',
            'Requires a DeviceRGB image capture')
    require(image.get('/BitsPerComponent') == 8 and not image.get('/SMask') and not image.get('/Mask'),
            'Masked or non-8-bit images are unsupported')
    require(not image.get('/Decode'), 'Custom image decode arrays are unsupported')
    filters = image.get('/Filter',[])
    filters = [filters] if isinstance(filters,str) else list(filters)
    require(filters in (['/DCTDecode'],['/ASCII85Decode','/DCTDecode']),
            'Requires JPEG capture images; this is not a general PDF optimizer')
    matrix, stack, placements = (1,0,0,1,0,0), [], []
    content = ContentStream(page.get_contents(),page.pdf)
    allowed = {b'q',b'Q',b'cm',b'Do',b'BT',b'ET',b'Tf',b'TL'}
    for operands,operator in content.operations:
        require(operator in allowed, f'Unsupported painting operator {operator!r}')
        if operator == b'q':
            stack.append(matrix)
        elif operator == b'Q':
            require(bool(stack),'Unbalanced graphics state')
            matrix = stack.pop()
        elif operator == b'cm':
            matrix = multiply(matrix,tuple(float(v) for v in operands))
        elif operator == b'Do':
            require(operands[0] in objects,'Missing image resource')
            placements.append(matrix)
    require(len(placements)==1 and not stack,'Requires one image placement and balanced graphics state')
    expected = (media[2],0,0,media[3],0,0)
    require(all(abs(a-b)<1e-4 for a,b in zip(placements[0],expected)),
            'Image does not exactly fill the page; source geometry must be preserved')
    width,height = int(image['/Width']),int(image['/Height'])
    dpi = (width*72/media[2],height*72/media[3])
    require(min(dpi)>=min_dpi-1e-3,f'Source dpi {dpi} is below requested minimum {min_dpi}')
    return image, {'pixels':[width,height],'media_box':list(media),'dpi':list(dpi)}


def publish_new(temporary, output):
    """Exclusive creation works even if another process creates the output meanwhile."""
    with output.open('xb') as target:
        try:
            with temporary.open('rb') as source:
                shutil.copyfileobj(source,target,4*1024*1024)
        except BaseException:
            target.close()
            output.unlink()  # Only the incomplete file created by this call.
            raise


def compress_one(source, output, qa_dir, quality=85, min_dpi=300):
    source,output,qa_dir = Path(source).resolve(),Path(output).resolve(),Path(qa_dir).resolve()
    require(source!=output,'Input and output must differ')
    require(not output.exists(),f'Output already exists: {output}')
    require(not qa_dir.exists(),f'QA directory already exists: {qa_dir}')
    require(1<=quality<=95,'JPEG quality must be 1..95')
    require(math.isfinite(min_dpi) and min_dpi>0,'Minimum dpi must be positive')
    started = time.perf_counter()
    before = digest(source)
    original_bytes = source.stat().st_size
    output.parent.mkdir(parents=True,exist_ok=True)
    writer = PdfWriter()
    expected = []
    with source.open('rb') as handle:
        reader = PdfReader(handle)
        require(not reader.is_encrypted,'Encrypted PDFs are unsupported; no decryption is attempted')
        require(len(reader.pages)>0,'Empty PDF')
        # Validate before creating outputs or modifying the cloned document.
        for page in reader.pages:
            _, info = inspect_page(page,min_dpi)
            expected.append(info)
        require(all(i['media_box']==expected[0]['media_box'] for i in expected),
                'Capture PDF page dimensions must be uniform')
        writer.clone_document_from_reader(reader)
        seen, hashes = {}, []
        for page,info in zip(writer.pages,expected):
            image,_ = inspect_page(page,min_dpi)
            key = id(image)
            if key not in seen:
                with Image.open(io.BytesIO(image.get_data())) as im:
                    require(list(im.size)==info['pixels'],'JPEG/PDF dimension mismatch')
                    data = io.BytesIO()
                    im.convert('RGB').save(data,'JPEG',quality=quality,subsampling=2,optimize=True)
                image._data = data.getvalue()
                image.decoded_self = None
                image[NameObject('/Filter')] = NameObject('/DCTDecode')
                image.pop('/DecodeParms',None)
                seen[key] = hashlib.sha256(image._data).hexdigest()
            hashes.append(seen[key])
        writer.add_metadata({'/Subject':f'JPEG Q{quality}; optimized; 4:2:0; original pixels and page geometry retained'})
        fd,name = tempfile.mkstemp(prefix=output.stem+'-',suffix='.partial',dir=output.parent)
        os.close(fd)
        temporary = Path(name)
        try:
            writer.write(temporary)
            with temporary.open('rb') as f:
                check = PdfReader(f)
                require(len(check.pages)==len(expected),'Page count changed')
                for index,(page,info) in enumerate(zip(check.pages,expected)):
                    image,actual = inspect_page(page,min_dpi)
                    require(actual==info,f'Page {index+1}: geometry changed')
                    require(hashlib.sha256(image._data).hexdigest()==hashes[index],
                            f'Page {index+1}: encoded image or ordering changed')
            require(digest(source)==before,'Original PDF changed during processing')
            render_qa(temporary,qa_dir,len(expected))
            output_hash = digest(temporary)
            publish_new(temporary,output)
        finally:
            temporary.unlink(missing_ok=True)
    report = {'input':str(source),'output':str(output),'pages':len(expected),
              'original_bytes':original_bytes,'compressed_bytes':output.stat().st_size,
              'reduction_percent':round(100*(1-output.stat().st_size/original_bytes),2),
              'jpeg_quality':quality,'subsampling':'4:2:0','optimize':True,'resized':False,
              'min_dpi':min(min(i['dpi']) for i in expected),
              'source_sha256':before,'output_sha256':output_hash,'original_unchanged':True,
              'verified':True,'visual_review_required':True,'seconds':round(time.perf_counter()-started,2),
              'page_geometry':expected,'encoded_page_sha256':hashes}
    with (qa_dir/'compression.json').open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
    return {k:v for k,v in report.items() if k not in ('page_geometry','encoded_page_sha256')}


def plan_inputs(inputs, output_dir=None, suffix='_sm', qa_root=None):
    require(bool(suffix) and not any(c in suffix for c in '/\\:'),'Suffix must be a nonempty filename suffix')
    paths = sorted(set(Path(p).resolve() for p in inputs))
    paths = [p for p in paths if not p.stem.endswith(suffix)]
    require(bool(paths),'No uncompressed input PDFs matched')
    jobs, destinations, qa_destinations = [], set(), set()
    for source in paths:
        require(source.is_file() and source.suffix.lower()=='.pdf',f'Invalid PDF: {source}')
        output = (Path(output_dir).resolve() if output_dir else source.parent)/(source.stem+suffix+'.pdf')
        qa = (Path(qa_root).resolve() if qa_root else output.parent/'qa-compression')/output.stem
        require(output not in destinations,'Two inputs would produce the same output filename')
        require(qa not in qa_destinations,'Two inputs would produce the same QA directory')
        require(not output.exists(),f'Output already exists: {output}')
        require(not qa.exists(),f'QA directory already exists: {qa}')
        destinations.add(output)
        qa_destinations.add(qa)
        jobs.append((source,output,qa))
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--input',nargs='+',type=Path)
    group.add_argument('--input-dir',type=Path)
    parser.add_argument('--pattern',default='*.pdf')
    parser.add_argument('--output-dir',type=Path)
    parser.add_argument('--qa-root',type=Path)
    parser.add_argument('--suffix',default='_sm')
    parser.add_argument('--quality',type=int,default=85)
    parser.add_argument('--min-dpi',type=float,default=300)
    parser.add_argument('--jobs',type=int,default=2)
    args = parser.parse_args()
    require(1<=args.jobs<=4,'Use 1..4 worker processes')
    inputs = args.input if args.input is not None else list(args.input_dir.glob(args.pattern))
    jobs = plan_inputs(inputs,args.output_dir,args.suffix,args.qa_root)
    errors = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.jobs) as pool:
        pending = {pool.submit(compress_one,*j,args.quality,args.min_dpi):j[0] for j in jobs}
        for future in concurrent.futures.as_completed(pending):
            try:
                print(json.dumps(future.result(),ensure_ascii=False),flush=True)
            except Exception as exc:
                errors.append({'input':str(pending[future]),'error':str(exc)})
                print(json.dumps(errors[-1],ensure_ascii=False),flush=True)
    if errors:
        raise SystemExit(1)


if __name__=='__main__':
    main()
