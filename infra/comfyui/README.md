# ComfyUI + `chflame163/ComfyUI_CatVTON_Wrapper` Bridge

This directory integrates the workflow tooling from `catvton_anywear_integration` for connecting VestiAI to an external **ComfyUI** instance running [`chflame163/ComfyUI_CatVTON_Wrapper`](https://github.com/chflame163/ComfyUI_CatVTON_Wrapper).

## Files
- `workflows/catvton_api.json` — Default API-format workflow (`LoadImage` + `LoadImageMask` + `CatVTONWrapper` + `SaveImage`)
- `workflows/catvton_automask_api.json` — Alternate API workflow using `LayerMask: HumanPartsUltra` for internal ComfyUI auto-masking
- `workflows/node_map.json` — Maps `person_image`, `garment_image`, optional `mask_image`, `mask_grow`, `precision`, `seed`, `steps`, and `cfg` to ComfyUI node IDs
- `tools/list_workflow_nodes.py` — Prints node IDs and input names for any exported Dev-Mode ComfyUI API workflow JSON
- `scripts/install_catvton.ps1` — Installs `ComfyUI_CatVTON_Wrapper` into an existing ComfyUI installation

## Using a Custom Exported Workflow
1. In ComfyUI, open Dev Mode and export your working graph using **Save (API Format)**.
2. Overwrite `infra/comfyui/workflows/catvton_api.json`.
3. Inspect node IDs: `python infra/comfyui/tools/list_workflow_nodes.py`
4. Update `infra/comfyui/workflows/node_map.json` (omit `mask_image` if your workflow uses `HumanPartsUltra` / automatic ComfyUI masking).
5. Connect your tunneled ComfyUI URL (`https://....trycloudflare.com`) directly in **VestiAI Studio → Connect CatVTON GPU**.
