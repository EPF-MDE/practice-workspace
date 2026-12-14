import type { RefObject } from "react";

const SECOND = 1_000;

function awayFromTheEval() {
  return document.visibilityState === "hidden" || !document.hasFocus();
}

export function listenForAwayAndBack(
  awaySince: RefObject<number | null>,
  onBack: (seconds: number) => void
) {
  const leave = () => {
    if (awaySince.current === null) awaySince.current = Date.now();
  };
  const comeBack = () => {
    if (awaySince.current === null) return;
    const seconds = Math.round((Date.now() - awaySince.current) / SECOND);
    awaySince.current = null;
    onBack(seconds);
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
