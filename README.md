# VestiAI

Editorial virtual try-on platform powered exclusively by **[`franciszzj/Leffa`](https://github.com/franciszzj/Leffa)** (*Learning Flow Fields in Attention*) running on external Kaggle / Google Colab GPUs over a Cloudflare Tunnel.

## Highlights

- **Single Unified Model**: `franciszzj/Leffa` (`virtual_tryon.pth` VITON-HD for upper body + `virtual_tryon_dc.pth` DressCode for dresses & lower body) with DensePose + HumanParsing + OpenPose conditioning.
- **Zero-Cost GPU Execution**: Launch `infra/leffa/kaggle_leffa_cell.py` (or `infra/leffa/VestiAI_Leffa_GPU.ipynb`) on Kaggle T4 x2 or Google Colab T4.
- **Masking & Tuning**: Automatic agnostic category masking by default, plus optional custom PNG mask upload (`POST /api/v1/uploads/mask`), `leffa_model_type` (`auto` / `viton_hd` / `dress_code`), `ref_acceleration`, `repaint`, `preprocess_garment`, `steps`, `scale`, and `seed`.

## Local Development

### 1. Backend (`apps/api`)
```powershell
Push-Location apps\api
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend (`apps/web`)
```powershell
Push-Location apps\web
npm.cmd run dev -- -p 3000 -H 127.0.0.1
```

### 3. Connect External Leffa GPU
1. Run `infra/leffa/kaggle_leffa_cell.py` in a Kaggle or Google Colab GPU cell.
2. Open `http://127.0.0.1:3000/studio`, click **Connect Leffa GPU**, and paste the printed Tunnel URL and Worker Token.
