import io
import sys

from PIL import Image, ImageDraw

SENSITIVE = ("password", "credential", "sign in", "log in", "private browsing",
             "incognito", "inprivate", "bitwarden", "1password", "keepass")


def selected_window(hwnd):
    if sys.platform != "win32":
        raise RuntimeError("Selected-window capture requires Windows.")
    import win32gui
    if not hwnd or not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
        raise ValueError("The selected window is hidden or no longer available.")
    title = win32gui.GetWindowText(hwnd)
    if not title or any(term in title.casefold() for term in SENSITIVE):
        raise ValueError("The selected window may contain sensitive data.")
    # MSS samples visible pixels. Give the target focus and verify it before reading.
    win32gui.SetForegroundWindow(hwnd)
    if win32gui.GetForegroundWindow() != hwnd:
        raise RuntimeError("Bring the selected window to the foreground and try again.")
    return win32gui.GetWindowRect(hwnd)


def capture(rect):
    import mss
    left, top, right, bottom = rect
    if not 1 <= right - left <= 7680 or not 1 <= bottom - top <= 4320:
        raise ValueError("Choose a visible capture area within 7680 × 4320.")
    with mss.mss() as source:
        display = source.monitors[0]
        left, top = max(left, display["left"]), max(top, display["top"])
        right = min(right, display["left"] + display["width"])
        bottom = min(bottom, display["top"] + display["height"])
        if left >= right or top >= bottom:
            raise ValueError("The capture area is outside the display.")
        frame = source.grab({"left": left, "top": top, "width": right-left, "height": bottom-top})
    return Image.frombytes("RGB", frame.size, frame.rgb)


def png(image, redaction="", thumbnail=False):
    image = image.copy()
    if redaction.strip():
        try:
            x, y, w, h = map(int, redaction.split(","))
        except ValueError:
            raise ValueError("Redaction requires x, y, width, height in image pixels.") from None
        if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > image.width or y + h > image.height:
            raise ValueError("The redaction rectangle is outside the captured image.")
        ImageDraw.Draw(image).rectangle((x, y, x+w-1, y+h-1), fill="black")
    if thumbnail:
        image.thumbnail((1440, 1024))
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
