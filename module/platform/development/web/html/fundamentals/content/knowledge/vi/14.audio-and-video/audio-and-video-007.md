# Phụ đề, bản chép lời và mô tả thông tin hình ảnh cần thiết

Một video hướng dẫn HTML có thể rất dễ hiểu với người **vừa nhìn màn hình vừa nghe lời giảng**: người dạy đọc tên thẻ, rê chuột đến một dòng mã rồi nhấn nút để chạy thử. Nhưng nếu người xem không nghe được âm thanh, lời nói sẽ bị mất. Nếu người xem không nhìn rõ màn hình, thao tác “bấm vào đây” cũng không cung cấp đủ thông tin để làm theo.

Để nội dung âm thanh và video dễ tiếp cận, cần tách ba nhu cầu thường bị nhầm lẫn:

1. **Phụ đề dành cho khả năng tiếp cận (*captions*)**: văn bản đồng bộ với thời gian phát, truyền đạt lời nói và âm thanh có ý nghĩa.
2. **Bản chép lời (*transcript*)**: nội dung ở dạng văn bản độc lập với trình phát, có thể đọc, tìm kiếm hoặc sử dụng khi video không tải được.
3. **Mô tả hình ảnh quan trọng (*audio description* hoặc *descriptive transcript*)**: truyền đạt những hành động, chữ trên màn hình, sơ đồ hoặc thay đổi hình ảnh cần thiết mà lời thoại gốc chưa nói tới.

Ví dụ, nếu video chỉ nói “Nhấn nút này để mở bảng kiểm tra”, một người chỉ nghe âm thanh sẽ không biết nút nào. Lời thuyết minh tốt hơn là: “Trong thanh công cụ của trình duyệt, chọn nút Inspect ở góc trên bên trái DevTools”. Nếu vẫn còn hình ảnh thiết yếu chưa được diễn đạt, cần cung cấp mô tả âm thanh hoặc bản chép lời có mô tả hình ảnh.

Bài học thuộc chương **Âm thanh và video** của mô-đun **WEB_HTML**. Mục tiêu là viết HTML đúng ngữ nghĩa, dễ tiếp cận và có phương án sử dụng được khi tài nguyên đa phương tiện tải chậm, phát lỗi hoặc JavaScript không chạy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt `captions`, `subtitles`, bản chép lời thông thường, bản chép lời có mô tả và mô tả âm thanh.
- Dùng `<video>`, `<audio>`, `<source>` và `<track>` để công bố phụ đề WebVTT bằng HTML.
- Viết tệp `.vtt` hợp lệ với mốc thời gian, lời nói, nhãn người nói và các âm thanh phi lời nói có ý nghĩa.
- Tạo bản chép lời dạng HTML có tiêu đề, cấu trúc, liên kết và nội dung đầy đủ, **không phụ thuộc vào trình phát**.
- Quyết định khi nào hình ảnh cần được mô tả bằng lời nói trong video, audio description hoặc descriptive transcript.
- Hiểu giới hạn hỗ trợ của `<track kind="descriptions">` và tránh nhầm khai báo track với khả năng tự phát mô tả âm thanh.
- Kiểm tra phụ đề, bản chép lời, tốc độ phát, lỗi tải và trải nghiệm bàn phím.
- Chọn phương án hỗ trợ thích hợp cho video quay sẵn, âm thanh đơn thuần và sự kiện trực tiếp.

## 2. Khác biệt giữa captions, subtitles và transcript

Trong tiếng Việt, từ “phụ đề” thường được dùng cho cả hai loại `captions` và `subtitles`. Tuy nhiên, khi đánh dấu bằng HTML, chúng có mục đích hơi khác nhau.

| Thành phần | Nội dung điển hình | Có đồng bộ với thời gian phát? | Mục đích chính |
| --- | --- | --- | --- |
| **Captions** (phụ đề tiếp cận) | Lời nói; người đang nói khi cần; tiếng chuông, tiếng cười, âm nhạc quan trọng | Có | Hiểu phần âm thanh ngay cả khi không nghe được |
| **Subtitles** (phụ đề ngôn ngữ) | Lời thoại được chép lại hoặc dịch sang ngôn ngữ khác | Có | Hiểu ngôn ngữ lời nói; có thể không chứa đầy đủ âm thanh phi lời nói |
| **Transcript** (bản chép lời) | Văn bản của phần âm thanh hoặc nội dung được nói | Thường không cần chạy đồng bộ với video | Đọc độc lập, tìm kiếm, sao chép, tham khảo |
| **Descriptive transcript** | Lời thoại và mô tả những thông tin hình ảnh thiết yếu | Thường là văn bản độc lập | Nắm cả nội dung nghe được lẫn thông tin quan trọng chỉ có trong hình |
| **Audio description** (mô tả âm thanh) | Lời mô tả hành động hoặc hình ảnh thiết yếu, được lồng vào khoảng trống phù hợp | Có, là thành phần của trải nghiệm phát | Tiếp cận thông tin hình ảnh mà lời thoại chưa truyền đạt |

Hai câu sau minh họa khác biệt:

```text
Lời thoại gốc:
  "Bây giờ bấm nút này."

Captions (nếu phản ánh đúng lời thoại):
  [Người hướng dẫn] Bây giờ bấm nút này.

Descriptive transcript:
  Người hướng dẫn đưa con trỏ tới nút Run ở góc trên phải
  của trình soạn thảo, rồi nói: "Bây giờ bấm nút này."

Audio description có thể bổ sung:
  "Con trỏ chọn nút Run ở góc trên bên phải."
```

**Captions không tự thay thế mô tả hình ảnh.** Việc chép đủ lời nói vẫn không giúp hiểu một thao tác quan trọng nếu lời nói chỉ dùng “ở đây”, “cái này” hoặc “như hình”. Ngược lại, chỉ viết một transcript cũng không tạo phụ đề **đồng bộ với thời gian** trong lúc xem video.

### Vì sao captions nên ghi cả âm thanh không phải lời nói?

Giả sử video hướng dẫn cảnh báo khi trường nhập không hợp lệ. Ở thời điểm lỗi, trình phát có âm thanh “bíp” nhưng không có lời thoại. Nếu tiếng bíp là dấu hiệu để người học biết đã có lỗi, captions nên ghi thông tin như `[Tiếng bíp cảnh báo]`.

Không cần ghi tất cả tiếng động rất nhỏ không liên quan. Hãy tập trung các âm thanh **mang ý nghĩa đối với nội dung hoặc hành động cần thực hiện**.

## 3. HTML nền tảng: `video` và `audio` cần hoạt động trước khi bổ sung phụ đề

Trình phát HTML có thể hoạt động bằng điều khiển gốc của trình duyệt:

```html
<video controls preload="metadata" width="960" height="540">
  <source src="/media/huong-dan-html.webm" type="video/webm">
  <source src="/media/huong-dan-html.mp4" type="video/mp4">
  Trình duyệt của bạn không hỗ trợ phát video HTML.
</video>
```

Ở đây:

- `controls` yêu cầu trình duyệt cung cấp các điều khiển phát/tạm dừng và tua khi được hỗ trợ.
- Hai `source` cung cấp định dạng thay thế; trình duyệt chọn tài nguyên phát được, **không nhất thiết tải cả hai**.
- `preload="metadata"` là gợi ý tải trước thông tin như thời lượng; trình duyệt vẫn có thể quyết định khác.
- `width` và `height` giúp trình duyệt dự trữ kích thước khung hình.
- Văn bản ở trong `video` là nội dung thay thế cho môi trường **không hỗ trợ phần tử video**, không phải transcript tự hiển thị khi video phát lỗi.

Trong trang học, nên có **liên kết rõ ràng đến bản chép lời nằm ngoài `video`**, vì văn bản fallback bên trong có thể không được hiển thị trong trình duyệt hỗ trợ video nhưng không tải được tệp.

### Giữ trình phát có thể điều khiển

Không dùng `autoplay` như điều kiện bắt buộc để học được nội dung. Trình duyệt có thể chặn tự phát, nhất là video có âm thanh; việc tự phát không kiểm soát còn gây khó khăn cho người cần thời gian đọc phụ đề hoặc sử dụng công nghệ hỗ trợ. `controls` là lựa chọn nền tảng vì người dùng cần tự dừng, tua và xem lại.

## 4. Gắn captions và subtitles bằng `<track>`

Phần tử `<track>` cho phép cung cấp dữ liệu văn bản theo thời gian cho một phần tử `audio` hoặc `video`. Dữ liệu thường ở dạng **WebVTT**, với tệp có đuôi `.vtt`.

Ví dụ video có captions tiếng Việt và phụ đề tiếng Anh:

```html
<video controls preload="metadata" width="960" height="540">
  <source src="/media/bieu-mau.webm" type="video/webm">
  <source src="/media/bieu-mau.mp4" type="video/mp4">

  <track
    kind="captions"
    src="/tracks/bieu-mau-captions-vi.vtt"
    srclang="vi"
    label="Phụ đề tiếp cận – Tiếng Việt"
    default>

  <track
    kind="subtitles"
    src="/tracks/bieu-mau-subtitles-en.vtt"
    srclang="en"
    label="English subtitles">

  Trình duyệt không hỗ trợ phần tử video.
</video>

<p>
  <a href="/bai-hoc/bieu-mau/ban-chep-loi">
    Đọc bản chép lời và mô tả thao tác trong video
  </a>
</p>
```

Phân tích các thuộc tính:

| Thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `kind="captions"` | Dữ liệu văn bản đồng bộ, bao gồm lời nói và âm thanh có nghĩa | Dành cho nhu cầu tiếp cận phần âm thanh |
| `kind="subtitles"` | Phụ đề lời thoại, thường để chuyển ngôn ngữ | Không mặc định chứa đủ âm thanh phi lời nói |
| `src` | URL tệp WebVTT | Phải trỏ tới tệp thật, tải được |
| `srclang="vi"` | Mã ngôn ngữ của track | Dùng thẻ ngôn ngữ phù hợp BCP 47 |
| `label` | Tên lựa chọn hiển thị cho người dùng | Nên nêu rõ ngôn ngữ và mục đích |
| `default` | Gợi ý lựa chọn track mặc định | Là thuộc tính boolean; không dùng `default="false"` để tắt |

`<track>` là phần tử rỗng trong HTML, không chứa văn bản giữa thẻ mở và thẻ đóng. Đặt nó trong `video` hoặc `audio` theo đúng mô hình nội dung. Không đặt phần tử `track` tùy tiện trong `div` rồi kỳ vọng trình duyệt gắn với video.

### Captions và subtitles có thể cùng ngôn ngữ không?

Có thể. Một trang có thể cung cấp nhiều track với mục đích và ngôn ngữ khác nhau, ví dụ phụ đề tiếng Anh dịch lời nói tiếng Việt, hoặc captions tiếng Việt đầy đủ âm thanh. Dù vậy, nếu chỉ cần người học tiếng Việt có thể theo dõi toàn bộ phần âm thanh, **một captions track tiếng Việt đầy đủ** thường là bước khởi đầu thiết thực hơn việc tạo hai tệp trùng lặp.

Đừng đặt quá nhiều track `default` gây lựa chọn mơ hồ; chọn một phương án mặc định phù hợp rồi cho người dùng đổi trong giao diện trình phát nếu được hỗ trợ.

## 5. Cấu trúc tệp WebVTT hợp lệ

Tệp captions dạng WebVTT sử dụng cấu trúc gồm dòng mở đầu `WEBVTT`, sau đó là các *cue* (đoạn phụ đề) có thời gian bắt đầu, kết thúc và nội dung.

Ví dụ tệp `/tracks/bieu-mau-captions-vi.vtt`:

```vtt
WEBVTT

00:00:00.000 --> 00:00:03.200
[Nhạc giới thiệu nhẹ]

00:00:03.200 --> 00:00:07.500
<v Người hướng dẫn>Chúng ta sẽ tạo biểu mẫu đăng ký
bằng HTML.</v>

00:00:07.500 --> 00:00:11.800
<v Người hướng dẫn>Đầu tiên, thêm phần tử
form vào tài liệu.</v>

00:00:11.800 --> 00:00:15.100
[Tiếng bíp cảnh báo]
<v Người hướng dẫn>Trường email chưa hợp lệ.</v>
```

Các điểm cần nhớ:

1. Dòng đầu tiên phải bắt đầu bằng `WEBVTT` hợp lệ; thường đặt một dòng trống trước cue đầu.
2. Mốc thời gian dùng dạng như `00:00:03.200 --> 00:00:07.500`, với **dấu chấm cho phần nghìn giây**.
3. Thời gian kết thúc phải sau thời gian bắt đầu của cue.
4. Nội dung của cue có thể chia dòng để dễ đọc và theo nhịp lời nói.
5. WebVTT hỗ trợ chú thích người nói bằng cấu trúc voice span như `<v Người hướng dẫn>…</v>`. Khi không dùng cú pháp nâng cao, bạn có thể ghi người nói bằng văn bản như `Người hướng dẫn: …`.
6. Tiếng nhạc hoặc âm thanh có ý nghĩa được mô tả trong ngoặc, ví dụ `[Nhạc giới thiệu nhẹ]`.

Mốc thời gian phải **khớp video thật**. Không sao chép thời gian của video khác hoặc ước lượng một cách máy móc khi chưa nghe và xem nội dung thực tế.

### Lỗi thường gặp của WebVTT

```text
SAI:
00:03 --> 00:07
Lời nói

ĐÚNG trong bài học này:
00:00:03.000 --> 00:00:07.000
Lời nói
```

WebVTT cho phép một số dạng timestamp hợp lệ khác nhau, nhưng viết đầy đủ giờ, phút, giây và phần nghìn giây giúp thống nhất. Lỗi thường gặp hơn là **thiếu dòng WEBVTT**, dùng định dạng thời gian không hợp lệ, ghi sai URL hoặc lưu tệp ở dạng mã hóa ký tự khiến dấu tiếng Việt bị lỗi.

### Nên chia cue thế nào?

Một cue chỉ nên chứa lượng chữ người học có thể theo dõi trong thời gian hiển thị. Đừng đặt cả đoạn văn dài vào một cue ngắn. Đối với các đoạn hội thoại, thời gian nên theo sát lời nói. Với tiếng Việt, cần kiểm tra dấu câu và dấu thanh sau khi tạo phụ đề, đặc biệt nếu sử dụng công cụ nhận dạng tiếng nói tự động.

## 6. Phân biệt captions tốt với phụ đề thiếu thông tin

So sánh một ví dụ trong video hướng dẫn xử lý lỗi:

**Nội dung gốc:**

- Người hướng dẫn nói: “Nhập địa chỉ email rồi nhấn Gửi.”
- Sau khi nhập một địa chỉ sai định dạng, trình duyệt phát tiếng bíp cảnh báo.
- Người hướng dẫn nói: “Trường email chưa hợp lệ.”

**Phụ đề thiếu:**

```text
Nhập địa chỉ email rồi nhấn Gửi.
Trường email chưa hợp lệ.
```

**Captions rõ ràng hơn:**

```text
[Người hướng dẫn] Nhập địa chỉ email rồi nhấn Gửi.
[Tiếng bíp cảnh báo]
[Người hướng dẫn] Trường email chưa hợp lệ.
```

Nếu chỉ có một người nói và không có nhầm lẫn về danh tính, không cần ghi tên người nói ở mỗi cue. Nếu có nhiều người trao đổi, giọng nói ngoài hình hoặc thay đổi người nói khó nhận ra, nhãn người nói có thể là thông tin quan trọng.

### Captions nên phản ánh đúng nội dung

Không nên thay lời nói quan trọng bằng một bản tóm tắt quá ngắn khiến mất chi tiết cần học. Ví dụ, với mã HTML, tên thẻ, giá trị thuộc tính, phím tắt và thông báo lỗi cần được ghi đủ để người xem có thể thực hành. Captions cũng nên đồng bộ thời gian để không tiết lộ đáp án quá sớm hoặc xuất hiện sau khi hành động đã kết thúc.

## 7. Bản chép lời phải đọc được độc lập với trình phát

Một transcript tốt có thể mở bằng liên kết, đọc trên điện thoại, tìm kiếm bằng trình duyệt hoặc tải xuống theo định dạng văn bản có thể truy cập. Nó hữu ích cho:

- Người không thể nghe hoặc không muốn bật âm thanh.
- Người cần đọc chậm, xem lại tên thẻ, phím tắt hay nội dung kỹ thuật.
- Người bị gián đoạn kết nối video.
- Người muốn trích nội dung cho ghi chú, học tập hoặc tìm kiếm.
- Người dùng công nghệ hỗ trợ thích điều hướng qua văn bản.

Với trang học, **HTML là lựa chọn tốt** cho bản chép lời vì có thể dùng tiêu đề, đoạn văn, danh sách, code block và liên kết:

```html
<section id="ban-chep-loi" aria-labelledby="tieu-de-chep-loi">
  <h2 id="tieu-de-chep-loi">Bản chép lời video: Tạo biểu mẫu</h2>

  <p>
    <strong>00:00 – Người hướng dẫn:</strong>
    Chào mừng bạn đến với bài học về biểu mẫu HTML.
  </p>

  <p>
    <strong>00:07 – Người hướng dẫn:</strong>
    Đầu tiên, thêm phần tử form vào tài liệu.
  </p>

  <p>
    <strong>00:15 – Âm thanh:</strong>
    Tiếng bíp cảnh báo xuất hiện khi trường email
    không hợp lệ.
  </p>
</section>
```

Đặt transcript **sau video** hoặc trên một trang HTML riêng có liên kết rõ ràng. Khi transcript rất dài, trang riêng có thể tiện điều hướng hơn, nhưng nên bảo đảm liên kết không bị mất khi JavaScript không chạy.

### Bản chép lời không nên là ảnh chụp văn bản

Một hình ảnh chứa các câu nói không có cùng khả năng tìm kiếm, phóng to theo dòng, đọc bằng trình đọc màn hình và sao chép như văn bản HTML. Đừng chỉ đưa phụ đề vào khung ảnh hoặc tệp không có cấu trúc truy cập được mà gọi đó là transcript.

### Bản chép lời cho audio-only

Đối với podcast hoặc bài giảng chỉ có âm thanh, một transcript đầy đủ thường là phương án văn bản quan trọng:

```html
<section aria-labelledby="podcast-title">
  <h2 id="podcast-title">Âm thanh: Vì sao nên dùng label?</h2>

  <audio controls preload="metadata">
    <source src="/media/label-la-gi.mp3" type="audio/mpeg">
    Trình duyệt không hỗ trợ phát âm thanh HTML.
  </audio>

  <p><a href="#transcript-audio">Đọc bản chép lời</a></p>

  <section id="transcript-audio">
    <h3>Bản chép lời</h3>
    <p>
      <strong>Người hướng dẫn:</strong>
      Phần tử label giúp người dùng hiểu trường nhập
      đang yêu cầu thông tin gì...
    </p>
  </section>
</section>
```

Với audio-only ghi sẵn, transcript cần truyền đạt thông tin tương đương với nội dung được nghe, bao gồm những âm thanh có ý nghĩa. Với một buổi hội thoại, hãy ghi ai đang nói khi cần phân biệt.

## 8. Mô tả những thông tin hình ảnh cần thiết

Đây là phần dễ bị bỏ qua nhất khi làm video hướng dẫn.

Giả sử video chiếu một đoạn mã và người nói chỉ nói “Sửa thành như thế này là đúng”. Người xem không nhìn thấy màn hình sẽ không biết:

- Dòng nào được sửa.
- Thuộc tính nào được thêm hoặc bỏ.
- Kết quả trước và sau khác nhau ở đâu.
- Thông báo lỗi nào xuất hiện.

Mục tiêu không phải mô tả từng màu, từng vị trí con trỏ hoặc mọi chi tiết trang trí. Mục tiêu là **truyền đạt thông tin hình ảnh cần để hiểu nội dung và hoàn thành tác vụ**.

### Phân loại thông tin hình ảnh

| Hình ảnh xuất hiện trong video | Có cần diễn đạt bằng lời hoặc văn bản không? | Ví dụ |
| --- | --- | --- |
| Người dạy nhấp nút quan trọng | Có, nếu lời thoại chưa nói tên nút/vị trí đủ rõ | “Chọn nút Run trong thanh công cụ.” |
| Dòng mã thay đổi | Có | “Thêm thuộc tính required vào input email.” |
| Thông báo lỗi xuất hiện, không được đọc | Có | “Trình duyệt hiển thị: Please fill out this field.” |
| Sơ đồ cấu trúc DOM là căn cứ giải thích | Có | “Nút body chứa phần tử main, bên trong có h1 và p.” |
| Chuyển cảnh trang trí, không chứa thông tin | Thường không cần | Hiệu ứng mờ dần giữa hai cảnh |
| Màu sắc giúp phân biệt trạng thái quan trọng | Cần mô tả **trạng thái**, không chỉ màu | “Nút Lưu đang bị vô hiệu hóa.” |
| Video có chữ trên màn hình không được đọc | Có, nếu chữ đó cần để hiểu hoặc làm theo | Đọc tên trường, phím tắt hoặc kết quả |
| Cử chỉ minh họa nhưng không thay đổi nội dung | Tùy mức độ liên quan | Có thể bỏ qua nếu không cần để hiểu |

### Cách thứ nhất: mô tả ngay trong lời thuyết minh chính

Với video hướng dẫn tạo mới, phương án bền vững nhất là **viết lời dẫn bao gồm luôn thông tin hình ảnh thiết yếu**.

Thay vì:

> “Ở đây, bạn bấm cái này rồi kéo xuống.”

Hãy nói:

> “Trong DevTools, mở tab Elements, chọn phần tử form, rồi cuộn xuống thuộc tính required của ô email.”

Lời dẫn rõ ràng này có lợi cho cả người nhìn, người không nhìn, người chỉ nghe trong lúc di chuyển và người xem lại sau này. Captions và transcript cũng có thể phản ánh chính xác lời nói đó.

### Cách thứ hai: audio description riêng

Nếu hình ảnh quan trọng không thể đưa tự nhiên vào lời thoại gốc, có thể làm một **phiên bản video có lời mô tả bổ sung** hoặc một giải pháp phát audio description được hỗ trợ.

Audio description thường được đặt vào những khoảng dừng của lời nói để không che nội dung thoại chính. Nếu video quá dày lời, đôi khi phải tạo một phiên bản có **khoảng dừng bổ sung** (extended audio description), tùy yêu cầu.

Ví dụ:

```text
Lời thoại:
  "Và đây là kết quả sau khi sửa."

Phần hình ảnh:
  Hộp nhập email chuyển từ viền đỏ sang trạng thái hợp lệ,
  thông báo lỗi biến mất.

Audio description bổ sung:
  "Viền báo lỗi quanh ô email biến mất.
   Phần thông báo lỗi bên dưới ô nhập không còn hiển thị."
```

Audio description không phải chỉ là phụ đề được đọc to; nó phải mô tả **phần hình ảnh mang ý nghĩa mà âm thanh gốc chưa nói**.

## 9. `<track kind="descriptions">` có giải quyết tất cả không?

HTML định nghĩa giá trị `kind="descriptions"` để gắn mô tả bằng văn bản theo thời gian với video, ví dụ:

```html
<video controls width="960" height="540">
  <source src="/media/huong-dan.mp4" type="video/mp4">

  <track
    kind="captions"
    src="/tracks/huong-dan-vi.vtt"
    srclang="vi"
    label="Phụ đề tiếp cận tiếng Việt"
    default>

  <track
    kind="descriptions"
    src="/tracks/huong-dan-mo-ta-vi.vtt"
    srclang="vi"
    label="Mô tả hình ảnh tiếng Việt">
</video>
```

Tệp WebVTT mô tả có thể chứa những cue như:

```vtt
WEBVTT

00:00:05.000 --> 00:00:08.000
Con trỏ chuyển đến tab Elements trong DevTools.

00:00:12.000 --> 00:00:15.000
Ô email có viền đỏ; dòng báo lỗi xuất hiện bên dưới.
```

**Giới hạn rất quan trọng:** không phải mọi trình duyệt hay trình phát đều hỗ trợ trình bày hoặc đọc thành tiếng các cue của `kind="descriptions"` theo cách người dùng cần. Việc chỉ thêm một track như trên **không bảo đảm có lời mô tả âm thanh thực sự được phát**.

Khi sản phẩm cần audio description đáng tin cậy, hãy kiểm tra hỗ trợ trên các nền tảng mục tiêu và cung cấp một **phiên bản video có âm thanh mô tả đã được trộn vào**, hoặc một phương án phát audio description đã được xác minh. Cùng lúc, có thể cung cấp **descriptive transcript** dưới dạng HTML để người dùng không phải phụ thuộc vào sự hỗ trợ của trình phát.

Ví dụ liên kết tới phiên bản có mô tả âm thanh:

```html
<p>
  <a href="/bai-hoc/bieu-mau/video-co-mo-ta">
    Xem phiên bản video có mô tả âm thanh
  </a>
</p>

<p>
  <a href="/bai-hoc/bieu-mau/ban-chep-loi-co-mo-ta">
    Đọc bản chép lời kèm mô tả thao tác trên màn hình
  </a>
</p>
```

Hai đích trên cần thực sự tồn tại và chứa nội dung tương ứng khi triển khai.

## 10. Viết descriptive transcript dễ hiểu

Một **descriptive transcript** kết hợp lời nói, âm thanh có ý nghĩa và thông tin hình ảnh quan trọng, được tổ chức thành văn bản có thể đọc độc lập. Đây là lựa chọn đặc biệt hữu ích với bài học lập trình quay màn hình.

Ví dụ video khoảng 20 giây:

```html
<article aria-labelledby="tieu-de-ban-chep">
  <h1 id="tieu-de-ban-chep">
    Bản chép lời có mô tả: Kiểm tra trường email
  </h1>

  <section aria-labelledby="doan-1">
    <h2 id="doan-1">00:00–00:07 – Mở biểu mẫu</h2>
    <p>
      <strong>Mô tả hình ảnh:</strong>
      Trình duyệt hiển thị biểu mẫu đăng ký gồm ô Email
      và nút Gửi.
    </p>
    <p>
      <strong>Người hướng dẫn:</strong>
      "Chúng ta sẽ kiểm tra trường email bằng HTML."
    </p>
  </section>

  <section aria-labelledby="doan-2">
    <h2 id="doan-2">00:07–00:14 – Gửi dữ liệu sai</h2>
    <p>
      <strong>Mô tả hình ảnh:</strong>
      Người hướng dẫn nhập chuỗi "abc" vào ô Email
      rồi kích hoạt nút Gửi.
    </p>
    <p>
      <strong>Âm thanh:</strong>
      Tiếng bíp cảnh báo phát ra.
    </p>
  </section>

  <section aria-labelledby="doan-3">
    <h2 id="doan-3">00:14–00:20 – Giải thích kết quả</h2>
    <p>
      <strong>Mô tả hình ảnh:</strong>
      Biểu mẫu không được gửi; trình duyệt hiển thị
      yêu cầu nhập đúng định dạng email.
    </p>
    <p>
      <strong>Người hướng dẫn:</strong>
      "Vì ô input dùng type email, trình duyệt có thể
      kiểm tra định dạng cơ bản của giá trị."
    </p>
  </section>
</article>
```

Cấu trúc này giúp người đọc:

- Hiểu chuỗi thao tác mà không cần xem video.
- Phân biệt lời nói, âm thanh phi lời nói và thông tin hình ảnh.
- Tìm nhanh đoạn phù hợp bằng tiêu đề và thời gian.
- Trích lại chính xác tên phần tử hoặc thông báo khi thực hành.

Đừng ghi bản chép lời quá sơ lược kiểu “Người hướng dẫn thao tác trên màn hình” nếu hành động đó là nội dung quan trọng nhất của bài học.

## 11. Ví dụ HTML hoàn chỉnh, hoạt động không cần JavaScript

Mẫu dưới đây cung cấp video, captions WebVTT, đường dẫn tới phiên bản có mô tả và transcript HTML ngay trên trang.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tạo biểu mẫu HTML – Bài học có phụ đề</title>
</head>
<body>
  <main>
    <article>
      <h1>Tạo biểu mẫu HTML</h1>

      <p>
        Video hướng dẫn tạo trường nhập email
        và kiểm tra dữ liệu bằng trình duyệt.
      </p>

      <video controls preload="metadata" width="960" height="540"
             poster="/images/bieu-mau-minh-hoa.jpg">
        <source src="/media/bieu-mau.webm" type="video/webm">
        <source src="/media/bieu-mau.mp4" type="video/mp4">

        <track
          kind="captions"
          src="/tracks/bieu-mau-captions-vi.vtt"
          srclang="vi"
          label="Phụ đề tiếp cận – Tiếng Việt"
          default>

        <track
          kind="subtitles"
          src="/tracks/bieu-mau-subtitles-en.vtt"
          srclang="en"
          label="English subtitles">

        Trình duyệt không hỗ trợ phát video HTML.
      </video>

      <p>
        <a href="#ban-chep-loi">
          Đọc bản chép lời và mô tả thao tác
        </a>
      </p>

      <p>
        <a href="/bai-hoc/bieu-mau/video-co-mo-ta">
          Mở phiên bản video có mô tả âm thanh
        </a>
      </p>

      <section id="ban-chep-loi" aria-labelledby="tieu-de-chep">
        <h2 id="tieu-de-chep">
          Bản chép lời kèm mô tả hình ảnh
        </h2>

        <p>
          <strong>00:00 – Người hướng dẫn:</strong>
          "Chúng ta sẽ tạo một biểu mẫu đăng ký."
        </p>

        <p>
          <strong>00:03 – Mô tả hình ảnh:</strong>
          Trình duyệt hiển thị biểu mẫu gồm nhãn Email,
          ô nhập và nút Gửi.
        </p>

        <p>
          <strong>00:07 – Người hướng dẫn:</strong>
          "Đặt type của ô nhập là email và thêm nhãn label."
        </p>

        <p>
          <strong>00:13 – Mô tả hình ảnh:</strong>
          Người hướng dẫn nhập "abc" và nhấn Gửi;
          biểu mẫu hiển thị cảnh báo định dạng.
        </p>

        <p>
          <strong>00:13 – Âm thanh:</strong>
          Có tiếng bíp cảnh báo.
        </p>
      </section>
    </article>
  </main>
</body>
</html>
```

**Cách mẫu đáp ứng các nhu cầu:**

1. `controls` cho người dùng điều khiển phát, dừng, tua.
2. `source` cho phép trình duyệt lựa chọn định dạng video mà nó hỗ trợ.
3. `track kind="captions"` cung cấp văn bản đồng bộ thời gian.
4. `track kind="subtitles"` cung cấp phụ đề ngôn ngữ khác, khi tệp thực sự có nội dung.
5. Transcript được đặt **ngoài `video`** và liên kết bằng fragment; người dùng đọc được khi video không tải.
6. Liên kết tới phiên bản có mô tả là phương án bổ sung cho thông tin thị giác chưa có trong âm thanh gốc.
7. Trang không cần JavaScript để hiển thị transcript hoặc kích hoạt liên kết.
8. `poster` là hình đại diện trước khi phát, **không thay thế** mô tả hình ảnh quan trọng của video.

Các URL media, track, ảnh và trang phiên bản thay thế ở đây là **đường dẫn minh họa**. Khi triển khai, cần chuẩn bị tài nguyên thực, đồng bộ giữa bản video, bản phụ đề, transcript và phiên bản có mô tả. Transcript trong ví dụ chỉ là một đoạn mẫu ngắn; transcript của bài học thật phải bao phủ toàn bộ nội dung cần thiết.

## 12. Nếu tệp video hoặc phụ đề tải lỗi thì sao?

HTML được phân tích thành DOM trước khi mọi tài nguyên media chắc chắn tải thành công. Vì vậy, có thể xảy ra tình huống:

- Trang và trình phát xuất hiện nhưng tệp video trả về 404.
- Video phát được nhưng tệp `.vtt` bị lỗi URL hoặc sai định dạng.
- Tệp `.vtt` tải được nhưng không có cue khớp thời điểm hiện tại.
- Trình duyệt không hỗ trợ định dạng mã hóa của tệp video.
- Video ở máy chủ khác, bị hạn chế truy cập do chính sách CORS hoặc cấu hình máy chủ.
- Trên mạng chậm, video và captions chưa sẵn sàng ngay lập tức.

Cách thiết kế phục hồi:

- Đặt liên kết tới transcript hoặc nội dung tương đương **ngoài trình phát**, luôn hiển thị.
- Không giấu transcript trong một thành phần chỉ mở được bằng JavaScript.
- Cung cấp nhiều định dạng video khi nhu cầu và phạm vi trình duyệt yêu cầu.
- Kiểm tra máy chủ trả tệp WebVTT bằng kiểu nội dung thích hợp, thường `text/vtt`, với mã hóa UTF-8.
- Nếu dùng track từ origin khác, bảo đảm cấu hình CORS tương ứng. Có thể cần `crossorigin="anonymous"` trên phần tử media cùng header CORS phù hợp từ máy chủ cung cấp track.
- Cung cấp nội dung văn bản đủ hiểu ngay cả khi mọi tệp media đều không phát được.

### Ví dụ caption ở domain khác

```html
<video controls crossorigin="anonymous" width="960" height="540">
  <source src="/media/huong-dan.mp4" type="video/mp4">

  <track
    kind="captions"
    src="https://cdn.example.org/tracks/huong-dan-vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default>
</video>
```

Trong ví dụ, **chỉ đặt `crossorigin` không đủ**: máy chủ `cdn.example.org` vẫn phải cho phép yêu cầu tương ứng. Tài nguyên media/track cần có cấu hình truy cập phù hợp. Nếu không cần phân phối chéo origin, dùng track cùng origin là phương án đơn giản hơn.

## 13. Phụ đề tự động có đủ chưa?

Công cụ nhận dạng tiếng nói có thể tạo bản nháp nhanh, nhưng thường gặp những lỗi:

- Nhầm tên phần tử HTML, tên thuộc tính hoặc mã lệnh.
- Bỏ dấu tiếng Việt, sai dấu câu hoặc tách sai câu.
- Bỏ sót tiếng chuông, tiếng cảnh báo hoặc người nói.
- Hiển thị phụ đề sớm/muộn so với lời thoại.
- Không diễn đạt thông tin hình ảnh quan trọng.
- Dịch thuật không chính xác trong track phụ đề ngôn ngữ khác.

Với tài liệu đào tạo, cần **người kiểm tra** tính chính xác kỹ thuật, chính tả và đồng bộ thời gian trước khi xuất bản. Không coi việc có một tệp captions tự sinh là bằng chứng rằng video đã dễ tiếp cận.

Nếu video được sửa hoặc thay lời thoại, phụ đề, transcript và mô tả hình ảnh cũng cần cập nhật cùng phiên bản. Một transcript cũ có thể gây hiểu nhầm nghiêm trọng khi trình phát hiện tại đã đổi thứ tự thao tác.

## 14. Nội dung trực tiếp và video quay sẵn có yêu cầu khác nhau

Một bài giảng quay sẵn có thể được biên tập, thêm captions chính xác và tạo phiên bản mô tả âm thanh. Một buổi phát trực tiếp có yêu cầu thời gian và quy trình khác.

| Loại nội dung | Giải pháp cần xem xét |
| --- | --- |
| Âm thanh ghi sẵn, không có hình | Bản chép lời đầy đủ hoặc phương án văn bản tương đương |
| Video quay sẵn có âm thanh | Captions đồng bộ; phương án truyền đạt thông tin hình ảnh cần thiết |
| Video quay sẵn có hình ảnh thiết yếu không được lời thoại diễn đạt | Audio description, phiên bản có mô tả hoặc media alternative phù hợp với mức yêu cầu tiếp cận |
| Video hoàn toàn không có âm thanh nhưng hình có thông tin | Bản mô tả bằng văn bản hoặc phương án âm thanh thích hợp |
| Video trực tiếp có âm thanh | Captions trực tiếp khi áp dụng yêu cầu về khả năng tiếp cận |
| Video dạy lập trình với nhiều thao tác màn hình | Lời dẫn rõ ràng, captions chính xác, descriptive transcript và audio description khi cần |

Trong **WCAG 2.2**, những tiêu chí liên quan bao gồm:

- **1.2.1 Audio-only and Video-only (Prerecorded)**, mức A: phương án thay thế phù hợp cho nội dung chỉ có âm thanh hoặc chỉ có video ghi sẵn.
- **1.2.2 Captions (Prerecorded)**, mức A: captions cho nội dung âm thanh được đồng bộ trong media ghi sẵn (với các ngoại lệ được tiêu chí quy định).
- **1.2.3 Audio Description or Media Alternative (Prerecorded)**, mức A: mô tả âm thanh **hoặc** media alternative phù hợp cho video ghi sẵn có thông tin hình ảnh liên quan.
- **1.2.4 Captions (Live)**, mức AA: captions cho âm thanh trong nội dung media trực tiếp được đồng bộ.
- **1.2.5 Audio Description (Prerecorded)**, mức AA: audio description cho nội dung video ghi sẵn thuộc phạm vi tiêu chí.

Cách đáp ứng cụ thể phụ thuộc loại media, trường hợp ngoại lệ và mức tuân thủ nhắm tới. Đặc biệt, **một transcript có mô tả không phải lúc nào cũng thay cho audio description ở mức AA** theo tiêu chí 1.2.5. Hãy xác định yêu cầu tuân thủ của sản phẩm trước khi chọn giải pháp cuối cùng.

## 15. Kiểm tra phụ đề, transcript và audio description

Không thể kết luận một video đã đủ dễ tiếp cận chỉ vì phần tử `track` có trong DOM. Cần kiểm tra bằng cách sử dụng thật.

### Kiểm tra captions

1. Mở video và bật captions tiếng Việt qua giao diện trình phát.
2. Nghe và xem từng đoạn, kiểm tra lời nói, thuật ngữ HTML, tên nút và âm thanh có ý nghĩa.
3. Kiểm tra cue xuất hiện đúng thời điểm, đủ thời gian để đọc, không tràn mất chữ.
4. Tắt tiếng và xem lại: liệu người dùng có hiểu **phần âm thanh** của video không?
5. Nếu có nhiều người nói, kiểm tra phụ đề có đủ thông tin phân biệt khi cần.
6. Thử thay đổi kích thước viewport hoặc toàn màn hình; phụ đề vẫn có thể đọc được chứ?
7. Nếu captions có bản dịch, kiểm tra thuật ngữ kỹ thuật được dịch đúng.

### Kiểm tra transcript

1. Tắt hoặc chặn video, xác nhận liên kết tới transcript vẫn hoạt động.
2. Kiểm tra transcript có bao phủ lời nói và thông tin quan trọng hay không.
3. Kiểm tra cấu trúc heading, đoạn văn, danh sách và mã lệnh; người đọc có thể tìm được phần cần tham khảo không?
4. Thử sử dụng bằng bàn phím và một trình đọc màn hình khi có điều kiện.
5. Kiểm tra nội dung transcript có cùng phiên bản với video không.

### Kiểm tra thông tin hình ảnh

1. Chỉ nghe video mà không nhìn màn hình.
2. Ghi lại các đoạn có lời nói như “nhấn vào đây”, “như bạn thấy”, “đổi sang cách này”.
3. Đối chiếu với hình và xác định thông tin nào cần để hiểu/bắt chước hành động.
4. Kiểm tra lời dẫn, audio description hoặc descriptive transcript có cung cấp phần còn thiếu không.
5. Nếu có phiên bản audio-described, thực sự phát thử nó trên trình duyệt và thiết bị mục tiêu; không dựa vào sự hiện diện của `kind="descriptions"`.

### Kiểm tra kỹ thuật bằng DevTools

Kiểm tra phần tử `video` trong Elements; mở Network để xem tệp video và VTT có tải được hay không; kiểm tra mã phản hồi HTTP, đường dẫn và lỗi CORS nếu có. Thử trình duyệt mục tiêu cùng các chế độ mạng khác nhau. Nếu hỗ trợ đa ngôn ngữ, hãy kiểm tra `srclang`, `label` và lựa chọn mặc định.

## 16. Những lỗi thường gặp và cách sửa

### Lỗi 1: Dùng `kind="subtitles"` cho track captions đầy đủ

```html
<!-- Chưa mô tả chính xác ý định nếu track chứa cả tiếng động và người nói -->
<track kind="subtitles"
       src="/tracks/vi-accessible.vtt"
       srclang="vi"
       label="Phụ đề tiếng Việt">
```

Nếu tệp thực chất cung cấp lời nói **và âm thanh phi lời nói để hỗ trợ người không nghe được**, nên dùng:

```html
<track kind="captions"
       src="/tracks/vi-accessible.vtt"
       srclang="vi"
       label="Phụ đề tiếp cận – Tiếng Việt">
```

### Lỗi 2: Quên `srclang` hoặc đặt sai mã ngôn ngữ

```html
<!-- Sai: mã không đúng và thiếu thông tin ngôn ngữ chuẩn -->
<track kind="captions"
       src="/tracks/vi.vtt"
       srclang="vn"
       label="Tiếng Việt">

<!-- Đúng -->
<track kind="captions"
       src="/tracks/vi.vtt"
       srclang="vi"
       label="Phụ đề tiếp cận – Tiếng Việt">
```

`vi` là mã ngôn ngữ tiếng Việt; `vn` là mã quốc gia không thay thế nó trong trường `srclang`.

### Lỗi 3: Viết `default="false"` để tắt mặc định

`default` là thuộc tính boolean. Sự có mặt của thuộc tính biểu thị trạng thái bật:

```html
<!-- Vẫn có default -->
<track kind="captions"
       src="/tracks/vi.vtt"
       srclang="vi"
       label="Tiếng Việt"
       default="false">

<!-- Không có default -->
<track kind="captions"
       src="/tracks/vi.vtt"
       srclang="vi"
       label="Tiếng Việt">
```

### Lỗi 4: Có captions nhưng không có transcript cho video hướng dẫn dài

Captions hỗ trợ đọc trong lúc video phát; người học muốn tìm lại đoạn mã hoặc học khi media tải lỗi vẫn có thể cần transcript. Cung cấp liên kết transcript ngoài trình phát để văn bản thực sự có thể mở độc lập.

Điều này là một khuyến nghị về khả năng sử dụng và phục hồi; phạm vi bắt buộc của từng loại phương án thay thế phụ thuộc tiêu chí tiếp cận được áp dụng.

### Lỗi 5: Tưởng captions truyền đạt đủ mọi hình ảnh

```text
Lời nói: "Bây giờ sửa thuộc tính như thế này."

Hình ảnh: name="email" được đổi thành type="email".
```

Captions chép đúng lời nói nhưng vẫn không cho biết người hướng dẫn đã sửa gì. Cần sửa lời thuyết minh hoặc thêm mô tả thao tác: “Thay thuộc tính type của input thành email; giữ nguyên name là email.” Không nên ghi đè một mô tả không hề được nói vào captions rồi gọi đó là bản chép lời trung thực.

### Lỗi 6: Đặt transcript chỉ bên trong `video`

```html
<!-- Transcript không bảo đảm hiển thị ở trình duyệt có hỗ trợ video -->
<video controls src="/media/bai-hoc.mp4">
  <p>Toàn bộ bản chép lời rất dài...</p>
</video>
```

Sửa: đặt transcript trong `section` riêng hoặc liên kết tới trang transcript **ngoài phần tử video**.

### Lỗi 7: Khai báo `kind="descriptions"` rồi coi như đã có audio description

Một track mô tả văn bản không tự bảo đảm được phát dưới dạng âm thanh trên tất cả trình duyệt. Cần thử tính năng thật, hoặc cung cấp phiên bản video có lời mô tả được trộn vào bản âm thanh, và descriptive transcript như phương án bổ sung.

### Lỗi 8: Chỉ chép lời thoại, bỏ các âm thanh báo trạng thái quan trọng

Nếu tiếng chuông xác nhận hay tiếng bíp lỗi là một phần logic bài học, captions cần mô tả nó. Bỏ toàn bộ âm thanh phi lời nói có ý nghĩa khiến người không nghe được mất tín hiệu thông tin.

### Lỗi 9: Video tự phát, ẩn điều khiển

```html
<!-- Không phù hợp làm mặc định cho video hướng dẫn học tập -->
<video autoplay src="/media/bai-hoc.mp4"></video>
```

Ví dụ thân thiện hơn:

```html
<video controls preload="metadata" width="960" height="540">
  <source src="/media/bai-hoc.mp4" type="video/mp4">
  <track kind="captions"
         src="/tracks/bai-hoc-vi.vtt"
         srclang="vi"
         label="Tiếng Việt"
         default>
</video>
```

Người học có thể tự bắt đầu, dừng, phát lại và chọn phụ đề. Trình duyệt còn có thể áp dụng chính sách hạn chế autoplay, nên không dựa vào nó để bảo đảm nội dung được phát.

## 17. Bài thực hành: bổ sung phương án tiếp cận cho video học HTML

**Bối cảnh.** Một trang đang nhúng video quay sẵn “Kiểm tra biểu mẫu HTML”. Nội dung video gồm:

- Người hướng dẫn nói từ `00:00` đến `00:04`: “Chúng ta kiểm tra ô email.”
- Từ `00:04` đến `00:08`, người hướng dẫn nói: “Nhập địa chỉ không hợp lệ rồi bấm Gửi.”
- Tại `00:08`, trình duyệt phát tiếng bíp báo lỗi.
- Từ `00:08` đến `00:13`, người hướng dẫn nói: “Trình duyệt chặn việc gửi dữ liệu.”
- Về hình ảnh, tại `00:04` người hướng dẫn nhập `abc` vào ô có nhãn Email; đến `00:08` một thông báo yêu cầu email hợp lệ xuất hiện **nhưng lời nói không đọc thông báo đó**.

HTML ban đầu:

```html
<main>
  <h1>Kiểm tra biểu mẫu HTML</h1>

  <video autoplay src="/media/kiem-tra-form.mp4"
         width="960" height="540"></video>
</main>
```

**Tài nguyên dự kiến sẽ có sau khi bạn chuẩn bị:**

| Tài nguyên | Đường dẫn minh họa |
| --- | --- |
| Video gốc | `/media/kiem-tra-form.mp4` |
| Captions tiếng Việt | `/tracks/kiem-tra-form-vi.vtt` |
| Trang phiên bản có mô tả âm thanh | `/bai-hoc/kiem-tra-form/co-mo-ta` |
| Bản chép lời có mô tả | Có thể đặt ngay dưới trình phát |

**Yêu cầu:**

1. Thay chế độ phát tự động bằng điều khiển gốc và thêm `preload="metadata"`.
2. Gắn `track kind="captions"` cho tiếng Việt, có `srclang`, `label` và `default`.
3. Viết các cue WebVTT theo mốc thời gian trên; nhớ thêm tiếng bíp.
4. Tạo transcript HTML có lời nói và mô tả hành động/ thông báo hiển thị mà lời thoại chưa cung cấp.
5. Thêm liên kết đến phiên bản video có mô tả âm thanh; không giả định rằng chỉ có `kind="descriptions"` là đủ.
6. Giải thích tại sao người không xem được video vẫn có thể đọc nội dung chính khi tệp media không tải.

<details>
<summary>Đáp án gợi ý để tự đối chiếu</summary>

**HTML:**

```html
<main>
  <h1>Kiểm tra biểu mẫu HTML</h1>

  <video controls preload="metadata" width="960" height="540">
    <source src="/media/kiem-tra-form.mp4" type="video/mp4">

    <track
      kind="captions"
      src="/tracks/kiem-tra-form-vi.vtt"
      srclang="vi"
      label="Phụ đề tiếp cận – Tiếng Việt"
      default>

    Trình duyệt không hỗ trợ video HTML.
  </video>

  <p>
    <a href="#ban-chep-loi">Đọc bản chép lời kèm mô tả thao tác</a>
  </p>

  <p>
    <a href="/bai-hoc/kiem-tra-form/co-mo-ta">
      Xem phiên bản có mô tả âm thanh
    </a>
  </p>

  <section id="ban-chep-loi" aria-labelledby="tieu-de-transcript">
    <h2 id="tieu-de-transcript">Bản chép lời và mô tả hình ảnh</h2>

    <p>
      <strong>00:00–00:04 – Người hướng dẫn:</strong>
      Chúng ta kiểm tra ô email.
    </p>

    <p>
      <strong>00:04–00:08 – Người hướng dẫn:</strong>
      Nhập địa chỉ không hợp lệ rồi bấm Gửi.
    </p>

    <p>
      <strong>00:04–00:08 – Mô tả hình ảnh:</strong>
      Người hướng dẫn nhập "abc" vào ô có nhãn Email.
    </p>

    <p>
      <strong>00:08 – Âm thanh:</strong>
      Tiếng bíp báo lỗi.
    </p>

    <p>
      <strong>00:08–00:13 – Người hướng dẫn:</strong>
      Trình duyệt chặn việc gửi dữ liệu.
    </p>

    <p>
      <strong>00:08–00:13 – Mô tả hình ảnh:</strong>
      Trình duyệt hiển thị thông báo yêu cầu nhập
      địa chỉ email hợp lệ.
    </p>
  </section>
</main>
```

**WebVTT:**

```vtt
WEBVTT

00:00:00.000 --> 00:00:04.000
Chúng ta kiểm tra ô email.

00:00:04.000 --> 00:00:08.000
Nhập địa chỉ không hợp lệ rồi bấm Gửi.

00:00:08.000 --> 00:00:13.000
[Tiếng bíp báo lỗi]
Trình duyệt chặn việc gửi dữ liệu.
```

**Giải thích:** Captions phản ánh lời thoại và tiếng bíp đồng bộ với video. Transcript bổ sung thông tin hình ảnh quan trọng: chuỗi `abc` được nhập và thông báo yêu cầu email hợp lệ xuất hiện. Liên kết đến phiên bản có mô tả âm thanh cung cấp đường truy cập phù hợp cho người cần lời thuyết minh hình ảnh. Transcript nằm ngoài `video` nên vẫn đọc được khi video tải lỗi.

Trong ứng dụng thật, hãy kiểm tra tệp media, tệp VTT và phiên bản có mô tả tồn tại; điều chỉnh mốc cue nếu lời nói thực tế không khớp chính xác mốc đã cho.

</details>

## 18. Danh sách kiểm tra trước khi xuất bản

- [ ] Video hoặc audio có `controls` và người dùng tự phát/dừng/tua được?
- [ ] Có captions chính xác, đồng bộ với lời nói và âm thanh phi lời nói quan trọng khi cần?
- [ ] `track` có `kind`, `src`, `srclang` và `label` đúng?
- [ ] Tệp `.vtt` có dòng `WEBVTT`, timestamp hợp lệ, mã hóa tiếng Việt đúng?
- [ ] Khi tắt tiếng, captions có giúp hiểu nội dung **âm thanh** không?
- [ ] Có transcript dễ tìm, đọc được mà không cần mở trình phát?
- [ ] Transcript có cấu trúc tiêu đề, đoạn văn, nhãn người nói và thông tin kỹ thuật đủ rõ?
- [ ] Hình ảnh thiết yếu chưa được lời thoại nói tới đã có mô tả phù hợp?
- [ ] Nếu cần audio description, có giải pháp phát được kiểm chứng trên nền tảng mục tiêu?
- [ ] Có phương án cho trường hợp video phát lỗi, tệp VTT không tải hoặc mạng chậm?
- [ ] Nếu có nhiều track, tên ngôn ngữ và lựa chọn mặc định rõ ràng?
- [ ] Đã kiểm tra thao tác bàn phím, trình phát và liên kết transcript?
- [ ] Khi cập nhật video, captions, transcript và mô tả có được cập nhật đồng bộ?
- [ ] Đã đối chiếu loại media và mức yêu cầu WCAG liên quan, thay vì mặc định một phương án áp dụng được cho mọi trường hợp?

## 19. Ghi nhớ

- **Captions** là văn bản đồng bộ với video, bao gồm lời nói và các âm thanh phi lời nói có ý nghĩa; **subtitles** thường phục vụ lời thoại hoặc dịch ngôn ngữ.
- **Transcript** giúp đọc nội dung độc lập với trình phát; **descriptive transcript** bổ sung cả thông tin hình ảnh thiết yếu.
- **Audio description** truyền đạt hình ảnh quan trọng chưa có trong âm thanh gốc. Chỉ gắn `kind="descriptions"` không bảo đảm trình duyệt sẽ đọc mô tả thành tiếng.
- HTML hỗ trợ phụ đề qua `<track>` và tệp `WebVTT`; khai báo đúng `kind`, `src`, `srclang`, `label` và `default` khi phù hợp.
- Viết captions chính xác, có thời gian và âm thanh quan trọng; đừng để phụ đề tự động chưa kiểm tra trở thành bản xuất bản cuối.
- Ưu tiên `controls` và transcript hoặc liên kết văn bản **ngoài phần tử video** để người dùng vẫn tiếp cận được nội dung khi script không chạy hoặc media tải lỗi.
- Hãy kiểm tra khả năng tiếp cận **bằng việc xem, nghe, tắt tiếng, chỉ nghe, dùng bàn phím và thử trình phát**, không chỉ bằng việc nhìn có thẻ `track` trong nguồn HTML.

**Tài liệu tham khảo:** [HTML Living Standard – Media elements](https://html.spec.whatwg.org/multipage/media.html), [MDN – The track element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/track), [MDN – WebVTT](https://developer.mozilla.org/en-US/docs/Web/API/WebVTT_API), [W3C WAI – Making Audio and Video Media Accessible](https://www.w3.org/WAI/media/av/), [WCAG 2.2, Guideline 1.2](https://www.w3.org/TR/WCAG22/#time-based-media).
