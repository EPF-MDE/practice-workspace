function rangeInUrl(link: HTMLAnchorElement): [number, number] | null {
  const anchor = /#L(\d+)(?:-L(\d+))?$/.exec(link.href);
  return anchor && [Number(anchor[1]), Number(anchor[2] ?? anchor[1])];
}

function rangesInText(link: HTMLAnchorElement): [number, number][] {
  const words = [...link.childNodes]
    .filter((node) => !(node instanceof Element && node.matches("code")))
    .map((node) => node.textContent)
    .join(" ");
  return [...words.matchAll(/(\d+)(?:\s*(?:to|-|–)\s*(\d+))?/g)].map(
    ([, from, to]) => [Number(from), Number(to ?? from)]
  );
}

export function firstLines(
  link: HTMLAnchorElement,
  excerpts: string[]
): number[] | null {
  const whole = rangeInUrl(link);
  if (!whole) return null;
  const ranges = excerpts.length === 1 ? [whole] : rangesInText(link);
  const certain =
    ranges.length === excerpts.length &&
    ranges[0]?.[0] === whole[0] &&
    ranges.at(-1)?.[1] === whole[1] &&
    ranges.every(
      ([from, to], index) =>
        to - from + 1 === excerpts[index]?.split("\n").length &&
        from > (ranges[index - 1]?.[1] ?? 0)
    );
  return certain ? ranges.map(([from]) => from) : null;
}
