import { useEffect, useRef, useState } from "react";
import { listenForAwayAndBack } from "./away";

const ASKS_WHY_FROM_SECONDS = 5;

export function useSampleDefocus() {
  const awaySince = useRef<number | null>(null);
  const [asksWhySeconds, setAsksWhySeconds] = useState<number | null>(null);
  const [declared, setDeclared] = useState(false);

  useEffect(
    () =>
      listenForAwayAndBack(awaySince, (seconds) => {
        if (seconds >= ASKS_WHY_FROM_SECONDS) setAsksWhySeconds(seconds);
      }),
    []
  );

  const explain = async () => {
    setAsksWhySeconds(null);
    setDeclared(true);
  };
  return { asksWhySeconds, declared, explain };
}
