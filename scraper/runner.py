"""Runner: orchestrates one full ingestion run.

Usage:  python -m scraper.runner [--force]

Per rag_architecture.md §2.4:
- reads allowed URLs from sources_registry (seeded from config.SCHEMES)
- fetches each page via Playwright; failed pages keep prior chunks
- content-hash diff: unchanged pages are skipped entirely
- changed pages: re-chunk -> embed -> upsert -> delete stale chunks
- writes per-URL status to audit_log
"""
from __future__ import annotations

import argparse
import sys
import time
import uuid

from . import chunker, config, embedder, extractor, fetcher, indexer, registry


def _meta_for(row) -> dict:
    return {
        "scheme_id": row["scheme_id"],
        "scheme_name": row["scheme_name"] or row["scheme_id"],
        "category": row["category"] or "",
        "url": row["url"],
    }


def process_page(html: str, meta: dict, run_id: str) -> dict:
    """Extract -> chunk -> embed -> upsert -> prune. Returns stats."""
    registry.log_activity(run_id, "extract", "start",
                          url=meta["url"], scheme_id=meta["scheme_id"])
    doc = extractor.extract(html, meta)
    field_count = sum(len(s.fields) for s in doc.sections)
    registry.log_activity(run_id, "extract", "done",
                          url=meta["url"], scheme_id=meta["scheme_id"],
                          sections=len(doc.sections), fields=field_count,
                          content_hash=doc.content_hash[:12])
    if not any(s.fields or s.body.strip() for s in doc.sections):
        registry.log_audit(run_id, "extract_empty", url=meta["url"],
                           scheme_id=meta["scheme_id"],
                           detail="no sections/fields extracted; possible DOM change")
        return {"status": "extract_empty", "chunks": 0}

    registry.log_activity(run_id, "chunk", "start",
                          url=meta["url"], scheme_id=meta["scheme_id"])
    chunks = chunker.chunk_document(doc)
    registry.log_activity(run_id, "chunk", "done",
                          url=meta["url"], scheme_id=meta["scheme_id"],
                          chunks=len(chunks))
    if not chunks:
        registry.log_audit(run_id, "chunk_empty", url=meta["url"],
                           scheme_id=meta["scheme_id"])
        return {"status": "chunk_empty", "chunks": 0}

    registry.log_activity(run_id, "embed", "start",
                          url=meta["url"], scheme_id=meta["scheme_id"],
                          chunks=len(chunks))
    vectors = embedder.embed([c["chunk_text"] for c in chunks])
    registry.log_activity(run_id, "embed", "done",
                          url=meta["url"], scheme_id=meta["scheme_id"],
                          vectors=len(vectors))

    registry.log_activity(run_id, "index", "upsert_start",
                          url=meta["url"], scheme_id=meta["scheme_id"],
                          chunks=len(chunks))
    indexer.upsert_chunks(chunks, vectors)
    keep_ids = {c["chunk_id"] for c in chunks}

    registry.log_activity(run_id, "index", "prune_start",
                          url=meta["url"], scheme_id=meta["scheme_id"],
                          keep=len(keep_ids))
    removed = indexer.delete_chunks_for_source(meta["url"], keep_ids)
    registry.log_activity(run_id, "index", "done",
                          url=meta["url"], scheme_id=meta["scheme_id"],
                          upserted=len(chunks), stale_removed=removed)

    registry.update_source(
        meta["url"],
        content_hash=doc.content_hash,
        last_crawled=registry.utcnow(),
        page_updated=doc.page_updated,
        chunk_count=len(chunks),
    )
    registry.log_audit(run_id, "ok", url=meta["url"], scheme_id=meta["scheme_id"],
                       detail=f"chunks={len(chunks)} stale_removed={removed}")
    return {"status": "ok", "chunks": len(chunks), "stale_removed": removed,
            "content_hash": doc.content_hash}


def run(force: bool = False) -> int:
    run_id = uuid.uuid4().hex[:12]
    t0 = time.time()
    registry.log_activity(run_id, "init", "seed_registry")
    registry.seed_registry()
    registry.log_activity(run_id, "init", "ensure_collection",
                          collection=config.ZILLIZ_COLLECTION)
    indexer.ensure_collection()

    sources = registry.get_allowed_sources()
    registry.log_audit(run_id, "run_start", detail=f"sources={len(sources)} force={force}")

    # Skip unchanged pages before spending a fetch.
    todo = [s for s in sources if force or not s["content_hash"]]
    skipped = len(sources) - len(todo)
    registry.log_activity(run_id, "plan", "sources_loaded",
                          total=len(sources), todo=len(todo), skipped=skipped,
                          force=force)

    failures = 0
    if todo:
        registry.log_activity(run_id, "fetch", "fetch_all_start", urls=len(todo))
        results = fetcher.fetch_all([s["url"] for s in todo])
        ok_count = sum(1 for r in results if r.ok)
        registry.log_activity(run_id, "fetch", "fetch_all_done",
                              results=len(results), ok=ok_count,
                              failed=len(results) - ok_count)
        by_url = {r.url: r for r in results}
        for src in todo:
            meta = _meta_for(src)
            res = by_url.get(src["url"])
            if res is None or not res.ok:
                failures += 1
                registry.log_audit(run_id, "fetch_failed", url=src["url"],
                                   scheme_id=src["scheme_id"],
                                   detail=(res.error if res else "no result"))
                print(f"[FAIL] {src['url']} — {(res.error if res else 'no result')}")
                continue
            try:
                stats = process_page(res.html, meta, run_id)
                print(f"[{stats['status'].upper()}] {src['scheme_id']}: "
                      f"{stats.get('chunks', 0)} chunks")
            except Exception as e:  # noqa: BLE001 - isolate per page
                failures += 1
                registry.log_audit(run_id, "error", url=src["url"],
                                   scheme_id=src["scheme_id"],
                                   detail=f"{type(e).__name__}: {e}")
                print(f"[ERROR] {src['scheme_id']}: {e}")

    registry.log_audit(run_id, "run_end",
                       detail=f"total={len(sources)} processed={len(todo)} "
                              f"skipped={skipped} failures={failures} "
                              f"elapsed={time.time() - t0:.1f}s")
    print(f"Run {run_id} done: {len(todo)} processed, {skipped} unchanged, "
          f"{failures} failures, {time.time() - t0:.1f}s")
    # Exit non-zero on failures so GitHub Actions flags the run.
    return 1 if failures else 0


def main() -> None:
    ap = argparse.ArgumentParser(description="MF FAQ scraper ingestion run")
    ap.add_argument("--force", action="store_true",
                    help="re-process all pages regardless of content hash")
    args = ap.parse_args()
    sys.exit(run(force=args.force))


if __name__ == "__main__":
    main()
