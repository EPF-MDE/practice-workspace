import { useCallback, useEffect, useRef, useState } from "react";
import { type DefocusOut, EvalService } from "@/client";

const HEARTBEAT_EVERY_MS = 15_000;
const SECOND = 1_000;
const NONE: DefocusOut = { asks_why_seconds: null, seconds_away: 0 };

let beatenSinceThePageLoaded = false;

function awayFromTheEval() {
  return document.visibilityState === "hidden" || !document.hasFocus();
}

export function useDefocus(shown: string | null) {
  const [defocus, setDefocus] = useState<DefocusOut>(NONE);
  const awaySince = useRef<number | null>(null);
  const mounted = useRef(true);
  const show = useCallback((out: DefocusOut | undefined) => {
    if (mounted.current && out) setDefocus(out);
  }, []);
  const beat = useCallback(() => {
    if (awaySince.current !== null) return;
    const opened = !beatenSinceThePageLoaded;
    beatenSinceThePageLoaded = true;
    EvalService.heartbeat({ body: { opened } })
      .then((sent) => show(sent.data))
      .catch(() => undefined);
  }, [show]);

  useEffect(() => {
    mounted.current = true;
    const leave = () => {
      if (awaySince.current === null) awaySince.current = Date.now();
    };
    const comeBack = () => {
      if (awaySince.current === null) return;
      const seconds = Math.round((Date.now() - awaySince.current) / SECOND);
      awaySince.current = null;
      EvalService.endDefocus({ body: { seconds } })
        .then((sent) => show(sent.data))
        .catch(() => undefined);
    };
    const onVisibility = () => (awayFromTheEval() ? leave() : comeBack());
    window.addEventListener("blur", leave);
    window.addEventListener("focus", comeBack);
    document.addEventListener("visibilitychange", onVisibility);
    const timer = setInterval(beat, HEARTBEAT_EVERY_MS);
    return () => {
      mounted.current = false;
      window.removeEventListener("blur", leave);
      window.removeEventListener("focus", comeBack);
      document.removeEventListener("visibilitychange", onVisibility);
      clearInterval(timer);
    };
  }, [beat, show]);

  useEffect(() => {
    if (shown !== null) beat();
  }, [shown, beat]);

  const explain = async (reason: string) =>
    show((await EvalService.explainDefocus({ body: { reason } })).data);

  return { defocus: shown === null ? NONE : defocus, explain };
}
