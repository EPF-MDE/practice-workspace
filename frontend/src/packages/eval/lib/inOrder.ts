const NEXT_GOES_AFTER_MS = 10_000;

let lastSent: Promise<unknown> = Promise.resolve();

const answeredOrGivenUp = (sent: Promise<unknown>) =>
  Promise.race([
    sent.then(
      () => undefined,
      () => undefined
    ),
    new Promise<void>((go) => setTimeout(go, NEXT_GOES_AFTER_MS)),
  ]);

export function inOrder<T>(send: () => Promise<T>): Promise<T> {
  const previous = lastSent;
  const sent = previous.then(send);
  lastSent = previous.then(() => answeredOrGivenUp(sent));
  return sent;
}
