# Bilibili Cookie Setup

Some Bilibili videos return HTTP 412 Precondition Failed unless yt-dlp can use a
valid browser session. For those videos, configure one of the options below.

## Option A - Browser Cookies

1. Log in to Bilibili in Chrome or Edge.
2. Close every Chrome or Edge window so the cookie database is not locked.
3. In `.env`, set one of:

```env
BILIBILI_COOKIES_FROM_BROWSER=chrome
```

or:

```env
BILIBILI_COOKIES_FROM_BROWSER=edge
```

4. Retry the smoke download:

```powershell
python apps/api-python/scripts/smoke_download.py "https://www.bilibili.com/video/BV..." --output-dir storage/manual-download-smoke/bilibili-real
```

## Option B - Cookie File

1. Export Bilibili cookies from your logged-in browser in Netscape cookie format.
2. Save the file outside git, for example:

```text
C:\Users\ACER\Desktop\bilibili-cookies.txt
```

3. In `.env`, set:

```env
BILIBILI_COOKIE_FILE=C:\Users\ACER\Desktop\bilibili-cookies.txt
```

4. Retry the smoke download.

## Expected Result

The smoke script should create:

- `video.mp4`
- `audio.wav`
- `download_metadata.json`
- `smoke_download_report.json`

If it still fails with 412, the cookies are missing, expired, locked by the
browser, or not from a Bilibili logged-in session.
