# EnglishFlow runtime content packs — 2026-12-08

Implemented an official browser-local file import in the existing EnglishFlow IELTS catalog. Bundled exams remain readable unchanged. New content uses a separate native IndexedDB store, with immutable pack versions, inactive import, explicit activation, deactivation and rollback to a retained version. It does not require rebuilding bundled JSON or giving TungOS browser cookies.

## Contract and ownership

`EnglishFlow/src/ielts-content-packs.ts` exports validation/preview/install/publish functions; `IeltsContentPacks.tsx` supplies the existing catalog's file preview and confirmation controls. Storage is `englishflow.ielts-content-packs.v1`, a separate IndexedDB database. The original `englishflow.ielts.v1` localStorage attempt format and existing app databases are unchanged. Progress uses `packId@version:examId`; old versions with attempts remain accessible from retained history even when deactivated. Changing active versions never deletes attempts or old pack bytes.

A pack is JSON:

```text
format: englishflow-content-pack
schemaVersion: 1
manifest:
  id: lowercase slug, max40
  version: integer1..999999
  title
  contentHash: SHA256(canonical JSON({tests,media}))
  technicalFixture: boolean
  source: {id,title,url,license,rightsStatus,commercialAllowed:true}
  review: {status:APPROVED,reviewer,note,reviewedAt}
tests: existing Exam[]
media: [{path:pack-media/<slug>.<wav|mp3|ogg>,mime,sha256,data:base64}]
```

Canonical JSON sorts object keys recursively and uses compact UTF-8. Source URL accepts HTTPS without credentials or an honest local `urn:tungos:education:<16hex>` provenance ID. Core exports include original source/evidence/version/content hashes in `source.evidence`. These metadata are declarations reviewed by the importing user, not a digital signature or proof of specialist approval.

Compatibility ceilings: 2 MB file, 20 exams, 500 questions, 20 embedded audio files, 500 KB per audio; browser store 4 MB/30 retained versions/300 receipts. Validator checks version/type/IDs/passages/answers/options, rights and review metadata, local embedded audio references, base64, MIME magic bytes and SHA-256. Remote media, path traversal, mismatched hashes, unsupported formats and invalid answers are blocked before write. No HTML or executable import, network fetching or generic target URL exists.

Preview detects same-ID/version conflicts; identical replay adds no pack or receipt and preserves activation. Install records an inactive immutable snapshot and receipt. Publish/deactivate append receipts and update only activation. One IndexedDB readwrite transaction compares the preview's snapshot before committing, so a stale tab cannot overwrite newer receipts or activation. Writes fail without replacing the previous transaction when capacity or storage fails.

## TungOS handoff

Only `education_store.py`'s EnglishFlow export branch changed. Existing review, validation, source-version and complete-exam selection gates remain. Export additionally requires actual recorded APPROVED reviews for each item/hash; it embeds only validated bounded public source audio, creates a stable pack ID and accepts optional `pack_version` (default1). Same selection revised content requires a new version at import; existing browser content is never overwritten. Unsupported/oversize media must be prepared as a smaller reviewed pack rather than silently omitted.

The existing export preview/artifact is now a compatible pack. The supported handoff is download file → EnglishFlow IELTS → **Gói học liệu trên thiết bị** → choose file → inspect source/review/count/hash → confirm → **Nhập bản lưu, chưa xuất bản** → **Dùng phiên bản này**. There is no network import endpoint or server grant for this local store; core must describe manual handoff honestly.

## Retained technical batch and checks

[Artifact directory](../../../tests/artifacts/englishflow-r4-ca035ced81f64616b13b4648e6b835ec/) contains the authored source, two-item staging database, recorded technical review simulations, export, validator check, browser harness, screenshots and results. The new Reading question and a generated 0.2-second WAV/tone Listening check are explicitly TECHNICAL FIXTURE ONLY, authored for this run and declared CC BY4.0. They are separate from the existing 287 NEEDS_REVIEW and 100 BLOCKED_RIGHTS records; no review, rights or publish status on those 387 runtime records was changed.

Commands use installed runtimes only:

- `python -X utf8 -B <artifact>/stage.py`: NEW workspace/data only; stage/normalize/validate/review/export and export replay passed.
- `node --experimental-strip-types <artifact>/check-pack.mjs`: compatible Python export validated by actual TypeScript importer; invalid hash/media MIME/rights/review/answer/unsafe URL and version conflict blocked, replay passed.
- `node node_modules/typescript/bin/tsc --noEmit --incremental false` in EnglishFlow: passed.
- Impeccable context plus one detector run on the changed IELTS UI: no findings. Existing app styling and 44px controls retained; desktop/mobile rendered captures inspected.
- `python -X utf8 -B tests/check_education.py`: regression passed; new retained fixture `education-b19d7ce741034519b70aceb9b11d9f68`, including 287 authored-source rows, 100 blocked-rights rows and HSK contract checks. These are isolated test rows, not approvals in runtime.

Real Edge browser in a fresh context visited the actual EnglishFlow app on reviewed frontend profile15182. [Browser result](../../../tests/artifacts/englishflow-r4-ca035ced81f64616b13b4648e6b835ec/browser-before-restart.json): file preview/import/activation → exam catalog → Reading answer/submit1/1 and history → review explanation → reimport no duplicate/receipt → invalid audio block → same-version conflict → v2 activation → v1 rollback → deactivation preserves progress → embedded audio play (readyState4, duration0.2, error null) → Listening answer/submit1/1 → reload persistence. Two attempts, two retained pack versions, seven receipts; zero page errors. Mobile390 had no horizontal overflow. Screenshots were opened and inspected.

Full desktop and service/browser restart PASSED in `restart-browser.mjs` / `browser-restart.json`: the first owned service was stopped, a NEW owned service started on15182, a NEW Edge context restored only the isolated synthetic browser state, and the actual desktop app `/` at1440px showed the same catalog/history/score1/1 and exact unchanged progress. An IndexedDB stale-snapshot writer was rejected after another transaction activated v2. Desktop screenshots were captured and inspected. The stronger `browser-native-before-restart.json` + `browser-native-restart.json` run then repeated acceptance using a dedicated on-disk Edge profile and reopened the SAME profile after closing the browser and restarting the owned app service; no serialized state restore was used for that final proof. Native IndexedDB packs and exact localStorage attempts persisted. All owned service runs closed through Runner.close; no listener was retained.

## Preservation and operational limits

EnglishFlow had many existing modified/untracked files before this work, including its IELTS source. Only two new pack modules, narrow IeltsExams integration and appended IELTS CSS changed; no package/lock/Vite/tsconfig edit. Exact original IeltsExams bytes were retained before editing, plus its focused diff. Existing app progress/browser storage was never opened; every browser write used a fresh isolated context. The test browser's synthetic IndexedDB/localStorage state is retained for restart verification; it contains no real account/session.

The reviewed EnglishFlow service recipe is owned by the orchestrator slice: Vite5 config-free startup, explicit fresh runtime/env/cache, React ESM compatibility bundle, bounded public asset mapping and no optimizer temp cleanup. It does not execute existing Vite config or load app `.env`. No default build, npm hook, deletion/reset/clean/stash, migration/seed on existing database, dependency installation or external publish ran. Runner.close owns and stops the fixture service; runtime files are retained. Optional tutor/game-room backend is outside this frontend/content acceptance.

This removes the build-time-only import blocker for bounded reviewed EnglishFlow packs. It does not approve the 287 existing questions, provide specialist review, import unsupported remote media or add Expo/HSK learner-history acceptance. Those remain separately gated.

Artifact size after final acceptance: 84,075,651 bytes across 2,108 files (mostly the dedicated retained Edge profile and four small isolated service runtimes). No cleanup was performed. The initial shell-generated fixture title contained a display question mark; the export source now uses a plain ASCII title, while prior immutable test artifacts are retained as generated.
