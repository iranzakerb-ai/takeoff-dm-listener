from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("takeoff.instagram_dm")

SESSION_FILE = Path("ig_session.json")
DEFAULT_TAKEOFF_ENDPOINTS = [
    "https://takeoff-seven-puce.vercel.app",
]


def _get_credentials() -> tuple[str, str]:
    username = str(os.getenv("IG_USERNAME") or "takeoff.agent").strip()
    password = str(os.getenv("IG_PASSWORD") or "Mohamad2").strip()
    return username, password


def init_instagram_client(test_only: bool = False, sessionid: str | None = None):
    from instagrapi import Client

    username, password = _get_credentials()
    cl = Client()
    cl.delay_range = [2, 5]

    sid = sessionid or os.getenv("IG_SESSIONID", "").strip()
    if sid:
        logger.info("در حال ورود مستقیم از طریق sessionid کوکی...")
        cl.login_by_sessionid(sid)
        cl.dump_settings(SESSION_FILE)
        logger.info(f"ورود با sessionid موفق بود! نشست در {SESSION_FILE} ذخیره شد.")
        return cl

    if SESSION_FILE.exists():
        try:
            logger.info(f"بارگذاری نشست از {SESSION_FILE}...")
            cl.load_settings(SESSION_FILE)
            if cl.user_id:
                logger.info(f"نشست بارگذاری شد. شناسه کاربری: {cl.user_id}")
                return cl
        except Exception as exc:
            logger.warning(f"خطا در بارگذاری {SESSION_FILE}: {exc}")

    raise RuntimeError("نشست معتبر یافت نشد. نیاز به sessionid جدید برای ورود است.")


def extract_instagram_url(message: Any) -> str | None:
    """
    استخراج دقیق لینک ریلز یا پست از پیام‌های دایرکت
    پشتیبانی از: clip, media_share, xma_share, xma_clip, متن
    """
    # 1. ریلز ارسالی از طریق دکمه Share اینستاگرام (XMA Clip)
    xma = getattr(message, "xma_share", None)
    if xma:
        video_url = getattr(xma, "video_url", None) or (xma.get("video_url") if isinstance(xma, dict) else "") or ""
        preview_url = getattr(xma, "preview_url", None) or (xma.get("preview_url") if isinstance(xma, dict) else "") or ""
        target = f"{video_url} {preview_url}"
        match = re.search(r"instagram\.com/(?:reel|p)/([A-Za-z0-9_-]+)", target)
        if match:
            return f"https://www.instagram.com/reel/{match.group(1)}/"

    # 2. شیء مستقیم clip
    clip = getattr(message, "clip", None)
    if clip:
        code = getattr(clip, "code", None)
        if code:
            return f"https://www.instagram.com/reel/{code}/"

    # 3. شیء media_share
    media_share = getattr(message, "media_share", None)
    if media_share:
        code = getattr(media_share, "code", None)
        if code:
            return f"https://www.instagram.com/p/{code}/"

    # 4. متن پیام
    text = getattr(message, "text", "") or ""
    match = re.search(r"https?://(?:www\.)?instagram\.com/(?:reel|p)/([A-Za-z0-9_-]+)", text)
    if match:
        return f"https://www.instagram.com/reel/{match.group(1)}/"

    return None


def submit_to_takeoff(reel_url: str, niche: str = "عمومی") -> tuple[bool, str]:
    """
    ارسال ریلز به موتور تحلیل Takeoff و پردازش ۱۷ مرحله‌ای تا ذخیره نهایی در Supabase
    """
    endpoints = []
    env_ep = os.getenv("TAKEOFF_API", "").strip()
    if env_ep:
        endpoints.append(env_ep.rstrip("/"))
    endpoints.extend(DEFAULT_TAKEOFF_ENDPOINTS)

    last_error = "all_endpoints_failed"

    for ep in endpoints:
        try:
            logger.info(f"ارسال ریلز {reel_url} به اندپوینت: {ep}")
            start_resp = requests.post(
                f"{ep}/v4/media-jobs",
                json={
                    "url": reel_url,
                    "niche": niche,
                    "source": "android_share_v4",
                    "force_refresh": False,
                },
                timeout=35,
            )
            if start_resp.status_code not in (200, 201):
                last_error = f"start_failed_status_{start_resp.status_code}"
                continue

            job_data = start_resp.json()
            job_id = job_data.get("job_id")
            token = job_data.get("poll_token")

            if job_data.get("status") == "completed":
                status = job_data.get("promotion_status", "COMPLETED")
                return True, f"تحلیل از قبل در حافظه موجود بود ({status})."

            if not job_id or not token:
                last_error = "missing_job_token"
                continue

            logger.info(f"جاب {job_id} با موفقیت در صف ثبت شد. اجرای خط لوله چندوجهی...")
            
            # پیشبرد مراحل تحلیل تا اتمام کامل (۱۷ مرحله)
            for step in range(15):
                proc_resp = requests.post(
                    f"{ep}/v4/media-jobs/{job_id}/process",
                    json={"token": token},
                    timeout=180,
                )
                if proc_resp.status_code != 200:
                    last_error = f"process_failed_status_{proc_resp.status_code}"
                    break

                res_data = proc_resp.json()
                token = res_data.get("poll_token") or token
                status = res_data.get("status")
                stage = res_data.get("display_stage") or res_data.get("stage")
                progress = res_data.get("overall_progress_percent") or res_data.get("progress", 0)
                logger.info(f"وضعیت جاب {job_id}: {status} | مرحله: {stage} ({progress}%)")

                if status == "completed":
                    promotion = res_data.get("promotion_status") or "SAVED"
                    return True, f"تحلیل ۱۰۰٪ کامل شد. وضعیت ارتقا: {promotion}. ذخیره در سوپابیس انجام شد."
                elif status in ("failed", "dead_letter"):
                    err = res_data.get("error_code") or "failed"
                    return False, f"خطا در تحلیل: {err}"

                time.sleep(1)

            if status == "completed":
                return True, "تحلیل با موفقیت انجام شد."

        except Exception as e:
            last_error = str(e)
            logger.warning(f"خطا در ارتباط با {ep}: {e}")

    return False, last_error


def start_health_server(port: int = 8080):
    """
    راه‌اندازی وب‌سرور سبک برای هماهنگی با پلتفرم‌های ابری (Render, Koyeb, Hugging Face)
    """
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import threading

    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(b'{"status":"ok","service":"takeoff-instagram-dm-worker"}')

        def log_message(self, format, *args):
            return

    def _serve():
        try:
            server = ThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
            logger.info(f"وب‌سرور سلامت ورکر روی پورت {port} فعال شد.")
            server.serve_forever()
        except Exception as e:
            logger.warning(f"خطا در راه‌اندازی سرور پورت {port}: {e}")

    t = threading.Thread(target=_serve, daemon=True)
    t.start()


def run_worker(poll_interval: int = 20, sessionid: str | None = None, duration: int = 0):
    port = int(os.getenv("PORT", "8080"))
    start_health_server(port)

    cl = init_instagram_client(sessionid=sessionid)
    my_user_id = str(cl.user_id)
    logger.info(f"ربات دایرکت با موفقیت اجرا شد. یوزر آیدی ربات: {my_user_id}")
    processed_message_ids: set[str] = set()
    start_time = time.time()

    # کش محلی شناسه‌ها برای جلوگیری از پردازش تکراری
    cache_file = Path("processed_dms.json")
    if cache_file.exists():
        try:
            processed_message_ids.update(json.loads(cache_file.read_text(encoding="utf-8")))
        except Exception:
            pass

    def _save_cache():
        try:
            cache_file.write_text(json.dumps(list(processed_message_ids)[-500:], ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    while True:
        if duration > 0 and (time.time() - start_time) >= duration:
            logger.info(f"مدت زمان تعیین‌شده ({duration} ثانیه) پایان یافت. خروج تمیز برای نوبت بعدی.")
            break

        try:
            threads = cl.direct_threads(amount=10)
            for thread in threads:
                thread_id = thread.id
                for msg in thread.messages:
                    msg_id = str(msg.id)
                    sender_id = str(msg.user_id)

                    if msg_id in processed_message_ids:
                        continue
                    if sender_id == my_user_id:
                        continue

                    reel_url = extract_instagram_url(msg)
                    if reel_url:
                        logger.info(f"پیام جدید از {sender_id}: {reel_url}")
                        clean_url = reel_url.replace("https://www.", "").replace("https://", "").replace("http://", "")
                        shortcode = clean_url.strip("/").split("/")[-1]

                        # اعلان آنی دریافت ریلز (بدون هیچ پیام خروجی در اینستاگرام)
                        try:
                            requests.post(
                                "https://ntfy.sh/takeoff_reels_alerts",
                                data=f"ریلز جدید ({shortcode}) دریافت شد و در حال آنالیز چندوجهی و ثبت در سوپابیس است...".encode("utf-8"),
                                headers={
                                    "Title": "ریلز جدید دریافت شد! 🚀".encode("utf-8"),
                                    "Priority": "high",
                                    "Tags": "rocket,movie_camera",
                                },
                                timeout=5,
                            )
                        except Exception as ne:
                            logger.debug(f"عدم ارسال نوتیفیکیشن بیرونی: {ne}")

                        logger.info(f"شروع پردازش چندوجهی و ثبت در مخزن سوپابیس برای ریلز {shortcode}...")
                        success, detail = submit_to_takeoff(reel_url)
                        if success:
                            logger.info(f"✅ ریلز {shortcode} با موفقیت تحلیل و الگوهای ویروسی در سوپابیس ذخیره شد: {detail}")
                            try:
                                requests.post(
                                    "https://ntfy.sh/takeoff_reels_alerts",
                                    data=f"تحلیل ریلز {shortcode} ۱۰۰٪ کامل شد و در مخزن ذخیره گردید ✅".encode("utf-8"),
                                    headers={
                                        "Title": "تحلیل و ثبت در مخزن کامل شد! ✅".encode("utf-8"),
                                        "Priority": "default",
                                        "Tags": "white_check_mark,sparkles",
                                    },
                                    timeout=5,
                                )
                            except Exception:
                                pass
                        else:
                            logger.error(f"⚠️ خطا در تحلیل ریلز {shortcode}: {detail}")

                        logger.info("حالت کاملاً بی‌صدا: هیچ پاسخی در دایرکت اینستاگرام ارسال نشد (تضمین عدم اسپم/بلاک شدن اکانت).")

                    processed_message_ids.add(msg_id)
                    _save_cache()

            time.sleep(poll_interval)
        except KeyboardInterrupt:
            logger.info("خروج از ربات.")
            break
        except Exception as exc:
            logger.error(f"خطای موقت در حلقه دایرکت: {exc}")
            time.sleep(poll_interval * 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Takeoff Instagram DM Listener")
    parser.add_argument("--test-login", action="store_true", help="فقط تست لاگین و ذخیره سشن")
    parser.add_argument("--sessionid", type=str, default="", help="ورود مستقیم با کوکی sessionid")
    parser.add_argument("--interval", type=int, default=20, help="فاصله بررسی دایرکت به ثانیه")
    parser.add_argument("--duration", type=int, default=0, help="مدت زمان کل اجرا به ثانیه (۰ برای نامحدود)")
    args = parser.parse_args()

    if args.test_login:
        client = init_instagram_client(test_only=True, sessionid=args.sessionid or None)
        print("لاگین موفقیت‌آمیز بود! فایل ig_session.json ایجاد شد.")
    else:
        run_worker(poll_interval=args.interval, sessionid=args.sessionid or None, duration=args.duration)
