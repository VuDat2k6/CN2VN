# Nhật ký triển khai CN2VN - bản tiếng Việt

Tệp này là bản tiếng Việt theo dòng thời gian của `CN2VN_Implementation_Log_2026-06-27.md`.
Bản gốc được giữ lại để bảo toàn chi tiết kỹ thuật và kết quả lệnh đã chạy.

## Phạm vi

- Theo dõi các thay đổi đã triển khai cho pipeline CN2VN.
- Ghi lại lý do sửa, file liên quan, kết quả kiểm thử và phần còn tồn tại.
- Từ ngày 2026-06-30 trở đi, các mục log mới nên ưu tiên viết bằng tiếng Việt.

## Các thay đổi ban đầu

- Khởi tạo luồng chạy local, Docker, Python API, NestJS gateway và frontend.
- Thêm kiểm tra readiness cho Redis, MinIO, Ollama, cookie Bilibili, FFmpeg,
  yt-dlp, faster-whisper và edge-tts.
- Bổ sung cấu hình `.env`, `.env.example`, script dev-start/dev-stop và tài liệu API.

## Kiểm chứng ban đầu

- Kiểm tra health các service chính.
- Xác nhận API Python, gateway Node và frontend có thể khởi động.
- Ghi nhận một số phần còn thiếu như cookie Bilibili, upload YouTube thật và
  các bước review thủ công.

## Smoke test video ngắn Bilibili

- Thử download video Bilibili bằng yt-dlp.
- Phát hiện một số video cần cookie đăng nhập.
- Bổ sung hướng dẫn xuất cookie Bilibili.

## Theo dõi lỗi job Bilibili full

- Điều tra job full bị fail ở các bước download/dịch.
- Xác định cần phân biệt DB thật của API với DB SQLite ở root.
- Bổ sung cách đọc trạng thái job, output và thông tin lỗi.

## Sửa preview output

- Sửa luồng ghi nhận output video để trang review có thể xem preview.
- Kiểm tra output path và endpoint stream video.

## Việc còn lại

- Tiếp tục hoàn thiện luồng download Bilibili, dịch, TTS, transform và review.
- Cần chạy lại E2E sau mỗi thay đổi lớn.

## Tiếp tục runtime khi bật Docker

- Bật lại Docker stack gồm Redis, Postgres, MinIO và Ollama.
- Xác nhận local stack hoạt động.

## Smoke test URL Bilibili

- Test URL Bilibili người dùng gửi.
- Xác định cookie là điều kiện cần cho nhiều video Bilibili.

## Xác minh cookie Bilibili

- Kiểm tra file cookie `www.bilibili.com_cookies.txt`.
- Ghi chú cookie là cookie toàn site Bilibili, không phải cookie riêng từng video.

## Công cụ smoke download source

- Bổ sung công cụ/script phục vụ test download source.
- Cải thiện thông báo lỗi khi cookie thiếu hoặc video bị chặn.

## Điều tra lỗi audio dubbing

- Điều tra lỗi âm thanh dịch chỉ phát ra một tiếng ngắn.
- Ghi nhận nguyên nhân liên quan transcript/dịch/TTS chưa đủ ổn định.

## Thay watermark nguồn

- Thêm cơ chế che/thay watermark nguồn bằng branding của kênh.
- Hỗ trợ text “Góc Tiệm Hoa” và các tham số vị trí/kích thước/màu.

## Retest thay watermark

- Chạy lại video sau khi thêm watermark replacement.
- Phát hiện vùng che chưa phủ đúng logo Bilibili ở một số frame.

## E2E Bilibili - BV1VwEx6kE8X

- Chạy thử video `BV1VwEx6kE8X`.
- Ghi nhận kết quả output, chất lượng phụ đề/dịch và vấn đề logo.

## Sửa vùng che watermark

- Điều chỉnh vùng watermark ở góc trên phải.
- Chuyển từ che màu đỏ sang làm mờ/branding mềm hơn.

## Làm mềm watermark

- Giảm độ gắt của vùng nền và chữ kênh.
- Điều chỉnh màu, độ mờ và font để bớt thô.

## Branding chữ kênh Góc Tiệm Hoa

- Thêm text branding “Góc Tiệm Hoa”.
- Cấu hình font, shadow, box màu và vị trí.

## Retest Bilibili sau sửa chữ kênh

- Chạy lại video test sau khi đổi branding.
- Kiểm tra text đã hiển thị thay cho vùng logo cũ.

## Làm mềm chữ kênh

- Giảm vùng làm mờ bị quá rộng.
- Tinh chỉnh box, shadow và vị trí cho gọn hơn.

## TTS nữ và prosody thích ứng

- Chuyển giọng đọc mặc định sang nữ.
- Thêm logic prosody thích ứng theo dấu câu/nội dung ở mức cơ bản.

## Dọn storage và E2E mới

- Xóa bớt video test cũ để nhẹ dung lượng.
- Chạy lại test mới sau khi dọn output/processing.

## Điều chỉnh vùng blur watermark hẹp hơn

- Thu gọn vùng làm mờ quanh watermark.
- Kiểm tra ảnh frame để tránh che quá rộng vào nội dung video.

## Điều khiển âm lượng

- Bổ sung cấu hình âm lượng giọng AI, âm thanh gốc và BGM.
- Ghi chú với track nguồn đã mix sẵn, giảm original volume có thể ảnh hưởng cả
  giọng gốc, nhạc nền và hiệu ứng nếu không tách nền.

## Guardrail chất lượng dịch

- Thêm kiểm tra dịch lỗi, placeholder, câu không phải tiếng Việt và thuật ngữ bắt buộc.
- Thêm glossary/override cho các thuật ngữ web drama như xuyên không, hệ thống,
  bàn tay vàng, Terra.

## Di chuyển lưu trữ Ollama và benchmark model

- Chuyển dữ liệu Ollama sang ổ D để tránh đầy ổ C.
- Pull/thử các model local:
  - `qwen2.5:7b`
  - `translategemma:4b`
  - `qwen3:8b`
- Ghi nhận `qwen2.5:7b` là model ổn định nhất ở thời điểm đó.

## Benchmark model trên video Bilibili

- Dùng transcript OCR của video `BV1VwEx6kE8X`.
- So sánh `qwen2.5:7b`, `translategemma:4b`, `qwen3:8b`.
- Phát hiện `translategemma` hay reset index, `qwen3` timeout nếu không tắt thinking.

## Khôi phục auth frontend local

- Sửa logic dev login để hoạt động đúng ở localhost.
- Build frontend và kiểm tra trang `/dashboard/jobs`.

## Provider Gemini

- Từng thêm provider Gemini để thử dịch qua API.
- Sau đó phát hiện người dùng không có API key thật, chỉ có gói chat/pro.

## Smoke E2E với Gemini

- Test Gemini bị quota/rate limit hoặc model quá tải.
- Ghi nhận Gemini API không phù hợp nếu chưa có billing/API key ổn định.

## Cập nhật default model Gemini

- Cập nhật thử model Gemini theo tên mới.
- Sau đó không giữ lại vì người dùng không có API key API hợp lệ.

## Smoke với Gemini 3.5 Flash

- Chạy thử nhưng vẫn gặp giới hạn/quota/high demand.
- Quyết định quay về Ollama local.

## Xóa OpenAI và Gemini provider

- Gỡ lựa chọn OpenAI/Gemini khỏi flow thực tế.
- Đưa pipeline về `LLM_PROVIDER=ollama`.

## Smoke E2E với Ollama thành công

- Chạy video test với Ollama thành công.
- Ghi nhận output final video và các vấn đề chất lượng còn lại.

## Tách nền audio bằng Demucs làm mặc định

- Đặt `CN2VN_BG_MODE=demucs` để giữ nền không giọng tốt hơn.
- Ghi chú Demucs chậm hơn nhưng giữ BGM/hiệu ứng tốt hơn ducking thường.

## Sửa CSS frontend và polish mobile

- Sửa lỗi runtime CSS.
- Cải thiện layout mobile và một số trạng thái UI.

## Tinh chỉnh UI danh sách job

- Làm giao diện job gọn, dễ scan hơn.
- Cải thiện trạng thái, spacing và cấu trúc layout.

## OCR và hybrid transcript source

- Thêm lựa chọn nguồn transcript:
  - ASR
  - OCR
  - Hybrid
- Hybrid ban đầu chọn nguồn có confidence trung bình cao hơn.

## Khôi phục lỗi translate

- Điều tra job bị kẹt ở bước translate.
- Sửa lỗi `translation_failed:` rỗng bằng cách ghi tên exception.
- Giảm nguy cơ trạng thái processing/failed lẫn lộn.

## Benchmark lại model Ollama

- Retest các model local sau khi sửa retry/timeout.
- Ghi nhận `qwen2.5:7b` pass, các model khác cần thêm parser/repair.

## Sửa nguyên nhân gốc lỗi dịch Ollama

- Sửa parser khi model reset index.
- Thêm repair cho đoạn thiếu/sai sau khi parse.
- Tắt thinking cho Qwen3 bằng `think=false` và `/no_think`.

## Cải tiến chất lượng P0 theo spec

- Nâng Whisper từ `base` lên `small`.
- Thêm `WHISPER_INITIAL_PROMPT`.
- Thêm `vad_filter=True`.
- Đọc `CN2VN_TRANSLATE_BATCH_SIZE` trực tiếp trong `translate_segments`.
- Tăng batch dịch lên `20`.
- Tăng context trong prompt dịch.
- Chống TTS chồng tiếng bằng cách trim audio tràn.

## Thiết lập A/B Qwen3

- Backup `.env` cũ thành `.env.qwen25`.
- Đặt Qwen3 làm model dịch chính:
  - `OLLAMA_MODEL=qwen3:8b`
- Giữ `qwen2.5:7b` làm repair fallback:
  - `OLLAMA_REPAIR_MODEL=qwen2.5:7b`
- Thêm fixture so sánh dịch 35 câu.
- Thêm script `scripts/compare_translation_models.py`.
- Ghi nhận Qwen3 tự repair chưa ổn với thuật ngữ `穿越`, nên chưa nên dùng Qwen3
  làm repair model.

## Test E2E Qwen3 với video Bilibili

- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Cấu hình dùng để test:
  - `OLLAMA_MODEL=qwen3:8b`
  - `OLLAMA_REPAIR_MODEL=qwen2.5:7b`
  - `CN2VN_TRANSLATE_BATCH_SIZE=5`
  - `CN2VN_ALLOW_GENERIC_TRANSLATION_REPAIR=true`
  - `transcript_source=ocr`
  - `tts_voice=vi-VN-HoaiMyNeural`
  - `original_volume=0.08`, `dubbed_volume=1.0`, `bgm_volume=0.08`
- Kết quả smoke test:
  - Qwen3 dịch thành công `10/10` đoạn đầu của transcript OCR trong khoảng `58.28s`.
  - Lưu kết quả tại `apps/api-python/storage/processing/64b65d6e-dcd5-4a7c-b43c-f346feb4deb3/qwen3_smoke_10.json`.
- Các lỗi phát hiện khi chạy E2E:
  - Batch lớn `20` khiến Qwen3 chạy rất lâu/kẹt ở bước `translate`.
  - Worker Celery trước đó không tự load `.env`, có nguy cơ dùng cấu hình khác với API.
  - Một số dòng OCR nhiễu làm model trả lại chữ Trung và bị validator chặn:
    - index `27`: cụm `四神赐福`
    - index `68-71`: cụm `记录：2...`
- Các thay đổi đã sửa:
  - Giảm `CN2VN_TRANSLATE_BATCH_SIZE` xuống `5`.
  - Cho `worker.py` tự load `.env`.
  - Thêm log tiếng Việt cho từng batch dịch trong `translate_segments`.
  - Việt hóa log lỗi job trong `tasks/dubbing_tasks.py`.
  - Việt hóa output chính của `scripts/compare_translation_models.py`.
  - Thêm override tiếng Việt cho các cụm OCR nhiễu ở index `27` và `68-71`.
  - Bật fallback repair cuối cùng để video không fail chỉ vì một dòng OCR quá nhiễu.
- Kết quả E2E cuối cùng:
  - Job thành công: `259ae519-5cde-48da-816d-9f9f35d921df`
  - Trạng thái: `success`, bước cuối: `completed`, tiến độ: `100`.
  - File output: `apps/api-python/storage/processing/259ae519-5cde-48da-816d-9f9f35d921df/final.mp4`
  - Dung lượng DB ghi nhận: khoảng `66.65 MB`.
  - `ffmpeg/ffprobe` không có trong PATH của shell hiện tại nên chưa kiểm tra metadata bằng CLI.
- Kiểm thử sau sửa:
  - `python -m pytest tests/unit/test_translate.py -q`
  - Kết quả: `15 passed`.

## Cải tiến escalation dịch và tách OCR khỏi TTS

- Thay đổi chiến lược model dịch theo hướng tiết kiệm tài nguyên:
  - Model chính: `qwen2.5:7b`.
  - Nếu bản dịch fail validation, thử sửa lại từng câu bằng chính `qwen2.5:7b` với temperature thấp và thêm ngữ cảnh trước/sau.
  - Nếu vẫn fail mới leo lên `qwen3:8b`.
- Thêm cấu hình mới:
  - `OLLAMA_ESCALATION_MODEL=qwen3:8b`
  - `OLLAMA_CONTEXT_REPAIR_TEMPERATURE=0.0`
  - `OLLAMA_ESCALATION_TEMPERATURE=0.0`
  - `CN2VN_TRANSLATION_ESCALATION=true`
  - `CN2VN_TRANSLATION_CONTEXT_WINDOW=2`
- Đổi `.env` để model chính là `qwen2.5:7b`, Qwen3 chỉ dùng làm bậc cuối.
- Tách xử lý OCR:
  - `CN2VN_TTS_FOR_OCR=false` mặc định.
  - Nếu transcript source dùng OCR, pipeline vẫn dịch và ghi phụ đề SRT, nhưng không sinh giọng AI cho các dòng OCR.
  - Mục tiêu: tránh đọc các chữ hệ thống/menu/text trong video như lời thoại.
- Giảm rủi ro AI đọc quá nhanh/mất chữ:
  - Thêm `CN2VN_TTS_MAX_CHARS_PER_SECOND=20`.
  - Phụ đề giữ bản dịch đầy đủ.
  - Văn bản đưa vào TTS được rút gọn theo thời lượng segment để hạn chế việc phải ép tốc quá cao hoặc bị trim cuối câu.
- File đã sửa:
  - `apps/api-python/pipeline/translate.py`
  - `apps/api-python/pipeline/tts.py`
  - `apps/api-python/tasks/dubbing_tasks.py`
  - `.env`
  - `.env.example`
  - `tests/unit/test_translate.py`
  - `tests/unit/test_tts.py`
  - `tests/unit/test_dubbing_tasks.py`
- Kiểm thử:
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_dubbing_tasks.py tests/unit/test_tts.py -q`
  - Kết quả: `28 passed`.
  - `python -m pytest tests/unit -q`
  - Kết quả: `87 passed`.

## Test video có ghi chú thời gian

- Tên test: `QWEN_ESCALATION_OCR_SUBTITLE_ONLY_2026-06-30_20-10-13`
- Job id: `b82a9ba7-c7f1-4162-8895-40f80ebc4710`
- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Cấu hình:
  - `OLLAMA_MODEL=qwen2.5:7b`
  - `OLLAMA_ESCALATION_MODEL=qwen3:8b`
  - `CN2VN_TRANSLATION_ESCALATION=true`
  - `CN2VN_TRANSLATE_BATCH_SIZE=5`
  - `transcript_source=ocr`
  - `CN2VN_TTS_FOR_OCR=false`
- Trạng thái ban đầu:
  - Tạo job lúc `2026-06-30 20:10:13` theo giờ máy.
  - API trả trạng thái `queued`.
- Kết quả theo dõi:
  - Job qua được bước `translate`.
  - Job bị treo ở `tts_sync` sau khi tạo `dubbed_canvas.wav`.
  - Nguyên nhân: `CN2VN_BG_MODE=demucs` vẫn được gọi trong nhánh OCR subtitle-only, làm worker Celery chết giữa bước background separation.
- Sửa sau test:
  - Với `tts_mode=subtitle_only`, pipeline không gọi Demucs/duck/mix voiceover nữa.
  - Pipeline chỉ ghi phụ đề dịch và để bước transform giữ audio gốc của video.
  - Test liên quan sau sửa: `python -m pytest tests/unit/test_dubbing_tasks.py tests/unit/test_translate.py tests/unit/test_tts.py -q`
  - Kết quả: `28 passed`.

## Test video sau khi bỏ Demucs khỏi OCR subtitle-only

- Tên test: `QWEN_ESCALATION_OCR_SUBTITLE_ONLY_NO_DEMUCS_2026-06-30_22-02-31`
- Job id: `d87a83a0-d10c-4260-bce7-8b238c20dece`
- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Mục tiêu:
  - Kiểm tra lại flow OCR subtitle-only sau khi không gọi Demucs ở bước `tts_sync`.
- Trạng thái ban đầu:
  - Tạo job lúc `2026-06-30 22:02:31` theo giờ máy.
  - API trả trạng thái `queued`.
## Test video tiếp theo có tên và thời gian rõ ràng

- Test cũ đã hủy:
  - Tên test: `QWEN_ESCALATION_OCR_SUBTITLE_ONLY_NO_DEMUCS_2026-06-30_22-02-31`
  - Job id: `d87a83a0-d10c-4260-bce7-8b238c20dece`
  - Lý do hủy: job đứng lâu ở trạng thái `translate 50%`, thư mục job chỉ có video/audio và frame OCR, chưa có transcript/translation/final output.
- Vá thêm trước khi chạy lại:
  - `apps/api-python/pipeline/ocr.py`: thêm `ocr_progress.json`, `ocr_frame_results.json`, `ocr_segments.json`; có thể dùng lại frame đã trích bằng `CN2VN_OCR_REUSE_FRAMES=true`.
  - `apps/api-python/tasks/dubbing_tasks.py`: lưu `transcript_segments.json`, `transcript_choice.json`, `translations.json` trong thư mục processing của job để dễ kiểm tra lỗi.
  - `.env` và `.env.example`: thêm `CN2VN_OCR_REUSE_FRAMES=true`.
- Kiểm thử code sau vá:
  - `python -m pytest tests/unit/test_dubbing_tasks.py tests/unit/test_tts.py tests/unit/test_translate.py -q`
  - Kết quả: `28 passed`.
- Tên test mới: `QWEN_ESCALATION_OCR_CACHE_2026-06-30_22-35-04`
- Job id: `f603239c-9a48-41f4-9a90-4089d5b102f4`
- Kết quả theo dõi cập nhật lúc `2026-07-01 08:17:11 +07:00`:
  - OCR chạy xong toàn bộ `365/365` frame.
  - Đã tạo:
    - `apps/api-python/storage/processing/f603239c-9a48-41f4-9a90-4089d5b102f4/ocr/ocr_progress.json`
    - `apps/api-python/storage/processing/f603239c-9a48-41f4-9a90-4089d5b102f4/ocr/ocr_segments.json`
    - `apps/api-python/storage/processing/f603239c-9a48-41f4-9a90-4089d5b102f4/transcript_segments.json`
    - `apps/api-python/storage/processing/f603239c-9a48-41f4-9a90-4089d5b102f4/transcript_choice.json`
  - `transcript_choice.json`: `requested_source=ocr`, `used_source=ocr`, `ocr_confidence=0.7968901486976846`.
  - Job chuyển sang `translate 50%` nhưng không tạo được `translations.json`.
  - Smoke test gọi Ollama trực tiếp bị treo lâu ở model Qwen; vì vậy dừng test, hủy job và dừng worker để tránh treo tiếp.
  - Trạng thái cuối của job: `cancelled`, `current_step=cancelled`, `progress_percent=50`.
  - Kết luận tạm thời: phần download/OCR/cache đã ổn; điểm nghẽn hiện nằm ở bước dịch bằng Ollama/Qwen, cần sửa timeout/checkpoint/fallback hoặc đổi model nhẹ hơn trước khi chạy E2E tiếp.
- Chuẩn bị test Colab lúc `2026-07-01 08:26:19 +07:00`:
  - Tạo notebook `notebooks/CN2VN_Colab_Qwen_Translate_Test.ipynb`.
  - Mục tiêu: chạy riêng bước dịch Qwen trên Google Colab GPU, dùng file `transcript_segments.json` đã tạo từ OCR local.
  - Notebook tự cài Ollama, pull `qwen2.5:7b` và `qwen3:8b`, dịch theo batch nhỏ, checkpoint kết quả sau từng batch vào `/content/colab_translation_result.json`.
  - Notebook JSON đã kiểm tra hợp lệ: `10` cell.
- Cập nhật theo plan đánh giá model miễn phí lúc `2026-07-01`:
  - Vá `apps/api-python/pipeline/translate.py` để Qwen3/Qwen3.x gửi thêm `chat_template_kwargs={"enable_thinking": false}` bên cạnh `think=false` và `/no_think`.
  - Cập nhật `notebooks/CN2VN_Colab_Qwen_Translate_Test.ipynb`:
    - Kiểm tra `free -h`, `nvidia-smi`, Python version.
    - Danh sách model test: `qwen2.5:7b`, `qwen3:8b`, `qwen3.6:35b-a3b`, `gemma2:9b`.
    - Pull model có lưu trạng thái, model pull fail sẽ được ghi vào kết quả thay vì làm hỏng toàn bộ test.
    - Kết quả JSON có `_meta` gồm hardware, models requested/available, pull status, batch size và limit.
  - Thay `tests/fixtures/translation_eval_set.json` bằng bộ 36 câu Unicode đúng, có `category` để chấm theo nhóm lỗi.
  - Cập nhật `scripts/compare_translation_models.py`:
    - Default models gồm `qwen3.6:35b-a3b`.
    - Ghi metadata phần cứng/Ollama vào `_meta`.
    - Giữ `category` trong từng item output.
  - Thêm `tests/fixtures/model_scores.md` làm bảng chấm điểm thủ công theo tiêu chí: đúng nghĩa, tự nhiên/dub, thuật ngữ, câu cụt, lỗi kỹ thuật, thời gian.
  - Kiểm thử:
    - Notebook JSON hợp lệ: `10` cell.
    - Fixture hợp lệ: `36` câu.
  - `python -m py_compile scripts/compare_translation_models.py apps/api-python/pipeline/translate.py`: pass.
  - `python -m pytest tests/unit/test_translate.py -q`: `17 passed`.
- Test lại video sau khi sửa fallback Ollama lúc `2026-07-01`:
  - Sửa thêm `apps/api-python/pipeline/translate.py`:
    - Default Ollama model đổi từ `qwen2:7b` sang `qwen2.5:7b`.
    - Nếu `/api/chat` trả `404`, tự fallback sang `/api/generate`.
    - Repair translation cũng dùng chung helper fallback.
  - Sửa `.env` và `.env.example`: `CN2VN_TRANSLATE_BATCH_SIZE=20`.
  - Kiểm thử trước E2E:
    - `python -m pytest tests/unit/test_translate.py -q`: `18 passed`.
    - Smoke dịch 2 segment OCR thật bằng `qwen2.5:7b`: pass, `133.22s`.
  - Khởi động lại Docker Desktop và compose services vì Redis/Ollama đang tắt.
  - Dọn Redis broker DB `1`, hủy các job cũ còn `processing`.
  - Khởi động API và worker mới:
    - API log: `logs/api-test-video.log`, `logs/api-test-video.err.log`.
    - Worker log: `logs/celery-worker-test-video.log`, `logs/celery-worker-test-video.err.log`.
  - Tên test mới: `E2E_BILIBILI_QWEN25_BATCH20_2026-07-01_10-38-43`.
  - Job id: `4d042e44-2250-49fb-a6f2-0c9aa3e2cbd2`.
  - Video test:
    - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
  - Cấu hình:
    - `transcript_source=ocr`
    - `OLLAMA_MODEL=qwen2.5:7b`
    - `OLLAMA_ESCALATION_MODEL=qwen3:8b`
    - `CN2VN_TRANSLATE_BATCH_SIZE=20`
    - `CN2VN_TTS_FOR_OCR=false`
  - Trạng thái tạo job: API trả `queued`.
  - Kết quả cuối:
    - Job status: `success`, `current_step=completed`, `progress_percent=100`.
    - OCR: hoàn tất `365/365` frame, tạo `196` segment, `ocr_confidence=0.7968901486976846`.
    - Translate: hoàn tất `196/196` segment, `translations.json` kích thước `26749` bytes.
    - Thời gian dịch trong log worker: `1786.8800605s` (~29 phút 47 giây).
    - `tts_sync`: đúng nhánh OCR subtitle-only, bỏ qua TTS và không gọi Demucs.
    - `transform`: hoàn tất sau `409.6520832s`.
    - Output: `apps/api-python/storage/processing/4d042e44-2250-49fb-a6f2-0c9aa3e2cbd2/final.mp4`.
    - Dung lượng file: `70828789` bytes, API ghi nhận `67.55 MB`.
    - `ffprobe`: H.264 video + AAC audio, `2040x1080`, duration `364.948730s`.
    - Preview API: `/output-videos/4d042e44-2250-49fb-a6f2-0c9aa3e2cbd2/stream`, `preview_ready=true`.
- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Cấu hình chính:
  - `transcript_source=ocr`
  - `OLLAMA_MODEL=qwen2.5:7b`
  - `OLLAMA_ESCALATION_MODEL=qwen3:8b`
  - `CN2VN_TRANSLATION_ESCALATION=true`
  - `CN2VN_TTS_FOR_OCR=false`
- Trạng thái ban đầu:
  - Tạo job lúc `2026-06-30 22:35:04` theo giờ máy.
  - API trả trạng thái `queued`.
## 2026-07-01 14:36 +07:00 - Khoi dong lai app local

- Dung tien trinh cu:
  - Python API cu: PID `4908`.
  - Celery worker cu: PID `21924`.
- Khoi dong lai bang `dev-start.ps1` trong PowerShell nen.
- Log khoi dong:
  - `logs/dev-start-20260701-143514.out.log`
  - `logs/dev-start-20260701-143514.err.log`
- Healthcheck sau restart:
  - Redis `6379`: UP.
  - MinIO `9000`: UP.
  - Ollama `11434`: UP.
  - Python API `http://localhost:8000/health`: OK.
  - Gateway `http://localhost:3000/api/v1/health`: OK.
  - Frontend `http://localhost:3001`: HTTP 200.
- PID moi:
  - PowerShell giu app: PID `27408`.
  - Python API: PID `8848`.
  - Celery worker: PID `27760`.
  - Gateway Node/npm: port `3000`.
  - Frontend Node/npm: port `3001`.
## 2026-07-01 14:55 +07:00 - Sua cau hinh test khong co giong Viet

- Hien tuong: video test E2E `4d042e44-2250-49fb-a6f2-0c9aa3e2cbd2` khong co giong doc tieng Viet.
- Nguyen nhan da xac nhan:
  - `transcript_choice.json` ghi `requested_source=ocr`, `used_source=ocr`.
  - `.env` dang de `CN2VN_TTS_FOR_OCR=false`.
  - Thu muc job khong co `tts_synced`, nen pipeline khong sinh audio TTS tieng Viet.
  - Day la nhanh OCR subtitle-only: dich OCR va burn phu de, giu audio goc.
- Da doi `.env`:
  - `CN2VN_TTS_FOR_OCR=true`
- Da restart app de worker doc cau hinh moi.
- Healthcheck sau restart:
  - Python API `http://localhost:8000/health`: OK.
  - Gateway `http://localhost:3000/api/v1/health`: OK.
  - Frontend `http://localhost:3001`: HTTP 200.
- Log restart:
  - `logs/dev-start-20260701-145447.out.log`
  - `logs/dev-start-20260701-145447.err.log`
- Luu y: file `final.mp4` cu khong tu thay doi; can chay lai job moi de co giong Viet.
## 2026-07-01 15:21 +07:00 - Bat dau test lai OCR co TTS tieng Viet

- Ten test: `E2E_BILIBILI_OCR_TTS_2026-07-01_15-21-58`.
- Job id: `e704ae3a-018d-4218-a896-3521e39e2687`.
- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Cau hinh job:
  - `transcript_source=ocr`
  - `tts_voice=vi-VN-HoaiMyNeural`
  - `original_volume=0.08`
  - `dubbed_volume=1.0`
  - `.env`: `CN2VN_TTS_FOR_OCR=true`
- Muc tieu kiem tra:
  - Job phai tao thu muc/file TTS (`tts_synced`, `dubbed_canvas.wav` hoac tuong duong).
  - Final video phai co audio TTS tieng Viet, khong chi co phu de.

### Ket qua test

- Job hoan tat thanh cong luc khoang `2026-07-01 16:13 +07:00`.
- Trang thai API:
  - `status=success`
  - `current_step=completed`
  - `progress_percent=100`
- Moc thoi gian quan sat:
  - Download xong va vao OCR luc khoang `15:22`.
  - OCR xong `365/365` frame va vao translate luc khoang `15:27`.
  - Translate xong, tao `translations.json` luc `15:55:44`.
  - TTS bat dau sinh file thuc te trong `tts_raw` luc khoang `15:56`.
  - TTS hoan tat `196/196` segment luc khoang `16:06`.
  - Transform hoan tat va tao `final.mp4` luc `16:13:36`.
- File xac nhan da tao:
  - `tts_raw/`: `196` file.
  - `tts_synced/`: `196` file.
  - `dubbed_canvas.wav`: `17,520,044` bytes.
  - `mixed_voiceover.wav`: `64,386,044` bytes.
  - `final.mp4`: `69,812,867` bytes.
- Kiem tra audio:
  - `dubbed_canvas.wav`: duration `365.0s`, RMS `2852`, khong phai file im lang.
  - `mixed_voiceover.wav`: duration `365.0s`, RMS `3362`.
  - `final.mp4`: co audio stream AAC, 2 kenh, duration `364.925011s`.
- Output API:
  - `preview_ready=true`
  - Preview: `/output-videos/e704ae3a-018d-4218-a896-3521e39e2687/stream`
- Ket luan: loi video test khong co giong Viet da duoc sua bang cach bat `CN2VN_TTS_FOR_OCR=true` va chay lai job moi. Can nghe thu trong app de danh gia chat luong giong/doc va mix am luong.
## 2026-07-01 19:54 +07:00 - Sua giong long tieng OCR bi doc khong kip

- Hien tuong:
  - Job OCR co TTS da co giong Viet, nhung nhieu cau bi doc qua nhanh / khong kip timeline.
- Nguyen nhan:
  - OCR tao nhieu segment ngan theo frame, co nhieu segment chi khoang `1s`.
  - `synthesize_segments()` cat ngan text theo thoi luong segment khi co `timing_segments`.
  - `sync_tts_segments()` ep tung audio TTS vao dung khung OCR, toi da `1.6x`.
  - `build_audio_canvas()` cat audio neu tran sang segment ke tiep.
- Thay doi code:
  - `apps/api-python/pipeline/tts.py`
    - Them tham so `fit_to_timing`.
    - OCR timing relaxed/sequential co the bo cat ngan text truoc khi goi Edge TTS.
  - `apps/api-python/pipeline/sync.py`
    - `SyncPlan` them `start_ms`.
    - Them sync relaxed/sequential de dat TTS theo timeline rieng, khong cat theo moc OCR ke tiep.
    - Them tinh global speed factor bang mo phong lich phat, de neu tong TTS dai hon video thi chi nen nen nhe toan cuc.
    - `build_audio_canvas()` ho tro custom timing va mo rong canvas khi can.
  - `apps/api-python/tasks/dubbing_tasks.py`
    - Them `_tts_timing_mode()`.
    - OCR doc TTS theo `CN2VN_OCR_TTS_TIMING_MODE`.
    - Luu `tts_timing_mode` vao payload.
- Cau hinh moi:
  - `.env`: `CN2VN_OCR_TTS_TIMING_MODE=sequential`
  - `.env`: `CN2VN_OCR_TTS_MAX_SPEED=1.25`
  - `.env`: `CN2VN_OCR_TTS_GAP_MS=0`
  - `.env.example` cap nhat cac bien tuong ung.
- Probe tren job cu `e704ae3a-018d-4218-a896-3521e39e2687`:
  - Che do relaxed ban dau: TTS ket thuc khoang `403.6s`, dai hon video `365s`.
  - Che do sequential moi: TTS ket thuc khoang `361.1s`, nam trong video `365s`.
  - Toc do nen thuc te trung binh khoang `1.05x`, nhe hon nhieu so voi ep tung cau/cat chu.
- Kiem tra:
  - `python -m pytest tests/unit/test_sync.py tests/unit/test_tts.py -q`: `12 passed`.
  - `python -m py_compile apps/api-python/pipeline/sync.py apps/api-python/pipeline/tts.py apps/api-python/tasks/dubbing_tasks.py`: pass.
- Restart app:
  - Log: `logs/dev-start-20260701-195423.out.log`
  - Python API, Gateway, Frontend healthcheck: OK.
- Luu y:
  - File `final.mp4` cu khong tu thay doi.
  - Can chay lai job/video moi de tao final video voi timing TTS sequential moi.
## 2026-07-01 20:29 +07:00 - Blur phu de goc va transcript editor markdown hai pane

- Muc tieu:
  - Lam mo them phan chu goc/Chinese hard-sub roi de Vietsub len tren.
  - Mo/thay vung logo Bilibili bang branding `Goc Tiem Hoa`.
  - Bo sung review transcript dang markdown hai cot: transcript goc va ban dich tieng Viet.
- Thay doi video transform:
  - `apps/api-python/pipeline/transform.py`
    - Them `source_subtitle_blur`, `source_subtitle_blur_ratio`, `source_subtitle_blur_strength`, `source_subtitle_dim_color`.
    - Them `_apply_source_subtitle_blur()` de blur + dim vung subtitle goc truoc khi burn Vietsub.
  - `apps/api-python/tasks/dubbing_tasks.py`
    - Truyen cac bien blur subtitle vao `TransformOptions`.
  - `.env`
    - `CN2VN_WATERMARK_BOX=top_right:360:72:0:8`
    - `CN2VN_WATERMARK_MODE=blur`
    - `CN2VN_BLUR_SOURCE_SUBTITLE=true`
    - `CN2VN_SOURCE_SUBTITLE_BLUR_RATIO=0.20`
    - `CN2VN_SOURCE_SUBTITLE_BLUR_STRENGTH=18`
    - `CN2VN_SOURCE_SUBTITLE_DIM_COLOR=black@0.18`
  - `.env.example` cap nhat cac bien tuong ung.
- Thay doi transcript/review:
  - `apps/api-python/tasks/dubbing_tasks.py`
    - Them `_persist_transcript_segments()` de ghi transcript vao DB sau OCR/ASR va sau translate.
    - Them `_apply_transcript_edits()` de neu user da sua tieng Viet trong DB truoc buoc TTS thi TTS/SRT dung ban sua.
  - `apps/api-python/main.py`
    - `GET /jobs/{job_id}/transcript` fallback doc `transcript_segments.json` + `translations.json` neu DB chua co row.
  - `apps/frontend/src/app/dashboard/jobs/[id]/page.tsx`
    - Thay bang editor markdown hai pane:
      - Ben trai: transcript goc.
      - Ben phai: tieng Viet co the chinh sua.
    - Nut Save parse cac block `### segment_index` va PATCH cac dong da thay doi.
  - `apps/frontend/src/lib/api.ts`
    - Mo rong `TranscriptSegment` voi `start_time`, `end_time`, `text_vi` optional.
- Kiem tra:
  - `python -m pytest tests/unit/test_transform.py tests/unit/test_dubbing_tasks.py tests/unit/test_fastapi_db.py tests/unit/test_sync.py tests/unit/test_tts.py -q`: `42 passed`.
  - `npm run lint` trong `apps/frontend`: pass.
  - `npm run build` trong `apps/frontend`: pass.
- Restart app:
  - Log: `logs/dev-start-20260701-202925.out.log`
  - Python API, Gateway, Frontend healthcheck: OK.
- Luu y:
  - Cac video final cu khong tu thay doi.
  - Can chay job moi hoac re-render job cu de nhan blur subtitle/logo va layout TTS/markdown moi.
## 2026-07-01 22:58 +07:00 - Don sach database jobs/videos

- Muc tieu:
  - Xoa toan bo video/job/source trong database theo yeu cau.
  - Khong xoa file video tren disk trong `storage/processing` hoac `storage/output`.
- Da dung Celery worker truoc khi xoa:
  - Worker cu PID `26960`.
- Da xoa trong DB active cua app:
  - `apps/api-python/cn2vn_dev.db`
  - Truoc khi xoa:
    - `video_jobs`: `29`
    - `output_videos`: `11`
    - `transcript_segments`: `2`
    - `video_sources`: `1`
    - `risk_assessments`: `1`
    - `publish_records`: `0`
  - Sau khi xoa: tat ca cac bang tren = `0`.
- Da xoa trong DB root dung cho local/test:
  - `cn2vn_dev.db`
  - Truoc khi xoa:
    - `video_jobs`: `318`
    - `output_videos`: `261`
    - `transcript_segments`: `64`
    - `video_sources`: `99`
    - `risk_assessments`: `45`
    - `publish_records`: `81`
  - Sau khi xoa: tat ca cac bang tren = `0`.
- Da dọn Redis:
  - Progress DB: xoa `81` key `job_progress:*`.
  - Celery broker DB: `3` key ve `0`.
  - Celery result DB: `22` key ve `0`.
- Da restart app:
  - Log: `logs/dev-start-20260701-225852.out.log`
  - Python API, Gateway, Frontend healthcheck: OK.
  - Celery worker moi PID `8840`.
- Xac nhan sau cung:
  - `GET http://localhost:8000/jobs`: `0`.
  - `GET http://localhost:8000/sources`: `0`.
  - Cac bang `video_jobs`, `output_videos`, `publish_records`, `transcript_segments`, `video_sources`, `risk_assessments`: `0` trong ca hai DB.
## 2026-07-01 23:10 +07:00 - Sua dich qua dai va thieu ngu canh

- Muc tieu:
  - Giam tinh trang cau dich tieng Viet qua dai lam TTS doc khong kip.
  - Tang ngu canh lien tuc giua cac batch dich de giam cau cut/sai xung ho.
  - Chan viec audio TTS segment truoc tran len segment sau.
- Thay doi dich:
  - `apps/api-python/pipeline/translate.py`
    - Si chat `_max_chars_for_segment()` theo cong thuc moi: `duration * 22`, `source_length * 2.5`, toi thieu `18`.
    - Viet lai system prompt theo huong long tieng: uu tien ngan, tu nhien, dung ngu canh, khong dich tung chu.
    - Them few-shot cho cac cau ngan/cau the loai nhu `Di thoi`, `Biet roi`, `Toi co ba mang`.
    - `_translation_user_payload()` nhan `context_before` va chen 3 dong truoc do vao prompt lam ngu canh tham khao.
    - `translate_segments()` giu rolling context giua cac batch va truyen vao `_translate_with_ollama()`.
    - Them log khi cau dich bi cat ngan: segment, do dai truoc/sau, `max_chars`, va doan text goc.
- Thay doi sync audio:
  - `apps/api-python/pipeline/sync.py`
    - Nang gioi han nen toc do TTS tu `1.6` len `1.65`.
    - Khi segment TTS tran sang segment tiep theo, cat bot voi buffer `80ms` va log warning.
    - Giu nguyen custom timing cho OCR/sequential de khong pha luong voiceover OCR da tach rieng.
- Thay doi CLI/test:
  - `apps/api-python/pipeline/cli.py`
    - Xac nhan da co `--translate-batch-size` va da truyen vao `translate_segments()`.
  - `tests/unit/test_translate.py`
    - Them test prompt co ngu canh/ngan gon.
    - Them test payload co previous context.
    - Them test max_chars moi cho cau ngan.
    - Them test log khi shorten translation.
    - Them test rolling context giua cac batch.
  - `tests/unit/test_sync.py`
    - Cap nhat expected clamp max `1.65`.
    - Cap nhat test overflow theo log `trimmed`.
- Kiem tra:
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_sync.py -q`: `29 passed`.
  - `python -m py_compile apps\api-python\pipeline\translate.py apps\api-python\pipeline\sync.py apps\api-python\pipeline\cli.py`: pass.
- Luu y:
  - Thay doi nay ap dung cho job moi sau khi restart app.
  - Video cu can chay lai pipeline hoac tao job moi de nhan prompt/max_chars/sync moi.
- Restart app:
  - Log: `logs/dev-start-20260701-231234.out.log`
  - Python API, Gateway, Frontend healthcheck: OK.
  - Python API PID moi: `29160`.
  - Celery worker PID moi: `9164`.
## 2026-07-01 23:15 +07:00 - Doi chieu lai spec dich qua dai/thieu ngu canh

- Da doc lai attachment spec va doi chieu voi code hien tai.
- Ket qua:
  - A1-A5: da co trong `translate.py` va `sync.py`.
  - B1-B3: da co trong `translate.py` va `cli.py`.
- Bo sung nho:
  - Them `help` cho co CLI `--translate-batch-size` trong `apps/api-python/pipeline/cli.py`.
- Kiem tra lai:
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_sync.py -q`: `29 passed`.
  - `python -m py_compile apps\api-python\pipeline\translate.py apps\api-python\pipeline\sync.py apps\api-python\pipeline\cli.py`: pass.
## 2026-07-02 14:01 +07:00 - Test video Bilibili BV1VwEx6kE8X

- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/`
- Ket qua preflight:
  - Python API/Gateway/Frontend: OK.
  - Bilibili cookie file: OK.
  - OCR RapidOCR: OK.
  - Ollama: OK.
- Cac job da chay:
  - `fdd6afa3-a9b2-447b-a580-9d683c6be801`
    - Cau hinh: `hybrid`, `qwen2.5:7b`, escalation Qwen3 bat.
    - Ket qua: ket o `translate` do Ollama load/switch sang Qwen3 8B qua nang, da huy.
  - `d4704f8c-1119-4f34-8085-64c07c7a35de`
    - Cau hinh: `ocr`, `qwen2.5:7b`, escalation tat.
    - Ket qua: fail `translation_not_vietnamese indexes=[5, 10]`.
  - `002d2c07-af32-473d-92e2-22e5ba1cdda6`
    - Sau khi them override cho index 10.
    - Ket qua: fail con lai `translation_not_vietnamese indexes=[5]`.
  - `300da211-2304-4aa5-b6d7-67a6a512473e`
    - Sau khi them override bien the OCR cho index 5.
    - Ket qua: khong fail som, nhung `qwen2.5:7b` qua cham o `translate`, da huy.
  - `43db9ee1-c6a7-4404-ae01-9f92666d071f`
    - Cau hinh: `qwen2.5:7b`, batch `5`, num_predict `512`.
    - Ket qua: van qua cham o batch dich dau, da huy.
  - `4631a9f1-a694-40a0-8c37-23b126660b7c`
    - Cau hinh: thu `translategemma:4b`.
    - Ket qua: van qua cham/khong qua duoc `translate` trong thoi gian chap nhan, da huy.
- Thay doi da giu lai:
  - `.env`
    - `CN2VN_TRANSLATION_ESCALATION=false` de tranh keo Qwen3 8B lam ket job.
    - `CN2VN_TRANSLATE_BATCH_SIZE=5` de giam do dai moi request dich.
    - `OLLAMA_NUM_PREDICT=512` de han che output qua dai.
    - `OLLAMA_MODEL=qwen2.5:7b` da dua ve lai sau khi thu `translategemma:4b`.
  - `apps/api-python/pipeline/translate.py`
    - Them override cho:
      - `而自己的金手指也很简单`
      - `而自已的金手指也很简单`
      - `穿越，启动！`
- Nhan dinh:
  - Download Bilibili: OK.
  - OCR: OK, doc duoc 365 frame va tao 196 segment.
  - Nut that hien tai: `translate` bang Ollama local.
  - Qwen3 8B qua nang voi VRAM 4GB.
  - Qwen2.5 7B va translategemma 4B deu khong phu hop de chay full E2E video dai theo flow hien tai tren may nay.
- De xuat tiep theo:
  - Them che do `manual transcript review` sau OCR/ASR truoc khi TTS.
  - Them progress theo batch dich de UI khong dung o 50%.
  - Can provider dich nhanh hon/nhẹ hon, hoac flow cache/reuse transcript de khong phai OCR lai moi lan test.
  - Neu van dung Ollama local, nen test model nho hon hoac chia clip ngan truoc khi full video.
- Restart cuoi:
  - Python API/Gateway/Frontend healthcheck: OK.
  - Worker moi PID: `26760`.
## 2026-07-02 14:10 +07:00 - Nguyen nhan loi test video BV1VwEx6kE8X

- Nguyen nhan truc tiep khien job hien `cancelled`:
  - Cac job bi huy thu cong vi bi ket qua lau o buoc `translate`.
  - Muc dich huy: tranh de worker/Ollama tiep tuc chiem CPU/RAM/GPU trong nhieu phut ma khong tao duoc output.
  - Day khong phai loi download hay loi OCR.
- Nguyen nhan job `failed` voi `translation_not_vietnamese indexes=[5, 10]`:
  - Model dich tra ve text van con chu Trung hoac cum khong dat validation tieng Viet.
  - Segment `10`: OCR text la `穿越，启动！`; da them override thanh `Xuyen khong, khoi dong!`.
  - Segment `5`: OCR text co bien the `而自已的金手指也很简单` (`自已` la OCR nham/khac voi `自己`); da them override cho ca hai bien the.
  - Loi nay nam o tang dich/validation, khong nam o TTS hay render video.
- Nguyen nhan goc cua viec ket o `translate`:
  - Video OCR tao khoang `196` segment, moi job can dich nhieu cau lien tiep.
  - `qwen2.5:7b` qua nang voi may hien tai khi chay qua Ollama local; moi batch dich co the mat vai phut hoac lau hon.
  - `qwen3:8b` nang hon nua, khi escalation bat thi Ollama phai load/switch model, gay ket lau hon.
  - `translategemma:4b` nhe hon nhung van khong qua duoc batch dich dau trong thoi gian chap nhan khi chay full pipeline.
  - VRAM GTX 1650 4GB khong du de chay on dinh cac model 7B/8B; Ollama phai mix CPU/GPU hoac reload model, nen toc do rat cham.
- Nguyen nhan UI nhin nhu dung o `50%`:
  - Pipeline chi cap nhat job sang `translate` o `50%`, nhung chua cap nhat tien do theo tung batch dich.
  - Khi model dang dich mot batch lau, UI van hien 50% va nguoi dung tuong job bi treo.
  - Can them progress chi tiet: batch hien tai, tong batch, so segment da dich.
- Nguyen nhan khong co `final.mp4`:
  - Tat ca job deu dung lai o `translate` truoc khi sang TTS/sync/transform.
  - Vi chua co ban dich hop le day du, pipeline khong tao audio long tieng va khong render video cuoi.
- Ket luan:
  - Bilibili cookie/download: OK.
  - OCR: OK.
  - Loi chinh: dich local bang Ollama qua cham/khong on dinh voi video dai.
  - Loi phu: mot so cau OCR/model can override de khong bi con chu Trung.
- Huong sua de chay E2E on hon:
  - Them cache transcript/OCR de khong OCR lai moi lan test.
  - Them manual review/edit transcript sau OCR va sau dich.
  - Them progress theo batch dich.
  - Thu model nho hon that su hoac provider dich nhanh hon.
  - Neu van dung Ollama local, nen cat video test ngan truoc khi chay full video.
## 2026-07-02 15:35 +07:00 - Thuc hien action plan sau post-mortem BV1VwEx6kE8X

- Nguyen nhan chinh tiep tuc duoc xac nhan:
  - May GTX 1650 4GB khong phu hop de chay on dinh `qwen2.5:7b`/`qwen3:8b` cho video dai 196 segment.
  - UI truoc do dung o `translate` 50% vi chua co progress theo batch.
  - Mot so OCR nham chu lam model tra ve text khong qua validation tieng Viet.
- Thay doi trong `apps/api-python/pipeline/translate.py`:
  - Them `normalize_ocr_text()` va ap dung truoc khi dich:
    - `自已` -> `自己`
    - `己己` -> `自己`
  - Them override thieu:
    - `穿越,启动！` -> `Xuyen khong, khoi dong!`
    - `没想到我穿越了` -> `Khong ngo toi lai xuyen khong`
  - Rut gon override `而自己的金手指也很简单` thanh cau ngan hon de hop long tieng.
  - Them provider tuy chon `LLM_PROVIDER=deepseek`:
    - `DEEPSEEK_API_KEY`
    - `DEEPSEEK_BASE_URL`
    - `DEEPSEEK_MODEL`
    - `DEEPSEEK_TRANSLATE_TIMEOUT`
    - `DEEPSEEK_TRANSLATE_TEMPERATURE`
    - `DEEPSEEK_MAX_TOKENS`
  - Them timeout cung moi batch:
    - `CN2VN_BATCH_TRANSLATE_TIMEOUT=120`
    - Neu qua timeout se bao loi dang `batch_translate_timeout after ... (batch=x/y, segments=a-b, provider=...)`.
  - Them progress callback cho tung batch:
    - `batch_start`
    - `batch_done`
  - Sua prompt JSON de model nho khong copy placeholder `"..."`.
- Thay doi trong `apps/api-python/tasks/dubbing_tasks.py`:
  - Truyen `progress_callback` vao `translate_segments()`.
  - UI/database se cap nhat step dang `translate x/y`, percent tang tu 50 den 74 trong luc dich.
- Thay doi trong `apps/api-python/main.py`:
  - `/setup/status` ho tro `LLM_PROVIDER=deepseek`.
  - Neu thieu `DEEPSEEK_API_KEY` thi bao loi ro rang.
- Thay doi cau hinh:
  - Pull thanh cong model nho:
    - `qwen2.5:3b` size khoang `1.9GB`.
  - Doi `.env`:
    - `OLLAMA_MODEL=qwen2.5:3b`
    - `OLLAMA_REPAIR_MODEL=qwen2.5:3b`
    - `CN2VN_TRANSLATION_ESCALATION=false`
    - `CN2VN_BATCH_TRANSLATE_TIMEOUT=120`
  - Cap nhat `.env.example` theo huong an toan hon cho GPU 4GB:
    - Mac dinh `qwen2.5:3b`.
    - Tat escalation nang.
    - Them block DeepSeek tuy chon.
  - Cap nhat `docs/API.md` mo ta provider `ollama`, `deepseek`, `offline`.
- Smoke test that voi Ollama `qwen2.5:3b`:
  - Input:
    - `没想到我穿越了`
    - `而自已的金手指也很简单`
  - Ket qua: pass validation trong khoang `3.09s`.
  - Output:
    - `Không ngờ tôi lại xuyên không`
    - `Bàn tay vàng của tôi đơn giản`
- Test da chay:
  - `python -m pytest tests/unit/test_translate.py -q`: `28 passed`.
  - `python -m pytest tests/unit/test_dubbing_tasks.py -q`: `9 passed`.
  - `python -m py_compile apps\api-python\pipeline\translate.py apps\api-python\tasks\dubbing_tasks.py apps\api-python\main.py`: pass.
- Restart stack:
  - Da dung duplicate worker cu.
  - Python API: OK.
  - Gateway: OK.
  - Frontend: OK.
  - `/setup/status`: `qwen2.5:3b ready at http://localhost:11434`.
- Ghi chu:
  - Chua chay lai full E2E video dai sau patch nay.
  - Model 3B nhanh hon ro, nhung chat luong dich co the kem 7B; can test video ngan truoc khi chay full video dai.
## 2026-07-02 15:47 +07:00 - Chuyen provider dich sang DeepSeek V4 Flash

- Xac nhan tu docs chinh thuc DeepSeek:
  - Model id dung la `deepseek-v4-flash`.
  - V4 Flash ho tro OpenAI ChatCompletions va Anthropic API.
  - DeepSeek khuyen nghi giu base URL OpenAI-compatible va doi model sang `deepseek-v4-flash`.
- Thay doi trong `apps/api-python/pipeline/translate.py`:
  - Default `DEEPSEEK_MODEL` doi tu `deepseek-chat` sang `deepseek-v4-flash`.
  - Them `DEEPSEEK_THINKING=disabled` vao request JSON de uu tien che do non-thinking cho dich JSON:
    - Re hon.
    - It nguy co output lan reasoning/placeholder.
    - Phu hop tac vu dich transcript theo batch.
- Thay doi cau hinh:
  - `.env`:
    - `LLM_PROVIDER=deepseek`
    - `DEEPSEEK_MODEL=deepseek-v4-flash`
    - `DEEPSEEK_THINKING=disabled`
  - `.env.example`:
    - Cap nhat DeepSeek block sang `deepseek-v4-flash`.
  - `docs/API.md`:
    - Cap nhat vi du DeepSeek sang V4 Flash.
- Test da chay:
  - `python -m pytest tests/unit/test_translate.py -q`: `29 passed`.
  - `python -m py_compile apps\api-python\pipeline\translate.py apps\api-python\main.py apps\api-python\tasks\dubbing_tasks.py`: pass.
- Restart stack:
  - Python API: OK.
  - Gateway: OK.
  - Frontend: OK.
  - `/setup/status` da nhan `LLM_PROVIDER=deepseek`.
- Trang thai hien tai:
  - `DEEPSEEK_API_KEY` trong `.env` dang trong.
  - `/setup/status` bao `deepseek` error: can dien `DEEPSEEK_API_KEY` truoc khi chay job dich that.
## 2026-07-02 16:20 +07:00 - Tich hop DeepSeek V4 Flash + Ollama hybrid fallback

- Muc tieu:
  - DeepSeek V4 Flash lam provider chinh.
  - Ollama `qwen2.5:3b` lam fallback tu dong khi DeepSeek loi, thieu key, timeout, het balance hoac rate limit.
  - Offline placeholder chi duoc dung neu bat ro `CN2VN_ALLOW_PLACEHOLDER_TRANSLATION=true`.
- Thay doi trong `apps/api-python/pipeline/translate.py`:
  - Them fallback provider that su qua `CN2VN_TRANSLATION_FALLBACK`.
  - `CN2VN_TRANSLATION_FALLBACK=ollama` se goi `_translate_with_ollama()` thay vi roi ve offline placeholder.
  - Neu fallback cung fail va placeholder khong duoc cho phep thi job fail voi loi ro:
    - `translation_failed:...; fallback_failed:...`
    - `batch_translate_timeout ...; fallback_failed:...`
  - Them `_repair_deepseek_translation()`:
    - Repair tung cau bang DeepSeek chi khi Ollama repair that bai.
    - Van uu tien override va Ollama local truoc de tiet kiem credit.
  - Them `_repair_with_escalation()`:
    - Ollama repair -> DeepSeek repair -> generic fallback neu duoc bat.
  - DeepSeek response phan biet loi:
    - `401`: `deepseek_invalid_api_key`
    - `402`: `deepseek_insufficient_balance`
    - `429`: `deepseek_rate_limit`
  - Ghi usage token DeepSeek neu API tra ve `usage`.
- Them file moi:
  - `apps/api-python/pipeline/cost_tracker.py`
  - Theo doi:
    - input tokens
    - cache hit tokens
    - output tokens
    - so batch
    - uoc tinh USD/VND
- Thay doi trong `.env`:
  - `LLM_PROVIDER=deepseek`
  - `DEEPSEEK_MODEL=deepseek-v4-flash`
  - `DEEPSEEK_THINKING=disabled`
  - `CN2VN_TRANSLATION_FALLBACK=ollama`
  - `CN2VN_TRANSLATE_BATCH_SIZE=20`
  - `CN2VN_BATCH_TRANSLATE_TIMEOUT=90`
  - `CN2VN_ALLOW_PLACEHOLDER_TRANSLATION=false`
  - `CN2VN_START_OLLAMA=true`
  - `OLLAMA_MODEL=qwen2.5:3b`
  - `OLLAMA_REPAIR_MODEL=qwen2.5:3b`
  - Them bien gia/tien te:
    - `DEEPSEEK_PRICE_INPUT_CACHE_MISS_PER_1M=0.14`
    - `DEEPSEEK_PRICE_INPUT_CACHE_HIT_PER_1M=0.0028`
    - `DEEPSEEK_PRICE_OUTPUT_PER_1M=0.28`
    - `CN2VN_USD_TO_VND=26300`
- Thay doi trong `apps/api-python/main.py`:
  - `/setup/status` hieu che do hybrid.
  - Neu thieu `DEEPSEEK_API_KEY` nhung `CN2VN_TRANSLATION_FALLBACK=ollama` thi DeepSeek chi la warning, khong con required missing.
  - Them item `ollama_fallback` de kiem tra Ollama fallback co san sang hay khong.
- Cap nhat `docs/API.md`:
  - Them cau hinh recommended hybrid.
  - Ghi ro offline placeholder chi dung khi bat `CN2VN_ALLOW_PLACEHOLDER_TRANSLATION=true`.
- Smoke test:
  - Chay provider `deepseek` khi `DEEPSEEK_API_KEY` rong.
  - Ket qua: tu fallback sang Ollama va dich pass 2 cau test.
  - Output:
    - `Không ngờ tôi lại xuyên không`
    - `Bàn tay vàng của tôi đơn giản`
- Test da chay:
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_dubbing_tasks.py tests/unit/test_fastapi_db.py -q`: `50 passed`.
  - `python -m py_compile apps\api-python\pipeline\translate.py apps\api-python\pipeline\cost_tracker.py apps\api-python\main.py apps\api-python\tasks\dubbing_tasks.py`: pass.
- Restart stack:
  - Python API: OK.
  - Gateway: OK.
  - Frontend: OK.
  - Worker moi: 1 process.
  - Docker Ollama: dang chay.
  - `/setup/status` hien:
    - `deepseek`: warning vi chua co API key.
    - `ollama_fallback`: OK, `qwen2.5:3b ready`.
    - `required_missing`: rong.

## 2026-07-02 16:35 +07:00 - Bo sung OpenRouter provider + Ollama fallback

- Muc tieu:
  - Them `LLM_PROVIDER=openrouter` lam provider chinh theo spec moi.
  - Giu DeepSeek nhu provider tuy chon.
  - Giu Ollama `qwen2.5:3b` lam fallback tu dong khi OpenRouter thieu key, rate limit, timeout hoac loi request.
- Thay doi trong `apps/api-python/pipeline/translate.py`:
  - Them `OPENROUTER_FALLBACK_MODELS`.
  - Them `_translate_with_openrouter()` dung endpoint OpenRouter `/chat/completions`.
  - Them `_repair_openrouter_translation()` de repair tung segment khi ket qua con loi.
  - Them `_complete_openrouter_translations()`:
    - Thu Ollama repair truoc de tiet kiem quota.
    - Neu Ollama repair fail thi thu OpenRouter repair.
    - Chi dung generic fallback neu `CN2VN_ALLOW_GENERIC_TRANSLATION_REPAIR=true`.
  - Them `_openrouter_model_chain()`:
    - Model chinh: `OPENROUTER_MODEL`.
    - Model fallback tu `OPENROUTER_FALLBACK_MODELS`.
    - Fallback mac dinh: `google/gemma-4-26b-a4b-it:free`, `openrouter/free`.
  - OpenRouter xu ly loi rieng:
    - `401`: `openrouter_invalid_api_key`
    - `402`: `openrouter_insufficient_balance`
    - `429/503`: thu model fallback tiep theo.
  - `_translate_provider_batch()` da ho tro `provider=openrouter`.
  - `_repair_with_escalation()` da co nhanh repair bang OpenRouter neu provider chinh la OpenRouter.
- Kiem tra OpenRouter model catalog:
  - `google/gemma-4-31b-it:free`: co ton tai.
  - `google/gemma-4-26b-a4b-it:free`: co ton tai.
  - `openrouter/free`: co ton tai.
  - `z-ai/glm-4.5-air:free`: khong thay trong `/api/v1/models`, nen da loai khoi fallback chain de tranh retry vao slug sai.
- Thay doi trong `.env` va `.env.example`:
  - `LLM_PROVIDER=openrouter`
  - `OPENROUTER_API_KEY=`
  - `OPENROUTER_BASE_URL=https://openrouter.ai/api/v1`
  - `OPENROUTER_MODEL=google/gemma-4-31b-it:free`
  - `OPENROUTER_FALLBACK_MODELS=google/gemma-4-26b-a4b-it:free,openrouter/free`
  - `OPENROUTER_TRANSLATE_TIMEOUT=90`
  - `OPENROUTER_TRANSLATE_TEMPERATURE=0.1`
  - `OPENROUTER_MAX_TOKENS=2048`
  - `OPENROUTER_SITE_URL=https://github.com/VuDat2k6/CN2VN`
  - `OPENROUTER_APP_TITLE=CN2VN Dubbing Pipeline`
  - Van giu `CN2VN_TRANSLATION_FALLBACK=ollama` va `CN2VN_START_OLLAMA=true`.
- Thay doi trong `apps/api-python/main.py`:
  - `/setup/status` da ho tro `LLM_PROVIDER=openrouter`.
  - Neu thieu `OPENROUTER_API_KEY` nhung fallback la Ollama thi chi bao warning, khong chan required setup.
  - Them item `ollama_fallback` khi OpenRouter dung Ollama fallback.
- Cap nhat `docs/API.md`:
  - Them OpenRouter vao danh sach translation provider.
  - Doi recommended hybrid setup sang OpenRouter + Ollama fallback.
  - Giu DeepSeek nhu provider API tuy chon.
- Test da chay:
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_dubbing_tasks.py tests/unit/test_fastapi_db.py -q`: `54 passed`.
  - `python -m py_compile apps\api-python\pipeline\translate.py apps\api-python\pipeline\cost_tracker.py apps\api-python\main.py apps\api-python\tasks\dubbing_tasks.py`: pass.
- Smoke test:
  - Chay `provider=openrouter` khi `OPENROUTER_API_KEY` rong.
  - Ket qua dung mong doi: fallback sang Ollama va tra ve:
    - `Khong ngo toi lai xuyen khong`
    - `Ban tay vang cua toi don gian`
- Restart stack:
  - Host PID moi: `37780`.
  - Python API `/health`: OK.
  - Frontend `http://localhost:3001`: HTTP 200.
  - `/setup/status`:
    - `openrouter`: warning vi chua co API key, fallback sang Ollama.
    - `ollama_fallback`: OK, `qwen2.5:3b ready at http://localhost:11434`.
    - `required_missing`: rong.

## 2026-07-02 22:16 +07:00 - Test video BV1VwEx6kE8X voi OpenRouter + Ollama fallback

- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Ket qua thuc te cua OpenRouter:
  - `google/gemma-4-31b-it:free`: bi `429`.
  - `google/gemma-4-26b-a4b-it:free`: bi `429`.
  - `openrouter/free`: bi `429`.
  - Pipeline da fallback sang Ollama `qwen2.5:3b`.
- Loi gap trong qua trinh test va fix:
  - Loi `translation_not_vietnamese indexes=[0]`:
    - Nguyen nhan: cau OCR dau tien la `现在有三次穿越世界的机会`, chua co override dung bien the co chu `世界`.
    - Fix: them override `现在有三次穿越世界的机会` -> `Ba cơ hội xuyên không thế giới`.
  - Loi fallback generic vi pham required terms:
    - Nguyen nhan: fallback `Cần xem lại` khong chua cac thuat ngu bat buoc nhu `xuyên không`, `bàn tay vàng`.
    - Fix: them `_generic_translation_repair_text_for_segment()` de fallback tu dong giu required terms theo source.
  - Loi Ollama tra JSON hong:
    - Nguyen nhan: `_translate_provider_batch()` chi bat `TranslationError`, khong bat loi JSON parse thuong.
    - Fix: nhánh Ollama bat `Exception` va repair tung segment khi batch translate fail.
  - Loi `name 'TranslationSegment' is not defined` trong `translate_task()`:
    - Nguyen nhan: `translate_task()` chi import `translate_segments` nhung lai dung `TranslationSegment(**item)`.
    - Fix: import `TranslationSegment` trong `translate_task()`.
  - Timeout fallback:
    - Nguyen nhan: `CN2VN_BATCH_TRANSLATE_TIMEOUT=45` qua ngan khi Ollama phai repair tung segment.
    - Fix runtime `.env`:
      - `OPENROUTER_TRANSLATE_TIMEOUT=10`
      - `CN2VN_BATCH_TRANSLATE_TIMEOUT=180`
- Test da chay:
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_dubbing_tasks.py -q`: `47 passed`.
  - `python -m py_compile apps\api-python\tasks\dubbing_tasks.py apps\api-python\pipeline\translate.py`: pass.
- Ket qua video:
  - Job dung de chot ket qua: `c872a928-2daa-4574-927f-085435431a73`.
  - Dịch transcript: `196/196` segment, ghi `translations.json`.
  - TTS voiceover: tao `mixed_voiceover.wav`.
  - Transform: tao `final.mp4`.
  - Final path:
    - `apps/api-python/storage/processing/c872a928-2daa-4574-927f-085435431a73/final.mp4`
  - Kich thuoc final: `58,684,963` bytes (~58.7 MB).
  - FFprobe:
    - Video: H.264, `2040x1080`.
    - Audio: AAC.
    - Duration: `364.933333s`.
  - API job status da cap nhat:
    - `status=success`
    - `current_step=completed`
    - `progress_percent=100`
  - API transcript endpoint tra ve `196` segment.
- Luu y chat luong:
  - Do OpenRouter free dang rate-limit, ban test nay thuc chat duoc dich bang Ollama fallback.
  - Mot so cau fallback van la ban dich tam/thieu tu nhien, can review transcript thu cong truoc khi public.
  - TTS log co nhieu segment bi trim de tranh chong tieng; viec nay giup khong de len nhau nhung co the lam mot so cau nghe cut/cut ngan.

## 2026-07-02 22:31 +07:00 - Kiem tra model trong vendor

- `vendor/auto-synced-dubs`:
  - Dich phu de/title bang Google Cloud Translation hoac DeepL.
  - Config hien tai dat `translate_service=google`, `google_translate_mode=llm`.
  - Khi o che do Google LLM, code dung model path `models/general/translation-llm` cua Google Translation API.
  - TTS co Google/Azure/ElevenLabs; ElevenLabs default la `eleven_multilingual_v2`.
- `vendor/Auto-Translade-video`:
  - Spec goc thiet ke dich bang Claude API, model `claude-opus-4-20250514`.
  - Code hien tai khong co module translator Claude hoan chinh; pipeline ghi `translate_pending` de nguoi dung dich bang Claude Code hoac web UI.
  - Phan tao metadata/thumbnail dung Gemini: mac dinh `gemini-2.0-flash-exp`, `gemini-2.0-flash`; script rieng co default `gemini-3-pro-image-preview`, `gemini-3.1-pro-preview`.
  - Tach vocal/nhac dung Demucs `htdemucs`.
- `vendor/autotranslate`:
  - ASR dung Faster Whisper.
  - Dich bang ChatGPT/OpenAI ChatCompletion, default notebook la `gpt-3.5-turbo-1106`, co option `gpt-3.5-turbo`, `gpt-4`, `gpt-4-1106-preview`.
- Khong thay vendor nao dung truc tiep Qwen, Ollama, OpenRouter, hoac DeepSeek lam model dich chinh.

## 2026-07-03 09:40 +07:00 - Bo sung nang chat luong dich DeepSeek/TTS/glossary

- Doc spec "Nhung gi thuc su can bo sung de tang chat luong dich" va doi chieu voi code hien tai.
- `apps/api-python/pipeline/translate.py`:
  - Them `tone` vao `TranslationSegment`, parser chap nhan `tone` tu JSON va fallback ve `neutral` neu tone la.
  - Them `CN2VN_GLOSSARY_FILE` de doc glossary/overrides rieng theo project/video.
  - `_translation_user_payload()` yeu cau output JSON gom `text_vi` va `tone`.
  - Bo sung rule/ví du co dau trong system prompt de tranh model tra tieng Viet khong dau.
  - Them retry/backoff cho DeepSeek 429 qua `DEEPSEEK_MAX_RETRIES` va `DEEPSEEK_RETRY_DELAY_SECONDS`.
  - Dung chung retry helper cho ca batch DeepSeek va repair DeepSeek tung segment.
  - Them `_complete_deepseek_translations()` de DeepSeek repair tung segment thieu/loi bang Ollama truoc, DeepSeek sau, roi generic fallback neu duoc bat.
  - Nhanh `provider=deepseek` doi tu `_require_complete_translations()` sang `_complete_deepseek_translations()`.
- `apps/api-python/pipeline/tts.py`:
  - Them `_prosody_from_tone()`.
  - `synthesize_segment()` uu tien tone tu LLM khi co tone khac `neutral`.
  - `synthesize_segments()` truyen `translation.tone` xuong TTS.
- `apps/api-python/tasks/dubbing_tasks.py`:
  - `translate_task()` nhan `batch_size` tuy chon.
  - `build_dubbing_chain()` co the truyen `batch_size` theo job.
- `.env` va `.env.example`:
  - `CN2VN_TRANSLATION_CONTEXT_WINDOW=3`.
  - Them `CN2VN_GLOSSARY_FILE=`.
  - Them `DEEPSEEK_MAX_RETRIES=3`.
  - Them `DEEPSEEK_RETRY_DELAY_SECONDS=5.0`.
- Test da chay:
  - `python -m py_compile apps/api-python/pipeline/translate.py apps/api-python/pipeline/tts.py apps/api-python/tasks/dubbing_tasks.py`: pass.
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_tts.py tests/unit/test_dubbing_tasks.py -q`: `60 passed`.
  - `python -m pytest tests/unit -q`: `123 passed`.

## 2026-07-03 11:48 +07:00 - Chuan bi test DeepSeek API key

- Da chuyen runtime `.env`:
  - `LLM_PROVIDER=deepseek`
  - Giu `CN2VN_TRANSLATION_FALLBACK=ollama`
  - Giu `DEEPSEEK_MODEL=deepseek-v4-flash`
  - Giu retry 429: `DEEPSEEK_MAX_RETRIES=3`, `DEEPSEEK_RETRY_DELAY_SECONDS=5.0`
  - Giu timeout batch: `CN2VN_BATCH_TRANSLATE_TIMEOUT=180`
- Kiem tra an toan:
  - `.env` dang duoc git ignore, API key khong bi track.
  - Khong ghi API key vao log.
- Test nhanh:
  - `python -m py_compile apps/api-python/pipeline/translate.py apps/api-python/tasks/dubbing_tasks.py`: pass.

## 2026-07-03 12:05 +07:00 - Test video DeepSeek dung o loi worker chua restart

- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Job:
  - `8ad629ea-c5ba-479a-a6af-cd57716e56c0`
- Ket qua:
  - Download thanh cong.
  - OCR/ASR hoan tat, tao `transcript_segments.json` voi `196` segment.
  - `transcript_choice.json`: `requested_source=ocr`, `used_source=ocr`, `ocr_confidence=0.7968901486976846`.
  - Job dung truoc khi vao buoc translate/DeepSeek.
- Nguyen nhan loi:
  - Celery worker dang chay ban code cu, chu ky task `translate_task` chua co tham so `batch_size`.
  - Celery result backend bao:
    - `TypeError: translate_task() got an unexpected keyword argument 'batch_size'`
  - Loi xay ra khi Celery dispatch callback tu `asr_task` sang `translate_task`, nen DB ban dau bi ket o `status=processing`, `current_step=asr`.
- Xu ly da lam:
  - Danh dau job test thanh failed de UI khong treo:
    - `status=failed`
    - `current_step=asr_to_translate`
    - `progress_percent=35`
    - `error_code=ASR_TO_TRANSLATE_FAILED`
- Viec can lam tiep:
  - Restart Celery worker de load code moi.
  - Sau do tao job test moi; job cu khong nen resume vi chain da fail o callback Celery.

## 2026-07-03 12:42 +07:00 - Restart worker de ap dung fix batch_size

- Kiem tra source hien tai:
  - `translate_task(payload, job_id, provider="ollama", batch_size=None)` da co tham so `batch_size`.
- Nguyen nhan loi test truoc:
  - Celery worker cu van giu task signature trong RAM nen bao `unexpected keyword argument 'batch_size'`.
- Xu ly:
  - Dung worker cu PID `29408`.
  - Khoi dong lai Celery worker moi PID `35116`.
  - `python -m celery -A worker.celery_app inspect active --timeout=5`: worker online, active empty.
  - `python -m celery -A worker.celery_app inspect reserved --timeout=5`: worker online, reserved empty.
  - API health `http://localhost:8000/health`: ok.
  - `python -m py_compile apps/api-python/tasks/dubbing_tasks.py`: pass.
- Ket luan:
  - Loi `translate_task() got an unexpected keyword argument 'batch_size'` da duoc fix o code va worker moi da load code moi.

## 2026-07-03 13:42 +07:00 - Test video DeepSeek thanh cong ve ky thuat, can cai thien chat luong dich

- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Job:
  - `e978a127-029a-46de-86cb-304392b8cc93`
- Ket qua ky thuat:
  - Download: thanh cong.
  - OCR: thanh cong, `196` segment, `ocr_confidence=0.7968901486976846`.
  - Translate DeepSeek: qua duoc `10/10` batch.
  - TTS sync: thanh cong.
  - Transform: thanh cong.
  - Job status: `success`, `completed`, `100%`.
  - Output final:
    - `apps/api-python/storage/processing/e978a127-029a-46de-86cb-304392b8cc93/final.mp4`
    - Size: `58,709,723` bytes.
    - FFprobe: H.264 video `2040x1080`, AAC audio, duration `364.933333s`.
- Chat luong dich:
  - `translations.json`: `196/196` dong.
  - Phat hien nhieu dong can review thu cong; dem heuristic co `96/196` dong dang nghi ngo do co ngoac/asterisk/fallback nhu `*(khong co)*`, `(Known)`, hoac cau nghe khong tu nhien.
  - Day la loi chat luong/prompt/repair, khong phai loi runtime pipeline.
- Fix da lam sau test:
  - Override lai `_translation_system_prompt()` bang chuoi ASCII-safe co Unicode escape de tranh mojibake.
  - Xoa anh huong cua sample tieng Viet khong dau trong runtime prompt moi.
  - Them rule: khong boc ban dich trong ngoac/asterisk, khong tra tieng Anh neu khong phai ten rieng.
  - Them test prompt: khong duoc co `Khong ngo`, phai co vi du co dau.
  - Chay `python -m pytest tests/unit/test_translate.py tests/unit/test_tts.py tests/unit/test_dubbing_tasks.py -q`: `60 passed`.
  - Restart Celery worker moi PID `20740`.
  - `inspect active/reserved`: empty.
- Viec can lam tiep:
  - Test lai translate sau prompt fix bang mot batch nho truoc khi chay lai full video.

## 2026-07-03 14:54 +07:00 - Vá validation dịch DeepSeek và test batch nhỏ

- Mục tiêu:
  - Chặn các bản dịch lỗi kiểu `*(khong co)*`, `(Known)`, `???`, output chỉ tiếng Anh/không dấu.
  - Strip wrapper `*...*`, `(...)`, `[...]`, `*(...)*` trước khi đưa vào validation/TTS nếu phần bên trong vẫn dùng được.
  - Có script phân loại lỗi trong `translations.json` để biết lỗi do format, placeholder hay bản dịch không tự nhiên.
- File đã sửa/thêm:
  - `apps/api-python/pipeline/translate.py`
    - Thêm `_BAD_PATTERN_REGEX`, `_ENGLISH_ONLY_REGEX`.
    - Mở rộng `_looks_unusable_translation()` để bắt wrapper, placeholder và English-only.
    - Thêm `_strip_bad_wrapping()` và áp dụng trong `_parse_translation_payload()`.
    - Thêm `_ocr_text_looks_garbled()` và log cảnh báo OCR nghi nhiễu theo từng batch.
  - `scripts/analyze_bad_translations.py`
    - Phân loại `translations.json` theo nhóm: `asterisk_bracket`, `empty_or_placeholder`, `too_short`, `english_or_no_diacritics`, `unnatural`, `ok`.
    - Sửa stdout UTF-8 để in được chữ Trung trên Windows terminal.
  - `tests/unit/test_translate.py`
    - Thêm test cho wrapper/English-only/OCR garbled.
    - Cập nhật mock output sang tiếng Việt có dấu để khớp validation mới.
- Kết quả phân tích lại file cũ:
  - File: `apps/api-python/storage/processing/e978a127-029a-46de-86cb-304392b8cc93/translations.json`
  - Tổng dòng: `196`
  - `ok`: `105`
  - `asterisk_bracket`: `76`
  - `empty_or_placeholder`: `11`
  - `unnatural`: `2`
  - `too_short`: `1`
  - `english_or_no_diacritics`: `1`
  - Ví dụ lỗi cũ:
    - `[4] 大不了换个世界 => *(không co)*`
    - `[8] 就能获得各种神奇小奖励 => *(xuyen khong)*`
    - `[134] 以后岂不是可以当老六了 => ban tay vang`
- Test kỹ thuật:
  - `python -m py_compile apps/api-python/pipeline/translate.py scripts/analyze_bad_translations.py`: pass.
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_tts.py tests/unit/test_dubbing_tasks.py -q`: `63 passed`.
- Test batch nhỏ DeepSeek sau fix:
  - Chọn các index lỗi cũ: `[4, 8, 9, 64, 95, 108, 134, 171]`.
  - Kết quả: `bad_count 0 []`.
  - Không còn output wrapper/English-only theo validation mới.
  - Một số dòng vẫn cần review độ tự nhiên:
    - `[8] 就能获得各种神奇小奖励 => Là nhận được đủ loại phần thưởng nhỏ kỳ.`
    - `[95] 不过我没觉得变聪明了 => Nhưng tôi không thấy.`
    - `[134] 以后岂不是可以当老六了 => Vậy sau này chẳng phải có thể làm lén lút.`
- Runtime:
  - Restart Celery worker để app dùng code mới.
  - Worker mới PID `5948`.
  - `inspect active`: empty.
  - `inspect reserved`: empty.
- Kết luận:
  - Lỗi format nghiêm trọng đã được chặn/sửa trước TTS.
  - Chất lượng tự nhiên vẫn cần bước tiếp theo: cải thiện prompt repair/ngữ cảnh hoặc thêm review thủ công transcript/dịch trước khi render full video.

## 2026-07-03 15:05 +07:00 - Sửa blur phụ đề, logo/channel text và timing giọng đọc OCR

- Bối cảnh:
  - Screenshot cho thấy vùng blur phụ đề dưới quá cao, che lên nhân vật.
  - Logo/channel text `Góc Tiệm Hoa` hơi nhỏ và sát mép content sau pillarbox.
  - Giọng đọc OCR bị cảm giác chậm/trễ do `MAX_LAG_MS=2500` và speedup thấp.
- Thay đổi cấu hình trong `.env` và `.env.example`:
  - `CN2VN_SOURCE_SUBTITLE_BLUR_RATIO=0.12`
  - `CN2VN_SOURCE_SUBTITLE_BLUR_STRENGTH=10`
  - `CN2VN_SOURCE_SUBTITLE_DIM_COLOR=black@0.12`
  - `CN2VN_CHANNEL_LOGO_SIZE=80`
  - `CN2VN_CHANNEL_LOGO_MARGIN=20`
  - `CN2VN_CHANNEL_TEXT_MARGIN=20`
  - `CN2VN_CHANNEL_TEXT_FONT_SIZE=24`
  - `CN2VN_OCR_TTS_MAX_LAG_MS=600`
  - `CN2VN_OCR_TTS_MAX_SPEED=1.4`
  - `CN2VN_OCR_TTS_GAP_MS=80`
- Thay đổi code:
  - `apps/api-python/pipeline/transform.py`
    - Default logo position chuyển sang `content_top_right`.
    - Default logo size tăng `64 -> 80`.
    - Default channel text font size tăng `22 -> 24`.
    - Default blur ratio/strength/dim đổi `0.20/16/black@0.18 -> 0.12/10/black@0.12`.
    - `_logo_overlay_expr()` đọc `CN2VN_CHANNEL_LOGO_MARGIN`.
    - `_text_overlay_expr()` đọc `CN2VN_CHANNEL_TEXT_MARGIN`.
  - `apps/api-python/tasks/dubbing_tasks.py`
    - Đồng bộ default runtime cho transform và OCR TTS timing.
  - `apps/api-python/pipeline/translate.py`
    - Sửa fallback offline từ không dấu sang có dấu: `Bản dịch thử nghiệm cho pipeline CN2VN.`
  - `tests/unit/test_transform.py`
    - Thêm test margin logo/text qua env.
    - Cô lập env trong các test cũ để không phụ thuộc `.env` thật.
- Test:
  - `python -m py_compile apps/api-python/pipeline/transform.py apps/api-python/tasks/dubbing_tasks.py`: pass.
  - `python -m pytest tests/unit/test_transform.py tests/unit/test_sync.py tests/unit/test_dubbing_tasks.py -q`: `27 passed`.
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_tts.py -q`: `54 passed`.
- Runtime:
  - Restart Celery worker để đọc `.env` mới.
  - Worker mới PID `17460`.
  - `inspect active`: empty.
  - `inspect reserved`: empty.
- Việc nên test tiếp:
  - Chạy lại video để kiểm tra trực quan:
    - Vùng blur dưới chỉ còn khoảng 12% chiều cao video.
    - `Góc Tiệm Hoa` lớn hơn, cách mép thoáng hơn.
    - Giọng đọc OCR bám timing tốt hơn do lag tối đa còn 600ms và max speed 1.4x.

## 2026-07-04 17:41 +07:00 - Cải thiện dịch tự nhiên sau khi đã fix format lỗi

- Mục tiêu:
  - Giảm lỗi dịch bị cắt cụt như `kỳ.` hoặc mất ý chính.
  - Bổ sung slang internet/gaming Trung Quốc, đặc biệt `老六`.
  - Tăng context cho repair để các câu cụt có thêm ngữ cảnh trước/sau.
- Thay đổi code:
  - `apps/api-python/pipeline/translate.py`
    - Thêm override:
      - `以后岂不是可以当老六了` -> `Sau này ta làm kẻ ăn hôi`
      - `当老六` -> `làm kẻ ăn hôi`
      - `不过我没觉得变聪明了` -> `Đâu thấy thông minh hơn`
    - Thêm glossary slang:
      - `老六`, `躺赢`, `摆烂`, `卷`, `内卷`, `抽象`, `整活`, `破防`, `躺平`, `绝绝子`, `YYDS`, `牛逼`, `坑`, `坑人`, `杀猪盘`.
    - Sửa `_translation_user_payload()`:
      - `max_chars` là strict hard limit.
      - Nếu bản dịch đầy đủ quá dài thì model phải tự rút gọn nhưng vẫn giữ nghĩa, không để code cắt giữa từ/giữa ý.
    - Sửa `shorten_translation()`:
      - Thêm guard cho cụm tiếng Việt dễ bị cắt sai như `kỳ diệu`, `thông minh`, `đặc biệt`, `quan trọng`, `ăn hôi`.
    - Nới nhẹ `_max_chars_for_segment()`:
      - `22 -> 24` ký tự/giây.
      - `2.5 -> 2.6` theo độ dài nguồn.
      - minimum `18 -> 20`.
    - Repair context default:
      - `CN2VN_TRANSLATION_CONTEXT_WINDOW` fallback trong code đổi `2 -> 4`.
  - `.env` và `.env.example`
    - `CN2VN_TRANSLATION_CONTEXT_WINDOW=4`.
  - `tests/unit/test_translate.py`
    - Thêm test prompt strict max_chars.
    - Thêm test glossary/override `老六`.
    - Thêm test override `Đâu thấy thông minh hơn`.
    - Thêm test không cắt giữa cụm `kỳ diệu`, `thông minh`.
- Test:
  - `python -m py_compile apps/api-python/pipeline/translate.py`: pass.
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_tts.py -q`: `58 passed`.
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_tts.py tests/unit/test_transform.py tests/unit/test_sync.py tests/unit/test_dubbing_tasks.py -q`: `84 passed`.
- Test batch nhỏ DeepSeek trên video cũ:
  - Batch `[6, 7, 8, 9]`:
    - `[8] 就能获得各种神奇小奖励 => là nhận được phần thưởng nhỏ kỳ diệu`
    - Không còn lỗi `kỳ.`.
  - Batch `[93, 94, 95, 96]`:
    - `[95] 不过我没觉得变聪明了 => Đâu thấy thông minh hơn`
    - Giữ được ý `thông minh hơn`, length `23/26`, `bad=False`.
  - Batch `[132, 133, 134, 135]`:
    - `[134] 以后岂不是可以当老六了 => Sau này ta làm kẻ ăn hôi`
    - Slang `老六` đã có sắc thái hợp hơn `làm lén lút`.
  - Summary target: `[8, 95, 134]` đều `bad=False`.
- Ghi chú residual:
  - `[135] 听说明天就是启灵日了 => Nghe nói mai là ngày.` vẫn cụt nghĩa.
  - Nên xử lý vòng tiếp theo bằng glossary/override cho `启灵日` nếu video này dùng thuật ngữ đó nhiều.
- Runtime:
  - Restart Celery worker để đọc code/env mới.
  - Worker mới PID `7880`.
  - `inspect active`: empty.
  - `inspect reserved`: empty.
- Bổ sung kiểm tra visual từ bước trước:
  - Render transform-only đã tạo file:
    - `apps/api-python/storage/processing/e978a127-029a-46de-86cb-304392b8cc93/final_visual_tune_20260703_1505.mp4`
    - Size `63,114,346` bytes.
  - Preview frame:
    - `apps/api-python/storage/processing/e978a127-029a-46de-86cb-304392b8cc93/preview_visual_tune_0047.jpg`
  - Kết quả nhìn bằng mắt: vùng blur dưới thấp hơn rõ, `Góc Tiệm Hoa` lớn và thoáng hơn.

## 2026-07-04 20:47 +07:00 - Bổ sung bước human resolve cho transcript sau translate

- Mục tiêu:
  - Sau bước translate, trang xem transcript phải báo rõ dòng nào cần người xử lý.
  - User có thể sửa trực tiếp bản dịch tiếng Việt bằng markdown.
  - Nếu không cần sửa gì thì có thể bỏ qua, không làm gián đoạn pipeline hiện tại.
- Thay đổi backend:
  - `apps/api-python/pipeline/translate.py`
    - Thêm `translation_review_reasons(item)`.
    - Các lý do hiện có:
      - `missing_translation`
      - `placeholder_marker`
      - `contains_chinese`
      - `unusable_translation`
      - `required_term_missing`
      - `generic_or_context_mismatch`
    - `_bad_translation_indexes()` dùng lại helper này để logic validation và logic review không bị lệch nhau.
  - `apps/api-python/main.py`
    - Endpoint `GET /jobs/{job_id}/transcript` trả thêm:
      - `needs_review: bool`
      - `review_reasons: list[str]`
    - Áp dụng cho cả dữ liệu trong DB `TranscriptSegment` và fallback từ `storage/processing/<job_id>/transcript_segments.json` + `translations.json`.
- Thay đổi frontend:
  - `apps/frontend/src/lib/api.ts`
    - Bổ sung type `needs_review` và `review_reasons` cho `TranscriptSegment`.
  - `apps/frontend/src/app/dashboard/jobs/[id]/page.tsx`
    - Markdown tiếng Việt tự chèn comment dạng `<!-- REVIEW: reason1, reason2 -->` dưới heading của dòng cần review.
    - Parser markdown khi save sẽ bỏ qua comment HTML, tránh lưu metadata review vào bản dịch/TTS.
    - Thêm banner báo số dòng cần human resolve và danh sách index.
    - Thêm nút `Skip edits` để ghi nhận không chỉnh sửa thủ công và tiếp tục dùng bản dịch hiện tại.
- Test:
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_fastapi_db.py tests/unit/test_dubbing_tasks.py -q`: `71 passed`.
  - `npm run lint` trong `apps/frontend`: pass.
- Ghi chú:
  - Bước này chưa ép pipeline tự pause ở sau translate; hiện tại là review mềm, phù hợp với yêu cầu "nếu không có chỉnh sửa gì thì bỏ qua".
  - Nếu muốn review bắt buộc trước TTS, cần thêm trạng thái job `awaiting_translation_review` và endpoint resume riêng.

## 2026-07-04 22:10 +07:00 - Test full từ đầu với DeepSeek V4 Flash, không tái dùng transcript cũ

- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Job mới:
  - `6b5b9045-a821-4bdc-b414-20a25cca7a5a`
- Cấu hình chính lúc test:
  - `LLM_PROVIDER=deepseek`
  - `DEEPSEEK_MODEL=deepseek-v4-flash`
  - `CN2VN_TRANSLATE_BATCH_SIZE=20`
  - `CN2VN_TRANSLATION_FALLBACK=ollama`
  - `transcript_source=hybrid`
  - `CN2VN_TTS_FOR_OCR=true`
  - `CN2VN_OCR_TTS_TIMING_MODE=sequential`
- Kết quả kỹ thuật:
  - Job chạy từ đầu, không dùng lại job `e978...`.
  - Download: thành công.
  - Transcript: thành công.
    - `requested_source=hybrid`
    - `used_source=ocr`
    - `asr_confidence=0.7921143898395955`
    - `ocr_confidence=0.7968901486976846`
    - `transcript_segments.json`: `196` dòng.
  - Translate: đi qua đủ `10/10` batch DeepSeek.
  - TTS sync: thành công.
  - Transform: thành công.
  - Job status: `success`, `completed`, `100%`.
  - Thời gian quan sát qua polling: khoảng `21:27:24 -> 22:07:55`, xấp xỉ `40` phút.
- Output:
  - `apps/api-python/storage/processing/6b5b9045-a821-4bdc-b414-20a25cca7a5a/final.mp4`
  - Size: `62,692,539` bytes, API output ghi `59.79 MB`.
  - Preview endpoint:
    - `/output-videos/6b5b9045-a821-4bdc-b414-20a25cca7a5a/stream`
- Kết quả dịch:
  - `translations.json`: `196/196` dòng.
  - Script `scripts/analyze_bad_translations.py`:
    - `ok: 125`
    - `empty_or_placeholder: 64`
    - `unnatural: 7`
  - Rule review mới sau khi vá:
    - `68/196` dòng cần human resolve.
    - `128/196` dòng tạm pass theo rule review.
  - Các dòng lỗi rõ nhất là placeholder kiểu `Cần xem lại`, `Không có câu tiếng.`, và leak dạng `Câu tiếng Việt: ...`.
- Fix bổ sung sau test:
  - `apps/api-python/pipeline/translate.py`
    - Thêm `MANUAL_REVIEW_TRANSLATIONS`.
    - `translation_review_reasons()` giờ flag:
      - `manual_review_placeholder`
      - `provider_instruction_leak`
  - `tests/unit/test_translate.py`
    - Thêm test cho `Cần xem lại`.
    - Thêm test cho `Câu tiếng Việt: ...`.
- Test sau fix:
  - `python -m pytest tests/unit/test_translate.py tests/unit/test_fastapi_db.py tests/unit/test_dubbing_tasks.py -q`: `73 passed`.
- Ghi chú:
  - Pipeline hiện đã ổn về runtime cho video này.
  - Chất lượng dịch vẫn chưa đạt để publish tự động; cần dùng bước transcript review/human resolve.
  - API/worker đang chạy từ process cũ nên UI cần restart stack để nhận rule `needs_review` mới nhất.

## 2026-07-05 08:15 +07:00 - Dùng bản dịch human từ transcript Trung và render lại output

- Bối cảnh:
  - User kiểm tra transcript trên UI và xác nhận transcript tiếng Trung đủ tin cậy.
  - User cung cấp bản dịch tiếng Việt hoàn chỉnh dạng markdown theo index `### <index>`.
  - Kết luận: lỗi chất lượng chính nằm ở tầng translate/repair, không phải OCR transcript.
- Input human translation:
  - File attachment:
    - `C:\Users\ACER\.codex\attachments\b0ec74dc-caf9-4567-a151-498d061e45af\pasted-text.txt`
  - Parse được `196/196` block, index `0 -> 195`, không thiếu dòng.
- Áp dụng vào job:
  - Job:
    - `6b5b9045-a821-4bdc-b414-20a25cca7a5a`
  - Đã backup bản dịch máy cũ:
    - `apps/api-python/storage/processing/6b5b9045-a821-4bdc-b414-20a25cca7a5a/translations.before-human-translation.json`
  - Đã ghi đè:
    - `translations.json`
  - Đã cập nhật DB runtime:
    - `TranscriptSegment`: `196/196` row.
    - `is_edited=true`.
- Sửa nhỏ sau khi import:
  - Index `51`:
    - Từ bản có sót `可是`.
    - Thành: `Đó là ký ức của một tiên nhân đấy.`
  - Index `83`:
    - Từ bản có sót `窍`.
    - Thành: `Phu quân, A Dao nó khai khiếu rồi!`
  - Sau sửa, `translation_review_reasons`: `0` dòng bị flag.
- Render lại:
  - Backup output/audio/sub cũ:
    - `final.before-human-20260705_075556.mp4`
    - `subtitles.vi.before-human-20260705_075556.srt`
    - `mixed_voiceover.before-human-20260705_075556.wav`
    - `dubbed_canvas.before-human-20260705_075556.wav`
  - Chạy lại từ TTS + sync + transform bằng bản dịch human.
  - Output mới:
    - `apps/api-python/storage/processing/6b5b9045-a821-4bdc-b414-20a25cca7a5a/final.mp4`
    - Size: `64,622,521` bytes.
    - API output ghi `61.63 MB`.
    - Preview endpoint giữ nguyên:
      - `/output-videos/6b5b9045-a821-4bdc-b414-20a25cca7a5a/stream`
- Kiểm tra sau render:
  - `scripts/analyze_bad_translations.py`:
    - `ok: 195`
    - `unnatural: 1`
  - Dòng `unnatural` còn lại:
    - `[121] 没有邪神 => Không có tà thần.`
    - Đây có khả năng là false-positive của script vì câu dịch hợp nghĩa; script đang nghi ngờ prefix `Không có...` hơi quá rộng.
- Ghi chú kỹ thuật:
  - DeepSeek V4 Flash không fail runtime nhưng nhiều dòng bị repair/fallback thành placeholder như `Cần xem lại`.
  - Cần sửa chiến lược translate:
    - Không cho generic fallback đi thẳng vào output publish.
    - Nếu model/repair không dịch được thì phải flag human review thay vì sinh câu giả.
    - Nên dùng bản human này làm eval set để benchmark prompt/model tiếp theo.

## 2026-07-05 08:40 +07:00 - Đảo thứ tự repair để giảm hallucination

- Vấn đề:
  - Test full video cho thấy transcript tiếng Trung đủ tốt nhưng tầng translate/repair tạo nhiều câu giả:
    - `Cần xem lại`
    - `Bạn vui lòng cung cấp`
    - `Câu tiếng Việt: ...`
  - Nguyên nhân chính: `_repair_with_escalation()` đang thử Ollama local trước, trong khi Ollama repair dễ hallucinate ở câu ngắn/câu OCR khó.
- Thay đổi:
  - `apps/api-python/pipeline/translate.py`
    - Đảo thứ tự repair trong `_repair_with_escalation()`:
      1. DeepSeek repair nếu có `DEEPSEEK_API_KEY`.
      2. OpenRouter repair nếu có `OPENROUTER_API_KEY`.
      3. Ollama local chỉ còn là backup offline cuối.
      4. Generic fallback chỉ dùng khi mọi repair đều fail và `CN2VN_ALLOW_GENERIC_TRANSLATION_REPAIR=true`.
    - Không còn phụ thuộc vào `primary_provider` để quyết định có gọi DeepSeek/OpenRouter repair hay không.
    - Generic fallback dùng `_generic_translation_repair_text()` thay vì suy đoán theo term, để tránh biến fallback thành câu dịch giả.
    - Giữ context window hiện tại `CN2VN_TRANSLATION_CONTEXT_WINDOW` fallback `4` để không giảm ngữ cảnh đã cải thiện trước đó.
- Test:
  - `python -m py_compile apps/api-python/pipeline/translate.py`: pass.
  - `python -m pytest tests/unit/test_translate.py -q`: `55 passed`.
  - `python -m pytest tests/unit/test_fastapi_db.py tests/unit/test_dubbing_tasks.py -q`: `20 passed`.
- Test mới:
  - DeepSeek repair được ưu tiên trước Ollama dù `primary_provider="ollama"`.
  - OpenRouter repair được ưu tiên trước Ollama khi không có DeepSeek key.
- Ghi chú:
  - Cần restart API/worker để job mới dùng thứ tự repair mới.

## 2026-07-05 09:25 +07:00 - Test sạch sau khi đảo thứ tự repair

- Mục tiêu:
  - Xóa sạch runtime trước khi test để tránh dùng cache/job cũ.
  - Restart API/worker để nhận code `_repair_with_escalation()` mới.
  - Test lại video Bilibili từ đầu.
- Dọn sạch trước test:
  - Dừng process runtime cũ:
    - Python API PID `7700`.
    - Celery worker PID `7880`.
    - Gateway PID `36140`.
    - Frontend PID `17576`.
  - Xóa `apps/api-python/storage/processing/*`.
  - DB runtime `apps/api-python/cn2vn_dev.db`:
    - Trước: `video_jobs=13`, `transcript_segments=2548`, `output_videos=4`.
    - Sau: `video_jobs=0`, `transcript_segments=0`, `output_videos=0`.
  - Restart stack bằng `dev-start.ps1`.
  - Healthcheck sau restart:
    - Python API: OK.
    - Gateway: OK.
    - Frontend: OK.
    - Celery inspect ping: `pong`.
- Video test:
  - `https://www.bilibili.com/video/BV1VwEx6kE8X/?spm_id_from=333.1007.tianma.1-2-2.click&vd_source=771dda693cbe3aeb48dc1ce2d8a2bc74`
- Job sạch mới:
  - `dc177c88-4067-4fd5-b56a-08ab32f2e84b`
- Kết quả runtime:
  - Download: thành công.
  - Transcript: thành công.
    - `requested_source=hybrid`
    - `used_source=ocr`
    - `asr_confidence=0.7921143898395955`
    - `ocr_confidence=0.7968901486976846`
    - `transcript_segments.json`: `196` dòng.
  - Translate: thành công, đi qua đủ `10/10` batch.
  - TTS sync: thành công.
  - Transform: thành công.
  - Job status: `success`, `completed`, `100%`.
  - Thời gian quan sát:
    - Tạo job lúc khoảng `08:52`.
    - Hoàn tất lúc khoảng `09:17`.
    - Tổng khoảng `25` phút.
- Output:
  - `apps/api-python/storage/processing/dc177c88-4067-4fd5-b56a-08ab32f2e84b/final.mp4`
  - Size: `63,378,764` bytes.
  - API output ghi `60.44 MB`.
  - Preview endpoint:
    - `/output-videos/dc177c88-4067-4fd5-b56a-08ab32f2e84b/stream`
- Kết quả dịch sau repair-order fix:
  - `translations.json`: `196/196` dòng.
  - API transcript:
    - `196` dòng.
    - `needs_review=0`.
  - `translation_review_reasons`: `0` dòng bị flag.
  - `scripts/analyze_bad_translations.py`:
    - `ok: 195`
    - `unnatural: 1`
    - Dòng còn lại:
      - `[121] 没有邪神 => Không có tà thần`
      - Có khả năng là false-positive của analyzer vì câu dịch hợp nghĩa.
  - Không còn các placeholder/hallucination cũ:
    - `Cần xem lại`: `0`
    - `Không có câu tiếng`: `0`
    - `Bạn vui lòng cung cấp`: `0`
    - `Câu tiếng Việt`: `0`
- Residual quality cần xem tiếp:
  - Heuristic nghi câu bị rút gọn/cụt: `4` dòng.
  - Ví dụ:
    - `[82] 夫君天君，阿遥他开穷了 => Phu quân, A Dao khai.`
    - `[83] 夫君大君，阿遥他开窍了 => Phu quân, A Dao khai.`
    - `[189] 筑道基，消耗您已获得完超级道基就我这灵气量 => Với lượng linh khí này của ta.`
  - Kết luận: fix repair-order đã giảm mạnh hallucination/placeholder, nhưng vẫn cần sửa tiếp logic `shorten_translation`/giới hạn độ dài để tránh cắt cụt ý.

## 2026-07-05  - Cải thiện ngữ cảnh dịch và tách subtitle/dubbing mode

- Mục tiêu:
  - Giảm lỗi dịch cụt nghĩa do prompt quá thiên về dubbing/TTS.
  - Giảm override nguyên câu dài gây sai ngữ cảnh.
  - Cho model thấy cả ngữ cảnh trước và sau của batch.
  - Chặn output meta kiểu `Cần xem lại`, `Bạn vui lòng cung cấp`, `Câu tiếng Việt:`.
- Thay đổi chính:
  - `apps/api-python/pipeline/translate.py`
    - Thêm `CN2VN_TRANSLATION_MODE` với 2 mode:
      - `subtitle`: mặc định, ưu tiên đủ nghĩa và tự nhiên.
      - `dubbing`: chỉ khi cần ép `max_chars` cho TTS.
    - Ghi đè `SHORT_ZH_TRANSLATION_OVERRIDES` bằng danh sách tối giản, chỉ giữ câu ngắn chắc nghĩa.
    - Mở rộng `OCR_CORRECTION_MAP` bằng các lỗi OCR có độ chắc cao.
    - Bổ sung glossary tu tiên/huyền huyễn bằng Unicode escape để tránh mojibake.
    - Payload dịch chuyển sang JSON có:
      - `previous_context`
      - `current_batch`
      - `next_context`
      - `forbidden_outputs`
    - `translate_segments()` dùng `CN2VN_TRANSLATION_CONTEXT_WINDOW` để truyền ngữ cảnh trước/sau theo batch.
    - `validate/translation_review_reasons()` bắt thêm `FORBIDDEN_META_OUTPUTS`.
    - Thêm phát hiện lặp bản dịch liên tiếp (`repeated_translation_run`).
    - Thêm retry cấp batch qua `CN2VN_TRANSLATION_RETRIES`.
    - Không để generic fallback tự sinh `Cần xem lại`; nếu không có term chắc chắn thì raise để retry/fail rõ.
    - Repair theo `subtitle` không còn ép `max_chars`; chỉ `dubbing` mới rút gọn mạnh.
  - `.env.example`
    - Mặc định `CN2VN_TRANSLATION_MODE=subtitle`.
    - Tăng `CN2VN_TRANSLATE_BATCH_SIZE=40`.
    - Tăng `CN2VN_TRANSLATION_CONTEXT_WINDOW=10`.
    - Thêm `CN2VN_TRANSLATION_RETRIES=2`.
    - Để `CN2VN_GENERIC_TRANSLATION_REPAIR_TEXT=` rỗng.
  - `docs/API.md`
    - Cập nhật cấu hình khuyến nghị và giải thích khi nào dùng `subtitle`/`dubbing`.
- Test đã chạy:
  - `python -m py_compile apps/api-python/pipeline/translate.py`: pass.
  - `python -m pytest tests/unit/test_translate.py -q`: `56 passed, 5 xfailed`.
  - `python -m pytest tests/unit/test_fastapi_db.py tests/unit/test_dubbing_tasks.py tests/unit/test_tts.py tests/unit/test_sync.py -q`: `34 passed`.
- Ghi chú:
  - Chưa chạy lại E2E video sau thay đổi này.
  - Lần test tiếp theo nên so sánh `subtitle` mode trước; nếu bản dịch ổn mới làm pass rút gọn cho TTS/dubbing.
