# EclipseGammaAnalysis

3D gamma analysis of DICOM RT Dose files using PyMedPhys.

## Setup (Windows, VS Code)

Install Python 3.12, Git, VS Code and the Microsoft Python extension if needed.

Open the VS Code PowerShell terminal and run:

```powershell
git clone https://github.com/Ak1508/EclipseGammaAnalysis.git
cd EclipseGammaAnalysis
code .
```

In the project terminal, run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Press Ctrl+Shift+P, choose Python: Select Interpreter, and select `.venv\Scripts\python.exe`.

## Run gamma analysis

```powershell
.\.venv\Scripts\python.exe eclipse_gamma.py "C:\ApprovedData\Eclipse16.dcm" "C:\ApprovedData\Eclipse18.dcm" --criteria 2:2
```

Replace the example paths with your actual dose file paths. The first file is the reference. The default dose cutoff is 10%. Results are printed in the terminal and saved in `gamma_results/`.

For an initial test, use the same dose file twice. Expected passing rate: 100%, with no missing eligible voxels.

## Update the project

```powershell
git pull --ff-only
```

Keep clinical data and results on institution-approved storage and off GitHub. Windows installation and clinical accuracy have not yet been validated.
