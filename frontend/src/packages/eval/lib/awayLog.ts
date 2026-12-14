import { useEffect } from "react";
import { listenForAwayAndBack, SECOND } from "./away";

export type Away = { left: number; back: number };

const awaySince: { current: number | null } = { current: null };
const cameBack: Away[] = [];
let sendWhenBack: (() => void) | null = null;
let pageOpenedAt: number | null = null;
let reloadCounted = false;

function openedAt() {
  pageOpenedAt ??= Date.now();
  return pageOpenedAt;
}

export function awayNow() {
  return awaySince.current !== null;
}

export function secondsSince(at: number) {
  return Math.max(0, Date.now() - at) / SECOND;
}

export function useWatchAway(watching: boolean) {
  useEffect(() => {
    if (!watching) return;
    openedAt();
    return listenForAwayAndBack(awaySince, (left, back) => {
      cameBack.push({ left, back });
      sendWhenBack?.();
    });
  }, [watching]);
}

export function onceBack(send: (() => void) | null) {
  sendWhenBack = send;
}

export function takeCameBack() {
  return cameBack.splice(0);
}

export function keepToSendAgain(away: Away) {
  cameBack.push(away);
}

export function forgetUnsentOfAnEarlierQuestion() {
  cameBack.length = 0;
}

export function reloadToCount(): number | null {
  if (reloadCounted) return null;
  reloadCounted = true;
  return openedAt();
}

export function countTheReloadAgain() {
  reloadCounted = false;
}
