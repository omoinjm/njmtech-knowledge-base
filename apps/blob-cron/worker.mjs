import { Container, getContainer } from "@cloudflare/containers";
const OPENAPI_SPEC = "{\"openapi\":\"3.1.0\",\"info\":{\"title\":\"blob-cron Worker API\",\"description\":\"Cloudflare Worker API for the blob-cron job \\u2014 reads pending transcribed media_items from D1 (and scans blob storage), transforms transcripts into structured Markdown via Cloudflare Workers AI, and updates media_items.notes_url.\\n\\nAll `/admin/*` routes require `Authorization: Bearer <BLOB_CRON_ADMIN_TOKEN>`.\",\"version\":\"1.0.0\"},\"servers\":[{\"url\":\"https://blob-cron-worker.njmalaza.workers.dev\",\"description\":\"Cloudflare Workers (production)\"}],\"components\":{\"securitySchemes\":{\"adminBearer\":{\"type\":\"http\",\"scheme\":\"bearer\",\"description\":\"Admin token set via `BLOB_CRON_ADMIN_TOKEN` wrangler secret.\"}},\"schemas\":{\"ContainerState\":{\"type\":\"object\",\"properties\":{\"status\":{\"type\":\"string\",\"enum\":[\"healthy\",\"running\",\"stopped\",\"unknown\"]},\"lastChange\":{\"type\":\"integer\",\"description\":\"Unix timestamp (ms) of the last state transition.\"}}},\"AdminStateResponse\":{\"type\":\"object\",\"properties\":{\"blobCron\":{\"$ref\":\"#/components/schemas/ContainerState\"},\"reprocessAll\":{\"$ref\":\"#/components/schemas/ContainerState\"}}},\"RunResponse\":{\"type\":\"object\",\"properties\":{\"started\":{\"type\":\"boolean\"},\"state\":{\"$ref\":\"#/components/schemas/ContainerState\"}}},\"JobResultResponse\":{\"type\":\"object\",\"properties\":{\"status\":{\"type\":\"string\",\"enum\":[\"success\",\"error\",\"idle\",\"no result yet\"]},\"message\":{\"type\":\"string\"},\"timestamp\":{\"type\":\"string\",\"format\":\"date-time\"}}},\"TestEnvResponse\":{\"type\":\"object\",\"description\":\"Boolean map of whether each env var is configured on the Worker.\",\"properties\":{\"UPLOAD_BLOB_API_URL\":{\"type\":\"boolean\"},\"UPLOAD_BLOB_API_TOKEN\":{\"type\":\"boolean\"},\"CLOUDFLARE_ACCOUNT_ID\":{\"type\":\"boolean\"},\"CLOUDFLARE_D1_DATABASE_ID\":{\"type\":\"boolean\"},\"CLOUDFLARE_D1_API_TOKEN\":{\"type\":\"boolean\"},\"CLOUDFLARE_AI_API_TOKEN\":{\"type\":\"boolean\"},\"BLOB_CRON_AI_MODEL\":{\"type\":\"boolean\"},\"CLOUDFLARE_AI_MODEL\":{\"type\":\"boolean\"},\"ROOT_SCAN_FOLDER\":{\"type\":\"boolean\"},\"INFISICAL_ENABLED\":{\"type\":\"boolean\"},\"INFISICAL_PROJECT_ID\":{\"type\":\"boolean\"},\"INFISICAL_ENVIRONMENT\":{\"type\":\"boolean\"},\"INFISICAL_CLIENT_ID\":{\"type\":\"boolean\"},\"INFISICAL_CLIENT_SECRET\":{\"type\":\"boolean\"}}},\"TestDbResponse\":{\"type\":\"object\",\"properties\":{\"ok\":{\"type\":\"boolean\"},\"d1_configured\":{\"type\":\"boolean\"},\"media_items_count\":{\"type\":\"integer\"},\"pending_notes_count\":{\"type\":\"integer\"}}},\"ServiceInfoResponse\":{\"type\":\"object\",\"properties\":{\"service\":{\"type\":\"string\"},\"endpoints\":{\"type\":\"array\",\"items\":{\"type\":\"string\"}}}}}},\"paths\":{\"/\":{\"get\":{\"summary\":\"Service info\",\"description\":\"Returns the service name and available endpoints.\",\"operationId\":\"serviceInfo\",\"responses\":{\"200\":{\"description\":\"Service info.\",\"content\":{\"application/json\":{\"schema\":{\"$ref\":\"#/components/schemas/ServiceInfoResponse\"}}}}}}},\"/admin/run\":{\"post\":{\"summary\":\"Trigger blob-cron job\",\"description\":\"Starts the blob-cron container on demand. Also runs on a cron every 15 minutes.\",\"operationId\":\"triggerRun\",\"security\":[{\"adminBearer\":[]}],\"responses\":{\"202\":{\"description\":\"Job started.\",\"content\":{\"application/json\":{\"schema\":{\"$ref\":\"#/components/schemas/RunResponse\"}}}},\"401\":{\"description\":\"Unauthorized.\"}}}},\"/admin/jobs/reprocess-all\":{\"post\":{\"summary\":\"Reprocess all transcribed media items\",\"description\":\"Starts the reprocess-all container with -reprocess-all to regenerate Markdown notes and overwrite notes_url for all transcribed items.\",\"operationId\":\"triggerReprocessAll\",\"security\":[{\"adminBearer\":[]}],\"responses\":{\"202\":{\"description\":\"Job started.\",\"content\":{\"application/json\":{\"schema\":{\"$ref\":\"#/components/schemas/RunResponse\"}}}},\"401\":{\"description\":\"Unauthorized.\"}}}},\"/admin/state\":{\"get\":{\"summary\":\"Container state\",\"description\":\"Returns the current state of the blob-cron and reprocess-all containers.\",\"operationId\":\"getState\",\"security\":[{\"adminBearer\":[]}],\"responses\":{\"200\":{\"description\":\"Container states.\",\"content\":{\"application/json\":{\"schema\":{\"$ref\":\"#/components/schemas/AdminStateResponse\"}}}},\"401\":{\"description\":\"Unauthorized.\"}}}},\"/admin/test-env\":{\"get\":{\"summary\":\"Check Worker env vars\",\"description\":\"Returns a boolean map of whether each required and Infisical environment variable is set on the Worker.\",\"operationId\":\"testEnv\",\"security\":[{\"adminBearer\":[]}],\"responses\":{\"200\":{\"description\":\"Env var presence map.\",\"content\":{\"application/json\":{\"schema\":{\"$ref\":\"#/components/schemas/TestEnvResponse\"}}}},\"401\":{\"description\":\"Unauthorized.\"}}}},\"/admin/test-db\":{\"get\":{\"summary\":\"Test database connectivity\",\"description\":\"Connects to Cloudflare D1 and returns total media_items count and pending notes_url count.\",\"operationId\":\"testDb\",\"security\":[{\"adminBearer\":[]}],\"responses\":{\"200\":{\"description\":\"DB connectivity result.\",\"content\":{\"application/json\":{\"schema\":{\"$ref\":\"#/components/schemas/TestDbResponse\"}}}},\"401\":{\"description\":\"Unauthorized.\"}}}},\"/admin/job-result\":{\"get\":{\"summary\":\"Last job result\",\"description\":\"Returns the status and message from the most recent container run. Stored in Durable Object SQLite.\",\"operationId\":\"getJobResult\",\"security\":[{\"adminBearer\":[]}],\"responses\":{\"200\":{\"description\":\"Last job result.\",\"content\":{\"application/json\":{\"schema\":{\"$ref\":\"#/components/schemas/JobResultResponse\"}}}},\"401\":{\"description\":\"Unauthorized.\"}}}},\"/admin/logs\":{\"get\":{\"summary\":\"Container raw logs\",\"description\":\"Returns the full stdout/stderr buffer from the container since its last start. Pass ?job=reprocess-all for the reprocess container.\",\"operationId\":\"getLogs\",\"security\":[{\"adminBearer\":[]}],\"parameters\":[{\"name\":\"job\",\"in\":\"query\",\"required\":false,\"description\":\"Set to 'reprocess-all' to inspect the reprocess container logs.\",\"schema\":{\"type\":\"string\",\"enum\":[\"blob-cron\",\"reprocess-all\"]}}],\"responses\":{\"200\":{\"description\":\"Raw container log output as plain text.\",\"content\":{\"text/plain\":{\"schema\":{\"type\":\"string\"}}}},\"401\":{\"description\":\"Unauthorized.\"}}}},\"/docs\":{\"get\":{\"summary\":\"Swagger UI\",\"description\":\"Interactive API documentation.\",\"operationId\":\"swaggerUI\",\"responses\":{\"200\":{\"description\":\"HTML Swagger UI page.\"}}}},\"/docs/openapi.json\":{\"get\":{\"summary\":\"OpenAPI spec\",\"description\":\"OpenAPI 3.1 specification for this API.\",\"operationId\":\"openapiSpec\",\"responses\":{\"200\":{\"description\":\"OpenAPI JSON spec.\",\"content\":{\"application/json\":{\"schema\":{\"type\":\"object\"}}}}}}}}}";

const INSTANCE_NAME = "blob-cron";
const REPROCESS_INSTANCE_NAME = "blob-cron-reprocess-all";

function compactEnvVars(values) {
  return Object.fromEntries(
    Object.entries(values).filter(([, value]) => value !== undefined && value !== null && value !== ""),
  );
}

function buildBlobCronEnv(env) {
  return compactEnvVars({
    UPLOAD_BLOB_API_URL: env.UPLOAD_BLOB_API_URL,
    UPLOAD_BLOB_API_TOKEN: env.UPLOAD_BLOB_API_TOKEN,
    CLOUDFLARE_ACCOUNT_ID: env.CLOUDFLARE_ACCOUNT_ID,
    CLOUDFLARE_D1_DATABASE_ID: env.CLOUDFLARE_D1_DATABASE_ID,
    CLOUDFLARE_D1_API_TOKEN: env.CLOUDFLARE_D1_API_TOKEN,
    CLOUDFLARE_AI_API_TOKEN: env.CLOUDFLARE_AI_API_TOKEN,
    BLOB_CRON_AI_MODEL: env.BLOB_CRON_AI_MODEL,
    CLOUDFLARE_AI_MODEL: env.CLOUDFLARE_AI_MODEL,
    ROOT_SCAN_FOLDER: env.ROOT_SCAN_FOLDER,
    INFISICAL_ENABLED: env.INFISICAL_ENABLED,
    INFISICAL_PROJECT_ID: env.INFISICAL_PROJECT_ID,
    INFISICAL_ENVIRONMENT: env.INFISICAL_ENVIRONMENT,
    INFISICAL_SITE_URL: env.INFISICAL_SITE_URL,
    INFISICAL_CLIENT_ID: env.INFISICAL_CLIENT_ID,
    INFISICAL_CLIENT_SECRET: env.INFISICAL_CLIENT_SECRET,
    INFISICAL_UNIVERSAL_AUTH_CLIENT_ID: env.INFISICAL_UNIVERSAL_AUTH_CLIENT_ID,
    INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET: env.INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET,
    JOB_CALLBACK_URL: "https://blob-cron-worker.njmalaza.workers.dev/admin/job-result",
    JOB_CALLBACK_TOKEN: env.BLOB_CRON_ADMIN_TOKEN,
  });
}

async function requireAdmin(request, env) {
  const expected = env.BLOB_CRON_ADMIN_TOKEN;
  if (!expected) {
    return new Response("BLOB_CRON_ADMIN_TOKEN is not configured.", { status: 503 });
  }
  if (request.headers.get("authorization") !== `Bearer ${expected}`) {
    return new Response("Unauthorized", { status: 401 });
  }
  return null;
}

function getBlobCronContainer(env) {
  return getContainer(env.BLOB_CRON_CONTAINER, INSTANCE_NAME);
}

function getReprocessContainer(env) {
  return getContainer(env.BLOB_CRON_CONTAINER, REPROCESS_INSTANCE_NAME);
}

function logJobResult(bodyText) {
  try {
    const payload = JSON.parse(bodyText);
    const status = payload?.status ?? "unknown";
    const message = payload?.message ?? "";
    console.log(`blob-cron job result [${status}]${message ? ` ${message}` : ""}`);
  } catch {
    console.log(`blob-cron job result ${bodyText}`);
  }
}

async function sendDiscordFailureAlert(env, bodyText) {
  const webhookURL = env.DISCORD_WEBHOOK_URL;
  if (!webhookURL) {
    return;
  }

  let payload;
  try {
    payload = JSON.parse(bodyText);
  } catch {
    payload = { status: "unknown", message: bodyText };
  }

  if (payload?.status !== "error") {
    return;
  }

  const contentLines = [
    "blob-cron job failure",
    `status: ${payload.status ?? "unknown"}`,
    `message: ${String(payload.message ?? "(no message)")}`,
  ];

  const maxChars = 1900;
  let content = contentLines.join("\n");
  if (content.length > maxChars) {
    content = content.slice(0, maxChars - 3) + "...";
  }

  try {
    await fetch(webhookURL, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ content }),
    });
  } catch (error) {
    console.log("Failed to send Discord failure alert", {
      error: error instanceof Error ? error.message : String(error),
    });
  }
}

async function startBlobCron(env, args = []) {
  const isReprocess = args.includes("-reprocess-all") || args.includes("--reprocess-all");
  const container = isReprocess ? getReprocessContainer(env) : getBlobCronContainer(env);
  console.log(
    `Starting blob-cron container "${isReprocess ? REPROCESS_INSTANCE_NAME : INSTANCE_NAME}"` +
      (args.length ? ` with args: ${args.join(" ")}` : ""),
  );
  await container.start({
    entrypoint: ["/app/entrypoint.sh", ...args],
    envVars: buildBlobCronEnv(env),
  });
  return container;
}

async function safeState(container) {
  try {
    return await container.getState();
  } catch (error) {
    return { status: "unknown", error: error instanceof Error ? error.message : String(error) };
  }
}

async function queryD1(env, sql, params = []) {
  const response = await fetch(
    `https://api.cloudflare.com/client/v4/accounts/${env.CLOUDFLARE_ACCOUNT_ID}/d1/database/${env.CLOUDFLARE_D1_DATABASE_ID}/query`,
    {
      method: "POST",
      headers: {
        "content-type": "application/json",
        authorization: `Bearer ${env.CLOUDFLARE_D1_API_TOKEN}`,
      },
      body: JSON.stringify({ sql, params }),
    },
  );
  const data = await response.json();
  if (!response.ok || !data?.success) {
    const errors = (data?.errors ?? []).map((e) => e.message).filter(Boolean).join("; ");
    throw new Error(errors || `D1 query failed with HTTP ${response.status}`);
  }
  return data.result?.[0]?.results ?? [];
}

export class BlobCronContainer extends Container {
  sleepAfter = "5m";

  onStart() {
    console.log("blob-cron container started");
  }

  onStop({ exitCode, reason }) {
    console.log("blob-cron container stopped", { exitCode, reason });
  }

  // Store/retrieve the last job result in Durable Object persistent storage.
  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname === "/result" && request.method === "POST") {
      const body = await request.json();
      await this.ctx.storage.put("lastJobResult", { ...body, timestamp: new Date().toISOString() });
      return new Response("ok", { status: 200 });
    }
    if (url.pathname === "/result" && request.method === "GET") {
      const result = await this.ctx.storage.get("lastJobResult");
      return Response.json(result ?? { status: "no result yet" });
    }
    return super.fetch(request);
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/docs/openapi.json") {
      return new Response(OPENAPI_SPEC, { headers: { "content-type": "application/json; charset=utf-8" } });
    }

    if (url.pathname === "/docs" || url.pathname === "/docs/") {
      return new Response(
        `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>blob-cron API Docs</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css" />
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({ url: "/docs/openapi.json", dom_id: "#swagger-ui", presets: [SwaggerUIBundle.presets.apis, SwaggerUIBundle.SwaggerUIStandalonePreset] });
  </script>
</body>
</html>`,
        { headers: { "content-type": "text/html; charset=utf-8" } },
      );
    }

    if (url.pathname === "/") {
      return Response.json({
        service: "blob-cron-worker",
        endpoints: [
          "GET /docs", "GET /docs/openapi.json",
          "POST /admin/run", "POST /admin/jobs/reprocess-all",
          "GET /admin/state", "GET /admin/job-result", "GET /admin/logs",
          "GET /admin/test-env", "GET /admin/test-db",
        ],
      });
    }

    // Receives status callbacks from the container — stored in DO storage.
    if (url.pathname === "/admin/job-result" && request.method === "POST") {
      const unauthorized = await requireAdmin(request, env);
      if (unauthorized) return unauthorized;
      const body = await request.text();
      logJobResult(body);
      await sendDiscordFailureAlert(env, body);
      return getBlobCronContainer(env).fetch(
        new Request("http://do/result", { method: "POST", body, headers: { "content-type": "application/json" } }),
      );
    }

    if (url.pathname === "/admin/job-result" && request.method === "GET") {
      const unauthorized = await requireAdmin(request, env);
      if (unauthorized) return unauthorized;
      return getBlobCronContainer(env).fetch(new Request("http://do/result", { method: "GET" }));
    }

    if (url.pathname === "/admin/run" && request.method === "POST") {
      const unauthorized = await requireAdmin(request, env);
      if (unauthorized) return unauthorized;
      const container = await startBlobCron(env);
      return Response.json({ started: true, state: await safeState(container) }, { status: 202 });
    }

    if (url.pathname === "/admin/jobs/reprocess-all" && request.method === "POST") {
      const unauthorized = await requireAdmin(request, env);
      if (unauthorized) return unauthorized;
      const container = await startBlobCron(env, ["-reprocess-all"]);
      return Response.json({ started: true, state: await safeState(container) }, { status: 202 });
    }

    if (url.pathname === "/admin/state" && request.method === "GET") {
      const unauthorized = await requireAdmin(request, env);
      if (unauthorized) return unauthorized;
      return Response.json({
        blobCron: await safeState(getBlobCronContainer(env)),
        reprocessAll: await safeState(getReprocessContainer(env)),
      });
    }

    if (url.pathname === "/admin/test-env" && request.method === "GET") {
      const unauthorized = await requireAdmin(request, env);
      if (unauthorized) return unauthorized;
      return Response.json({
        UPLOAD_BLOB_API_URL: Boolean(env.UPLOAD_BLOB_API_URL),
        UPLOAD_BLOB_API_TOKEN: Boolean(env.UPLOAD_BLOB_API_TOKEN),
        CLOUDFLARE_ACCOUNT_ID: Boolean(env.CLOUDFLARE_ACCOUNT_ID),
        CLOUDFLARE_D1_DATABASE_ID: Boolean(env.CLOUDFLARE_D1_DATABASE_ID),
        CLOUDFLARE_D1_API_TOKEN: Boolean(env.CLOUDFLARE_D1_API_TOKEN),
        CLOUDFLARE_AI_API_TOKEN: Boolean(env.CLOUDFLARE_AI_API_TOKEN),
        BLOB_CRON_AI_MODEL: Boolean(env.BLOB_CRON_AI_MODEL),
        CLOUDFLARE_AI_MODEL: Boolean(env.CLOUDFLARE_AI_MODEL),
        ROOT_SCAN_FOLDER: Boolean(env.ROOT_SCAN_FOLDER),
        INFISICAL_ENABLED: Boolean(env.INFISICAL_ENABLED),
        INFISICAL_PROJECT_ID: Boolean(env.INFISICAL_PROJECT_ID),
        INFISICAL_ENVIRONMENT: Boolean(env.INFISICAL_ENVIRONMENT),
        INFISICAL_CLIENT_ID: Boolean(env.INFISICAL_CLIENT_ID || env.INFISICAL_UNIVERSAL_AUTH_CLIENT_ID),
        INFISICAL_CLIENT_SECRET: Boolean(env.INFISICAL_CLIENT_SECRET || env.INFISICAL_UNIVERSAL_AUTH_CLIENT_SECRET),
      });
    }

    if (url.pathname === "/admin/test-db" && request.method === "GET") {
      const unauthorized = await requireAdmin(request, env);
      if (unauthorized) return unauthorized;
      const d1Configured = Boolean(
        env.CLOUDFLARE_ACCOUNT_ID && env.CLOUDFLARE_D1_DATABASE_ID && env.CLOUDFLARE_D1_API_TOKEN,
      );
      if (!d1Configured) {
        return Response.json(
          { ok: false, d1_configured: false, error: "D1 credentials are not set on Worker env" },
          { status: 503 },
        );
      }
      try {
        const rows = await queryD1(
          env,
          `SELECT
             COUNT(*) AS media_items_count,
             SUM(CASE WHEN deleted_at IS NULL AND transcript_url IS NOT NULL AND notes_url IS NULL THEN 1 ELSE 0 END) AS pending_notes_count
           FROM media_items;`,
        );
        const row = rows[0] ?? {};
        return Response.json({
          ok: true,
          d1_configured: true,
          media_items_count: Number(row.media_items_count ?? 0),
          pending_notes_count: Number(row.pending_notes_count ?? 0),
        });
      } catch (error) {
        return Response.json(
          {
            ok: false,
            d1_configured: true,
            error: error instanceof Error ? error.message : String(error),
          },
          { status: 500 },
        );
      }
    }

    if (url.pathname === "/admin/logs" && request.method === "GET") {
      const unauthorized = await requireAdmin(request, env);
      if (unauthorized) return unauthorized;
      const job = url.searchParams.get("job");
      const container = job === "reprocess-all" ? getReprocessContainer(env) : getBlobCronContainer(env);
      try {
        const logs = await container.getLogs();
        return new Response(logs ?? "(no logs)", { headers: { "content-type": "text/plain; charset=utf-8" } });
      } catch (error) {
        const state = await safeState(container);
        return Response.json(
          {
            error: "Failed to read container logs",
            details: error instanceof Error ? error.message : String(error),
            state,
          },
          { status: 503 },
        );
      }
    }

    return new Response("Not found", { status: 404 });
  },

  async scheduled(_controller, env) {
    console.log("Cron trigger received for blob-cron job");
    await startBlobCron(env);
  },
};
