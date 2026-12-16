# Generation Backend

Use this file before final image generation. `gsk img`, the Windows deployment helper, and HTTP are optional. The session's built-in image tool is enough to finish the image set.

## Route Priority

If the user explicitly names an image tool, use that tool only.

Otherwise use the first route that is actually available. Do not ask for approval when an earlier route is missing or its call fails. Record which route saved the file.

1. **`gsk img` + gpt-image-2, when `gsk` is on PATH.** Call once per final image with `--args-file` JSON (`model`, `aspect_ratio`, `image_urls`, and the full `query` from the Prompt Contract in `SKILL.md`). Do not send abstract style-only prompts.
2. **This session's built-in image tool.** WorkBuddy/CodeBuddy `ImageGen`, or Codex `image_gen`. Call it directly. Do not require `gsk`, PowerShell, or `generate-image.ps1` first.
3. **Bailing deployment helper, only when the helper file exists and PowerShell can run it.** Resolve `BAILING_IMAGE_GENERATOR`, then `%LOCALAPPDATA%\ApiCodexOneClick\tools\generate-image.ps1`. If neither file exists, skip this route.
4. **OpenAI-compatible HTTP, only when an image API key is already configured** (`IMG_API_KEY`, `OPENAI_API_KEY`, or `API_KEY`). A fixed-interface script from a related Bailing skill counts only when that script is present and configured.

A missing `gsk` binary, a missing Windows helper, or a missing PowerShell is not an error and does not need a second confirmation.

## Discovery

The PowerShell search below is only for the optional helper route. Do not delay `gsk img`, `ImageGen`, or `image_gen` while looking for it.

Search locally before using the helper route:

```powershell
Get-ChildItem -Recurse -File -Include *generate*.py,*generate*.js,*image*.py,*image*.js,*fallback-generation.md
```

Prioritize files whose names or parent folders indicate:

- `bailing`
- `deployment`
- `generate_image`
- `generate_batch`
- `fallback-generation`
- `image helper`

If a related skill provides `references/fallback-generation.md`, read it before using that route.

## Reference Image Argument Rule

When using a PowerShell deployment helper that accepts product images, reference images, competitor images, or style references through `-ReferenceImage`, always pass exactly one string argument:

```powershell
$referenceImages = @(
  "C:\path\to\product.jpg",
  "C:\path\to\style-reference.png"
)
$referenceImageArg = ($referenceImages -join ';')

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $helper `
  -PromptFile $promptFile `
  -ReferenceImage $referenceImageArg `
  -OutputDir $outputDir `
  -Size $size `
  -FileName $fileName
```

For a single reference image, still use the same pattern or pass the single path as one string. For text-only generation, omit `-ReferenceImage`.

Never pass a PowerShell array, comma-separated argument list, or splatted multi-value path list directly to `-ReferenceImage`. On some Windows/PowerShell versions, later paths can be mis-bound to following parameters such as `TimeoutSec`.

## Multi-Image Helper Calls

For the 21-image Amazon suite, when using a PowerShell deployment helper and more than one image is ready to generate, prefer staggered concurrency:

- Submit the first image as a background job.
- Wait 3 seconds.
- Submit the second image without waiting for the first image to finish or land on disk.
- Continue until every ready image is submitted.
- After submission, wait for all jobs, collect helper output, and verify saved files.
- If `Start-Job`, `Wait-Job`, or `Receive-Job` fails on the customer's computer, stop and clean up background jobs, then retry missing outputs one by one with the same helper arguments.

Each task must have its own prompt file, output folder, final filename, target size, and optional semicolon-joined `ReferenceImageArg`.

```powershell
$serialFallback = $false
$jobs = @()
try {
  foreach ($task in $imageTasks) {
    $jobs += Start-Job -ScriptBlock {
      param($helper, $promptFile, $referenceImageArg, $outputDir, $size, $fileName)
      if ($referenceImageArg) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $helper -PromptFile $promptFile -ReferenceImage $referenceImageArg -OutputDir $outputDir -Size $size -FileName $fileName
      } else {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $helper -PromptFile $promptFile -OutputDir $outputDir -Size $size -FileName $fileName
      }
    } -ArgumentList $helper, $task.PromptFile, $task.ReferenceImageArg, $task.OutputDir, $task.Size, $task.FileName
    Start-Sleep -Seconds 3
  }
  $jobs | Wait-Job | Out-Null
  $results = $jobs | Receive-Job -ErrorAction Stop
} catch {
  $serialFallback = $true
} finally {
  if ($jobs.Count -gt 0) {
    if ($serialFallback) { $jobs | Stop-Job -ErrorAction SilentlyContinue }
    $jobs | Remove-Job -Force -ErrorAction SilentlyContinue
  }
}
if ($serialFallback) {
  $results = @()
  foreach ($task in $imageTasks) {
    $outPath = Join-Path $task.OutputDir $task.FileName
    if (Test-Path -LiteralPath $outPath) { continue }
    if ($task.ReferenceImageArg) {
      $results += & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $helper -PromptFile $task.PromptFile -ReferenceImage $task.ReferenceImageArg -OutputDir $task.OutputDir -Size $task.Size -FileName $task.FileName
    } else {
      $results += & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $helper -PromptFile $task.PromptFile -OutputDir $task.OutputDir -Size $task.Size -FileName $task.FileName
    }
  }
}
```

For a single image, use the normal synchronous helper call.

## Backend Contract

For each generated asset, preserve:

- one image per call
- requested asset type and final role
- Product Master Description
- product consistency and physics locks
- marketplace language
- output file path

Do not use local stitching, collage assembly, or piece-by-piece compositing as a generation route. Generate each final image as one standalone image through the selected backend.

Do not write credentials into files. Use existing `.env`, environment variables, or the current tool configuration only.

## Fallback Rules

If `gsk img` is unavailable, fails, or cannot save the file, continue with the next available route in the priority list. Do not ask the user before using `ImageGen` or `image_gen`.

When more than one route was tried, record:

- attempted route
- failure reason at a high level, with no secrets
- final route used
