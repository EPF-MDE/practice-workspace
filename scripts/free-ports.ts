import { execFileSync } from "node:child_process";

const HOLD_EVERY_PORT_THEN_RELEASE = `
const net = require("node:net");
const servers = Array.from({ length: Number(process.argv[1]) }, () => net.createServer());
const listening = (server) =>
  new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
Promise.all(servers.map(listening)).then(() => {
  process.stdout.write(servers.map((server) => server.address().port).join(" "));
  for (const server of servers) server.close();
});
`;

export const freePorts = (count: number): string[] =>
  execFileSync(process.execPath, [
    "-e",
    HOLD_EVERY_PORT_THEN_RELEASE,
    String(count),
  ])
    .toString()
    .split(" ");
