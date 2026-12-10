import { useMemo, useSyncExternalStore } from "react";
import type { StepOut } from "@/client";
import { WIDE_SCREEN } from "@/packages/shared/columns";
import { placeBeside } from "./Material";
import { type Piece, piecesOf } from "./pieces";

const wide = window.matchMedia(WIDE_SCREEN);

function onWidth(changed: () => void) {
  wide.addEventListener("change", changed);
  return () => wide.removeEventListener("change", changed);
}

const DRAWINGS: StepOut["blocks"][number]["type"][] = [
  "example-drawing",
  "canvas",
  "reference-drawing",
];

export function useStepMaterial({ id, blocks }: StepOut) {
  const isWide = useSyncExternalStore(onWidth, () => wide.matches);
  return useMemo(() => {
    const pieces: Piece[][] = blocks.map((block) =>
      block.type === "markdown" ? piecesOf(block.html) : []
    );
    const draws = blocks.some((block) => DRAWINGS.includes(block.type));
    const beside = isWide && !draws ? placeBeside(id, pieces.flat()) : [];
    return { pieces, beside, isWide };
  }, [id, blocks, isWide]);
}
