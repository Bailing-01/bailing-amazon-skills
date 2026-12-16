# Generation Tools

Read this file for direct image generation. Unless the user explicitly asks for prompts only, do not stop at a prompt pack.

## Priority

If the user explicitly names an image tool, use that tool only.

Otherwise use the first tool that can save the file. Do not ask for approval when an earlier tool is missing or its call fails. If `gsk img` is on PATH but the call fails or cannot save the file, continue with this session's `ImageGen` or `image_gen` without asking. Only deliver the prompt pack if every route, including the session image tool, has failed.

1. The deployment helper, only when the helper file exists and PowerShell can run it. Resolve `BAILING_IMAGE_GENERATOR` first, then `%LOCALAPPDATA%\ApiCodexOneClick\tools\generate-image.ps1`. If neither file exists, or PowerShell is not installed, skip this route without calling it. Do not ask the user for an API key. When this route is selected, the helper owns the endpoint, model, key selection, request shape, output saving, and Markdown preview. It routes reference-image requests to `https://__BAILING_DOMAIN_KEEP__/v1/images/edits` and text-only requests to `https://__BAILING_DOMAIN_KEEP__/v1/images/generations`, using model `gpt-image-2`.
2. `gsk img` + gpt-image-2, when the `gsk` command is on PATH. Call once per image with `--args-file` JSON (`model`, `aspect_ratio`, `image_urls`, and the full prompt `query`). If `gsk img` is on PATH but the call fails or cannot save the file, continue with this session's `ImageGen` or `image_gen` without asking.
3. The image tool built into this session: WorkBuddy/CodeBuddy `ImageGen`, or Codex `image_gen`. Call it when the helper is not installed, when `gsk` is not on PATH, and when `gsk` is on PATH but `gsk img` fails or cannot save the file. If `gsk img` is on PATH but the call fails or cannot save the file, continue with this session's `ImageGen` or `image_gen` without asking. A missing Windows helper is not a reason to wait.
4. An OpenAI-compatible HTTP image API, only when `IMG_API_KEY`, `OPENAI_API_KEY`, or `API_KEY` is already configured.

Default scene-image size is square `1:1`; use size `1024x1024` unless the user specifies another size.

Final images must be generated directly by `gsk img`, `ImageGen`, `image_gen`, the helper, or the configured HTTP API. Do not use local scripts to stitch, composite, replace backgrounds, overlay final text, or create placeholder images.

## Helper Command

Resolve the helper at runtime:

```powershell
$helper = $env:BAILING_IMAGE_GENERATOR
if (-not $helper) { $helper = Join-Path $env:LOCALAPPDATA 'ApiCodexOneClick\tools\generate-image.ps1' }
```

For text-only generation:

```powershell
$promptFile = "<absolute prompt file path>"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $helper `
  -PromptFile $promptFile `
  -OutputDir "<absolute output directory>" `
  -Size "1024x1024" `
  -FileName "scene-01.png"
```

For product or style reference images, join every reference path with semicolons and pass the joined string to `-ReferenceImage`. Do not pass a PowerShell array or comma-separated list directly.

```powershell
$promptFile = "<absolute prompt file path>"
$referenceImages = @("C:\path\to\product-front.png", "C:\path\to\style-reference.png")
$referenceImageArg = ($referenceImages -join ';')
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $helper `
  -PromptFile $promptFile `
  -ReferenceImage $referenceImageArg `
  -OutputDir "<absolute output directory>" `
  -Size "1024x1024" `
  -FileName "scene-01.png"
```

## Multi-Image Calls

For `gsk img`, `ImageGen`, and `image_gen`, make one generation call per image and save each file. The PowerShell jobs below apply only when the selected route is the deployment helper.

For more than one helper image, use staggered concurrency:

- Create one prompt file and one output filename per image.
- Submit the first helper call as a background job.
- Wait 3 seconds.
- Submit the next helper call without waiting for the first output file.
- After all jobs are submitted, wait for all jobs, collect helper output, and verify saved files.
- If staggered concurrency fails, times out, or rate limits, retry failed images one by one with the same helper arguments.

## Save And Deliver

- After every successful generation, confirm the local file exists.
- The final response must list the local path for each image and show Markdown previews when supported.
- If helper output returns a URL or base64 data instead of a path, save it to the local output directory before delivery.
- Only deliver the prompt pack if every route, including the session image tool, has failed. Explain the failure reasons where available and state that images were not generated. Do not invent image files. A failed `gsk img` call is not enough to stop at the prompt pack.

## No Automatic Regeneration

- Once generation succeeds and files are saved, proceed to delivery.
- Do not automatically rewrite prompts or regenerate because of text errors, weak design, product drift, imperfect dimensions, or repeated composition.
- If potential issues are noticed, list them only as optional review items. Regenerate only when the user explicitly asks to redo, fix, replace, or regenerate specific images.
