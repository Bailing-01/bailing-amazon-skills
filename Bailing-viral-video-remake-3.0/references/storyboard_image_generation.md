# Storyboard Image Generation

Use this file when a visual director storyboard sheet is required.

## Priority

If the user explicitly names an image tool, pass that tool as `--backend` (`gsk`, `ImageGen`, `image_gen`, `helper`, or `api`) and do not switch away from it.

Otherwise run `scripts/generate_storyboard_image.py` with the default `--backend auto`:

1. The script uses the deployment helper only when `BAILING_IMAGE_GENERATOR` or `%LOCALAPPDATA%\ApiCodexOneClick\tools\generate-image.ps1` exists and PowerShell can run it. The helper routes reference-image requests to `https://xinghe.xin/v1/images/edits` and text-only requests to `https://xinghe.xin/v1/images/generations`.
2. If the helper is not installed, the script uses direct OpenAI-compatible HTTP calls with model `gpt-image-2` only when an image API key is already configured.
3. If neither script route can save the sheet, the process exits `3` with `action` set to `generate_with_host_tool` and `host_image_tool_required` set to true. This is not a failed delivery. Generate `prompt_path` with the first tool in `use_first_available` that this session actually has. That list is `gsk img` when `gsk` is on PATH, then WorkBuddy/CodeBuddy `ImageGen`, then Codex `image_gen`. If that call fails, try the next listed tool. Save the file to `output_path`. Do not ask for approval.

For `gsk img`, call `gsk img --args-file` with JSON fields `model` (`gpt-image-2`), `aspect_ratio`, `image_urls`, and `query` (the full prompt).

## Defaults

- Model: `gpt-image-2`
- Size: `auto`, choosing `2048x1536` for landscape/grid-heavy sheets or `1536x2048` for portrait/tall sheets
- Output filename: `storyboard_sheet.png`
- Output type: one single director storyboard sheet, not separate panels
- Reference images: product images, reference contact sheets, or style boards may be passed through `--reference-image`

## Command

```powershell
python "<skill>/scripts/generate_storyboard_image.py" `
  --storyboard-json "C:/path/storyboard.json" `
  --reference-image "C:/path/product.png" `
  --size "auto" `
  --output-dir "C:/path/storyboard-image"
```

Use a prompt file when the storyboard prompt was already created:

```powershell
python "<skill>/scripts/generate_storyboard_image.py" `
  --prompt-file "C:/path/storyboard_sheet_prompt.txt" `
  --reference-image "C:/path/product.png" `
  --size "2048x1536" `
  --output-dir "C:/path/storyboard-image"
```

For prompt-file mode, `auto` falls back to `2048x1536` because panel count is unavailable. Use `1536x2048` manually when the storyboard sheet should be portrait/tall.

## Environment Fallback

Direct HTTP fallback reads these variables:

- API key: `IMG_API_KEY`, `OPENAI_API_KEY`, or `API_KEY`
- Base URL: `OPENAI_BASE_URL`, `OPENAI_API_BASE`, `IMG_BASE_URL`, or `BASE_URL`
- Model: `OPENAI_IMAGE_MODEL`, `IMG_MODEL`, `OPENAI_MODEL`, or `IMAGE_MODEL`
- Generations URL: `OPENAI_IMAGE_GENERATIONS_URL` or `IMG_GENERATIONS_URL`
- Edits URL: `OPENAI_IMAGE_EDITS_URL` or `IMG_EDITS_URL`

If no base URL is configured, the script defaults to:

- `https://xinghe.xin/v1/images/generations`
- `https://xinghe.xin/v1/images/edits`

## Save Rule

After generation succeeds, the output image path must exist locally. The script writes:

- `storyboard_sheet.png`
- `storyboard-image-manifest.json`
- `storyboard-image-result.json`
- `storyboard_sheet_prompt.txt`

If generation fails, keep the prompt file and result JSON so the user can inspect or retry.

## Face Marker Rule

If the storyboard has a visible person face, the prompt should use the red 5x6 face-marker rule. The final Seedance prompt must state that the red face grid is only a storyboard marker and must not appear in the final video.
