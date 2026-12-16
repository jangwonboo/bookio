# Review the reading copy

For every screen, compare the draft with the rendered source. Check the first and last text line, OCR substitutions, punctuation, names, numbers, and any line wrapped with a hyphen. A blank OCR line is only a paragraph hint. Distinguish physical screen breaks from actual paragraphs, then join incomplete sentences at consecutive screen edges. Keep a separate audit mapping joined paragraphs to their source screens.

Use Markdown headings only for visible chapter and section titles or numbered divisions. Represent real bold and italic spans in Markdown, and keep quotations, lists, tables, footnotes and captions in reading order. Do not infer typographic emphasis solely from OCR confidence or the page's default font weight. If only screenshots exist, report that font family is approximated; use an HTML/EPUB CSS fallback rather than claiming the exact original font.

Crop illustrations with coordinates checked against the source screenshot. The crop helper saves PNG without resampling the decoded screenshot pixels; it cannot recover the publisher's original embedded asset. Put images between the paragraphs where they occur, with useful alt text. For a figure with small labels, retain the whole legible figure rather than a tiny decorative crop. Do not let image OCR become duplicate body text unless the same text is intentionally transcribed.

Before delivery, verify source count and order, cross-screen joins, all image links, headings and navigation targets, text/HTML/EPUB agreement, and actual rendering on a narrow screen. A complete passage can end mid-chapter when the user requested only a sample; mark the range rather than inventing the continuation.

When direct extraction required a screenshot/OCR fallback, also verify the mandatory capture PDF covers the same requested range and remains in the final book folder. Do not finish cleanup or report completion with only the OCR-derived files. Clearly identify OCR-derived text and screenshot crops in the delivery report.
