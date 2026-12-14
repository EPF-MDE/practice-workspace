import { useEffect, useRef, useState } from "react";

const SECOND = 1_000;

function awayFromTheEval() {
  return document.visibilityState === "hidden" || !document.hasFocus();
}

export function useSampleDefocus() {
  const awaySince = useRef<number | null>(null);
  const [asksWhySeconds, setAsksWhySeconds] = useState<number | null>(null);
  const [declared, setDeclared] = useState(false);

  useEffect(() => {
    const leave = () => {
      if (awaySince.current === null) awaySince.current = Date.now();
    };
    const comeBack = () => {
      if (awaySince.current === null) return;
      const seconds = Math.round((Date.now() - awaySince.current) / SECOND);
      awaySince.current = null;
      setAsksWhySeconds(seconds);
    };
    const onVisibility = () => (awayFromTheEval() ? leave() : comeBack());
    window.addEventListener("blur", leave);
    window.addEventListener("focus", comeBack);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      window.removeEventListener("blur", leave);
      window.removeEventListener("focus", comeBack);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  const explain = async () => {
    setAsksWhySeconds(null);
    setDeclared(true);
  };
  return { asksWhySeconds, declared, explain };
}
