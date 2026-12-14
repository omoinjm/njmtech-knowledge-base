from njm_blob_cron.processing.base import FileProcessor
from njm_blob_cron.config import (
    get_cloudflare_account_id,
    get_cloudflare_ai_api_token,
    get_cloudflare_ai_model,
)
from njm_blob_cron.blob_storage.base import BlobStorage
import httpx
import os

MAX_TRANSCRIPT_CHARS = 32000


class MarkdownTransformer(FileProcessor):
    """
    Concrete implementation of FileProcessor that uses Cloudflare Workers AI
    to transform raw text into a structured Markdown document.
    """

    def __init__(self, blob_storage: BlobStorage):
        self.blob_storage = blob_storage
        self.account_id = get_cloudflare_account_id()
        self.api_token = get_cloudflare_ai_api_token()
        self.model_id = get_cloudflare_ai_model()

    def _build_prompt(self, text: str) -> str:
        """Builds the prompt for the AI model."""
        truncated_text = text
        if len(text) > MAX_TRANSCRIPT_CHARS:
            truncated_text = f"{text[:MAX_TRANSCRIPT_CHARS]}\n\n[Transcript truncated due to length]"

        instructions = [
            "Read the provided transcript carefully.",
            "Remove all filler words (um, ah, like) and repetitive speech.",
            "Organize the content into a logical hierarchy using ## Summary at the top, followed by ## Key Moments (with timestamps when present), ## Key Points, and ## Action Items at the bottom.",
            "Use bullet points for lists and bold text for key terms or deadlines.",
            "Ensure the output is a valid .md file format.",
            "Do not include the prompt in the response.",
            "Only return the markdown.",
        ]

        prompt = (
            "You are an expert technical writer who specializes in converting "
            "messy transcripts into clean, structured Markdown documentation.\n\n"
            f"{' '.join(instructions)}\n\n"
            f"Please convert this transcript into a Markdown document:\n\n{truncated_text}"
        )
        return prompt

    async def _run_ai(self, prompt: str) -> str:
        """Calls Cloudflare Workers AI's REST API and returns the model's text response."""
        account_id = self.account_id or get_cloudflare_account_id()
        api_token = self.api_token or get_cloudflare_ai_api_token()
        model_id = self.model_id or get_cloudflare_ai_model()

        if not account_id or not api_token:
            raise RuntimeError("Missing CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_AI_API_TOKEN")

        url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model_id}"
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                url,
                json={"messages": [{"role": "user", "content": prompt}]},
                headers={"Authorization": f"Bearer {api_token}"},
            )
        data = response.json()

        if response.status_code != 200 or not data.get("success"):
            errors = data.get("errors") or []
            message = "; ".join(e.get("message", "") for e in errors) or f"HTTP {response.status_code}"
            raise RuntimeError(f"Workers AI request failed: {message}")

        text = (data.get("result") or {}).get("response")
        if not text or not str(text).strip():
            raise RuntimeError("Workers AI returned an empty response")
        return str(text)

    async def process(self, file_content: str, source_pathname: str) -> str:
        """
        Transforms the given text content into Markdown and saves it back to blob storage.
        """
        model_id = self.model_id or get_cloudflare_ai_model()
        prompt = self._build_prompt(file_content)

        print(f"Transforming '{source_pathname}' using model '{model_id}'...")

        try:
            markdown_content = await self._run_ai(prompt)

            # Strip markdown code blocks if the model wrapped the response
            if markdown_content.startswith("```markdown"):
                markdown_content = markdown_content.removeprefix("```markdown")
                if markdown_content.endswith("```"):
                    markdown_content = markdown_content.removesuffix("```")
            elif markdown_content.startswith("```"):
                markdown_content = markdown_content.removeprefix("```")
                if markdown_content.endswith("```"):
                    markdown_content = markdown_content.removesuffix("```")
            
            markdown_content = markdown_content.strip()
            
            # Determine the output path
            base, _ = os.path.splitext(source_pathname)
            output_pathname = f"{base}.md"
            
            print(f"Saving transformed content to '{output_pathname}'...")
            
            # Upload the new markdown file
            upload_result = await self.blob_storage.upload(
                pathname=output_pathname,
                content=markdown_content.encode('utf-8')
            )
            
            notes_url = upload_result.get('url')
            print(f"Successfully transformed and saved '{output_pathname}'. URL: {notes_url}")
            return notes_url

        except Exception as e:
            print(f"Error during AI transformation for '{source_pathname}': {e}")
            raise
