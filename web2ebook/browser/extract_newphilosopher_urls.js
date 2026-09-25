/* https://newphilosopher.co.kr/ 목록이 표시된 브라우저에서 실행.
 * 읽기 전용: 화면의 도서명/표지 주소를 읽어 결과 객체를 반환합니다.
 * 네트워크 요청, 페이지 이동, 다운로드, 계정 변경은 하지 않습니다.
 * Codex: tab.playwright.evaluate(이 파일의 코드 문자열)로 실행할 수 있습니다.
 */
(() => {
  const source = new URL(document.URL);
  if (source.origin !== 'https://newphilosopher.co.kr' || source.pathname !== '/') throw new Error('뉴필로소퍼 메인 목록에서 실행하세요.');
  const cards = Array.from(document.querySelectorAll('a.book-list-item'));
  if (!cards.length) throw new Error('도서 목록이 로드되지 않았습니다.');
  const books = new Map(), skipped = [], errors = [];
  let duplicates = 0;
  for (const card of cards) {
    const title = (card.querySelector('sui-book-title')?.textContent || '').replace(/\s+/g, ' ').trim();
    if (!/^뉴필로소퍼\s/i.test(title)) { skipped.push({title, reason:'different_publication'}); continue; }
    const volumeMatch = title.match(/^뉴필로소퍼\s+vol\.?\s*(\d+)\b/i);
    const coverSrc = card.querySelector('img.sui-book-cover')?.getAttribute('src');
    if (!volumeMatch || !coverSrc) { errors.push({title,reason:'missing_volume_or_cover'}); continue; }
    const cover = new URL(coverSrc, source.origin);
    const idMatch = cover.pathname.match(/^\/@([a-z0-9]+)\/static\/cover\/\d+\/([a-z0-9]+)\.(?:jpg|jpeg|png|webp)$/i);
    if (cover.origin !== 'https://contents.buk.io' || !idMatch || idMatch[1] !== idMatch[2]) { errors.push({title,reason:'unrecognized_cover_url'}); continue; }
    const volume = Number(volumeMatch[1]), bookId = idMatch[1];
    if (!Number.isSafeInteger(volume) || volume < 1) { errors.push({title,reason:'invalid_volume'}); continue; }
    if (books.has(volume)) {
      if (books.get(volume).book_id !== bookId) errors.push({title,reason:'conflicting_volume'});
      else duplicates++;
      continue;
    }
    const outputFilename = `newphilosopher_vol${String(volume).padStart(2, '0')}.pdf`;
    books.set(volume, {volume,title,output_filename:outputFilename,book_id:bookId,detail_url:`${source.origin}/@${bookId}`,reader_url:`${source.origin}/@${bookId}/cover`,cover_image_url:cover.href,verification:'rule_derived'});
  }
  if (errors.length) throw new Error(JSON.stringify(errors));
  if (!books.size) throw new Error('추출된 뉴필로소퍼 도서가 없습니다.');
  const records = Array.from(books.values()).sort((a,b)=>b.volume-a.volume);
  const missingVolumes = [];
  for (let n=1;n<=records[0].volume;n++) if(!books.has(n)) missingVolumes.push(n);
  return {schema_version:1,source_url:source.href,extracted_at:new Date().toISOString(),rule:'catalog cover image book ID -> /@{book_id}/cover',catalog_card_count:cards.length,book_count:records.length,duplicates_removed:duplicates,missing_volumes:missingVolumes,skipped,books:records};
})()
