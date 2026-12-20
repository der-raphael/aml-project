# Manual traffic sign annotation guidelines

Review the whole original image, zooming into distant or cluttered areas. Do not look at detector outputs while annotating. Annotate location and facing only; exact traffic sign classes and text transcription are not required.

| Include | Exclude |
|---|---|
| Regulatory signs, including supplementary plates | Traffic lights and signals |
| Warning signs | Road surface markings |
| Road direction and information signs, including street-name signs and overhead road signs | Commercial advertisements and shop signs |
| Temporary traffic signs, including roadworks signs | Vehicle registration plates and other non-traffic signs |

- Draw one tight box per visible sign panel, not per pole or gantry. Box separate stacked panels separately. Exclude mounting hardware, poles and surrounding context. For occluded or truncated signs, box the visible extent only and clip to the image boundary.
- Use **Front** when the sign face is visible, including oblique views; use **Rear** for recognizable sign backs. If orientation cannot be determined, use **Uncertain** facing. Check **Uncertain object** when you reasonably suspect a sign but cannot confirm it, or when its visible boundary is ambiguous. Do not label arbitrary specks or obvious exclusions. Uncertain facing automatically sets the uncertainty flag.
- Annotate recognizable small signs even if unreadable. There is no minimum crop size in this round; original-pixel box sizes will inform that decision later.
- When a fully reviewed image has any recorded box, choose **Reviewed — boxes recorded**, even for rear-only or uncertain-only images. This status does not assert that the image contains an eligible front-facing sign; the box labels distinguish these cases.
- Choose **Reviewed — no signs** only after inspecting the whole image and finding no eligible or separately recordable objects. Leave incomplete images **Unreviewed / draft**, even if some boxes are already saved. An empty box list alone does not mean negative.
