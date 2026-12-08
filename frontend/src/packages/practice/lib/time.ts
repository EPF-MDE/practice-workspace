import { useEffect, useState } from "react";

export const TICK = 15_000;

export function clock(minutes: number) {
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
}

export function schedule<Item extends { minutes: number }>(items: Item[]) {
  return items.map((item, index) => {
    const from = items
      .slice(0, index)
      .reduce((sum, before) => sum + before.minutes, 0);
    return { item, from, to: from + item.minutes };
  });
}

export function useMinutesSince(start: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), TICK);
    return () => clearInterval(timer);
  }, []);
  return Math.max(0, Math.floor((now - start) / 60_000));
}
