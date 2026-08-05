# Keerthu Recipes publishing

`keerthu_recipes.json` is the read-only recipe catalog used by both the Android and iOS apps.
The apps check the public `main` branch automatically and keep the last valid catalog offline.
They accept a catalog only when its detached P-256 signature in `keerthu_recipes.sig` verifies
against the public key embedded in both apps. A catalog older than the newest accepted
`catalogVersion` is rejected to prevent rollback attacks.

Add the three new recipes to the `recipes` array each month, increase `catalogVersion`, sign the
exact JSON bytes, validate both mobile test suites, and merge the JSON and signature together.
Existing recipe IDs must never be reused for a different recipe. IDs are stored in the apps as
`keerthu_<id>`.

## Monthly publishing

The production private key must be stored outside every repository with owner-only file
permissions. Back it up in an encrypted password manager or encrypted offline drive. Never
commit it, paste it into an issue, or upload it as a repository file. Losing the key requires an
Android/iOS app update to distribute a new public key.

After editing the catalog, run:

```bash
KEKE_CATALOG_PRIVATE_KEY_FILE='<protected-key-path>' \
  ./scripts/sign_keerthu_catalog.sh
```

Commit `keerthu_recipes.json` and `keerthu_recipes.sig` in the same pull request. CI rejects
invalid schemas, unsafe fields, or signatures that do not match the catalog.

The catalog is deliberately empty until Keerthu's first original recipes are supplied. Do not
relabel the bundled sample recipes as Keerthu's work.

Recipe shape:

```json
{
  "id": "lemon-herb-chicken",
  "publishedAt": "2026-08-05T12:00:00Z",
  "title": "Lemon Herb Chicken",
  "description": "A concise original description.",
  "imageUrl": "https://raw.githubusercontent.com/KeerthananV/keke-catalog/main/catalog/images/lemon-herb-chicken.webp",
  "servings": 4,
  "yieldUnit": "servings",
  "totalTimeMinutes": 40,
  "prepTimeMinutes": 15,
  "cookTimeMinutes": 25,
  "tags": ["Dinner"],
  "cuisine": "European",
  "diet": null,
  "ingredients": [
    { "quantity": 500, "unit": "g", "item": "chicken", "note": null, "section": null }
  ],
  "steps": [
    { "text": "Cook until safely done.", "timerSeconds": null }
  ],
  "nutrition": null
}
```

For supply-chain and image-loader safety, remote images must use the repository's exact
`raw.githubusercontent.com/KeerthananV/keke-catalog/main/catalog/images/` path. External `sourceUrl`
values are currently rejected; add an explicit allowlist in both apps only after Keerthu has an
official HTTPS website domain. The apps reject invalid signatures, rollbacks, invalid IDs,
oversized files, unsafe URLs, empty ingredient/step lists, duplicate IDs, and unreasonable fields.

## Required GitHub repository settings

Only the separate `keke-catalog` repository and its catalog assets must be publicly readable.
The Android/iOS app source repository must remain private. Protect the public catalog's `main` with:

- pull requests required before merging;
- the `Verify signed Keerthu catalog` status check required;
- signed commits required;
- force pushes and branch deletion disabled;
- rules applied to administrators without bypass;
- write access restricted to the minimum number of accounts;
- two-factor authentication or passkeys enabled for every writer.

These repository settings cannot replace the detached catalog signature. The signature remains
the app-enforced trust boundary if a GitHub account or publishing token is compromised.
