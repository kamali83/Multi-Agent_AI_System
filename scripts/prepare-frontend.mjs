import { cpSync, existsSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const projectRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const frontendRoot = resolve(projectRoot, "frontend");
const nextRoot = resolve(frontendRoot, ".next");
const standaloneRoot = resolve(nextRoot, "standalone");

if (!existsSync(resolve(standaloneRoot, "server.js"))) {
  throw new Error("Next.js standalone output is missing; check next.config.js.");
}

const standaloneNext = resolve(standaloneRoot, ".next");
mkdirSync(standaloneNext, { recursive: true });
for (const [directory, name] of [
  [resolve(nextRoot, "static"), "static"],
  [resolve(frontendRoot, "public"), "public"],
]) {
  if (existsSync(directory)) {
    cpSync(directory, resolve(standaloneNext, name), {
      recursive: true,
      force: true,
    });
  }
}
console.log("Prepared the standalone frontend server and static assets.");
