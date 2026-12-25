import { CategorizeResult } from "@/types/api";
import { env } from "./env";

const CATEGORIZATION_SYSTEM_PROMPT = `You are a content categorization assistant. Given a video transcript, return:
1. A concise, high-quality, and descriptive title for the video (max 80 chars).
2. A single primary category (1-3 words, e.g. "Business & Sales", "Technology", "Personal Development", "Entertainment", "Health & Fitness", "Education", "Finance", "Marketing")
3. Up to 6 specific tags (lowercase, no hashtags, 1-2 words each)

Respond ONLY with valid JSON in this exact format (no markdown, no explanation):
{"title":"<title>","category":"<category>","tags":["tag1","tag2","tag3"]}`;

const NON_TEXT_MODEL_MARKERS = [
  "whisper",
  "deepgram",
  "melotts",
  "flux",
  "stable-diffusion",
];

function isAllowedTranscriptUrl(value: string): boolean {
  if (/^data:/i.test(value) || /^blob:/i.test(value)) return true;

  try {
    const url = new URL(value);
    return url.origin === new URL(env.uploadBlobApiUrl).origin;
  } catch {
    return false;
  }
}

function parseCategorizationResponse(raw: unknown): CategorizeResult {
  let parsed: Partial<CategorizeResult>;

  if (typeof raw === "string") {
    const cleaned = raw
      .trim()
      .replace(/^```(?:json)?\s*/i, "")
      .replace(/\s*```$/i, "");
    parsed = JSON.parse(cleaned) as Partial<CategorizeResult>;
  } else if (raw && typeof raw === "object") {
    parsed = raw as Partial<CategorizeResult>;
  } else {
    throw new Error("Workers AI returned an invalid categorization response");
  }

  return {
    title: parsed.title ? String(parsed.title).slice(0, 100) : undefined,
    category: String(parsed.category ?? "Unknown").slice(0, 60),
    tags: Array.isArray(parsed.tags)
      ? parsed.tags.map((tag) => String(tag).toLowerCase()).slice(0, 6)
      : [],
  };
}

async function runCloudflareAI(transcript: string): Promise<CategorizeResult> {
  const accountId = env.cloudflareAccountId;
  const apiToken = env.cloudflareAiApiToken;
  const model = env.cloudflareAiModel;

  if (!accountId || !apiToken) {
    throw new Error("CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_AI_API_TOKEN is not set");
  }
  if (NON_TEXT_MODEL_MARKERS.some((marker) => model.toLowerCase().includes(marker))) {
    throw new Error(`Workers AI model '${model}' is not a text-generation model`);
  }

  const response = await fetch(
    `https://api.cloudflare.com/client/v4/accounts/${accountId}/ai/run/${model}`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        messages: [
          { role: "system", content: CATEGORIZATION_SYSTEM_PROMPT },
          { role: "user", content: `Transcript:\n${transcript}` },
        ],
      }),
      signal: AbortSignal.timeout(120_000),
    },
  );
  const payload = (await response.json()) as {
    success?: boolean;
    errors?: Array<{ message?: string }>;
    result?: { response?: unknown };
  };

  if (!response.ok || !payload.success) {
    const message = payload.errors?.map((error) => error.message).filter(Boolean).join("; ");
    throw new Error(`Workers AI request failed: ${message || `HTTP ${response.status}`}`);
  }

  const raw = payload.result?.response;
  if (raw == null || (typeof raw === "string" && !raw.trim())) {
    throw new Error("Workers AI returned an empty categorization response");
  }
  return parseCategorizationResponse(raw);
}

export async function categorizeTranscript(
  transcriptUrl: string
): Promise<CategorizeResult | null> {
  try {
    if (!isAllowedTranscriptUrl(transcriptUrl)) {
      throw new Error("Transcript URL is not an allowed local or upload-blob URL");
    }
    const response = await fetch(transcriptUrl);
    if (!response.ok) return null;

    return await categorizeTranscriptContent(await response.text());
  } catch (error) {
    console.error("[categorizeTranscript] Failed:", error);
    return null;
  }
}

export async function categorizeTranscriptContent(
  transcript: string
): Promise<CategorizeResult | null> {
  try {
    return await runCloudflareAI(transcript.slice(0, 4000));
  } catch (error) {
    console.error("[categorizeTranscriptContent] Failed:", error);
    return null;
  }
}
