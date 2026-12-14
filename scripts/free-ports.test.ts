import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { freePorts } from "./free-ports.ts";

const LOWEST_FREE_PORT_FROM = 45100;

const ALWAYS_THE_LOWEST_FREE_PORT = `
const net = require("node:net");
const listen = net.Server.prototype.listen;
net.Server.prototype.listen = function (port, host, callback) {
  if (port !== 0) return listen.apply(this, arguments);
  if (callback) this.once("listening", callback);
  const from = (candidate) => {
    const taken = (error) => {
      if (error.code !== "EADDRINUSE") throw error;
      from(candidate + 1);
    };
    this.once("error", taken);
    this.once("listening", () => this.off("error", taken));
    listen.call(this, candidate, host);
  };
  from(${LOWEST_FREE_PORT_FROM});
  return this;
};
`;

describe("freePorts", () => {
  let nodeOptions: string | undefined;
  let folder: string;

  beforeEach(() => {
    nodeOptions = process.env.NODE_OPTIONS;
    folder = mkdtempSync(join(tmpdir(), "free-ports-"));
    const preload = join(folder, "lowest-free-port.cjs");
    writeFileSync(preload, ALWAYS_THE_LOWEST_FREE_PORT);
    process.env.NODE_OPTIONS = `${nodeOptions ?? ""} --require ${preload}`;
  });

  afterEach(() => {
    if (nodeOptions === undefined) delete process.env.NODE_OPTIONS;
    else process.env.NODE_OPTIONS = nodeOptions;
    rmSync(folder, { recursive: true, force: true });
  });

  it("gives distinct ports when the system always hands out the lowest free one", () => {
    const ports = freePorts(3);

    expect(ports).toHaveLength(3);
    expect(ports).toEqual([...new Set(ports)]);
  });
});
