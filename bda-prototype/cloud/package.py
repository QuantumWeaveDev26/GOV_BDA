"""Package a Windows x64 offline installation without any live or demo state."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/cloud"


def build():
    wheels = sorted((OUT / "wheels").glob("*.whl"))
    if len(wheels) != 5 or not (ROOT / "node_modules/tesseract.js").is_dir():
        raise ValueError("Prepare the five pinned Windows wheels and npm ci first")
    paths = [ROOT / f for f in ("server.py", "pilot_access.py", "ai_extraction.py", "extraction.py",
        "intake_triage.py", "deadline_calculation.py", "deadline_alerts.py", "case_comparison.py",
        "case_report.py", "integrations.py", "oversight.py", "priority_review.py", "pilot_metrics.py",
        "register.py", "batch_orders.py", "notification_delivery.py", "staging_intake.py", "staging_delivery.py", "executive_brief.py", "source_view.py",
        "local_ocr.cjs", "kannada_model.py", "kannada_ranker.json", "package.json", "package-lock.json",
        "requirements.txt", "verified-versions.txt", "fixtures/sample-order.pdf")]
    target = OUT / "BDA-Mumbai.zip"
    with ZipFile(target, "w", ZIP_DEFLATED, compresslevel=2) as archive:
        for folder in ("web", "node_modules"):
            paths.extend(sorted(f for f in (ROOT / folder).rglob("*") if f.is_file()))
        for p in paths:
            archive.write(p, p.relative_to(ROOT))
        archive.write(ROOT / "EOFFICE-MAPPING.md", "EOFFICE-MAPPING.md")
        for wheel in wheels:
            archive.write(wheel, "wheels/" + wheel.name)
        for name in ("start.ps1", "mumbai.yml", "README.md"):
            archive.write(ROOT / "cloud" / name, name)
    with ZipFile(target) as archive:
        if archive.testzip():
            raise ValueError("Archive validation failed")
    target.with_suffix(".sha256").write_text(sha256(target.read_bytes()).hexdigest() + "  " + target.name)
    print(target)


if __name__ == "__main__":
    build()
