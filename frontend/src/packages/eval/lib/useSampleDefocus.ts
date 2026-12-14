import { useEffect, useRef, useState } from "react";
import { listenForAwayAndBack } from "./away";

export function useSampleDefocus() {
  const awaySince = useRef<number | null>(null);
  const [asksWhySeconds, setAsksWhySeconds] = useState<number | null>(null);
  const [declared, setDeclared] = useState(false);

  useEffect(
    () =>
      listenForAwayAndBack(awaySince, (seconds) => setAsksWhySeconds(seconds)),
    []
  );

  const explain = async () => {
    setAsksWhySeconds(null);
    setDeclared(true);
  };
  return { asksWhySeconds, declared, explain };
}
