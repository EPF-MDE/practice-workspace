import {
  type RefObject,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { AxiosError } from "axios";
import { type DefocusOut, EvalService } from "@/client";

const HEARTBEAT_EVERY_MS = 15_000;
const SECOND = 1_000;
const NONE: DefocusOut = { asks_why_seconds: null, seconds_away: 0 };
const OPEN_IN_ANOTHER_PAGE = 423;
const PAGE_KEY = "eval-page";

function thisPage() {
  const kept = sessionStorage.getItem(PAGE_KEY);
  if (kept) return kept;
  const page = crypto.randomUUID();
  sessionStorage.setItem(PAGE_KEY, page);
  return page;
}

function refusedHere(error: unknown): string | null {
  if (
    error instanceof AxiosError &&
    error.response?.status === OPEN_IN_ANOTHER_PAGE
  ) {
    const detail = error.response.data?.detail;
    return typeof detail === "string" ? detail : "";
  }
  return null;
}

type Shown = (out: DefocusOut | undefined) => void;
type Refused = (error: unknown) => void;

let countFromTheLastHeartbeat = true;

function awayFromTheEval() {
  return document.visibilityState === "hidden" || !document.hasFocus();
}

function listenForAway(
  awaySince: RefObject<number | null>,
  show: Shown,
  refuse: Refused
) {
  const leave = () => {
    if (awaySince.current === null) awaySince.current = Date.now();
  };
  const comeBack = () => {
    if (awaySince.current === null) return;
    const seconds = Math.round((Date.now() - awaySince.current) / SECOND);
    awaySince.current = null;
    EvalService.endDefocus({ body: { seconds, page: thisPage() } })
      .then((sent) => show(sent.data))
      .catch((error: unknown) => {
        countFromTheLastHeartbeat = true;
        refuse(error);
      });
  };
  const onVisibility = () => (awayFromTheEval() ? leave() : comeBack());
  if (awayFromTheEval()) leave();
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

function useShownOrRefused() {
  const [defocus, setDefocus] = useState<DefocusOut>(NONE);
  const [elsewhere, setElsewhere] = useState<string | null>(null);
  const mountedRef = useRef(true);
  const show = useCallback((out: DefocusOut | undefined) => {
    if (!mountedRef.current || !out) return;
    setDefocus(out);
    setElsewhere(null);
  }, []);
  const refuse = useCallback((error: unknown) => {
    const refused = refusedHere(error);
    if (mountedRef.current && refused !== null) setElsewhere(refused);
  }, []);
  return { defocus, elsewhere, mountedRef, show, refuse };
}

export function useDefocus(shown: string | null) {
  const { defocus, elsewhere, mountedRef, show, refuse } = useShownOrRefused();
  const awaySince = useRef<number | null>(null);
  const beat = useCallback(() => {
    if (awaySince.current !== null && !countFromTheLastHeartbeat) return;
    const counting = countFromTheLastHeartbeat;
    countFromTheLastHeartbeat = false;
    EvalService.heartbeat({
      body: { from_last_heartbeat: counting, page: thisPage() },
    })
      .then((sent) => show(sent.data))
      .catch((error: unknown) => {
        countFromTheLastHeartbeat ||= counting;
        refuse(error);
      });
  }, [show, refuse]);

  useEffect(() => {
    mountedRef.current = true;
    const stopListening = listenForAway(awaySince, show, refuse);
    const timer = setInterval(beat, HEARTBEAT_EVERY_MS);
    beat();
    return () => {
      mountedRef.current = false;
      stopListening();
      clearInterval(timer);
    };
  }, [beat, show, refuse, mountedRef]);

  useEffect(() => {
    if (shown !== null) beat();
  }, [shown, beat]);

  const explain = async (reason: string) => {
    try {
      const sent = await EvalService.explainDefocus({
        body: { reason, page: thisPage() },
      });
      show(sent.data);
    } catch (error) {
      refuse(error);
      throw error;
    }
  };

  return { defocus: shown === null ? NONE : defocus, elsewhere, explain };
}
