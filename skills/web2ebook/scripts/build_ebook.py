"""Build plain text, HTML and reflowable EPUB 3 from reviewed Markdown."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from html import escape
import json
from pathlib import Path
import re
import uuid
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

import markdown
from PIL import Image


XHTML = "http://www.w3.org/1999/xhtml"
EPUBOPS = "http://www.idpf.org/2007/ops"
OPF = "http://www.idpf.org/2007/opf"
DC = "http://purl.org/dc/elements/1.1/"
ET.register_namespace("", XHTML)
ET.register_namespace("epub", EPUBOPS)

CSS = """
body { font-family: Georgia, 'Times New Roman', serif; color: #242322; line-height: 1.5; }
main { margin: 0; padding: 0; }
h1, h2, h3, h4, h5, h6 { font-family: Georgia, 'Times New Roman', serif; font-weight: bold; line-height: 1.25; }
h1 { font-size: 1.65em; margin: 1.5em 0 .7em; }
h2 { font-size: 1.28em; margin: 1.5em 0 .6em; }
h3 { font-size: 1.12em; margin: 1.4em 0 .5em; }
p { margin: 0 0 .9em; }
ul, ol { padding-left: 1.6em; }
li { margin-bottom: .3em; }
blockquote { margin: 1.2em 1.4em; padding-left: .9em; border-left: .15em solid #999; }
img { max-width: 100%; height: auto; }
figure { margin: 1.4em auto; text-align: center; }
figure img { display: block; margin: auto; }
table { border-collapse: collapse; max-width: 100%; }
th, td { border: 1px solid #888; padding: .3em .5em; }
"""


def xml_bytes(root: ET.Element) -> bytes:
    return b'<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n' + ET.tostring(root, encoding="utf-8")


def node_text(element: ET.Element) -> str:
    return " ".join("".join(element.itertext()).split())


def render_markdown(source: str) -> ET.Element:
    parser = markdown.Markdown(extensions=["extra", "toc", "sane_lists"], output_format="xhtml")
    fragment = parser.convert(source)
    try:
        main = ET.fromstring(f'<main xmlns="{XHTML}">{fragment}</main>')
    except ET.ParseError as error:
        raise ValueError(f"Markdown contains XHTML-incompatible raw HTML: {error}") from error
    forbidden = {"script", "iframe", "object", "embed", "form", "style", "link", "base"}
    for element in main.iter():
        local = element.tag.rsplit("}", 1)[-1].lower()
        if local in forbidden:
            raise ValueError(f"Remove unsupported active HTML: <{local}>")
        if any(attr.lower().startswith("on") for attr in element.attrib):
            raise ValueError("Remove event-handler attributes from Markdown HTML")
    return main


def resolve_image(path: str, markdown_file: Path, asset_root: Path) -> Path:
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", path) or path.startswith("//"):
        raise ValueError(f"Remote image is not packaged: {path}")
    if "?" in path or "#" in path:
        raise ValueError(f"Use a plain local image path: {path}")
    source = (markdown_file.parent / path).resolve()
    root = asset_root.resolve()
    if not source.is_relative_to(root) or not source.is_file():
        raise ValueError(f"Image must exist within the asset root: {path}")
    if source.suffix.lower() not in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
        raise ValueError(f"Unsupported image format: {source.suffix}")
    return source


def prepare_images(main: ET.Element, markdown_file: Path, asset_root: Path,
                   cover: Path | None) -> tuple[dict[Path, tuple[str, bytes, str]], str | None, dict[str, str]]:
    sources = []
    for image in main.iter(f"{{{XHTML}}}img"):
        uri = image.get("src")
        if not uri:
            raise ValueError("Image without src")
        sources.append((image, resolve_image(uri, markdown_file, asset_root)))
    cover_source = None
    if cover is not None:
        cover_source = cover.resolve()
        if not cover_source.is_relative_to(asset_root.resolve()) or not cover_source.is_file():
            raise ValueError("Cover must exist within the asset root")
        if cover_source.suffix.lower() not in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
            raise ValueError("Unsupported cover format")
    unique = list(dict.fromkeys([s for _, s in sources] + ([cover_source] if cover_source else [])))
    assets: dict[Path, tuple[str, bytes, str]] = {}
    for index, source in enumerate(unique, 1):
        with Image.open(source) as image:
            image.verify()
        if source.suffix.lower() == ".webp":
            from io import BytesIO
            buffer = BytesIO()
            with Image.open(source) as image:
                image.save(buffer, format="PNG")
            blob, suffix, media = buffer.getvalue(), ".png", "image/png"
        else:
            blob = source.read_bytes()
            suffix = source.suffix.lower()
            media = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif"}[suffix]
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "-", source.stem).strip("-") or "image"
        name = f"images/{index:03}-{safe}{suffix}"
        assets[source] = (name, blob, media)
    rewrites = {}
    for image, source in sources:
        rewrites[image.get("src")] = assets[source][0]
        image.set("src", assets[source][0])
        image.set("alt", image.get("alt") or "Illustration")
    return assets, assets[cover_source][0] if cover_source else None, rewrites


def make_content(main: ET.Element, title: str, language: str) -> ET.Element:
    html = ET.Element(f"{{{XHTML}}}html", {"lang": language, "{http://www.w3.org/XML/1998/namespace}lang": language})
    head = ET.SubElement(html, f"{{{XHTML}}}head")
    ET.SubElement(head, f"{{{XHTML}}}title").text = title
    ET.SubElement(head, f"{{{XHTML}}}link", {"rel": "stylesheet", "type": "text/css", "href": "style.css"})
    body = ET.SubElement(html, f"{{{XHTML}}}body")
    body.append(main)
    return html


def heading_outline(main: ET.Element) -> list[tuple[int, str, str]]:
    outline = []
    used = set()
    for element in main.iter():
        local = element.tag.rsplit("}", 1)[-1]
        if not re.fullmatch(r"h[1-6]", local):
            continue
        label = node_text(element)
        ident = element.get("id") or "section"
        base = ident
        number = 2
        while ident in used:
            ident = f"{base}-{number}"
            number += 1
        element.set("id", ident)
        used.add(ident)
        outline.append((int(local[1]), ident, label or ident))
    if not outline:
        main.set("id", "start")
        outline = [(1, "start", "Start")]
    return outline


def make_navigation(outline: list[tuple[int, str, str]], language: str) -> ET.Element:
    html = ET.Element(f"{{{XHTML}}}html", {"lang": language, "{http://www.w3.org/XML/1998/namespace}lang": language})
    head = ET.SubElement(html, f"{{{XHTML}}}head")
    ET.SubElement(head, f"{{{XHTML}}}title").text = "Contents"
    ET.SubElement(head, f"{{{XHTML}}}link", {"rel": "stylesheet", "type": "text/css", "href": "style.css"})
    body = ET.SubElement(html, f"{{{XHTML}}}body")
    nav = ET.SubElement(body, f"{{{XHTML}}}nav", {f"{{{EPUBOPS}}}type": "toc", "id": "toc"})
    ET.SubElement(nav, f"{{{XHTML}}}h1").text = "Contents"
    root_list = ET.SubElement(nav, f"{{{XHTML}}}ol")
    stack: list[tuple[int, ET.Element | None]] = [(0, None)]
    child_lists: dict[ET.Element, ET.Element] = {}
    for level, ident, label in outline:
        while len(stack) > 1 and stack[-1][0] >= level:
            stack.pop()
        parent_li = stack[-1][1]
        if parent_li is None:
            current_list = root_list
        else:
            current_list = child_lists.get(parent_li)
            if current_list is None:
                current_list = ET.SubElement(parent_li, f"{{{XHTML}}}ol")
                child_lists[parent_li] = current_list
        item = ET.SubElement(current_list, f"{{{XHTML}}}li")
        ET.SubElement(item, f"{{{XHTML}}}a", {"href": f"text.xhtml#{ident}"}).text = label
        stack.append((level, item))
    return html


def make_package(title: str, authors: list[str], language: str, identifier: str,
                 assets: dict[Path, tuple[str, bytes, str]], cover_name: str | None) -> ET.Element:
    ET.register_namespace("", OPF)
    ET.register_namespace("dc", DC)
    package = ET.Element(f"{{{OPF}}}package", {"version": "3.0", "unique-identifier": "pub-id",
                                              "{http://www.w3.org/XML/1998/namespace}lang": language})
    metadata = ET.SubElement(package, f"{{{OPF}}}metadata")
    ET.SubElement(metadata, f"{{{DC}}}identifier", {"id": "pub-id"}).text = identifier
    ET.SubElement(metadata, f"{{{DC}}}title").text = title
    for author in authors:
        ET.SubElement(metadata, f"{{{DC}}}creator").text = author
    ET.SubElement(metadata, f"{{{DC}}}language").text = language
    ET.SubElement(metadata, f"{{{OPF}}}meta", {"property": "dcterms:modified"}).text = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = ET.SubElement(package, f"{{{OPF}}}manifest")
    for ident, href, media, properties in [("nav", "nav.xhtml", "application/xhtml+xml", "nav"),
                                            ("text", "text.xhtml", "application/xhtml+xml", None),
                                            ("css", "style.css", "text/css", None)]:
        item = {"id": ident, "href": href, "media-type": media}
        if properties:
            item["properties"] = properties
        ET.SubElement(manifest, f"{{{OPF}}}item", item)
    for index, (_, (href, _, media)) in enumerate(assets.items(), 1):
        item = {"id": f"image-{index}", "href": href, "media-type": media}
        if href == cover_name:
            item["properties"] = "cover-image"
        ET.SubElement(manifest, f"{{{OPF}}}item", item)
    spine = ET.SubElement(package, f"{{{OPF}}}spine")
    ET.SubElement(spine, f"{{{OPF}}}itemref", {"idref": "text"})
    return package


def plain_text(main: ET.Element) -> str:
    parent = {child: root for root in main.iter() for child in root}
    lines = []

    def inside_list_item(element: ET.Element) -> bool:
        ancestor = parent.get(element)
        while ancestor is not None:
            if ancestor.tag == f"{{{XHTML}}}li":
                return True
            ancestor = parent.get(ancestor)
        return False

    def own_list_text(element: ET.Element) -> str:
        parts = [element.text or ""]
        for child in element:
            if child.tag not in {f"{{{XHTML}}}ol", f"{{{XHTML}}}ul"}:
                parts.extend(child.itertext())
            parts.append(child.tail or "")
        return " ".join("".join(parts).split())

    for element in main.iter():
        local = element.tag.rsplit("}", 1)[-1]
        if local not in {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "img"}:
            continue
        if local == "p" and inside_list_item(element):
            continue
        if local == "img":
            line = f"[Image: {element.get('alt', 'Illustration')}]"
        elif local == "li":
            line = own_list_text(element)
        else:
            line = node_text(element)
        if line:
            lines.append(line)
    return "\n\n".join(lines) + "\n"


def rewrite_markdown_images(raw: str, rewrites: dict[str, str]) -> str:
    for old, new in rewrites.items():
        if old == new:
            continue
        # The renderer has already resolved each src. Keep the distributed
        # Markdown's local links aligned with the bundled image filenames.
        raw = raw.replace(f"]({old})", f"]({new})")
        raw = raw.replace(f"]({old} ", f"]({new} ")
        raw = raw.replace(f'src="{old}"', f'src="{new}"')
        raw = raw.replace(f"src='{old}'", f"src='{new}'")
    return raw


def make_container() -> bytes:
    uri = "urn:oasis:names:tc:opendocument:xmlns:container"
    ET.register_namespace("", uri)
    root = ET.Element(f"{{{uri}}}container", {"version": "1.0"})
    files = ET.SubElement(root, f"{{{uri}}}rootfiles")
    ET.SubElement(files, f"{{{uri}}}rootfile", {"full-path": "EPUB/content.opf", "media-type": "application/oebps-package+xml"})
    return b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding="utf-8")


def make_epub(path: Path, entries: dict[str, bytes]) -> None:
    with ZipFile(path, "x") as archive:
        mime = ZipInfo("mimetype")
        mime.compress_type = ZIP_STORED
        mime.extra = b""
        archive.writestr(mime, b"application/epub+zip")
        for name, data in entries.items():
            archive.writestr(name, data, compress_type=ZIP_DEFLATED, compresslevel=6)
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        assert archive.namelist() == ["mimetype", *entries]
        assert archive.infolist()[0].compress_type == ZIP_STORED
        assert archive.infolist()[0].extra == b""
        for name in ("META-INF/container.xml", "EPUB/content.opf", "EPUB/nav.xhtml", "EPUB/text.xhtml"):
            ET.fromstring(archive.read(name))


def build(markdown_file: Path, output: Path, title: str, authors: list[str], language: str,
          basename: str, asset_root: Path, cover: Path | None) -> dict:
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    if not markdown_file.is_file() or not asset_root.is_dir():
        raise FileNotFoundError("Markdown or asset root does not exist")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", basename):
        raise ValueError("Basename must contain letters, digits, hyphen or underscore")
    raw = markdown_file.read_text(encoding="utf-8")
    main = render_markdown(raw)
    assets, cover_name, rewrites = prepare_images(main, markdown_file, asset_root, cover)
    outline = heading_outline(main)
    content = make_content(main, title, language)
    navigation = make_navigation(outline, language)
    identifier = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, "web2ebook:" + hashlib.sha256(raw.encode()).hexdigest()))
    # ElementTree's default namespace registration is process-global. Serialize
    # the XHTML documents before the OPF package changes it to the OPF namespace.
    ET.register_namespace("", XHTML)
    content_bytes = xml_bytes(content)
    nav_bytes = xml_bytes(navigation)
    package = make_package(title, authors, language, identifier, assets, cover_name)
    opf_bytes = b'<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(package, encoding="utf-8")
    container_bytes = make_container()
    for document in (content_bytes, nav_bytes, opf_bytes, container_bytes):
        ET.fromstring(document)
    text = plain_text(main)
    output.mkdir(parents=True)
    (output / "images").mkdir()
    (output / f"{basename}.md").write_text(rewrite_markdown_images(raw, rewrites), encoding="utf-8")
    (output / f"{basename}.txt").write_text(text, encoding="utf-8")
    (output / "style.css").write_text(CSS, encoding="utf-8")
    (output / f"{basename}.html").write_bytes(content_bytes)
    for name, blob, _ in assets.values():
        (output / name).write_bytes(blob)
    entries = {"META-INF/container.xml": container_bytes,
               "EPUB/content.opf": opf_bytes,
               "EPUB/nav.xhtml": nav_bytes,
               "EPUB/text.xhtml": content_bytes,
               "EPUB/style.css": CSS.encode("utf-8")}
    for name, blob, _ in assets.values():
        entries[f"EPUB/{name}"] = blob
    epub = output / f"{basename}.epub"
    make_epub(epub, entries)
    report = {"title": title, "authors": authors, "language": language,
              "source_markdown_sha256": hashlib.sha256(markdown_file.read_bytes()).hexdigest(),
              "headings": [{"level": level, "id": ident, "text": label} for level, ident, label in outline],
              "images": [name for name, _, _ in assets.values()],
              "epub_bytes": epub.stat().st_size,
              "epub_sha256": hashlib.sha256(epub.read_bytes()).hexdigest()}
    (output / "build.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--markdown", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--author", action="append", default=[])
    parser.add_argument("--language", default="en")
    parser.add_argument("--basename", default="ebook")
    parser.add_argument("--asset-root", type=Path, help="Allowed local image root; default is the Markdown directory")
    parser.add_argument("--cover", type=Path, help="Local cover image under the asset root")
    args = parser.parse_args()
    report = build(args.markdown, args.output_dir, args.title, args.author, args.language,
                   args.basename, args.asset_root or args.markdown.parent, args.cover)
    print(json.dumps({k: report[k] for k in ("title", "epub_bytes", "epub_sha256")}))


if __name__ == "__main__":
    main()
