# `small`, `mark`, `s`, `del`, `ins` và các sắc thái thông tin

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của năm phần tử HTML `small`, `mark`, `s`, `del` và `ins`, không chỉ dựa vào cách chúng được trình duyệt mặc định hiển thị.
- Phân biệt thông tin phụ, đoạn được đánh dấu vì liên quan, dữ liệu không còn đúng và những thay đổi thực sự trong phiên bản tài liệu.
- Chọn đúng phần tử cho các tình huống như chú thích điều khoản, kết quả tìm kiếm, giá cũ và lịch sử sửa chính sách.
- Sử dụng thuộc tính `datetime` và `cite` của `del`/`ins` khi cần ghi nhận thời điểm hoặc nguồn giải thích chỉnh sửa.
- Viết nội dung dễ hiểu cho người dùng bàn phím, trình đọc màn hình và cả khi CSS, JavaScript hoặc ảnh chưa tải xong.
- Nhận diện lỗi dùng HTML chỉ để tạo hiệu ứng chữ nhỏ, tô màu, gạch ngang, gạch chân mà không xét ý nghĩa.

## 1. Ngữ nghĩa trước hình thức

Trình duyệt thường hiển thị `small` bằng chữ nhỏ hơn, `mark` bằng nền nổi bật, `s` và `del` bằng nét gạch ngang, `ins` bằng nét gạch chân. Nhưng **hình thức mặc định không phải định nghĩa của các phần tử**. Mỗi phần tử thể hiện một mối quan hệ khác nhau với nội dung.

| Phần tử | Ý nghĩa trong HTML | Tình huống phù hợp | Không nên dùng chỉ để... |
| --- | --- | --- | --- |
| `<small>` | Chú thích phụ, thông tin chữ nhỏ (*side comments/small print*), thường là điều khoản hoặc ghi chú bên lề. | Chú thích điều kiện áp dụng phí, bản quyền, tuyên bố trách nhiệm. | Giảm cỡ chữ của một đoạn nội dung chính. |
| `<mark>` | Đoạn được đánh dấu hoặc làm nổi bật vì **liên quan trong ngữ cảnh tham chiếu hiện tại**. | Tô từ khớp truy vấn tìm kiếm hoặc đoạn đáng chú ý trong trích dẫn. | Trang trí màu nền tùy ý. |
| `<s>` | Nội dung **không còn chính xác hoặc không còn phù hợp**. | Giá niêm yết cũ nay đã thay đổi. | Ghi lại thao tác biên tập xóa một đoạn văn. |
| `<del>` | Nội dung **đã bị xóa** trong một lần sửa tài liệu. | Câu hoặc điều khoản bị bỏ khỏi bản cập nhật. | Gạch ngang mọi thông tin không thích nữa. |
| `<ins>` | Nội dung **đã được thêm** trong một lần sửa tài liệu. | Câu hoặc điều khoản bổ sung vào bản cập nhật. | Gạch chân một liên kết hay làm chữ nổi bật. |

Năm phần tử đều có thể xuất hiện trong nội dung của `body`, nằm giữa các câu và đoạn văn nếu phù hợp. Chúng **không thay thế** cấu trúc tiêu đề `h1`–`h6`, đoạn `p`, danh sách `ul`/`ol`, hoặc liên kết `a`. Cấu trúc trang vẫn cần rõ ràng để người đọc hiểu nội dung ngay cả khi trình duyệt chưa hoàn tất tải CSS hay JavaScript.

## 2. `small`: ghi chú phụ và thông tin chữ nhỏ

`small` thể hiện phần chữ có vai trò phụ so với nội dung chung, ví dụ dòng chú thích, điều kiện áp dụng hoặc thông tin bản quyền. Ý nghĩa là **tính chất chú thích**, không phải bắt buộc phải hiển thị bằng số pixel nhỏ nào.

```html
<article>
  <h2>Phòng 101</h2>
  <p>Giá thuê: 5.000.000 đồng/tháng.</p>
  <p>
    <small>
      Giá trên chưa bao gồm điện, nước và phí gửi xe.
      Vui lòng xác nhận tổng chi phí trước khi thuê.
    </small>
  </p>
</article>
```

Chú thích làm rõ thông tin giá nhưng không phải phần trình bày chính của căn phòng. `small` có thể giúp biểu đạt sự khác biệt về vai trò thông tin. Dù vậy, **phụ không có nghĩa là có thể che giấu**: điều kiện liên quan đến quyết định thuê vẫn phải đủ rõ, dễ đọc, có độ tương phản và cỡ chữ phù hợp.

Một ví dụ khác:

```html
<footer>
  <p><small>© 2026 Nhà Trọ Ví Dụ. Nội dung chỉ dùng để minh họa.</small></p>
</footer>
```

Nếu muốn phần mô tả quan trọng nhìn nhỏ lại để cân bằng bố cục, nên dùng CSS mà không thay đổi ngữ nghĩa HTML:

```html
<!-- Nội dung chính vẫn là một đoạn văn bình thường -->
<p class="mo-ta-ngan">Phòng có cửa sổ thoáng và khu vực nấu ăn.</p>
```

```css
.mo-ta-ngan {
  font-size: 0.95rem;
}
```

**Không nên** bọc toàn bộ phần hợp đồng hoặc toàn bộ trang trong `small` để tạo kiểu chữ nhỏ. Những phần có ý nghĩa quan trọng phải có cấu trúc rõ ràng và giữ khả năng đọc.

## 3. `mark`: thông tin liên quan trong ngữ cảnh

`mark` đánh dấu phần văn bản đang được **nhấn vì mức độ liên quan** tới một hoạt động tham chiếu: người đọc đang tìm từ gì, hoặc đoạn trích nào cần chú ý trong một ngữ cảnh cụ thể.

Ví dụ, người dùng tìm từ “tiền cọc” trong cẩm nang thuê phòng:

```html
<section aria-labelledby="ket-qua-tim-kiem">
  <h2 id="ket-qua-tim-kiem">Kết quả tìm “tiền cọc”</h2>
  <p>
    Trước khi ký hợp đồng, hãy hỏi rõ
    <mark>tiền cọc</mark> được hoàn lại khi nào.
  </p>
</section>
```

Từ “tiền cọc” được đánh dấu vì **khớp tiêu chí tìm kiếm**, không nhất thiết vì nó quan trọng hơn mọi từ khác trong bài.

Một ví dụ trích dẫn:

```html
<p>Đoạn đáng chú ý trong hướng dẫn:</p>
<blockquote>
  <p>
    Người thuê cần đọc kỹ các điều khoản,
    <mark>đặc biệt là điều kiện hoàn lại tiền cọc</mark>,
    trước khi đặt bút ký.
  </p>
</blockquote>
```

Ở đây, người viết bài đang gọi sự chú ý của người đọc vào một đoạn **trong phần được trích dẫn**. Nếu muốn tạo nhấn mạnh mang tính lời nói hoặc ý nghĩa của câu gốc, hãy cân nhắc `em`; nếu muốn thể hiện tầm quan trọng, mức độ nghiêm trọng hoặc khẩn cấp của thông tin, dùng `strong`.

```html
<p>Hãy <em>thực sự</em> đọc hợp đồng trước khi ký.</p>
<p><strong>Cảnh báo:</strong> Không chuyển tiền khi chưa xác minh thông tin.</p>
<p>Trong kết quả tìm kiếm, từ <mark>hợp đồng</mark> được đánh dấu.</p>
```

Các sắc thái khác nhau:

- `em`: nhấn trọng âm/ý nghĩa trong diễn đạt.
- `strong`: tầm quan trọng, sự nghiêm trọng hoặc tính cấp bách.
- `mark`: sự liên quan đối với ngữ cảnh đọc hoặc tham chiếu đang diễn ra.

Trình duyệt thường tô nền `mark`, nhưng màu mặc định có thể khác giữa giao diện, thiết bị và chế độ tương phản. Không nên truyền đạt một điều quan trọng **chỉ qua màu nền**. Phần dẫn “Kết quả tìm ‘tiền cọc’” trong ví dụ giúp người đọc hiểu tại sao có đánh dấu, kể cả khi màu tô không nhìn thấy.

Khi CSS tùy biến `mark`, cần kiểm tra màu chữ và màu nền có đủ tương phản ở trạng thái thông thường lẫn chế độ tương phản cao.

## 4. `s`: dữ liệu từng đúng nhưng nay không còn chính xác hoặc phù hợp

`s` biểu đạt nội dung **không còn chính xác hoặc không còn phù hợp tại thời điểm hiện tại**. Ví dụ quen thuộc là giá cũ được hiển thị bên cạnh giá mới:

```html
<p>
  Giá niêm yết trước đây:
  <s>5.500.000 đồng/tháng</s>.
  Giá hiện tại: <strong>5.000.000 đồng/tháng</strong>.
</p>
```

Nét gạch ngang là cách hiển thị thông thường của `s`, nhưng ý nghĩa ở đây là **“giá này đã không còn áp dụng”**.

Phần chữ “Giá niêm yết trước đây” và “Giá hiện tại” bổ sung ngữ cảnh quan trọng. Không nên chỉ đặt:

```html
<!-- Khó hiểu nếu chỉ dựa vào nét gạch và màu sắc -->
<p><s>5.500.000 đ</s> 5.000.000 đ</p>
```

Nếu thông tin giá cũ không có cơ sở thực tế, đừng tạo một mức giá cao giả định chỉ để làm giá hiện tại trông hấp dẫn hơn. HTML chỉ cung cấp cách **biểu diễn ý nghĩa** của dữ liệu, không xác thực rằng dữ liệu đó là đúng.

Phần tử `s` khác `del` ở chỗ **không hàm ý một thao tác chỉnh sửa tài liệu**. Giá cũ có thể là thông tin tham khảo lịch sử, còn việc xóa một câu khỏi điều khoản là thay đổi đối với văn bản.

## 5. `del` và `ins`: ghi nhận thay đổi trong tài liệu

`del` biểu thị phần nội dung **đã bị xóa**; `ins` biểu thị phần nội dung **đã được chèn thêm**. Chúng hữu ích khi cần thể hiện sự khác biệt giữa phiên bản trước và sau của một tài liệu, như điều khoản thuê, thông báo hoặc hướng dẫn.

```html
<section aria-labelledby="thay-doi-dieu-khoan">
  <h2 id="thay-doi-dieu-khoan">Thay đổi điều khoản đặt cọc</h2>
  <p>
    Mức tiền cọc:
    <del>hai tháng tiền thuê</del>
    <ins>một tháng tiền thuê</ins>.
  </p>
  <p>
    Trước đây yêu cầu đặt cọc hai tháng; phiên bản hiện tại
    yêu cầu đặt cọc một tháng.
  </p>
</section>
```

Người đọc có thể nhìn thấy cả phần bị xóa và được thêm vào, đồng thời hiểu bản nào đã thay thế bản nào. Trong sản phẩm thực tế, nên có ngày có hiệu lực và bối cảnh thay đổi khi thông tin có giá trị pháp lý hoặc tài chính.

### Thuộc tính `datetime`

`del` và `ins` hỗ trợ thuộc tính `datetime` để ghi lại **thời điểm thao tác xóa/chèn trong tài liệu**:

```html
<p>
  Thời hạn trả lời:
  <del datetime="2026-12-15">trong 48 giờ</del>
  <ins datetime="2026-12-15">trong 24 giờ</ins>.
</p>
```

`datetime` không nhất thiết là ngày sự kiện được mô tả xảy ra. Ở ví dụ trên, ngày 15/12/2026 biểu thị thời điểm tài liệu được chỉnh sửa, **không phải** hạn trả lời của một người thuê cụ thể.

Có thể sử dụng giá trị ngày theo dạng `YYYY-MM-DD` như `2026-12-15`, hoặc dạng ngày giờ hợp lệ:

```html
<del datetime="2026-12-15T09:00:00+07:00">Điều khoản cũ</del>
<ins datetime="2026-12-15T09:00:00+07:00">Điều khoản mới</ins>
```

Nếu ngày giờ không được biết chính xác, không nên tự bịa để điền cho đủ thuộc tính. Việc thiếu `datetime` không làm `del`/`ins` mất ý nghĩa cơ bản.

### Thuộc tính `cite`

`cite` của `del`/`ins` có thể chứa URL của tài liệu giải thích lý do chỉnh sửa, chẳng hạn biên bản thay đổi:

```html
<p>
  Thời gian phản hồi:
  <del datetime="2026-12-15" cite="/cap-nhat/chinh-sach-phan-hoi">
    trong 48 giờ
  </del>
  <ins datetime="2026-12-15" cite="/cap-nhat/chinh-sach-phan-hoi">
    trong 24 giờ
  </ins>.
</p>

<p>
  <a href="/cap-nhat/chinh-sach-phan-hoi">
    Xem giải thích về thay đổi thời gian phản hồi
  </a>
</p>
```

`cite` **không tự hiển thị một liên kết có thể nhấp**. Nếu người dùng cần đọc lý do thay đổi, hãy cung cấp một `a href` như ví dụ. URL ở đây là đường dẫn minh họa, chỉ hoạt động nếu máy chủ thực sự cung cấp trang tương ứng.

### Phân biệt trạng thái hiện tại và lịch sử sửa đổi

`del` và `ins` có ích trong **chế độ xem thay đổi**, nhưng không phải cách duy nhất để xuất bản một điều khoản đang áp dụng. Nếu người dùng chỉ cần biết quy định hiện tại, một bản rõ ràng thường hiệu quả hơn:

```html
<!-- Bản chính sách hiện hành -->
<p>Mức tiền cọc hiện tại là một tháng tiền thuê.</p>
<a href="/lich-su-chinh-sach">Xem lịch sử thay đổi chính sách</a>
```

Với trang đối chiếu hai phiên bản, dùng `del`/`ins` để chỉ ra đoạn nào đã xóa và đã thêm. Không nên làm người đọc lẫn lộn giữa **văn bản đã bị loại bỏ** và **quy định hiện hành**.

## 6. Chọn đúng phần tử trong từng tình huống

Một số đoạn văn có vẻ giống nhau vì đều có chữ nhỏ, tô màu hoặc gạch ngang. Hãy chọn dựa trên câu hỏi **“Thông tin này đang đóng vai trò gì?”**

| Tình huống | Phần tử phù hợp | Vì sao |
| --- | --- | --- |
| Ghi chú phí gửi xe dưới bảng giá thuê | `small` | Ghi chú phụ làm rõ thông tin chính. |
| Từ “cọc” khớp truy vấn trong danh sách kết quả | `mark` | Đoạn được đánh dấu vì liên quan tới truy vấn. |
| Mức giá cũ hiện không còn áp dụng | `s` | Thông tin từng đúng nhưng đã lỗi thời. |
| Câu “Khách phải thanh toán trước 7 ngày” bị gỡ khỏi bản sửa | `del` | Ghi lại phần nội dung bị xóa của tài liệu. |
| Câu “Khách có thể thanh toán bằng chuyển khoản” được bổ sung | `ins` | Ghi lại phần nội dung được thêm vào tài liệu. |
| Câu “Không chia sẻ mã xác thực” cần cảnh báo mạnh | `strong` | Mang tính cảnh báo quan trọng, không phải chỉ là nội dung được tìm thấy. |
| Một cụm từ cần nhấn trọng âm trong lập luận | `em` | Thể hiện trọng tâm khi diễn đạt câu. |
| Một ô trong bảng cần chữ nhỏ hơn | CSS `font-size` | Đó là nhu cầu trình bày; bản chất dữ liệu không phải “chú thích nhỏ”. |

**Ví dụ cần phân tích kỹ:** Giá cũ trong chương trình giảm giá thường dùng `s` nếu đó là mức giá **đã từng áp dụng** nhưng không còn là giá hiện tại. Nếu một nhóm đang xem lịch sử chỉnh sửa **tài liệu công bố bảng giá**, họ có thể dùng `del` để chỉ phần bị xóa và `ins` để chỉ phần được thêm trong lần sửa văn bản. Hai tình huống nhìn giống nhau nhưng mô tả hai điều khác nhau: **trạng thái dữ liệu** và **lịch sử biên tập**.

## 7. Ví dụ HTML hoàn chỉnh: thông tin phòng và ghi nhận cập nhật

Ví dụ dưới đây kết hợp các sắc thái thông tin trong một trang có cấu trúc ngữ nghĩa:

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng 101 – Thông tin và cập nhật | Nhà Trọ Ví Dụ</title>
    <style>
      mark {
        background: #fff2b0;
        color: #242424;
      }
    </style>
  </head>
  <body>
    <header>
      <h1>Thông tin phòng 101</h1>
      <nav aria-label="Điều hướng trang">
        <a href="#gia-thue">Giá thuê</a>
        <a href="#cap-nhat">Cập nhật điều khoản</a>
      </nav>
    </header>

    <main>
      <article>
        <h2 id="gia-thue">Giá thuê</h2>
        <p>
          Giá cũ: <s>5.500.000 đồng/tháng</s>.
          Giá hiện tại: <strong>5.000.000 đồng/tháng</strong>.
        </p>
        <p>
          <small>
            Chi phí điện, nước và gửi xe có thể được tính riêng;
            hãy xác nhận trước khi ký hợp đồng.
          </small>
        </p>

        <h2>Thông tin nổi bật</h2>
        <p>
          Kết quả tìm kiếm cho “cửa sổ”:
          Phòng có <mark>cửa sổ</mark> đón ánh sáng tự nhiên.
        </p>
      </article>

      <section id="cap-nhat" aria-labelledby="tieu-de-cap-nhat">
        <h2 id="tieu-de-cap-nhat">Cập nhật điều khoản</h2>
        <p>
          Lịch phản hồi yêu cầu xem phòng:
          <del datetime="2026-12-15">trong 48 giờ</del>
          <ins datetime="2026-12-15">trong 24 giờ</ins>.
        </p>
        <p>
          Quy định hiện hành: phản hồi trong 24 giờ.
          Nội dung được sửa ngày
          <time datetime="2026-12-15">15/12/2026</time>.
        </p>
      </section>
    </main>

    <footer>
      <p><small>Ví dụ minh họa, không phải thông tin cho thuê thực tế.</small></p>
    </footer>
  </body>
</html>
```

### Từng phần truyền đạt điều gì?

1. `<s>` nói giá 5.500.000 đồng **không còn áp dụng**; `<strong>` khiến giá hiện tại nổi bật vì quan trọng cho quyết định của người đọc.
2. `<small>` chứa điều kiện chi phí đi kèm, được trình bày như ghi chú nhưng vẫn là thông tin phải đọc được.
3. `<mark>` đánh dấu từ khớp truy vấn “cửa sổ”, giúp người dùng liên hệ kết quả với tiêu chí tìm kiếm.
4. `<del>` và `<ins>` ghi lại nội dung **trước/sau của lần sửa**; `datetime` ghi ngày sửa. Câu “Quy định hiện hành” giúp xác định điều kiện đang áp dụng.
5. `<time datetime="2026-12-15">` ghi ngày theo dạng máy đọc được và dạng hiển thị dễ đọc; thuộc tính `datetime` của `time` khác về mục đích với thời điểm chỉnh sửa của `del`/`ins`.
6. Các liên kết có `href` trỏ đến `id` thật, nên điều hướng trong trang vẫn hoạt động khi JavaScript bị tắt.

Ví dụ này giả định giá và ngày tháng để dạy HTML. Một ứng dụng thật phải lấy dữ liệu từ nguồn đáng tin cậy và cập nhật nội dung hiển thị khi dữ liệu thay đổi.

## 8. Hỗ trợ tiếp cận và khả năng hoạt động khi tải chậm

### Đừng phụ thuộc hoàn toàn vào kiểu gạch hoặc màu sắc

Kiểu mặc định của `s` và `del` đều có thể là chữ gạch ngang, trong khi `ins` có thể có gạch chân; không phải công nghệ hỗ trợ nào cũng luôn đọc rõ “bị xóa” và “được thêm”. Vì vậy:

- Nêu rõ **“giá cũ”**, **“giá hiện tại”**, **“nội dung đã bỏ”**, **“quy định hiện hành”** khi ngữ cảnh có thể gây hiểu nhầm.
- Với những thay đổi quan trọng, bổ sung câu giải thích bằng văn bản hoặc trình bày bảng “Trước khi sửa / Sau khi sửa” để người đọc không phải suy diễn từ nét gạch.
- Đừng chỉ dùng màu đỏ cho điều khoản cũ và màu xanh cho điều khoản mới. Màu sắc không đủ để truyền đạt sự khác biệt cho tất cả mọi người.
- Gạch chân một đoạn chỉ để tạo kiểu bằng CSS có thể khiến người đọc tưởng đó là liên kết; với thao tác điều hướng, hãy dùng `a href` thật.
- Nếu phải giảm cỡ chữ trong `small`, cần kiểm tra khả năng phóng to, tương phản và độ dễ đọc trên màn hình nhỏ.

Ví dụ cung cấp bản giải thích độc lập với cách trình bày:

```html
<p>
  Thời gian xử lý:
  <del>5 ngày làm việc</del>
  <ins>3 ngày làm việc</ins>.
</p>
<p>
  Quy định mới rút thời gian xử lý từ 5 ngày xuống 3 ngày làm việc.
</p>
```

Câu thứ hai vẫn rõ nghĩa nếu người đọc không nhìn thấy nét gạch hoặc nếu một trình đọc màn hình không công bố vai trò chỉnh sửa theo cách mong đợi.

### HTML trước, kiểu và tương tác sau

Trình duyệt nhận mã HTML, phân tích các thẻ và tạo cây DOM. Những phần tử trên là **HTML gốc**, không đòi hỏi JavaScript để tạo ý nghĩa hoặc xuất hiện. Nếu stylesheet bị lỗi, nội dung vẫn tồn tại trong DOM và trình duyệt thường áp dụng kiểu mặc định. Nếu JavaScript tải chậm, phần văn bản và liên kết được viết sẵn vẫn có thể sử dụng.

```text
HTML nhận được
  └─ Trình phân tích HTML → DOM
       ├─ small: ghi chú phụ
       ├─ mark: đoạn liên quan đến tìm kiếm
       ├─ s: nội dung không còn đúng
       ├─ del: nội dung bị xóa khi sửa tài liệu
       └─ ins: nội dung được thêm khi sửa tài liệu

CSS → thay đổi cách hiển thị các phần tử
JavaScript → có thể cập nhật DOM nếu cần
```

Khi ứng dụng sinh giá hoặc lịch sử chỉnh sửa sau khi gọi API, nên có trạng thái tải và phương án lỗi rõ ràng, tránh để người dùng đọc một giá cũ mà không biết dữ liệu có đang được cập nhật hay không. Nếu nội dung cốt lõi đã biết khi trả trang, hãy đưa nội dung đó vào HTML ban đầu khi phù hợp với kiến trúc hệ thống.

**Lưu ý khi xử lý DOM bằng JavaScript:** `textContent` của vùng có cả `del` và `ins` thường gồm văn bản của **cả hai phiên bản**. Đừng coi chuỗi nối này là chính sách hiện hành.

```html
<p id="quy-dinh">
  <del>48 giờ</del>
  <ins>24 giờ</ins>
</p>
```

```js
const doan = document.getElementById('quy-dinh');
console.log(doan.textContent.trim()); // Có cả “48 giờ” và “24 giờ”.
```

Nếu ứng dụng cần dữ liệu hiện hành để tính toán hoặc gửi biểu mẫu, hãy lấy giá trị từ nguồn dữ liệu có cấu trúc của ứng dụng, không suy đoán bằng cách ghép toàn bộ văn bản từ vùng thể hiện bản sửa.

## 9. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Dùng `small` cho mọi đoạn để tiết kiệm diện tích. | Thay đổi ngữ nghĩa một cách vô cớ và có thể khiến chữ khó đọc. | Dùng CSS cho cỡ chữ; `small` chỉ cho chú thích phụ đúng nghĩa. |
| Dùng `mark` để tô mọi tiêu đề hoặc cảnh báo. | Lẫn lộn sự liên quan trong ngữ cảnh với mức độ quan trọng. | Dùng tiêu đề, `strong` hoặc CSS theo mục đích thực. |
| Dùng `s` để biểu diễn một câu vừa bị xóa khỏi bản sửa. | Không nói rõ đây là thao tác chỉnh sửa tài liệu. | Dùng `del` cho phần đã xóa và `ins` cho phần thêm khi cần. |
| Dùng `del` cho giá cũ trong mọi trường hợp. | Có thể gợi ý đang công bố bản so sánh chỉnh sửa tài liệu. | Giá đã hết hiệu lực thường phù hợp với `s`. |
| Dùng `ins` thay cho liên kết vì trình duyệt gạch chân. | Không tạo khả năng điều hướng. | Dùng `a href` cho liên kết. |
| Ghi `datetime="15/12/2026"` trên `del`/`ins`. | Không đúng định dạng ngày được thuộc tính chấp nhận. | Dùng giá trị chuẩn như `2026-12-15`. |
| Chỉ đặt `cite` rồi cho rằng người đọc nhấp được. | `cite` không tạo liên kết hiển thị. | Cung cấp liên kết `a href` riêng khi cần. |
| Chỉ dùng gạch ngang/gạch chân để người dùng hiểu bản nào còn hiệu lực. | Kiểu hiển thị và cách công nghệ hỗ trợ công bố có thể khác nhau. | Ghi nhãn “cũ / hiện tại”, thêm câu giải thích. |

## 10. Thực hành: chọn phần tử theo đúng sắc thái

Một trang giới thiệu phòng đang có đoạn mã:

```html
<main>
  <h1>Phòng 203</h1>
  <p>Giá trước đây: <del>6.000.000 đồng/tháng</del></p>
  <p>Giá hiện tại: 5.700.000 đồng/tháng</p>
  <p><mark>Điều kiện:</mark> Chưa gồm điện và nước.</p>
  <p>Thời gian phản hồi: <s>72 giờ</s> 24 giờ.</p>
  <p><u>Bấm vào đây để liên hệ</u></p>
</main>
```

Giả sử dữ kiện của trang như sau:

1. Giá 6.000.000 đồng/tháng là **giá niêm yết cũ**, hiện đã thay đổi thành 5.700.000 đồng/tháng; người biên tập không trình bày lịch sử sửa tài liệu giá.
2. Câu “Chưa gồm điện và nước” chỉ là ghi chú điều kiện của giá, không phải kết quả tìm kiếm.
3. Văn bản quy định phản hồi đã được sửa ngày **15/12/2026** từ “72 giờ” thành “24 giờ”; trang muốn thể hiện cả phiên bản cũ và mới.
4. Đường dẫn liên hệ là `/lien-he` và đích này có thật trong ứng dụng ví dụ.

**Yêu cầu:**

1. Chỉ ra những lựa chọn phần tử chưa khớp ngữ nghĩa trong mã ban đầu.
2. Dùng `s` để biểu diễn giá cũ; dùng `small` cho ghi chú điều kiện, giữ nó dễ đọc.
3. Biểu diễn thao tác sửa quy định bằng `del` và `ins`, có `datetime` đúng định dạng.
4. Đổi đoạn “Bấm vào đây” thành liên kết có văn bản mô tả rõ mục đích.
5. Giải thích vì sao chỉ nhìn thấy gạch ngang hoặc tô màu là chưa đủ cho khả năng tiếp cận.

### Đáp án gợi ý

```html
<main>
  <h1>Phòng 203</h1>

  <p>
    Giá trước đây: <s>6.000.000 đồng/tháng</s>.
    Giá hiện tại: <strong>5.700.000 đồng/tháng</strong>.
  </p>
  <p>
    <small>Giá trên chưa bao gồm điện và nước.</small>
  </p>

  <h2>Cập nhật quy định phản hồi</h2>
  <p>
    Thời gian phản hồi:
    <del datetime="2026-12-15">72 giờ</del>
    <ins datetime="2026-12-15">24 giờ</ins>.
  </p>
  <p>
    Quy định hiện tại: phản hồi trong 24 giờ;
    được cập nhật ngày 15/12/2026.
  </p>

  <p><a href="/lien-he">Liên hệ để hỏi về phòng 203</a></p>
</main>
```

**Giải thích:** Giá cũ dùng `s` vì không còn áp dụng; ghi chú phí dùng `small` vì đóng vai trò phụ; thay đổi câu quy định dùng `del`/`ins` vì đó là một thao tác biên tập rõ ràng. Từ “Điều kiện” không có lý do để dùng `mark`, vì đoạn đó không đang được đánh dấu để tham chiếu hay khớp truy vấn. Liên kết phải là `a` với `href`. Văn bản “Quy định hiện tại” giúp người dùng hiểu chính sách áp dụng mà không cần dựa vào dấu gạch của trình duyệt.

### Tự kiểm chứng trong trình duyệt

1. Đặt lời giải trong một tệp HTML đầy đủ với `<!doctype html>`, `html lang="vi"`, `head` chứa `meta charset="utf-8"`, và `body`.
2. Mở trang, dùng DevTools → **Elements** để xác nhận các phần tử có mặt trong DOM, quan sát `datetime` trên `del`/`ins`.
3. Tắt CSS hoặc chặn stylesheet: nội dung có còn rõ “giá trước đây”, “giá hiện tại”, “quy định hiện tại” không?
4. Tắt JavaScript rồi tải lại: đoạn văn và liên kết vẫn có thể đọc và sử dụng theo hành vi HTML gốc không?
5. Phóng to trang hoặc sử dụng công cụ đọc màn hình (nếu có): thông tin quan trọng có bị phụ thuộc vào nét gạch, màu sắc hoặc chữ quá nhỏ không?

## Ghi nhớ

`small` đánh dấu **chú thích phụ**; `mark` đánh dấu **đoạn liên quan trong ngữ cảnh**; `s` biểu đạt **thông tin không còn chính xác/phù hợp**; `del` và `ins` ghi nhận **xóa và thêm trong quá trình sửa tài liệu**. Chọn phần tử dựa trên ý nghĩa cần truyền đạt, viết rõ bản cũ và bản đang áp dụng khi có thể gây nhầm lẫn, và giữ nội dung quan trọng hiện diện trong HTML để trang vẫn hữu ích khi tài nguyên tải chậm hoặc gặp lỗi.
