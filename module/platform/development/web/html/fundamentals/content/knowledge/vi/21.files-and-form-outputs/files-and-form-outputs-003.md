# `capture` và khác biệt của môi trường thiết bị

Một biểu mẫu đăng ký thực hành HTML có thể yêu cầu người học đính kèm **ảnh chụp một trang ghi chú**. Trên điện thoại, người học muốn chụp bằng camera sau; trên máy tính xách tay, người khác chỉ có ảnh đã lưu và muốn chọn từ thư mục. Cùng một đoạn HTML có thể tạo trải nghiệm khác nhau trên hai thiết bị.

Để gợi ý trình duyệt sử dụng cơ chế ghi hình hoặc ghi âm của thiết bị, HTML có thuộc tính **`capture`** trên `<input type="file">`. Ví dụ:

```html
<form action="/bai-tap/nop-anh"
      method="post"
      enctype="multipart/form-data">
  <label for="anh-ghi-chu">Ảnh ghi chú của bạn</label>
  <input id="anh-ghi-chu"
         name="photo"
         type="file"
         accept="image/*"
         capture="environment"
         required>

  <button type="submit">Nộp ảnh</button>
</form>
```

Trong ví dụ, `capture="environment"` **ưu tiên gợi ý** camera hướng ra bên ngoài (thường là camera sau), chứ **không phải mệnh lệnh buộc trình duyệt mở đúng camera đó**. Trên thiết bị không hỗ trợ cơ chế này, điều khiển có thể hoạt động như **bộ chọn tệp thông thường**. Và ngay cả khi camera được mở, **ảnh không tự động được gửi lên máy chủ**: người dùng vẫn cần hoàn thành thao tác chọn/nhận tệp và gửi form.

Đây là bài thuộc chương **Tệp và kết quả biểu mẫu** của mô-đun **WEB_HTML**. Ta sẽ tìm hiểu HTML có ngữ nghĩa, cơ chế trình duyệt chọn tài nguyên đầu vào, sự khác nhau giữa hệ điều hành/trình duyệt, quyền riêng tư và cách giữ biểu mẫu sử dụng được khi JavaScript, camera hoặc mạng gặp sự cố.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `capture` là gợi ý cho **cơ chế thu nhận media** của `input type="file"`, không phải API điều khiển camera.
2. Phân biệt `capture="user"`, `capture="environment"` và trường hợp không khai báo `capture`.
3. Hiểu vì sao cần kết hợp `capture` với `accept="image/*"`, `video/*` hoặc `audio/*` tùy nhu cầu.
4. Dự đoán những khác biệt có thể xảy ra trên điện thoại, máy tính bảng, desktop, trình duyệt và phần cứng khác nhau.
5. Xây dựng form POST có `enctype="multipart/form-data"`, `name`, `label` và nút gửi thật.
6. Kiểm tra tệp được chọn qua `HTMLInputElement.files` mà không giả định trình duyệt luôn mở camera.
7. Phân biệt **chọn/chụp tệp**, **xem trước tệp** và **tải tệp lên máy chủ**.
8. Thiết kế phương án fallback rõ ràng cho người chỉ có tệp có sẵn hoặc không cấp quyền camera.
9. Nhận biết khác biệt giữa `capture` và `navigator.mediaDevices.getUserMedia()`.
10. Kiểm thử khả năng tiếp cận, định dạng ảnh, kích thước file, dữ liệu riêng tư và tình huống mạng lỗi.
11. Hoàn thành bài thực hành với yêu cầu không phụ thuộc vào một thiết bị hay một trình duyệt cụ thể.

## 2. Nền tảng: `<input type="file">` chọn tệp như thế nào?

Trước khi thêm `capture`, hãy hiểu điều khiển tải tệp gốc:

```html
<form action="/tai-len"
      method="post"
      enctype="multipart/form-data">
  <label for="tai-lieu">Chọn tệp đính kèm</label>
  <input id="tai-lieu"
         name="attachment"
         type="file">

  <button type="submit">Gửi tệp</button>
</form>
```

Khi người dùng tương tác với điều khiển `type="file"`:

1. Trình duyệt/hệ điều hành mở giao diện cho phép người dùng chọn một hoặc nhiều tệp, tùy cấu hình.
2. Sau khi có lựa chọn hợp lệ, trình duyệt lưu thông tin về tệp đã được người dùng chọn trong điều khiển.
3. Khi gửi form, trường có `name="attachment"` đóng góp phần dữ liệu tệp vào yêu cầu theo kiểu mã hóa thích hợp.
4. Máy chủ nhận yêu cầu, **tự kiểm tra** định dạng, kích thước, quyền và nội dung thực của tệp.
5. Máy chủ quyết định chấp nhận hay từ chối rồi trả thông báo tương ứng.

Sơ đồ:

```text
Người dùng ── chọn hoặc chụp ──> input[type=file]
                                       |
                                       v
                                  FileList
                                       |
                                  Gửi biểu mẫu
                                       |
                                       v
                              HTTP POST multipart
                                       |
                                       v
                              Máy chủ kiểm tra
                                       |
                                  +----+----+
                                  |         |
                                Hợp lệ   Từ chối
                                  |         |
                                  v         v
                               Lưu/xử lý  Báo lỗi
```

Điều khiển file **không tự tải nội dung lên server** ngay khi người dùng vừa chọn tệp, trừ khi ứng dụng chủ động lập trình một quy trình gửi riêng. Trong form HTML thông thường, việc gửi xảy ra khi người dùng kích hoạt nút submit.

### Vai trò của `name`, `id` và `label`

```html
<label for="anh-bai-tap">Ảnh bài tập</label>
<input id="anh-bai-tap" name="photo" type="file">
```

- `id="anh-bai-tap"` kết nối điều khiển với nhãn `label for`.
- `name="photo"` xác định tên trường được gửi đến máy chủ.
- `type="file"` tạo cơ chế chọn tệp.
- Nhãn “Ảnh bài tập” giúp người dùng hiểu mục đích của điều khiển, kể cả khi giao diện chọn tệp khác nhau theo nền tảng.

**Có `id` mà thiếu `name`** là lỗi phổ biến: form vẫn hiển thị điều khiển, nhưng máy chủ có thể không nhận được trường tệp mong muốn.

## 3. `capture` là gì và thuộc tính này áp dụng ở đâu?

`capture` thuộc cơ chế **HTML Media Capture**, mở rộng cách một điều khiển tải tệp có thể yêu cầu trình duyệt ưu tiên **tạo một tệp media mới** từ thiết bị, thay vì chỉ chọn tệp đã có.

Mẫu chuẩn:

```html
<input
  type="file"
  name="photo"
  accept="image/*"
  capture="environment">
```

Ở đây có ba lớp ý nghĩa:

- `type="file"`: đây vẫn là **điều khiển chọn tệp**.
- `accept="image/*"`: ứng dụng mong đợi **tệp hình ảnh**.
- `capture="environment"`: **gợi ý** môi trường thu nhận hướng ra ngoài, thường là camera sau, nếu thiết bị/trình duyệt có cơ chế phù hợp.

Điều cần hiểu chính xác:

- `capture` **chỉ có ý nghĩa đối với `input` ở trạng thái `type="file"`**.
- Nó được thiết kế để đi cùng `accept` khai báo kiểu media có cơ chế thu nhận tương ứng.
- Nó không làm camera mở ngay khi HTML được phân tích thành DOM.
- Nó không bảo đảm rằng yêu cầu camera được chấp thuận.
- Nó không cung cấp luồng hình ảnh liên tục để JavaScript tự phân tích từng khung hình.
- Nó không quyết định tệp nào được máy chủ chấp nhận; phần đó là trách nhiệm của máy chủ.

### `capture` không phải thuộc tính boolean theo mô hình hiện hành

Tài liệu lịch sử từng dùng `capture` như một thuộc tính boolean chỉ biểu thị mong muốn thu nhận media. Theo mô hình hiện hành, thuộc tính này nhận những giá trị liệt kê như `user` và `environment`.

Không viết:

```html
<!-- Không phải cú pháp mô tả rõ camera ưu tiên -->
<input type="file"
       accept="image/*"
       capture="true">
```

Giá trị `true` không có nghĩa “mở camera”. Nếu cần ưu tiên camera sau, dùng `capture="environment"`. Nếu cần camera hướng về người dùng, dùng `capture="user"`.

Trường hợp `capture` không có giá trị hoặc có giá trị không được công nhận thường để trình duyệt xử lý theo mặc định riêng; **không suy ra một loại camera cụ thể**.

## 4. Hai giá trị: `user` và `environment`

| Giá trị | Hướng thiết bị được ưu tiên | Tình huống điển hình |
| --- | --- | --- |
| `capture="user"` | Hướng về người dùng | Ảnh chân dung tự chụp, ảnh đại diện, video tự giới thiệu |
| `capture="environment"` | Hướng ra môi trường | Chụp tài liệu, bảng viết, đồ vật, ảnh hiện trường |
| Không có `capture` | Để trình duyệt chọn cách tương tác mặc định | Chọn ảnh, âm thanh hoặc video đã có, hoặc tùy nền tảng vẫn có tùy chọn chụp |
| Giá trị rỗng/không hợp lệ | Hành vi do trình duyệt quyết định | Không nên dùng khi cần diễn đạt hướng camera rõ |

### Ví dụ A: ưu tiên camera trước

```html
<label for="chan-dung">Ảnh chân dung</label>
<input
  id="chan-dung"
  name="portrait"
  type="file"
  accept="image/*"
  capture="user">
```

Nếu môi trường hỗ trợ, giao diện có thể ưu tiên camera trước. Nhưng thiết bị không có camera trước, trình duyệt không hỗ trợ hoặc người dùng không cấp quyền thì kết quả có thể là **cơ chế khác**, không phải một lỗi HTML chắc chắn.

### Ví dụ B: ưu tiên camera sau

```html
<label for="anh-bang">Ảnh bảng viết</label>
<input
  id="anh-bang"
  name="boardPhoto"
  type="file"
  accept="image/*"
  capture="environment">
```

Thiết kế này hợp lý khi người học thường chụp giấy hoặc bảng bằng điện thoại. Tuy nhiên, trên laptop có webcam hướng về người dùng, trình duyệt có thể vẫn mở bộ chọn tệp hoặc chọn thiết bị thu nhận sẵn có thay vì “camera sau” không tồn tại.

### Vì sao không được hứa “bắt buộc dùng camera sau”?

Giá trị hướng camera là **preferred facing mode** (*hướng ưu tiên*). Chuẩn cho phép trình duyệt sử dụng phương án mặc định nếu không hỗ trợ thiết bị có hướng yêu cầu. Thêm `capture="environment"` không biến một laptop không có camera sau thành thiết bị có camera sau.

Do đó, nội dung hướng dẫn người dùng nên nói “Có thể mở camera của thiết bị, ưu tiên camera sau khi được hỗ trợ” thay vì “Bấm để chắc chắn mở camera sau”.

## 5. `accept` và `capture` phối hợp như thế nào?

`accept` mô tả **những loại tệp ứng dụng muốn nhận**; `capture` mô tả **hướng ưu tiên khi thu nhận tệp media mới**.

| Tình huống | `accept` | `capture` | Mục đích |
| --- | --- | --- | --- |
| Chụp giấy ghi chú | `image/*` | `environment` | Ưu tiên camera hướng ra ngoài |
| Chụp chân dung | `image/*` | `user` | Ưu tiên camera hướng về người dùng |
| Quay video mô tả sản phẩm | `video/*` | `environment` | Ưu tiên camera hướng ra môi trường |
| Ghi âm lời giới thiệu | `audio/*` | Có thể dùng `user` hoặc để mặc định | Yêu cầu cơ chế thu âm khi hỗ trợ; hướng camera không phải nội dung cốt lõi của micro |
| Chọn tài liệu PDF | `application/pdf` | Không khai báo | Không có ý nghĩa thiết thực để yêu cầu camera |
| Chọn ảnh có sẵn | `image/*` | Không khai báo | Ưu tiên bộ chọn tệp/media mặc định |

Các giá trị `image/*`, `video/*` và `audio/*` mô tả nhóm MIME type. Trên nhiều thiết bị di động, chúng cho phép hệ điều hành xác định ứng dụng camera hoặc ghi âm phù hợp.

### Ví dụ quay video

```html
<label for="video-gioi-thieu">Video giới thiệu</label>
<input id="video-gioi-thieu"
       name="introVideo"
       type="file"
       accept="video/*"
       capture="user">
```

Trình duyệt có thể đề xuất quay video bằng camera hướng về người dùng. Nhưng khả năng quay, giới hạn thời lượng, mã hóa video và cách xác nhận tệp đều phụ thuộc hệ điều hành và trình duyệt.

### Ví dụ ghi âm

```html
<label for="ghi-am">Ghi âm nhận xét về bài học</label>
<input id="ghi-am"
       name="voiceNote"
       type="file"
       accept="audio/*"
       capture="user">
```

Ví dụ gợi ý bộ thu âm phù hợp. Không diễn giải `user` như một bảo đảm về “micro ở phía trước”: nhiều thiết bị chỉ có một hoặc nhiều micro có cơ chế lựa chọn riêng, không tương ứng trực tiếp với hai hướng camera.

### `accept` không bảo đảm định dạng tệp cuối cùng

Dù `accept="image/*"`, thiết bị có thể tạo tệp JPEG, PNG, HEIC/HEIF hoặc định dạng khác tùy hệ thống. Máy chủ không nên giả định mọi ảnh chụp đều là `.jpg`.

**`accept` chỉ là gợi ý/lọc trong giao diện chọn tệp**, không thay kiểm tra phía máy chủ. Người dùng hoặc công cụ gửi HTTP khác có thể cung cấp dữ liệu không khớp mong đợi.

## 6. Khác biệt giữa trình duyệt desktop và thiết bị di động

Điểm cốt lõi của bài này là: **HTML giống nhau không bảo đảm giao diện thiết bị giống nhau**.

| Môi trường | Điều có thể quan sát | Điều không nên khẳng định |
| --- | --- | --- |
| Điện thoại có camera trước và sau | Giao diện có thể mở camera hoặc hỏi chọn nguồn; `environment` có thể ưu tiên camera sau | Chắc chắn mở thẳng camera sau trên mọi trình duyệt |
| Điện thoại chỉ có một camera phù hợp | Dùng camera hiện có hoặc hành vi mặc định | `capture="user"` chắc chắn hoạt động đúng hướng |
| Máy tính bảng | Có thể có tùy chọn chụp, chọn từ thư viện hoặc chọn tệp | Luôn giống điện thoại của cùng hãng |
| Laptop có webcam | Thường thấy bộ chọn tệp thông thường; có môi trường hỗ trợ thu nhận media | Mọi laptop đều có hành vi giống nhau |
| Desktop không có camera | Thường rơi về bộ chọn tệp | Có `capture` là bắt buộc yêu cầu bật camera |
| Trình duyệt chưa hỗ trợ `capture` | `input type="file"` vẫn có thể chọn tệp | Form sẽ hỏng hoàn toàn |
| Môi trường không cấp quyền camera | Có thể từ chối, hủy hoặc dùng nguồn file khác | HTML tự vượt qua yêu cầu quyền |

Những khác biệt có thể đến từ:

- Phiên bản trình duyệt và engine.
- Hệ điều hành, phiên bản hệ điều hành.
- Quyền camera hoặc micro.
- Số lượng và kiểu camera.
- Trình duyệt đang chạy như app độc lập, tab trong ứng dụng khác hoặc webview.
- Cách hệ điều hành cung cấp giao diện file picker/media picker.
- Chính sách doanh nghiệp, hạn chế thiết bị và quyền riêng tư.
- Hệ thống có hay không ứng dụng ghi âm/quay phim phù hợp.

### Không kiểm thử bằng cách chỉ giả lập viewport điện thoại

DevTools có thể thu nhỏ viewport thành 390 CSS px nhưng **không biến desktop thành điện thoại thật**. Một trình duyệt desktop vẫn sử dụng bộ chọn tệp và cơ chế thiết bị của môi trường desktop.

Muốn kiểm tra `capture`, hãy dùng **thiết bị vật lý và trình duyệt mục tiêu**, ghi nhận quan sát thay vì đoán dựa trên kích thước viewport.

## 7. `capture` là gợi ý, không phải mệnh lệnh mở thiết bị

HTML Media Capture cho phép tác nhân người dùng (*user agent*) quyết định cách trình bày giao diện thu nhận media. Nó có thể:

1. Hiển thị lựa chọn “Chụp ảnh” / “Chọn từ thư viện”.
2. Mở trực tiếp ứng dụng camera trên một số thiết bị.
3. Sử dụng camera mặc định khi hướng mong muốn không có.
4. Chỉ hiển thị file picker.
5. Không cung cấp cơ chế capture nếu hệ thống không hỗ trợ hoặc loại tệp không phù hợp.

Mặc dù thuộc tính được khai báo tường minh, **người dùng vẫn phải giữ quyền kiểm soát thao tác chọn/chụp**. Trang web không có quyền tự động bật camera và thu tệp chỉ vì parser đã gặp `capture`.

### Minh họa cùng HTML, hai trải nghiệm hợp lệ

```html
<input type="file"
       name="photo"
       accept="image/*"
       capture="environment">
```

```text
Điện thoại A:
  Chọn điều khiển
  → Camera có thể mở
  → Người dùng chụp và xác nhận
  → Tệp được chọn trong input

Laptop B:
  Chọn điều khiển
  → Hộp thoại duyệt thư mục
  → Người dùng chọn ảnh có sẵn
  → Tệp được chọn trong input

Cả hai:
  → Form vẫn cần thao tác gửi
  → Máy chủ kiểm tra tệp sau khi nhận
```

Cả hai luồng đều có thể phù hợp với mục tiêu **nhận một tệp ảnh do người dùng lựa chọn**.

## 8. Ba cách thiết kế UX: chọn tệp, chụp ảnh và phương án linh hoạt

### Phương án A — Một điều khiển chọn ảnh, không yêu cầu hướng camera

```html
<label for="anh">Chọn hoặc chụp ảnh bài tập</label>
<input id="anh"
       name="photo"
       type="file"
       accept="image/*">
```

Ưu điểm:

- Đơn giản, tương thích tốt với cơ chế chọn tệp gốc.
- Trên một số thiết bị di động, picker vẫn có thể cung cấp tùy chọn mở camera.
- Không hạn chế người dùng buộc phải chụp ảnh ngay.

Phù hợp khi **ảnh đã có hoặc ảnh mới chụp đều được chấp nhận**.

### Phương án B — Gợi ý ưu tiên chụp tài liệu

```html
<label for="chup-anh">Chụp ảnh tài liệu (nếu thiết bị hỗ trợ)</label>
<input id="chup-anh"
       name="photo"
       type="file"
       accept="image/*"
       capture="environment">
```

Ưu điểm: giúp tác vụ chụp tại chỗ nhanh hơn trên một số thiết bị.

Nhược điểm: một số trình duyệt di động có thể ưu tiên chế độ chụp **thay vì cho phép chọn ảnh có sẵn trong cùng luồng**. Đó là lý do **không nên hứa** phương án B chắc chắn hỗ trợ cả hai cách trên mọi nền tảng.

### Phương án C — Hai con đường rõ ràng cho một tác vụ

Nếu sản phẩm bắt buộc phải hỗ trợ **chụp mới** và **chọn ảnh có sẵn**, có thể cung cấp hai form độc lập tới cùng endpoint, thay vì phụ thuộc vào một picker có hành vi không đồng nhất:

```html
<section aria-labelledby="tieu-de-nop">
  <h2 id="tieu-de-nop">Nộp ảnh bài tập</h2>

  <form action="/bai-tap/nop-anh"
        method="post"
        enctype="multipart/form-data">
    <label for="chup-moi">Chụp ảnh mới (nếu hỗ trợ camera)</label>
    <input id="chup-moi"
           type="file"
           name="photo"
           accept="image/*"
           capture="environment"
           required>
    <button type="submit">Nộp ảnh vừa chụp</button>
  </form>

  <form action="/bai-tap/nop-anh"
        method="post"
        enctype="multipart/form-data">
    <label for="chon-co-san">Chọn ảnh đã có trên thiết bị</label>
    <input id="chon-co-san"
           type="file"
           name="photo"
           accept="image/*"
           required>
    <button type="submit">Nộp ảnh có sẵn</button>
  </form>
</section>
```

Hai form độc lập giúp mỗi form chỉ có **một trường `photo` cần nhập**. Nếu đưa hai trường file vào cùng form và đặt cả hai `required`, người dùng sẽ bị yêu cầu cung cấp **hai tệp**, không phải “một trong hai”.

**Lưu ý:** dù chia thành hai form, môi trường có thể không hỗ trợ chụp qua `capture`. Form “Chụp ảnh mới” vẫn có thể hiển thị file picker. Các tên, endpoint và xử lý phía máy chủ phải được thiết kế để không phụ thuộc vào sự khác biệt đó.

## 9. Tác vụ thực tế: form nộp ảnh hoạt động không cần JavaScript

Ví dụ hoàn chỉnh dưới đây là cấu trúc form ưu tiên camera sau nhưng vẫn dựa trên cơ chế file input chuẩn:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Nộp ảnh bài thực hành HTML</title>
</head>
<body>
  <main>
    <h1>Nộp ảnh bài thực hành</h1>

    <p>
      Chụp hoặc chọn một ảnh rõ nét của trang ghi chú.
      Định dạng được hệ thống hỗ trợ: JPEG hoặc PNG,
      dung lượng tối đa 10 MiB.
    </p>

    <form action="/bai-tap/nop-anh"
          method="post"
          enctype="multipart/form-data">
      <div>
        <label for="anh-bai">
          Ảnh bài thực hành
        </label>
        <input
          id="anh-bai"
          name="photo"
          type="file"
          accept="image/*"
          capture="environment"
          aria-describedby="huong-dan-anh"
          required>
      </div>

      <p id="huong-dan-anh">
        Nếu trình duyệt cho phép, bạn có thể chọn ảnh đã lưu
        thay vì chụp mới. Hãy kiểm tra ảnh trước khi nộp.
      </p>

      <div>
        <label for="ghi-chu">Ghi chú (không bắt buộc)</label>
        <textarea id="ghi-chu"
                  name="note"
                  rows="4"></textarea>
      </div>

      <button type="submit">Nộp bài</button>
    </form>
  </main>
</body>
</html>
```

**Phân tích:**

- `type="file"` là cơ sở để nhận tệp.
- `accept="image/*"` giúp picker hướng tới tệp hình ảnh, trong đó có luồng chụp nếu được hỗ trợ.
- `capture="environment"` gợi ý camera hướng ra ngoài.
- `name="photo"` xác định trường mà endpoint `/bai-tap/nop-anh` cần nhận.
- `required` yêu cầu người dùng chọn tệp trước khi gửi theo kiểm tra cơ bản của trình duyệt.
- `method="post"` phù hợp cho tác vụ nộp bài.
- `enctype="multipart/form-data"` cho phép gửi **nội dung tệp** cùng trường văn bản.
- `label` và `aria-describedby` giúp người dùng hiểu yêu cầu.
- Nút `type="submit"` là hành động gửi thật, có thể dùng qua bàn phím.
- Trang hoạt động ở mức HTML ngay cả khi JavaScript bị tắt, **nếu endpoint được triển khai**.

**Giới hạn fallback của mẫu này:** một số môi trường có thể ưu tiên luồng camera và không cho chọn ảnh đã lưu từ cùng điều khiển có `capture`. Nếu bắt buộc phải hỗ trợ cả hai, hãy bổ sung **một đường chọn tệp riêng không có `capture`** như phương án C ở mục 8, thay vì chỉ dựa vào câu hướng dẫn.

### Một điểm cần chỉnh trong triển khai thật

`accept="image/*"` có thể cho phép nhiều định dạng mà máy chủ **không** hỗ trợ, trong khi đoạn hướng dẫn ví dụ chỉ nêu JPEG và PNG. Vì vậy:

- Nếu hệ thống chấp nhận tất cả định dạng ảnh được chọn, hãy xử lý chúng hoặc thông báo rõ các trường hợp không hỗ trợ.
- Nếu chỉ chấp nhận JPEG/PNG, cân nhắc `accept="image/jpeg,image/png,.jpg,.jpeg,.png"` để lọc giao diện tốt hơn.
- Khi đặt `accept` hẹp, hành vi mở camera trên từng thiết bị có thể khác so với `image/*`; phải kiểm thử.
- Dù dùng cách nào, phía máy chủ vẫn phải **xác minh định dạng thực tế** và báo lỗi có thể sửa được.

Đừng ghi “định dạng hỗ trợ: JPEG/PNG” rồi tiếp nhận mọi loại ảnh mà không xử lý lỗi hoặc chuyển đổi phù hợp.

## 10. Tệp được gửi ra sao: POST và `multipart/form-data`

Trường `type="file"` chứa nội dung nhị phân. Với form HTML thông thường, bạn nên dùng:

```html
<form action="/upload"
      method="post"
      enctype="multipart/form-data">
  <label for="tep-anh">Ảnh</label>
  <input id="tep-anh"
         name="photo"
         type="file"
         accept="image/*">
  <button type="submit">Tải lên</button>
</form>
```

Khi gửi, trình duyệt tạo một HTTP request có **body multipart** với các phần dữ liệu. Có thể hình dung:

```text
POST /upload HTTP/1.1
Content-Type: multipart/form-data; boundary=...

--...
Content-Disposition: form-data; name="photo"; filename="ghi-chu.jpg"
Content-Type: image/jpeg

[nội dung byte của tệp]
--...--
```

Mô tả này **chỉ minh họa cấu trúc**, không phải một request HTTP đầy đủ hay boundary cố định. Trình duyệt tự tạo boundary và những header cần thiết khi gửi form.

**Không dùng GET để tải tệp nhị phân lên trong mô hình form này.** Các giá trị của form GET được đưa vào URL theo cơ chế tương ứng, không phải một upload multipart thực sự.

### `capture` không xuất hiện như bằng chứng về nguồn tệp

Máy chủ thường nhận một tệp dưới trường `photo`. HTTP request thông thường **không có bảo đảm đáng tin cậy** rằng tệp đó thật sự được chụp từ camera sau, được chụp ngay lúc này hay đã có sẵn từ trước.

Một client có thể gửi một tệp bất kỳ không cần giao diện HTML. Nếu nghiệp vụ yêu cầu **xác minh nguồn ảnh**, phải có quy trình đáng tin cậy khác, không chỉ dựa vào thuộc tính `capture`.

## 11. Kiểm tra tệp được chọn bằng `input.files`

Sau khi người dùng chọn hoặc chụp thành công, trình duyệt cung cấp danh sách tệp qua thuộc tính DOM `files`:

```html
<label for="anh-kiem-tra">Ảnh cần kiểm tra</label>
<input id="anh-kiem-tra"
       name="photo"
       type="file"
       accept="image/*"
       capture="environment">

<p id="thong-tin-tep" role="status">Chưa chọn tệp.</p>
```

```js
const input = document.querySelector("#anh-kiem-tra");
const status = document.querySelector("#thong-tin-tep");

input.addEventListener("change", () => {
  const file = input.files?.[0];

  if (!file) {
    status.textContent = "Chưa chọn tệp.";
    return;
  }

  const sizeMiB = (file.size / (1024 * 1024)).toFixed(2);

  status.textContent =
    "Đã chọn: " + file.name +
    "; dung lượng: " + sizeMiB + " MiB" +
    "; loại báo cáo: " + (file.type || "không xác định");
});
```

Thông tin có thể đọc:

| Thuộc tính | Ý nghĩa | Có phải bằng chứng tệp hợp lệ? |
| --- | --- | --- |
| `input.files` | Danh sách các `File` hiện được chọn | Không |
| `input.files.length` | Số tệp có trong danh sách | Chỉ cho biết số lượng |
| `file.name` | Tên tệp | Không; có thể bị sửa và có ký tự không mong đợi |
| `file.size` | Số byte | Cần kiểm tra; không bảo đảm nội dung hợp lệ |
| `file.type` | MIME type do môi trường báo cáo | Không đáng tin tuyệt đối; có thể rỗng hoặc sai |
| `file.lastModified` | Thời điểm sửa đổi do môi trường cung cấp | Không xác minh được thời gian chụp thật |

**`change` cho biết lựa chọn đã thay đổi**, không có nghĩa file đã tải lên thành công. Đoạn trên chỉ hiển thị thông tin, không tự gửi tệp.

### Vì sao dùng `textContent`?

Tên tệp do môi trường cung cấp không nên bị đưa vào `innerHTML`. Dùng `textContent` để hiển thị văn bản, tránh vô tình phân tích tên tệp thành HTML.

### `input.value` không chứa đường dẫn thật

```js
const input = document.querySelector("#anh-kiem-tra");

console.log(input.value);
console.log(input.files);
```

Trình duyệt thường biểu diễn giá trị bằng chuỗi như `C:\fakepath\ghi-chu.jpg` vì lý do riêng tư. Đây **không phải** đường dẫn thật đến tệp trên thiết bị; không dùng chuỗi đó để suy ra cấu trúc thư mục.

Trang web không được tự ý gán một đường dẫn tệp thật vào `input.value` để chọn tệp hộ người dùng. Muốn đổi hoặc chọn tệp, phải đi qua cơ chế được trình duyệt cho phép.

## 12. `capture` trong DOM và giới hạn của việc phát hiện hỗ trợ

Thuộc tính `capture` có giao diện DOM phản chiếu:

```html
<input id="capture-test"
       type="file"
       name="image"
       accept="image/*"
       capture="environment">
```

```js
const field = document.querySelector("#capture-test");

console.log(field.type);       // "file"
console.log(field.accept);     // "image/*"
console.log(field.capture);    // "environment" trong môi trường phản chiếu thuộc tính
console.log(field.files);      // FileList, ban đầu chưa có tệp
```

`field.capture` có thể phản ánh chuỗi `environment` nhưng điều đó **không chứng minh** rằng:

- Trình duyệt thực sự hỗ trợ camera capture theo cách bạn cần.
- Camera sau có mặt hoặc được chọn.
- Người dùng đã cấp quyền.
- File hiện được chọn đến từ camera.
- Camera có cùng chất lượng, độ phân giải hoặc định dạng như thiết bị thử nghiệm.

Một kiểm tra như `"capture" in field` hoặc đọc `field.capture` chỉ cho biết **mức hỗ trợ thuộc tính/DOM**, không phải kiểm chứng toàn bộ hành vi thu nhận media.

### Không dùng user-agent sniffing làm nguồn sự thật

`navigator.userAgent` có thể bị giảm thông tin, giả lập hoặc thay đổi. Đừng xây logic kiểu “nếu chuỗi chứa Android thì chắc chắn camera sau mở” hay “nếu iOS thì ảnh là JPEG”.

Hãy:

1. Bắt đầu từ `input type="file"` hoạt động được.
2. Thêm `accept`/`capture` như một gợi ý phù hợp.
3. Giải thích cho người dùng các đường xử lý thay thế.
4. Kiểm thử trên thiết bị thật.
5. Xử lý mọi tệp ở phía máy chủ dựa trên nội dung thực tế.

## 13. Một tệp hay nhiều tệp: `multiple` không đồng nghĩa chụp liên tiếp

Nếu muốn chọn **nhiều tệp** từ thiết bị:

```html
<label for="anh-nhieu">Chọn nhiều ảnh bài tập</label>
<input id="anh-nhieu"
       name="photos"
       type="file"
       accept="image/*"
       multiple>
```

`multiple` là thuộc tính boolean. Nó cho phép chọn nhiều tệp trong những môi trường hỗ trợ; mỗi tệp là một phần của danh sách `input.files`.

Khi muốn **chụp nhiều ảnh**, đừng cho rằng chỉ cần thêm `capture` và `multiple` là mọi trình duyệt sẽ mở một luồng chụp liên tục rồi trả nhiều ảnh:

```html
<!-- Hành vi nhiều ảnh từ camera phụ thuộc nền tảng -->
<input type="file"
       name="photos"
       accept="image/*"
       capture="environment"
       multiple>
```

Trên một số thiết bị, luồng capture có thể trả chỉ **một** tệp dù có `multiple`. Nếu bài nộp cần ba ảnh, nên có giao diện cho người dùng chọn/chụp từng ảnh hoặc một quy trình hỗ trợ nhiều ảnh đã kiểm thử trên môi trường mục tiêu.

### Đọc nhiều file

```js
const input = document.querySelector("#anh-nhieu");

input.addEventListener("change", () => {
  const files = Array.from(input.files || []);

  console.log("Số tệp:", files.length);

  for (const file of files) {
    console.log(file.name, file.size, file.type);
  }
});
```

Máy chủ cần biết tên trường và cách nhận nhiều phần tệp. Không giả định chỉ vì cùng `name="photos"` thì ứng dụng backend tự xử lý thành danh sách nếu chưa được triển khai.

## 14. Hủy thao tác, từ chối quyền và trạng thái chọn cũ

Người dùng có thể:

- Mở camera rồi chọn Hủy.
- Không cấp quyền sử dụng camera.
- Đóng hộp chọn tệp bằng Escape hoặc nút Hủy.
- Quay lại form mà vẫn giữ tệp đã chọn trước đó.
- Mở picker nhưng chọn lại đúng tệp cũ.

Do đó:

- Không giả định mỗi lần nhấp input đều tạo một tệp mới.
- Không giả định sau khi người dùng hủy thì `input.files.length` chắc chắn bằng 0.
- Không thông báo “Đã chụp thành công” chỉ từ sự kiện `click` trên input.
- Chỉ đọc `files` sau khi có lựa chọn và xác nhận dữ liệu thực tế.

Một số trình duyệt có hỗ trợ sự kiện `cancel` cho file input, nhưng **khả năng hỗ trợ và tình huống phát sự kiện có thể khác nhau**; `change` vẫn là sự kiện quan trọng để xử lý lựa chọn mới.

### Trạng thái dành cho người dùng

```html
<label for="tep">Chọn ảnh</label>
<input id="tep"
       type="file"
       name="photo"
       accept="image/*"
       capture="environment">

<p id="ket-qua-chon" role="status">
  Chưa có ảnh được chọn.
</p>
```

```js
const field = document.querySelector("#tep");
const status = document.querySelector("#ket-qua-chon");

field.addEventListener("change", () => {
  const count = field.files?.length ?? 0;

  status.textContent = count
    ? "Đã chọn " + count + " tệp."
    : "Chưa có ảnh được chọn.";
});
```

Không bắt buộc phải dùng JavaScript chỉ để có form hoạt động. Nó chỉ là **nâng cấp trải nghiệm** thông báo trạng thái; trình duyệt vẫn cung cấp UI file input gốc.

## 15. Xem trước ảnh: tiện lợi nhưng không thay xác thực tệp

Với tệp ảnh, ứng dụng có thể cung cấp bản xem trước sau khi người dùng chọn tệp.

Ví dụ minh họa:

```html
<div>
  <label for="preview-input">Ảnh bài tập</label>
  <input id="preview-input"
         type="file"
         name="photo"
         accept="image/*"
         capture="environment">

  <p id="preview-status" role="status">
    Chưa có ảnh.
  </p>

  <img id="preview-image"
       alt="Bản xem trước ảnh bài tập đã chọn"
       width="320"
       hidden>
</div>
```

```js
const input = document.querySelector("#preview-input");
const status = document.querySelector("#preview-status");
const preview = document.querySelector("#preview-image");

let objectURL = null;

function clearPreview() {
  preview.hidden = true;
  preview.removeAttribute("src");

  if (objectURL !== null) {
    URL.revokeObjectURL(objectURL);
    objectURL = null;
  }
}

input.addEventListener("change", () => {
  clearPreview();

  const file = input.files?.[0];

  if (!file) {
    status.textContent = "Chưa có ảnh.";
    return;
  }

  if (!file.type.startsWith("image/")) {
    status.textContent = "Tệp đã chọn không được nhận diện là ảnh.";
    return;
  }

  const maximumBytes = 10 * 1024 * 1024;

  if (file.size > maximumBytes) {
    status.textContent = "Ảnh lớn hơn 10 MiB; vui lòng chọn tệp nhỏ hơn.";
    return;
  }

  objectURL = URL.createObjectURL(file);
  preview.src = objectURL;
  preview.hidden = false;

  status.textContent =
    "Đang xem trước: " + file.name +
    ". Ảnh chưa được nộp lên máy chủ.";
});

window.addEventListener("pagehide", clearPreview);
```

Điều cần nhớ:

1. Bản xem trước sử dụng **đối tượng File người dùng đã chọn**, không tự gửi tệp.
2. `URL.createObjectURL()` tạo URL tạm để trình duyệt xem nội dung tệp cục bộ.
3. `URL.revokeObjectURL()` giúp giải phóng URL cũ khi không còn cần.
4. Việc kiểm tra `file.type`/`file.size` ở trình duyệt phục vụ trải nghiệm; **máy chủ phải kiểm tra lại**.
5. Ảnh có thể không được giải mã nếu định dạng thiết bị tạo ra không được trình duyệt hỗ trợ hiển thị.
6. Dòng trạng thái phải nói rõ **“chưa nộp lên máy chủ”** để không tạo hiểu lầm.
7. Nếu JavaScript lỗi, input và nút submit gốc của form vẫn nên dùng được.
8. Đừng hiển thị hoặc chia sẻ ảnh nhạy cảm nếu người dùng chưa chủ động yêu cầu; bản xem trước cần được thiết kế phù hợp ngữ cảnh.

Trong sản phẩm thực tế, cần xử lý thêm sự kiện tải ảnh thất bại (`error`), giới hạn kích thước ảnh giải mã và trạng thái chọn lại tệp cũ. Ví dụ này tập trung vào nền tảng kiểm tra lựa chọn và xử lý URL tạm.

## 16. Quyền camera, microphone và sự riêng tư

`capture` được thiết kế để sử dụng cơ chế thu nhận media do **trình duyệt và hệ điều hành kiểm soát**. Website không nên tự khởi động camera hoặc microphone ngay khi tải trang.

Các nguyên tắc quan trọng:

- Người dùng phải được thông báo **vì sao** cần ảnh, video hoặc âm thanh.
- Người dùng cần kiểm soát việc chụp/ghi và có thể hủy.
- Chỉ yêu cầu quyền liên quan đến tác vụ thực sự.
- Nếu không chụp được, nên có cách dùng tệp có sẵn hoặc kênh nộp khác khi nghiệp vụ cho phép.
- Không mặc định dùng camera chỉ vì một thiết bị có camera.
- Không lưu, phát lại hoặc gửi nội dung media không cần thiết.
- Dùng **HTTPS** cho các trang gửi dữ liệu cá nhân và tệp tải lên.
- Không giả định một tệp đã chọn đã được gửi; người dùng cần biết thời điểm dữ liệu sẽ rời thiết bị.

### Metadata ảnh và quyền riêng tư

Ảnh chụp bằng thiết bị có thể chứa thông tin phụ như thời gian, mẫu thiết bị, vị trí GPS hoặc dữ liệu EXIF khác. Nội dung metadata thực tế tùy ứng dụng và nền tảng.

Khi thiết kế chức năng nộp ảnh:

1. Giải thích chính sách xử lý ảnh.
2. Tránh yêu cầu metadata không cần thiết.
3. Cân nhắc loại bỏ metadata nhạy cảm trên máy chủ khi có mục đích rõ và quyền xử lý phù hợp.
4. Bảo vệ tệp khi truyền và khi lưu trữ.
5. Không dùng `capture` làm bằng chứng xác thực địa điểm hoặc thời điểm chụp ảnh.

Một tệp ảnh có EXIF không phải bằng chứng đáng tin cậy tuyệt đối về nơi chụp hoặc thời điểm chụp. Không thiết kế quy tắc an ninh chỉ dựa trên trường thông tin có thể bị sửa.

## 17. Kiểm tra an toàn ở máy chủ: bắt buộc, không phụ thuộc `capture`

Máy chủ **không được tin hoàn toàn** vào những thông tin do file input hoặc trình duyệt cung cấp:

| Thông tin | Rủi ro nếu tin tuyệt đối |
| --- | --- |
| `accept="image/*"` | Người gửi khác có thể tải tệp không phải ảnh |
| Phần mở rộng `.jpg` hoặc `.png` | Tệp có thể được đổi tên nhưng nội dung không hợp lệ |
| MIME type từ `file.type`/request | Có thể thiếu, sai hoặc bị giả |
| `file.size` phía client | Chỉ hữu ích để cảnh báo sớm; máy chủ cần giới hạn lại |
| Tên tệp người dùng | Có thể chứa ký tự đặc biệt, trùng tên hoặc đường dẫn giả |
| `capture="environment"` | Không chứng minh tệp chụp bằng camera sau |
| Metadata EXIF | Có thể chứa dữ liệu riêng tư và có thể bị sửa |

Một quy trình tiếp nhận ảnh tối thiểu nên:

1. Xác thực người dùng và quyền nộp bài theo nghiệp vụ.
2. Giới hạn dung lượng request/tệp trên máy chủ.
3. Kiểm tra định dạng thực tế bằng cơ chế phân tích nội dung phù hợp, không chỉ đuôi tệp.
4. Xử lý ảnh hỏng, ảnh quá lớn về số chiều, hoặc dữ liệu cố ý gây tốn tài nguyên.
5. Tạo tên tệp lưu trữ an toàn, không dùng tên người gửi để ghi đè tùy ý.
6. Lưu ở vị trí và quyền truy cập phù hợp; không tự động cho phép tệp thực thi như mã.
7. Quét/kiểm tra nội dung theo mức rủi ro của hệ thống.
8. Trả lỗi dễ hiểu và an toàn, không tiết lộ đường dẫn hoặc chi tiết nội bộ không cần thiết.
9. Áp dụng bảo vệ CSRF khi thao tác tải lên sử dụng xác thực cookie và có yêu cầu đổi trạng thái.
10. Với tác vụ quan trọng, xử lý tình huống tải lên bị gián đoạn hoặc gửi lặp.

**JavaScript kiểm tra file ở client không thay thế bước nào trong các kiểm tra quan trọng ở máy chủ.**

## 18. Khác gì với `getUserMedia()`?

Hai cách dùng camera có mục đích khác nhau:

| Tiêu chí | `input type="file" capture` | `navigator.mediaDevices.getUserMedia()` |
| --- | --- | --- |
| Mục đích chính | Cho người dùng tạo/chọn **tệp** media để form gửi | Xin một **luồng audio/video trực tiếp** cho ứng dụng |
| Giao diện camera | Do trình duyệt/hệ điều hành quyết định | Ứng dụng phải xây dựng giao diện preview/chụp/ghi |
| Lấy tệp sau khi chụp | Qua `input.files` nếu người dùng hoàn thành chọn tệp | Cần thêm logic tạo ảnh/video từ stream |
| Quyền truy cập | Theo luồng media picker của UA | API yêu cầu quyền theo mô hình MediaDevices |
| Yêu cầu HTTPS | HTTPS rất nên dùng cho upload; việc mở picker theo `capture` không đồng nhất với điều kiện secure context của API stream | `getUserMedia()` yêu cầu **secure context** (với một số môi trường tin cậy như localhost) |
| Chọn camera trước/sau | `capture="user"` / `"environment"` là gợi ý | Constraints như `facingMode`; kết quả vẫn tùy thiết bị/quyền |
| Khả năng hoạt động không JS | Có, nếu form và endpoint phù hợp | Không, cần JavaScript |
| Kiểm soát chụp liên tục | Không phải mục đích của `capture` | Có thể có qua stream và logic ứng dụng |

Ví dụ nhận một stream (mức nâng cao, **không thay thế** form tải tệp trong bài):

```js
async function startPreview() {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: false,
    video: { facingMode: { ideal: "environment" } }
  });

  const video = document.querySelector("#live-preview");
  video.srcObject = stream;
  await video.play();

  return stream;
}
```

Code trên chỉ là minh họa khởi tạo, **chưa có HTML cho video, giao diện xin quyền, xử lý lỗi, dừng camera hoặc tạo tệp**. Trong ứng dụng thật phải có cơ chế dừng track, ví dụ:

```js
for (const track of stream.getTracks()) {
  track.stop();
}
```

`stream` trong đoạn dừng là giá trị được nhận từ quá trình khởi tạo thành công. Không gọi API tự động khi trang mở; nên yêu cầu thao tác có chủ đích và xử lý từ chối quyền.

**Kết luận:** nếu yêu cầu chỉ là “chọn hoặc chụp một ảnh để nộp”, `input type="file"` và `capture` là lựa chọn HTML gốc đơn giản hơn. Nếu ứng dụng cần preview liên tục, quét mã hoặc tự điều khiển quá trình ghi hình, có thể cần API khác cùng kế hoạch fallback kỹ lưỡng.

## 19. Định dạng, độ phân giải và xoay ảnh: khác biệt thường gặp

Hai điện thoại có thể chụp cùng một tờ giấy nhưng tệp gửi khác nhau:

- Một thiết bị tạo `image/jpeg`; thiết bị khác tạo HEIC/HEIF.
- Một tệp có kích thước pixel rất lớn dù dung lượng byte tương đối nhỏ.
- Ảnh dùng metadata định hướng để hiển thị đúng chiều; phần mềm xử lý phía máy chủ có thể đọc hoặc bỏ qua metadata đó.
- Ảnh có chế độ màu hoặc metadata khiến bản xem trước trong trình duyệt khác với ảnh được xử lý trên server.
- Video có codec mà trình duyệt hoặc máy chủ không đọc được dù tên tệp có đuôi quen thuộc.
- Ghi âm có định dạng phụ thuộc hệ điều hành và ứng dụng ghi âm.

Không dùng `capture` để khẳng định định dạng đầu ra, dung lượng tệp, độ phân giải hoặc tư thế xoay ảnh.

### Checklist riêng cho ảnh chụp tài liệu

1. Chụp đủ ánh sáng, nội dung nhìn rõ và không bị che.
2. Có thể xoay hoặc cắt ảnh nếu người dùng cần.
3. Cho phép chọn ảnh có sẵn nếu thao tác camera thất bại.
4. Kiểm tra dung lượng và loại tệp ở phía client để hướng dẫn sớm, nhưng máy chủ vẫn xác minh.
5. Nếu cần chuyển đổi HEIC sang JPEG, xác định rõ **chuyển ở đâu** và xử lý lỗi; không giả định mọi trình duyệt hỗ trợ chuyển đổi.
6. Lưu ý ảnh nhiều megapixel có thể gây chậm khi xem trước; không tải toàn bộ vào một canvas không giới hạn.
7. Không tự động công bố ảnh đã nộp cho người dùng khác nếu không có mục đích và quyền rõ ràng.

## 20. Khả năng tiếp cận: nhãn, hướng dẫn và phương án thao tác

Một file input có thể dùng tốt với bàn phím và công nghệ hỗ trợ nếu bạn không phá hành vi gốc của nó.

```html
<form action="/tai-len"
      method="post"
      enctype="multipart/form-data">
  <label for="anh-chung-minh">Ảnh minh họa bài học</label>
  <input id="anh-chung-minh"
         name="photo"
         type="file"
         accept="image/*"
         capture="environment"
         aria-describedby="yeu-cau-anh"
         required>

  <p id="yeu-cau-anh">
    Chọn một ảnh rõ nét. Nếu camera không khả dụng,
    sử dụng ảnh đã lưu hoặc cách nộp khác được cung cấp.
  </p>

  <button type="submit">Gửi ảnh minh họa</button>
</form>
```

Nguyên tắc:

- **Gắn `label` đúng `for`/`id`**, không chỉ dùng placeholder.
- Dùng `aria-describedby` liên kết tới hướng dẫn bổ sung.
- Dùng `required` khi nghiệp vụ thật sự bắt buộc chọn tệp; biểu thị yêu cầu bằng văn bản dễ hiểu.
- Không ẩn input gốc bằng `display:none` nếu không có một giao diện thay thế **hoàn chỉnh về bàn phím, focus và khả năng tiếp cận**.
- Giữ chỉ báo focus rõ ràng và kích thước mục tiêu đủ thao tác.
- Không yêu cầu mọi người bắt buộc sử dụng camera nếu ảnh đã có có thể đáp ứng tác vụ.
- Không dựa vào các nút của giao diện camera do hệ điều hành hiển thị để giải thích toàn bộ quy trình bằng văn bản chỉ ở một ngôn ngữ cố định.
- Nếu có bản xem trước, hãy giải thích nó chỉ hiển thị tệp đã chọn, **chưa chứng minh đã gửi thành công**.

### Thông báo lỗi cần chỉ rõ cách sửa

```html
<p role="alert">
  Ảnh không được chấp nhận vì định dạng chưa được hỗ trợ.
  Vui lòng chọn ảnh JPEG hoặc PNG, hoặc sử dụng
  phương án nộp khác.
</p>
```

Chỉ hiển thị trạng thái lỗi này khi hệ thống **thực sự phát hiện lỗi**; không đưa mặc định lên mọi trang khi chưa có vấn đề. Khi server trả lỗi, nên giữ những thông tin văn bản người dùng đã nhập nếu phù hợp và cung cấp cơ chế chọn lại file. Trình duyệt có thể không cho phép khôi phục tự động lựa chọn file vì lý do riêng tư.

## 21. Tải chậm, lỗi mạng và quy trình gửi thực tế

`capture` chỉ liên quan bước lấy hoặc chọn tệp. Sau đó, một request tải lên có thể gặp vấn đề độc lập:

```text
Chọn/chụp tệp
     |
     v
Chưa gửi, tệp đang nằm trong điều khiển của trang
     |
     v
Người dùng nhấn Nộp
     |
     +-- Kiểm tra tại trình duyệt (ví dụ required)
     |
     v
POST multipart tới máy chủ
     |
     +-- Mất mạng / quá thời gian / dữ liệu quá lớn
     |
     +-- Máy chủ từ chối định dạng, quyền hoặc kích thước
     |
     +-- Thành công, trả trang xác nhận
```

Trong một form không có JavaScript, trình duyệt sẽ thực hiện điều hướng theo phản hồi HTTP. Phía máy chủ cần trả trang kết quả rõ ràng.

Nếu dùng JavaScript để hiển thị thanh tiến độ hoặc gửi nền:

- Không báo “Đã nộp thành công” khi mới chọn tệp.
- Không báo thành công chỉ vì request được khởi tạo.
- Cần đợi phản hồi xác nhận đáng tin cậy.
- Phải phân biệt lỗi kết nối với lỗi định dạng/quyền.
- Với tệp lớn, xem xét khả năng tiếp tục tải sau gián đoạn theo thiết kế hệ thống.
- Nếu kết quả gửi không rõ ràng, tránh tự động gửi lặp vô hạn tạo bản nộp trùng.

### Kết quả được xác định bởi máy chủ

Ví dụ trang xác nhận khi máy chủ **đã tiếp nhận thành công**:

```html
<main>
  <h1>Đã nhận ảnh bài thực hành</h1>
  <p>Ảnh đã được ghi nhận cho bài học HTML.</p>
  <p><a href="/bai-tap">Quay lại danh sách bài tập</a></p>
</main>
```

Đây là ví dụ **trang kết quả**, không phải nội dung nên hiển thị ngay khi người dùng vừa chọn file. Máy chủ phải quyết định trạng thái thật và quản lý đường tải lên theo quy tắc nghiệp vụ.

## 22. Quy trình kiểm thử trên các môi trường thiết bị

Đừng ghi kết quả kiểm thử theo kiểu “đã test capture: PASS” mà không nêu thiết bị. Nên lập ma trận:

| Trường hợp thử | Thao tác | Kỳ vọng cần kiểm tra |
| --- | --- | --- |
| Điện thoại có camera sau | Chọn input `capture="environment"` | Ghi lại UI mở ra, camera được dùng nếu có, tệp có được chọn |
| Điện thoại có camera trước | Chọn `capture="user"` | Ghi lại hướng camera thực, không chỉ dựa vào thuộc tính |
| Máy tính desktop | Chọn cùng form `capture="environment"` | Có thể chọn được tệp đã lưu bằng picker |
| Trình duyệt không hỗ trợ capture | Mở điều khiển file | Form gốc vẫn nhận được tệp |
| Thiết bị từ chối quyền camera | Hủy/từ chối | Có lối tiếp tục bằng tệp đã lưu hoặc phương án khác |
| Không chọn tệp, `required` | Nhấn Nộp | Trình duyệt chặn gửi theo ràng buộc |
| Ảnh hợp lệ | Chọn rồi gửi vào endpoint test | Trường `photo` có dữ liệu và server xác nhận |
| Định dạng không hỗ trợ | Chọn tệp khác loại | Server từ chối với hướng dẫn sửa |
| Tệp quá lớn | Chọn ảnh lớn | Có thông báo rõ; không treo không giải thích |
| Tắt JavaScript | Chọn tệp và gửi | HTML form vẫn hoạt động nếu backend phù hợp |
| Mạng chậm/mất kết nối | Gửi ảnh rồi ngắt mạng | Không báo thành công giả; có hướng xử lý phù hợp |
| Bàn phím/công nghệ hỗ trợ | Tab tới input và nút gửi | Nhãn, hướng dẫn, focus và thao tác có nghĩa |
| Chọn lại cùng tệp | Hủy/chọn lại | Không tự suy diễn `change` luôn phát và không mất dữ liệu vô cớ |

### Mỗi ca kiểm thử cần ghi lại những gì?

```text
Thiết bị:
Hệ điều hành và phiên bản:
Trình duyệt và phiên bản:
Camera/micro có sẵn:
HTML: accept=..., capture=...
UI thực tế (camera / thư viện / file picker / lỗi):
Quyền được yêu cầu và kết quả:
FileList.length sau thao tác:
file.name / file.type / file.size:
Kết quả gửi trong Network:
Phản hồi máy chủ:
Khả năng làm lại bằng bàn phím:
```

Không cần ghi nhận hình ảnh cá nhân hoặc nội dung riêng tư của người thử nghiệm vào báo cáo khi chỉ kiểm tra cơ chế; có thể dùng ảnh thử không chứa dữ liệu nhạy cảm.

### Phân biệt ba loại kết quả

- **Capture:** thiết bị đã tạo tệp mới hoặc cho phép chọn tệp.
- **Selection:** điều khiển có `files` tương ứng.
- **Submission:** máy chủ đã nhận và xác nhận tệp.

Ba kết quả này khác nhau. “Camera đã chụp” không đồng nghĩa “ảnh đã nộp”, và “Network có POST” chưa đồng nghĩa “máy chủ đã chấp nhận”.

## 23. Những lỗi thường gặp và cách sửa

### Lỗi 1: Gắn `capture` cho input không phải file

```html
<!-- capture không biến input text thành camera -->
<input type="text" capture="environment">
```

**Sửa:** chỉ dùng `capture` trên `input type="file"` và kết hợp `accept` phù hợp.

### Lỗi 2: Ghi `capture="camera"` hoặc `capture="true"`

```html
<!-- Giá trị không biểu thị hướng camera đúng mô hình hiện hành -->
<input type="file" accept="image/*" capture="camera">
```

**Sửa:** dùng `capture="user"` hoặc `capture="environment"` nếu cần gợi ý hướng. Trường hợp không có nhu cầu hướng cụ thể, có thể bỏ thuộc tính.

### Lỗi 3: Bỏ `accept` và kỳ vọng mở camera

```html
<!-- Không đủ thông tin loại media theo mô hình capture -->
<input type="file" capture="environment">
```

**Sửa:** nếu cần ảnh, thêm `accept="image/*"`; nếu video, `accept="video/*"`. Nếu chỉ cần chọn tệp nói chung, hãy bỏ `capture`.

### Lỗi 4: Tưởng `capture="environment"` bảo đảm camera sau

Trên laptop hoặc điện thoại hạn chế quyền, kết quả có thể khác. **Sửa:** trình bày thuộc tính như một gợi ý, thiết kế lối chọn tệp khác và kiểm thử trên thiết bị thật.

### Lỗi 5: Bỏ `enctype="multipart/form-data"`

```html
<!-- Không phù hợp cho tải tệp nhị phân bằng form gốc -->
<form action="/upload" method="post">
  <input type="file" name="photo">
  <button type="submit">Gửi</button>
</form>
```

**Sửa:**

```html
<form action="/upload"
      method="post"
      enctype="multipart/form-data">
  <label for="anh-sua">Ảnh</label>
  <input id="anh-sua" type="file" name="photo">
  <button type="submit">Gửi</button>
</form>
```

### Lỗi 6: Dùng GET cho upload

```html
<!-- GET không thực hiện upload file multipart theo ý định -->
<form action="/upload" method="get">
  <input type="file" name="photo">
  <button type="submit">Tải lên</button>
</form>
```

**Sửa:** dùng POST và multipart cho form tải tệp.

### Lỗi 7: Thiếu `name`

```html
<label for="missing-name">Chọn ảnh</label>
<input id="missing-name" type="file" accept="image/*">
```

Giao diện vẫn chọn được tệp nhưng **không có tên trường** để đóng góp giá trị đúng trong biểu mẫu. **Sửa:** thêm `name="photo"` theo hợp đồng backend.

### Lỗi 8: Coi `accept` là cơ chế bảo mật

```html
<input type="file" accept="image/jpeg">
```

Không có nghĩa server chắc chắn chỉ nhận JPEG. **Sửa:** kiểm tra type thật, size, nội dung, quyền và tệp nguy hiểm ở máy chủ.

### Lỗi 9: Tưởng chọn xong là đã nộp

```js
input.addEventListener("change", () => {
  alert("Đã gửi ảnh thành công!");
});
```

**Sai:** thay đổi lựa chọn không phải kết quả upload. **Sửa:** thông báo “Đã chọn ảnh”, và chỉ báo “Đã nộp” sau phản hồi thành công đáng tin cậy.

### Lỗi 10: Đọc `input.value` như đường dẫn thật

```js
console.log(input.value); // Có thể là C:\fakepath\...
```

**Sửa:** dùng `input.files` và các thuộc tính `File` để xử lý lựa chọn; không cố đọc hệ thống file của người dùng.

### Lỗi 11: Tin rằng `multiple` luôn cho phép chụp nhiều ảnh

Khi dùng `capture` cùng `multiple`, UI thực tế phụ thuộc nền tảng. **Sửa:** thử nghiệm, hoặc cung cấp luồng thêm ảnh từng tệp nếu nghiệp vụ cần nhiều ảnh chắc chắn.

### Lỗi 12: Bắt người dùng phải cấp quyền camera

Nếu tệp đã lưu đáp ứng nghiệp vụ, cưỡng ép camera khiến nhiều người dùng không thể hoàn thành tác vụ. **Sửa:** giữ đường chọn ảnh có sẵn và giải thích phương án thay thế.

### Lỗi 13: Chỉ kiểm thử bằng desktop DevTools giả lập điện thoại

Một viewport nhỏ không bảo đảm cách hệ điều hành cung cấp camera picker giống thiết bị thật. **Sửa:** thử trên điện thoại/tablet thực và ghi rõ hệ điều hành, trình duyệt, quyền truy cập.

### Lỗi 14: Tin metadata EXIF là bằng chứng xác thực

EXIF có thể chứa vị trí nhạy cảm hoặc bị sửa. **Sửa:** không mặc định thu thập/lưu metadata không cần thiết; không sử dụng nó như bằng chứng chắc chắn về vị trí/thời gian.

### Lỗi 15: Ẩn file input và chỉ để một ô giả không dùng được bằng bàn phím

Nếu input gốc bị `display:none` và điều khiển giả không có tương tác, nhãn hay focus, chức năng tải lên có thể mất đối với người dùng bàn phím/công nghệ hỗ trợ. **Sửa:** giữ input gốc có thể truy cập được, hoặc xây dựng một mẫu tương đương đã kiểm thử đầy đủ.

## 24. Bài thực hành: nộp ảnh ghi chú HTML trên hai thiết bị

**Bối cảnh.** Một nền tảng học tập cho phép nộp một ảnh ghi chú về cấu trúc tài liệu HTML. Người học có thể dùng:

- **Thiết bị A:** điện thoại có camera trước và sau.
- **Thiết bị B:** máy tính để bàn không có camera, chỉ có ảnh đã lưu.

Yêu cầu nghiệp vụ:

1. Người dùng có thể nộp **một ảnh**.
2. Ở thiết bị A, giao diện được phép **gợi ý camera sau** để chụp tờ giấy.
3. Ở thiết bị B, người dùng phải **chọn được ảnh có sẵn**.
4. Hệ thống chấp nhận **JPEG hoặc PNG**, tối đa **10 MiB**, nhưng có thể nhận thông báo lỗi nếu thiết bị chọn ảnh định dạng khác.
5. Form dùng **POST multipart** tới `/bai-tap/nop-anh`.
6. Phải có `label`, hướng dẫn, nút submit thật và hoạt động khi JavaScript bị tắt.
7. Nếu có JavaScript, nó chỉ dùng để **thông báo thông tin tệp đã chọn**, không được tự gọi đó là tải lên thành công.

Mã ban đầu cố tình có lỗi:

```html
<form action="/bai-tap/nop-anh" method="get">
  <input id="anh" type="file" capture="camera">
  <button type="button">Nộp ngay</button>
</form>
```

**Yêu cầu thực hành:**

1. Sửa `method` và `enctype`.
2. Thêm `label for`, `name` và `required` phù hợp.
3. Thêm `accept` và `capture` đúng mục tiêu.
4. Giải thích vì sao thiết bị B vẫn có thể hoàn thành tác vụ.
5. Tạo một phương án chọn tệp có sẵn không cần `capture` nếu ứng dụng cần đảm bảo người dùng có lối đi riêng.
6. Viết đoạn JavaScript đọc `input.files` và hiển thị tên, dung lượng (MiB) bằng `textContent`.
7. Nêu vì sao `file.type` không thay thế kiểm tra định dạng ở server.
8. Mô tả cách kiểm thử từ chối quyền camera và mất mạng khi gửi.
9. Chỉ ra ba điểm cần kiểm tra về quyền riêng tư và khả năng tiếp cận.
10. Cho biết khi nào mới được hiển thị thông báo “Đã nộp ảnh thành công”.

<details>
<summary>Đáp án gợi ý để tự đối chiếu</summary>

**HTML form cơ bản:**

```html
<form action="/bai-tap/nop-anh"
      method="post"
      enctype="multipart/form-data">
  <label for="anh">Ảnh ghi chú HTML</label>

  <input id="anh"
         name="photo"
         type="file"
         accept="image/*"
         capture="environment"
         aria-describedby="huong-dan"
         required>

  <p id="huong-dan">
    Trình duyệt có thể ưu tiên camera sau nếu thiết bị hỗ trợ.
    Chọn ảnh đã lưu khi picker cho phép; nếu không,
    sử dụng đường chọn tệp riêng. Hệ thống chấp nhận
    JPEG/PNG, tối đa 10 MiB.
  </p>

  <p id="thong-tin" role="status">
    Chưa chọn ảnh.
  </p>

  <button type="submit">Nộp ảnh ghi chú</button>
</form>
```

**JavaScript bổ sung, không bắt buộc:**

```js
const input = document.querySelector("#anh");
const status = document.querySelector("#thong-tin");

input.addEventListener("change", () => {
  const file = input.files?.[0];

  if (!file) {
    status.textContent = "Chưa chọn ảnh.";
    return;
  }

  const size = (file.size / (1024 * 1024)).toFixed(2);

  status.textContent =
    "Đã chọn: " + file.name + "; " + size +
    " MiB. Ảnh chưa được nộp.";
});
```

**Giải thích:**

- `type="file"` tạo điều khiển chọn tệp gốc.
- `accept="image/*"` xác định media type mong muốn.
- `capture="environment"` gợi ý camera hướng ra ngoài, không bảo đảm phải dùng camera đó.
- `name="photo"` là tên trường backend nhận.
- `method="post"` với `multipart/form-data` tải nội dung tệp lên theo form.
- Thiết bị B không có camera vẫn có thể hiển thị file picker; tuy nhiên nếu sản phẩm cần bảo đảm đường chọn ảnh có sẵn **độc lập với việc trình duyệt hiểu `capture` ra sao**, có thể cung cấp thêm một form riêng không có thuộc tính `capture`, cũng dùng `name="photo"`.
- `file.type` là thông tin client báo cáo; máy chủ phải kiểm tra định dạng thật, kích thước, quyền và an toàn tệp.
- Khi người dùng hủy hoặc không cấp quyền, không có cơ sở thông báo thành công. Hãy để họ chọn lại hoặc dùng đường chọn tệp.
- Khi mạng lỗi, không giả định máy chủ đã nhận ảnh; cung cấp thông báo và hướng thử lại.
- Về riêng tư, không tự động chia sẻ hoặc lưu metadata không cần thiết; giải thích mục đích tải lên.
- Về khả năng tiếp cận, nhãn và nút gửi thật cần dùng được bằng bàn phím, thông báo trạng thái phải rõ.
- Chỉ báo “Đã nộp thành công” sau khi **phản hồi máy chủ xác nhận đã chấp nhận tệp**.

**Điểm mở rộng cần cân nhắc:** nếu backend chỉ hỗ trợ JPEG/PNG, có thể sửa `accept` thành `image/jpeg,image/png,.jpg,.jpeg,.png`, nhưng phải **kiểm thử lại UI capture trên thiết bị**, bởi kiểu lọc tệp có thể ảnh hưởng cách picker chọn phương án chụp. Với `image/*`, server cần sẵn sàng báo lỗi hữu ích khi nhận HEIC/HEIF hoặc định dạng khác.

</details>

## 25. Câu hỏi tự kiểm tra

1. Vì sao `capture="environment"` không bảo đảm mở camera sau?
2. Khác biệt giữa `capture="user"` và `capture="environment"` là gì?
3. `capture` có ý nghĩa với `input type="text"` không?
4. Vì sao nên khai báo `accept="image/*"` khi muốn chụp ảnh?
5. Một laptop không có camera có thể hoàn thành form tải ảnh được không, và cần điều kiện gì?
6. Nhấn chọn tệp xong có đồng nghĩa đã gửi HTTP request không?
7. Khi nào dùng `method="post"` và `enctype="multipart/form-data"`?
8. Sự khác biệt giữa `input.value` và `input.files` là gì?
9. Nếu `file.type === "image/jpeg"`, máy chủ có thể bỏ kiểm tra nội dung thật không?
10. Tại sao `multiple` không bảo đảm chụp được nhiều ảnh liên tiếp?
11. Một điện thoại từ chối quyền camera: form nên cung cấp phương án nào?
12. Vì sao không thể xác minh tệp thật sự đến từ camera bằng cách chỉ nhìn `capture`?
13. `capture` và `getUserMedia()` khác nhau như thế nào về quyền điều khiển thiết bị và phụ thuộc JavaScript?
14. Tại sao ảnh chụp có thể mang theo dữ liệu riêng tư ngoài các điểm ảnh nhìn thấy?
15. DevTools giả lập màn hình điện thoại có thể thay thế kiểm thử trên thiết bị vật lý không?
16. Cần đợi điều kiện nào để hiển thị “Đã nộp thành công”?

**Gợi ý:** Một câu trả lời đúng luôn phân biệt **gợi ý thu nhận**, **tệp đã chọn** và **tệp đã được máy chủ chấp nhận**.

## 26. Danh sách kiểm tra trước khi xuất bản

- [ ] Điều khiển thực sự là `input type="file"`?
- [ ] Có `label` và `name` rõ ràng theo mục đích nghiệp vụ?
- [ ] `accept` mô tả loại media cần thu nhận/chọn?
- [ ] `capture` dùng `user` hoặc `environment` khi thực sự muốn gợi ý hướng camera?
- [ ] Không giả định `capture` bắt buộc camera trước/sau hoặc buộc mở camera?
- [ ] Có phương án chọn tệp có sẵn hoặc kênh thay thế nếu thiết bị không hỗ trợ camera?
- [ ] Không phụ thuộc duy nhất vào một picker có hành vi chỉ được thử trên một điện thoại?
- [ ] Form sử dụng POST multipart, có nút submit thật và endpoint đúng?
- [ ] Kiểm tra `required` phù hợp, không yêu cầu hai file nếu nghiệp vụ chỉ cần một?
- [ ] Kích thước và định dạng được giải thích rõ bằng văn bản?
- [ ] Máy chủ xác minh định dạng, giới hạn dung lượng, tên tệp, quyền và độ an toàn thực?
- [ ] Không coi `accept` hoặc `file.type` là bảo mật?
- [ ] Không suy ra đường dẫn thật từ `input.value`?
- [ ] Nếu dùng JavaScript preview, đã quản lý URL tạm và xử lý lỗi?
- [ ] Có sự phân biệt rõ giữa “đã chọn”, “đang gửi” và “đã nộp thành công”?
- [ ] Có xử lý hủy, từ chối quyền, lỗi mạng và trạng thái gửi không xác định?
- [ ] Có giải thích dữ liệu riêng tư và metadata media khi cần?
- [ ] Trình phát/media picker không được giả định hoạt động giống nhau ở mọi OS/browser?
- [ ] Đã thử trên điện thoại, desktop và thiết bị mục tiêu thực tế?
- [ ] Đã thử dùng bàn phím, focus, trình đọc màn hình và khi JavaScript không chạy?
- [ ] Không buộc người dùng phải sử dụng camera nếu tệp có sẵn đáp ứng được nhiệm vụ?
- [ ] Đã kiểm thử lại khi thu hẹp `accept` từ `image/*` sang danh sách MIME/đuôi cụ thể?

## 27. Ghi nhớ

- **`capture` là gợi ý** cho cơ chế thu nhận media trên `input type="file"`, **không phải lệnh bật camera**, không bảo đảm hướng camera hay thiết bị sẽ được chọn.
- **`capture="user"`** thường ưu tiên camera hướng về người dùng; **`capture="environment"`** thường ưu tiên camera hướng ra môi trường.
- **`accept`** xác định nhóm media mong muốn; `image/*`, `video/*`, `audio/*` giúp trình duyệt nhận biết mục đích ảnh, video và âm thanh.
- **Thiết bị khác nhau có thể có UI khác nhau**: điện thoại có thể cung cấp camera, desktop thường cung cấp file picker; luôn có kế hoạch fallback.
- **Chọn/chụp tệp không đồng nghĩa tải lên**. Đọc lựa chọn qua `input.files`; chỉ coi upload thành công khi server xác nhận.
- Form HTML tải file thường cần **`method="post"`, `enctype="multipart/form-data"`, `name` và nút submit**.
- **`capture` và `accept` không phải bảo mật**. Máy chủ phải kiểm tra nội dung, định dạng, kích thước, quyền và nguy cơ từ tệp.
- Dữ liệu media có thể chứa metadata riêng tư; ưu tiên HTTPS, xử lý và lưu trữ phù hợp.
- `capture` khác `getUserMedia()`: một bên gợi ý file picker thu nhận media, bên kia là API yêu cầu luồng media trực tiếp cần JavaScript và quyền truy cập tương ứng.
- Giữ điều khiển **có nhãn, thao tác được bằng bàn phím và dùng được khi không có JavaScript** để người học ở nhiều môi trường đều hoàn thành tác vụ.

**Tài liệu tham khảo:** [W3C – HTML Media Capture](https://www.w3.org/TR/html-media-capture/), [MDN – HTML capture attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/capture), [MDN – input type=file](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/input/file), [MDN – HTMLInputElement.files](https://developer.mozilla.org/en-US/docs/Web/API/HTMLInputElement/files), [MDN – File API](https://developer.mozilla.org/en-US/docs/Web/API/File_API), [MDN – MediaDevices.getUserMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia), [HTML Living Standard – File Upload state](https://html.spec.whatwg.org/multipage/input.html#file-upload-state-(type=file)).
