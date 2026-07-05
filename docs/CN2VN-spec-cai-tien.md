# CN2VN — Spec cải tiến chất lượng (dùng để giao việc cho dev hoặc AI coding agent)

Tài liệu này viết theo dạng spec/prompt cụ thể, có thể đưa thẳng cho Claude Code hoặc một dev khác để triển khai từng việc, không cần giải thích lại bối cảnh. Mỗi mục nêu: vấn đề, file liên quan, thay đổi cụ thể, và cách kiểm tra đã sửa đúng.

Thực hiện theo đúng thứ tự ưu tiên P0 → P3. Mỗi mục là một đơn vị làm việc độc lập, có thể giao riêng từng mục.

---

## P0 — Phải làm trước tiên (ảnh hưởng lớn nhất, rủi ro thấp)

### P0.1 — Nâng WHISPER_MODEL từ `base` lên `small`/`medium`

**Vấn đề:** `.env` đang set `WHISPER_MODEL=base` trên `WHISPER_DEVICE=cpu`. Model "base" có độ chính xác nhận diện tiếng Trung thấp, là nguyên nhân gốc gây sai từ/sai chữ Hán, kéo theo dịch sai dù bước dịch hoàn toàn đúng với input nó nhận được.

**Việc cần làm:**
1. Đổi `.env`: `WHISPER_MODEL=small` (thử trước), benchmark thời gian chạy trên CPU thực tế.
2. Nếu thời gian chấp nhận được, thử tiếp `WHISPER_MODEL=medium`.
3. Trong `asr.py`, thêm `vad_filter=True` vào `model.transcribe(...)` để cải thiện việc cắt segment theo giọng nói thực tế:
```python
raw_segments, _ = model.transcribe(
    str(audio_path),
    language="zh",
    word_timestamps=True,
    vad_filter=True,
)
```
4. Thêm tham số `initial_prompt` cho `transcribe()`, lấy từ biến môi trường mới `WHISPER_INITIAL_PROMPT` (mặc định rỗng), để người dùng có thể mồi tên riêng/thuật ngữ theo từng video:
```python
def asr_settings() -> ASRSettings:
    return ASRSettings(
        model_name=os.getenv("WHISPER_MODEL", "large-v2"),
        device=os.getenv("WHISPER_DEVICE", "auto"),
        compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "default"),
        initial_prompt=os.getenv("WHISPER_INITIAL_PROMPT", ""),
    )
```
(cần thêm field `initial_prompt: str` vào `ASRSettings`, truyền vào `model.transcribe(..., initial_prompt=resolved_initial_prompt or None)`)

**Cách kiểm tra:** Chạy lại cùng 1 video test với `base` vs `small`, so sánh transcript_original.json — đếm số chữ Hán "lạ"/không hợp ngữ cảnh giảm đi.

---

### P0.2 — Sửa `CN2VN_TRANSLATE_BATCH_SIZE` đang là config chết (không có tác dụng)

**Vấn đề:** `translate_segments(segments, provider=None, batch_size=5)` không đọc biến môi trường nào, và `cli.py` không truyền `batch_size`. Đổi `.env` hiện tại không có tác dụng gì.

**File: `translate.py`** — sửa hàm `translate_segments`:
```python
async def translate_segments(
    segments: list[ASRSegment],
    provider: str | None = None,
    batch_size: int | None = None,
) -> list[TranslationSegment]:
    provider = (provider or os.getenv("LLM_PROVIDER", "offline")).strip().lower()
    resolved_batch_size = batch_size or int(os.getenv("CN2VN_TRANSLATE_BATCH_SIZE", "20"))
    results: list[TranslationSegment] = []
    for offset in range(0, len(segments), resolved_batch_size):
        batch = segments[offset : offset + resolved_batch_size]
        ...
```
(giữ nguyên phần thân vòng lặp, chỉ đổi tên biến `batch_size` tham số → dùng `resolved_batch_size` khi slice)

**File: `.env`** — đổi `CN2VN_TRANSLATE_BATCH_SIZE=5` → `CN2VN_TRANSLATE_BATCH_SIZE=20` (tăng ngữ cảnh dịch, xem mục P0.3 để biết lý do tăng).

**File: `cli.py`** — thêm cờ CLI tùy chọn override:
```python
parser.add_argument("--translate-batch-size", type=int, default=None)
```
và truyền vào: `translations = await translate_segments(segments, provider=args.llm, batch_size=args.translate_batch_size)`

**Cách kiểm tra:** đặt `CN2VN_TRANSLATE_BATCH_SIZE=2`, chạy 1 đoạn ngắn, log số lần gọi Ollama phải tăng lên rõ rệt so với trước (mỗi batch tối đa 2 segment).

---

### P0.3 — Tăng ngữ cảnh hội thoại khi dịch (đi kèm P0.2)

**Vấn đề:** Batch nhỏ + system prompt hiện tại không nhấn đủ vào tính liên tục hội thoại → câu cụt dịch sai, xưng hô không nhất quán.

**File: `translate.py`** — sửa `_translation_system_prompt()`:
```python
def _translation_system_prompt() -> str:
    return (
        "You are a senior Chinese-to-Vietnamese dubbing translator for short web drama, "
        "system fantasy, isekai, game, and anime-style videos. The items in this batch are "
        "consecutive lines from the SAME continuous scene/conversation, in original order. "
        "Use earlier lines in the batch as context for later ones: keep pronoun choice "
        "(anh/em/tôi/cô/ngươi...), speaker tone, and terminology consistent across the whole batch. "
        "Translate into natural spoken Vietnamese, not literal word-by-word subtitles. "
        "Preserve meaning, speaker intent, names, and recurring terms. "
        "Use Vietnamese genre conventions: 穿越=xuyên không, 金手指=bàn tay vàng, 系统=hệ thống, 重生=trùng sinh. "
        "For short fragmented lines (a single word, a reaction, an interjection), infer meaning "
        "from the surrounding lines in this same batch rather than translating in isolation. "
        "Do not summarize, invent, moralize, or answer the speaker. Never output Chinese characters "
        "or question-mark placeholders. Keep each translation concise for the segment duration and "
        "max_chars. Return valid JSON only."
    )
```

**Cách kiểm tra:** chọn 1 batch có câu cụt kiểu "走吧"/"知道" đứng cạnh câu đầy đủ, dịch thử, xác nhận câu cụt được dịch hợp ngữ cảnh thay vì nghĩa chung chung.

---

### P0.4 — Chống chồng tiếng khi audio TTS tràn khung thời gian

**Vấn đề:** `clamp_speed_factor` giới hạn nén tối đa 1.4x; nếu cần nén hơn, audio segment dài hơn khung ASR. `build_audio_canvas` chỉ `overlay` theo `start_ms`, không kiểm tra tràn — segment sau bị đè tiếng lên segment trước.

**File: `sync.py`** — sửa `clamp_speed_factor` nới trần lên 1.6, và thêm cảnh báo khi vẫn không đủ:
```python
def clamp_speed_factor(raw_ms: int, desired_ms: int, minimum: float = 0.75, maximum: float = 1.6) -> float:
    if desired_ms <= 0:
        raise ValueError("desired_ms must be positive")
    raw_factor = raw_ms / desired_ms
    return max(minimum, min(maximum, raw_factor))
```

Sửa `build_audio_canvas` để cắt bớt audio nếu nó vẫn tràn sang segment kế tiếp, và log cảnh báo:
```python
def build_audio_canvas(
    synced_segments: list[SyncPlan],
    asr_segments: list[ASRSegment],
    output_path: Path,
) -> Path:
    from pydub import AudioSegment

    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = max(round(segment.end * 1000) for segment in asr_segments) if asr_segments else 0
    canvas = AudioSegment.silent(duration=duration_ms)
    by_index = {index: segment for index, segment in enumerate(asr_segments)}
    sorted_indices = sorted(by_index.keys(), key=lambda i: by_index[i].start)

    for position, index in enumerate(sorted_indices):
        plan = synced_segments[index]
        if plan.output_path is None:
            raise ValueError("synced segment is missing output_path")
        start_ms = round(by_index[index].start * 1000)
        audio = AudioSegment.from_file(plan.output_path)

        next_start_ms = None
        if position + 1 < len(sorted_indices):
            next_index = sorted_indices[position + 1]
            next_start_ms = round(by_index[next_index].start * 1000)

        if next_start_ms is not None and start_ms + len(audio) > next_start_ms:
            overflow_ms = start_ms + len(audio) - next_start_ms
            print(f"WARNING: segment {index} overflows into next segment by {overflow_ms}ms, trimming")
            audio = audio[: max(1, len(audio) - overflow_ms)]

        canvas = canvas.overlay(audio, position=start_ms)
    canvas.export(output_path, format="wav")
    return output_path
```

**Cách kiểm tra:** dựng test với 2 ASRSegment liên tiếp khung thời gian sát nhau (vd segment 0: 0.0–1.0s, segment 1: 1.0–2.0s) và TTS audio segment 0 dài 1.5s — xác nhận canvas output không có đoạn 2 giọng chồng nhau (nghe thử hoặc kiểm tra waveform), và log WARNING xuất hiện.

---

## P1 — Làm tiếp theo (tác động cao, cần thêm thời gian)

### P1.1 — Nâng cấp/đổi model dịch khỏi `qwen2.5:7b`

- Test A/B `qwen2.5:14b` (nếu phần cứng đủ VRAM/RAM) hoặc model API ngoài (DeepSeek-V3, GPT-4o-mini, Claude) cho bước dịch, giữ Ollama làm fallback offline khi `CN2VN_TRANSLATION_FALLBACK=offline`.
- Thêm provider mới trong `translate.py` theo pattern đã có (`_translate_with_ollama` → thêm `_translate_with_openai_compatible` hoặc tương tự), chọn qua `LLM_PROVIDER`.

### P1.2 — Repair có ngữ cảnh thay vì câu đơn lẻ

**File: `translate.py`** — `_repair_ollama_translation(segment)` hiện chỉ nhận 1 `ASRSegment`. Đổi chữ ký để nhận thêm `context_before: list[ASRSegment]` và `context_after: list[ASRSegment]` (2-3 câu mỗi bên, lấy từ batch gốc), đưa vào prompt repair:
```python
prompt = (
    "... (giữ nguyên phần đầu) ..."
    f"Ngữ cảnh trước: {' / '.join(s.text_zh for s in context_before)}\n"
    f"Câu cần dịch: {segment.text_zh}\n"
    f"Ngữ cảnh sau: {' / '.join(s.text_zh for s in context_after)}\n"
)
```
Cập nhật `_repair_bad_ollama_translations` và `_complete_ollama_translations` để truyền context từ `batch` khi gọi repair.

### P1.3 — Merge ASR/OCR theo từng segment thay vì theo cả video

**File: `transcript_source.py`** — viết thêm hàm `merge_segments_by_overlap(asr_segments, ocr_segments)`: với mỗi khoảng thời gian, chọn nguồn có confidence cao hơn cho đoạn đó, ghép lại thành 1 danh sách segment liên tục theo thời gian. Giữ `choose_best_transcript` hiện tại cho 2 trường hợp `requested_source in {"asr","ocr"}`, chỉ áp logic merge mới khi `requested_source == "hybrid"`.

### P1.4 — Tách glossary/override ra file cấu hình theo project

- Tạo `config/glossary/<project_name>.json` chứa `glossary` và `short_overrides`.
- `translate.py` đọc theo biến môi trường `CN2VN_GLOSSARY_FILE` (mặc định dùng glossary built-in hiện tại làm fallback), không hard-code cứng trong source nữa.

---

## P2 — Cải thiện thêm (tác động trung bình)

### P2.1 — Tone từ LLM dịch thay vì keyword prosody

- Sửa `_translation_user_payload`/parse JSON để LLM trả thêm field `"tone"` mỗi item (`neutral|question|energetic|sad|soft`).
- `TranslationSegment` thêm field `tone: str = "neutral"`.
- `tts.py::infer_prosody` ưu tiên dùng `tone` có sẵn nếu được truyền vào, chỉ fallback về suy luận từ khóa khi không có.

### P2.2 — Validation dịch mạnh hơn (back-translation check)

- Thêm hàm tùy chọn (bật qua `CN2VN_BACKTRANSLATION_CHECK=true`) dịch ngược câu tiếng Việt về tiếng Trung bằng cùng model, so sánh độ tương đồng embedding với câu gốc, flag nếu dưới ngưỡng — log để review thủ công, chưa cần auto-block.

---

## P3 — Việc dài hơi (đo lường, không gấp)

### P3.1 — Bộ test đánh giá chất lượng dịch

- Tạo `tests/fixtures/translation_eval_set.json`: 30-50 cặp câu Trung-Việt mẫu đại diện (câu ngắn, dài, thành ngữ, thuật ngữ thể loại) với bản dịch tham chiếu đã duyệt.
- Viết script `scripts/eval_translation.py`: chạy `translate_segments` trên bộ test, so kết quả với bản tham chiếu (LLM-as-judge chấm 1-5 theo: chính xác nghĩa, tự nhiên, đúng thuật ngữ, độ dài hợp lý), in ra điểm trung bình. Dùng làm baseline mỗi khi đổi model/prompt/batch_size để so sánh khách quan.

---

## Checklist nhanh để bắt đầu ngay hôm nay

- [ ] Đổi `WHISPER_MODEL=base` → `small` trong `.env`, test 1 video, so sánh transcript.
- [ ] Sửa `translate_segments` đọc đúng `CN2VN_TRANSLATE_BATCH_SIZE`, đổi giá trị thành 20.
- [ ] Cập nhật system prompt dịch để nhấn mạnh ngữ cảnh liên tục trong batch.
- [ ] Vá `build_audio_canvas` để cắt audio tràn thay vì để chồng tiếng âm thầm.
- [ ] Chạy lại 1 video test đầu-cuối, so sánh cảm nhận trước/sau 4 thay đổi trên.
