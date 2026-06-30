"""
main.py — Entry point for the Auto Job Apply Pipeline.

Wires together all four parts:
  Part 2 → RAG (rag/)
  Part 3 → Queue + Pipeline (queue_system/)
  Part 4 → Browser Agent (browser_agent/)

Usage:
    python main.py

To trigger a single job application:
    python main.py --job-id 1

To run in dry-run mode (no real browser calls):
    python main.py --dry-run
"""

import asyncio
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    import argparse
    parser = argparse.ArgumentParser(description="Auto Job Apply Pipeline")
    parser.add_argument("--job-id",  type=int, default=None, help="Apply to a specific job id")
    parser.add_argument("--search",  type=str, default=None, help="Filter jobs by keyword before queuing")
    parser.add_argument("--dry-run", action="store_true",    help="Skip actual browser calls (for testing)")
    parser.add_argument("--limit",   type=int, default=3,    help="Max jobs to queue in one run")
    args = parser.parse_args()

    # ── 1. Config ─────────────────────────────────────────────────────────────
    from career_ops_backend.config import validate_config
    if not args.dry_run:
        validate_config()
    logger.info("Config OK.")

    # ── 2. RAG ────────────────────────────────────────────────────────────────
    from career_ops_backend.auto_apply.rag import retriever
    stats = retriever.initialize_rag()
    logger.info(f"RAG ready: {stats}")

    # ── 3. Queue ──────────────────────────────────────────────────────────────
    from career_ops_backend.auto_apply.queue_system.job_queue import JobQueue
    queue = JobQueue()

    # ── 4. Browser Agent ──────────────────────────────────────────────────────
    from career_ops_backend.auto_apply.browser_agent.agent import JobApplicationAgent

    if args.dry_run:
        # Stub agent for local testing without consuming API credits
        class DryRunAgent:
            async def apply(self, job, user_profile, user_context):
                logger.info(f"[DRY RUN] Would apply to: {job.title} @ {job.company_name}")
                logger.info(f"[DRY RUN] Prompt would be ~{len(user_profile)+len(user_context)} chars")
                return {
                    "status":   "ready_to_submit",
                    "task_id":  "dry-run-task-id",
                    "live_url": "https://example.com/dry-run",
                    "job_id":   job.id,
                    "message":  "DRY RUN — form would be filled here.",
                }
            async def confirm_submit(self, session_id):
                return {"status": "submitted", "task_id": session_id, "message": "DRY RUN submit."}

        agent = DryRunAgent()
    else:
        agent = JobApplicationAgent()

    # ── 5. Pipeline ───────────────────────────────────────────────────────────
    from career_ops_backend.auto_apply.queue_system.pipeline import ApplyPipeline

    # Replace your existing notify() function in main.py with this:

    async def notify(result: dict):
        action = result.get("action", "")

        print("\n" + "═"*60)

        if action == "verify_email" or result.get("status") == "needs_email_verify":
            print(f"  📧  EMAIL VERIFICATION REQUIRED")
            print(f"  Job   : {result.get('title')} @ {result.get('company_name')}")
            print(f"  Live  : {result.get('live_url', 'N/A')}")
            print(f"  Msg   : {result.get('message', '')[:300]}")
            print("═"*60)
            print("  → 1. Check your email inbox and click the verification link.")
            print("  → 2. Then call: POST /confirm-email-verified/{job_id}")
            print("═"*60 + "\n")

        elif action == "confirm_submit" or result.get("status") == "ready_to_submit":
            print(f"  ✅  READY TO SUBMIT")
            print(f"  Job   : {result.get('title')} @ {result.get('company_name')}")
            print(f"  Live  : {result.get('live_url', 'N/A')}")
            print(f"  Msg   : {result.get('message', '')[:120]}")
            print("═"*60)
            print("  → Review the form, then call: POST /confirm-submit/{job_id}")
            print("═"*60 + "\n")

        else:
            print(f"  ℹ️  NOTIFICATION: {result}")
            print("═"*60 + "\n")

    pipeline = ApplyPipeline(
        queue=queue,
        rag_retriever=retriever,
        browser_agent=agent,
        notify_cb=notify,
    )

    # ── 6. Load jobs ──────────────────────────────────────────────────────────
    from career_ops_backend.auto_apply.database.job_manager import (
        get_job_by_id,
        get_jobs_paginated,
        search_jobs,
    )

    if args.job_id:
        job = get_job_by_id(args.job_id)
        if not job:
            logger.error(f"Job id={args.job_id} not found.")
            sys.exit(1)
        jobs = [job]
    elif args.search:
        jobs = search_jobs(args.search, limit=args.limit)
        logger.info(f"Found {len(jobs)} jobs matching '{args.search}'.")
    else:
        jobs = get_jobs_paginated(offset=0, limit=args.limit)

    if not jobs:
        logger.warning("No jobs to process. Try --search or --job-id.")
        return

    # ── 7. Enqueue ────────────────────────────────────────────────────────────
    added = await queue.enqueue_batch(jobs)
    logger.info(f"Queue loaded: {added} jobs. Summary: {queue.get_summary()}")

    # ── 8. Run ────────────────────────────────────────────────────────────────
    logger.info("Starting pipeline...")
    results = await pipeline.run_all()

    # ── 9. Summary ────────────────────────────────────────────────────────────
    print("\n" + "═"*60)
    print("  PIPELINE RUN COMPLETE")
    print("═"*60)
    for r in results:
        icon = "✅" if r["status"] == "ready_to_submit" else "❌"
        print(f"  {icon} Job [{r['job_id']}]: {r['status']} — {r['message'][:80]}")
    print(f"\n  Final queue: {queue.get_summary()}")
    print("═"*60)


if __name__ == "__main__":
    asyncio.run(main())
