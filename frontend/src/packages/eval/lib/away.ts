import type { RefObject } from "react";

function awayFromTheEval() {
  return document.visibilityState === "hidden" || !document.hasFocus();
}

export const SECOND = 1_000;

export function listenForAwayAndBack(
  awaySince: RefObject<number | null>,
  onBack: (left: number, back: number) => void
) {
  const leave = () => {
    if (awaySince.current === null) awaySince.current = Date.now();
  };
  const comeBack = () => {
    if (awaySince.current === null) return;
    const left = awaySince.current;
    awaySince.current = null;
    onBack(left, Date.now());
  };
  const onVisibility = () => (awayFromTheEval() ? leave() : comeBack());
  if (awayFromTheEval()) leave();
  window.addEventListener("blur", leave);
  window.addEventListener("focus", comeBack);
  document.addEventListener("visibilitychange", onVisibility);
  return () => {
    window.removeEventListener("blur", leave);
    window.removeEventListener("focus", comeBack);
    document.removeEventListener("visibilitychange", onVisibility);
  };
}
