const connect = async (cdpUrl) => {
  const socket = new WebSocket(cdpUrl);
  await new Promise((open, refused) => {
    socket.onopen = open;
    socket.onerror = () => refused(new Error(`No answer on ${cdpUrl}`));
  });
  const waiting = new Map();
  let last = 0;
  socket.onmessage = ({ data }) => {
    const { id, result, error } = JSON.parse(data);
    const settle = waiting.get(id);
    if (error) settle?.refuse(new Error(error.message));
    else settle?.accept(result);
  };
  const send = (method, params = {}, sessionId = undefined) =>
    new Promise((accept, refuse) => {
      waiting.set(++last, { accept, refuse });
      socket.send(JSON.stringify({ id: last, method, params, sessionId }));
    });
  return { send, close: () => socket.close() };
};

const pressPaste = async (send, sessionId) => {
  const mac = process.platform === "darwin";
  const key = {
    key: "v",
    code: "KeyV",
    windowsVirtualKeyCode: 86,
    modifiers: mac ? 4 : 2,
  };
  await send(
    "Input.dispatchKeyEvent",
    { type: "rawKeyDown", ...key, commands: mac ? ["paste"] : [] },
    sessionId
  );
  await send("Input.dispatchKeyEvent", { type: "keyUp", ...key }, sessionId);
};

export const pasteInFocusedField = async (cdpUrl, baseURL, text) => {
  const { send, close } = await connect(cdpUrl);
  try {
    const { userAgent } = await send("Browser.getVersion");
    if (!userAgent.includes("HeadlessChrome"))
      throw new Error(
        `${userAgent} shares the system clipboard, which a paste would overwrite`
      );
    const { targetInfos } = await send("Target.getTargets");
    const page = targetInfos.find(
      ({ type, url }) => type === "page" && url.startsWith(baseURL)
    );
    if (!page) throw new Error(`No tab is open on ${baseURL}`);
    const { sessionId } = await send("Target.attachToTarget", {
      targetId: page.targetId,
      flatten: true,
    });
    await send("Browser.grantPermissions", {
      origin: baseURL,
      browserContextId: page.browserContextId,
      permissions: ["clipboardReadWrite", "clipboardSanitizedWrite"],
    });
    const { exceptionDetails } = await send(
      "Runtime.evaluate",
      {
        expression: `navigator.clipboard.writeText(${JSON.stringify(text)})`,
        awaitPromise: true,
      },
      sessionId
    );
    if (exceptionDetails)
      throw new Error(exceptionDetails.exception?.description);
    await pressPaste(send, sessionId);
  } finally {
    close();
  }
};
