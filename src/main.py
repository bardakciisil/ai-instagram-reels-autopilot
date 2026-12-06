"""Faz 5: the daily pipeline. Idempotent and resumable: every step is saved to Firestore for today's date.

Usage:
  python -m src.main                 # full run (prompt -> video -> publish)
  python -m src.main --dry-run       # prompt + video, but do not publish
  python -m src.main --prompt-only   # only generate and print a prompt + caption (nothing saved)
"""
import argparse
import sys
import time
import traceback

from . import instagram, notify, prompt_engine, state, storage, video_gen

MAX_VIDEO_ATTEMPTS = 3


def run(dry_run: bool) -> None:
    day = state.today()
    run_doc = state.get_run(day)
    if run_doc.get("status") == "published":
        print(f"{day}: already published ({run_doc.get('permalink')}), nothing to do.")
        return

    resuming = " (kaldığı yerden devam)" if run_doc.get("status") else ""
    notify.send(f"🎬 Bugünün Reels'i hazırlanıyor{resuming} ({day})" + (" — deneme, paylaşılmayacak" if dry_run else ""))

    step = "token"
    try:
        if not dry_run and instagram.refresh_token_if_needed():
            print("Instagram token refreshed.")

        recent = [r for r in state.recent_runs(30) if r]
        tried: set[str] = set(run_doc.get("blocked_combos", []))

        # 1-2. prompt + video (a new prompt is generated if Veo blocks one)
        step = "video"
        attempt = run_doc.get("attempts", 0)
        while not run_doc.get("video_uri"):
            if attempt >= MAX_VIDEO_ATTEMPTS:
                raise RuntimeError(f"Veo blocked/failed {attempt} prompts today")
            attempt += 1
            if not run_doc.get("prompt") or run_doc.get("prompt_blocked"):
                step = "prompt"
                combo = prompt_engine.pick_combo(recent, exclude=tried)
                content = prompt_engine.generate(combo, recent)
                run_doc.update(
                    combo=combo, combo_key=combo["key"], prompt=content["prompt"], title=content["title"],
                    caption=content["full_caption"], prompt_blocked=False,
                )
                state.save_run(day, **{k: run_doc[k] for k in ("combo", "combo_key", "prompt", "title", "caption", "prompt_blocked")})
                print(f"Prompt: {content['title']}")
                notify.send(f"📝 Konu: {content['title']}\nVideo üretiliyor…")
            step = "video"
            try:
                uri = video_gen.generate(run_doc["prompt"], day, attempt)
                run_doc.update(video_uri=uri)
                state.save_run(day, video_uri=uri, attempts=attempt, status="video_ready")
                print(f"Video: {uri}")
            except video_gen.VideoTransient as e:
                print(f"Transient: {e} — retrying in 90 s")
                state.save_run(day, attempts=attempt)
                time.sleep(90)
            except video_gen.VideoBlocked as e:
                print(f"Blocked: {e}")
                tried.add(run_doc.get("combo_key", ""))
                run_doc["prompt_blocked"] = True
                state.save_run(day, attempts=attempt, prompt_blocked=True, blocked_combos=sorted(tried))

        if dry_run:
            notify.send(f"🧪 Dry run tamam ({day})\n{run_doc['title']}\n{run_doc['video_uri']}\n\n{run_doc['caption']}")
            return

        # 3. public URL
        step = "storage"
        url = storage.signed_url(run_doc["video_uri"])

        # 4. publish
        step = "instagram"
        container = instagram.create_container(url, run_doc["caption"])
        state.save_run(day, container_id=container, status="processing")
        instagram.wait_until_ready(container)
        media_id, permalink = instagram.publish(container)
        state.save_run(day, media_id=media_id, permalink=permalink, status="published")
        print(f"Published: {permalink}")
        notify.send(f"✅ Reels yayında ({day})\n{run_doc['title']}\n{permalink}")

    except Exception as e:
        traceback.print_exc()
        state.save_run(day, status="failed", error=f"{step}: {e}"[:1000])
        notify.send(f"❌ Pink World otomasyonu hata verdi ({day})\nAdım: {step}\n{str(e)[:500]}")
        raise


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--prompt-only", action="store_true")
    args = ap.parse_args()
    if args.prompt_only:
        combo = prompt_engine.pick_combo([])
        out = prompt_engine.generate(combo, [])
        print(f"COMBO: {combo}\n\nPROMPT:\n{out['prompt']}\n\nCAPTION:\n{out['full_caption']}")
        return 0
    try:
        run(dry_run=args.dry_run)
        return 0
    except Exception:  # noqa: BLE001
        return 1


if __name__ == "__main__":
    sys.exit(main())
