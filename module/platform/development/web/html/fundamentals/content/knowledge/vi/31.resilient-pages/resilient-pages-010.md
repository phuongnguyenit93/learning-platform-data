# Đảm bảo nội dung dự phòng không trở thành thông tin lỗi thời hoặc mâu thuẫn

Hãy tưởng tượng trang đăng ký khóa HTML hiển thị lời nhắn: **“Lớp còn 8 chỗ, đăng ký ngay!”**. Câu này được viết sẵn trong HTML làm nội dung dự phòng cho phần hiển thị số chỗ còn lại từ API. Một ngày sau, lớp đã đầy, nhưng khi JavaScript lỗi hoặc mạng chậm, người học vẫn thấy “còn 8 chỗ”. Trang **không bị trắng**, song lại cung cấp thông tin **sai**.

Một trang **chịu lỗi** (*resilient page*) không chỉ là trang “vẫn có chữ” khi CSS, JavaScript, ảnh hoặc mạng thất bại. Nội dung còn lại phải **đúng ngữ nghĩa, có thể sử dụng và không mâu thuẫn với sự thật đã biết**. Một thông báo dự phòng có thể hữu ích lúc đầu nhưng sẽ gây hại nếu được để nguyên quá lâu, không ghi nguồn/thời điểm, hoặc được trình bày như thông tin trực tiếp.

Ví dụ dự phòng phù hợp hơn:

```html
<section aria-labelledby="tinh-trang-lop">
  <h2 id="tinh-trang-lop">Tình trạng lớp học</h2>
  <p>
    Chưa xác minh được số chỗ còn lại.
    Hãy kiểm tra thông tin mới nhất trước khi đăng ký.
  </p>
  <a href="/khoa-hoc/html/dang-ky">Xem trang đăng ký</a>
</section>
```

Câu này **không bịa ra số chỗ**, vẫn cho người dùng biết mục đích của vùng nội dung và có đường tiếp tục bằng liên kết thật. Nếu trang đăng ký cũng dựa vào dữ liệu động, máy chủ vẫn phải kiểm tra chỗ còn trống khi xử lý yêu cầu; không được coi một dòng chữ dự phòng là nguồn quyết định cuối cùng.

Bài thuộc chương **Trang chịu lỗi** của module **WEB_HTML**. Mục tiêu của module là viết tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận, hiểu quá trình trình duyệt phân tích HTML, tạo DOM và tải tài nguyên để trang vẫn dùng được khi **mạng chậm, tài nguyên thiếu hoặc mã tương tác gặp lỗi**.

Sau bài học, bạn có thể:

1. Phân biệt nội dung dự phòng **ổn định**, **có thể lỗi thời**, **không xác minh được** và **mâu thuẫn**.
2. Quyết định dữ liệu nào có thể ghi sẵn trong HTML, dữ liệu nào phải kèm nguồn và mốc xác minh.
3. Thiết kế vùng dự phòng khi CSS, JS, ảnh, media, API hoặc mạng thất bại.
4. Đồng bộ thông tin trong DOM, trạng thái ARIA và dữ liệu đang có mà không tuyên bố quá mức.
5. Hiểu vai trò của cache, service worker, phiên bản nội dung và quy trình vô hiệu hóa dữ liệu cũ.
6. Viết mẫu nâng cấp có thể thất bại an toàn, bao gồm trạng thái **đang kiểm tra / đã xác minh / đã cũ / không thể kiểm tra**.
7. Kiểm thử trang trong nhiều tình huống lỗi để phát hiện nội dung sai, cũ, lặp hoặc trái ngược nhau.

## 1. Trang chịu lỗi không đồng nghĩa “giữ bất kỳ nội dung nào”

Có ba mức độ kết quả khi một tài nguyên bị lỗi:

| Mức | Ví dụ | Đánh giá |
| --- | --- | --- |
| Trang trống | JS lỗi, nội dung chính nằm hết trong `<div id="app">` rỗng. | Không đáp ứng nhu cầu đọc nội dung. |
| Có nội dung nhưng sai | HTML ghi “Còn 8 chỗ”, trong khi dữ liệu hiện tại khác. | Có thể nguy hiểm hơn trang trống vì người dùng ra quyết định sai. |
| Có nội dung đúng phạm vi | HTML ghi “Tình trạng chỗ cần được xác minh; xem đăng ký”. | Dễ hiểu, không khẳng định dữ liệu chưa biết. |

**Tính chịu lỗi** gồm cả ba khía cạnh:

- **Khả dụng:** người dùng vẫn đọc, điều hướng, hiểu cách tiếp tục.
- **Chính xác:** nội dung không vượt quá thông tin đã được xác minh.
- **Nhất quán:** những chỗ cùng nói về một sự thật không mâu thuẫn với nhau.

Một dự phòng hiển thị đẹp nhưng nói sai giá, lịch học, kết quả xử lý thanh toán hoặc trạng thái hệ thống **không phải dự phòng tốt**.

## 2. Phân loại thông tin trước khi viết fallback

Không phải mọi nội dung đều lỗi thời với tốc độ giống nhau.

| Loại thông tin | Ví dụ | Chiến lược dự phòng phù hợp |
| --- | --- | --- |
| Kiến thức tương đối ổn định | `<label>` liên kết với input, ý nghĩa `alt`. | Render trực tiếp bằng HTML ngữ nghĩa. |
| Nội dung học có phiên bản | Hướng dẫn API hoặc tiêu chuẩn được cập nhật định kỳ. | Gắn phiên bản/ngày biên tập; có quy trình rà soát nội dung. |
| Dữ liệu thay đổi theo thời gian | Số chỗ, lịch lớp, giá, hạn đăng ký. | Cần nguồn và mốc xác minh; không ghi số cứng như dữ liệu trực tiếp. |
| Dữ liệu gần thời gian thực | Tình trạng dịch vụ, hàng đợi, số lượng còn. | Nêu rõ “theo lần kiểm tra lúc …”; xử lý khi hết thời hạn tin cậy. |
| Kết quả nghiệp vụ cá nhân | Đã thanh toán, đã nộp form, đã đặt chỗ. | Chỉ xác nhận sau phản hồi đáng tin từ máy chủ. |
| Nội dung media | Video bài giảng, biểu đồ, ảnh minh họa. | Có `alt`, caption, transcript hoặc bản chữ tương đương. |
| Thông tin điều hướng | Liên kết đến bài tiếp theo. | Dùng `<a href>` thật; kiểm tra đích vẫn tồn tại và đúng. |

Một lời giải thích HTML như “`<button>` được dùng cho hành động” thường **có thể xuất bản sẵn**. Một lời chào như “Mở đăng ký đến 17:00 hôm nay” **phải có dữ kiện thời gian, múi giờ và cơ chế cập nhật**.

### Hỏi bốn câu trước khi viết

1. Nội dung này lấy từ nguồn nào?
2. Nó có thể thay đổi sau bao lâu?
3. Khi không truy cập được nguồn, điều gì vẫn biết chắc là đúng?
4. Người dùng có thể bị ảnh hưởng thế nào nếu tin nhầm một bản cũ?

Đối với thông tin có tác động lớn, câu trả lời tốt đôi khi là **không hiển thị con số cũ**, mà chuyển thành thông báo “chưa xác minh được”.

## 3. Dự phòng ổn định khác dự phòng tạm thời

Ví dụ **ổn định**:

```html
<main>
  <h1>Học biểu mẫu HTML</h1>
  <p>
    Một biểu mẫu dùng các điều khiển có nhãn và
    có thể gửi dữ liệu qua cơ chế HTML gốc.
  </p>
</main>
```

Nội dung này không phụ thuộc API hay thời gian mở lớp.

Ví dụ **tạm thời**:

```html
<p>Các lớp đang mở đăng ký: 3.</p>
```

Con số `3` có thể sai chỉ sau một lần cập nhật. Nếu đây là dữ liệu động, không nên để nó như một lời khẳng định vô điều kiện trong tài liệu HTML dự phòng.

Cách thay:

```html
<section aria-labelledby="lop-dang-mo">
  <h2 id="lop-dang-mo">Các lớp đang mở đăng ký</h2>
  <p>
    Danh sách cần được xác minh trước khi đặt chỗ.
  </p>
  <a href="/lop-hoc">Xem danh sách lớp</a>
</section>
```

**Dự phòng ổn định không đồng nghĩa chung chung vô ích.** Nó phải truyền đạt đúng mục đích nội dung, cung cấp hướng đi tiếp theo và không đánh lừa rằng dữ liệu mới nhất đã có.

## 4. Ba dạng sai: lỗi thời, không xác minh, mâu thuẫn

Phân biệt:

**Lỗi thời (*stale*):** dữ liệu đã được xác minh **trong quá khứ** nhưng đã vượt ngưỡng tươi mới do ứng dụng đặt ra.

**Không xác minh được (*unverified/unavailable*):** hiện không có cơ sở đủ tin cậy để khẳng định dữ liệu, có thể vì API lỗi, thiếu timestamp, thiếu nguồn hoặc dữ liệu sai cấu trúc.

**Mâu thuẫn (*contradictory*):** hai nơi trong cùng giao diện hoặc hai cơ chế trạng thái đưa ra những thông điệp không tương thích.

Ví dụ:

```text
Tiêu đề: Còn chỗ
Nhãn nút: Đăng ký ngay
Thông báo: Lớp đã đầy
```

Ba dòng trên có thể cùng đúng trong **những thời điểm khác nhau**, nhưng nếu hiển thị đồng thời như trạng thái hiện tại của cùng lớp, người dùng không biết tin nguồn nào.

Một lỗi khác:

```text
Trạng thái nhìn thấy: Đang tải lại…
Thông báo screen reader: Đã cập nhật thành công.
```

Nếu API chưa phản hồi, thông báo truy cập đang **khẳng định sai kết quả**. Dự phòng phải đồng bộ không chỉ giữa các đoạn văn mà cả **ARIA và hành vi thực**.

## 5. Xác định “nguồn sự thật” cho nội dung thay đổi

Trước khi thêm JavaScript, nhóm phát triển cần xác định **nguồn có thẩm quyền** (*authoritative source*) cho từng dữ kiện.

Ví dụ trang đăng ký:

| Dữ kiện | Nguồn có thẩm quyền | Không nên coi là nguồn cuối |
| --- | --- | --- |
| Số chỗ còn | Hệ thống quản lý đăng ký trên máy chủ. | Số được ghi trong HTML vài ngày trước. |
| Hạn đăng ký | Cấu hình học phần trên máy chủ, có múi giờ. | Lời nhắc viết cứng trong CSS/JS cũ. |
| Trạng thái đơn đăng ký | Phản hồi xử lý của máy chủ. | Chữ “Đã đăng ký” đặt ngay sau click. |
| Bài hướng dẫn HTML | Nội dung biên tập đã được phê duyệt. | Lời giải tự suy từ tên API. |
| Ảnh minh họa | Tệp ảnh và mô tả đã kiểm tra. | Đường dẫn ảnh chưa tải thành công. |

Khi API tạm thời không trả lời, ứng dụng **không được tự tạo ra một sự thật mới**. Có thể giữ dữ liệu lần trước với nhãn “lần xác minh gần nhất”, nhưng không được thay nhãn bằng “hiện tại” nếu chưa kiểm tra lại.

Nếu dữ liệu có tính giao dịch, máy chủ phải kiểm tra **ngay lúc xử lý giao dịch**, bất kể trình duyệt đang hiển thị gì.

## 6. Mốc thời gian cần phân biệt: biên tập, xác minh, nhận

Ba timestamp thường bị gộp làm một:

- **`publishedAt` / `updatedAt` của nội dung:** thời điểm nội dung hoặc bản ghi được biên tập.
- **`verifiedAt` / `asOf` của dữ liệu:** thời điểm nguồn có thẩm quyền xác nhận trạng thái.
- **`receivedAt` ở trình duyệt:** thời điểm máy khách nhận phản hồi.

Chúng **không phải** ba tên khác nhau của một mốc.

Ví dụ:

```json
{
  "courseId": "html-intro",
  "remainingSeats": 2,
  "verifiedAt": "2026-03-10T09:30:00+07:00"
}
```

Giả sử trình duyệt nhận JSON lúc `09:45` cùng ngày. Dữ liệu nói về tình trạng được xác minh **lúc 09:30**, không phải tình trạng chắc chắn lúc 09:45. Chỉ vì request vừa hoàn tất không có nghĩa nội dung đã được xác minh ngay khi request xong.

Đối với thông tin nhạy cảm theo thời gian, giao diện nên viết:

> Theo lần xác minh lúc 09:30, lớp còn 2 chỗ. Vui lòng kiểm tra trước khi hoàn tất đăng ký.

Không nên viết:

> Hiện còn 2 chỗ, chắc chắn đăng ký được.

Đây là **dữ kiện giả định để học cách gắn mốc**, không phải thông tin về một lớp học có thật.

## 7. Gắn thời gian trong HTML bằng `<time datetime>`

Một câu thông báo có nguồn và mốc xác minh:

```html
<p>
  Theo lần kiểm tra lúc
  <time datetime="2026-03-10T09:30:00+07:00">
    09:30 ngày 10/03/2026 (UTC+07:00)
  </time>,
  lớp có 2 chỗ chưa được giữ.
</p>
```

Ưu điểm:

- Người nhìn màn hình có mốc rõ ràng.
- `datetime` chứa thời gian theo định dạng có thể xử lý.
- Người đọc biết đây là **dữ liệu ở thời điểm đã nêu**, không nhất thiết là trạng thái bây giờ.

**`<time>` không tự làm mới dữ liệu.** Nó chỉ đánh dấu thời gian; nếu số chỗ thay đổi, tác giả/ứng dụng phải cập nhật nội dung.

Tránh:

```html
<!-- Dễ trở thành sai khi tài liệu được giữ lâu -->
<p>Hôm nay chỉ còn 2 chỗ.</p>
```

Từ “hôm nay” thay đổi nghĩa theo ngày mở trang và múi giờ người dùng. Khi dữ kiện có thời hạn, hãy dùng mốc tuyệt đối, múi giờ phù hợp và câu diễn đạt có giới hạn.

## 8. “Dữ liệu mới” cần một quy tắc kiểm chứng

Không có ngưỡng tươi mới **áp dụng cho mọi loại dữ liệu**.

Ví dụ minh họa:

| Dữ liệu | Rủi ro thay đổi | Cách chọn ngưỡng |
| --- | --- | --- |
| Nội dung học HTML đã biên tập | Thường thay đổi chậm. | Theo phiên bản học liệu và lịch rà soát. |
| Lịch lớp trong tuần tới | Có thể thay đổi. | Theo chính sách đăng ký và thời điểm hiệu lực. |
| Số chỗ còn | Có thể thay đổi sau mỗi đăng ký. | Ngưỡng ngắn; vẫn cần xác nhận ở giao dịch. |
| Tình trạng hệ thống | Có thể thay đổi trong phút. | Nguồn trạng thái riêng và mốc xác minh rõ. |
| Kết quả thanh toán | Có tác động cao. | Xác nhận giao dịch từ máy chủ; không dựa vào cache cũ. |

Để minh họa mã, bài dùng **ngưỡng 5 phút** cho một trạng thái dịch vụ giả định. **Con số 5 phút chỉ là giả định của ví dụ**, không phải khuyến nghị cố định cho mọi website hoặc tiêu chuẩn web.

Mức tin cậy phải được quyết định theo nghiệp vụ. Dù dữ liệu còn trong ngưỡng, không gọi nó là **trực tiếp tuyệt đối** nếu chỉ biết rằng nguồn xác minh ở một thời điểm quá khứ.

## 9. Thiết kế trạng thái giao diện rõ ràng

Một vùng dữ liệu thay đổi có thể có các trạng thái:

| Trạng thái | Ý nghĩa | Thông điệp gợi ý |
| --- | --- | --- |
| Chưa có dữ liệu | Chưa xác minh được lần nào. | “Chưa có thông tin được xác minh.” |
| Đang kiểm tra | Request đang được thực hiện. | “Đang kiểm tra tình trạng…” |
| Đã nhận dữ liệu có mốc | Có dữ liệu hợp lệ và thời điểm xác minh. | “Theo lần xác minh lúc …, tình trạng là …”. |
| Dữ liệu đã cũ | Có bản ghi trước đây nhưng đã vượt ngưỡng. | “Thông tin dưới đây đã cũ; không dùng để quyết định.” |
| Không thể kiểm tra | Network/API hoặc dữ liệu lỗi. | “Không thể kiểm tra lúc này; thử lại hoặc dùng kênh chính thức.” |
| Đã gửi nhưng chưa xác nhận | Thao tác gửi đang chờ phản hồi. | “Đang xử lý, chưa thể xác nhận hoàn tất.” |
| Đã xác nhận | Máy chủ xác nhận thành công. | “Đăng ký đã được ghi nhận” kèm mã/mốc phù hợp. |

Không nên nhảy từ **đang kiểm tra** sang **đã thành công** chỉ vì đã bắt đầu request. Không nên nhảy từ **không thể kiểm tra** sang **còn chỗ** chỉ vì còn một số cũ trong local cache.

Một quy tắc tốt: **trạng thái hiển thị phải xuất phát từ trạng thái nghiệp vụ đã được kiểm chứng**, không được suy từ màu CSS hoặc sự kiện tải trang.

## 10. Viết HTML nền không tự khẳng định số liệu

Một trang có thể bắt đầu bằng nội dung luôn đúng trong trường hợp chưa có thông tin xác minh:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thông tin đăng ký lớp HTML</title>
</head>
<body>
  <main>
    <h1>Đăng ký lớp HTML</h1>

    <section aria-labelledby="status-title">
      <h2 id="status-title">Tình trạng đăng ký</h2>

      <p id="status-message" role="status">
        Chưa có thông tin tình trạng được xác minh tại thời điểm mở trang.
      </p>

      <p>
        Dữ liệu chỗ còn lại có thể thay đổi.
        Trang đăng ký sẽ kiểm tra điều kiện khi xử lý yêu cầu.
      </p>

      <a href="/dang-ky/html">Xem trang đăng ký</a>
    </section>
  </main>
</body>
</html>
```

Các đặc điểm:

- `<main>`, `<section>`, `<h1>`, `<h2>` tạo cấu trúc dễ hiểu.
- `aria-labelledby` đặt tên vùng theo heading hiện có.
- `role="status"` dành cho thông báo cập nhật không khẩn cấp nếu ứng dụng nâng cấp sau.
- Không có con số “còn chỗ” được ghi sẵn để có thể trở thành sai.
- Link `href` thật cho người dùng một đường tiếp tục.

**Giới hạn:** Nếu `/dang-ky/html` không được máy chủ phục vụ hoặc cũng không có phương án chịu lỗi, liên kết sẽ không giải quyết toàn bộ vấn đề. Dự phòng phải được kiểm tra **đầu cuối**, không chỉ ngay trong vùng nội dung.

## 11. Progressive enhancement: nội dung nền trước, JavaScript sau

**Progressive enhancement** là thiết kế bắt đầu từ HTML có chức năng/ngữ nghĩa cơ bản, rồi dùng CSS và JavaScript để tăng trải nghiệm.

Với dữ liệu thay đổi:

1. HTML nền nói điều **vẫn đúng khi chưa có dữ liệu**.
2. Script được tải và khởi tạo khi DOM sẵn sàng.
3. Script yêu cầu dữ liệu từ nguồn đã xác định.
4. Chỉ khi dữ liệu **hợp lệ, có nguồn và mốc xác minh**, script mới hiển thị nội dung tương ứng.
5. Khi request lỗi, giữ một trạng thái không xác minh được hoặc bản cũ có nhãn rõ.
6. Nếu script lỗi, nội dung HTML nền vẫn không nói sai.

Không dùng:

```html
<p id="seats">Còn 8 chỗ</p>
<script src="/js/fix-seats.js" defer></script>
```

rồi hy vọng script sẽ “sửa con số” trước khi người dùng thấy. **JS có thể không chạy**, chạy muộn hoặc nhận dữ liệu đã cũ, khiến nội dung dự phòng trở thành lời khẳng định sai.

Cách khác:

```html
<p id="seats">Chưa xác minh được số chỗ còn lại.</p>
<script src="/js/check-seats.js" defer></script>
```

Khi script thất bại, người dùng vẫn nhận đúng mức độ chắc chắn của thông tin.

## 12. `<noscript>` không bắt được mọi lỗi JavaScript

`<noscript>` có thể cung cấp nội dung khi **scripting không được bật/hỗ trợ** trong môi trường thích hợp:

```html
<noscript>
  <p>
    Trang này không tự cập nhật khi JavaScript bị tắt.
    Hãy mở trang đăng ký để kiểm tra tình trạng.
  </p>
</noscript>
```

Nhưng nó **không phải bộ xử lý lỗi JS tổng quát**.

Các trường hợp khác nhau:

| Tình huống | `<noscript>` có phải phương án chắc chắn? |
| --- | --- |
| Người dùng tắt scripting | Có thể hiển thị nội dung `noscript` theo quy tắc HTML. |
| JS đã bật nhưng file `app.js` trả 404 | **Không**: scripting vẫn được coi là bật. |
| JS đã bật nhưng có lỗi cú pháp | **Không**: `noscript` không tự xuất hiện vì script lỗi. |
| JS chạy nhưng `fetch()` bị timeout | **Không**: phải có xử lý lỗi của ứng dụng. |
| Một module import thất bại | **Không**: cần nội dung nền và xử lý lỗi thích hợp. |

Vì vậy, **nội dung dự phòng cốt lõi phải nằm trong HTML thông thường**, không chỉ trong `<noscript>`. `<noscript>` là **lời giải thích bổ sung** cho kịch bản scripting bị tắt.

## 13. CSS lỗi: đừng dùng pseudo-element làm nguồn sự thật

Một ví dụ rủi ro:

```css
.course-status::after {
  content: "Còn 8 chỗ";
}
```

Chuỗi này do CSS tạo ra. Nó không có mốc xác minh, có thể lỗi thời, và thông tin do CSS tạo không phải nền tảng đáng tin cậy để bảo đảm nội dung đọc được trong mọi công nghệ hỗ trợ.

Nếu CSS không tải, thông báo biến mất. Nếu CSS cũ nằm trong cache, số liệu có thể sai sau khi HTML đã cập nhật.

Cách tốt hơn:

```html
<p class="course-status">
  Số chỗ còn lại sẽ được xác minh khi đăng ký.
</p>
```

```css
.course-status {
  border-inline-start: 0.25rem solid currentColor;
  padding-inline-start: 0.75rem;
}
```

CSS chỉ làm nhiệm vụ **trình bày**, không chứa dữ kiện quyết định. Nội dung HTML vẫn có ý nghĩa nếu stylesheet bị chặn.

## 14. Ảnh lỗi: `alt` mô tả nội dung, không hứa dữ kiện cũ

Đối với sơ đồ tĩnh:

```html
<figure>
  <img
    src="/images/dom-tree.svg"
    alt="Sơ đồ DOM: Document chứa html; html chứa head và body."
    width="800"
    height="450"
  >
  <figcaption>Cấu trúc cơ bản của một tài liệu HTML.</figcaption>
</figure>
```

Nếu ảnh không tải, `alt` và `figcaption` vẫn giúp hiểu khái niệm.

Nhưng một biểu đồ chứa dữ liệu thay đổi không nên có `alt` kiểu:

```html
<!-- Có nguy cơ lỗi thời nếu chỉ là số chụp ở một thời điểm -->
<img src="/charts/seats.png" alt="Lớp đang còn 8 chỗ">
```

Nếu chart được cập nhật hằng giờ, còn `alt` trong HTML cache vẫn cũ, người dùng công nghệ hỗ trợ nhận một dữ kiện mâu thuẫn với ảnh hoặc dữ liệu thật.

Cách xử lý:

- Cập nhật ảnh **và** nội dung thay thế theo cùng phiên bản dữ liệu.
- Với biểu đồ quan trọng, cung cấp bảng hoặc mô tả **có mốc thời gian**.
- Nếu không có dữ liệu đáng tin cậy, thay lời khẳng định số bằng “Biểu đồ số chỗ theo lần xác minh gần nhất; cần kiểm tra dữ liệu hiện tại”.
- Không dùng `alt` mơ hồ như “image” nếu ảnh có nội dung cần hiểu.

## 15. Media lỗi: bản chép lời và phụ đề phải nhất quán

Một video có phụ đề:

```html
<section aria-labelledby="video-title">
  <h2 id="video-title">Hướng dẫn tạo biểu mẫu</h2>

  <video controls preload="metadata" width="720" height="405">
    <source src="/media/form-guide.mp4" type="video/mp4">
    <track
      kind="captions"
      src="/media/form-guide.vi.vtt"
      srclang="vi"
      label="Tiếng Việt"
      default
    >
    <p>Trình duyệt này không hỗ trợ phần tử video.</p>
  </video>

  <p>
    <a href="/tai-lieu/form-guide-transcript">
      Đọc bản chép lời hướng dẫn
    </a>.
  </p>
</section>
```

Điều quan trọng:

- Văn bản fallback **bên trong `<video>`** chủ yếu dành cho môi trường **không hỗ trợ phần tử video**; nó **không tự xuất hiện mỗi khi file video tải lỗi** trong trình duyệt đã hỗ trợ video.
- Vì thế, liên kết đến **bản chép lời đặt bên ngoài video** giúp người dùng có đường thay thế rõ hơn.
- Phụ đề `.vtt` và bản chép lời phải mô tả **cùng phiên bản nội dung** với video.
- Nếu video được thay mới nhưng phụ đề/transcript không cập nhật, nội dung dự phòng trở thành **mâu thuẫn hoặc lỗi thời**.
- Đích bản chép lời cũng cần tồn tại và dễ đọc khi media tải thất bại.

Với các video bài giảng có thay đổi đáng kể, đặt mã phiên bản hoặc ngày cập nhật cho cả video, phụ đề và transcript trong quy trình xuất bản.

## 16. Link dự phòng cần đúng đích và đúng mục đích

Một dự phòng có liên kết:

```html
<p>
  Nếu không xem được video, hãy
  <a href="/tai-lieu/form-guide-transcript">
    đọc bản chép lời hướng dẫn biểu mẫu
  </a>.
</p>
```

Chỉ hữu ích nếu:

- URL thực sự có tài liệu tương đương.
- Tiêu đề liên kết diễn tả đúng nội dung đích.
- Nội dung đích còn phù hợp với phiên bản video.
- Đích không yêu cầu JavaScript vừa bị lỗi mới truy cập được.
- Liên kết không vòng trở lại cùng trang lỗi mà không có cách giải quyết.

Một anti-pattern:

```html
<a href="#" onclick="openTranscript()">Đọc bản chép lời</a>
```

Nếu script lỗi, link chỉ tới `#` và không thực sự cung cấp bản chép lời. Dùng **`<a href>` thật** và chỉ thêm JS để cải thiện cách mở nội dung khi cần.

## 17. HTML biểu mẫu gốc phải có kết quả đáng tin cậy

Ví dụ:

```html
<form action="/dang-ky/html" method="post">
  <label for="email">Email liên hệ (bắt buộc)</label>
  <input
    id="email"
    name="email"
    type="email"
    autocomplete="email"
    required
  >

  <button type="submit">Gửi yêu cầu đăng ký</button>
</form>
```

Biểu mẫu này có khả năng gửi dữ liệu theo HTML gốc, miễn là **máy chủ thật sự hỗ trợ endpoint**. JavaScript có thể thêm kiểm tra hoặc thông báo, nhưng **không nên trở thành điều kiện duy nhất để gửi form thiết yếu** khi dịch vụ có thể hỗ trợ xử lý bằng máy chủ.

Tuy nhiên, không viết:

```html
<p id="success">Đăng ký thành công!</p>
```

làm fallback mặc định rồi chỉ ẩn nó bằng JavaScript. Nếu JS lỗi, trang **báo thành công giả**.

Thay bằng câu trung lập:

```html
<p id="submit-hint">
  Chỉ khi máy chủ xác nhận, yêu cầu đăng ký mới hoàn tất.
</p>
```

Nếu ứng dụng intercept form bằng JavaScript, cần xử lý rõ `pending`, `success`, `failure` và dữ liệu chưa gửi. Không coi thao tác click hoặc `submit` event là bằng chứng backend đã ghi nhận.

## 18. Không hứa gửi offline nếu chưa có cơ chế lưu đáng tin

Một trang có thể phát hiện lỗi mạng, nhưng **không có kết nối** không đồng nghĩa nó có thể gửi hoặc đồng bộ form về sau.

Sai:

```text
Bạn đang offline. Đăng ký đã được lưu và sẽ tự gửi.
```

nếu ứng dụng không có cơ chế queue/persistence và xác nhận rõ.

Phù hợp hơn:

```text
Không thể kết nối để gửi yêu cầu.
Dữ liệu hiện có chưa được máy chủ xác nhận.
Hãy kiểm tra kết nối và thử lại.
```

Nếu sản phẩm thật sự hỗ trợ **lưu nháp offline**, cần phân biệt:

- Đã lưu **cục bộ** trên thiết bị.
- Đang chờ đồng bộ.
- Đã gửi tới server.
- Đã được server xác nhận.
- Đồng bộ thất bại.

Mỗi trạng thái cần câu chữ riêng. `navigator.onLine` có thể đưa tín hiệu về tình trạng kết nối của trình duyệt, nhưng **không bảo đảm endpoint ứng dụng truy cập được**. Cách kiểm chứng đáng tin hơn là **kết quả yêu cầu thực tế tới dịch vụ**.

## 19. Không dựa vào `window.load` để kết luận nghiệp vụ thành công

Một trang có thể hoàn thành `window.load` dù ảnh hoặc script phụ thất bại. Cũng có thể `load` đã phát nhưng API đăng ký vẫn đang xử lý.

Phân biệt:

| Sự kiện / tín hiệu | Nó thực sự nói gì? |
| --- | --- |
| `DOMContentLoaded` | HTML ban đầu đã parse xong và các script trì hoãn phù hợp đã được xử lý. |
| `window.load` | Nhóm tài nguyên thuộc diện tải trang ban đầu đã kết thúc theo quy tắc. |
| `img.load` | Một ảnh đã tải theo cơ chế thành công của phần tử. |
| `img.error` | Một ảnh gặp lỗi tải/giải mã phù hợp. |
| `fetch()` được resolve | Có phản hồi ở mức request; vẫn phải kiểm tra `response.ok` và dữ liệu. |
| Phản hồi backend xác nhận đăng ký | Cơ sở để báo trạng thái nghiệp vụ tương ứng. |

Không tạo fallback như “Trang đã tải xong nên dữ liệu hiện tại chính xác” chỉ dựa vào `load`. **Tải thành công tài nguyên giao diện không xác minh số liệu nghiệp vụ.**

## 20. Dữ liệu cũ trong cache khác dữ liệu đã xác minh gần đây

Có hai vấn đề dễ nhầm:

1. **Tài nguyên được đáp ứng từ cache**: HTML, JSON, CSS, ảnh có thể được tái sử dụng.
2. **Thông tin trong tài nguyên còn đúng hay không**: phụ thuộc nguồn, thời điểm xác minh và quy tắc nghiệp vụ.

Một JSON được lấy nhanh từ cache **không có nghĩa nó mới**. Một file HTML vừa tải từ server **không có nghĩa mọi câu trong file vừa được biên tập**.

Ví dụ:

```json
{
  "status": "available",
  "verifiedAt": "2026-03-10T09:30:00+07:00"
}
```

Nếu cùng JSON được cache và đọc lúc `11:00`, `verifiedAt` vẫn là `09:30`. Không nên ghi đè `verifiedAt` bằng thời gian vừa đọc từ cache rồi kết luận trạng thái đã được xác minh lúc 11:00.

**Nguyên tắc:** Thời điểm **nhận/hiển thị** không thay thế thời điểm **nguồn xác minh dữ liệu**.

## 21. HTTP caching, ETag và Last-Modified giúp gì?

Các cơ chế HTTP có thể giảm tải mà vẫn hỗ trợ kiểm tra phiên bản:

- `Cache-Control`: hướng dẫn chính sách cache/revalidation theo ngữ cảnh.
- `ETag`: định danh một phiên bản biểu diễn của tài nguyên.
- `Last-Modified`: thời điểm sửa đổi của tài nguyên theo thông tin server.
- Conditional request (`If-None-Match`, `If-Modified-Since`): giúp máy khách xác minh lại và có thể nhận `304 Not Modified`.

Nhưng **cơ chế HTTP không tự chứng minh một con số nghiệp vụ còn đúng** nếu backend trả nội dung cũ. `304` chỉ nói biểu diễn theo điều kiện kiểm tra chưa thay đổi tương ứng với validator, **không phải xác nhận lại mọi sự kiện ngoài hệ thống**.

Ví dụ dữ liệu lịch học cần cập nhật khi nhân viên thay lịch:

```text
Nhân viên đổi lịch tại hệ thống nguồn
          |
          v
Backend cập nhật bản ghi/API
          |
          v
ETag/phiên bản/validator thay đổi phù hợp
          |
          v
Client revalidate và nhận lịch mới
          |
          v
HTML/DOM + metadata thời gian được cập nhật
```

Nếu backend quên invalidation, phía trình duyệt có thể nhận bản cũ một cách hoàn toàn “hợp lệ” theo cache mà vẫn **sai với nghiệp vụ**.

## 22. `stale-while-revalidate`: nhanh nhưng phải ghi rõ mức tin cậy

Chiến lược **stale-while-revalidate** có thể hiển thị dữ liệu cache nhanh rồi cập nhật từ nguồn ở nền. Nó hữu ích cho trải nghiệm, nhưng cũng có rủi ro:

```text
Dữ liệu cache đã lưu trước đó
           |
           +--> Hiển thị ngay (phải có nhãn cũ/as-of)
           |
           +--> Yêu cầu cập nhật nguồn
                     |
               +-----+------+
               |            |
             thành công    lỗi/timeout
               |            |
       thay toàn bộ nội dung  giữ bản cũ,
       và mốc xác minh       báo không xác minh được
```

Nếu ứng dụng hiển thị bản cache cũ như **“Trực tuyến ngay lúc này”**, rồi vài giây sau đổi sang “Gián đoạn”, trải nghiệm có thể gây hiểu lầm hoặc khiến người dùng ra quyết định sai.

Mẫu tốt hơn:

```text
Theo lần xác minh lúc 09:30: dịch vụ hoạt động.
Đang kiểm tra trạng thái mới hơn…
```

Nếu cập nhật thất bại:

```text
Không thể kiểm tra hiện tại.
Lần xác minh gần nhất lúc 09:30 ghi nhận dịch vụ hoạt động.
Không dùng thông tin này làm xác nhận trạng thái hiện tại.
```

Với dữ liệu rủi ro cao như giao dịch, số dư hoặc xác nhận đặt chỗ, có thể phải **không dùng dữ liệu stale để cho phép hành động**. Chính sách phải do nghiệp vụ xác định.

## 23. Service worker có thể làm nội dung fallback cũ tồn tại lâu

Một service worker có thể phục vụ HTML/JSON từ Cache Storage kể cả khi server đã đổi nội dung.

Các rủi ro:

- HTML cũ vẫn chứa lời khẳng định “còn chỗ”.
- CSS mới và HTML cũ tạo thông tin trực quan mâu thuẫn.
- Script mới kỳ vọng DOM/JSON mới nhưng cache giữ biểu diễn cũ.
- Trang offline hiển thị nhãn “đã cập nhật” do mã dùng thời điểm render thay thời điểm xác minh.

Nếu ứng dụng dùng service worker:

1. Phân loại **app shell/tài sản tĩnh** và **dữ liệu thay đổi**.
2. Dùng phiên bản cache rõ ràng; có quy trình dọn bản cũ khi cập nhật.
3. Không để các HTML fallback có dữ liệu biến động không ghi mốc.
4. Với JSON trạng thái, giữ `verifiedAt`/phiên bản từ nguồn; không tự thay bằng thời điểm lấy từ cache.
5. Khi phục vụ offline, hiển thị **“Đang dùng dữ liệu đã lưu”**, kèm mốc và hạn chế.
6. Kiểm thử online, offline và chuyển trạng thái online ↔ offline.
7. Nếu cache có bản ghi không thể kiểm chứng, ưu tiên fallback trung lập thay vì số liệu cũ.

**Service worker không làm dữ liệu cũ trở nên đúng.** Nó chỉ là một cơ chế lưu/phục vụ tài nguyên; chiến lược tươi mới thuộc thiết kế hệ thống.

## 24. Phiên bản nội dung phải nhất quán trên nhiều dạng biểu diễn

Một bài học có thể tồn tại dưới dạng:

- HTML trang đọc.
- Ảnh/sơ đồ minh họa.
- Transcript video.
- Tệp phụ đề `.vtt`.
- Bản in/PDF tải xuống.
- Câu hỏi trong quiz hoặc tài liệu tóm tắt.

Nếu nội dung chính đổi từ “chương 4” thành “chương 5” nhưng bản transcript còn câu cũ, người học nhận **hai sự thật khác nhau**.

Gợi ý tổ chức:

| Hiện vật | Có thể cần cùng phiên bản với |
| --- | --- |
| HTML bài học | Biểu đồ, ví dụ và code snippet. |
| Video | Transcript, captions, mô tả. |
| Hướng dẫn biểu mẫu | Label, placeholder, thông báo lỗi, tài liệu trợ giúp. |
| Lịch lớp | Trang chi tiết, email xác nhận, trang danh sách. |
| Trang trạng thái dịch vụ | Banner, status API, thông báo offline. |

Một quy trình xuất bản nên có **mã phiên bản hoặc mốc cập nhật** để biết những bản dự phòng cần kiểm tra lại khi nguồn chính thay đổi.

Đừng cập nhật riêng một chuỗi trong JS mà quên đoạn HTML nền chỉ vì người dùng “bình thường không thấy nó”.

## 25. Nội dung dự phòng phải không tự mâu thuẫn trong cùng trang

Ví dụ sai:

```html
<h1>Lịch học HTML</h1>
<p>Khóa bắt đầu lúc 18:00.</p>
<p id="live-schedule">Đang cập nhật lịch…</p>
<p>
  <a href="/lich-hoc">Xem lịch 19:00</a>
</p>
```

Lời “18:00” và link “19:00” cùng nói về một buổi học, nhưng không có giải thích chúng thuộc các lần cập nhật khác nhau. Nếu JS thay `#live-schedule` thành “20:00”, trang còn có **ba thông tin xung đột**.

Cách sửa:

```html
<h1>Lịch học HTML</h1>

<p id="schedule-status">
  Chưa xác minh được giờ bắt đầu của buổi học sắp tới.
</p>

<p>
  <a href="/lich-hoc">Xem lịch học được công bố</a>.
</p>
```

Khi có dữ liệu đúng, cập nhật **mọi vị trí phụ thuộc cùng nguồn**, hoặc chỉ duy trì **một vị trí công bố lịch** thay vì lặp ở nhiều nơi.

Đây là nguyên tắc **single source of truth** áp dụng cho nội dung: không để ba bản số liệu độc lập trong heading, button và tooltip.

## 26. Không trộn trạng thái hiển thị với trạng thái ARIA khác nhau

Một trạng thái có thể xuất hiện qua chữ và thuộc tính truy cập:

```html
<button type="button"
        aria-expanded="false"
        aria-controls="chi-tiet">
  Hiện chi tiết
</button>
<div id="chi-tiet" hidden>
  Thông tin chi tiết.
</div>
```

Nếu JS làm `chi-tiet.hidden = false` nhưng giữ `aria-expanded="false"`, người dùng công nghệ hỗ trợ có thể nghe thông tin sai.

Tương tự, một nút gửi form có văn bản “Đang xử lý…” không thể đồng thời được thông báo qua live region là “Đã gửi thành công” khi chưa có response.

Với thông tin trạng thái động:

1. Có **một trạng thái nghiệp vụ** được xác định rõ.
2. Từ đó cập nhật chữ hiển thị, phần tử ẩn/hiện, ARIA và hành vi.
3. Không đặt các giá trị độc lập ở nhiều handler khác nhau.
4. Không cho CSS class như `success` tự quyết định sự thật.
5. Đọc lại DOM và thử bàn phím/trình đọc màn hình.

Dự phòng dễ trở thành **mâu thuẫn** khi chỉ một trong các lớp này được cập nhật.

## 27. Dùng `role="status"` đúng mức, không tạo tiếng ồn

Một đoạn trạng thái có thể dùng live region lịch sự:

```html
<p id="update-status" role="status">
  Chưa có kết quả kiểm tra mới.
</p>
```

Khi script cập nhật `textContent`, nhiều công nghệ hỗ trợ có thể công bố thay đổi theo mô hình status/polite. Nhưng cần lưu ý:

- `role="status"` không làm request thành công.
- Nó không tự gắn thời điểm xác minh.
- Không nên cập nhật cùng thông báo hàng chục lần mỗi giây.
- Không cần `role="alert"` cho mọi thay đổi bình thường; alert có thể gây ngắt lời.
- Nếu có lỗi nghiêm trọng cần hành động ngay, thiết kế thông báo theo mức độ thực tế và thử với công nghệ hỗ trợ.

Một lỗi phổ biến:

```javascript
status.textContent = "Đã cập nhật thành công!";

// Lệnh tiếp theo mới thực hiện request, chưa biết kết quả.
fetch("/api/status");
```

Thông báo đã khẳng định thành công **trước khi có kết quả**. Hãy đặt “Đang kiểm tra…” trước, chỉ đổi thành công sau khi response được kiểm chứng.

## 28. Thiết kế một API status tối thiểu có nguồn và mốc

Giả định máy chủ có endpoint:

```text
GET /api/trang-thai
```

Phản hồi JSON minh họa:

```json
{
  "status": "available",
  "verifiedAt": "2026-03-10T09:30:00+07:00",
  "source": "he-thong-trang-thai"
}
```

Đây là **hợp đồng giả định của bài tập**, không phải endpoint đang hoạt động.

Quy ước:

- `status` chỉ nhận một trong `available`, `degraded`, `unavailable`.
- `verifiedAt` là timestamp **do máy chủ cung cấp từ quá trình xác minh thực**, không do client tự gán sau `fetch`.
- `source` là mã nguồn có thẩm quyền do hệ thống quản lý.
- Server phải bảo đảm các trường hợp lệ, có chính sách cache phù hợp và cập nhật dữ liệu đúng.
- Client vẫn kiểm tra dữ liệu vì response có thể lỗi, sai cấu trúc hoặc bị cache.

Trong ví dụ tiếp theo, ngưỡng **5 phút** chỉ là giả định để học thuật toán. Dữ liệu có thể thay đổi nhanh hơn ngưỡng; **không sử dụng kết quả này làm bảo đảm giao dịch**.

## 29. Giao diện HTML nền cho chức năng kiểm tra trạng thái

HTML:

```html
<section aria-labelledby="system-state-heading">
  <h2 id="system-state-heading">Trạng thái hệ thống</h2>

  <p id="system-state-message" role="status">
    Chưa có thông tin trạng thái được xác minh.
    Bạn có thể thử tải lại hoặc xem kênh thông báo chính thức.
  </p>

  <p id="system-state-detail" hidden></p>

  <button
    id="refresh-system-state"
    type="button"
    hidden
  >
    Kiểm tra lại trạng thái
  </button>

  <p>
    <a href="/thong-bao">Xem thông báo chính thức</a>
  </p>
</section>

<script src="/js/system-state.js" defer></script>
```

Ý nghĩa:

- Không có script: đoạn văn và liên kết thật **vẫn đọc được**.
- Nút cần script được `hidden` ngay từ đầu, tránh nút vô tác dụng.
- Khi script khởi tạo listener thành công, mới hiện nút.
- `role="status"` phù hợp để thông báo cập nhật bình thường.
- `#system-state-detail` dành cho mốc xác minh và mã nguồn.
- Không có từ “đang hoạt động” cố định trong HTML nền.

**Giới hạn:** Nếu trang chỉ có trạng thái hệ thống từ API mà không có nội dung bài học, người dùng vẫn cần đường tiếp cận tài liệu khác. Dự phòng không thể tự chữa một hệ thống nguồn hoàn toàn không khả dụng.

## 30. JavaScript: xác minh dữ liệu và cập nhật nhất quán

Ví dụ `/js/system-state.js` dưới đây giả định được tải bằng `defer` như HTML ở phần trước. Nó kiểm tra dữ liệu, phân biệt **đã xác minh gần đây**, **dữ liệu cũ** và **không thể kiểm tra**, đồng thời không chèn chuỗi chưa tin cậy bằng `innerHTML`.

```javascript
const message = document.querySelector("#system-state-message");
const detail = document.querySelector("#system-state-detail");
const retry = document.querySelector("#refresh-system-state");

const MAX_AGE_MS = 5 * 60 * 1000; // Ngưỡng ví dụ: 5 phút
const FUTURE_SKEW_MS = 60 * 1000;  // Dung sai đồng hồ ví dụ

const statusLabels = {
  available: "dịch vụ hoạt động",
  degraded: "dịch vụ hoạt động hạn chế",
  unavailable: "dịch vụ gián đoạn"
};

let lastKnown = null;
let requestId = 0;

const formatTime = (iso) =>
  new Intl.DateTimeFormat("vi-VN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Ho_Chi_Minh"
  }).format(new Date(iso));

function render(text, additionalText = "") {
  message.textContent = text;
  detail.textContent = additionalText;
  detail.hidden = additionalText.length === 0;
}

function validateStatus(data) {
  if (!data || typeof data !== "object") {
    throw new Error("Dữ liệu không đúng định dạng.");
  }

  if (!Object.hasOwn(statusLabels, data.status)) {
    throw new Error("Mã trạng thái không hợp lệ.");
  }

  if (typeof data.verifiedAt !== "string" ||
      typeof data.source !== "string" ||
      !data.source.trim()) {
    throw new Error("Thiếu mốc xác minh hoặc nguồn.");
  }

  const verifiedMs = Date.parse(data.verifiedAt);

  if (!Number.isFinite(verifiedMs) ||
      verifiedMs > Date.now() + FUTURE_SKEW_MS) {
    throw new Error("Thời gian xác minh không hợp lệ.");
  }

  return {
    status: data.status,
    verifiedAt: data.verifiedAt,
    verifiedMs,
    source: data.source
  };
}

function renderLastKnown(reason) {
  if (!lastKnown) {
    render(
      "Không thể xác minh trạng thái hiện tại. " +
      "Hãy thử lại hoặc xem thông báo chính thức."
    );
    return;
  }

  render(
    reason + " Không thể xác minh trạng thái hiện tại.",
    "Lần xác minh gần nhất lúc " +
    formatTime(lastKnown.verifiedAt) + " ghi nhận " +
    statusLabels[lastKnown.status] +
    ". Đây là dữ liệu lịch sử, không phải xác nhận hiện tại."
  );
}

async function refreshState() {
  const thisRequest = ++requestId;
  retry.disabled = true;

  render("Đang kiểm tra trạng thái mới nhất…");

  try {
    const response = await fetch("/api/trang-thai", {
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error("Máy chủ không trả kết quả hợp lệ.");
    }

    const data = validateStatus(await response.json());

    // Không để response cũ ghi đè yêu cầu mới hơn.
    if (thisRequest !== requestId) return;

    lastKnown = data;

    const age = Math.max(0, Date.now() - data.verifiedMs);
    const lastChecked = formatTime(data.verifiedAt);

    if (age > MAX_AGE_MS) {
      render(
        "Thông tin trạng thái đã cũ; " +
        "không dùng để xác nhận tình trạng hiện tại.",
        "Theo lần xác minh lúc " + lastChecked + ": " +
        statusLabels[data.status] + ". " +
        "Nguồn: " + data.source + "."
      );
    } else {
      render(
        "Theo lần xác minh lúc " + lastChecked + ": " +
        statusLabels[data.status] + ".",
        "Nguồn: " + data.source +
        ". Trạng thái có thể thay đổi sau thời điểm này."
      );
    }
  } catch {
    if (thisRequest !== requestId) return;
    renderLastKnown("Yêu cầu cập nhật thất bại.");
  } finally {
    if (thisRequest === requestId) retry.disabled = false;
  }
}

retry.addEventListener("click", refreshState);
retry.hidden = false;
refreshState();
```

### Điều gì được bảo đảm và điều gì không?

- Khi chưa có dữ liệu, chỉ hiển thị **chưa xác minh**.
- Khi bắt đầu request, hiển thị **đang kiểm tra**.
- Khi response lỗi, không khẳng định trạng thái mới; nếu có bản cũ, ghi rõ **dữ liệu lịch sử**.
- Khi có response hợp lệ, hiển thị **mốc xác minh** từ nguồn.
- Khi timestamp vượt **ngưỡng giả định**, nói rõ **đã cũ**.
- Dùng `textContent` để không diễn giải `source` như HTML.
- `requestId` tránh kết quả từ request cũ ghi đè request mới nếu ứng dụng mở rộng cho phép nhiều request; trong UI này nút còn bị vô hiệu hóa khi đang xử lý.
- `cache: "no-store"` yêu cầu fetch theo cache mode tương ứng, nhưng **không thay thế** xác minh độ mới từ nguồn; server, proxy hoặc service worker vẫn cần hợp đồng dữ liệu đúng.
- Khi trang để mở lâu, thời gian vẫn trôi qua. Giao diện giữ chữ “theo lần xác minh lúc …”, **không tự nói “trực tiếp”**; nếu nghiệp vụ cần nhãn tự chuyển sang “đã cũ”, phải lập lịch cập nhật hoặc kiểm tra lại khi người dùng quay lại.

**Chú ý môi trường:** Ví dụ dùng `Object.hasOwn()` và `Intl.DateTimeFormat`; trong môi trường trình duyệt mục tiêu chưa hỗ trợ một API, cần cách tương thích phù hợp. Không có đoạn mã nào tự làm endpoint giả định trở thành dịch vụ thật.

## 31. Vì sao vẫn phải kiểm tra JSON thay vì tin `response.ok`?

`response.ok` cho biết HTTP status thuộc nhóm thành công thông thường, **không bảo đảm JSON đúng hợp đồng**.

Các tình huống:

- Response là HTML lỗi nhưng trả `200`.
- JSON thiếu `verifiedAt`.
- `status` có giá trị mới chưa được UI hỗ trợ.
- Timestamp không parse được hoặc nằm bất thường trong tương lai.
- `source` rỗng hoặc là chuỗi không phù hợp.
- Một proxy/cache trả bản dữ liệu rất cũ nhưng HTTP vẫn thành công.

Nếu dữ liệu không hợp lệ, nên chuyển sang **không xác minh được** thay vì hiển thị “available” dựa trên mặc định ngầm.

Không viết:

```javascript
const data = await response.json();
const state = data.status || "available"; // Sai hướng: thiếu dữ liệu -> thành công
```

Một giá trị thiếu là **lỗi dữ liệu**, không phải lý do để đoán trạng thái tốt nhất.

## 32. Giao diện không được hết hạn chỉ nhờ CSS hoặc đồng hồ giả

Một thiết kế dễ mắc lỗi:

```html
<p id="status">Tình trạng: Đang hoạt động</p>
```

```javascript
setTimeout(() => {
  status.classList.add("stale");
}, 5 * 60 * 1000);
```

Nếu `.stale` chỉ đổi màu, văn bản vẫn nói “Đang hoạt động”. Nếu JS bị tạm dừng khi tab nền, thời điểm đổi class cũng có thể không chính xác.

Cách đáng tin hơn:

- Giữ **mốc xác minh tuyệt đối** trong nội dung.
- Khi cần cập nhật nhãn độ mới, tính lại `Date.now() - verifiedAt` tại thời điểm hiển thị.
- Khi qua ngưỡng, **đổi văn bản** để nói “dữ liệu đã cũ”, không chỉ đổi màu.
- Khi tab trở lại visible, có thể đánh giá lại và yêu cầu dữ liệu mới nếu cần.
- Không coi `navigator.onLine === true` là bằng chứng server đã xác minh thông tin.

Nếu bài chỉ cung cấp một trạng thái theo mốc thời gian rõ ràng, người dùng có thể tự hiểu nó là thông tin quá khứ; một dự phòng chịu lỗi cần tránh lời “hiện tại” không có cơ sở.

## 33. Cập nhật đồng thời tiêu đề, nút, thông báo và dữ liệu

Đôi khi trạng thái xuất hiện ở nhiều thành phần:

```html
<h2 id="class-title">Đăng ký lớp HTML</h2>
<p id="class-status">Chưa xác minh được tình trạng.</p>
<button id="class-submit" type="submit">
  Gửi yêu cầu đăng ký
</button>
```

Rủi ro:

- Paragraph nói “đã đầy” nhưng nút nói “Chắc chắn giữ chỗ”.
- Heading hiển thị giá cũ, card bên dưới dùng giá mới.
- ARIA nói “đã hoàn tất”, còn văn bản hiển thị “đang xử lý”.
- Một request cũ đến muộn làm UI quay về trạng thái trước.

Cách tổ chức:

```javascript
const state = {
  phase: "unverified",
  lastVerifiedAt: null,
  result: null
};

function renderState() {
  // Một hàm đọc state để cập nhật mọi vùng phụ thuộc.
  // Không gắn các thông điệp mâu thuẫn trong nhiều nơi.
}
```

Đây là **mẫu tư duy**, không phải implementation hoàn chỉnh. Khi mã thật cập nhật nhiều nút, nên gom quy tắc vào một hàm render hoặc cơ chế trạng thái nhất quán và kiểm tra các chuyển đổi.

Đối với thao tác có rủi ro cao, việc **khóa/mở** nút chỉ là hỗ trợ giao diện. Máy chủ vẫn phải xác thực điều kiện ở thời điểm submit.

## 34. Cập nhật bất đồng bộ và nguy cơ response cũ ghi đè mới

Giả sử người dùng nhấn “Kiểm tra lại” hai lần:

```text
Request A bắt đầu lúc 09:00:00
Request B bắt đầu lúc 09:00:02

B trả lúc 09:00:03 -> UI hiển thị dữ liệu mới.
A trả lúc 09:00:05 -> UI bị ghi đè bằng dữ liệu cũ.
```

Nếu ứng dụng không kiểm soát thứ tự, một lần cập nhật **thành công** vẫn có thể làm giao diện **lùi về trạng thái lỗi thời**.

Một mẫu bảo vệ:

```javascript
let latestRequest = 0;

async function refresh() {
  const request = ++latestRequest;

  const response = await fetch("/api/trang-thai");
  if (!response.ok) throw new Error("Không tải được");

  const data = await response.json();

  if (request !== latestRequest) {
    return; // Không dùng kết quả của request cũ.
  }

  // Chỉ sau kiểm tra và xác minh mới cập nhật UI.
}
```

Có thể dùng `AbortController` để hủy request cũ khi phù hợp, nhưng **hủy request không thay thế toàn bộ kiểm tra thứ tự** nếu có nhiều thao tác bất đồng bộ hoặc cập nhật từ nhiều nguồn.

Ngoài ra, bản ghi phải có **mốc dữ liệu hợp lệ từ nguồn**; request mới hơn về mặt mạng chưa chắc chứa dữ liệu được xác minh mới hơn nếu backend/cache trả bản cũ.

## 35. Lỗi thời do HTML, script và API không cùng phiên bản

Một phiên bản giao diện có thể đòi dữ liệu JSON mới:

```json
{
  "status": "available",
  "verifiedAt": "2026-03-10T09:30:00+07:00"
}
```

Nhưng script cũ chỉ hiểu:

```json
{
  "isOnline": true
}
```

Nếu HTML mới, JS cũ và API mới cùng tồn tại sau các lần cache, giao diện có thể đọc sai hoặc hiển thị trống.

Biện pháp thiết kế:

- Có **hợp đồng API** rõ về field, kiểu, giá trị cho phép và ý nghĩa.
- Khi đổi schema, dùng chiến lược tương thích ngược hoặc phát hành phối hợp.
- Tạo tên file tài sản có fingerprint/version khi phù hợp để tránh dùng JS/CSS cũ vô hạn.
- Đặt chính sách cache cho HTML và dữ liệu động phù hợp với tốc độ cập nhật.
- Trong client, kiểm tra dữ liệu không hợp lệ và chuyển sang fallback trung lập.
- Kiểm thử các tổ hợp phiên bản cũ/mới và service worker còn đang kiểm soát tab.

Dự phòng **không được dùng một giá trị mặc định “available” chỉ để tránh lỗi render** khi schema không khớp.

## 36. Nội dung lỗi thời do thay đổi đường dẫn hoặc nguồn chính thức

Một link “Xem thông báo chính thức” có thể đúng khi xuất bản nhưng sau đó bị chuyển trang hoặc ngừng duy trì. Khi fallback chỉ còn link này, người dùng có thể bị kẹt.

Kiểm tra định kỳ:

1. URL có trả kết quả và điều hướng tới nội dung đúng không?
2. Có bị redirect sang trang không còn liên quan không?
3. Nếu cần đăng nhập, người dùng có biết và có cách phù hợp không?
4. Khi trang đích cũng lỗi, có số liên hệ hoặc trang hướng dẫn được duy trì không?
5. Link có nội dung mô tả đúng mục tiêu, không chỉ “Bấm vào đây”?
6. Nếu nguồn chính thức thay đổi, những bài học/offline pages/cache cũ có được cập nhật hoặc thông báo không?

Không nhất thiết mọi nội dung dự phòng đều cần số điện thoại. Nhưng nếu bạn **đề xuất một đường thoát**, hãy kiểm tra đường thoát ấy trong các kịch bản lỗi.

## 37. Phân cấp mức độ nghiêm trọng của dữ liệu cũ

Một bản dữ liệu cũ có thể chỉ gây bất tiện hoặc có thể gây thiệt hại thực tế.

| Mức rủi ro | Ví dụ | Phương án có thể phù hợp |
| --- | --- | --- |
| Thấp | Ngày cập nhật bài blog không còn mới. | Giữ bản đọc được, nêu ngày biên tập. |
| Trung bình | Lịch bài học trực tuyến thay đổi. | Hiển thị lịch theo mốc xác minh và link kiểm tra. |
| Cao | Chỗ trống, giá thanh toán, hạn chót. | Không dựa vào số cũ để xác nhận; buộc kiểm tra lại khi giao dịch. |
| Rất cao | Thông tin khẩn cấp, an toàn, quyền truy cập. | Tránh trình bày dữ liệu cũ như hướng dẫn hiện hành; dùng nguồn xác minh có thẩm quyền và giới hạn thao tác. |

**Không phải mọi dữ liệu đều nên dùng stale-while-revalidate.** Với một số tác vụ, hiển thị rõ “không thể xác minh được” là hành vi an toàn và trung thực hơn việc cho người dùng thao tác dựa trên cache.

Nếu ứng dụng đưa ra quyết định ảnh hưởng tiền bạc, quyền hoặc an toàn, quy tắc xác nhận phải nằm ở hệ thống nguồn và các lớp kiểm soát phù hợp, không đặt tất cả niềm tin vào HTML fallback.

## 38. Kiểm thử lỗi thời và mâu thuẫn bằng bảng tình huống

Không chỉ kiểm thử “tải thành công”. Mẫu bảng:

| Tình huống | Điều cần quan sát | Kết quả đúng mong đợi |
| --- | --- | --- |
| JavaScript bị tắt | HTML nền còn gì? | Không hiện con số chưa kiểm chứng. |
| File JS trả 404 | `noscript` có tự xuất hiện không? | Không kỳ vọng `noscript`; HTML nền vẫn đủ nghĩa. |
| CSS không tải | Có mất trạng thái chính không? | Nội dung vẫn bằng text, không chỉ bằng màu/pseudo-element. |
| Ảnh lỗi | Có mất thông tin học quan trọng không? | `alt`/caption hoặc mô tả riêng đủ dùng. |
| Video lỗi | Có lối đọc bản chữ không? | Transcript độc lập còn truy cập được. |
| API chậm | Có báo “đã cập nhật” sớm không? | Chỉ báo “đang kiểm tra”. |
| API trả 500 | Có tự suy “available” không? | Báo không xác minh được, có thử lại. |
| API trả JSON thiếu timestamp | Có hiển thị như dữ liệu mới không? | Xem là dữ liệu không hợp lệ. |
| JSON cache đã cũ | Có ghi mốc cũ không? | Đánh dấu “dữ liệu lịch sử/đã cũ”. |
| Phản hồi về sai thứ tự | UI có lùi về trạng thái trước? | Bỏ kết quả request lỗi thời. |
| Tab mở lâu | Chữ “hiện tại” có còn đúng? | Dựa vào mốc tuyệt đối và đánh giá lại khi cần. |
| BFCache khôi phục tab | Có tái dùng nhãn cũ vô điều kiện? | Xem xét refresh khi `pageshow.persisted`. |
| HTML/JS/API khác phiên bản | Có default sai không? | Chuyển sang fallback an toàn. |
| Server từ chối đăng ký | UI có báo thành công giả không? | Trình bày lỗi thật, giữ dữ liệu khi phù hợp. |
| Link dự phòng bị chuyển | Có dẫn tới nơi đúng không? | Đích phù hợp và được duy trì. |

Đây là bộ kiểm thử **hành vi nội dung**, bổ sung cho kiểm thử cú pháp HTML, responsive layout và accessibility.

## 39. Thử quay lại trang bằng BFCache

Người dùng có thể mở trang lúc 09:00, chuyển trang rồi nhấn Back lúc 11:00. Trình duyệt có thể khôi phục document từ **back/forward cache (BFCache)** với DOM và trạng thái JavaScript cũ.

Khi đó:

- `DOMContentLoaded` và `window.load` không nhất thiết phát lại.
- Câu “Trạng thái hiện tại: hoạt động” có thể đã **quá thời hạn tin cậy**.
- Dữ liệu trong DOM vẫn là phiên bản của lần xem trước.
- `pageshow` có thể cho biết việc trang được hiển thị/khôi phục; `event.persisted` hữu ích để nhận diện khôi phục cache.

Ví dụ:

```javascript
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    // Kiểm tra lại dữ liệu có thời hạn hoặc đánh dấu là cũ.
    // Không gọi lại toàn bộ init làm gắn listener trùng.
  }
});
```

Nếu nghiệp vụ cần thường xuyên cập nhật, cũng có thể đánh giá lại khi tài liệu trở về trạng thái `visible` qua `visibilitychange`, nhưng tránh spam request hoặc phát thông báo liên tục.

**Không suy rằng Back luôn dùng BFCache**, cũng không suy mọi lần chuyển tab sang visible đều tương đương `pageshow`.

## 40. Quy trình xuất bản nội dung dự phòng có kiểm soát

Để tránh fallback sai dần theo thời gian, có thể áp dụng quy trình biên tập:

1. **Liệt kê các trạng thái lỗi:** JS, CSS, media, API, cache, offline, backend.
2. **Liệt kê mọi câu có thể thay đổi:** giá, thời gian, số chỗ, trạng thái, tên lớp, phiên bản.
3. **Xác định chủ sở hữu nội dung:** nhóm biên tập, vận hành, hệ thống đăng ký hoặc nguồn dữ liệu khác.
4. **Chọn câu dự phòng trung lập:** chỉ khẳng định điều luôn đúng khi không có nguồn mới.
5. **Thiết lập hợp đồng dữ liệu:** kiểu, mã trạng thái, `verifiedAt`, nguồn, quy tắc thời hạn.
6. **Thiết lập cách vô hiệu hóa cache:** phiên bản, validator, thời gian giữ, chiến lược offline.
7. **Đồng bộ các hiện vật:** HTML, JS, CSS, ảnh/alt, transcript, email, link hỗ trợ.
8. **Kiểm thử lỗi:** chặn resource, giả lập network, dùng JSON cũ, BFCache, clock skew.
9. **Kiểm thử trợ năng:** focus, keyboard, screen reader, vùng status, lời lỗi.
10. **Rà soát định kỳ:** những tuyên bố dự phòng có còn đúng, link có còn dẫn đúng?
11. **Ghi nhận thay đổi:** thay nguồn, schema, deadline hoặc thông tin nghiệp vụ thì kiểm tra lại fallback.
12. **Chỉ công bố thành công khi nguồn xác nhận:** không thay bằng cảm giác tải nhanh/chậm.

Một checklist được chạy **trước khi phát hành** và **mỗi khi dữ liệu nguồn thay đổi** có giá trị hơn một đoạn fallback viết một lần rồi quên.

## 41. Những lỗi thường gặp và cách sửa

| Lỗi | Rủi ro | Cách sửa |
| --- | --- | --- |
| HTML fallback ghi số chỗ/giá cứng. | Số liệu trở thành sai khi không có JS cập nhật. | Dùng câu trung lập, hoặc dữ liệu có mốc/nguồn rõ. |
| “Hôm nay” trong HTML cache lâu ngày. | Nghĩa thay đổi theo ngày/múi giờ. | Dùng thời gian tuyệt đối và quy tắc cập nhật. |
| `receivedAt` bị gán thành `verifiedAt`. | Cache cũ trông như được xác minh mới. | Giữ mốc xác minh của nguồn. |
| `<noscript>` là fallback duy nhất. | Không xuất hiện khi script lỗi nhưng scripting vẫn bật. | Đặt nội dung nền ngoài `noscript`. |
| CSS `::after` chứa giá hiện tại. | CSS lỗi hoặc cache cũ làm sai thông tin. | Nội dung nghiệp vụ ở HTML/data model. |
| Ảnh động có `alt` là số liệu cũ. | Screen reader nhận dữ liệu khác ảnh. | Đồng bộ alt và dữ liệu theo phiên bản. |
| Video mới, transcript/phụ đề cũ. | Hai kênh truyền nội dung trái ngược. | Xuất bản cùng phiên bản. |
| Chỉ dùng text fallback bên trong `video` khi source lỗi. | Trình duyệt hỗ trợ video có thể không hiển thị text đó khi file lỗi. | Đặt link transcript bên ngoài. |
| Link `href="#"` cần JS. | Script lỗi làm link không hoạt động. | Dùng URL thật. |
| Click submit là báo “đã đăng ký”. | Chưa có kết quả backend. | Chờ phản hồi xử lý có thẩm quyền. |
| Offline được báo “đã gửi thành công”. | Có thể chưa có cơ chế đồng bộ. | Phân biệt lưu cục bộ, chờ gửi, server xác nhận. |
| `navigator.onLine` được coi là chứng cứ server online. | Đường đến endpoint vẫn có thể lỗi. | Kiểm tra request và response thật. |
| `response.ok` là đủ để tin dữ liệu. | JSON có thể thiếu/cũ/sai schema. | Validate field, timestamp, mã trạng thái. |
| Khi thiếu dữ liệu, mặc định `available`. | Chuyển lỗi thành thông điệp thành công. | Hiển thị “chưa xác minh được”. |
| Dữ liệu cache bị gắn nhãn “live”. | Người dùng tin trạng thái cũ. | Gắn nhãn as-of/stale rõ ràng. |
| Hai request tranh nhau cập nhật DOM. | Response cũ ghi đè mới. | Kiểm tra thứ tự, mốc dữ liệu, hủy khi phù hợp. |
| Thêm `role="status"` rồi tuyên bố cập nhật thành công trước fetch. | Thông báo truy cập sai. | Render từ trạng thái nghiệp vụ thật. |
| Chỉ đổi màu khi hết hạn. | Người dùng không thấy/không nghe mức độ tin cậy đổi. | Đổi thông điệp bằng chữ. |
| HTML/JS/API cache khác phiên bản. | Giao diện đọc sai field hoặc nội dung. | Kiểm tra schema, versioning, invalidation. |
| Link “thông báo chính thức” dẫn tới 404. | Đường thoát khi lỗi không dùng được. | Kiểm tra đích và quy trình duy trì. |
| Tin `window.load` xác minh nghiệp vụ. | Mốc tải khác kết quả giao dịch. | Dùng kết quả từ nguồn có thẩm quyền. |
| Sau BFCache vẫn hiện “vừa cập nhật”. | DOM cũ được khôi phục. | Đọc mốc xác minh và refresh khi cần. |

## 42. Bài thực hành: nhận diện fallback sai và viết lại

**Giả định chung:** Các bài dưới đây **độc lập**, không sử dụng dữ kiện của bài trước làm đầu vào cho bài sau. Website giả định phục vụ tài liệu học WEB_HTML và một số vùng thông tin đăng ký. Mọi thời điểm/số liệu trong đề đều là **ví dụ học tập**, không phải dữ liệu sản phẩm đang hoạt động.

**Bài A — Nội dung sai:** HTML có `<p>Còn 8 chỗ</p>`; JS đọc API và thay bằng số mới. Hãy viết một câu dự phòng không gây hiểu nhầm khi JS lỗi.

**Bài B — Phân loại dữ kiện:** Cho bốn câu: “`<label>` đặt tên input”; “Lớp còn 2 chỗ”; “Bài được biên tập phiên bản 3”; “Đăng ký đã thành công”. Câu nào có thể xuất hiện trực tiếp trong tài liệu ổn định, câu nào cần metadata/nguồn hoặc xác nhận server?

**Bài C — Timestamp:** API trả `verifiedAt="2026-03-10T09:30:00+07:00"` với `remainingSeats=2`. Trình duyệt nhận lúc `09:45` cùng ngày. Có nên ghi “xác minh lúc 09:45” không? Viết lời hiển thị đúng hơn.

**Bài D — `<noscript>`:** Vì sao chỉ đặt lời dự phòng trong `<noscript>` chưa đủ nếu `app.js` gặp lỗi cú pháp?

**Bài E — CSS và ảnh:** Một giao diện đặt thông tin giá trong `.price::after { content: "1.000.000 ₫"; }` và có ảnh biểu đồ với `alt="Giá hiện tại 1.000.000 đồng"`. Nêu hai nguy cơ lỗi thời/mâu thuẫn và cách sửa.

**Bài F — Video:** Một video được thay nội dung nhưng transcript không đổi; người dùng không phát được video. Điều gì xảy ra? Đặt link transcript ở đâu để không phụ thuộc vào việc trình duyệt không hỗ trợ thẻ video?

**Bài G — Form:** Nút gửi gọi `fetch()` và UI ngay lập tức ghi “Đã đăng ký”. Mô tả thứ tự trạng thái đúng, kể cả khi request thất bại.

**Bài H — Cache:** Client nhận bản JSON `status="available"` kèm mốc xác minh cách thời điểm xem **20 phút**. Nếu chính sách ví dụ giới hạn độ mới **5 phút**, UI nên viết gì? Không được thay timestamp cũ bằng thời gian nhận request.

**Bài I — Dữ liệu thiếu:** Response HTTP 200 nhưng JSON thiếu `verifiedAt`. Có nên coi là dữ liệu hợp lệ không? Nêu fallback.

**Bài J — Tải lỗi JS:** HTML có nút “Tải lại” cần JavaScript nhưng nút hiện sẵn từ đầu. Nếu script trả 404, người dùng bấm mà không có tác dụng. Đề xuất một cách tổ chức HTML/JS tốt hơn.

**Bài K — Response sai thứ tự:** Request A bắt đầu trước B, nhưng A trả kết quả sau B. Tại sao không nên dùng A ghi đè trạng thái của B? Nêu một biện pháp.

**Bài L — Trợ năng:** Văn bản hiển thị “Đang kiểm tra…” nhưng `role="status"` lại công bố “Đã cập nhật thành công”. Nêu lỗi và hướng thiết kế một nguồn trạng thái.

**Bài M — BFCache:** Người dùng mở trang lúc 09:00, quay lại bằng Back lúc 11:00 và trang được khôi phục từ BFCache. Có nên xem nội dung “vừa cập nhật” ở DOM cũ là đúng? Sự kiện nào giúp xem xét revalidation?

**Bài N — Quy trình:** Liệt kê tối thiểu năm điểm cần kiểm tra khi một trang trạng thái có bản offline, bản mobile, video và link nguồn chính thức.

### Đáp án tự đối chiếu

**Bài A:** Ví dụ: “Chưa xác minh được số chỗ còn lại. Tình trạng sẽ được kiểm tra khi đăng ký.” Kèm liên kết hoặc form thực được máy chủ hỗ trợ. Không ghi một con số cứng như dữ liệu mới nhất.

**Bài B:** Câu về `<label>` là kiến thức tương đối ổn định có thể nằm trong HTML. “Lớp còn 2 chỗ” là dữ liệu thay đổi cần nguồn/mốc và kiểm tra khi giao dịch. “Phiên bản 3” phải khớp phiên bản biên tập thật. “Đăng ký đã thành công” chỉ xuất hiện khi máy chủ xác nhận yêu cầu tương ứng.

**Bài C:** **Không.** Mốc xác minh là `09:30`, còn `09:45` chỉ là mốc trình duyệt nhận. Có thể ghi: “Theo lần xác minh lúc 09:30 ngày 10/03/2026 (UTC+07:00), lớp còn 2 chỗ. Tình trạng có thể thay đổi; vui lòng xác nhận khi đăng ký.”

**Bài D:** `<noscript>` dùng khi scripting bị tắt hoặc không được hỗ trợ; một script lỗi cú pháp **không khiến trình duyệt coi scripting đã tắt**. Phải có HTML nền hữu ích nằm ngoài `<noscript>`.

**Bài E:** CSS có thể bị cache, bị chặn hoặc không được công nghệ hỗ trợ công bố như nội dung đáng tin; `alt` có thể vẫn ghi giá cũ khi ảnh/giá mới. Nên đưa dữ liệu giá từ nguồn xác minh vào nội dung HTML có mốc và đồng bộ mô tả biểu đồ theo cùng phiên bản. Khi không xác minh được, ghi rõ chưa có giá đáng tin.

**Bài F:** Transcript cũ có thể mâu thuẫn video mới; nếu video lỗi, người dùng nhận bản hướng dẫn sai. Cần cập nhật transcript/captions theo **cùng phiên bản video** và đặt link transcript **ngoài `<video>`** để luôn có thể thấy trong trình duyệt có hỗ trợ phần tử video.

**Bài G:** Trước khi gửi: trạng thái chưa gửi. Sau click: “Đang gửi, chưa có xác nhận”. Sau phản hồi server thành công đúng hợp đồng: “Đã đăng ký” kèm mốc/mã phù hợp. Nếu lỗi: “Không xác nhận được; kiểm tra trạng thái hoặc thử lại phù hợp”, không tự suy yêu cầu chưa từng đến server và không tự động gửi lại mù quáng nếu có nguy cơ tạo đăng ký trùng.

**Bài H:** 20 phút vượt ngưỡng 5 phút, nên ghi: “Dữ liệu trạng thái đã cũ; theo lần xác minh lúc … dịch vụ hoạt động. Không thể dùng để khẳng định tình trạng hiện tại. Hãy kiểm tra lại.” Không đổi `verifiedAt` thành thời điểm fetch.

**Bài I:** Không. HTTP 200 không đảm bảo dữ liệu đúng hợp đồng. Thiếu `verifiedAt` khiến không đánh giá được độ mới; hiển thị “Không thể xác minh trạng thái hiện tại”, kèm đường thử lại hoặc nguồn chính thức.

**Bài J:** Đặt nút cần JS với `hidden` ban đầu, chỉ hiện sau khi script gắn listener xong. Đưa thông tin dự phòng và link thật vào HTML bình thường. Nếu có cách tải lại trang bằng HTML, có thể dùng một form `GET` hoặc link thật hoạt động không cần JS.

**Bài K:** A có thể chứa dữ liệu cũ hơn và làm UI quay lùi. Dùng sequence/request ID, `AbortController` khi thích hợp và/hoặc so mốc xác minh của nguồn để chỉ nhận kết quả có độ mới phù hợp.

**Bài L:** Có **hai thông điệp mâu thuẫn**. Dùng một state như `phase="loading"` và hàm render thống nhất để cập nhật chữ nhìn thấy, live region và hành vi; chỉ báo thành công khi kết quả đã xác minh.

**Bài M:** Không. BFCache có thể giữ DOM/JS cũ. Có thể dùng `pageshow` và `event.persisted` để xem xét refresh hoặc đánh dấu dữ liệu cũ, không tự chạy lại mọi listener `DOMContentLoaded` và không nhầm mốc tải ban đầu với xác minh mới.

**Bài N:** Ví dụ: kiểm tra (1) mốc xác minh/nguồn trên mọi bản; (2) cache/offline không công bố dữ liệu cũ như trực tiếp; (3) CSS/JS lỗi vẫn có HTML nền; (4) video–captions–transcript cùng phiên bản; (5) link nguồn chính thức hoạt động; (6) status text/ARIA nhất quán; (7) timestamp/múi giờ chính xác; (8) các form và phản hồi server không báo thành công giả; (9) BFCache và dữ liệu API lỗi; (10) kiểm thử bàn phím/trình đọc màn hình.

## 43. Checklist cuối trước khi xuất bản

- Dự phòng có khẳng định một số liệu có thể thay đổi (giá, số chỗ, lịch, hạn chót) mà **không có mốc/nguồn** không?
- Nội dung dự phòng có còn đúng khi JS không chạy, API không trả lời hoặc trang được mở lại sau nhiều ngày?
- `<noscript>` có chỉ là bổ sung, thay vì nơi duy nhất chứa nội dung chịu lỗi?
- Khi CSS lỗi, thông tin quan trọng có còn nằm trong HTML thật, không chỉ trong pseudo-element/màu sắc?
- Với ảnh/video, `alt`, caption, transcript và nội dung chính có cùng phiên bản?
- Nếu một bản media lỗi, người dùng có đường đọc bản chữ **độc lập** và còn hoạt động?
- Có phân biệt `publishedAt`, `verifiedAt` và thời điểm nhận ở client?
- Có ghi đúng thời gian, múi giờ và không dùng “hôm nay/hiện tại” cho dữ liệu lịch sử?
- Ngưỡng dữ liệu cũ có được đặt theo nghiệp vụ và mức rủi ro, không mặc định một con số cho mọi loại?
- Khi phản hồi HTTP thành công nhưng JSON sai schema, UI có chuyển sang trạng thái không xác minh được?
- Khi API lỗi hoặc cache trả bản cũ, có nhãn **lịch sử/đã cũ/không xác minh** thay vì “live”?
- `cache: "no-store"` có được hiểu là một hỗ trợ cache, không phải bằng chứng nguồn đã xác minh mới?
- Có quy trình cập nhật cache/service worker, phiên bản HTML/CSS/JS và dữ liệu động?
- Những lời khẳng định trùng giữa heading, card, button, tooltip, email và ARIA có được đồng bộ?
- Có ngăn response cũ ghi đè response mới hoặc mốc dữ liệu mới hơn?
- `role="status"` có công bố đúng trạng thái đang tải/thành công/thất bại, không gây lặp liên tục?
- Với form, có tách rõ **đã nhập, đang gửi, đã lưu cục bộ, chờ đồng bộ, server xác nhận**?
- Máy chủ có kiểm tra nghiệp vụ khi submit, không dựa vào trạng thái hiển thị của client?
- Có tránh hứa “đã gửi offline” khi chưa có cơ chế lưu/đồng bộ thực?
- Link fallback có URL thật, nội dung đích còn đúng và không phụ thuộc chính script đang lỗi?
- Khi trang được khôi phục từ BFCache hoặc tab mở lâu, dữ liệu có được đánh giá lại phù hợp?
- Có thử mạng chậm, ngắt mạng, 404 JS/CSS/media, API 500, JSON cũ và sai thứ tự response?
- Có kiểm tra khi phóng to chữ, dùng bàn phím và ít nhất một môi trường công nghệ hỗ trợ khi có thể?
- Sau thay đổi nội dung nguồn, quy trình xuất bản có buộc kiểm tra lại **mọi bản dự phòng và kênh thay thế**?

## 44. Tài liệu chuẩn và hướng dẫn đọc thêm

Các nguồn tham khảo giúp kiểm tra ngữ nghĩa HTML và cơ chế liên quan. Bài học vẫn có giải thích và ví dụ tự chứa.

- [WHATWG HTML Living Standard](https://html.spec.whatwg.org/multipage/): ngữ nghĩa HTML, phần tử, biểu mẫu và vòng đời tài liệu.
- [MDN — `<noscript>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/noscript): giới hạn của nội dung dành cho trường hợp scripting bị tắt.
- [MDN — `<time>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/time): đánh dấu ngày và giờ có cấu trúc.
- [MDN — `<form>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/form): gửi biểu mẫu bằng HTML gốc.
- [MDN — `<img>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): văn bản thay thế, tải ảnh và lỗi.
- [MDN — `<video>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/video): nội dung fallback, track và phụ đề.
- [MDN — ARIA: status role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/status_role): thông báo thay đổi trạng thái.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): xử lý response và lỗi mạng.
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control): kiểm soát bộ nhớ đệm HTTP.
- [MDN — Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API): kiến trúc xử lý tải và offline.
- [MDN — Window: pageshow event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event): điều hướng và khôi phục trang.
- [web.dev — Offline fallback page](https://web.dev/articles/offline-fallback-page): cách cung cấp nội dung dự phòng offline.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): viết nội dung thay thế cho ảnh có ý nghĩa.

**Ghi nhớ:** Một trang WEB_HTML **chịu lỗi** phải không chỉ **hiển thị được** mà còn **nói đúng điều có thể xác minh**. Không viết số liệu biến động làm fallback mặc định rồi trông chờ JavaScript sửa. Hãy giữ nội dung HTML nền trung lập nhưng hữu ích, phân biệt **mốc biên tập, mốc xác minh và mốc nhận**, công bố dữ liệu cũ như dữ liệu lịch sử, không báo thành công nghiệp vụ trước phản hồi máy chủ. Đồng bộ HTML, CSS, ảnh/alt, transcript, ARIA, API và cache theo **một nguồn sự thật**; kiểm thử cả lỗi JS, CSS, mạng, BFCache và phiên bản cũ. Một dự phòng tốt là lời giải thích **đúng giới hạn hiểu biết**, có đường tiếp tục đáng tin cậy — không phải một thông báo cũ được giữ lại vì “trang không được trống”.
