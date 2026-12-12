import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
  chmodSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  renameSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { join } from "node:path";

const ACTIONLINT = {
  name: "actionlint",
  version: "1.7.12",
  archive: (version, os, cpu) =>
    `actionlint_${version}_${os}_${{ x64: "amd64", arm64: "arm64" }[cpu]}.tar.gz`,
  url: (version, archive) =>
    `https://github.com/rhysd/actionlint/releases/download/v${version}/${archive}`,
  member: () => "actionlint",
  sha256: {
    darwin_x64:
      "5b44c3bc2255115c9b69e30efc0fecdf498fdb63c5d58e17084fd5f16324c644",
    darwin_arm64:
      "aba9ced2dee8d27fecca3dc7feb1a7f9a52caefa1eb46f3271ea66b6e0e6953f",
    linux_x64:
      "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8",
    linux_arm64:
      "325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6",
  },
};
const SHELLCHECK = {
  name: "shellcheck",
  version: "0.11.0",
  archive: (version, os, cpu) =>
    `shellcheck-v${version}.${os}.${{ x64: "x86_64", arm64: "aarch64" }[cpu]}.tar.xz`,
  url: (version, archive) =>
    `https://github.com/koalaman/shellcheck/releases/download/v${version}/${archive}`,
  member: (version) => `shellcheck-v${version}/shellcheck`,
  sha256: {
    darwin_x64:
      "3c89db4edcab7cf1c27bff178882e0f6f27f7afdf54e859fa041fca10febe4c6",
    darwin_arm64:
      "56affdd8de5527894dca6dc3d7e0a99a873b0f004d7aabc30ae407d3f48b0a79",
    linux_x64:
      "8c3be12b05d5c177a04c29e3c78ce89ac86f1595681cab149b65b97c4e227198",
    linux_arm64:
      "12b331c1d2db6b9eb13cfca64306b1b157a86eb69db83023e261eaa7e7c14588",
  },
};

const cacheRoot = join(import.meta.dirname, "..", "node_modules", ".cache");

const fail = (tool, message) => {
  console.error(`✖ ${tool.name} ${tool.version}: ${message}`);
  process.exit(1);
};

const install = async (tool, binary) => {
  const platform = `${process.platform}_${process.arch}`;
  const expected = tool.sha256[platform];
  if (!expected) {
    fail(
      tool,
      `no pinned build for ${platform}, only for ${Object.keys(tool.sha256).join(", ")}.`
    );
  }
  const archive = tool.archive(tool.version, process.platform, process.arch);
  const url = tool.url(tool.version, archive);
  const response = await fetch(url).catch((error) =>
    fail(tool, `cannot download ${url}: ${error.message}`)
  );
  if (!response.ok) {
    fail(tool, `cannot download ${url}: HTTP ${response.status}`);
  }
  const bytes = Buffer.from(await response.arrayBuffer());
  const actual = createHash("sha256").update(bytes).digest("hex");
  if (actual !== expected) {
    fail(tool, `${archive} has SHA-256 ${actual}, not the pinned ${expected}.`);
  }
  const cache = join(binary, "..");
  mkdirSync(cache, { recursive: true });
  const unpacked = mkdtempSync(join(cache, "unpack-"));
  writeFileSync(join(unpacked, archive), bytes);
  const member = tool.member(tool.version);
  const tar = spawnSync("tar", ["-xf", archive, member], {
    cwd: unpacked,
    stdio: "inherit",
  });
  if (tar.status === 0) {
    chmodSync(join(unpacked, member), 0o755);
    renameSync(join(unpacked, member), binary);
  }
  rmSync(unpacked, { recursive: true, force: true });
  if (tar.status !== 0) fail(tool, `cannot unpack ${archive}.`);
};

const installed = async (tool) => {
  const binary = join(cacheRoot, tool.name, tool.version, tool.name);
  if (!existsSync(binary)) await install(tool, binary);
  return binary;
};

const shellcheck = await installed(SHELLCHECK);
const actionlint = await installed(ACTIONLINT);
const run = spawnSync(
  actionlint,
  [`-shellcheck=${shellcheck}`, ...process.argv.slice(2)],
  { stdio: "inherit" }
);
if (run.error) fail(ACTIONLINT, run.error.message);
process.exit(run.status ?? 1);
