"""
Google Sheets DB — gọi Google Apps Script Web App.
Thay thế hoàn toàn Supabase, không cần Service Account hay gspread.

Cần 2 biến môi trường:
  GOOGLE_WEBAPP_URL   — URL của Apps Script Web App sau khi deploy
  WEBAPP_SECRET       — Token bắt buộc, khớp với SECRET_TOKEN trong Script Properties
"""
import os
import httpx

_WEBAPP_URL = os.getenv("GOOGLE_WEBAPP_URL", "")
_SECRET     = os.getenv("WEBAPP_SECRET", "")

# Timeout cho mỗi lần gọi Web App (Sheets đôi khi chậm)
_TIMEOUT = 30


def _post(action: str, **body) -> dict | list:
    """Gọi API và kiểm tra lỗi do Apps Script trả về trong JSON."""
    if not _WEBAPP_URL or not _SECRET:
        raise RuntimeError("Cần cấu hình GOOGLE_WEBAPP_URL và WEBAPP_SECRET")
    resp = httpx.post(
        _WEBAPP_URL,
        json={**body, "action": action, "token": _SECRET},
        timeout=_TIMEOUT,
        follow_redirects=True,
    )
    resp.raise_for_status()
    try:
        result = resp.json()
    except ValueError:
        raise RuntimeError(f"Apps Script trả về phản hồi không phải JSON ({action})") from None
    if isinstance(result, dict) and ("error" in result or result.get("ok") is False):
        raise RuntimeError(f"Apps Script từ chối yêu cầu {action}: {result.get('error')}")
    return result


def check_connection():
    if _post("check_connection") != {"ok": True}:
        raise RuntimeError("Apps Script trả về xác nhận kết nối không hợp lệ")


def clear_history():
    _post("clear_history")


# ── Source Pages ───────────────────────────────────────────

def get_active_source_pages() -> list[dict]:
    return _post("get_active_sources")


def update_source_page_scraped_at(page_id: str, scraped_at: str):
    """page_id ở đây là fb_page_url."""
    _post("update_source_scraped_at", page_url=page_id, scraped_at=scraped_at)


# ── Destination Pages ──────────────────────────────────────

def get_destination_pages_by_group(group_id: str) -> list[dict]:
    return _post("get_destinations", group_id=group_id)


# ── Dedup ──────────────────────────────────────────────────

def is_post_exists(fb_post_id: str) -> bool:
    result = _post("is_dedup", fb_post_id=fb_post_id)
    return result.get("exists", False)


def save_dedup(fb_post_id: str, source_page_id: str,
               destination_page_id: str):
    _post("save_dedup",
          fb_post_id=fb_post_id,
          source_page_id=source_page_id,
          destination_page_id=destination_page_id)


# ── Schedule tracking ──────────────────────────────────────

def get_dest_last_scheduled(destination_page_id: str) -> str | None:
    result = _post("get_last_scheduled", dest_page_id=destination_page_id)
    return result.get("last_scheduled_at")


def update_dest_last_scheduled(destination_page_id: str,
                                scheduled_at: str):
    _post("update_last_scheduled",
          dest_page_id=destination_page_id,
          last_scheduled_at=scheduled_at)


# ── Logs ───────────────────────────────────────────────────

def save_log(scheduled_post_id: str | None, fb_post_id: str,
             destination_page_id: str, result: str,
             error_message: str | None = None,
             source_page_url: str | None = None,
             post_url: str | None = None):
    _post("save_log",
          fb_post_id=fb_post_id,
          destination_page_id=destination_page_id,
          result=result,
          error_message=error_message or "",
          source_page_url=source_page_url or "",
          post_url=post_url or "")


# ── Apify Keys ─────────────────────────────────────────────

def get_active_apify_key(_safe_limit: int = 450) -> str | None:
    result = _post("get_apify_key")
    return result.get("api_key")


def increment_apify_key_usage(api_key: str, count: int = 1):
    _post("increment_apify_usage", api_key=api_key, count=count)


def mark_apify_key_exhausted(api_key: str):
    """Đánh dấu key lỗi/hết quota bằng cách đẩy usage lên cao để không được chọn nữa."""
    _post("increment_apify_usage", api_key=api_key, count=500)
