import { firstLines } from "./lineNumbers";

type TextPiece = { kind: "text"; html: string };
export type SchemaPiece = { kind: "schema"; html: string };
export type Excerpt = {
  text: string;
  html: string;
  firstLine?: number;
  wraps: boolean;
};
export type CodePiece = {
  kind: "code";
  source: string | null;
  excerpts: Excerpt[];
};
export type Piece = TextPiece | SchemaPiece | CodePiece;
export type FigurePiece = SchemaPiece | CodePiece;

const hasText = (node: Node) => Boolean(node.textContent?.trim());

function isSchema(element: Element) {
  return (
    element.matches("p") &&
    element.children.length === 1 &&
    element.firstElementChild?.matches("img") === true &&
    !hasText(element)
  );
}

function sourceLink(element: Element | null) {
  const link = element?.matches("p") ? element.firstChild : null;
  if (!(link instanceof HTMLAnchorElement)) return null;
  const alone = element?.textContent?.trim() === link.textContent?.trim();
  return alone || /#L\d+/.test(link.href) ? { link, alone } : null;
}

const isSourceCode = (pre: Element) =>
  pre.querySelector('code[class*="language-"]:not(.language-text)') !== null;

const withoutLastNewline = (code: string) => code.replace(/\n$/, "");

function codeAt(pre: Element): CodePiece {
  const texts: string[] = [];
  const htmls: string[] = [];
  const sourceCode: boolean[] = [];
  let next: Element | null = pre;
  while (next?.matches("pre")) {
    sourceCode.push(isSourceCode(next));
    texts.push(withoutLastNewline(next.textContent ?? ""));
    htmls.push(
      withoutLastNewline((next.querySelector("code") ?? next).innerHTML)
    );
    next = next.nextElementSibling;
  }
  const source = sourceLink(pre.previousElementSibling);
  const starts = source && firstLines(source.link, texts);
  return {
    kind: "code",
    source: source?.link.outerHTML ?? null,
    excerpts: texts.map((text, index) => ({
      text,
      html: htmls[index] ?? "",
      firstLine: starts?.[index],
      wraps: !starts && !sourceCode[index],
    })),
  };
}

function pieceAt(element: Element): Piece | null {
  if (element.matches("pre"))
    return element.previousElementSibling?.matches("pre")
      ? null
      : codeAt(element);
  if (isSchema(element)) return { kind: "schema", html: element.innerHTML };
  const isHeader =
    element.nextElementSibling?.matches("pre") && sourceLink(element)?.alone;
  return isHeader ? null : { kind: "text", html: element.outerHTML };
}

export function piecesOf(html: string): Piece[] {
  const { body } = new DOMParser().parseFromString(html, "text/html");
  const pieces: Piece[] = [];
  for (const element of body.children) {
    const piece = pieceAt(element);
    const last = pieces.at(-1);
    if (piece?.kind === "text" && last?.kind === "text")
      last.html += piece.html;
    else if (piece) pieces.push(piece);
  }
  return pieces;
}
