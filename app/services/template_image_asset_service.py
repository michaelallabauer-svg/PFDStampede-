from __future__ import annotations

import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError


class TemplateImageAssetService:
    """Stores image assets separately from the JSON template definition."""

    _allowed_extensions = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

    def __init__(self, root_dir: str) -> None:
        self.root_dir = Path(root_dir)

    def save_image(self, template_id: str, source_key: str, filename: str, content: bytes) -> None:
        self._validate_image(content)
        template_dir = self._template_dir(template_id)
        manifest = self._load_manifest(template_dir)
        extension = Path(filename).suffix.lower()
        if extension not in self._allowed_extensions:
            extension = ".png"
        asset_filename = f"{self._safe_filename(source_key)}{extension}"
        previous = manifest.get(source_key)
        if previous and previous.get("filename") != asset_filename:
            (template_dir / previous["filename"]).unlink(missing_ok=True)

        template_dir.mkdir(parents=True, exist_ok=True)
        (template_dir / asset_filename).write_bytes(content)
        manifest[source_key] = {"filename": asset_filename}
        self._save_manifest(template_dir, manifest)

    def get_image_path(self, template_id: str, source_key: str) -> Path | None:
        template_dir = self._template_dir(template_id)
        entry = self._load_manifest(template_dir).get(source_key)
        if not entry:
            return None
        candidate = template_dir / entry["filename"]
        return candidate if candidate.is_file() else None

    def delete_template_assets(self, template_id: str) -> None:
        template_dir = self._template_dir(template_id)
        if not template_dir.exists():
            return
        for child in template_dir.iterdir():
            if child.is_file():
                child.unlink()
        template_dir.rmdir()

    def _template_dir(self, template_id: str) -> Path:
        if Path(template_id).name != template_id or not template_id:
            raise ValueError("Invalid template identifier.")
        return self.root_dir / template_id

    @staticmethod
    def _safe_filename(source_key: str) -> str:
        safe = "".join(character if character.isalnum() or character in {"-", "_"} else "_" for character in source_key)
        digest = sha256(source_key.encode("utf-8")).hexdigest()[:12]
        return f"{safe[:80] or 'image'}-{digest}"

    @staticmethod
    def _validate_image(content: bytes) -> None:
        if not content:
            raise ValueError("The image file is empty.")
        try:
            with Image.open(BytesIO(content)) as image:
                image.verify()
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("Only valid raster image files are supported.") from exc

    @staticmethod
    def _load_manifest(template_dir: Path) -> dict[str, dict[str, str]]:
        manifest_path = template_dir / "manifest.json"
        if not manifest_path.exists():
            return {}
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    @staticmethod
    def _save_manifest(template_dir: Path, manifest: dict[str, dict[str, str]]) -> None:
        (template_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
