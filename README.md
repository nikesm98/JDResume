# ATS Resume Builder

Turn structured content into a clean, ATS-friendly, one-page PDF resume tailored to a job description. Styled after a standard global template (centered header, navy section headings, right-aligned dates).

## Files
- `data.json` — your resume content (edit this per job).
- `build.py` — renders `resume.html` and prints a true one-page `resume.pdf`.
- `resume.html` / `resume.pdf` — generated output.

## Usage
```
python build.py                # data.json -> resume.pdf (one page)
python build.py mydata.json    # use a different data file
python build.py --html-only    # HTML only, no PDF
```
Close `resume.pdf` in any viewer before rebuilding.

## How the PDF is made
`build.py` drives your installed Chrome/Edge through the DevTools Protocol
(`Page.printToPDF`), which:
- disables the browser date/URL header & footer,
- uses the CSS page size and margins exactly,
- keeps all text selectable (real text, not an image) so ATS software can parse it.

One-time dependency: `websocket-client` (auto-installed on first run) and `pypdf`
(only for verifying page count). No Word, no LaTeX, no cloud service needed.

## The intended workflow (with Claude)
1. Paste your raw info + the target job description into chat.
2. Claude rewrites `data.json` — summary, bullets, skills tuned to the JD's keywords.
3. Claude runs `python build.py` and confirms a clean one-page `resume.pdf`.

## Why it's ATS-safe
Single column, standard fonts (Calibri/Arial), no tables/images/text-boxes,
clear standard section headings, and real selectable text.

## data.json schema
- `name`, `title`, `contact{phone,email,linkedin,github,website,location}`
- `summary` (string)
- `experience[]` — `{role, type, company, location, start, end, bullets[], tech}`
- `skills` — object of `Category: "comma, separated"` (or a list)
- `projects[]` — `{name, subtitle, date, link, bullets[], tech}`
- `education[]` — `{school, location, degree, date, score}`
- `certifications[]`, `achievements[]`
- `custom_sections[]` — `{title, bullets[] | text}`
- Optional per-section title overrides: `summary_title`, `experience_title`, etc.

Any section left out of `data.json` is simply omitted. Section order follows
the template: Summary → Experience → Skills → Projects → Education → Certifications.

## Tuning to fit one page
If you add a lot of content and it spills to a 2nd page, lower `line-height`
or the section/item spacing in the `CSS` block at the top of `build.py`
(or trim a bullet). `build.py` prints the page count after each build.
