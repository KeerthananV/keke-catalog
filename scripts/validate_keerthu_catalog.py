#!/usr/bin/env python3
"""Strictly validate and authenticate the public Keerthu recipe catalog."""

from __future__ import annotations

import argparse
import base64
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog" / "keerthu_recipes.json"
SIGNATURE = ROOT / "catalog" / "keerthu_recipes.sig"
PUBLIC_KEY = ROOT / "catalog" / "keys" / "keerthu_catalog_public.pem"
ANDROID_CLIENT = ROOT / "data" / "remote" / "src" / "main" / "java" / "com" / "keke" / "data" / "remote" / "catalog" / "KeerthuCatalogClient.kt"
IOS_CLIENT = ROOT / "ios" / "KeKeIOS" / "KeerthuCatalog.swift"
MAX_CATALOG_BYTES = 1024 * 1024
IMAGE_PREFIX = "/KeerthananV/keke-catalog/main/catalog/images/"
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
VERSION_PATTERN = re.compile(r"^([0-9]{4})-([0-9]{2})(?:-([0-9]+))?$")

DOCUMENT_KEYS = {"schemaVersion", "catalogVersion", "recipes"}
RECIPE_KEYS = {
    "id", "publishedAt", "title", "description", "sourceUrl", "imageUrl", "servings",
    "yieldUnit", "totalTimeMinutes", "prepTimeMinutes", "cookTimeMinutes", "tags",
    "cuisine", "diet", "ingredients", "steps", "nutrition",
}
INGREDIENT_KEYS = {"quantity", "unit", "item", "note", "section"}
STEP_KEYS = {"text", "timerSeconds"}
NUTRITION_KEYS = {
    "calories", "fat", "carbohydrates", "protein", "fiber", "sugar", "sodium",
    "cholesterol", "saturatedFat", "transFat", "servingSize", "servingUnit",
}


def fail(message: str) -> None:
    raise ValueError(message)


def exact_keys(value: dict, allowed: set[str], required: set[str], field: str) -> None:
    unknown = set(value) - allowed
    missing = required - set(value)
    if unknown:
        fail(f"{field} has unknown fields: {sorted(unknown)}")
    if missing:
        fail(f"{field} is missing fields: {sorted(missing)}")


def bounded_string(value: object, minimum: int, maximum: int, field: str) -> str:
    if not isinstance(value, str):
        fail(f"{field} must be text")
    result = value.strip()
    if not minimum <= len(result) <= maximum:
        fail(f"{field} has an invalid length")
    return result


def optional_string(value: object, minimum: int, maximum: int, field: str) -> None:
    if value is not None:
        bounded_string(value, minimum, maximum, field)


def bounded_number(value: object, minimum: float, maximum: float, field: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        fail(f"{field} must be a number")
    if not math.isfinite(float(value)) or not minimum <= float(value) <= maximum:
        fail(f"{field} is outside its permitted range")


def optional_number(value: object, minimum: float, maximum: float, field: str) -> None:
    if value is not None:
        bounded_number(value, minimum, maximum, field)


def optional_integer(value: object, minimum: int, maximum: int, field: str) -> None:
    if value is not None and (isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum):
        fail(f"{field} must be an integer in range")


def validate_image_url(value: object) -> None:
    if value is None:
        return
    url = urlparse(bounded_string(value, 1, 2048, "imageUrl"))
    if (
        url.scheme != "https" or url.hostname != "raw.githubusercontent.com" or
        not url.path.startswith(IMAGE_PREFIX) or url.username or url.password or
        url.query or url.fragment
    ):
        fail("imageUrl must use the approved Keerthu catalog image path")


def validate_recipe(recipe: object, index: int) -> str:
    if not isinstance(recipe, dict):
        fail(f"recipe {index} must be an object")
    exact_keys(recipe, RECIPE_KEYS, {"id", "publishedAt", "title", "ingredients", "steps"}, f"recipe {index}")
    recipe_id = bounded_string(recipe["id"], 1, 64, f"recipe {index} id")
    if not ID_PATTERN.fullmatch(recipe_id):
        fail(f"recipe {index} has an invalid id")
    bounded_string(recipe["publishedAt"], 20, 40, f"recipe {index} publishedAt")
    bounded_string(recipe["title"], 1, 160, f"recipe {index} title")
    optional_string(recipe.get("description"), 1, 2000, f"recipe {index} description")
    if recipe.get("sourceUrl") is not None:
        fail("sourceUrl is disabled until an official Keerthu website domain is approved")
    validate_image_url(recipe.get("imageUrl"))
    optional_number(recipe.get("servings"), 0.01, 10_000, f"recipe {index} servings")
    optional_string(recipe.get("yieldUnit"), 1, 40, f"recipe {index} yieldUnit")
    for name in ("totalTimeMinutes", "prepTimeMinutes", "cookTimeMinutes"):
        optional_integer(recipe.get(name), 0, 100_000, f"recipe {index} {name}")
    tags = recipe.get("tags", [])
    if not isinstance(tags, list) or len(tags) > 24:
        fail(f"recipe {index} tags are invalid")
    for tag in tags:
        bounded_string(tag, 1, 60, f"recipe {index} tag")
    optional_string(recipe.get("cuisine"), 1, 80, f"recipe {index} cuisine")
    optional_string(recipe.get("diet"), 1, 80, f"recipe {index} diet")

    ingredients = recipe["ingredients"]
    if not isinstance(ingredients, list) or not 1 <= len(ingredients) <= 100:
        fail(f"recipe {index} must have 1–100 ingredients")
    for item_index, item in enumerate(ingredients):
        if not isinstance(item, dict):
            fail(f"recipe {index} ingredient {item_index} must be an object")
        exact_keys(item, INGREDIENT_KEYS, {"item"}, f"recipe {index} ingredient {item_index}")
        bounded_string(item["item"], 1, 240, "ingredient item")
        optional_number(item.get("quantity"), 0, 1_000_000, "ingredient quantity")
        optional_string(item.get("unit"), 1, 40, "ingredient unit")
        optional_string(item.get("note"), 1, 300, "ingredient note")
        optional_string(item.get("section"), 1, 80, "ingredient section")

    steps = recipe["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 80:
        fail(f"recipe {index} must have 1–80 steps")
    for step_index, step in enumerate(steps):
        if not isinstance(step, dict):
            fail(f"recipe {index} step {step_index} must be an object")
        exact_keys(step, STEP_KEYS, {"text"}, f"recipe {index} step {step_index}")
        bounded_string(step["text"], 1, 2000, "step text")
        optional_integer(step.get("timerSeconds"), 1, 604_800, "step timerSeconds")

    nutrition = recipe.get("nutrition")
    if nutrition is not None:
        if not isinstance(nutrition, dict):
            fail(f"recipe {index} nutrition must be an object")
        exact_keys(nutrition, NUTRITION_KEYS, set(), f"recipe {index} nutrition")
        for name in NUTRITION_KEYS - {"servingSize", "servingUnit"}:
            optional_number(nutrition.get(name), 0, 1_000_000, f"nutrition {name}")
        optional_string(nutrition.get("servingSize"), 1, 80, "nutrition servingSize")
        optional_string(nutrition.get("servingUnit"), 1, 40, "nutrition servingUnit")
    return recipe_id


def validate_catalog(skip_signature: bool = False) -> None:
    raw = CATALOG.read_bytes()
    if not raw or len(raw) > MAX_CATALOG_BYTES:
        fail("catalog is empty or exceeds 1 MiB")
    document = json.loads(raw)
    if not isinstance(document, dict):
        fail("catalog document must be an object")
    exact_keys(document, DOCUMENT_KEYS, DOCUMENT_KEYS, "catalog")
    if document["schemaVersion"] != 1:
        fail("schemaVersion must be 1")
    version = document["catalogVersion"]
    if not isinstance(version, str) or not (match := VERSION_PATTERN.fullmatch(version)):
        fail("catalogVersion must use YYYY-MM or YYYY-MM-revision")
    if not 1 <= int(match.group(2)) <= 12:
        fail("catalogVersion month is invalid")
    recipes = document["recipes"]
    if not isinstance(recipes, list) or len(recipes) > 200:
        fail("recipes must be an array with at most 200 entries")
    ids = [validate_recipe(recipe, index) for index, recipe in enumerate(recipes)]
    if len(ids) != len(set(ids)):
        fail("recipe IDs must be unique")

    public_der = subprocess.run(
        ["openssl", "pkey", "-pubin", "-in", str(PUBLIC_KEY), "-outform", "DER"],
        check=True,
        capture_output=True,
    ).stdout
    if len(public_der) < 65 or public_der[-65] != 0x04:
        fail("catalog public key is not an uncompressed P-256 key")
    embedded_key = base64.b64encode(public_der[-65:]).decode("ascii")
    for client in (ANDROID_CLIENT, IOS_CLIENT):
        if client.exists() and embedded_key not in client.read_text(encoding="utf-8"):
            fail(f"{client.relative_to(ROOT)} does not embed the catalog public key")

    if not skip_signature:
        signature = base64.b64decode(SIGNATURE.read_text(encoding="ascii").strip(), validate=True)
        with tempfile.NamedTemporaryFile() as signature_file:
            signature_file.write(signature)
            signature_file.flush()
            result = subprocess.run(
                ["openssl", "dgst", "-sha256", "-verify", str(PUBLIC_KEY), "-signature", signature_file.name, str(CATALOG)],
                check=False,
                capture_output=True,
                text=True,
            )
        if result.returncode != 0:
            fail("catalog signature is invalid")

    print(f"Validated signed Keerthu catalog {version} with {len(recipes)} recipes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-signature", action="store_true", help="validate content before creating a signature")
    arguments = parser.parse_args()
    try:
        validate_catalog(skip_signature=arguments.skip_signature)
    except (OSError, ValueError, json.JSONDecodeError, base64.binascii.Error) as error:
        raise SystemExit(f"Keerthu catalog validation failed: {error}") from error
