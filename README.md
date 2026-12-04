# Shopee Affiliate AI Studio (Windows `.exe`)

Ứng dụng desktop chạy trên Windows giúp bạn **sản xuất video dọc 9:16 bằng AI** và **quản lý / phân phối link Shopee Affiliate** bài bản cho **Facebook, Fanpage Reels & TikTok**.

## Tính năng chính

1. **Kho Sản Phẩm & Quản Lý Mã `#XX`**
   - Lưu danh sách sản phẩm, giá sale, giá gốc, nỗi đau khách hàng, điểm nổi bật, ảnh sản phẩm thật và link Shopee Affiliate của bạn.
   - Tự động đánh mã `#01`, `#02`, `#03`... để gắn lên video và đồng bộ với trang Bio Link.

2. **Xưởng Tạo Video AI 9:16 (1080×1920 MP4)**
   - **Tự động viết kịch bản 4 cảnh** theo công thức chuyển đổi cao (*Kể chuyện nỗi đau → Tình huống → Giải pháp thẻ sản phẩm thật → CTA tìm mã `#XX`*). Hỗ trợ **Gemini 4 Hydrogen** (khi nhập Gemini API Key) hoặc **Bộ sinh kịch bản thông minh miễn phí offline**.
   - **Tạo ảnh AI cho từng cảnh**: hỗ trợ **Gemini Nano Banana 2.1** (9:16), **Pollinations AI miễn phí** (không cần API key), và **Studio Graphic offline**.
   - **Lồng Thẻ Sản Phẩm Shopee thật** ở cảnh chốt đơn (ảnh thật + giá + mã `#XX` + CTA) để tránh lỗi ảnh AI khác hàng thật.
   - **Giọng đọc tiếng Việt AI miễn phí** (`edge-tts`: Hoài My / Nam Minh) kèm **phụ đề highlight từng chữ (karaoke)**, hiệu ứng chuyển động mượt (Ken Burns) và **nhạc nền tự sinh sạch bản quyền**.

3. **Trang Web Bio Link (Mini Shop KOC) + Bộ Đăng Bài FB & TikTok**
   - Tự động xuất trang web Bio Link tĩnh tại `studio_data/output/bio-site/index.html` có ô tìm nhanh theo mã `#01`, lọc danh mục và nút mua thẳng Shopee — dễ dàng đưa miễn phí lên **GitHub Pages** hoặc **Cloudflare Pages**.
   - Tự sinh sẵn **Caption Facebook Reels (không chứa link để tránh bóp tương tác)** + **Bình luận ghim chứa link Shopee** + **Bài Review Facebook** + **Caption TikTok**.
   - Hỗ trợ **Đăng Video + Tự thả Bình luận chứa link Shopee lên Facebook Fanpage** qua **Meta Graph API** chính chủ (tùy chọn).

---

## Cách dùng nhanh bản `.exe`

1. Tải file **`ShopeeAffStudio.exe`** ở mục **[Releases](../../releases)** của kho GitHub này.
2. Đảm bảo máy Windows đã có **FFmpeg** (nếu chưa có, mở PowerShell chạy `winget install Gyan.FFmpeg` rồi mở lại app, hoặc đặt `ffmpeg.exe` cùng thư mục với `ShopeeAffStudio.exe`).
3. Nháy đúp **`ShopeeAffStudio.exe`** → giao diện Studio sẽ tự động mở trên trình duyệt (`http://127.0.0.1:8788`).
4. Dữ liệu, ảnh, video MP4 xuất ra và trang Bio Link được lưu gọn trong thư mục **`studio_data/`** nằm ngay cạnh file `.exe`.

## Chạy từ mã nguồn (Python 3.11+)

```powershell
pip install -r requirements.txt
python app.py
```

## Tự đóng gói lại thành `.exe`

```powershell
python build_exe.py
```
File thành phẩm sẽ nằm tại `dist/ShopeeAffStudio.exe`.
