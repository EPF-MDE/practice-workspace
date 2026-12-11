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

const VERSION = "1.7.12";
const SHA256 = {
  darwin_amd64:
    "5b44c3bc2255115c9b69e30efc0fecdf498fdb63c5d58e17084fd5f16324c644",
  darwin_arm64:
    "aba9ced2dee8d27fecca3dc7feb1a7f9a52caefa1eb46f3271ea66b6e0e6953f",
  linux_amd64:
    "8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8",
  linux_arm64:
    "325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6",
};
const ARCH = { x64: "amd64", arm64: "arm64" };

const root = join(import.meta.dirname, "..");
const cache = join(root, "node_modules", ".cache", "actionlint", VERSION);
const binary = join(cache, "actionlint");

const fail = (message) => {
  console.error(`✖ actionlint ${VERSION}: ${message}`);
  process.exit(1);
};

const install = async () => {
  const platform = `${process.platform}_${ARCH[process.arch] ?? process.arch}`;
  const expected = SHA256[platform];
  if (!expected) {
    fail(
      `no pinned build for ${platform}, only for ${Object.keys(SHA256).join(", ")}.`
    );
  }
  const archive = `actionlint_${VERSION}_${platform}.tar.gz`;
  const url = `https://github.com/rhysd/actionlint/releases/download/v${VERSION}/${archive}`;
  const response = await fetch(url).catch((error) =>
    fail(`cannot download ${url}: ${error.message}`)
  );
  if (!response.ok) fail(`cannot download ${url}: HTTP ${response.status}`);
  const bytes = Buffer.from(await response.arrayBuffer());
  const actual = createHash("sha256").update(bytes).digest("hex");
  if (actual !== expected) {
    fail(`${archive} has SHA-256 ${actual}, not the pinned ${expected}.`);
  }
  mkdirSync(cache, { recursive: true });
  const unpacked = mkdtempSync(join(cache, "unpack-"));
  writeFileSync(join(unpacked, archive), bytes);
  const tar = spawnSync("tar", ["-xzf", archive, "actionlint"], {
    cwd: unpacked,
    stdio: "inherit",
  });
  if (tar.status === 0) {
    chmodSync(join(unpacked, "actionlint"), 0o755);
    renameSync(join(unpacked, "actionlint"), binary);
  }
  rmSync(unpacked, { recursive: true, force: true });
  if (tar.status !== 0) fail(`cannot unpack ${archive}.`);
};

if (!existsSync(binary)) await install();
const run = spawnSync(binary, process.argv.slice(2), { stdio: "inherit" });
if (run.error) fail(run.error.message);
process.exit(run.status ?? 1);
