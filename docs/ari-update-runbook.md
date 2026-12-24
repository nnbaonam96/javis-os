# Ari: xử lý Javis không cập nhật

## Luồng hiện tại

Cron VPS (`/usr/local/bin/ari-build-dispatch`) gọi `ari-build.yml` trên `nnbaonam96/javis-os`, nhánh `ari-main` khi nguồn đổi (và tự dừng không spam khi đang có issue `ari-build-do` mở trên cùng SHA `ari-main`).
Workflow tách bản vá Ari vào module riêng (`server/ari_overrides.py`, `server/ari_house_grounding.py`, `server/ari_antigravity_turn.py`, móc tối thiểu ở `main.py` / `channels/api.py` / `antigravity_cli.py` / `chatbot_runtime.py`), tích hợp với commit `main` gốc đã chốt để giữ các xung đột đã xử lý, chạy 4 shard `tests/run.py` cô lập + `common`, rồi xuất image GHCR.
Test/build đỏ thì không xuất image; VPS giữ bản đang chạy.

## Chẩn đoán nhanh

1. `gh auth status`: tài khoản ghi fork là `nnbaonam96`.
2. `gh run list -R nnbaonam96/javis-os -L 5`.
3. Lưu log ra tệp thay vì đổ toàn bộ ra màn hình:
   `gh run view RUN_ID -R nnbaonam96/javis-os --log-failed > build-failed.log`.
   Tìm `FAIL`, `CHẠY LẠI MỘT MÌNH`, `error`, và tên bước lỗi.
4. Xung đột khi tích hợp nguồn gốc: giữ cả thay đổi gốc và ý nghĩa bản vá Ari.
   Test đỏ: kiểm tra test chạy riêng và CI gốc ở cùng upstream SHA.
   Build/push đỏ: xem log Docker/GHCR, không sửa test để vượt qua.
5. Nguồn từng đỏ được cache. Sau khi sửa, push tạo nguồn mới; nếu chỉ thử lại
   cùng nguồn dùng `gh workflow run ari-build.yml -R nnbaonam96/javis-os --ref ari-main -f force=true`.

## Những lỗi đã gặp và cách ngăn

- 09/11/2026: thiếu ignore `server/.auth_stamp.json`.
- 17/11/2026: thiếu ignore `server/turn_ledger.sqlite3`, khiến test an toàn đỏ,
  image không được xuất bản và VPS dừng ở 0.576.0. Đã lên 0.584.0, run 44104905423 xanh.
- 14/12/2026: bản gốc 0.728.1 tới 0.732.2 thêm dòng sát móc Ari ở `chatbot_runtime.py`, `mcp_catalog.py`,
  `mcp_hub.py`; VPS dừng ở 0.726.0, nút Cập nhật báo "Watchtower chưa thấy image mới". Đã gộp bản gốc vào `ari-main`
  và dời hai móc đầu ra chỗ bản gốc ít sửa. `mcp_hub.py` vẫn phải sửa đúng dòng `connector = ...`, nên còn có thể va.
- 17/12/2026: bản gốc 0.756 tới 0.758 (#2372) tự gom tin của một người trong nhóm Zalo, va với `ari_zalo_batching`; VPS dừng ở 0.755.0.
  Giữ cả hai. Riêng COO không dùng phần "bỏ câu đang soạn, gộp tin mới" (`ari_keeps_group_turns`): chữ "ok" nhắn lúc COO đang soạn
  không được tính là duyệt bản nháp chưa ai thấy. Móc tìm tin gọi bot dời vào đầu `nhan_dien_goi`, trả các chú thích về nguyên văn gốc.
- 24/12/2026: bản gốc 0.791 dựng "bức tường giữa các bộ não" (`brain_wall.py`), va với HOME riêng của lượt trong
  `antigravity_cli.py`. Giữ cả hai: gọi `brain_wall.command` trước, tạo HOME lượt sau, để tường lỗi thì không sót HOME mang mã.
  Test chung nằm ở `test_agy_ma_luot.py` mục 4b (chỉ chạy trên Linux). Gộp xanh chưa đủ: tường còn chặn việc nền đọc hoặc ghi bộ
  não khác, đọc `chatbot-logs` và `customer_conversations.sqlite3`. Nút "cho đọc chung" chỉ mở quyền đọc bộ não, không mở ghi, không
  mở hai kho đó. Giữ khóa mặc định của bản gốc. Trước khi push, sao lưu lịch và thử từng lịch với khóa bật.
  Phương án đã duyệt 24/12/2026: tạm dừng 6 lịch cần nguồn bị khoá (đồng bộ thẻ 06:30, Ri báo chủ, canh tin Ari Pay,
  Hộp thư Meta ngày và tuần, rà bot thứ Sáu); COO rà hội thoại, CSO tuần và tháng chạy tiếp, bỏ nguồn bị khoá và ghi "thiếu nguồn",
  không tính thành 0. Không chuyển lịch 06:30 sang CMA Public. Bật lại khi bot khách đã chuyển về CMA hoặc có công cụ chính chủ.
  Mọi tệp `*.db`, `*.sqlite3` nằm ngay trong kho state đều bị khoá, gồm cả `webhook_events.sqlite3`. inbox_find không thấy
  tài khoản gắn với bộ não khác. Cách thử: container `--network none`, volume overlay trên dữ liệu thật, chạy script khi khoá tắt rồi bật.
- Không sửa chú thích của bản gốc: chú thích cũng gây xung đột. Giải thích của Ari viết cạnh hàm Ari.
- Khi đặt móc mới: tránh danh sách gán `cfg["_..."]` và dòng `def classify`; chèn giữa hai dòng cũ lâu không đổi.
- Issue đỏ nêu tên file xung đột và chỉ nhắc lại khi danh sách file đổi.
- SQLite vận hành ngay dưới `server/` được loại bằng `server/*.sqlite3*` ở Git
  và Docker, gồm WAL/SHM. Không dùng quy tắc rộng cho mọi JSON hoặc mọi thư mục.
- `test_ignore_files.py` chạy riêng trước và sau toàn bộ test, tránh kiểm tra trạng thái
  Git trong lúc test khác đang ghi; lỗi đã có sẵn được phát hiện trước bộ test dài.
- Bước import main dùng `JAVIS_STATE_DIR` tạm ngoài checkout.
- Chưa ép toàn bộ test dùng state dir mới: nhiều test có giả định riêng về đường dẫn.
  Nếu tách tiếp, phải kiểm chứng toàn bộ suite; không xoá artifact trước kiểm tra để che lỗi.

## Xác nhận sau sửa

- `python tests/python/test_ignore_files.py` và `git diff --check`.
- Bản mới phải qua đầy đủ test và build; không bỏ chốt để cập nhật nhanh.
- Khi image đã xuất bản, trên VPS chạy:
  `ssh javis 'cd /docker/javis-os && docker compose pull javis && docker compose up -d javis'`.
- Xác nhận `/app/VERSION`, container healthy, và `https://javis.callmeari.vn` trả HTTP 200.
- Nếu phát hành gây lỗi, chọn image tag phiên bản trước; không xoá volume dữ liệu.

Issue `ari-build-do` được workflow mở khi đỏ và đóng khi có image xanh.
Issue đóng chỉ chứng minh image đã xuất bản; vẫn cần kiểm tra VPS đã nhận bản mới.
