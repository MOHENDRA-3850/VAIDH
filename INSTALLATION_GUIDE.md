# VAIDH — Installation Guide (Windows 11, Local CPU)

This guide reproduces the Stage 01 environment cleanly without modifying system Python or requiring paid APIs or a local GPU.

---

## 1. Prerequisites
- **OS:** Windows 10/11 (64-bit)
- **Python:** **Python 3.12.x** (verified with `Python 3.12.1`; do **not** use system Python globally)
- **Disk:** ~5–6 GB free for `.venv`, CPU PyTorch, and later pretrained models (~294 GiB free on target machine)
- **RAM:** 16 GB recommended (close heavy browser tabs before running training or Streamlit)
- **Git:** Installed (`C:\Program Files\Git\cmd\git.exe`)

---

## 2. Create and Activate `.venv` (Python 3.12)

From inside `VAIDH PROJECT`:

```powershell
& "C:\Users\mohen\AppData\Local\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version   # Expected: Python 3.12.1
python -m pip install --upgrade pip
```

*(If PowerShell blocks script activation, run `.\.venv\Scripts\python.exe` directly instead of changing global execution policies.)*

---

## 3. Install Python Dependencies (CPU-Only PyTorch)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
```

To reproduce the exact frozen Stage 01 versions:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt --extra-index-url https://download.pytorch.org/whl/cpu
```

*(Note: Pretrained Hugging Face models are intentionally **not** downloaded during Stage 01.)*

---

## 4. Install Tesseract OCR (`eng` + `hin`) — **Manual Step Required**

Tesseract was **not** detected on this machine during Stage 01. Install it manually (administrator privileges may be required):

### Option A — UB Mannheim Windows Installer (Recommended)
1. Download the 64-bit installer from: `https://github.com/UB-Mannheim/tesseract/wiki`
2. Run the installer (default path: `C:\Program Files\Tesseract-OCR\`).
3. **Important:** During installation, expand **Additional language data (download)** and check **Hindi (`hin`)** (English `eng` is included by default).
4. Finish installation and optionally add `C:\Program Files\Tesseract-OCR` to your User `PATH`.

### Option B — `winget` (Requires network + admin confirmation)
```powershell
winget install --id UB-Mannheim.TesseractOCR -e
```
If Hindi (`hin.traineddata`) is not included automatically by `winget`:
1. Download `hin.traineddata` from `https://github.com/tesseract-ocr/tessdata_fast/raw/main/hin.traineddata`
2. Copy it into `C:\Program Files\Tesseract-OCR\tessdata\hin.traineddata`.

### Option C — Custom Path Without Modifying PATH
Set the environment variable before running VAIDH:
```powershell
$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
```

### Verify Tesseract + English & Hindi
```powershell
tesseract --version
tesseract --list-langs
```
Confirm both **`eng`** and **`hin`** appear in the list, or run:
```powershell
.\.venv\Scripts\python.exe -c "from vaidh.ingestion.ocr_config import inspect_tesseract; print(inspect_tesseract())"
```

---

## 5. Point VAIDH to the Read-Only Assignment Pack

By default, `configs/settings.py` checks `./Applied_AI_Student_Pack`, `./data/Applied_AI_Student_Pack`, and the extracted Stage 00 scratch location. To override explicitly:

```powershell
$env:VAIDH_DATA_ROOT = "C:\path\to\Applied_AI_Student_Pack"
```

Never modify files inside `Applied_AI_Student_Pack`.

---

## 6. Run Stage 01 Verification Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
