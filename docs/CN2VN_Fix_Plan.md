# CN2VN — Fix Plan (dựa trên Test Error Report 2026-06-16)

> File này dùng để giao trực tiếp cho Claude Code / Codex thực hiện fix theo đúng thứ tự.
> Không sửa logic nghiệp vụ đã đúng — chỉ fix hạ tầng, port, lint, và 3 lỗi type-safety thật.
> Đọc toàn bộ file trước khi bắt đầu, làm đúng thứ tự từ FIX 1 đến FIX 6.

---

## Bối cảnh

Test run ngày 2026-06-16 trên `C:\Users\ACER\Desktop\CN2VN` cho kết quả:
- Python: 73 test PASS
- API Node: 11 test PASS, build PASS
- Frontend: build PASS
- **Nhưng:** không service nào còn sống sau khi build/test xong, Redis không chạy, lint fail ở cả 2 nơi.

Kết luận: **logic code đúng**, vấn đề là **runtime orchestration** chưa ổn định. Đây là root cause khiến pipeline "trông như không hoạt động" — job tạo ra nhưng Celery không có Redis để nhận, nên đứng mãi ở `pending`.

---

## FIX 1 — Redis không chạy → Celery không nhận được job (CRITICAL)

### Triệu chứng
```
celery_broker_available() → (False, 'redis_unavailable: Timeout connecting to server')
redis-server: The term 'redis-server' is not recognized...
```

### Nguyên nhân
Windows không có `redis-server` trong PATH. `.env.example` mặc định trỏ tới `redis://localhost:6379` nhưng không có gì chạy ở đó.

### Cách fix
Dùng Redis qua Docker — không cần cài Redis native trên Windows.

```powershell
cd C:\Users\ACER\Desktop\CN2VN
docker compose up -d redis postgres minio
docker compose ps
```

Verify Redis sống:
```powershell
docker compose exec redis redis-cli ping
# Phải trả về: PONG
```

### Việc cần làm trong code
- [ ] Đảm bảo `docker-compose.yml` có service `redis` với port map `6379:6379`
- [ ] Xóa các file SQLite broker fallback đang tồn tại không kiểm soát:
  - `apps/api-python/celery-broker.sqlite`
  - `apps/api-python/celery-results.sqlite`
- [ ] Không dùng SQLite broker làm default — chỉ Redis, để khớp với thiết kế gốc

---

## FIX 2 — Không có lệnh duy nhất để start toàn bộ stack (CRITICAL)

### Triệu chứng
```
frontend_jobs=ERROR Unable to connect to the remote server
gateway=ERROR Unable to connect to the remote server
python_stream=ERROR Unable to connect to the remote server
No listeners found on expected ports: 3001, 3002, 8001, 6379
```

### Nguyên nhân
Service được start bằng tay từng cái một, không đồng bộ, dễ quên hoặc bị tắt khi terminal đóng.

### Cách fix
Tạo script orchestration duy nhất. Tạo file `dev-start.ps1` ở root project:

```powershell
# dev-start.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

# Port canonical — PHẢI khớp với .env (xem FIX 3)
$FRONTEND_PORT = 3001
$GATEWAY_PORT  = 3000
$PYTHON_PORT   = 8000

Write-Host "[1/5] Starting Redis + Postgres + MinIO..." -ForegroundColor Cyan
docker compose up -d redis postgres minio
Start-Sleep -Seconds 3
$redisCheck = docker compose exec -T redis redis-cli ping 2>&1
if ($redisCheck -notmatch "PONG") {
    Write-Host "REDIS KHONG SAN SANG. Dung lai." -ForegroundColor Red
    exit 1
}
Write-Host "Redis: OK" -ForegroundColor Green

Write-Host "[2/5] Starting Python API..." -ForegroundColor Cyan
Start-Job -Name "python-api" -ScriptBlock {
    param($root, $port)
    Set-Location (Join-Path $root "apps\api-python")
    uvicorn main:app --host 0.0.0.0 --port $port
} -ArgumentList $root, $PYTHON_PORT

Write-Host "[3/5] Starting Celery worker..." -ForegroundColor Cyan
Start-Job -Name "celery-worker" -ScriptBlock {
    param($root)
    Set-Location (Join-Path $root "apps\api-python")
    celery -A worker worker --loglevel=info --pool=solo
} -ArgumentList $root

Write-Host "[4/5] Starting NestJS gateway..." -ForegroundColor Cyan
Start-Job -Name "nest-gateway" -ScriptBlock {
    param($root, $port)
    Set-Location (Join-Path $root "apps\api-node")
    $env:PORT = $port
    npm run start:dev
} -ArgumentList $root, $GATEWAY_PORT

Write-Host "[5/5] Starting Next.js frontend..." -ForegroundColor Cyan
Start-Job -Name "frontend" -ScriptBlock {
    param($root, $port)
    Set-Location (Join-Path $root "apps\frontend")
    $env:PORT = $port
    npm run dev
} -ArgumentList $root, $FRONTEND_PORT

Start-Sleep -Seconds 15

Write-Host "`n=== Healthcheck ===" -ForegroundColor Cyan
function Test-Port($port, $name) {
    $r = Test-NetConnection -ComputerName localhost -Port $port -WarningAction SilentlyContinue
    $status = if ($r.TcpTestSucceeded) { "UP" } else { "DOWN" }
    $color = if ($r.TcpTestSucceeded) { "Green" } else { "Red" }
    Write-Host "  [$name] port $port — $status" -ForegroundColor $color
}
Test-Port 6379 "Redis"
Test-Port $PYTHON_PORT "Python API"
Test-Port $GATEWAY_PORT "Gateway"
Test-Port $FRONTEND_PORT "Frontend"

Write-Host "`nGiu terminal nay mo. Xem log: Receive-Job -Name <name> -Keep" -ForegroundColor Yellow
Write-Host "Dung tat ca: .\dev-stop.ps1" -ForegroundColor Yellow

while ($true) {
    Start-Sleep -Seconds 5
    Get-Job | Where-Object { $_.State -eq "Failed" } | ForEach-Object {
        Write-Host "JOB FAILED: $($_.Name)" -ForegroundColor Red
        Receive-Job -Job $_ -Keep
    }
}
```

Tạo file `dev-stop.ps1`:

```powershell
# dev-stop.ps1
Get-Job | Stop-Job
Get-Job | Remove-Job -Force
docker compose stop redis postgres minio
Write-Host "Stopped all services." -ForegroundColor Green
```

### Việc cần làm trong code
- [ ] Thêm `dev-start.ps1` và `dev-stop.ps1` vào root project
- [ ] Thêm healthcheck endpoint `GET /health` ở cả Python API và NestJS gateway nếu chưa có
- [ ] Document 2 script này trong README.md, mục Quick Start

---

## FIX 3 — Port không đồng bộ giữa .env.example và runtime thực tế (HIGH)

### Triệu chứng
```
.env.example:        API_NODE_PORT=3000, API_PYTHON_PORT=8000, FRONTEND_PORT=3001
Runtime thực tế:      gateway=3002, python=8001, frontend=3001
```

### Nguyên nhân
Port 3000/8000 từng bị "stuck" (có thể do process cũ chưa kill), nên đã đổi sang 3002/8001 mà không update lại `.env.example` và các config phía frontend.

### Cách fix — chọn canonical port và áp dụng nhất quán

Quyết định: dùng **3000 / 8000 / 3001** theo đúng `.env.example` gốc (vì đây là convention chuẩn, dễ nhớ hơn).

Trước khi chạy lại, giải phóng port cũ:
```powershell
netstat -ano | findstr :3000
taskkill /PID <PID_TỪ_DÒNG_TRÊN> /F

netstat -ano | findstr :8000
taskkill /PID <PID_TỪ_DÒNG_TRÊN> /F
```

### Việc cần làm trong code
- [ ] Xác nhận `.env` và `.env.example` đều dùng `API_NODE_PORT=3000`, `API_PYTHON_PORT=8000`, `FRONTEND_PORT=3001`
- [ ] Kiểm tra `apps/frontend/.env.local` — biến `NEXT_PUBLIC_API_URL` phải trỏ đúng `http://localhost:3000`
- [ ] Kiểm tra `apps/api-node/src/main.ts` — port đọc từ `process.env.PORT ?? process.env.API_NODE_PORT ?? 3000`, không hardcode số khác
- [ ] Kiểm tra `apps/api-python/main.py` — không hardcode port, để `dev-start.ps1` truyền vào qua `--port`
- [ ] Grep toàn repo tìm port hardcode còn sót:
  ```powershell
  Select-String -Path "apps\**\*.ts","apps\**\*.tsx","apps\**\*.py" -Pattern "3002|8001" -Exclude node_modules
  ```
  Sửa hết các chỗ tìm được về port canonical.

---

## FIX 4 — 3 lỗi TypeScript type-safety thật (không phải style) (HIGH)

> Đây là 3 lỗi DUY NHẤT trong số 45 lỗi lint ở api-node thực sự ảnh hưởng đến độ an toàn code — còn lại 42 lỗi chỉ là Prettier formatting, fix bằng auto-fix ở FIX 5.

### Lỗi 4.1 — `src/main.ts` dòng 12 — floating promise

```typescript
// SAI — hiện tại
bootstrap();

// ĐÚNG
bootstrap().catch((err) => {
  console.error('Failed to start application:', err);
  process.exit(1);
});
```

### Lỗi 4.2 — `src/ws/jobs.gateway.ts` dòng 34 — unsafe `any.message`

```typescript
// SAI — hiện tại (err có type any)
logger.warn(`Redis error: ${err.message}`);

// ĐÚNG
logger.warn(`Redis error: ${err instanceof Error ? err.message : String(err)}`);
```

### Lỗi 4.3 — Unnecessary type assertion ở 2 nơi

File `src/auth/auth.module.ts` dòng 21 và `src/ws/jobs.gateway.ts` dòng 40:
- Tìm các đoạn có dạng `as JwtSignOptions['expiresIn']` hoặc tương tự
- Nếu TypeScript compiler đã infer đúng type, xóa `as ...` đi
- Verify bằng: `npx tsc --noEmit` sau khi xóa — không có lỗi type mới xuất hiện

### Việc cần làm trong code
- [ ] Sửa đúng 3 chỗ trên — không sửa thêm gì khác ở các file này
- [ ] Chạy `npx eslint "src/**/*.ts"` sau khi sửa — 3 lỗi này phải biến mất khỏi list
- [ ] Chạy `npm test -- --runInBand` — đảm bảo không phá test đang PASS

---

## FIX 5 — Lint formatting (42 lỗi Prettier ở api-node, toàn bộ lint ở frontend) (HIGH)

### 5.1 — Auto-fix 42 lỗi Prettier ở api-node

```powershell
cd apps/api-node
npx eslint "src/**/*.ts" --fix
npx prettier --write "src/**/*.ts"
npm test -- --runInBand   # confirm vẫn PASS
npm run build              # confirm vẫn PASS
```

### 5.2 — Fix ESLint config mismatch ở frontend

Nguyên nhân: `eslint.config.mjs` dùng cú pháp ESLint 9 (`import { defineConfig } from "eslint/config"`) nhưng `package.json` cài ESLint 8.57.1 — subpath `eslint/config` không tồn tại ở v8.

Chọn 1 trong 2 cách:

**Cách A — Upgrade lên ESLint 9 (khuyến nghị nếu Next.js project hỗ trợ):**
```powershell
cd apps/frontend
npm install eslint@^9 eslint-config-next@^15 --save-dev
npm run lint
```

**Cách B — Giữ ESLint 8, dùng legacy config:**
```powershell
cd apps/frontend
Remove-Item eslint.config.mjs
```
Tạo file `.eslintrc.json`:
```json
{
  "extends": "next/core-web-vitals"
}
```

### 5.3 — Tách script lint khỏi auto-fix (best practice cho CI)

Trong `package.json` của cả 2 project, đổi:
```json
// SAI — không nên auto-fix khi chạy lint thông thường
"lint": "eslint --fix"

// ĐÚNG — 2 script riêng
"lint": "eslint .",
"lint:fix": "eslint . --fix"
```

### Việc cần làm trong code
- [ ] Chạy auto-fix ở api-node, verify test vẫn PASS
- [ ] Fix ESLint config ở frontend (chọn cách A hoặc B)
- [ ] Đổi `package.json` lint script ở cả 2 project
- [ ] Chạy lại `npm run lint` ở cả 2 nơi — phải PASS hoặc chỉ còn warning, không còn error

---

## FIX 6 — Dọn artifact rác + .gitignore (LOW, làm sau cùng)

### Việc cần làm trong code
- [ ] Thêm vào `.gitignore` ở root:
```gitignore
# Celery local broker (không nên tồn tại nếu dùng Redis đúng cách)
apps/api-python/celery-broker.sqlite
apps/api-python/celery-results.sqlite

# Test/runtime generated storage
apps/api-python/storage/test-report-download/
apps/api-python/storage/smoke-download/
storage/manual-bilibili-test/

# Logs
logs/
*.log

# Local runtime
.runtime/
tmp/
```
- [ ] Xóa các file/folder rác đã tồn tại:
```powershell
Remove-Item apps\api-python\celery-broker.sqlite -ErrorAction SilentlyContinue
Remove-Item apps\api-python\celery-results.sqlite -ErrorAction SilentlyContinue
Remove-Item apps\api-python\storage\test-report-download -Recurse -ErrorAction SilentlyContinue
Remove-Item apps\api-python\storage\smoke-download -Recurse -ErrorAction SilentlyContinue
```
- [ ] Commit `.gitignore` mới

---

## Việc CHƯA fix trong file này — cần test riêng sau

Đây không phải bug — chỉ là chưa được verify với dữ liệu thật:

1. **Real Bilibili download** — chưa test với URL Bilibili thật + cookie thật. Cần làm:
   ```powershell
   cd apps\api-python
   python -c "
   from pathlib import Path
   from pipeline.download import download_video
   download_video('URL_BILIBILI_THAT', Path('storage/manual-bilibili-test'))
   "
   ```
   Nếu video cần login, set `BILIBILI_COOKIE_FILE` hoặc `BILIBILI_COOKIES_FROM_BROWSER=chrome` trong `.env`.

2. **Full E2E job thật** — từ URL Bilibili qua ASR → dịch → TTS → transform → output, chưa chạy full lần nào với data thật (chỉ có synthetic test fixture).

3. **Source Agent / Discover page** — hiện tại `/sources/search` trả về rỗng vì không có discovery backend thật, đây là thiết kế đúng (không fake URL), nhưng UI cần ghi rõ "chưa khả dụng" để không gây hiểu lầm.

4. **Live YouTube upload** — chưa test vì cần OAuth credentials thật.

---

## Thứ tự thực hiện tổng hợp

```
FIX 1 (Redis qua Docker)
   ↓
FIX 2 (dev-start.ps1 / dev-stop.ps1)
   ↓
FIX 3 (đồng bộ port .env)
   ↓
chạy .\dev-start.ps1 → verify 4 port đều UP
   ↓
tạo 1 job thử qua dashboard → verify Celery nhận và xử lý được
   ↓
FIX 4 (3 lỗi type-safety thật)
   ↓
FIX 5 (lint formatting)
   ↓
FIX 6 (.gitignore + dọn rác)
   ↓
Test riêng: Bilibili thật + cookie (mục "Việc CHƯA fix")
```
