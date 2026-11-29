# VestiAI — `franciszzj/Leffa` GPU Worker

VestiAI uses **[`franciszzj/Leffa`](https://github.com/franciszzj/Leffa)** (*Learning Flow Fields in Attention*) on Kaggle or Google Colab GPUs:
- **Models**: `virtual_tryon.pth` (`viton_hd` for upper-body garments) and `virtual_tryon_dc.pth` (`dress_code` for dresses and lower-body garments) from `franciszzj/Leffa` (public, ungated).
- **Conditioning & Masking**: Automatic DensePose + HumanParsing + OpenPose agnostic masking, plus optional custom mask PNG upload.
- **Lazy T4 VRAM Management**: Loads one UNet pair at a time (`~5 GB` FP16 VRAM) so Kaggle T4/P100 and Colab T4 GPUs never OOM.

## Quick Start (1-Cell Launcher)

1. **Kaggle**: Open a new notebook → **Notebook options** → **Accelerator: GPU T4 x2** → **Internet: On**.
   **Google Colab**: **Runtime → Change runtime type → T4 GPU**.
2. Copy all of [`kaggle_leffa_cell.py`](./kaggle_leffa_cell.py) into a single code cell and run it.
3. Copy the printed **Tunnel URL** (`https://....trycloudflare.com`) and **Worker Token** into VestiAI Studio → **Connect GPU**.

Or upload [`VestiAI_Leffa_GPU.ipynb`](./VestiAI_Leffa_GPU.ipynb) directly to Kaggle / Google Colab.
