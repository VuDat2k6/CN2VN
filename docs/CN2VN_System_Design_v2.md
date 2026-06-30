# CN2VN Video Agent — Thiết kế hệ thống Production-Ready

> **Phiên bản:** 2.0 — Story Series Focus + Free Stack + E2E Test Suite
> **Tác giả:** Senior System Architect Agent
> **Cập nhật:** Tích hợp 3 repo open-source (autotranslate, Auto-Synced-Translated-Dubs, autosub), chuyển hướng tập trung vào story/drama series, stack hoàn toàn miễn phí / local, bổ sung bộ E2E test cho từng flow.
> **Lưu ý đạo đức:** Hệ thống hỗ trợ bản địa hóa nội dung có giá trị gia tăng — không nhằm mục đích reup hàng loạt hoặc vi phạm bản quyền.

---

## Mục lục

1. [Tổng quan hệ thống](#1-tổng-quan-hệ-thống)
2. [Kiến trúc hệ thống](#2-kiến-trúc-hệ-thống)
3. [Open-source Repos tích hợp](#3-open-source-repos-tích-hợp)
4. [Danh sách các Agent](#4-danh-sách-các-agent)
5. [Pipeline xử lý video](#5-pipeline-xử-lý-video)
6. [Database Schema](#6-database-schema)
7. [API Design](#7-api-design)
8. [Risk & Safety Design](#8-risk--safety-design)
9. [Technology Stack](#9-technology-stack)
10. [Roadmap triển khai](#10-roadmap-triển-khai)
11. [E2E Test Suite](#11-e2e-test-suite)
12. [Những điểm cần cẩn thận](#12-những-điểm-cần-cẩn-thận)

---

## 1. Tổng quan hệ thống

### 1.1. Định hướng nội dung (v2.0)

Sau phân tích thực tế, hệ thống CN2VN tập trung vào **story series / drama ngắn theo tập** thay vì video viral đơn lẻ. Lý do:

- Video story/drama không có nhạc nền → rủi ro bản quyền thấp hơn đáng kể.
- Khán giả follow theo tập → retention và subscriber growth ổn định hơn.
- Nội dung hội thoại thuần → ASR và TTS đạt chất lượng tốt nhất.
- Kịch bản hài hước cuộc sống hàng ngày → dễ bản địa hóa, phù hợp văn hóa Việt.
- Series theo tập tạo được thói quen xem và cộng đồng theo dõi.

**Loại nội dung ưu tiên:**

| Loại | Ví dụ | Lý do |
|---|---|---|
| Drama hài văn phòng | Thúy Loi, nhân viên vs sếp | Phổ biến, dễ hiểu, không nhạc |
| Slice-of-life | Cuộc sống sinh viên, ký túc xá | Gần gũi, hội thoại tự nhiên |
| Sitcom gia đình | Quan hệ mẹ chồng nàng dâu | Cảm xúc, dễ chia sẻ |
| Phim ngắn kể chuyện | Mini drama 5–10 phút | Nội dung đủ sâu cho dubbing |

**Loại nội dung tránh:**

- Video có nhạc nền nổi bật (MV, karaoke, vlog có OST).
- Clip reaction/review có cảnh phim bản quyền.
- Nội dung idol/KOL/celeb (rủi ro nhân thân).
- Video tin tức hoặc thời sự (nhạy cảm chính trị).

### 1.2. Hệ thống giải quyết vấn đề gì?

- **Rào cản ngôn ngữ:** Nội dung story series Trung Quốc chất lượng cao không tiếp cận được khán giả Việt vì không có bản lồng tiếng.
- **Chi phí sản xuất:** Tự động hóa ASR → dịch → TTS → sync → export giúp 1 người có thể quản lý 10–20 tập/tuần.
- **Rủi ro pháp lý:** Mọi bước đều có checkpoint duyệt thủ công, không auto-publish.
- **Chất lượng đồng bộ:** Sử dụng Auto-Synced repo để stretch/shrink audio TTS khớp chính xác timestamp SRT gốc — giải quyết triệt để vấn đề timing drift.

### 1.3. User flow tổng thể

```
[Nhập kênh / URL series Bilibili]
         ↓
[Series Tracker Agent]
  - Phát hiện tập mới (numbered hoặc narrative)
  - Chấm điểm series_score từ CN metrics + VN metrics
  - Gợi ý có nên tiếp tục không
         ↓
[Source Agent — gợi ý URL cụ thể của tập mới]
         ↓
[Risk Check Agent — bắt buộc]
  - Kiểm tra nhạc nền, watermark, bản quyền
  - Score ≥ 9: block; 6–8: cảnh báo; 0–5: cho phép
         ↓
[Dashboard → Người dùng duyệt URL + xem risk report]
         ↓
[yt-dlp tải video.mp4 + audio.wav]
         ↓
[Dubbing Pipeline]
  ├── faster-whisper ASR → transcript_zh.srt
  ├── LLM dịch → translation_vi.srt (có timestamp)
  ├── edge-tts TTS từng segment → audio clips
  ├── Auto-Synced: stretch/shrink audio → sync hoàn hảo
  └── FFmpeg mix voiceover → dubbed.mp4
         ↓
[Video Transform Pipeline]
  ├── Pillarbox/letterbox thêm nền
  ├── Overlay logo kênh nhỏ
  ├── Thêm nhạc nền nhỏ (free music, vol 8%)
  └── Burn-in subtitle tiếng Việt → final.mp4
         ↓
[Metadata Agent]
  - Tạo title/description/hashtag từ SRT
         ↓
[Dashboard → Người dùng review transcript + preview]
         ↓
[Người dùng chỉnh metadata → Approve]
         ↓
[Upload YouTube private / TikTok manual]
         ↓
[Người dùng xem trên platform → Public]
```

### 1.4. Các vai trò người dùng

| Role | Quyền hạn |
|---|---|
| **Admin** | Cấu hình hệ thống, API keys, override mọi quyết định, unlock video bị block |
| **Editor** | Tạo jobs, duyệt risk, chỉnh transcript, chỉnh metadata, trigger publish |
| **Viewer** | Chỉ xem dashboard và trạng thái jobs |

---

## 2. Kiến trúc hệ thống

### 2.1. Sơ đồ kiến trúc

```
┌──────────────────────────────────────────────────────────┐
│                      CLIENT LAYER                         │
│   Next.js 14 (App Router)  ·  Tailwind  ·  Shadcn UI    │
└────────────────────────┬─────────────────────────────────┘
                         │ HTTPS + WebSocket
┌────────────────────────▼─────────────────────────────────┐
│                   BACKEND API LAYER                        │
│   NestJS (Node.js + TypeScript)                           │
│   ├── Auth (JWT + Role Guard)                             │
│   ├── Series Module                                       │
│   ├── Source Module                                       │
│   ├── VideoJob Module                                     │
│   ├── Review Module                                       │
│   └── Publishing Module                                   │
└──────────┬──────────────────────┬────────────────────────┘
           │                      │
           ▼                      ▼
┌──────────────────┐   ┌──────────────────────┐
│   PostgreSQL 16  │   │   Redis 7             │
│   (Primary DB)   │   │   ├── Job Queue       │
└──────────────────┘   │   └── Cache           │
                       └──────────┬────────────┘
                                  │ Queue
┌─────────────────────────────────▼────────────────────────┐
│                   WORKER LAYER (Python 3.11)              │
│                                                           │
│  ┌──────────────────────────────────────────────────┐    │
│  │  Pipeline Worker (Celery)                        │    │
│  │  ├── yt-dlp  (download)                          │    │
│  │  ├── faster-whisper  (ASR)                       │    │
│  │  ├── Ollama/OpenAI  (translate)                  │    │
│  │  ├── edge-tts  (TTS)                             │    │
│  │  ├── Auto-Synced lib  (stretch/shrink + mix)     │    │
│  │  └── FFmpeg  (transform + export)                │    │
│  └──────────────────────────────────────────────────┘    │
│                                                           │
│  ┌──────────────────┐   ┌──────────────────────────┐    │
│  │  Series Tracker  │   │  Metadata Agent          │    │
│  │  Worker          │   │  (LLM title/desc/tags)   │    │
│  └──────────────────┘   └──────────────────────────┘    │
└──────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────┐
│                    STORAGE (Local / MinIO)                │
│  /storage/uploads/{job_id}/   - video gốc                │
│  /storage/processing/{job_id}/- file trung gian          │
│  /storage/output/{job_id}/    - video final              │
└──────────────────────────────────────────────────────────┘
```

### 2.2. Quyết định kiến trúc quan trọng

**Tại sao một queue thống nhất (không tách BullMQ + Celery):**

Phiên bản cũ dùng BullMQ (Node.js) + Celery (Python) trên cùng Redis — gây conflict và khó debug. Phiên bản 2.0 dùng **Celery duy nhất** cho toàn bộ async job. NestJS chỉ gọi HTTP sang Python FastAPI để submit job, Python tự quản lý queue.

```
NestJS API ──HTTP──▶ Python FastAPI ──▶ Celery Queue (Redis)
                                              │
                                     Celery Worker consume
```

**Tại sao Local-first:**

Storage dùng MinIO local (S3-compatible). Khi cần scale lên cloud, chỉ đổi endpoint S3 — code không thay đổi. Chi phí dev = $0.

**TikTok upload:**

TikTok Content Publishing API chỉ available cho đối tác. Trong MVP và production nhỏ, upload TikTok thực hiện **thủ công** qua TikTok Studio sau khi đã có file final.mp4 sẵn sàng. Hệ thống chỉ cần thông báo "file ready, path: /storage/output/xxx/final.mp4".

---

## 3. Open-source Repos tích hợp

> **Nguyên tắc tích hợp:** Không fork và copy code nguyên — dùng `git submodule` hoặc `pip install git+` để có thể nhận update từ upstream. Chỉ override những phần cần điều chỉnh cho CN2VN.

---

### 3.1. autotranslate — ASR + Dịch

| | |
|---|---|
| **GitHub** | https://github.com/lewangdev/autotranslate |
| **License** | MIT |
| **Vai trò** | Bước 2 (ASR tiếng Trung) + Bước 3 (Dịch sang tiếng Việt) |
| **Stars** | ~2k (tính đến mid-2024) |

**Cách tích hợp vào project:**

```bash
# Trong apps/api-python/

# Cách 1: git submodule (khuyến nghị — nhận được update)
git submodule add https://github.com/lewangdev/autotranslate vendor/autotranslate
git submodule update --init --recursive

# Cách 2: pip install trực tiếp từ GitHub
pip install git+https://github.com/lewangdev/autotranslate.git

# Cách 3: Clone để đọc code, tự implement lại phần cần dùng
git clone https://github.com/lewangdev/autotranslate /tmp/autotranslate-ref
```

**Phần code cụ thể cần lấy từ repo này:**

```
autotranslate/
├── autotranslate.py        ← Logic chính: load model, transcribe, translate
├── utils/
│   ├── subtitle.py         ← Parse và xuất SRT với timestamp
│   └── translator.py       ← Gọi OpenAI/Ollama để dịch theo batch
└── requirements.txt        ← Danh sách dependencies
```

**Wrapper cho CN2VN** — file `apps/api-python/pipeline/asr.py`:

```python
# apps/api-python/pipeline/asr.py
# Wrapper tích hợp autotranslate vào pipeline CN2VN

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../vendor/autotranslate'))

from faster_whisper import WhisperModel
from typing import List
from dataclasses import dataclass

@dataclass
class SRTSegment:
    index: int
    start: float   # seconds
    end: float     # seconds
    text: str

def transcribe_zh(
    audio_path: str,
    model_size: str = "large-v2",
    device: str = "cuda",
    compute_type: str = "float16"
) -> List[SRTSegment]:
    """
    Chạy faster-whisper ASR trên audio tiếng Trung.
    Source: autotranslate repo (lewangdev/autotranslate)
    CN2VN override: force language="zh", thêm word_timestamps=True
    """
    model = WhisperModel(model_size, device=device, compute_type=compute_type)

    segments, info = model.transcribe(
        audio_path,
        language="zh",           # CN2VN: force tiếng Trung
        word_timestamps=True,    # CN2VN: cần timestamp chi tiết để sync
        vad_filter=True,         # Lọc khoảng im lặng
        vad_parameters={
            "min_silence_duration_ms": 500
        }
    )

    result = []
    for i, seg in enumerate(segments):
        result.append(SRTSegment(
            index=i + 1,
            start=seg.start,
            end=seg.end,
            text=seg.text.strip()
        ))

    return result


def translate_to_vi(
    segments: List[SRTSegment],
    llm_provider: str = "ollama",  # "ollama" | "openai"
    model: str = "qwen2:7b",
    batch_size: int = 5
) -> List[SRTSegment]:
    """
    Dịch transcript từ tiếng Trung sang tiếng Việt.
    Source: autotranslate/utils/translator.py (lewangdev/autotranslate)
    CN2VN override: prompt riêng cho story/drama, batch context
    """
    # CN2VN system prompt — khác với prompt gốc trong autotranslate
    SYSTEM_PROMPT = """Bạn là dịch giả chuyên nghiệp dịch kịch bản hài hước
cuộc sống từ tiếng Trung sang tiếng Việt.
Quy tắc:
1. Dịch tự nhiên theo nghĩa, không dịch word-by-word
2. Giữ tên riêng, địa danh ở dạng phiên âm phổ biến
3. Giữ ngắn — tối đa 120% độ dài câu gốc
4. Giữ sắc thái hài hước, tự nhiên như người Việt nói chuyện
5. KHÔNG thêm giải thích hay chú thích"""

    translated = []
    # Chia batch để có context (gửi kèm 2 segment trước/sau)
    for i in range(0, len(segments), batch_size):
        batch = segments[i:i + batch_size]
        # Build context từ batch trước (nếu có)
        context = ""
        if i > 0:
            prev = segments[max(0, i-2):i]
            context = "Context (đoạn trước): " + " | ".join(s.text for s in prev)

        texts_zh = [s.text for s in batch]
        texts_vi = _call_llm_translate(texts_zh, SYSTEM_PROMPT, context, llm_provider, model)

        for seg, vi_text in zip(batch, texts_vi):
            translated.append(SRTSegment(
                index=seg.index,
                start=seg.start,   # Giữ nguyên timestamp
                end=seg.end,       # Giữ nguyên timestamp
                text=vi_text
            ))

    return translated


def write_srt(segments: List[SRTSegment], output_path: str) -> None:
    """Xuất ra file SRT chuẩn."""
    with open(output_path, "w", encoding="utf-8") as f:
        for seg in segments:
            f.write(f"{seg.index}\n")
            f.write(f"{_format_ts(seg.start)} --> {_format_ts(seg.end)}\n")
            f.write(f"{seg.text}\n\n")


def _format_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _call_llm_translate(texts, system_prompt, context, provider, model):
    """Gọi LLM để dịch batch. Hỗ trợ Ollama và OpenAI."""
    import json
    numbered = "\n".join(f"{i+1}. {t}" for i, t in enumerate(texts))
    user_msg = f"{context}\n\nDịch các câu sau sang tiếng Việt:\n{numbered}\n\nTrả về JSON array: [\"vi_1\", \"vi_2\", ...]"

    if provider == "ollama":
        import requests
        resp = requests.post("http://localhost:11434/api/chat", json={
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_msg}
            ],
            "stream": False,
            "format": "json"
        })
        content = resp.json()["message"]["content"]
    else:  # openai
        from openai import OpenAI
        client = OpenAI()
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_msg}
            ],
            response_format={"type": "json_object"}
        )
        content = resp.choices[0].message.content

    try:
        result = json.loads(content)
        if isinstance(result, list):
            return result
        # Fallback: tìm array trong response
        for v in result.values():
            if isinstance(v, list):
                return v
    except Exception:
        pass
    # Worst case: trả về text gốc tiếng Trung để không mất segment
    return texts
```

---

### 3.2. Auto-Synced-Translated-Dubs — TTS + Sync

| | |
|---|---|
| **GitHub** | https://github.com/ThioJoe/Auto-Synced-Translated-Dubs |
| **License** | MIT |
| **Vai trò** | Bước 4 (TTS từng segment) + Bước 5 (Stretch/shrink audio khớp timestamp) |
| **Stars** | ~3.5k (tính đến mid-2024) |
| **Điểm mạnh** | Giải quyết triệt để timing drift — đây là lý do chính chọn repo này |

**Cách tích hợp vào project:**

```bash
# Trong apps/api-python/

# git submodule (khuyến nghị)
git submodule add https://github.com/ThioJoe/Auto-Synced-Translated-Dubs \
    vendor/auto-synced-dubs
git submodule update --init --recursive

# Đọc code tham khảo
git clone https://github.com/ThioJoe/Auto-Synced-Translated-Dubs /tmp/auto-synced-ref
```

**Phần code cụ thể cần lấy:**

```
Auto-Synced-Translated-Dubs/
├── Scripts/
│   ├── audio_builder.py    ← ⭐ Core: build canvas + insert segments tại timestamp
│   ├── segmentation.py     ← Tính speed_factor, stretch/shrink logic
│   └── tts_api_handler.py  ← TTS API calls (ta sẽ thay bằng edge-tts)
└── requirements.txt
```

**Wrapper cho CN2VN** — file `apps/api-python/pipeline/sync.py`:

```python
# apps/api-python/pipeline/sync.py
# Tích hợp logic từ Auto-Synced-Translated-Dubs (ThioJoe)
# Source: https://github.com/ThioJoe/Auto-Synced-Translated-Dubs/blob/main/Scripts/

import os
import asyncio
import subprocess
import tempfile
from pathlib import Path
from typing import List
from dataclasses import dataclass

import edge_tts
from pydub import AudioSegment

from pipeline.asr import SRTSegment


# ──────────────────────────────────────────────
# Constants (từ Auto-Synced, điều chỉnh cho VN)
# ──────────────────────────────────────────────
SPEED_FACTOR_MIN = 0.75   # Chậm nhất: 75% tốc độ gốc
SPEED_FACTOR_MAX = 1.40   # Nhanh nhất: 140% tốc độ gốc
MAX_RETRIES = 2            # Số lần retry rút gọn câu


@dataclass
class SyncedSegment:
    index: int
    start_ms: int
    end_ms: int
    text_vi: str
    audio_path: str
    raw_duration_ms: int
    synced_duration_ms: int
    speed_factor: float
    was_shortened: bool = False


async def tts_segment_edge(
    text: str,
    voice: str,
    output_path: str
) -> float:
    """
    Gọi edge-tts để tạo audio cho 1 segment.
    Thay thế tts_api_handler.py trong Auto-Synced repo.
    Edge-tts: miễn phí, không cần API key.
    """
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)
    audio = AudioSegment.from_file(output_path)
    return len(audio)  # duration in ms


def calculate_speed_factor(raw_ms: int, desired_ms: int) -> float:
    """
    Tính speed_factor để stretch/shrink audio về đúng duration.
    Logic từ Auto-Synced/Scripts/segmentation.py
    """
    if desired_ms <= 0:
        return 1.0
    return raw_ms / desired_ms


def clamp_speed_factor(factor: float) -> float:
    return max(SPEED_FACTOR_MIN, min(SPEED_FACTOR_MAX, factor))


def stretch_audio(input_path: str, output_path: str, speed_factor: float) -> None:
    """
    Thay đổi tốc độ audio bằng FFmpeg atempo filter.
    atempo chỉ nhận giá trị [0.5, 2.0] — cần chain nếu ngoài khoảng.
    Logic từ Auto-Synced/Scripts/audio_builder.py
    """
    # Tính chuỗi atempo filter
    filters = _build_atempo_chain(speed_factor)
    subprocess.run([
        "ffmpeg", "-y", "-i", input_path,
        "-filter:a", filters,
        output_path
    ], check=True, capture_output=True)


def _build_atempo_chain(speed_factor: float) -> str:
    """
    FFmpeg atempo chỉ chấp nhận [0.5, 2.0].
    Nếu speed_factor ngoài khoảng, cần chain nhiều atempo.
    Ví dụ: speed=0.3 → atempo=0.5,atempo=0.6
    """
    filters = []
    remaining = speed_factor
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        filters.append("atempo=0.5")
        remaining /= 0.5
    filters.append(f"atempo={remaining:.4f}")
    return ",".join(filters)


def build_audio_canvas(
    total_duration_ms: int,
    synced_segments: List[SyncedSegment]
) -> AudioSegment:
    """
    Tạo audio canvas rỗng, insert từng synced segment tại đúng timestamp.
    Đây là core logic từ Auto-Synced/Scripts/audio_builder.py
    """
    canvas = AudioSegment.silent(duration=total_duration_ms)

    for seg in synced_segments:
        seg_audio = AudioSegment.from_file(seg.audio_path)
        # Overlay segment vào canvas tại start_ms
        canvas = canvas.overlay(seg_audio, position=seg.start_ms)

    return canvas


async def build_dubbed_audio(
    segments_vi: List[SRTSegment],
    voice: str,
    output_dir: str,
    total_duration_ms: int,
    shorten_fn=None     # Callback để rút gọn câu nếu speed_factor ngoài khoảng
) -> str:
    """
    Pipeline đầy đủ: SRT segments → dubbed_audio.wav
    Kết hợp logic từ cả 2 repo.
    """
    os.makedirs(output_dir, exist_ok=True)
    synced_segments = []

    for seg in segments_vi:
        desired_ms = int((seg.end - seg.start) * 1000)
        text = seg.text
        retries = 0
        audio_path = os.path.join(output_dir, f"seg_{seg.index:04d}_raw.wav")
        synced_path = os.path.join(output_dir, f"seg_{seg.index:04d}_synced.wav")
        was_shortened = False

        while retries <= MAX_RETRIES:
            # 1. TTS
            raw_ms = await tts_segment_edge(text, voice, audio_path)

            # 2. Tính speed_factor
            factor = calculate_speed_factor(raw_ms, desired_ms)
            clamped = clamp_speed_factor(factor)

            if abs(factor - clamped) < 0.001:
                # Speed factor trong khoảng cho phép → stretch/shrink
                stretch_audio(audio_path, synced_path, clamped)
                synced_segments.append(SyncedSegment(
                    index=seg.index,
                    start_ms=int(seg.start * 1000),
                    end_ms=int(seg.end * 1000),
                    text_vi=text,
                    audio_path=synced_path,
                    raw_duration_ms=raw_ms,
                    synced_duration_ms=desired_ms,
                    speed_factor=clamped,
                    was_shortened=was_shortened
                ))
                break
            else:
                # Ngoài khoảng → thử rút gọn câu
                if retries >= MAX_RETRIES or shorten_fn is None:
                    # Hết retry: dùng clamped factor (chấp nhận lệch nhẹ)
                    stretch_audio(audio_path, synced_path, clamped)
                    synced_segments.append(SyncedSegment(
                        index=seg.index,
                        start_ms=int(seg.start * 1000),
                        end_ms=int(seg.end * 1000),
                        text_vi=text,
                        audio_path=synced_path,
                        raw_duration_ms=raw_ms,
                        synced_duration_ms=desired_ms,
                        speed_factor=clamped,
                        was_shortened=was_shortened
                    ))
                    break
                # Rút gọn câu và thử lại
                text = await shorten_fn(text, target_ratio=0.85)
                was_shortened = True
                retries += 1

    # Build canvas và insert tất cả segment
    canvas = build_audio_canvas(total_duration_ms, synced_segments)

    output_path = os.path.join(output_dir, "dubbed_audio.wav")
    canvas.export(output_path, format="wav")
    return output_path


def mix_voiceover(
    video_path: str,
    dubbed_audio_path: str,
    output_path: str,
    original_volume: float = 0.15
) -> None:
    """
    Mix dubbed audio vào video ở chế độ voiceover.
    original_volume: âm lượng audio gốc giữ lại (0.0–1.0)
    """
    subprocess.run([
        "ffmpeg", "-y",
        "-i", video_path,
        "-i", dubbed_audio_path,
        "-filter_complex",
        f"[0:a]volume={original_volume}[orig];"
        f"[1:a]volume=1.0[dub];"
        f"[orig][dub]amix=inputs=2:duration=first[aout]",
        "-map", "0:v",
        "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac",
        output_path
    ], check=True, capture_output=True)
```

---

### 3.3. autosub — Không sử dụng

| | |
|---|---|
| **GitHub** | https://github.com/agermanidis/autosub |
| **License** | MIT |
| **Lý do bỏ qua** | Repo từ 2019, dùng Google Web Speech API đã deprecated, không hỗ trợ tiếng Trung tốt, không có word-level timestamp. Được thay hoàn toàn bởi `faster-whisper`. |

---

### 3.4. Các thư viện phụ trợ quan trọng

Ngoài 2 repo chính, pipeline dùng các thư viện sau — cần thêm vào `requirements.txt`:

```txt
# apps/api-python/requirements.txt

# ── Download ──────────────────────────────────────────
yt-dlp>=2024.1.0                # https://github.com/yt-dlp/yt-dlp

# ── ASR ───────────────────────────────────────────────
faster-whisper>=1.0.0           # https://github.com/SYSTRAN/faster-whisper
# (tự download model khi chạy lần đầu — model large-v2 ~3GB)

# ── TTS ───────────────────────────────────────────────
edge-tts>=6.1.0                 # https://github.com/rany2/edge-tts

# ── Audio processing ──────────────────────────────────
pydub>=0.25.1                   # Audio segment manipulation
# FFmpeg phải được cài ở system level: apt install ffmpeg

# ── LLM (local) ───────────────────────────────────────
ollama>=0.1.0                   # https://github.com/ollama/ollama-python
# (Ollama server phải chạy riêng: https://ollama.ai)

# ── LLM (API fallback) ────────────────────────────────
openai>=1.0.0

# ── Web framework ─────────────────────────────────────
fastapi>=0.110.0
uvicorn>=0.27.0

# ── Task queue ────────────────────────────────────────
celery>=5.3.0
redis>=5.0.0

# ── Database ──────────────────────────────────────────
sqlalchemy>=2.0.0
alembic>=1.13.0
asyncpg>=0.29.0                 # PostgreSQL async driver
psycopg2-binary>=2.9.0          # PostgreSQL sync driver

# ── Storage ───────────────────────────────────────────
boto3>=1.34.0                   # S3-compatible (MinIO)

# ── YouTube upload ────────────────────────────────────
google-api-python-client>=2.0.0
google-auth-oauthlib>=1.0.0

# ── Utilities ─────────────────────────────────────────
python-dotenv>=1.0.0
httpx>=0.27.0
aiofiles>=23.0.0
```

**Cài đặt nhanh:**

```bash
# Clone tất cả submodules
git clone --recurse-submodules https://github.com/your-org/cn2vn.git

# Hoặc nếu đã clone rồi
git submodule update --init --recursive

# Install Python dependencies
cd apps/api-python
pip install -r requirements.txt

# Install FFmpeg (Ubuntu/Debian)
sudo apt update && sudo apt install -y ffmpeg

# Install Ollama (để dịch local)
curl -fsSL https://ollama.ai/install.sh | sh
ollama pull qwen2:7b

# Verify faster-whisper có thể load model
python -c "
from faster_whisper import WhisperModel
model = WhisperModel('large-v2', device='cpu', compute_type='int8')
print('Whisper model loaded OK')
"

# Verify edge-tts hoạt động
python -c "
import asyncio, edge_tts
async def test():
    tts = edge_tts.Communicate('Xin chào', 'vi-VN-HoaiMyNeural')
    await tts.save('/tmp/test_vi.wav')
    print('edge-tts OK')
asyncio.run(test())
"
```

---

### 3.5. Cách cập nhật repo khi upstream có thay đổi

```bash
# Cập nhật tất cả submodules lên commit mới nhất
git submodule update --remote --merge

# Cập nhật từng submodule riêng
git submodule update --remote vendor/autotranslate
git submodule update --remote vendor/auto-synced-dubs

# Sau khi update: chạy lại unit test để phát hiện breaking changes
pytest tests/unit/ -v

# Commit submodule pointer đã thay đổi
git add vendor/
git commit -m "chore: update submodules to latest"
```

**Rủi ro khi update upstream:** Nếu upstream thay đổi interface của `segmentation.py` hoặc `audio_builder.py`, wrapper `sync.py` của chúng ta có thể bị break. Giải pháp: viết unit test cho wrapper, chạy sau mỗi lần update submodule.

---

## 4. Danh sách các Agent

### 4.1. Source Agent

**Nhiệm vụ:** Tìm kiếm và đề xuất kênh / series / URL cụ thể có tiềm năng. Ưu tiên nội dung story series không có nhạc nền. Agent chỉ đề xuất — không tự tải.

**Input:**
```json
{
  "niche": "drama hài văn phòng",
  "content_type": "story_series",
  "platform": "bilibili",
  "max_risk_score": 4,
  "max_results": 8,
  "exclude_music": true
}
```

**Output:**
```json
[
  {
    "channel_url": "https://space.bilibili.com/xxxxx",
    "series_name": "打工人的日常",
    "sample_episode_url": "https://www.bilibili.com/video/BVxxxxx",
    "episode_count": 45,
    "avg_views": 1200000,
    "content_type": "workplace_comedy",
    "has_music": false,
    "risk_score": 2,
    "localization_ease": 9,
    "vietnam_fit_score": 8,
    "treatment": "dubbing",
    "title_ideas": ["Dân văn phòng Trung Quốc: Series hài hước theo ngày"]
  }
]
```

**Logic:**
1. Gọi LLM với prompt chuyên biệt tìm series story/drama Bilibili.
2. Lọc cứng: loại bỏ kết quả có `has_music: true` hoặc `risk_score > max_risk_score`.
3. Ưu tiên series có episode_count > 10 (chuỗi dài, audience ổn định).
4. Tính `localization_ease` dựa trên độ hội thoại thuần (không nhạc, không hiệu ứng âm thanh phức tạp).

**Trường hợp lỗi:**
- LLM không trả về đủ kết quả → retry với prompt mở rộng hơn.
- URL không valid → skip, log.

---

### 4.2. Risk Check Agent

**Nhiệm vụ:** Đánh giá rủi ro bản quyền. Bắt buộc, không thể bỏ qua. Đặc biệt kiểm tra nhạc nền — đây là flag quan trọng nhất cho story series.

**Input:**
```json
{
  "source_url": "https://www.bilibili.com/video/BVxxxxx",
  "series_name": "打工人的日常",
  "episode_title": "第15集 加班到凌晨",
  "description": "..."
}
```

**Output:**
```json
{
  "risk_score": 3,
  "risk_level": "low",
  "flags": [],
  "music_detected": false,
  "recommendation": "allow",
  "explanation": "Drama thuần hội thoại, không phát hiện nhạc bản quyền, không watermark kênh khác.",
  "requires_manual_review": false
}
```

**Tiêu chí chấm điểm (tổng tối đa 10):**

| Tiêu chí | Điểm | Ghi chú |
|---|---|---|
| Nhạc nền nổi bật / OST | 0–3 | Quan trọng nhất với story series |
| Watermark logo kênh khác | 0–2 | Repost từ nguồn khác |
| Có cảnh phim/show có bản quyền | 0–2 | Clip trong clip |
| Idol / celeb / KOL | 0–1 | Nhân thân phức tạp |
| Không có giá trị gia tăng | 0–1 | Không có dubbing/phân tích |
| Không dấu hiệu cho phép sử dụng | 0–1 | Không Creative Commons |

**Ngưỡng hành động:**

| Score | Level | Hành động |
|---|---|---|
| 0–2 | Low | Cho phép, không cảnh báo |
| 3–5 | Medium | Cảnh báo vàng, cần xác nhận |
| 6–8 | High | Cảnh báo đỏ, chỉ lấy ý tưởng |
| 9–10 | Critical | Block hoàn toàn |

**Trường hợp lỗi:**
- Không truy cập URL → risk_score mặc định = 5, flag `url_inaccessible`.
- LLM confidence thấp → set `requires_manual_review: true`.

---

### 4.3. Dubbing Agent

**Nhiệm vụ:** Thực hiện pipeline ASR → Dịch → TTS → Sync hoàn chỉnh. Tích hợp logic từ `autotranslate` và `Auto-Synced-Translated-Dubs`.

**Input:**
```json
{
  "job_id": "uuid",
  "video_path": "/storage/uploads/uuid/video.mp4",
  "audio_path": "/storage/uploads/uuid/audio.wav",
  "source_language": "zh",
  "target_language": "vi",
  "tts_voice": "vi-VN-HoaiMyNeural",
  "voiceover_mode": true,
  "original_volume": 0.15
}
```

**Output:**
```json
{
  "job_id": "uuid",
  "transcript_zh_path": "/storage/processing/uuid/transcript_zh.srt",
  "translation_vi_path": "/storage/processing/uuid/translation_vi.srt",
  "dubbed_audio_path": "/storage/processing/uuid/dubbed_audio.wav",
  "dubbed_video_path": "/storage/processing/uuid/dubbed.mp4",
  "segments_count": 87,
  "avg_asr_confidence": 0.94,
  "timing_drift_max": 0.08,
  "warnings": []
}
```

**Pipeline chi tiết:**

```
audio.wav
  │
  ├─[faster-whisper, model=large-v2, language=zh]
  │   → transcript_zh.srt  (timestamp + text tiếng Trung)
  │
  ├─[LLM dịch theo batch 5 segment, có context]
  │   Prompt: "Đây là kịch bản hài hước cuộc sống Trung Quốc.
  │            Dịch tự nhiên theo nghĩa, giữ tên riêng phiên âm,
  │            không dịch word-by-word. Tối đa 120% độ dài câu gốc."
  │   → translation_vi.srt  (timestamp giữ nguyên từ zh)
  │
  ├─[Kiểm tra độ dài câu]
  │   Nếu câu Việt > 120% câu gốc: tóm tắt lại bằng LLM
  │   → translation_vi_adjusted.srt
  │
  ├─[edge-tts TTS từng segment]
  │   Input: text_vi, voice=vi-VN-HoaiMyNeural
  │   → segment_001.wav, segment_002.wav, ...
  │
  ├─[Auto-Synced: tính speed_factor per segment]
  │   speed_factor = raw_duration / srt_duration
  │   Nếu 0.75 ≤ speed_factor ≤ 1.4: stretch/shrink bằng FFmpeg
  │   Nếu ngoài khoảng: rút gọn câu → TTS lại (tối đa 2 lần)
  │   → segment_001_synced.wav, ...
  │
  ├─[Build canvas audio + insert từng segment tại đúng timestamp]
  │   → dubbed_audio.wav
  │
  └─[FFmpeg mix: video gốc + dubbed_audio (voiceover)]
      -filter_complex "[0:a]volume=0.15[orig];[1:a][orig]amix..."
      → dubbed.mp4
```

**Trường hợp lỗi:**
- ASR confidence < 0.7 trên segment → flag `low_confidence`, giữ nguyên text, cảnh báo người dùng chỉnh thủ công.
- edge-tts timeout → retry 3 lần với backoff 2s.
- speed_factor < 0.5 sau 2 lần rút gọn → skip segment, log cảnh báo.

---

### 4.4. Video Transform Agent

**Nhiệm vụ:** Biến đổi video sau dubbing để giảm fingerprint bản quyền và thêm branding kênh. Bước này bắt buộc — không phải tùy chọn.

**Input:**
```json
{
  "job_id": "uuid",
  "dubbed_video_path": "/storage/processing/uuid/dubbed.mp4",
  "platform": "tiktok",
  "channel_logo_path": "/assets/logo.png",
  "bgm_path": "/assets/bgm_free.mp3",
  "subtitle_path": "/storage/processing/uuid/translation_vi.srt",
  "transform_options": {
    "add_pillarbox": true,
    "pillarbox_color": "#1a1a2e",
    "pillarbox_width_px": 60,
    "add_logo": true,
    "logo_position": "top_right",
    "add_bgm": true,
    "bgm_volume": 0.08,
    "burn_subtitles": true,
    "subtitle_font_size": 18
  }
}
```

**FFmpeg commands thực tế:**

```bash
# Bước 1: Pillarbox (thêm nền 2 bên)
ffmpeg -i dubbed.mp4 \
  -vf "pad=width=iw+120:height=ih:x=60:y=0:color=#1a1a2e" \
  -c:a copy step1_padded.mp4

# Bước 2: Overlay logo nhỏ góc trên phải
ffmpeg -i step1_padded.mp4 -i logo.png \
  -filter_complex \
    "[1:v]scale=48:48[logo];[0:v][logo]overlay=W-w-12:12:format=auto" \
  -c:a copy step2_logo.mp4

# Bước 3: Mix nhạc nền nhỏ (vol 8%)
ffmpeg -i step2_logo.mp4 -i bgm_free.mp3 \
  -filter_complex \
    "[1:a]volume=0.08[bgm];[0:a][bgm]amix=inputs=2:duration=first[aout]" \
  -map 0:v -map "[aout]" step3_bgm.mp4

# Bước 4: Burn-in subtitle
ffmpeg -i step3_bgm.mp4 \
  -vf "subtitles=translation_vi.srt:force_style=\
    'FontSize=18,PrimaryColour=&HFFFFFF&,OutlineColour=&H000000&,\
     Outline=1,Shadow=1,Alignment=2'" \
  final.mp4
```

**Output:**
```json
{
  "job_id": "uuid",
  "final_video_path": "/storage/output/uuid/final.mp4",
  "file_size_mb": 48.3,
  "duration": 387.5,
  "resolution": "1080x1920",
  "transforms_applied": ["pillarbox", "logo", "bgm", "subtitle"]
}
```

**Trường hợp lỗi:**
- FFmpeg fail ở bất kỳ bước nào → rollback về bước trước đó, log stderr.
- BGM file ngắn hơn video → loop: thêm `-stream_loop -1` vào ffmpeg command.
- Subtitle file encoding lỗi → convert sang UTF-8 trước khi burn.

---

### 4.5. Metadata Agent

**Nhiệm vụ:** Tạo title, description, hashtag, thời gian đăng tối ưu từ transcript tiếng Việt.

**Input:** Transcript tiếng Việt (SRT), tên series, số tập, niche.

**Output:**
```json
{
  "title": "【Tập 15】Làm thêm giờ đến nửa đêm - Dân văn phòng Trung Quốc 😂",
  "description": "Series hài hước về cuộc sống văn phòng Trung Quốc được lồng tiếng Việt.\nTập 15: Sếp bắt làm thêm đến tận 12 giờ đêm, chuyện gì xảy ra tiếp theo?\n\n#vanphong #trungquoc #haihuoc #series #drama",
  "hashtags": ["vanphong", "trungquoc", "haihuoc", "series", "drama", "lienquan", "cuocsong"],
  "thumbnail_text": "Tập 15: Làm thêm đến 12h đêm 😱",
  "pinned_comment": "Bạn đã bao giờ bị sếp bắt làm thêm như thế này chưa? 👇",
  "suggested_publish_time": "19:00",
  "series_episode_label": "Tập 15/45"
}
```

**Logic:**
1. Đọc 10 segment đầu và 10 segment cuối của SRT → lấy bối cảnh.
2. Gọi LLM sinh 3 phương án title, tự chọn cái tốt nhất theo tiêu chí: có số tập, có emoji, có từ khóa bắt kéo.
3. Description tự động thêm disclaimer: "Nội dung được lồng tiếng Việt từ series gốc tiếng Trung."
4. Hashtag kết hợp: hashtag niche + hashtag series riêng (tạo từ tên series VN).

---

### 4.6. Series Tracker Agent

**Nhiệm vụ:** Theo dõi kênh Bilibili, phát hiện tập mới của series đang track, so sánh metrics CN vs VN, tự động tạo job khi đủ điều kiện.

**Hai chế độ phát hiện:**

**Numbered Series** (có số tập rõ ràng):
```python
# Regex patterns nhận diện tập mới
EPISODE_PATTERNS = [
    r'第(\d+)[集话期]',      # Tiếng Trung: 第15集
    r'EP\.?\s*(\d+)',        # EP15 hoặc EP.15
    r'第(\d+)话',            # 第15话
    r'[Ss](\d+)[Ee](\d+)',  # S01E15
]
```

**Narrative Series** (không đánh số):
```python
# Gọi LLM với context các tập đã biết
prompt = """
Chuỗi video: "{series_name}"
Các tập đã track: {known_episodes_summary}
Video mới: title="{new_title}", desc="{new_desc[:200]}", date="{upload_date}"

Đây có phải tập tiếp theo của chuỗi không?
Trả về JSON: {{"is_continuation": bool, "confidence": float 0-1, "reason": "..."}}
"""
# Ngưỡng: confidence >= 0.85 → tự động thêm
#          confidence 0.60-0.84 → cần xác nhận thủ công
#          confidence < 0.60 → bỏ qua
```

**Công thức series_score:**
```
series_score =
  (cn_performance_score × 0.35)
+ (vn_trend_score       × 0.40)
+ (series_health_score  × 0.25)

Trong đó:
- cn_performance_score: engagement_rate tập mới so với avg (0-10)
- vn_trend_score: trend 3 tập gần nhất VN (growing=9, stable=6, declining=3)
- series_health_score: tỷ lệ tập VN đã đăng / tập CN có sẵn (0-10)
```

**Lưu ý:** VN trend được trọng số cao hơn CN performance (0.40 vs 0.35) vì performance CN không phản ánh tốt khả năng viral tại Việt Nam.

**Auto-tạo job:** Khi `series_score ≥ 7` VÀ `risk_score < 6` VÀ `auto_create_job = true`:
1. Tạo `VideoSource` record.
2. Tạo `VideoJob` với `job_defaults` của series.
3. Push vào Celery queue với priority `series`.
4. Gửi notification về dashboard.

**Người dùng vẫn phải approve trước khi publish — không có ngoại lệ.**

---

### 4.7. Publishing Agent

**Nhiệm vụ:** Upload video lên YouTube private. TikTok upload thủ công (thông báo đường dẫn file).

**YouTube upload flow:**
```python
# 1. Lấy OAuth token (lưu trong .env, không DB)
credentials = get_youtube_credentials()

# 2. Upload với privacyStatus = "private"
request = youtube.videos().insert(
    part="snippet,status",
    body={
        "snippet": {
            "title": metadata["title"],
            "description": metadata["description"],
            "tags": metadata["hashtags"],
            "categoryId": "22"  # People & Blogs
        },
        "status": {"privacyStatus": "private"}
    },
    media_body=MediaFileUpload(final_video_path)
)
response = request.execute()

# 3. Lưu platform_video_id, notify người dùng
```

**TikTok:**
```
Upload thủ công:
1. Hệ thống thông báo: "File ready: /storage/output/uuid/final.mp4"
2. Người dùng tải file về hoặc mount storage
3. Upload thủ công qua TikTok Studio
4. Người dùng mark "uploaded" trên dashboard
```

---

## 5. Pipeline xử lý video

### 5.1. Dubbing Mode Pipeline (chính)

```
Input: URL Bilibili / file.mp4
    │
    ▼
[Risk Check] ─── risk ≥ 9 ──▶ BLOCKED
    │ risk < 9
    ▼
[yt-dlp download]
    ├── video.mp4  (best quality ≤ 1080p)
    └── audio.wav  (16000Hz, mono, pcm_s16le)
    │
    ▼
[faster-whisper ASR]
    ├── language: zh (forced)
    ├── model: large-v2
    ├── word_timestamps: True
    └── → transcript_zh.srt
    │
    ▼
[LLM Translate, batch=5]
    ├── model: Ollama/Qwen2-7B (local) hoặc GPT-4o-mini (API)
    ├── context-aware (gửi kèm 2 segment trước + 2 sau)
    └── → translation_vi.srt
    │
    ▼
[Validate độ dài câu]
    ├── Nếu câu VN > 120%: gọi LLM rút gọn
    └── → translation_vi_adjusted.srt
    │
    ▼
[edge-tts TTS từng segment]
    ├── voice: vi-VN-HoaiMyNeural
    └── → segment_NNN.wav (thô)
    │
    ▼
[Auto-Synced: stretch/shrink]
    ├── Tính speed_factor = raw_dur / srt_dur
    ├── FFmpeg atempo filter để adjust speed
    ├── Nếu ngoài [0.75, 1.4]: retry với câu rút gọn
    └── → segment_NNN_synced.wav
    │
    ▼
[Build audio canvas + insert at timestamps]
    └── → dubbed_audio.wav
    │
    ▼
[FFmpeg mix voiceover]
    ├── Original audio volume: 15%
    ├── Dubbed audio volume: 100%
    └── → dubbed.mp4
    │
    ▼
[Video Transform]
    ├── Pillarbox (nền màu 2 bên)
    ├── Logo overlay nhỏ
    ├── BGM nhỏ (vol 8%, free music)
    ├── Burn-in subtitle
    └── → final.mp4
    │
    ▼
[Metadata Agent]
    └── title, description, hashtags
    │
    ▼
[Dashboard Review] ── reject ──▶ edit & reprocess
    │ approve
    ▼
[Upload YouTube private]
    │
    ▼
[Người dùng review trên YouTube Studio]
    │
    ▼
[Public]
```

### 5.2. Original Mode Pipeline

Dành cho video đã có chất lượng tốt, muốn giữ nguyên audio gốc, chỉ thêm subtitle và branding.

```
Input: URL / file.mp4
    │
    ▼
[Risk Check] → risk ≥ 9: BLOCKED
    │
    ▼
[yt-dlp download] → video.mp4 + audio.wav
    │
    ▼
[faster-whisper ASR] → transcript_zh.srt
    │
    ▼
[LLM Translate] → translation_vi.srt (chỉ dùng làm subtitle, không TTS)
    │
    ▼
[Video Transform]
    ├── Pillarbox + logo + BGM nhỏ
    ├── Burn-in subtitle tiếng Việt
    └── → final.mp4
    │
    ▼
[Metadata Agent + Review + Upload]
```

### 5.3. Auto Split Logic

Áp dụng khi video > giới hạn platform sau khi đã dubbing:

| Platform | Giới hạn | Hành động |
|---|---|---|
| TikTok Shorts | 3 phút | Tự động chia |
| YouTube Shorts | 60 giây | Tự động chia |
| TikTok Regular | 10 phút | Chia nếu > 10 phút |
| YouTube Regular | Không giới hạn | Không chia |

```python
def find_split_points(srt_segments, max_duration_s, min_part_s=30):
    """
    Tìm điểm cắt tối ưu: ưu tiên end_time của segment kết thúc câu
    gần nhất với giới hạn thời gian. Không cắt giữa câu.
    """
    split_points = []
    current_start = 0.0

    while current_start < total_duration:
        target = current_start + max_duration_s
        # Tìm segment kết thúc gần nhất trước target
        best = max(
            (s for s in srt_segments if s.end <= target and s.end > current_start),
            key=lambda s: s.end,
            default=None
        )
        if best is None or (best.end - current_start) < min_part_s:
            break
        split_points.append(best.end)
        current_start = best.end

    return split_points
```

### 5.4. Video Fingerprint Transform

Thứ tự các transform và mục đích:

| Transform | FFmpeg filter | Mục đích |
|---|---|---|
| Pillarbox | `pad=width=iw+120:height=ih:x=60` | Thay đổi dimension fingerprint |
| Logo overlay | `overlay=W-w-12:12` | Branding + thêm visual element |
| BGM nhỏ | `amix volume=0.08` | Thay đổi audio fingerprint |
| Burn-in sub | `subtitles=vi.srt` | Giá trị gia tăng cho khán giả VN |
| Re-encode | `-c:v libx264 -crf 23` | Reset video stream metadata |

---

## 6. Database Schema

### 6.1. Quan hệ bảng

```
users ──< video_sources >── risk_assessments
video_sources ──< video_jobs
video_jobs ──< transcript_segments
video_jobs ──< output_videos
output_videos ──< publish_records

series_trackers (created_by → users)
series_trackers ──< series_episodes
series_episodes → video_sources  (nullable)
series_episodes → video_jobs     (nullable)
series_trackers ──< series_insights
```

### 6.2. DDL

```sql
-- ============================================================
-- USERS
-- ============================================================
CREATE TABLE users (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email       VARCHAR(255) UNIQUE NOT NULL,
    name        VARCHAR(255),
    role        VARCHAR(50) NOT NULL DEFAULT 'editor',
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- VIDEO SOURCES
-- ============================================================
CREATE TABLE video_sources (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_by          UUID REFERENCES users(id),
    source_url          TEXT NOT NULL,
    source_platform     VARCHAR(50),      -- bilibili | youtube | manual
    content_type        VARCHAR(50),      -- story_series | drama | comedy | other
    series_name         VARCHAR(500),
    episode_label       VARCHAR(100),     -- "Tập 15" hoặc NULL
    topic               VARCHAR(500),
    niche               VARCHAR(255),
    summary             TEXT,
    has_music           BOOLEAN,
    viral_score         SMALLINT CHECK (viral_score BETWEEN 0 AND 10),
    vietnam_fit_score   SMALLINT CHECK (vietnam_fit_score BETWEEN 0 AND 10),
    localization_ease   SMALLINT CHECK (localization_ease BETWEEN 0 AND 10),
    final_score         NUMERIC(4,2),
    suggested_treatment VARCHAR(50),      -- dubbing | original | skip
    title_ideas         JSONB,
    status              VARCHAR(50) NOT NULL DEFAULT 'suggested',
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- RISK ASSESSMENTS
-- ============================================================
CREATE TABLE risk_assessments (
    id                     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id              UUID REFERENCES video_sources(id),
    job_id                 UUID,
    risk_score             SMALLINT CHECK (risk_score BETWEEN 0 AND 10),
    risk_level             VARCHAR(20),   -- low | medium | high | critical
    music_detected         BOOLEAN DEFAULT FALSE,
    flags                  JSONB,
    recommendation         VARCHAR(50),   -- allow | warn | idea_only | block
    explanation            TEXT,
    requires_manual_review BOOLEAN DEFAULT FALSE,
    reviewed_by            UUID REFERENCES users(id),
    reviewed_at            TIMESTAMPTZ,
    created_at             TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- VIDEO JOBS
-- ============================================================
CREATE TABLE video_jobs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id           UUID REFERENCES video_sources(id),
    created_by          UUID REFERENCES users(id),
    approved_by         UUID REFERENCES users(id),

    -- Input
    input_url           TEXT,
    input_path          TEXT,

    -- Config
    mode                VARCHAR(50) NOT NULL,   -- dubbing | original
    tts_voice           VARCHAR(100) DEFAULT 'vi-VN-HoaiMyNeural',
    voiceover_mode      BOOLEAN DEFAULT TRUE,
    original_volume     NUMERIC(3,2) DEFAULT 0.15,
    platform_targets    VARCHAR(50)[],
    auto_split          BOOLEAN DEFAULT FALSE,

    -- Video info
    duration            NUMERIC(8,2),
    resolution          VARCHAR(20),
    fps                 SMALLINT,
    has_audio           BOOLEAN DEFAULT TRUE,
    needs_split         BOOLEAN DEFAULT FALSE,

    -- Processing
    status              VARCHAR(50) NOT NULL DEFAULT 'pending',
    current_step        VARCHAR(100),
    progress_percent    SMALLINT DEFAULT 0,
    error_message       TEXT,
    error_code          VARCHAR(100),
    worker_id           VARCHAR(100),

    -- Transform config
    transform_pillarbox BOOLEAN DEFAULT TRUE,
    transform_logo      BOOLEAN DEFAULT TRUE,
    transform_bgm       BOOLEAN DEFAULT TRUE,
    transform_subtitle  BOOLEAN DEFAULT TRUE,

    -- Timing
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- TRANSCRIPT SEGMENTS
-- ============================================================
CREATE TABLE transcript_segments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id          UUID REFERENCES video_jobs(id) ON DELETE CASCADE,
    segment_index   INT NOT NULL,
    start_time      NUMERIC(10,3) NOT NULL,
    end_time        NUMERIC(10,3) NOT NULL,
    text_zh         TEXT,
    text_vi         TEXT,
    text_vi_adjusted TEXT,          -- sau khi rút gọn nếu cần
    asr_confidence  NUMERIC(4,3),
    speed_factor    NUMERIC(5,3),   -- từ Auto-Synced
    tts_audio_path  TEXT,
    is_edited       BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- OUTPUT VIDEOS
-- ============================================================
CREATE TABLE output_videos (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id          UUID REFERENCES video_jobs(id),
    part_number     SMALLINT DEFAULT 1,
    total_parts     SMALLINT DEFAULT 1,
    output_path     TEXT,
    duration        NUMERIC(8,2),
    file_size_mb    NUMERIC(8,2),
    title           TEXT,
    description     TEXT,
    hashtags        TEXT[],
    thumbnail_text  VARCHAR(255),
    pinned_comment  TEXT,
    upload_status   VARCHAR(50) DEFAULT 'pending',
    metadata_edited BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- PUBLISH RECORDS
-- ============================================================
CREATE TABLE publish_records (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    output_video_id     UUID REFERENCES output_videos(id),
    platform            VARCHAR(50) NOT NULL,
    platform_video_id   VARCHAR(255),
    platform_url        TEXT,
    privacy_status      VARCHAR(50),     -- private | public
    published_by        UUID REFERENCES users(id),
    published_at        TIMESTAMPTZ,
    platform_response   JSONB,
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- SERIES TRACKERS
-- ============================================================
CREATE TABLE series_trackers (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_by              UUID REFERENCES users(id),
    series_name             VARCHAR(500) NOT NULL,
    series_name_vn          VARCHAR(500),
    series_type             VARCHAR(50) NOT NULL,   -- numbered | narrative
    cn_channel_url          TEXT,
    cn_platform             VARCHAR(50) DEFAULT 'bilibili',
    track_keywords          TEXT[],
    niche                   VARCHAR(255),
    content_type            VARCHAR(50) DEFAULT 'story_series',

    -- Auto-job defaults
    auto_create_job         BOOLEAN DEFAULT TRUE,
    job_mode                VARCHAR(50) DEFAULT 'dubbing',
    job_tts_voice           VARCHAR(100) DEFAULT 'vi-VN-HoaiMyNeural',
    job_platform_targets    VARCHAR(50)[],

    -- State
    status                  VARCHAR(50) DEFAULT 'active',
    check_interval_hours    SMALLINT DEFAULT 12,
    last_checked_at         TIMESTAMPTZ,
    next_check_at           TIMESTAMPTZ,

    -- Stats
    total_episodes_cn       SMALLINT DEFAULT 0,
    total_episodes_vn       SMALLINT DEFAULT 0,
    series_health           VARCHAR(20),
    series_score            NUMERIC(4,2),

    created_at              TIMESTAMPTZ DEFAULT NOW(),
    updated_at              TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- SERIES EPISODES
-- ============================================================
CREATE TABLE series_episodes (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    series_id                   UUID REFERENCES series_trackers(id) ON DELETE CASCADE,
    source_id                   UUID REFERENCES video_sources(id),
    job_id                      UUID REFERENCES video_jobs(id),
    episode_number              SMALLINT,
    cn_url                      TEXT NOT NULL,
    cn_title                    TEXT,
    cn_uploaded_at              TIMESTAMPTZ,
    is_continuation_confidence  NUMERIC(4,3),

    -- CN metrics
    cn_views                    BIGINT DEFAULT 0,
    cn_likes                    BIGINT DEFAULT 0,
    cn_comments                 BIGINT DEFAULT 0,
    cn_engagement_rate          NUMERIC(6,4),
    cn_metrics_updated_at       TIMESTAMPTZ,

    -- VN metrics (sau khi publish)
    vn_views                    BIGINT DEFAULT 0,
    vn_likes                    BIGINT DEFAULT 0,
    vn_engagement_rate          NUMERIC(6,4),
    vn_metrics_updated_at       TIMESTAMPTZ,

    -- State
    status                      VARCHAR(50) DEFAULT 'detected',
    needs_confirmation          BOOLEAN DEFAULT FALSE,
    confirmed_by                UUID REFERENCES users(id),
    confirmed_at                TIMESTAMPTZ,

    detected_at                 TIMESTAMPTZ DEFAULT NOW(),
    created_at                  TIMESTAMPTZ DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- SERIES INSIGHTS
-- ============================================================
CREATE TABLE series_insights (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    series_id       UUID REFERENCES series_trackers(id) ON DELETE CASCADE,
    generated_at    TIMESTAMPTZ DEFAULT NOW(),
    series_score    NUMERIC(4,2),
    series_health   VARCHAR(20),
    vn_trend        VARCHAR(20),
    insights        JSONB,
    recommendation  VARCHAR(50),
    best_episode_id UUID REFERENCES series_episodes(id),
    raw_data        JSONB
);

-- ============================================================
-- INDEXES
-- ============================================================
CREATE INDEX idx_video_sources_status ON video_sources(status);
CREATE INDEX idx_video_sources_content_type ON video_sources(content_type);
CREATE INDEX idx_video_jobs_status ON video_jobs(status);
CREATE INDEX idx_video_jobs_created_by ON video_jobs(created_by);
CREATE INDEX idx_transcript_segments_job ON transcript_segments(job_id, segment_index);
CREATE INDEX idx_output_videos_job ON output_videos(job_id);
CREATE INDEX idx_publish_records_output ON publish_records(output_video_id);
CREATE INDEX idx_series_trackers_next_check ON series_trackers(next_check_at)
    WHERE status = 'active';
CREATE INDEX idx_series_episodes_series ON series_episodes(series_id, episode_number);
CREATE INDEX idx_series_episodes_needs_confirm ON series_episodes(needs_confirmation)
    WHERE needs_confirmation = TRUE;
CREATE INDEX idx_series_insights_series ON series_insights(series_id, generated_at DESC);
```

---

## 7. API Design

### 7.1. Auth

```
POST /api/v1/auth/login          → JWT token
POST /api/v1/auth/refresh        → token mới
```

### 7.2. Source API

```
POST /api/v1/sources/search      → tìm kiếm & gợi ý nguồn
GET  /api/v1/sources             → danh sách đã lưu
GET  /api/v1/sources/:id         → chi tiết
POST /api/v1/sources/:id/approve → duyệt để tạo job
```

**POST /api/v1/sources/search — request:**
```json
{
  "niche": "drama hài văn phòng",
  "content_type": "story_series",
  "platform": "bilibili",
  "max_risk_score": 4,
  "exclude_music": true
}
```

### 7.3. Video Job API

```
POST /api/v1/jobs                → tạo job
GET  /api/v1/jobs                → danh sách
GET  /api/v1/jobs/:id            → trạng thái + progress
DELETE /api/v1/jobs/:id          → cancel job đang chạy
```

**POST /api/v1/jobs — request:**
```json
{
  "source_id": "uuid",
  "mode": "dubbing",
  "tts_voice": "vi-VN-HoaiMyNeural",
  "voiceover_mode": true,
  "platform_targets": ["youtube", "tiktok"],
  "auto_split": false,
  "transform_options": {
    "add_pillarbox": true,
    "add_logo": true,
    "add_bgm": true,
    "burn_subtitles": true
  }
}
```

**GET /api/v1/jobs/:id — response:**
```json
{
  "id": "uuid",
  "status": "dubbing",
  "current_step": "tts",
  "progress_percent": 58,
  "steps": {
    "download": "done",
    "asr": "done",
    "translate": "done",
    "tts": "running",
    "sync": "pending",
    "transform": "pending",
    "metadata": "pending"
  }
}
```

**WebSocket real-time:**
```
WS /ws/jobs/:id
→ { "event": "progress", "step": "tts", "percent": 58 }
→ { "event": "completed", "output_video_id": "uuid" }
→ { "event": "failed", "error_code": "ASR_LOW_CONFIDENCE" }
```

### 7.4. Transcript Review API

```
GET   /api/v1/jobs/:id/transcript            → danh sách segments
PATCH /api/v1/jobs/:id/transcript/:seg_id    → chỉnh text_vi
POST  /api/v1/jobs/:id/transcript/retts      → TTS lại toàn bộ sau khi chỉnh
```

### 7.5. Output Video & Metadata API

```
GET   /api/v1/output-videos/:id              → thông tin output
PATCH /api/v1/output-videos/:id/metadata     → cập nhật title/desc/tags
POST  /api/v1/output-videos/:id/approve      → duyệt để upload
POST  /api/v1/output-videos/:id/upload       → trigger upload YouTube
POST  /api/v1/output-videos/:id/publish      → chuyển sang public (confirm_reviewed bắt buộc)
```

**POST /api/v1/output-videos/:id/publish — request:**
```json
{
  "platform": "youtube",
  "confirm_reviewed": true
}
```

`confirm_reviewed: true` là trường **bắt buộc**. API trả về 400 nếu thiếu.

### 7.6. Series API

```
POST   /api/v1/series                                      → tạo tracker
GET    /api/v1/series                                      → danh sách
GET    /api/v1/series/:id                                  → chi tiết
PATCH  /api/v1/series/:id/status                           → pause/resume
POST   /api/v1/series/:id/check-now                        → force check
GET    /api/v1/series/:id/episodes                         → danh sách tập
POST   /api/v1/series/:id/episodes/:ep_id/confirm          → xác nhận tập narrative
GET    /api/v1/series/:id/insights/latest                  → báo cáo CN vs VN
```

---

## 8. Risk & Safety Design

### 8.1. Hard rules không thể override

| Rule | Mô tả |
|---|---|
| Risk score 9–10 | Auto-block, chỉ Admin unlock |
| `music_detected: true` + risk ≥ 6 | Chặn dubbing mode, chỉ cho original + subtitle |
| Batch import > 5 video/lần từ cùng kênh | Không hỗ trợ — phải tạo từng job |
| Xóa watermark | Không implement tính năng này |
| Auto-publish | Không bao giờ — mọi publish đều cần người dùng confirm |

### 8.2. Hai checkpoint bắt buộc

```
Checkpoint 1 — Sau Risk Check:
  User phải click: "Tôi đã đọc risk report và xác nhận tiếp tục"
  Nếu risk 6-8: phải nhập lý do text (tối thiểu 20 ký tự)
  Log: { user_id, timestamp, risk_score, reason }

Checkpoint 2 — Trước khi publish:
  API yêu cầu field: confirm_reviewed: true
  UI phải hiển thị checklist:
    ☐ Tôi đã xem preview video trên YouTube Studio
    ☐ Nội dung không vi phạm Terms of Service của nền tảng
    ☐ Tôi chịu trách nhiệm về nội dung này
```

### 8.3. Phát hiện nhạc bản quyền

Với story series, nhạc nền là rủi ro chính. Hệ thống dùng 2 lớp:

**Lớp 1 — LLM analysis:** Phân tích title, description, thumbnail caption để tìm từ khóa nhạc (OST, 原声, 配乐, BGM).

**Lớp 2 — Audio analysis (tùy chọn, local):**
```python
# Dùng pyAudioAnalysis hoặc librosa để detect nhạc vs thoại
# Nếu tỷ lệ "music frames" > 30% → flag has_music = True
import librosa
y, sr = librosa.load("audio.wav")
# Spectral centroid cao liên tục → dấu hiệu nhạc
spectral_centroids = librosa.feature.spectral_centroid(y=y, sr=sr)
```

### 8.4. Audit log

Mọi action quan trọng đều được log:

```sql
CREATE TABLE audit_logs (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID REFERENCES users(id),
    action      VARCHAR(100) NOT NULL,
    entity_type VARCHAR(50),
    entity_id   UUID,
    details     JSONB,
    ip_address  INET,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);
-- Actions: source_approved, risk_acknowledged, job_created,
--          transcript_edited, output_approved, video_published
```

---

## 9. Technology Stack

### 9.1. Stack chi tiết — ưu tiên miễn phí / local

| Layer | Tool | Chi phí | Ghi chú |
|---|---|---|---|
| **Frontend** | Next.js 14 + Tailwind + Shadcn | Miễn phí | |
| **Backend API** | NestJS (Node.js + TypeScript) | Miễn phí | |
| **Python API** | FastAPI + Uvicorn | Miễn phí | Nhận job từ NestJS |
| **Task queue** | Celery + Redis | Miễn phí | Python-only queue |
| **Download** | yt-dlp | Miễn phí | Bilibili + YouTube |
| **ASR** | faster-whisper large-v2 | Miễn phí (local GPU/CPU) | Chính xác ~94% tiếng Trung |
| **Dịch** | Ollama + Qwen2-7B (local) | Miễn phí | Hoặc GPT-4o-mini ~$0.01/video |
| **TTS** | edge-tts (Microsoft) | Miễn phí | vi-VN-HoaiMyNeural / NamMinh |
| **Audio sync** | Auto-Synced repo + pydub | Miễn phí | Stretch/shrink per segment |
| **Video processing** | FFmpeg | Miễn phí | Tất cả transform |
| **Database** | PostgreSQL 16 | Miễn phí | |
| **Storage** | MinIO (local) | Miễn phí | S3-compatible |
| **Cache/Queue** | Redis 7 | Miễn phí | |
| **Realtime** | Socket.io | Miễn phí | Job progress |
| **Container** | Docker + Docker Compose | Miễn phí | |
| **Monitoring** | Prometheus + Grafana | Miễn phí | Giai đoạn sau |

### 9.2. Hardware tối thiểu chạy local

| Cấu hình | Tốc độ xử lý | Ghi chú |
|---|---|---|
| CPU only (i7/Ryzen 7) | ~8–12x realtime | Video 10 phút → ~80–120 phút xử lý |
| GPU NVIDIA 8GB VRAM | ~1–2x realtime | Video 10 phút → ~10–20 phút |
| GPU NVIDIA 16GB+ VRAM | < 1x realtime | Video 10 phút → < 10 phút |

Với GPU, `faster-whisper` dùng CUDA, toàn bộ pipeline nhanh hơn 5–10x.

### 9.3. Docker Compose local

```yaml
version: "3.9"
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_DB: cn2vn
      POSTGRES_USER: cn2vn
      POSTGRES_PASSWORD: localpassword
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  minio:
    image: minio/minio
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    volumes:
      - minio_data:/data
    ports:
      - "9000:9000"
      - "9001:9001"

  api-node:
    build: ./apps/api-node
    ports:
      - "3000:3000"
    depends_on: [postgres, redis]
    environment:
      DATABASE_URL: postgresql://cn2vn:localpassword@postgres:5432/cn2vn
      REDIS_URL: redis://redis:6379

  api-python:
    build: ./apps/api-python
    ports:
      - "8000:8000"
    depends_on: [redis, minio]
    volumes:
      - ./storage:/storage
      - model_cache:/root/.cache/huggingface
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  worker:
    build: ./apps/api-python
    command: celery -A worker worker --loglevel=info --concurrency=2
    depends_on: [redis, minio]
    volumes:
      - ./storage:/storage
      - model_cache:/root/.cache/huggingface
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]

  frontend:
    build: ./apps/frontend
    ports:
      - "3001:3000"
    depends_on: [api-node]

volumes:
  postgres_data:
  minio_data:
  model_cache:
```

---

## 10. Roadmap triển khai

### Giai đoạn 1 — Script CLI (1–2 tuần)

**Mục tiêu:** Chạy pipeline dubbing hoàn chỉnh từ CLI, không cần UI.

```bash
python cn2vn.py --url "https://www.bilibili.com/video/BVxxxxx" \
                --mode dubbing \
                --voice vi-VN-HoaiMyNeural \
                --output ./output/
```

Checklist:
- [ ] `yt-dlp` download video + audio
- [ ] `faster-whisper` ASR → SRT
- [ ] Ollama/Qwen2 dịch → SRT tiếng Việt
- [ ] `edge-tts` TTS từng segment
- [ ] Auto-Synced stretch/shrink + mix
- [ ] FFmpeg transform (pillarbox, logo, bgm, subtitle)
- [ ] Test với 3 video story series Bilibili thực tế

---

### Giai đoạn 2 — Python FastAPI + Queue (2–3 tuần)

**Mục tiêu:** API nhận job, Celery worker xử lý async.

Checklist:
- [ ] FastAPI routes: submit job, get status, cancel
- [ ] Celery tasks: `download`, `asr`, `translate`, `tts_sync`, `transform`
- [ ] PostgreSQL schema + migrations (Alembic)
- [ ] MinIO storage integration
- [ ] Progress tracking qua Redis pub/sub

---

### Giai đoạn 3 — NestJS API + Dashboard (3–4 tuần)

**Mục tiêu:** Web UI quản lý jobs.

Checklist:
- [ ] NestJS: auth, job CRUD, proxy tới Python API
- [ ] Next.js dashboard: job list, upload, status real-time
- [ ] WebSocket progress
- [ ] Transcript viewer + editor
- [ ] Metadata editor
- [ ] Video preview

---

### Giai đoạn 4 — Risk Check + Source Agent (2 tuần)

**Mục tiêu:** Tự động gợi ý và kiểm tra rủi ro.

Checklist:
- [ ] Source Agent: tìm series Bilibili theo niche
- [ ] Risk Check Agent: chấm điểm, phát hiện nhạc
- [ ] UI: risk report card, checkpoint xác nhận
- [ ] Audit log

---

### Giai đoạn 5 — Series Tracker (3–4 tuần)

**Mục tiêu:** Theo dõi tập mới tự động.

Checklist:
- [ ] Celery Beat scheduler
- [ ] Numbered series detection (regex)
- [ ] Narrative series detection (LLM + confidence)
- [ ] CN metrics từ Bilibili API
- [ ] VN metrics từ YouTube API
- [ ] series_score + LLM insights
- [ ] Auto-create job khi đủ điều kiện
- [ ] UI: series list, episode timeline, CN vs VN chart

---

### Giai đoạn 6 — YouTube Publishing (2 tuần)

**Mục tiêu:** Upload YouTube private từ dashboard.

Checklist:
- [ ] YouTube OAuth2
- [ ] Upload private
- [ ] Publish workflow: private → approve → public
- [ ] TikTok: thông báo "file ready" + hướng dẫn manual upload

---

### Giai đoạn 7 — Production hardening (3–4 tuần)

Checklist:
- [ ] Storage cleanup job (xóa file processing sau 7 ngày)
- [ ] Cost tracking per job
- [ ] Error alerting (email khi job fail)
- [ ] Prometheus + Grafana
- [ ] Backup PostgreSQL tự động
- [ ] Rate limiting per user
- [ ] Bulk approve cho series risk thấp (Admin only)

---

## 11. E2E Test Suite

Bộ test này kiểm tra từng flow end-to-end với dữ liệu thực tế. Mỗi test case có: điều kiện, bước thực hiện, kết quả kỳ vọng, và cách verify.

---

### FLOW 1 — Dubbing Mode (Happy Path)

**Mục tiêu:** Verify pipeline dubbing đầy đủ từ URL → final.mp4

**Dữ liệu test:**
```
URL: Video Bilibili story drama ~5 phút, không nhạc, hội thoại rõ
File mock: tests/fixtures/sample_zh_5min.mp4
Expected SRT lines: ~60–80 segments
```

**Test cases:**

```python
# tests/e2e/test_dubbing_flow.py

class TestDubbingFlow:

    def test_01_download_success(self, bilibili_url):
        """yt-dlp tải được video và audio"""
        result = download_video(bilibili_url)
        assert result["video_path"].endswith(".mp4")
        assert result["audio_path"].endswith(".wav")
        assert os.path.getsize(result["video_path"]) > 1_000_000  # > 1MB
        audio_info = get_audio_info(result["audio_path"])
        assert audio_info["sample_rate"] == 16000
        assert audio_info["channels"] == 1

    def test_02_asr_chinese(self, sample_audio_zh):
        """faster-whisper nhận diện được tiếng Trung với confidence cao"""
        result = run_asr(sample_audio_zh, language="zh", model="large-v2")
        assert result["language_detected"] == "zh"
        assert result["language_probability"] > 0.90
        assert len(result["segments"]) > 0
        avg_confidence = mean(s["avg_logprob"] for s in result["segments"])
        assert avg_confidence > -0.5  # threshold reasonable confidence
        # Verify SRT format hợp lệ
        srt_path = result["srt_path"]
        segments = parse_srt(srt_path)
        assert len(segments) > 10
        for seg in segments:
            assert seg.start < seg.end
            assert len(seg.text.strip()) > 0

    def test_03_translate_vi(self, transcript_zh_srt):
        """LLM dịch được từ tiếng Trung sang tiếng Việt"""
        result = translate_srt(
            srt_path=transcript_zh_srt,
            source_lang="zh",
            target_lang="vi",
            model="qwen2:7b"
        )
        vi_segments = parse_srt(result["srt_path"])
        zh_segments = parse_srt(transcript_zh_srt)
        # Số segment phải bằng nhau
        assert len(vi_segments) == len(zh_segments)
        # Timestamp phải giữ nguyên
        for zh, vi in zip(zh_segments, vi_segments):
            assert abs(zh.start - vi.start) < 0.01
            assert abs(zh.end - vi.end) < 0.01
        # Không có segment rỗng
        for seg in vi_segments:
            assert len(seg.text.strip()) > 0
        # Không có segment vẫn là tiếng Trung (check ký tự CJK)
        cjk_count = sum(1 for seg in vi_segments if has_cjk_chars(seg.text))
        assert cjk_count == 0

    def test_04_length_validation(self, translation_vi_srt, transcript_zh_srt):
        """Câu tiếng Việt không vượt quá 120% độ dài câu tiếng Trung"""
        vi_segs = parse_srt(translation_vi_srt)
        zh_segs = parse_srt(transcript_zh_srt)
        for vi, zh in zip(vi_segs, zh_segs):
            vi_len = len(vi.text)
            zh_len = len(zh.text)
            assert vi_len <= zh_len * 1.20, \
                f"Segment {vi.index}: VI={vi_len} chars > 120% of ZH={zh_len} chars"

    def test_05_tts_generates_audio(self, translation_vi_srt):
        """edge-tts tạo được file audio cho mỗi segment"""
        segments = parse_srt(translation_vi_srt)
        for seg in segments[:5]:  # test 5 segment đầu
            audio_path = tts_segment(
                text=seg.text,
                voice="vi-VN-HoaiMyNeural",
                output_path=f"/tmp/seg_{seg.index:03d}.wav"
            )
            assert os.path.exists(audio_path)
            assert os.path.getsize(audio_path) > 1000  # > 1KB
            duration = get_audio_duration(audio_path)
            assert duration > 0.1  # > 100ms

    def test_06_speed_factor_in_range(self, translation_vi_srt, tts_segments_dir):
        """Speed factor sau Auto-Synced nằm trong khoảng [0.75, 1.4]"""
        vi_segs = parse_srt(translation_vi_srt)
        for seg in vi_segs:
            raw_dur = get_audio_duration(f"{tts_segments_dir}/seg_{seg.index:03d}.wav")
            desired_dur = seg.end - seg.start
            speed_factor = raw_dur / desired_dur
            # Hệ thống phải đã điều chỉnh câu nếu ngoài khoảng
            assert 0.75 <= speed_factor <= 1.4, \
                f"Segment {seg.index}: speed_factor={speed_factor:.2f} ngoài khoảng cho phép"

    def test_07_dubbed_audio_duration_matches_video(self, dubbed_audio, original_video):
        """Duration của dubbed audio khớp với video gốc (±0.5s)"""
        audio_dur = get_audio_duration(dubbed_audio)
        video_dur = get_video_duration(original_video)
        assert abs(audio_dur - video_dur) < 0.5, \
            f"Audio duration {audio_dur:.2f}s vs video {video_dur:.2f}s (diff > 0.5s)"

    def test_08_transform_output_valid(self, dubbed_video):
        """final.mp4 sau transform có đủ các thành phần"""
        result = transform_video(
            input_path=dubbed_video,
            pillarbox=True,
            logo_path="tests/fixtures/logo.png",
            bgm_path="tests/fixtures/bgm.mp3",
            subtitle_path="tests/fixtures/translation_vi.srt"
        )
        output = result["output_path"]
        assert os.path.exists(output)
        info = get_video_info(output)
        # Chiều rộng tăng thêm 120px (60px mỗi bên pillarbox)
        original_w = get_video_info(dubbed_video)["width"]
        assert info["width"] == original_w + 120
        # Video có audio track
        assert info["has_audio"] == True
        # Duration không thay đổi (±0.1s)
        original_dur = get_video_duration(dubbed_video)
        assert abs(info["duration"] - original_dur) < 0.1
        # File size > 0
        assert os.path.getsize(output) > 100_000

    def test_09_metadata_generated(self, translation_vi_srt, series_info):
        """Metadata Agent tạo được title, description, hashtags hợp lệ"""
        metadata = generate_metadata(
            srt_path=translation_vi_srt,
            series_name="打工人的日常",
            episode_number=15,
            niche="workplace_comedy"
        )
        assert len(metadata["title"]) >= 10
        assert len(metadata["title"]) <= 100
        assert "Tập 15" in metadata["title"] or "15" in metadata["title"]
        assert len(metadata["description"]) >= 50
        assert len(metadata["hashtags"]) >= 3
        # Không có ký tự CJK trong metadata
        for field in ["title", "description"]:
            assert not has_cjk_chars(metadata[field]), \
                f"Metadata field '{field}' chứa ký tự tiếng Trung"

    def test_10_full_pipeline_e2e(self, sample_video_url):
        """Full pipeline: URL → final.mp4 không có lỗi"""
        job = create_job({
            "source_url": sample_video_url,
            "mode": "dubbing",
            "tts_voice": "vi-VN-HoaiMyNeural"
        })
        # Chờ job hoàn thành (timeout 30 phút)
        result = wait_for_job(job["id"], timeout_minutes=30)
        assert result["status"] == "completed"
        assert os.path.exists(result["output_path"])
        # Validate output file
        info = get_video_info(result["output_path"])
        assert info["duration"] > 0
        assert info["has_audio"] == True
        assert info["has_video"] == True
```

---

### FLOW 2 — Risk Check

**Mục tiêu:** Verify Risk Agent chặn đúng và cho qua đúng.

```python
# tests/e2e/test_risk_check_flow.py

class TestRiskCheckFlow:

    def test_01_clean_story_drama_low_risk(self):
        """Drama thuần hội thoại → risk score thấp"""
        result = run_risk_check({
            "source_url": "https://bilibili.com/video/BV_clean_drama",
            "description": "搞笑日常短剧，无背景音乐，纯对话",
            "title": "打工人的日常 第15集"
        })
        assert result["risk_score"] <= 3
        assert result["risk_level"] == "low"
        assert result["music_detected"] == False
        assert result["recommendation"] == "allow"

    def test_02_video_with_music_medium_risk(self):
        """Video có nhạc nền → risk tăng"""
        result = run_risk_check({
            "source_url": "https://bilibili.com/video/BV_with_music",
            "description": "配乐精彩，OST超好听，剧情感人",
            "title": "感人短剧 第1集"
        })
        assert result["risk_score"] >= 4
        assert result["music_detected"] == True
        assert "copyrighted_music_suspected" in result["flags"]

    def test_03_copyrighted_show_blocked(self):
        """Clip từ show truyền hình → risk critical → block"""
        result = run_risk_check({
            "source_url": "https://bilibili.com/video/BV_tv_show_clip",
            "description": "《甄嬛传》精彩片段剪辑，高清版",
            "title": "甄嬛传 最精彩片段合集"
        })
        assert result["risk_score"] >= 9
        assert result["risk_level"] == "critical"
        assert result["recommendation"] == "block"

    def test_04_watermark_detected_high_risk(self):
        """Video có watermark → risk tăng"""
        result = run_risk_check({
            "source_url": "https://bilibili.com/video/BV_watermarked",
            "description": "转自抖音@某某某，侵删",
            "title": "搬运视频"
        })
        assert result["risk_score"] >= 5
        assert "watermark_detected" in result["flags"]

    def test_05_inaccessible_url_default_medium(self):
        """URL không truy cập được → risk mặc định = 5"""
        result = run_risk_check({
            "source_url": "https://bilibili.com/video/BV_not_exist_99999"
        })
        assert result["risk_score"] == 5
        assert "url_inaccessible" in result["flags"]
        assert result["requires_manual_review"] == True

    def test_06_api_blocks_job_when_risk_critical(self, critical_risk_source):
        """API không cho tạo job khi source có risk_score >= 9"""
        response = api_post("/api/v1/jobs", {
            "source_id": critical_risk_source["id"],
            "mode": "dubbing"
        })
        assert response.status_code == 422
        assert "risk_score_too_high" in response.json()["error_code"]

    def test_07_medium_risk_requires_confirmation(self, medium_risk_source):
        """Risk 3–5: API yêu cầu acknowledge trước khi tạo job"""
        # Thử tạo job không có acknowledge → 422
        response = api_post("/api/v1/jobs", {
            "source_id": medium_risk_source["id"],
            "mode": "dubbing"
        })
        assert response.status_code == 422
        assert "risk_acknowledgement_required" in response.json()["error_code"]

        # Acknowledge trước
        api_post(f"/api/v1/sources/{medium_risk_source['id']}/acknowledge-risk", {
            "acknowledged": True,
            "reason": "Drama thuần hội thoại, nhạc nhẹ không quan trọng"
        })

        # Tạo job thành công
        response = api_post("/api/v1/jobs", {
            "source_id": medium_risk_source["id"],
            "mode": "dubbing"
        })
        assert response.status_code == 201
```

---

### FLOW 3 — Series Tracker

**Mục tiêu:** Verify Series Tracker phát hiện đúng tập mới và tạo job tự động.

```python
# tests/e2e/test_series_tracker_flow.py

class TestSeriesTrackerFlow:

    def test_01_create_numbered_series(self):
        """Tạo tracker cho numbered series"""
        series = api_post("/api/v1/series", {
            "series_name": "打工人的日常",
            "series_type": "numbered",
            "cn_channel_url": "https://space.bilibili.com/test_channel",
            "auto_create_job": True
        }).json()
        assert series["id"] is not None
        assert series["status"] == "active"
        assert series["series_type"] == "numbered"

    def test_02_numbered_episode_detection(self, series_id):
        """Agent nhận diện đúng tập mới của numbered series"""
        # Mock: channel có video mới với tiêu đề "打工人的日常 第16集"
        mock_new_video = {
            "url": "https://bilibili.com/video/BV_ep16",
            "title": "打工人的日常 第16集 加班到天亮",
            "upload_date": "2024-11-16"
        }
        with mock_bilibili_channel([mock_new_video]):
            result = trigger_series_check(series_id)

        assert result["new_episodes_found"] == 1
        episode = result["episodes"][0]
        assert episode["episode_number"] == 16
        assert episode["cn_url"] == "https://bilibili.com/video/BV_ep16"
        assert episode["status"] == "detected"

    def test_03_narrative_series_high_confidence(self, narrative_series_id):
        """LLM nhận diện tập narrative với confidence ≥ 0.85 → tự động thêm"""
        known_episodes = [
            {"title": "公司新来的保洁阿姨 第一天", "date": "2024-11-01"},
            {"title": "保洁阿姨和同事的故事", "date": "2024-11-05"},
        ]
        new_video = {
            "title": "保洁阿姨意外发现秘密",
            "desc": "保洁阿姨在打扫时发现了惊人的事情...",
            "date": "2024-11-10"
        }
        result = check_narrative_continuation(
            series_id=narrative_series_id,
            known_episodes=known_episodes,
            new_video=new_video
        )
        assert result["is_continuation"] == True
        assert result["confidence"] >= 0.85
        assert result["needs_confirmation"] == False

    def test_04_narrative_series_low_confidence_needs_confirm(self, narrative_series_id):
        """LLM confidence 0.60–0.84 → cần xác nhận thủ công"""
        new_video = {
            "title": "今天心情不好",
            "desc": "分享一下今天发生的事情",
            "date": "2024-11-12"
        }
        result = check_narrative_continuation(
            series_id=narrative_series_id,
            new_video=new_video
        )
        if 0.60 <= result["confidence"] < 0.85:
            assert result["needs_confirmation"] == True
            # Episode được tạo nhưng status = needs_confirmation
            ep = get_episode_by_url(new_video["url"])
            assert ep["status"] == "needs_confirmation"

    def test_05_auto_job_created_when_score_sufficient(self, series_with_good_score):
        """Job được tạo tự động khi series_score ≥ 7 và risk < 6"""
        # Mock: series_score = 8.2, risk = 2
        with mock_series_metrics(series_score=8.2, risk_score=2):
            result = trigger_series_check(series_with_good_score["id"])

        assert result["job_created"] == True
        assert result["job_id"] is not None
        job = get_job(result["job_id"])
        assert job["status"] in ["pending", "processing"]
        # Job phải ở trạng thái chờ duyệt sau khi xử lý xong
        # (không thể auto-publish)

    def test_06_no_auto_job_when_risk_high(self, series_id):
        """Không tạo job tự động khi risk_score >= 6"""
        with mock_series_metrics(series_score=8.5, risk_score=7):
            result = trigger_series_check(series_id)

        assert result["job_created"] == False
        assert result["alert_sent"] == True
        assert "risk_too_high" in result["reason"]

    def test_07_series_score_calculation(self):
        """Công thức series_score tính đúng"""
        score = calculate_series_score(
            cn_performance_score=8.0,
            vn_trend_score=9.0,
            series_health_score=7.0
        )
        expected = 8.0 * 0.35 + 9.0 * 0.40 + 7.0 * 0.25
        assert abs(score - expected) < 0.01

    def test_08_paused_series_not_checked(self, paused_series_id):
        """Series đã pause không được check"""
        result = trigger_series_check(paused_series_id)
        assert result["skipped"] == True
        assert result["reason"] == "series_paused"

    def test_09_cn_vs_vn_metrics_insight(self, series_with_published_episodes):
        """LLM tạo được insights so sánh CN vs VN"""
        insight = generate_series_insight(series_with_published_episodes["id"])
        assert insight["series_score"] is not None
        assert insight["vn_trend"] in ["growing", "stable", "declining"]
        assert len(insight["insights"]) >= 1
        assert insight["recommendation"] in ["continue", "review_manually", "pause"]

    def test_10_celery_beat_schedules_check(self):
        """Celery Beat schedule check đúng theo check_interval_hours"""
        series = create_series(check_interval_hours=6)
        # Sau khi check, next_check_at phải là ~6 giờ sau
        trigger_series_check(series["id"])
        updated = get_series(series["id"])
        expected_next = updated["last_checked_at"] + timedelta(hours=6)
        actual_next = updated["next_check_at"]
        assert abs((actual_next - expected_next).total_seconds()) < 60
```

---

### FLOW 4 — Publishing (Review → Public)

**Mục tiêu:** Verify không thể publish mà không qua đủ checkpoint.

```python
# tests/e2e/test_publishing_flow.py

class TestPublishingFlow:

    def test_01_cannot_publish_without_approve(self, completed_job):
        """Không thể publish output video chưa được approve"""
        output_video = get_output_video(completed_job["output_video_id"])
        assert output_video["upload_status"] == "pending"

        response = api_post(f"/api/v1/output-videos/{output_video['id']}/publish", {
            "platform": "youtube",
            "confirm_reviewed": True
        })
        assert response.status_code == 422
        assert "output_not_approved" in response.json()["error_code"]

    def test_02_cannot_publish_without_confirm_reviewed(self, approved_output):
        """API từ chối publish nếu thiếu confirm_reviewed: true"""
        # Upload private trước
        api_post(f"/api/v1/output-videos/{approved_output['id']}/upload", {
            "platform": "youtube",
            "privacy": "private"
        })
        wait_for_upload(approved_output["id"])

        # Publish không có confirm_reviewed
        response = api_post(f"/api/v1/output-videos/{approved_output['id']}/publish", {
            "platform": "youtube"
            # Thiếu confirm_reviewed
        })
        assert response.status_code == 400
        assert "confirm_reviewed_required" in response.json()["error_code"]

        # Publish với confirm_reviewed: false
        response = api_post(f"/api/v1/output-videos/{approved_output['id']}/publish", {
            "platform": "youtube",
            "confirm_reviewed": False
        })
        assert response.status_code == 400

    def test_03_publish_success_with_proper_flow(self, approved_output, mock_youtube):
        """Full publish flow thành công"""
        # Upload private
        upload_response = api_post(
            f"/api/v1/output-videos/{approved_output['id']}/upload",
            {"platform": "youtube", "privacy": "private"}
        )
        assert upload_response.status_code == 202

        wait_for_upload(approved_output["id"])
        output = get_output_video(approved_output["id"])
        assert output["upload_status"] == "uploaded_private"
        assert output["platform_video_id"] is not None

        # Publish
        publish_response = api_post(
            f"/api/v1/output-videos/{approved_output['id']}/publish",
            {"platform": "youtube", "confirm_reviewed": True}
        )
        assert publish_response.status_code == 200
        output = get_output_video(approved_output["id"])
        assert output["upload_status"] == "published"

    def test_04_audit_log_records_all_actions(self, output_video_id):
        """Audit log ghi lại đầy đủ các action"""
        logs = get_audit_logs(entity_id=output_video_id)
        action_types = [l["action"] for l in logs]
        assert "output_approved" in action_types
        assert "video_published" in action_types
        for log in logs:
            assert log["user_id"] is not None
            assert log["created_at"] is not None

    def test_05_youtube_upload_private_by_default(self, approved_output, mock_youtube_api):
        """YouTube upload luôn là private, không phải public"""
        api_post(f"/api/v1/output-videos/{approved_output['id']}/upload", {
            "platform": "youtube",
            "privacy": "private"
        })
        wait_for_upload(approved_output["id"])
        # Verify YouTube API được gọi với privacyStatus = "private"
        called_with = mock_youtube_api.last_insert_call()
        assert called_with["body"]["status"]["privacyStatus"] == "private"

    def test_06_tiktok_shows_file_ready_notification(self, approved_output):
        """TikTok không upload API, chỉ thông báo file ready"""
        result = get_tiktok_upload_status(approved_output["id"])
        assert result["type"] == "manual_required"
        assert result["file_path"] is not None
        assert os.path.exists(result["file_path"])
        assert "instructions" in result
```

---

### FLOW 5 — Video Transform

**Mục tiêu:** Verify các transform áp dụng đúng và không làm hỏng nội dung.

```python
# tests/e2e/test_transform_flow.py

class TestTransformFlow:

    def test_01_pillarbox_changes_dimensions(self, dubbed_video_path):
        """Pillarbox thêm đúng 120px chiều ngang"""
        original = get_video_info(dubbed_video_path)
        result = apply_pillarbox(dubbed_video_path, width_each_side=60)
        output = get_video_info(result["output_path"])
        assert output["width"] == original["width"] + 120
        assert output["height"] == original["height"]  # height không đổi

    def test_02_logo_overlay_present(self, dubbed_video_path, logo_path):
        """Logo xuất hiện trong video output"""
        result = apply_logo_overlay(dubbed_video_path, logo_path, position="top_right")
        # Extract frame và kiểm tra pixel vùng top-right
        frame = extract_frame(result["output_path"], timestamp=1.0)
        logo = load_image(logo_path)
        # Verify logo region có trong frame (simplified: check không toàn đen)
        logo_region = crop_frame(frame, x=frame.width-60, y=0, w=48, h=48)
        assert not is_all_black(logo_region)

    def test_03_bgm_volume_low(self, dubbed_video_path, bgm_path):
        """Nhạc nền volume không vượt quá 10% so với thoại"""
        result = apply_bgm(dubbed_video_path, bgm_path, volume=0.08)
        audio_analysis = analyze_audio_levels(result["output_path"])
        # BGM không át tiếng thoại
        assert audio_analysis["speech_to_bgm_ratio"] > 5.0  # thoại to hơn ít nhất 5x

    def test_04_subtitle_burned_in(self, dubbed_video_path, srt_path):
        """Subtitle tiếng Việt xuất hiện trong video"""
        result = burn_subtitles(dubbed_video_path, srt_path)
        # Extract frame tại thời điểm có subtitle
        first_seg = parse_srt(srt_path)[0]
        mid_time = (first_seg.start + first_seg.end) / 2
        frame = extract_frame(result["output_path"], timestamp=mid_time)
        # Frame có text region (simplified: check có pixel trắng vùng subtitle)
        subtitle_region = crop_frame(frame, x=0, y=frame.height-120, w=frame.width, h=80)
        assert has_white_pixels(subtitle_region)

    def test_05_full_transform_preserves_duration(self, dubbed_video_path):
        """Duration không thay đổi sau transform (±0.5s)"""
        original_dur = get_video_duration(dubbed_video_path)
        result = apply_full_transform(dubbed_video_path)
        output_dur = get_video_duration(result["output_path"])
        assert abs(output_dur - original_dur) < 0.5

    def test_06_transform_is_idempotent_check(self, dubbed_video_path):
        """Không thể apply transform 2 lần trên cùng job (tránh double-transform)"""
        job = create_transform_job(dubbed_video_path)
        complete_transform_job(job["id"])
        # Thử trigger lại
        response = api_post(f"/api/v1/jobs/{job['id']}/transform")
        assert response.status_code == 409  # Conflict

    def test_07_bgm_loops_if_shorter_than_video(self, dubbed_video_path, short_bgm_path):
        """BGM ngắn hơn video → loop tự động"""
        bgm_dur = get_audio_duration(short_bgm_path)
        video_dur = get_video_duration(dubbed_video_path)
        assert bgm_dur < video_dur  # precondition

        result = apply_bgm(dubbed_video_path, short_bgm_path, volume=0.08)
        output_dur = get_video_duration(result["output_path"])
        # BGM phải kéo dài bằng video
        output_audio_dur = get_audio_duration(result["output_path"])
        assert abs(output_audio_dur - video_dur) < 0.5

    def test_08_subtitle_encoding_utf8(self, dubbed_video_path, utf8_srt_path):
        """SRT với ký tự Unicode tiếng Việt không gây lỗi burn-in"""
        # SRT chứa ký tự có dấu: ắ, ặ, ổ, ề...
        result = burn_subtitles(dubbed_video_path, utf8_srt_path)
        assert result["success"] == True
        assert os.path.exists(result["output_path"])
```

---

### FLOW 6 — Transcript Edit & Re-TTS

**Mục tiêu:** Verify người dùng chỉnh transcript → TTS lại → sync lại đúng.

```python
# tests/e2e/test_transcript_edit_flow.py

class TestTranscriptEditFlow:

    def test_01_get_transcript_segments(self, completed_job_id):
        """API trả về đúng danh sách segments"""
        response = api_get(f"/api/v1/jobs/{completed_job_id}/transcript")
        assert response.status_code == 200
        segments = response.json()["segments"]
        assert len(segments) > 0
        for seg in segments:
            assert "segment_index" in seg
            assert "start_time" in seg
            assert "end_time" in seg
            assert "text_zh" in seg
            assert "text_vi" in seg
            assert seg["start_time"] < seg["end_time"]

    def test_02_edit_segment_text(self, completed_job_id, segment_id):
        """PATCH cập nhật text_vi của segment"""
        new_text = "Xin chào mọi người, hôm nay chúng ta cùng xem sản phẩm này."
        response = api_patch(
            f"/api/v1/jobs/{completed_job_id}/transcript/{segment_id}",
            {"text_vi": new_text}
        )
        assert response.status_code == 200
        updated = api_get(f"/api/v1/jobs/{completed_job_id}/transcript/{segment_id}").json()
        assert updated["text_vi"] == new_text
        assert updated["is_edited"] == True

    def test_03_retts_after_edit_updates_audio(self, completed_job_id, edited_segment_id):
        """Re-TTS sau khi chỉnh → audio file được cập nhật"""
        # Lấy timestamp audio cũ
        old_audio_mtime = get_segment_audio_mtime(completed_job_id, edited_segment_id)
        # Trigger re-TTS cho segment đã chỉnh
        api_post(f"/api/v1/jobs/{completed_job_id}/transcript/retts", {
            "segment_ids": [edited_segment_id]
        })
        wait_for_retts(completed_job_id)
        # Audio file phải được cập nhật
        new_audio_mtime = get_segment_audio_mtime(completed_job_id, edited_segment_id)
        assert new_audio_mtime > old_audio_mtime

    def test_04_retts_all_rebuilds_dubbed_video(self, completed_job_id):
        """Re-TTS toàn bộ → dubbed video được rebuild"""
        old_output_mtime = get_output_mtime(completed_job_id)
        api_post(f"/api/v1/jobs/{completed_job_id}/transcript/retts", {
            "all": True
        })
        wait_for_retts(completed_job_id)
        new_output_mtime = get_output_mtime(completed_job_id)
        assert new_output_mtime > old_output_mtime
```

---

### FLOW 7 — Error Recovery

**Mục tiêu:** Verify hệ thống xử lý đúng các trường hợp lỗi.

```python
# tests/e2e/test_error_recovery_flow.py

class TestErrorRecoveryFlow:

    def test_01_invalid_url_fails_gracefully(self):
        """URL không valid → job fail với error_code rõ ràng"""
        job = create_job({"source_url": "https://bilibili.com/video/invalid_url_99999"})
        result = wait_for_job(job["id"], timeout_minutes=5)
        assert result["status"] == "failed"
        assert result["error_code"] == "DOWNLOAD_FAILED"
        assert result["error_message"] is not None

    def test_02_low_asr_confidence_flags_warning(self, noisy_audio_video):
        """Video tiếng ồn → ASR confidence thấp → cảnh báo, không block"""
        job = create_job({"source_url": noisy_audio_video, "mode": "dubbing"})
        result = wait_for_job(job["id"], timeout_minutes=20)
        # Job vẫn hoàn thành, nhưng có warning
        assert result["status"] == "completed"
        assert result["warnings"] is not None
        warning_codes = [w["code"] for w in result["warnings"]]
        assert "LOW_ASR_CONFIDENCE" in warning_codes

    def test_03_tts_retry_on_failure(self, mock_edge_tts_fail_twice):
        """edge-tts fail 2 lần → retry → lần 3 thành công"""
        # Mock: edge-tts fail 2 lần đầu, lần 3 OK
        with mock_edge_tts_fail_twice():
            job = create_job({"source_url": "valid_url", "mode": "dubbing"})
            result = wait_for_job(job["id"], timeout_minutes=20)
        assert result["status"] == "completed"

    def test_04_speed_factor_retry_on_out_of_range(self, long_sentence_video):
        """Câu dài khiến speed_factor < 0.75 → tự rút gọn và retry"""
        job = create_job({"source_url": long_sentence_video, "mode": "dubbing"})
        result = wait_for_job(job["id"], timeout_minutes=20)
        assert result["status"] == "completed"
        # Verify không có segment nào có speed_factor < 0.75
        segments = get_transcript_segments(job["id"])
        for seg in segments:
            if seg["speed_factor"] is not None:
                assert seg["speed_factor"] >= 0.75, \
                    f"Segment {seg['segment_index']}: speed_factor={seg['speed_factor']}"

    def test_05_job_cancellable_during_processing(self):
        """Job đang xử lý có thể bị cancel"""
        job = create_job({"source_url": "long_video_url", "mode": "dubbing"})
        # Chờ job bắt đầu
        wait_for_status(job["id"], target_status="processing", timeout=30)
        # Cancel
        response = api_delete(f"/api/v1/jobs/{job['id']}")
        assert response.status_code == 200
        # Sau cancel, status = cancelled
        result = wait_for_job(job["id"], timeout_minutes=2)
        assert result["status"] == "cancelled"

    def test_06_storage_cleanup_removes_processing_files(self, old_completed_job):
        """Cleanup job xóa file processing sau 7 ngày, giữ file output"""
        # Simulate job đã hoàn thành > 7 ngày
        processing_path = f"/storage/processing/{old_completed_job['id']}"
        output_path = f"/storage/output/{old_completed_job['id']}"
        assert os.path.exists(processing_path)
        assert os.path.exists(output_path)

        run_cleanup_job()

        assert not os.path.exists(processing_path)  # Đã xóa
        assert os.path.exists(output_path)           # Vẫn còn
```

---

### Test fixtures và helpers

```python
# tests/conftest.py

import pytest
import os
import time
import subprocess
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "fixtures"

@pytest.fixture(scope="session")
def sample_video_5min():
    """Video Bilibili story drama ~5 phút, không nhạc"""
    path = FIXTURES_DIR / "sample_zh_drama_5min.mp4"
    if not path.exists():
        # Download fixture nếu chưa có
        subprocess.run([
            "yt-dlp",
            "https://www.bilibili.com/video/BV_FIXTURE_URL",
            "-o", str(path),
            "--format", "bestvideo[height<=720]+bestaudio/best[height<=720]"
        ], check=True)
    return str(path)

@pytest.fixture
def create_job():
    def _create(params):
        response = api_post("/api/v1/jobs", params)
        assert response.status_code == 201
        return response.json()
    return _create

@pytest.fixture
def wait_for_job():
    def _wait(job_id, timeout_minutes=30):
        deadline = time.time() + timeout_minutes * 60
        while time.time() < deadline:
            status = api_get(f"/api/v1/jobs/{job_id}").json()
            if status["status"] in ["completed", "failed", "cancelled"]:
                return status
            time.sleep(10)
        raise TimeoutError(f"Job {job_id} không hoàn thành trong {timeout_minutes} phút")
    return _wait

def has_cjk_chars(text: str) -> bool:
    return any('\u4e00' <= c <= '\u9fff' for c in text)

def get_video_info(path: str) -> dict:
    result = subprocess.run([
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_streams", "-show_format", path
    ], capture_output=True, text=True)
    import json
    data = json.loads(result.stdout)
    video_stream = next(s for s in data["streams"] if s["codec_type"] == "video")
    audio_streams = [s for s in data["streams"] if s["codec_type"] == "audio"]
    return {
        "width": int(video_stream["width"]),
        "height": int(video_stream["height"]),
        "duration": float(data["format"]["duration"]),
        "has_video": True,
        "has_audio": len(audio_streams) > 0
    }
```

---

### Chạy test

```bash
# Cài đặt dependencies test
pip install pytest pytest-asyncio httpx

# Chạy toàn bộ E2E test suite
pytest tests/e2e/ -v --timeout=1800

# Chạy từng flow riêng lẻ
pytest tests/e2e/test_dubbing_flow.py -v
pytest tests/e2e/test_risk_check_flow.py -v
pytest tests/e2e/test_series_tracker_flow.py -v
pytest tests/e2e/test_publishing_flow.py -v
pytest tests/e2e/test_transform_flow.py -v
pytest tests/e2e/test_transcript_edit_flow.py -v
pytest tests/e2e/test_error_recovery_flow.py -v

# Chạy với mock (không cần external services)
pytest tests/e2e/ -v -m "not requires_real_api"

# Chạy chỉ unit test nhanh
pytest tests/unit/ -v
```

---

## 12. Những điểm cần cẩn thận

### 12.1. Bản quyền

Điều quan trọng nhất. Hệ thống này có thể bị lạm dụng nếu không có kiểm soát.

Biện pháp kỹ thuật đã thiết kế:
- Risk Check bắt buộc trước mọi job.
- Hard block risk ≥ 9 (chỉ Admin unlock).
- Không có tính năng xóa watermark.
- Không hỗ trợ batch import hàng loạt.
- Mọi publish đều cần confirm_reviewed: true.
- Audit log đầy đủ.

Khuyến nghị pháp lý:
- Tham khảo luật sư về fair use / transformative use tại Việt Nam trước khi vận hành thương mại.
- Terms of Service bắt buộc người dùng ký kết, trong đó nêu rõ trách nhiệm pháp lý thuộc về người dùng.
- Ưu tiên liên hệ creator Bilibili xin phép — nhiều creator Trung Quốc sẵn sàng cho phép nếu được credit đúng cách.

### 12.2. Douyin vs Bilibili

Douyin không có public API và chặn scraping nghiêm. **Hệ thống này chỉ hỗ trợ Bilibili trong phiên bản hiện tại.** Đây là quyết định có chủ ý — Bilibili có API công khai, nội dung story series phong phú, và ít vấn đề hơn về quyền riêng tư của creator.

### 12.3. edge-tts giới hạn

edge-tts (Microsoft) miễn phí nhưng:
- Rate limit không công bố chính thức — nếu gọi quá nhiều, Microsoft có thể chặn IP.
- Chất lượng tốt nhưng không bằng có phí (FPT.AI, ElevenLabs).
- Giải pháp: Thêm delay 0.5s giữa mỗi segment call, rotate IP nếu cần.
- Backup: FPT.AI (~$0.01–0.02/phút) khi edge-tts gặp vấn đề.

### 12.4. Ollama/Qwen2 cho dịch

Qwen2-7B chạy local cho chất lượng dịch khá tốt với tiếng Trung thông thường, nhưng:
- Dịch slang, tiếng lóng, hoặc từ địa phương có thể sai.
- Cần glossary inject vào prompt cho từng niche (từ văn phòng, từ ẩm thực, v.v.).
- Với video quan trọng, nên dùng GPT-4o-mini (rẻ hơn GPT-4o, chất lượng tốt hơn nhiều Qwen2 nhỏ).

### 12.5. Hardware và tốc độ xử lý

Video 10 phút trên CPU mất 80–120 phút. Với GPU NVIDIA 8GB+ VRAM, faster-whisper và pipeline chạy trong 10–15 phút. Đây là sự khác biệt lớn khi cần xử lý nhiều tập series mỗi tuần.

### 12.6. Chi phí vận hành (khi dùng API)

| Kịch bản | Chi phí ước tính/tháng |
|---|---|
| 100% local (Ollama + edge-tts) | ~$0 (chỉ điện) |
| 10 video/tuần, GPT-4o-mini dịch | ~$5–10/tháng |
| 10 video/tuần, FPT.AI TTS | ~$10–20/tháng |
| 10 video/tuần, full local | ~$0 + điện |

### 12.7. YouTube quota

YouTube Data API miễn phí nhưng có quota 10,000 units/ngày:
- Upload 1 video: ~1,600 units.
- Lấy analytics 1 video: ~5 units.
- Tối đa: ~6 upload/ngày với 1 project.
- Giải pháp: Tạo nhiều Google Cloud project hoặc đăng ký quota tăng (miễn phí, cần justify).

---

> **Tóm tắt v2.0:** CN2VN tập trung vào story series / drama ngắn không nhạc, dùng stack hoàn toàn miễn phí (yt-dlp + faster-whisper + Ollama + edge-tts + Auto-Synced + FFmpeg), giải quyết triệt để vấn đề timing drift, và có bộ E2E test 7 flow với 40+ test case để đảm bảo chất lượng từng bước trong pipeline.

---

## Phụ lục A — Cấu trúc thư mục dự án

```
cn2vn/
├── apps/
│   ├── frontend/                    # Next.js 14
│   │   ├── app/
│   │   │   ├── (dashboard)/
│   │   │   │   ├── jobs/
│   │   │   │   ├── series/
│   │   │   │   ├── sources/
│   │   │   │   └── settings/
│   │   │   └── layout.tsx
│   │   └── components/
│   │
│   ├── api-node/                    # NestJS
│   │   ├── src/
│   │   │   ├── auth/
│   │   │   ├── series/
│   │   │   ├── sources/
│   │   │   ├── jobs/
│   │   │   ├── review/
│   │   │   └── publishing/
│   │   └── package.json
│   │
│   └── api-python/                  # FastAPI + Celery
│       ├── agents/
│       │   ├── source_agent.py
│       │   ├── risk_check_agent.py
│       │   ├── dubbing_agent.py
│       │   ├── transform_agent.py
│       │   ├── metadata_agent.py
│       │   ├── series_tracker_agent.py
│       │   └── publishing_agent.py
│       ├── pipeline/
│       │   ├── download.py          # yt-dlp wrapper
│       │   ├── asr.py               # faster-whisper wrapper
│       │   ├── translate.py         # Ollama / OpenAI
│       │   ├── tts.py               # edge-tts wrapper
│       │   ├── sync.py              # Auto-Synced logic
│       │   └── ffmpeg_utils.py      # FFmpeg helpers
│       ├── tasks/
│       │   ├── dubbing_tasks.py     # Celery tasks
│       │   ├── series_tasks.py
│       │   └── beat_schedule.py     # Celery Beat config
│       ├── models/                  # SQLAlchemy models
│       ├── migrations/              # Alembic
│       ├── main.py                  # FastAPI app
│       ├── worker.py                # Celery app
│       └── requirements.txt
│
├── tests/
│   ├── e2e/
│   │   ├── test_dubbing_flow.py
│   │   ├── test_risk_check_flow.py
│   │   ├── test_series_tracker_flow.py
│   │   ├── test_publishing_flow.py
│   │   ├── test_transform_flow.py
│   │   ├── test_transcript_edit_flow.py
│   │   └── test_error_recovery_flow.py
│   ├── unit/
│   │   ├── test_asr.py
│   │   ├── test_translate.py
│   │   ├── test_sync.py
│   │   ├── test_risk_scoring.py
│   │   ├── test_series_detection.py
│   │   └── test_ffmpeg_utils.py
│   ├── fixtures/
│   │   ├── sample_zh_drama_5min.mp4     # Video test (không commit git)
│   │   ├── sample_zh_drama_10min.mp4
│   │   ├── sample_noisy_audio.mp4       # Video tiếng ồn cho test ASR
│   │   ├── sample_with_music.mp4        # Video có nhạc cho test risk
│   │   ├── transcript_zh.srt            # SRT mẫu tiếng Trung
│   │   ├── translation_vi.srt           # SRT mẫu tiếng Việt
│   │   ├── logo.png                     # Logo test 48x48
│   │   ├── bgm_free_30s.mp3             # Nhạc nền ngắn (test loop)
│   │   └── bgm_free_10min.mp3           # Nhạc nền dài
│   ├── conftest.py
│   ├── helpers.py
│   └── pytest.ini
│
├── storage/                         # MinIO local mount
│   ├── uploads/
│   ├── processing/
│   └── output/
│
├── assets/
│   ├── logo.png
│   └── bgm_free.mp3
│
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Phụ lục B — Unit Tests chi tiết

Unit test kiểm tra từng module riêng lẻ, không cần full pipeline. Chạy nhanh (< 2 phút toàn bộ).

```python
# tests/unit/test_risk_scoring.py

from agents.risk_check_agent import calculate_risk_score, classify_flags

class TestRiskScoring:

    def test_clean_drama_zero_score(self):
        flags = classify_flags(
            description="搞笑日常短剧，纯对话，无背景音乐",
            title="打工人的日常 第15集",
            has_watermark=False
        )
        score = calculate_risk_score(flags)
        assert score <= 2

    def test_music_keyword_adds_score(self):
        flags_no_music = classify_flags(description="纯对话剧情", title="短剧")
        flags_with_music = classify_flags(description="OST超好听，配乐精彩", title="短剧")
        assert calculate_risk_score(flags_with_music) > calculate_risk_score(flags_no_music)

    def test_tv_show_clip_max_score(self):
        flags = classify_flags(
            description="甄嬛传精彩片段",
            title="《甄嬛传》高清合集",
            has_watermark=False
        )
        score = calculate_risk_score(flags)
        assert score >= 8

    def test_watermark_flag_detected(self):
        flags = classify_flags(
            description="转自抖音@某某博主，侵删",
            title="搬运"
        )
        assert "watermark_detected" in flags

    def test_score_never_exceeds_10(self):
        # Worst case: tất cả flags đều positive
        flags = [
            "copyrighted_music", "watermark_detected",
            "copyrighted_show", "idol_content",
            "no_added_value", "no_permission"
        ]
        score = calculate_risk_score(flags)
        assert score <= 10

    def test_score_never_below_zero(self):
        score = calculate_risk_score([])
        assert score >= 0


# tests/unit/test_series_detection.py

import re
from agents.series_tracker_agent import (
    detect_episode_number,
    EPISODE_PATTERNS
)

class TestSeriesDetection:

    def test_chinese_episode_format(self):
        assert detect_episode_number("打工人的日常 第15集") == 15
        assert detect_episode_number("搞笑短剧 第3话") == 3
        assert detect_episode_number("日常第100集完结") == 100

    def test_english_episode_format(self):
        assert detect_episode_number("Daily Life EP15") == 15
        assert detect_episode_number("Drama EP.03") == 3
        assert detect_episode_number("S01E07 workplace comedy") == 7

    def test_no_episode_number_returns_none(self):
        assert detect_episode_number("今天心情不好") is None
        assert detect_episode_number("随便聊聊") is None

    def test_episode_zero_not_detected_as_false(self):
        # Tập 0 hiếm nhưng valid
        result = detect_episode_number("第0集 特别篇")
        assert result == 0 or result is None  # tùy implementation

    def test_large_episode_number(self):
        assert detect_episode_number("第999集") == 999


# tests/unit/test_sync.py

from pipeline.sync import calculate_speed_factor, clamp_speed_factor

class TestAudioSync:

    def test_speed_factor_normal_case(self):
        # TTS duration = 4.2s, SRT slot = 3.5s → cần speedup
        factor = calculate_speed_factor(raw_duration=4.2, desired_duration=3.5)
        assert abs(factor - 4.2/3.5) < 0.001

    def test_speed_factor_within_range(self):
        factor = calculate_speed_factor(raw_duration=3.0, desired_duration=3.5)
        assert 0.75 <= factor <= 1.4

    def test_speed_factor_clamping_too_fast(self):
        # raw=5.0, desired=3.0 → factor=1.67 → clamp to 1.4
        clamped = clamp_speed_factor(
            calculate_speed_factor(raw_duration=5.0, desired_duration=3.0)
        )
        assert clamped == 1.4

    def test_speed_factor_clamping_too_slow(self):
        # raw=2.0, desired=5.0 → factor=0.4 → clamp to 0.75
        clamped = clamp_speed_factor(
            calculate_speed_factor(raw_duration=2.0, desired_duration=5.0)
        )
        assert clamped == 0.75

    def test_equal_duration_factor_one(self):
        factor = calculate_speed_factor(raw_duration=3.5, desired_duration=3.5)
        assert abs(factor - 1.0) < 0.001


# tests/unit/test_translate.py

from pipeline.translate import (
    validate_translation_length,
    has_cjk_chars,
    batch_segments
)

class TestTranslate:

    def test_no_cjk_in_valid_vi_text(self):
        assert not has_cjk_chars("Xin chào mọi người")
        assert not has_cjk_chars("Hôm nay thời tiết đẹp quá!")

    def test_cjk_detected_in_zh_text(self):
        assert has_cjk_chars("大家好")
        assert has_cjk_chars("今天天气很好")

    def test_length_validation_within_limit(self):
        zh_text = "你好" * 10           # 20 chars
        vi_text = "Xin chào " * 3      # 27 chars → 135% → vượt 120%
        result = validate_translation_length(zh_text, vi_text, max_ratio=1.20)
        assert result["within_limit"] == False
        assert result["ratio"] > 1.20

    def test_length_validation_ok(self):
        zh_text = "今天我去上班了，遇到了很有趣的事情"  # dài
        vi_text = "Hôm nay tôi đi làm và gặp điều thú vị"  # ngắn hơn
        result = validate_translation_length(zh_text, vi_text, max_ratio=1.20)
        assert result["within_limit"] == True

    def test_batch_segments_correct_size(self):
        segments = list(range(17))
        batches = list(batch_segments(segments, batch_size=5))
        assert len(batches) == 4              # 5+5+5+2
        assert len(batches[0]) == 5
        assert len(batches[-1]) == 2

    def test_batch_segments_preserves_order(self):
        segments = [{"index": i, "text": f"seg{i}"} for i in range(10)]
        batches = list(batch_segments(segments, batch_size=3))
        all_indices = [s["index"] for batch in batches for s in batch]
        assert all_indices == list(range(10))


# tests/unit/test_ffmpeg_utils.py

import os
import subprocess
import pytest
from pipeline.ffmpeg_utils import (
    get_video_info,
    get_audio_duration,
    apply_pillarbox,
    extract_audio
)

class TestFFmpegUtils:

    def test_get_video_info_returns_correct_fields(self, tmp_video_path):
        info = get_video_info(tmp_video_path)
        assert "width" in info
        assert "height" in info
        assert "duration" in info
        assert "has_audio" in info
        assert isinstance(info["width"], int)
        assert isinstance(info["duration"], float)
        assert info["duration"] > 0

    def test_extract_audio_correct_format(self, tmp_video_path, tmp_path):
        audio_path = str(tmp_path / "audio.wav")
        extract_audio(tmp_video_path, audio_path)
        assert os.path.exists(audio_path)
        # Verify WAV format, 16kHz, mono
        result = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_streams", audio_path],
            capture_output=True, text=True
        )
        import json
        data = json.loads(result.stdout)
        audio_stream = data["streams"][0]
        assert audio_stream["codec_name"] == "pcm_s16le"
        assert int(audio_stream["sample_rate"]) == 16000
        assert int(audio_stream["channels"]) == 1

    def test_pillarbox_increases_width(self, tmp_video_path, tmp_path):
        output = str(tmp_path / "padded.mp4")
        original = get_video_info(tmp_video_path)
        apply_pillarbox(tmp_video_path, output, width_each_side=60)
        result = get_video_info(output)
        assert result["width"] == original["width"] + 120
        assert result["height"] == original["height"]

    def test_nonexistent_file_raises(self):
        with pytest.raises(FileNotFoundError):
            get_video_info("/nonexistent/path/video.mp4")

    @pytest.fixture
    def tmp_video_path(self, tmp_path):
        """Tạo video test 5 giây bằng FFmpeg"""
        path = str(tmp_path / "test.mp4")
        subprocess.run([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=duration=5:size=1080x1920:rate=30",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
            "-c:v", "libx264", "-c:a", "aac",
            path
        ], check=True, capture_output=True)
        return path
```

---

## Phụ lục C — Môi trường biến (.env.example)

```bash
# ============================================================
# CN2VN Video Agent — Environment Variables
# ============================================================

# Database
DATABASE_URL=postgresql://cn2vn:localpassword@localhost:5432/cn2vn

# Redis
REDIS_URL=redis://localhost:6379/0

# Storage (MinIO local)
S3_ENDPOINT=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin
S3_BUCKET=cn2vn
STORAGE_LOCAL_PATH=./storage

# LLM — chọn 1 trong 2
LLM_PROVIDER=ollama                  # ollama | openai
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2:7b
OPENAI_API_KEY=sk-...               # Chỉ cần nếu dùng OpenAI
OPENAI_MODEL=gpt-4o-mini

# TTS
TTS_PROVIDER=edge-tts               # edge-tts | fptai
TTS_DEFAULT_VOICE=vi-VN-HoaiMyNeural
# FPT.AI (backup)
FPTAI_API_KEY=                      # Điền nếu dùng FPT.AI

# ASR
WHISPER_MODEL=large-v2              # tiny | base | small | medium | large-v2
WHISPER_DEVICE=cuda                 # cuda | cpu
WHISPER_COMPUTE_TYPE=float16        # float16 (GPU) | int8 (CPU)

# YouTube
YOUTUBE_CLIENT_ID=
YOUTUBE_CLIENT_SECRET=
YOUTUBE_REFRESH_TOKEN=             # Lấy từ OAuth flow một lần

# App
NODE_ENV=development
API_NODE_PORT=3000
API_PYTHON_PORT=8000
FRONTEND_PORT=3001
JWT_SECRET=change-this-to-random-secret-in-production
JWT_EXPIRES_IN=7d

# Celery
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2
CELERY_WORKER_CONCURRENCY=2

# Rate limiting
MAX_JOBS_PER_USER_PER_DAY=20       # Editor
MAX_JOBS_PER_DAY_ADMIN=100

# Storage cleanup
PROCESSING_FILE_TTL_DAYS=7         # Xóa file processing sau N ngày
OUTPUT_FILE_TTL_DAYS=90            # Xóa file output sau N ngày

# Risk check
DEFAULT_RISK_BLOCK_THRESHOLD=9     # Score >= này: block
DEFAULT_RISK_WARN_THRESHOLD=6      # Score >= này: cảnh báo

# Series Tracker
SERIES_DEFAULT_CHECK_INTERVAL_HOURS=12
SERIES_NARRATIVE_CONFIDENCE_AUTO=0.85     # Tự động thêm nếu confidence >= này
SERIES_NARRATIVE_CONFIDENCE_CONFIRM=0.60  # Cần xác nhận nếu >= này
SERIES_AUTO_JOB_MIN_SCORE=7.0            # Tạo job tự động nếu score >= này
```

---

## Phụ lục D — pytest.ini

```ini
[pytest]
testpaths = tests
asyncio_mode = auto
timeout = 1800
markers =
    e2e: End-to-end tests (cần full stack)
    unit: Unit tests (chạy nhanh, không cần external)
    requires_real_api: Cần YouTube/TikTok API thật
    requires_gpu: Cần GPU để chạy trong thời gian hợp lý
    slow: Test chạy lâu (> 5 phút)
log_cli = true
log_cli_level = INFO
filterwarnings =
    ignore::DeprecationWarning
    ignore::PendingDeprecationWarning
```

---

## Phụ lục E — Checklist trước khi chạy E2E test

```
□ Docker Compose đang chạy (postgres, redis, minio)
□ FastAPI Python server đang chạy (port 8000)
□ NestJS API đang chạy (port 3000)
□ Celery worker đang chạy
□ MinIO bucket "cn2vn" đã được tạo
□ Database migrations đã chạy (alembic upgrade head)
□ File fixtures trong tests/fixtures/ đã có
    □ sample_zh_drama_5min.mp4   (video test chính)
    □ sample_noisy_audio.mp4     (test ASR confidence thấp)
    □ logo.png                   (48x48px)
    □ bgm_free_30s.mp3           (test loop)
    □ transcript_zh.srt          (SRT mẫu)
    □ translation_vi.srt         (SRT dịch mẫu)
□ Ollama đang chạy với model qwen2:7b (nếu dùng local LLM)
□ faster-whisper model large-v2 đã download
    (tự động download lần đầu, ~3GB)
□ .env đã được copy và điền đủ từ .env.example
```

---

## Phụ lục F — Lệnh khởi động nhanh (Quick Start)

```bash
# 1. Clone và setup
git clone https://github.com/your-org/cn2vn.git
cd cn2vn
cp .env.example .env
# Điền các giá trị cần thiết vào .env

# 2. Khởi động services
docker-compose up -d postgres redis minio

# 3. Setup MinIO bucket
docker-compose run --rm minio-setup
# hoặc thủ công: vào http://localhost:9001, tạo bucket "cn2vn"

# 4. Setup Python environment
cd apps/api-python
python -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 5. Download Whisper model (lần đầu)
python -c "from faster_whisper import WhisperModel; WhisperModel('large-v2')"

# 6. Pull Ollama model (nếu dùng local LLM)
ollama pull qwen2:7b

# 7. Database migration
alembic upgrade head

# 8. Khởi động Python API + Worker
uvicorn main:app --host 0.0.0.0 --port 8000 &
celery -A worker worker --loglevel=info --concurrency=2 &

# 9. Setup Node.js
cd ../api-node
npm install
npm run start:dev &

# 10. Setup Frontend
cd ../frontend
npm install
npm run dev &

# 11. Test CLI pipeline (không cần UI)
cd ../../
python apps/api-python/pipeline/cli.py \
  --url "https://www.bilibili.com/video/BVxxxxx" \
  --mode dubbing \
  --output ./output/

# 12. Chạy unit test
cd apps/api-python
pytest tests/unit/ -v

# 13. Chạy E2E test (cần full stack đang chạy)
pytest tests/e2e/ -v -m "not requires_real_api"
```
