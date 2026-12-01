# A Competency is one Markdown file of fenced divs, and loading refuses what must not be served

The Instructor writes and reviews a Course's material like any other document, and the Engine must never send a Student a Locked answer, Instructor Material or a figure the Instructor has not validated yet by mistake. **So each Competency is one Markdown file in the Course folder, with front matter and pandoc-style fenced divs, read once at start; loading refuses at start any file that could serve what it must not; and the back end renders the Markdown to HTML with raw HTML disabled, which the front end sets as it is.** [`demo-course/`](../../demo-course/) shows the format, and loading's error names what it refuses.

- **The two halves of rendering go together.** Turning raw HTML on in the back end's renderer would make the front end's `dangerouslySetInnerHTML` an injection point.

## Images

The Engine draws no image of its own: an image is a Course's material, a plain Markdown image in a Step, `![what it shows](images/<file>)`, its path relative to the Course folder. This replaces [ADR-0010](./0010-the-opening-screen-redraws-the-software-factory-slide-never-shows-it.md), whose slide was one Course's image inside the Engine.

- **Only the images the served material shows are served.** Loading reads the PNG, JPEG, GIF, WebP and SVG files under `images/` once, keeps those an intro or a Step shows once the Instructor Material is left out, and `/api/course/images/<file>` answers a name from that list and nothing else, to a signed-in Student. No path, with `..`, absolute or naming another file of the Course folder, reaches the disk. Serving the whole Course folder statically was rejected: it would serve the settings and the Instructor Material that loading strips.
- **A missing image is a content problem.** `verify`, and the start it shares its loading with, refuse an image the content names and `images/` does not hold, and an image outside `images/`.
- **An SVG is served as an image, not a page**, with a Content Security Policy that sandboxes it and runs no script.
- **An image the Course does not own is a credited redraw, never the original.** The Course redraws it, credits it beside the image with a link to its source, and never puts the original in its Course folder: the Engine and its Demo course are public. The Demo course carries only images it drew.
