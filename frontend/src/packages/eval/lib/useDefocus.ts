import {
  type RefObject,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { type DefocusOut, EvalService } from "@/client";

const HEARTBEAT_EVERY_MS = 15_000;
const SECOND = 1_000;
const NONE: DefocusOut = { asks_why_seconds: null, seconds_away: 0 };

let countFromTheLastHeartbeat = true;

function awayFromTheEval() {
  return document.visibilityState === "hidden" || !document.hasFocus();
}

function listenForAway(
  awaySince: RefObject<number | null>,
  show: (out: DefocusOut | undefined) => void
) {
  const leave = () => {
    if (awaySince.current === null) awaySince.current = Date.now();
  };
  const comeBack = () => {
    if (awaySince.current === null) return;
    const seconds = Math.round((Date.now() - awaySince.current) / SECOND);
    awaySince.current = null;
    EvalService.endDefocus({ body: { seconds } })
      .then((sent) => show(sent.data))
      .catch(() => {
        countFromTheLastHeartbeat = true;
      });
  };
  const onVisibility = () => (awayFromTheEval() ? leave() : comeBack());
  window.addEventListener("blur", leave);
  window.addEventListener("focus", comeBack);
  document.addEventListener("visibilitychange", onVisibility);
  return () => {
    if (awaySince.current !== null) countFromTheLastHeartbeat = true;
    window.removeEventListener("blur", leave);
    window.removeEventListener("focus", comeBack);
    document.removeEventListener("visibilitychange", onVisibility);
  };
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
    const counting = countFromTheLastHeartbeat;
    countFromTheLastHeartbeat = false;
    EvalService.heartbeat({ body: { from_last_heartbeat: counting } })
      .then((sent) => show(sent.data))
      .catch(() => {
        countFromTheLastHeartbeat ||= counting;
      });
  }, [show]);

  useEffect(() => {
    mounted.current = true;
    const stopListening = listenForAway(awaySince, show);
    const timer = setInterval(beat, HEARTBEAT_EVERY_MS);
    return () => {
      mounted.current = false;
      stopListening();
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
