import { spawnSync } from "node:child_process";
import { describe } from "vitest";

const bashMajorVersion = Number(
  spawnSync("bash", ["-c", "echo ${BASH_VERSINFO[0]}"], {
    encoding: "utf8",
  }).stdout.trim()
);

const bashTooOldForDeclareAAndEmptyArraysUnderSetU = bashMajorVersion < 4;

export const describeWhereBashRunsTheStep = describe.skipIf(
  bashTooOldForDeclareAAndEmptyArraysUnderSetU
);
