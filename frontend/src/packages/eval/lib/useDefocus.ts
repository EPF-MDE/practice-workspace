import { useCallback, useEffect, useRef, useState } from "react";
import { AxiosError } from "axios";
import { type DefocusOut, EvalService } from "@/client";
import { SECOND } from "./away";
import {
  type Away,
  awaySince,
  countTheReloadAgain,
  forgetUnsentOfAnEarlierQuestion,
  keepToSendAgain,
  onceBack,
  reloadToCount,
  secondsSince,
  takeCameBack,
} from "./awayLog";
import { inOrder } from "./inOrder";

const HEARTBEAT_EVERY_MS = 15_000;
const NONE: DefocusOut = { asks_why_seconds: null, seconds_away: 0 };
const OPEN_IN_ANOTHER_PAGE = 423;
const NOT_OPEN_NOW = 409;
const WORTH_SENDING_AGAIN = new Set([OPEN_IN_ANOTHER_PAGE, NOT_OPEN_NOW]);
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

function worthSendingAgain(error: unknown) {
  if (!(error instanceof AxiosError)) return false;
  const status = error.response?.status;
  return status === undefined || WORTH_SENDING_AGAIN.has(status);
}

type Shown = (out: DefocusOut | undefined) => void;
type Refused = (error: unknown) => void;

function sendBack(away: Away, show: Shown, refuse: Refused) {
  inOrder(() =>
    EvalService.endDefocus({
      body: {
        seconds: (away.back - away.left) / SECOND,
        seconds_since_back: secondsSince(away.back),
        page: thisPage(),
      },
    })
  )
    .then((sent) => show(sent.data))
    .catch((error: unknown) => {
      if (worthSendingAgain(error)) keepToSendAgain(away);
      refuse(error);
    });
}

function sendCameBack(show: Shown, refuse: Refused) {
  for (const away of takeCameBack()) sendBack(away, show, refuse);
}

function sendHeartbeat(show: Shown, refuse: Refused) {
  const reloadBack = reloadToCount();
  if (awaySince.current !== null && reloadBack === null) return;
  inOrder(() =>
    EvalService.heartbeat({
      body: {
        from_last_heartbeat: reloadBack !== null,
        seconds_since_back: reloadBack === null ? 0 : secondsSince(reloadBack),
        page: thisPage(),
      },
    })
  )
    .then((sent) => show(sent.data))
    .catch((error: unknown) => {
      if (reloadBack !== null) countTheReloadAgain();
      refuse(error);
    });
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
  const beat = useCallback(() => {
    sendCameBack(show, refuse);
    sendHeartbeat(show, refuse);
  }, [show, refuse]);

  useEffect(() => {
    mountedRef.current = true;
    onceBack(() => sendCameBack(show, refuse));
    const timer = setInterval(beat, HEARTBEAT_EVERY_MS);
    beat();
    return () => {
      mountedRef.current = false;
      onceBack(null);
      clearInterval(timer);
    };
  }, [beat, show, refuse, mountedRef]);

  const lastShown = useRef(shown);
  useEffect(() => {
    if (shown !== lastShown.current) forgetUnsentOfAnEarlierQuestion();
    lastShown.current = shown;
    if (shown !== null) beat();
  }, [shown, beat]);

  const explain = async (reason: string) => {
    try {
      const sent = await inOrder(() =>
        EvalService.explainDefocus({ body: { reason, page: thisPage() } })
      );
      show(sent.data);
    } catch (error) {
      refuse(error);
      throw error;
    }
  };

  return { defocus: shown === null ? NONE : defocus, elsewhere, explain };
}
