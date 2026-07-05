# CN2VN Model Scores

Ghi điểm sau khi chạy `scripts/compare_translation_models.py` hoặc notebook Colab. Thang điểm 1-5.

| Ngày test | Model | Đúng nghĩa | Tự nhiên/dub | Thuật ngữ | Câu cụt | Lỗi kỹ thuật | Thời gian | Ghi chú |
|---|---|---:|---:|---:|---:|---|---:|---|
| 2026-07-01 | qwen2.5:7b | TBD | TBD | TBD | TBD | TBD | TBD | Chưa chấm |
| 2026-07-01 | qwen3:8b | TBD | TBD | TBD | TBD | TBD | TBD | Chưa chấm |
| 2026-07-01 | qwen3.6:35b-a3b | TBD | TBD | TBD | TBD | TBD | TBD | Chưa chấm |
| 2026-07-01 | gemma2:9b | TBD | TBD | TBD | TBD | TBD | TBD | Chưa chấm |

## Quy tắc chọn production

- Model chính: ưu tiên model có điểm `Đúng nghĩa` + `Thuật ngữ` cao nhất nhưng thời gian không quá chậm so với baseline `qwen2.5:7b`.
- Model repair: chọn model có chất lượng cao nhất và không rò `<think>`/JSON lỗi, kể cả chậm hơn model chính.
- Sau khi chọn xong, cập nhật:

```env
OLLAMA_MODEL=<model_chinh>
OLLAMA_REPAIR_MODEL=<model_repair>
OLLAMA_ESCALATION_MODEL=<model_repair_hoac_model_manh_hon>
```
