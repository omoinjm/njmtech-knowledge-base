import { spawn } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const COMMANDS = {
  env: "env",
  go: "go",
  node: "node",
  nx: "nx",
  pnpm: "pnpm",
  pytest: "pytest",
  python: "python",
  uv: "uv",
};
const BOOTSTRAP_KEYS = new Set([
  "INFISICAL_CLIENT_ID",
  "INFISICAL_CLIENT_SECRET",
  "INFISICAL_ENVIRONMENT",
  "INFISICAL_ENABLED",
  "INFISICAL_PROJECT_ID",
  "INFISICAL_SITE_URL",
  "INFISICAL_UNIVERSAL_AUTH_CLIENT_ID",
  "INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET",
]);

function parseDotEnv(path) {
  if (!existsSync(path)) return {};

  const values = {};
  for (const line of readFileSync(path, "utf8").split(/\r?\n/)) {
    const match = line.match(/^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/);
    if (!match || !BOOTSTRAP_KEYS.has(match[1])) continue;

    let value = match[2];
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    values[match[1]] = value;
  }
  return values;
}

function loadLocalBootstrap() {
  const candidates = [
    join(ROOT, ".env"),
    join(ROOT, "apps", "media", ".env.development.local"),
    join(ROOT, "apps", "media", ".env.production.local"),
    join(ROOT, "apps", "upload-blob", ".env"),
    join(ROOT, "apps", "blob-cron", ".env"),
    join(ROOT, "apps", "yt-transcribe", ".env"),
  ];

  for (const path of candidates) {
    for (const [key, value] of Object.entries(parseDotEnv(path))) {
      if (process.env[key] === undefined) process.env[key] = value;
    }
  }
}

async function loadInfisicalSecrets() {
  loadLocalBootstrap();

  const clientId =
    process.env.INFISICAL_UNIVERSAL_AUTH_CLIENT_ID ?? process.env.INFISICAL_CLIENT_ID;
  const clientSecret =
    process.env.INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET ?? process.env.INFISICAL_CLIENT_SECRET;
  const projectId = process.env.INFISICAL_PROJECT_ID;

  if (!clientId || !clientSecret || !projectId) {
    console.warn("[infisical] Bootstrap credentials are not configured; using existing environment.");
    return;
  }

  const { InfisicalSDK } = await import("@infisical/sdk");
  const client = new InfisicalSDK({
    ...(process.env.INFISICAL_SITE_URL ? { siteUrl: process.env.INFISICAL_SITE_URL } : {}),
  });

  await client.auth().universalAuth.login({ clientId, clientSecret });
  const secrets = await client.secrets().listSecretsWithImports({
    environment: process.env.INFISICAL_ENVIRONMENT ?? "dev",
    projectId,
    expandSecretReferences: true,
  });

  let loaded = 0;
  for (const secret of secrets) {
    if (process.env[secret.secretKey] === undefined) {
      process.env[secret.secretKey] = secret.secretValue;
      loaded++;
    }
  }
  console.log(
    `[infisical] Loaded ${loaded} secret(s) from "${process.env.INFISICAL_ENVIRONMENT ?? "dev"}" environment`,
  );
}

const separator = process.argv.indexOf("--");
if (separator === -1 || separator === process.argv.length - 1) {
  console.error("Usage: with-infisical-env.mjs -- <command> [args...]");
  process.exit(2);
}

try {
  await loadInfisicalSecrets();
} catch (error) {
  console.error("[infisical] Failed to load secrets:", error);
  process.exit(1);
}

const [command, ...args] = process.argv.slice(separator + 1);
const executable = COMMANDS[command];
if (!executable) {
  console.error(`[infisical] Unsupported command: ${command}`);
  process.exit(2);
}

const child = spawn(executable, args, {
  cwd: process.cwd(),
  env: process.env,
  shell: false,
  stdio: "inherit",
});

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => child.kill(signal));
}

child.on("exit", (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal);
  } else {
    process.exit(code ?? 1);
  }
});

child.on("error", (error) => {
  console.error(`[infisical] Failed to start ${executable}: ${error.message}`);
  process.exit(1);
});
