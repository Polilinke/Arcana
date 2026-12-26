"""Native Windows toast notifications with a clean optional-dependency fallback."""
from __future__ import annotations

def show_toast(title:str,message:str)->bool:
    try:
        from winotify import Notification
        toast=Notification(app_id="Arcana",title=str(title)[:120],msg=str(message)[:400])
        toast.show()
        return True
    except Exception:
        return False
