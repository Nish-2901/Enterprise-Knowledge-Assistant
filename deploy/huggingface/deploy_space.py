"""Publish the app to a Hugging Face Space (Docker).

    python deploy/huggingface/deploy_space.py --space <hf-username>/<space-name>
    python deploy/huggingface/deploy_space.py --space <...> --dry-run   # show what would be sent

What it does:
1. Takes the files from your last git commit (`git archive HEAD`), so nothing that
   isn't committed is uploaded: never `.env`, your saved chats, logs or virtualenvs.
2. Swaps README.md for the Space page (deploy/huggingface/SPACE_README.md), whose
   header tells Hugging Face to build the Dockerfile and open port 8501.
3. Creates the Space if it doesn't exist and uploads the files. Binary files
   (PDF, DOCX, PNG) are handled automatically, which a plain `git push` to
   Hugging Face would reject.

Cost: Hugging Face only hosts Docker Spaces for PRO accounts (paid). On a
free account the create step fails with "402 Payment Required" and nothing
is created or uploaded.

It never uploads API keys. Add them yourself in the Space's Settings -> Variables
and secrets (see README, "Deploy to Hugging Face Spaces").

Before the first run, sign in once with a Hugging Face *write* token:
    .venv\\Scripts\\hf auth login
"""
from __future__ import annotations

import argparse
import io
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPACE_CARD = Path(__file__).with_name("SPACE_README.md")
NEVER_UPLOAD = (".env",)  # belt and braces: not in git anyway


def stage_files(target: Path) -> list[str]:
    """Copy the last commit's files into target and put the Space card in place."""
    if subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip():
        print("Note: you have uncommitted changes; only the last commit is uploaded.")
    archive = subprocess.run(["git", "archive", "--format=tar", "HEAD"], cwd=ROOT,
                             capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter="data")
    shutil.rmtree(target / "deploy", ignore_errors=True)      # deployment tooling isn't needed in the Space
    (target / "README.md").write_text(SPACE_CARD.read_text(encoding="utf-8"), encoding="utf-8")
    for name in NEVER_UPLOAD:
        if (target / name).exists():
            raise SystemExit(f"Refusing to upload {name}")
    return sorted(str(p.relative_to(target)).replace("\\", "/") for p in target.rglob("*") if p.is_file())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--space", required=True, help="Space ID, e.g. your-hf-username/lumora-assistant")
    parser.add_argument("--private", action="store_true",
                        help="create the Space as private (only you can open it; evaluators can't)")
    parser.add_argument("--dry-run", action="store_true", help="list the files that would be uploaded and stop")
    args = parser.parse_args()
    if "/" not in args.space:
        raise SystemExit("--space must look like your-hf-username/space-name")

    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp)
        files = stage_files(staged)
        size_kb = sum((staged / f).stat().st_size for f in files) // 1024
        print(f"{len(files)} files ({size_kb} KB) ready for {args.space}")
        if args.dry_run:
            print("\n".join("  " + f for f in files))
            print("\nDry run: nothing was uploaded.")
            return 0

        from huggingface_hub import HfApi

        api = HfApi()
        try:
            user = api.whoami()["name"]
        except Exception:
            raise SystemExit("Not signed in to Hugging Face. Run:  .venv\\Scripts\\hf auth login")
        print(f"Signed in to Hugging Face as {user}")
        try:
            api.create_repo(args.space, repo_type="space", space_sdk="docker",
                            private=args.private, exist_ok=True)
        except Exception as exc:
            if "402" in str(exc):
                raise SystemExit(
                    "Hugging Face needs a PRO subscription to host Docker Spaces "
                    "(402 Payment Required). Nothing was created or uploaded.\n"
                    "Free alternatives: run it with Docker locally, or share it from your "
                    "computer with a tunnel (see README, 'Letting other people use it').")
            raise
        api.upload_folder(folder_path=str(staged), repo_id=args.space, repo_type="space",
                          commit_message="Deploy Lumora Knowledge Assistant",
                          delete_patterns=["*"])  # mirror the commit: remove files deleted locally
    name = args.space.split("/", 1)
    print(f"\nUploaded. Hugging Face is now building the image (about 5-10 minutes).")
    print(f"  Space page: https://huggingface.co/spaces/{args.space}")
    print(f"  Direct app: https://{name[0].lower()}-{name[1].lower().replace('_', '-')}.hf.space")
    print("Next: add your API key under Settings -> Variables and secrets (see README).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
