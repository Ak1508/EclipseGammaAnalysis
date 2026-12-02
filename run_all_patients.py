from pathlib import Path
import subprocess

# =====================================================================
# Configuration
# =====================================================================

BASE = Path(r"Z:\Z_Eclipse_Commissioning\V18_upgrade\QA\QA Patients")
V18_CALC = BASE / "V18_Calc"

SCRIPT = Path(
    r"C:\Users\abikark\Downloads\EclipseGammaAnalysis\EclipseGammaAnalysis-main\eclipse_gamma.py"
)

RESULTS_ROOT = Path("gamma_results")

# =====================================================================
# Find matching patients
# =====================================================================

qa_patients = {
    p.name
    for p in BASE.glob("VCU_V18UPG_*")
    if p.is_dir()
}

calc_patients = {
    p.name
    for p in V18_CALC.glob("VCU_V18UPG_*")
    if p.is_dir()
}

# patients = sorted(qa_patients & calc_patients)

patients = ["VCU_V18UPG_15"]

print(f"Found {len(patients)} matching patients")

# =====================================================================
# Process patients
# =====================================================================

for patient in patients:

    ref_folder = BASE / patient
    eval_folder = V18_CALC / patient

    # Find RTDOSE files automatically
    ref_files = list(ref_folder.glob("RD*.dcm"))
    eval_files = list(eval_folder.glob("RD*.dcm"))

    if len(ref_files) != 1:
        print(
            f"Skipping {patient}: expected 1 reference dose file, "
            f"found {len(ref_files)}"
        )
        continue

    if len(eval_files) != 1:
        print(
            f"Skipping {patient}: expected 1 evaluation dose file, "
            f"found {len(eval_files)}"
        )
        continue

    reference = ref_files[0]
    evaluation = eval_files[0]

    # Skip if already processed
    patient_results = RESULTS_ROOT / patient

    expected_outputs = [
        patient_results / "comparison_1pct_1mm.png",
        patient_results / "comparison_2pct_2mm.png",
        patient_results / "comparison_3pct_3mm.png",
        patient_results / "summary.csv",
        patient_results / "metadata.json",
    ]

    if all(f.exists() for f in expected_outputs):
        print(f"Skipping {patient}: already processed")
        continue

    print()
    print("=" * 70)
    print(f"Running: {patient}")
    print(f"Reference : {reference.name}")
    print(f"Evaluation: {evaluation.name}")
    print("=" * 70)

    cmd = [
        "py",
        str(SCRIPT),
        str(reference),
        str(evaluation),
        "--criteria",
        "1:1",
        "2:2",
        "3:3",
    ]

    try:

        with open("run_log.txt", "a", encoding="utf-8") as log:

            log.write("\n")
            log.write("=" * 80 + "\n")
            log.write(f"Patient: {patient}\n")
            log.write("=" * 80 + "\n")

            result = subprocess.run(
                cmd,
                stdout=log,
                stderr=log,
                text=True
            )

        if result.returncode == 0:
            print(f"Completed {patient}")
        else:
            print(f"FAILED {patient}")
            
            with open("failed_patients.txt", "a") as f:
                f.write(f"{patient}\n")
                

    except Exception as e:
        print(f"FAILED {patient}: {e}")

print("\nAll patients processed.")