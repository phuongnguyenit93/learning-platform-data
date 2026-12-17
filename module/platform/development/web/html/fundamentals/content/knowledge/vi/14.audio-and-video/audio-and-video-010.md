# Tránh để nội dung quan trọng chỉ xuất hiện trong âm thanh hoặc video

Trong chương **Âm thanh và video** của học phần **WEB_HTML**, chúng ta học cách xuất bản nội dung đa phương tiện mà **không biến âm thanh hoặc hình ảnh chuyển động thành con đường duy nhất để tiếp cận thông tin**. Người dùng có thể không nghe được tiếng, không nhìn rõ hình, sử dụng trình đọc màn hình, ở nơi cần tắt âm thanh, hoặc đang dùng mạng yếu khiến tệp media không tải nổi. Nếu mọi chỉ dẫn đều nằm trong video, họ sẽ không biết cần làm gì.

Nguyên tắc nền tảng là **thông điệp quan trọng phải có phương án tiếp cận tương đương**. Với từng loại media, ta có thể dùng nội dung HTML, bản chép lời (*transcript*), phụ đề chứa thông tin âm thanh (*captions*), mô tả âm thanh (*audio description*) và trình phát có điều khiển. Các kỹ thuật này bổ sung cho nhau, không phải các tên khác nhau của cùng một tính năng.

Bài học gắn với mục tiêu **WEB_HTML**: xây dựng tài liệu đúng ngữ nghĩa, dễ tiếp cận; hiểu cách trình duyệt phân tích HTML, tạo DOM và tải tài nguyên; bảo đảm trang vẫn hữu ích khi tải chậm hoặc khi một tệp gặp lỗi.

Sau bài học, bạn có thể:

- Nhận diện thông tin quan trọng đang bị “khóa” trong âm thanh, video hoặc hình chuyển động.
- Chọn phương án thay thế phù hợp với **audio-only**, **video-only** và **video có âm thanh**.
- Viết hướng dẫn HTML đọc được độc lập với trình phát, bản chép lời có cấu trúc và captions dạng WebVTT.
- Phân biệt captions với subtitles dịch ngôn ngữ, transcript và audio description.
- Sử dụng `<audio>`, `<video>`, `<source>`, `<track>`, `controls`, `preload` và `poster` đúng mục đích.
- Kiểm tra nội dung khi người dùng tắt tiếng, tắt hình, tắt JavaScript hoặc gặp lỗi mạng.

## 1. Vì sao chỉ đăng một tệp media là chưa đủ?

Giả sử một bài học có câu:

> Xem video sau để biết cách lưu tài liệu.

Video minh họa ba thao tác: mở menu **Tệp**, chọn **Lưu**, xác nhận thông báo thành công. Nhưng bên dưới không có hướng dẫn bằng chữ. Khi video không tải hoặc người dùng không nhìn thấy các thao tác trên màn hình, kiến thức chính bị mất.

Hãy so sánh hai cách xây dựng trang:

```html
<!-- Chưa đủ: thông tin thao tác chỉ xuất hiện trong video -->
<h2>Cách lưu tài liệu</h2>
<video controls src="/media/luu-tai-lieu.mp4"></video>
```

Và:

```html
<section aria-labelledby="cach-luu">
  <h2 id="cach-luu">Cách lưu tài liệu</h2>
  <ol>
    <li>Mở menu <strong>Tệp</strong>.</li>
    <li>Chọn <strong>Lưu</strong>.</li>
    <li>Kiểm tra thông báo <strong>Đã lưu thành công</strong>.</li>
  </ol>

  <p>Video bên dưới minh họa ba bước trên.</p>
  <video controls preload="metadata" width="640">
    <source src="/media/luu-tai-lieu.mp4" type="video/mp4">
    Trình duyệt không hỗ trợ phần tử video.
  </video>
</section>
```

Ở phiên bản thứ hai, **nội dung học tập chính đã có trong HTML**. Video làm rõ vị trí thao tác và trình tự thực hiện, nhưng người học không bắt buộc tải video để hoàn thành bài. Danh sách `<ol>` vẫn có ngữ nghĩa khi CSS và JavaScript không hoạt động.

**Lưu ý:** văn bản đặt *bên trong* `<video>...</video>` chỉ là nội dung dự phòng cho môi trường không hỗ trợ cơ chế phần tử media. Nó **không được bảo đảm sẽ xuất hiện khi trình duyệt hỗ trợ video nhưng tệp MP4 trả lỗi 404, kết nối bị đứt hoặc codec không giải mã được**. Vì vậy, hướng dẫn chính phải nằm **ngoài phần tử video**.

## 2. Trước tiên, xác định loại nội dung và thông tin cần giữ lại

Không có một phương án áp dụng y hệt cho mọi media.

| Loại nội dung | Ví dụ | Thông tin có thể bị mất | Phương án tiếp cận cần xem xét |
| --- | --- | --- | --- |
| **Chỉ có âm thanh** (*audio-only*) | Podcast, bài giảng thu âm | Lời nói, thông báo, âm thanh mang nghĩa | **Bản chép lời** đầy đủ nội dung có nghĩa, bao gồm âm thanh quan trọng. |
| **Chỉ có video** (*video-only*, không có tiếng) | Clip mô tả thao tác không lời | Chuyển động, vật thể, thứ tự hành động | Văn bản mô tả tương đương hoặc **một phương án âm thanh** truyền tải diễn biến cần thiết, tùy yêu cầu khả năng truy cập. |
| **Video có tiếng** | Hướng dẫn thao tác có lời thuyết minh | Lời nói, âm thanh cảnh báo, thông tin chỉ hiện bằng hình | **Captions** cho âm thanh; **mô tả phần hình quan trọng** bằng lời thuyết minh, audio description hoặc bản thay thế đa phương tiện; văn bản HTML hướng dẫn thao tác. |
| **Trực tiếp** (*live*) | Webinar, buổi thuyết trình phát trực tiếp | Lời nói chưa có tệp chép lời, thông tin trình chiếu | Giải pháp **captions trực tiếp**, tài liệu đi kèm và cách tiếp cận nội dung theo nhu cầu. |
| **Ảnh động trang trí** | Hiệu ứng hình chạy nền | Thường không chứa dữ kiện cần hiểu | Không đặt thông tin duy nhất vào chuyển động; cân nhắc tắt/giảm hiệu ứng theo sở thích người dùng. |

Trước khi viết HTML, hãy ghi lại: **người không xem/nghe được media phải biết hoặc làm được điều gì?** Ví dụ, với video “Nộp bài tập”, mục tiêu là biết đường dẫn trang nộp, tên nút, dữ liệu cần nhập, giới hạn tệp và điều kiện nhận kết quả. Đó là phần nội dung tối thiểu cần được truyền đạt ngoài video.

### Ba lớp thông tin trong một video có tiếng

1. **Lời nói:** giảng viên giải thích “Chọn nút Lưu”.
2. **Âm thanh phi ngôn ngữ có nghĩa:** tiếng cảnh báo, tiếng xác nhận, âm thanh thiết bị báo lỗi.
3. **Thông tin nhìn thấy:** con trỏ chỉ vào vị trí nút, chữ thông báo trên màn hình, trạng thái trước và sau thao tác.

Một bản chép lời chỉ ghi câu “Chọn nút Lưu” có thể chưa đủ nếu người xem còn phải biết **nút nằm ở đâu** hay **trên màn hình hiện thông báo gì**. Vì vậy, cần xem xét cả âm thanh lẫn hình ảnh, không chỉ chuyển giọng nói thành chữ.

## 3. Đặt nội dung thiết yếu trực tiếp trong HTML

Cách bền vững nhất là **không gửi toàn bộ kiến thức quan trọng vào một tệp media**. Tạo cấu trúc nội dung trước, rồi dùng audio/video như một cách minh họa hoặc học bổ sung.

Ví dụ một bài học HTML:

```html
<article>
  <h1>Tạo liên kết tới phần nội dung</h1>
  <p>
    Để liên kết tới một phần ngay trong tài liệu,
    đặt <code>id</code> lên phần đích
    và dùng <code>href="#ten-id"</code> ở liên kết.
  </p>

  <h2>Các bước thực hiện</h2>
  <ol>
    <li>Thêm <code>id="huong-dan"</code> vào tiêu đề đích.</li>
    <li>Viết <code>&lt;a href="#huong-dan"&gt;Xem hướng dẫn&lt;/a&gt;</code>.</li>
    <li>Kiểm tra liên kết dẫn đúng tới tiêu đề.</li>
  </ol>

  <h2 id="huong-dan">Hướng dẫn minh họa</h2>
  <p>
    Video dưới đây trình bày các bước đã liệt kê.
    Nội dung chữ phía trên vẫn đủ để thực hành khi video không tải.
  </p>
  <video controls preload="metadata" width="640">
    <source src="/media/lien-ket-noi-trang.mp4" type="video/mp4">
    Trình duyệt không hỗ trợ phần tử video.
  </video>
</article>
```

Ngữ nghĩa có ích ở đây:

- `<h1>` và `<h2>` tạo cấu trúc tài liệu để người dùng điều hướng theo tiêu đề.
- `<ol>` biểu diễn trình tự cần thực hiện, không phụ thuộc hình động.
- `<code>` phân biệt cú pháp HTML với lời giải thích.
- `<video controls>` chỉ là một phương tiện bổ sung, không phải nơi duy nhất chứa ví dụ.

Đối với số liệu trong video, nên đưa dữ liệu quan trọng thành bảng HTML; với các bước thao tác, dùng danh sách; với công thức, dùng ký hiệu văn bản hoặc MathML khi thích hợp; với đường dẫn, dùng **liên kết thật** thay vì chỉ chiếu URL vài giây trên màn hình.

## 4. Bản chép lời (transcript) cho âm thanh và video

**Transcript** là văn bản trình bày nội dung âm thanh theo diễn biến, có thể bao gồm lời người nói và mô tả những âm thanh mang ý nghĩa. Với một bản mô tả đầy đủ media, transcript còn có thể bổ sung thông tin hình ảnh quan trọng mà âm thanh không nói ra.

Một đoạn podcast minh họa phát biểu:

```text
00:00 — Người hướng dẫn: Để lưu bài học, mở menu Tệp.
00:06 — Người hướng dẫn: Chọn Lưu và đợi thông báo xác nhận.
00:10 — [Âm thanh thông báo thành công]
00:12 — Người hướng dẫn: Nếu có lỗi, đừng đóng trang trước khi kiểm tra.
```

Trong HTML, có thể trình bày:

```html
<section aria-labelledby="audio-luu">
  <h2 id="audio-luu">Nghe hướng dẫn lưu bài</h2>

  <audio controls preload="none">
    <source src="/media/huong-dan-luu.mp3" type="audio/mpeg">
    <source src="/media/huong-dan-luu.ogg" type="audio/ogg">
    Trình duyệt không hỗ trợ phần tử audio.
  </audio>

  <h3>Bản chép lời</h3>
  <p><strong>00:00 — Người hướng dẫn:</strong>
    Để lưu bài học, mở menu Tệp.</p>
  <p><strong>00:06 — Người hướng dẫn:</strong>
    Chọn Lưu và đợi thông báo xác nhận.</p>
  <p><strong>00:10 — [Âm thanh xác nhận thành công]</strong></p>
  <p><strong>00:12 — Người hướng dẫn:</strong>
    Nếu có lỗi, đừng đóng trang trước khi kiểm tra.</p>
</section>
```

Transcript nằm **ngoài `audio`**, nên người đọc có thể xem trực tiếp mà không cần trình phát hoặc tải tệp âm thanh. Dấu thời gian không phải lúc nào cũng bắt buộc, nhưng hữu ích khi người học cần đối chiếu một phần bản chép lời với nội dung phát.

### Transcript nên chứa những gì?

- **Lời nói đầy đủ và chính xác**, không chỉ tóm tắt tùy tiện nếu mục tiêu là bản chép lời.
- **Người nói**, nếu có nhiều nhân vật và việc phân biệt họ ảnh hưởng cách hiểu.
- **Âm thanh quan trọng**, ví dụ `[Chuông báo lỗi]`, `[Tiếng gõ cửa]`, khi chúng mang thông tin.
- **Thông tin hình ảnh thiết yếu**, nếu đang cung cấp bản thay thế văn bản hoàn chỉnh cho video có cảnh quay hoặc chữ trên màn hình mà lời nói không diễn đạt.

Đừng tự động đưa mọi tiếng động nền không liên quan vào transcript. Ngược lại, không được bỏ một tiếng báo lỗi nếu người nghe phải dựa vào nó để biết thao tác thất bại.

### Bản chép lời không phải chỉ là một bản tóm tắt

Ví dụ:

```html
<p>Nội dung video: Hướng dẫn lưu bài học.</p>
```

Câu trên hữu ích như mô tả ngắn, nhưng **không thay thế** nội dung của một video dài có nhiều chỉ dẫn. Nếu video chứa các bước cụ thể, thông báo lỗi và trường hợp ngoại lệ, trang cần đưa những thông tin đó vào hướng dẫn HTML hoặc bản thay thế chi tiết tương đương.

## 5. Captions, subtitles và transcript khác nhau như thế nào?

Ba loại tài nguyên đều có thể chứa chữ, nhưng chúng phục vụ các nhu cầu khác nhau.

| Loại | Đặc điểm | Người dùng nhận được gì? |
| --- | --- | --- |
| **Captions** (phụ đề cho nội dung âm thanh) | Văn bản được đồng bộ theo thời gian với video, bao gồm lời nói và âm thanh cần hiểu. | Theo dõi video khi không nghe được, tắt tiếng hoặc ở nơi ồn ào. |
| **Subtitles** (phụ đề dịch/ngôn ngữ) | Văn bản đồng bộ chủ yếu chuyển lời thoại sang ngôn ngữ khác; không nhất thiết mô tả mọi âm thanh phi lời. | Hiểu lời thoại bằng ngôn ngữ mình chọn. |
| **Transcript** (bản chép lời) | Nội dung văn bản có thể đọc độc lập, không cần media đang phát. | Đọc, tìm kiếm, dịch, sao chép và học lại không phụ thuộc trình phát. |
| **Audio description** (mô tả âm thanh) | Lời bổ sung diễn tả thông tin hình ảnh quan trọng không được lời thoại gốc nói tới. | Tiếp cận diễn biến hoặc nội dung hiển thị mà người không nhìn thấy video sẽ bỏ lỡ. |

Không nên coi một tệp chỉ chép lời thoại là “captions đầy đủ” khi video còn có tiếng chuông báo lỗi hay âm thanh thay đổi trạng thái. Mặt khác, **captions đồng bộ không tự động thay thế transcript có thể đọc độc lập** nếu người học cần tra cứu kiến thức mà không mở video.

### Captions cũng cần mô tả âm thanh mang nghĩa

Trong video học tập, các chú thích như `[Tiếng chuông báo lỗi]`, `[Người trình bày cười]` hoặc `[Tiếng gõ mạnh]` có thể cần được hiển thị nếu chúng ảnh hưởng đến nội dung. Không đưa các chỉ dẫn âm thanh vô ích hoặc mô tả quá dài khiến người xem không kịp đọc.

### Captions không phải mô tả thay cho hình ảnh

Nếu video chỉ bằng hình cho thấy người hướng dẫn bấm nút **Xuất PDF** nhưng người nói lại bảo “Sau đó hãy chọn nút này”, captions ghi “Sau đó hãy chọn nút này” **không giúp người không nhìn thấy biết nút nào**. Hãy sửa lời thuyết minh thành “Chọn nút Xuất PDF ở góc trên bên phải” hoặc cung cấp mô tả hình ảnh phù hợp.

## 6. Dùng `<video>`, `<source>` và `<track kind="captions">`

HTML cung cấp phần tử `<track>` để liên kết một **text track** đồng bộ với media. Đối với captions, `track` thường trỏ đến tệp **WebVTT**:

```html
<video controls preload="metadata" width="800" height="450">
  <source src="/media/luu-bai.webm" type="video/webm">
  <source src="/media/luu-bai.mp4" type="video/mp4">

  <track
    kind="captions"
    src="/media/luu-bai.vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default>

  Trình duyệt không hỗ trợ phần tử video.
</video>
```

Đọc các thành phần:

| Thuộc tính/phần tử | Ý nghĩa |
| --- | --- |
| `controls` | Yêu cầu trình duyệt hiển thị bộ điều khiển phát/dừng, tua, âm lượng... theo khả năng của trình duyệt. |
| `preload="metadata"` | Gợi ý chỉ tải metadata ban đầu; trình duyệt quyết định cách thực hiện. |
| `source src` | Cung cấp URL media có thể phát; nguồn được xét dựa trên khả năng hỗ trợ định dạng và codec. |
| `source type` | Khai báo kiểu nội dung như `video/webm`, `video/mp4`. MIME container không tự bảo đảm mọi codec bên trong được hỗ trợ. |
| `track kind="captions"` | Cung cấp captions đồng bộ chứa lời nói và âm thanh có ý nghĩa. |
| `track src` | Trỏ tới tệp WebVTT thực tế, không phải đường dẫn video. |
| `srclang="vi"` | Nêu ngôn ngữ của captions. |
| `label="Tiếng Việt"` | Nhãn hiển thị khi người dùng chọn track trong trình phát. |
| `default` | Đánh dấu đây là lựa chọn mặc định trong nhóm track tương ứng, tùy thuật toán và cài đặt của người dùng/trình duyệt. |

Các URL `/media/...` chỉ là dữ liệu minh họa; **bài này không tạo tệp MP4/WebM/VTT thật**. Khi triển khai, bạn phải xuất bản chúng tại đúng URL và kiểm tra được trong Network.

### Một ví dụ WebVTT hợp lệ

Nội dung tệp giả định `/media/luu-bai.vi.vtt`:

```vtt
WEBVTT

00:00:00.000 --> 00:00:04.000
Người hướng dẫn: Mở menu Tệp.

00:00:04.000 --> 00:00:08.000
Chọn Lưu và chờ thông báo.

00:00:08.000 --> 00:00:10.000
[Âm thanh xác nhận thành công]

00:00:10.000 --> 00:00:14.000
Nếu có lỗi, giữ trang mở để kiểm tra.
```

Các quy tắc quan trọng:

1. Dòng đầu là `WEBVTT`, rồi đến dòng trống.
2. Mỗi cue có **khoảng thời gian bắt đầu/kết thúc** theo dạng `hh:mm:ss.mmm --> hh:mm:ss.mmm` và nội dung cần hiển thị.
3. Các cue cách nhau bằng dòng trống; khoảng thời gian phải khớp với media thật và đủ cho người dùng đọc.
4. Chữ trên captions phải đúng với nội dung âm thanh và có thể gồm mô tả âm thanh quan trọng.
5. Tệp cần được phân phối theo cách phù hợp; máy chủ nên phục vụ WebVTT với MIME **`text/vtt`**.

Với nhiều ngôn ngữ captions, cung cấp các track `srclang` và `label` riêng, ví dụ tiếng Việt và tiếng Anh; kiểm tra nhãn không trùng gây khó chọn. Không dùng `kind="subtitles"` như một cách “lách” yêu cầu captions khi phần nội dung cần cả thông tin phi lời. Nếu video có nhiều audio track với thông tin khác nhau, cần kiểm tra phụ đề phù hợp cho trải nghiệm thực tế.

### Chú ý đường dẫn, CORS và tải track

Trình duyệt có thể hỗ trợ video nhưng tệp VTT vẫn không xuất hiện vì URL sai, trả lỗi 404, cấu hình MIME không phù hợp hoặc bị giới hạn truy cập khác nguồn (*cross-origin*). Text tracks tải từ nguồn khác có thể cần thiết lập CORS phù hợp và thuộc tính `crossorigin` tương ứng trên phần tử media. Hãy kiểm tra thông báo trong DevTools, Network và thử bật captions bằng điều khiển của trình phát; không chỉ nhìn thấy `<track>` trong DOM rồi kết luận người dùng đã xem được.

## 7. Thông tin chỉ nằm trên hình: audio description và mô tả HTML

Giả sử video hướng dẫn gồm lời nói:

> Chọn mục tương ứng rồi xác nhận.

Trên hình, người hướng dẫn thực ra đã chọn **Xuất PDF**, sau đó bấm **Xác nhận**. Người không nhìn thấy video sẽ không thể thực hiện thao tác nếu lời nói không gọi tên các mục.

Cách cải thiện ngay khi sản xuất media là **đưa thông tin hình ảnh quan trọng vào lời dẫn gốc**:

> Trên thanh công cụ góc trên bên phải, chọn “Xuất PDF”. Khi hộp thoại xuất hiện, chọn “Xác nhận” để tải tệp.

Lời dẫn cụ thể giúp nhiều người dùng cùng lúc, không cần chờ tạo một track mô tả riêng. Khi video vẫn chứa những diễn biến quan trọng không có chỗ để giải thích trong lời nói gốc, có thể cần **phiên bản video có audio description** hoặc một cơ chế mô tả bổ sung.

### Audio description có nhiệm vụ riêng

Audio description diễn tả những thông tin hình ảnh đáng kể trong các khoảng không có lời thoại hoặc bằng một phiên bản media được biên tập phù hợp. Ví dụ:

```text
00:03 — [Mô tả hình ảnh] Con trỏ chuyển đến nút Xuất PDF
ở góc trên bên phải.

00:07 — [Lời hướng dẫn gốc] Nhấn Xác nhận để tải xuống.
```

Trong HTML có loại track `kind="descriptions"`, nhưng **khả năng trình duyệt và trình phát thực sự phát/đọc track mô tả không đồng đều**. Không thể chỉ gắn:

```html
<track
  kind="descriptions"
  src="/media/mo-ta-hinh-anh.vi.vtt"
  srclang="vi"
  label="Mô tả hình ảnh">
```

rồi cho rằng mọi người dùng trình đọc màn hình đều nhận được mô tả. Nếu sản phẩm dựa vào audio description, hãy **kiểm tra trình phát, thiết bị và công nghệ hỗ trợ mục tiêu**, hoặc cung cấp một phiên bản video có lời mô tả được trộn vào âm thanh cùng liên kết lựa chọn rõ ràng.

### Phần mô tả ngay trong HTML

Khi video chỉ mang một quy trình ngắn, một danh sách có cấu trúc có thể là phương án thay thế hữu ích:

```html
<section aria-labelledby="xuat-pdf">
  <h2 id="xuat-pdf">Xuất tài liệu thành PDF</h2>
  <ol>
    <li>Mở tài liệu cần xuất.</li>
    <li>Chọn <strong>Xuất PDF</strong> ở góc trên bên phải.</li>
    <li>Trong hộp thoại, chọn <strong>Xác nhận</strong>.</li>
    <li>Kiểm tra tệp PDF đã được tải về.</li>
  </ol>
  <p>Video minh họa các thao tác này nằm ở phần dưới.</p>
</section>
```

Nếu video chứa thông tin chuyên môn hoặc tình huống phức tạp hơn bốn bước này, bản thay thế cũng phải có **đủ dữ kiện và quan hệ để đạt cùng mục tiêu học tập**. Một đoạn mô tả rất ngắn có thể không tương đương với video dài.

## 8. Kiểm soát trình phát: `controls`, autoplay và khả năng tương tác

Để người dùng có thể chủ động nghe/xem, nên bắt đầu bằng trình phát có điều khiển gốc:

```html
<audio controls preload="none">
  <source src="/media/bai-giang.mp3" type="audio/mpeg">
  Trình duyệt không hỗ trợ phần tử audio.
</audio>
```

```html
<video controls preload="metadata" poster="/images/anh-dai-dien.webp"
       width="800" height="450">
  <source src="/media/bai-giang.mp4" type="video/mp4">
  <track kind="captions" src="/media/bai-giang.vi.vtt"
         srclang="vi" label="Tiếng Việt" default>
  Trình duyệt không hỗ trợ phần tử video.
</video>
```

Các lựa chọn cần cân nhắc:

- **`controls`**: ưu tiên để người dùng có thể dừng, phát, tua và điều chỉnh âm lượng. Nếu dùng trình phát tùy chỉnh, phải xây dựng tương tác bằng bàn phím và tên truy cập được cho mọi nút, thanh trượt và menu captions.
- **`autoplay`**: tránh tự phát âm thanh bất ngờ; trình duyệt có thể chặn autoplay có tiếng theo chính sách riêng. Media tự phát có thể cản trở khả năng nghe trình đọc màn hình và sự tập trung.
- **`muted`**: tắt tiếng lúc đầu, không phải phương án thay thế cho captions. Một người dùng không nghe được vẫn cần biết nội dung âm thanh.
- **`loop`**: chỉ dùng khi lặp lại phục vụ mục tiêu rõ ràng; nội dung lặp liên tục có thể gây khó chịu hoặc mất tập trung.
- **`preload="none"` / `"metadata"` / `"auto"`**: gợi ý về việc tải tài nguyên; trình duyệt có thể quyết định khác. `preload` không tự tạo phương án tiếp cận thay thế.
- **`poster`**: ảnh đại diện trước khi phát video; không có `alt` riêng trên `video` cho poster. Thông tin quan trọng hiển thị trong poster phải xuất hiện trong HTML hoặc nội dung khác có thể truy cập được.

Nếu một media có tiếng tự phát lâu hơn vài giây, người dùng cần khả năng tạm dừng/dừng hoặc điều chỉnh âm lượng độc lập với âm lượng hệ thống theo các yêu cầu khả năng truy cập liên quan. Với nội dung học tập, **không tự phát** thường là thiết kế đơn giản và dễ kiểm soát hơn.

### Đường phát lỗi khác với trình duyệt không hỗ trợ phần tử

Trong đoạn:

```html
<video controls>
  <source src="/media/khong-ton-tai.mp4" type="video/mp4">
  Không thể phát video trong trình duyệt này.
</video>
```

Nếu trình duyệt có hỗ trợ `video` nhưng URL trả 404, nội dung chữ bên trong `video` **không nhất thiết hiện lên**. Ngoài ra, `source` có thể được bỏ qua vì định dạng không hỗ trợ, hoặc một tệp đã chọn có thể giải mã thất bại; không được suy rằng mọi lỗi sẽ khiến trình duyệt thử toàn bộ nguồn theo cách ứng dụng mong muốn.

Đặt hướng dẫn và phương án truy cập thay thế **bên ngoài trình phát**:

```html
<p>
  Nếu video không phát, hãy làm theo
  <a href="#cac-buoc">các bước bằng văn bản bên dưới</a>.
</p>
<ol id="cac-buoc">
  <li>Mở menu Tệp.</li>
  <li>Chọn Lưu.</li>
  <li>Kiểm tra thông báo thành công.</li>
</ol>
```

Không dùng một thông báo lỗi chỉ sinh qua JavaScript làm **cách duy nhất** để người học tìm được bản thay thế. Một liên kết hoặc tiêu đề HTML tĩnh thường bền vững hơn.

## 9. Trang mẫu hoàn chỉnh: học được dù video không chạy

Tài liệu dưới đây sử dụng văn bản có cấu trúc làm nội dung chính, video làm phần minh họa và WebVTT cho captions. Tệp `/media/luu-bai.mp4`, `/media/luu-bai.vi.vtt` và `/images/luu-bai.webp` là **đường dẫn minh họa, không phải tệp đã được tạo**.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hướng dẫn lưu bài học</title>
  <style>
    body {
      max-width: 52rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #222;
    }
    video { display: block; max-width: 100%; height: auto; }
    a:focus-visible, summary:focus-visible {
      outline: 3px solid #005fcc;
      outline-offset: 3px;
    }
  </style>
</head>
<body>
  <header>
    <h1>Lưu bài học trên trình soạn thảo</h1>
    <p>
      Bạn có thể đọc các bước ngay trên trang
      hoặc xem video để quan sát vị trí nút.
    </p>
  </header>

  <main>
    <article>
      <section aria-labelledby="cac-buoc">
        <h2 id="cac-buoc">Các bước thực hiện</h2>
        <ol>
          <li>Mở menu <strong>Tệp</strong>.</li>
          <li>Chọn <strong>Lưu</strong>.</li>
          <li>Chờ thông báo <strong>Đã lưu thành công</strong>.</li>
          <li>Nếu có thông báo lỗi, giữ tài liệu mở để kiểm tra.</li>
        </ol>
        <p>
          <strong>Quan trọng:</strong>
          Đừng đóng trang khi chưa xác nhận nội dung đã được lưu.
        </p>
      </section>

      <section aria-labelledby="video-minh-hoa">
        <h2 id="video-minh-hoa">Video minh họa</h2>
        <p>
          Video có lời hướng dẫn tiếng Việt và phụ đề tiếng Việt.
          Nếu không phát được, phần Các bước thực hiện phía trên
          vẫn cung cấp đầy đủ thao tác.
        </p>

        <video controls preload="metadata"
               poster="/images/luu-bai.webp"
               width="800" height="450">
          <source src="/media/luu-bai.mp4" type="video/mp4">
          <track kind="captions"
                 src="/media/luu-bai.vi.vtt"
                 srclang="vi"
                 label="Tiếng Việt"
                 default>
          Trình duyệt không hỗ trợ phần tử video.
        </video>

        <details>
          <summary>Xem bản chép lời của video</summary>
          <p><strong>00:00:</strong> Mở menu Tệp.</p>
          <p><strong>00:04:</strong> Chọn Lưu và chờ thông báo.</p>
          <p><strong>00:08:</strong>
            [Âm thanh xác nhận thành công]
          </p>
          <p><strong>00:10:</strong>
            Nếu có lỗi, giữ trang mở để kiểm tra.
          </p>
        </details>
      </section>
    </article>
  </main>
</body>
</html>
```

Điểm đáng chú ý:

1. **Bốn bước chính nằm trong `<ol>`** và vẫn đọc được khi trình duyệt chưa tải video.
2. **Cảnh báo quan trọng nằm trong HTML** thay vì chỉ hiện chữ vài giây trên video.
3. Video dùng `controls` và có track captions; người học không bị buộc phải nghe âm thanh.
4. **Transcript là HTML** nằm trong `details`, có thể mở bằng phần tử `summary` hỗ trợ tương tác gốc; người học có thể tìm và sao chép nội dung.
5. Tệp video, ảnh poster và VTT có thể tải chậm mà trang vẫn có tiêu đề, hướng dẫn và cảnh báo.
6. Khi dùng thực tế, transcript, captions và lời thuyết minh phải **đồng bộ với nội dung video đã sản xuất**, không sao chép mù quáng dữ liệu minh họa.

Việc đưa transcript trong `<details>` là tùy chọn trình bày. Nếu nội dung transcript cực kỳ quan trọng, dài hoặc cần được tìm thấy ngay, bạn có thể để nó hiện trực tiếp dưới một tiêu đề thay vì thu gọn.

## 10. Video nhúng từ bên thứ ba: đừng để tài liệu phụ thuộc iframe

Một trang có thể nhúng video qua `<iframe>` từ dịch vụ ngoài. Khi đó, khả năng phát và chất lượng captions còn phụ thuộc vào trình phát của dịch vụ:

```html
<section aria-labelledby="video-ngoai">
  <h2 id="video-ngoai">Minh họa tạo DOM</h2>
  <p>
    Trước khi xem video: trình duyệt đọc HTML,
    tạo cây DOM rồi sử dụng CSS để tính kiểu hiển thị.
  </p>

  <iframe
    title="Video minh họa trình duyệt tạo DOM"
    src="https://video.example.org/embed/123"
    width="640"
    height="360"
    loading="lazy"
    allowfullscreen>
  </iframe>

  <h3>Tóm tắt các bước chính</h3>
  <ol>
    <li>Tải và phân tích các byte HTML.</li>
    <li>Tạo các nút phần tử và văn bản trong DOM.</li>
    <li>Kết hợp thông tin CSS để tính bố cục và vẽ trang.</li>
  </ol>
</section>
```

Trong ví dụ, `video.example.org` là **tên miền minh họa**, không phải dịch vụ đang hoạt động. Ứng dụng cần thay bằng URL nhúng hợp lệ và chỉ nhúng nguồn tin cậy.

`title` giúp đặt tên cho iframe; nó **không thay thế captions hay transcript** của video. `loading="lazy"` có thể trì hoãn tải nội dung nhúng để giảm chi phí ban đầu, nhưng tài liệu HTML xung quanh vẫn phải có đủ thông tin thiết yếu. Nếu nội dung thực tế phức tạp, bản tóm tắt ba bước có thể chưa đủ: cần một bản thay thế chi tiết tương đương.

Đừng dựa vào khả năng tự động tạo captions của nền tảng bên ngoài mà không kiểm tra độ chính xác của thuật ngữ, con số, tên riêng và âm thanh có ý nghĩa.

## 11. Kiểm tra thông tin quan trọng khi tắt tiếng, tắt hình và mất mạng

Hãy thử nghiệm trực tiếp theo những tình huống người dùng thực tế có thể gặp:

| Tình huống | Câu hỏi cần trả lời |
| --- | --- |
| **Tắt tiếng video** | Captions có hiển thị lời nói và âm thanh quan trọng không? |
| **Không xem được hình** | Lời thuyết minh, audio description hoặc bản HTML thay thế có giải thích các thao tác chỉ hiện trên màn hình không? |
| **Không tải được audio/video** | Người đọc vẫn có đủ bước, cảnh báo, số liệu và liên kết cần thiết không? |
| **Tắt JavaScript** | Phần HTML cốt lõi, liên kết và trình phát có điều khiển gốc còn hữu ích không? |
| **Dùng bàn phím** | Có thể đến và thao tác các điều khiển trình phát, mở transcript, chọn captions mà không cần chuột không? |
| **Dùng trình đọc màn hình** | Tên vùng nội dung, nút và trình phát có dễ hiểu không? Có thông tin chỉ truyền qua âm thanh hoặc màu sắc không? |
| **Mạng chậm** | Văn bản xuất hiện sớm hơn media? Khung video có kích thước ổn định để giảm nhảy bố cục không? |
| **Thu nhỏ hoặc phóng to trang** | Captions và điều khiển có bị cắt, che bởi lớp phủ hoặc quá nhỏ để sử dụng không? |

### Kiểm thử captions cụ thể

1. Mở trang trong trình duyệt, phát video và bật captions.
2. Quan sát captions có **đúng thời điểm**, không chạy quá nhanh hoặc trễ quá xa lời nói.
3. Kiểm tra đoạn lời có thuật ngữ chuyên môn, số liệu, tên nút và cảnh báo.
4. Tạm tắt tiếng: người dùng có hiểu phần âm thanh quan trọng không?
5. Mở Network trong DevTools: URL `.vtt` có tải thành công không, phản hồi có phù hợp về MIME/quyền truy cập không?
6. Nếu dùng trình phát tùy chỉnh, thử `Tab`, `Enter`, `Space`, phím mũi tên theo hành vi widget và trình đọc màn hình.

### Kiểm thử khi media bị lỗi

Trong môi trường thử nghiệm, chặn một URL media hoặc dùng đường dẫn không tồn tại. Đừng chỉ xem dòng chữ fallback nằm trong `video`: hãy kiểm tra rằng **nội dung quan trọng đã được đưa ra ngoài trình phát**. Nếu đoạn hướng dẫn chỉ xuất hiện bên trong vùng video khi tệp phát thành công, bản thiết kế vẫn chưa giải quyết vấn đề.

### Tham chiếu tiêu chí WCAG liên quan

Các nguyên tắc có thể đối chiếu với **WCAG 2.x**:

- **1.2.1 Audio-only and Video-only (Prerecorded)**: phương án thay thế cho media chỉ có âm thanh hoặc chỉ có hình đã ghi trước.
- **1.2.2 Captions (Prerecorded)**: captions cho nội dung âm thanh của media đồng bộ đã ghi trước, trừ ngoại lệ được tiêu chí nêu.
- **1.2.3 Audio Description or Media Alternative (Prerecorded)**: audio description hoặc phương án thay thế đa phương tiện theo yêu cầu của tiêu chí.
- **1.2.4 Captions (Live)**: captions cho nội dung âm thanh trực tiếp trong media đồng bộ.
- **1.2.5 Audio Description (Prerecorded)**: audio description cho nội dung video đã ghi trước ở cấp phù hợp.
- **1.4.2 Audio Control**: kiểm soát âm thanh tự phát kéo dài theo điều kiện của tiêu chí.

Mỗi tiêu chí có phạm vi, ngoại lệ và mức tuân thủ riêng; không nên rút ra kết luận rằng mọi loại media đều chỉ cần một tệp VTT là đáp ứng toàn bộ WCAG. Có thể tham khảo [W3C WAI — Audio and Video Media](https://www.w3.org/WAI/media/av/) và [WCAG 2.2 — Guideline 1.2 Time-based Media](https://www.w3.org/TR/WCAG22/#time-based-media) để kiểm tra yêu cầu cụ thể.

## 12. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ viết “xem video để biết cách làm” | Người không xem được media mất toàn bộ hướng dẫn. | Cung cấp danh sách bước, ví dụ, dữ liệu và cảnh báo ngay trong HTML. |
| Nhét toàn bộ nội dung vào chữ nằm trong `video` | Khi tệp lỗi mà trình duyệt vẫn hỗ trợ phần tử, chữ fallback có thể không xuất hiện. | Đặt nội dung thiết yếu ngoài trình phát. |
| Có transcript nhưng bỏ nội dung hình ảnh quan trọng | Người đọc biết lời thoại nhưng không biết nút nào được bấm hoặc trạng thái nào xuất hiện. | Bổ sung mô tả hình ảnh quan trọng và bước thao tác tương đương. |
| Dùng `kind="subtitles"` cho track chỉ chứa lời thoại, rồi cho rằng đã có captions đầy đủ | Có thể bỏ qua chuông báo lỗi, âm thanh trạng thái và thông tin phi lời. | Viết captions có lời nói **và âm thanh có nghĩa**, chọn `kind` phù hợp. |
| Track VTT sai cú pháp hoặc `src` sai đường dẫn | Trình phát không hiển thị captions như mong đợi. | Kiểm tra cấu trúc `WEBVTT`, thời gian cue, URL, MIME và CORS. |
| Xem `poster` như nội dung có `alt` tự động | Chữ quan trọng trong ảnh poster có thể không được truyền đạt. | Đưa thông tin chính vào HTML và văn bản thay thế phù hợp. |
| Video không có `controls`, chỉ tạo nút phát bằng JavaScript | Người dùng có thể không phát/dừng hoặc dùng bàn phím khi script lỗi. | Ưu tiên điều khiển gốc; nếu tự làm, thiết kế đủ tương tác và tên truy cập được. |
| `autoplay` có tiếng bất ngờ | Gây nhiễu âm thanh, khó sử dụng với công nghệ hỗ trợ và môi trường công cộng. | Không tự phát có tiếng; cho người dùng chủ động bắt đầu. |
| Chỉ dùng lời thông báo “sai rồi” hoặc tiếng chuông mà không có chữ | Người không nghe được không biết trạng thái hoặc nguyên nhân lỗi. | Hiển thị trạng thái bằng chữ, dùng `role` hoặc live region thích hợp khi thông báo động. |
| Nghĩ tệp media hỗ trợ nhiều `source` thì luôn xử lý tốt mọi 404 | Tính tương thích định dạng khác với lỗi mạng/tài nguyên. | Kiểm tra URL, codec, trạng thái HTTP và giữ phương án HTML độc lập. |

### Thông báo động cần nội dung nhìn thấy được

Nếu một video trình diễn thao tác phát ra tiếng chuông báo lỗi, đừng để ứng dụng thật chỉ phát âm báo khi xử lý thất bại. Ví dụ:

```html
<p id="ket-qua-luu" role="status">
  Chưa thực hiện thao tác lưu.
</p>
```

Khi ứng dụng cập nhật kết quả bằng JavaScript, nên cập nhật cả **văn bản trong vùng trạng thái**, không chỉ phát một âm thanh. Chọn `role="status"` cho thông báo không khẩn cấp, hoặc cơ chế thông báo phù hợp với mức độ nghiêm trọng; kiểm tra rằng công nghệ hỗ trợ thực sự nhận được cập nhật. Đây là phần tương tác động bổ sung, không thay thế nội dung HTML của bài học.

## 13. Bài tập thực hành

### Bài 1: Phân loại phương án thay thế

Với mỗi trường hợp dưới đây, hãy nêu những phương án tiếp cận cần xem xét:

1. Podcast tiếng Việt hướng dẫn ba bước gửi hồ sơ.
2. Video không tiếng chỉ dùng con trỏ để chỉ vào các nút trong giao diện.
3. Video có lời nói, tiếng chuông báo lỗi và một thông báo đỏ hiện trên màn hình.
4. Buổi hướng dẫn trực tiếp có tiếng thuyết trình và slide chứa nhiều số liệu.

### Bài 2: Sửa HTML chỉ dựa vào video

```html
<h2>Cách tạo liên kết</h2>
<p>Hãy xem video để thực hiện.</p>
<video controls src="/media/tao-lien-ket.mp4"></video>
```

Hãy bổ sung nội dung HTML để người dùng vẫn tạo được một liên kết đến `#ket-qua` khi video bị lỗi. Cần có những bước nào, và phần tử nào phù hợp để biểu diễn trình tự?

### Bài 3: Viết captions WebVTT

Video giả định dài 12 giây:

- 00:00–00:04: người hướng dẫn nói “Mở menu Tệp”.
- 00:04–00:08: người hướng dẫn nói “Chọn Lưu”.
- 00:08–00:12: có tiếng chuông báo thành công, không có lời nói.

Hãy viết tệp WebVTT có ba cue và thêm `track` captions tiếng Việt vào phần tử `video`.

### Bài 4: Captions đã đủ chưa?

Một video có captions ghi “Chọn nút này”, trong khi hình cho thấy người hướng dẫn nhấp vào **Xuất PDF** ở góc phải của thanh công cụ. Người dùng không nhìn thấy video không biết “nút này” là gì. Hãy đề xuất hai cách sửa khác nhau.

### Bài 5: Sự cố media

Trang có `<source src="/media/huong-dan.mp4">` nhưng máy chủ trả 404. Bên trong `<video>` có dòng chữ “Trình duyệt của bạn không hỗ trợ video”. Hãy giải thích vì sao đây chưa phải phương án dự phòng đáng tin cậy, rồi nêu cách đưa bản thay thế vào HTML.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) transcript đầy đủ lời nói/âm thanh quan trọng và danh sách ba bước; (2) mô tả văn bản hoặc audio tương đương cho chuyển động, tên nút và thứ tự thao tác; (3) captions gồm lời nói + chuông báo, đồng thời giải thích chữ/thông tin hình ảnh bằng lời mô tả hoặc bản thay thế HTML; (4) captions trực tiếp, cung cấp nội dung slide/số liệu và phương án xem lại hoặc đọc khi phù hợp.

**Bài 2:** Có thể thêm:

```html
<ol>
  <li>Đặt <code>id="ket-qua"</code> lên phần tử đích.</li>
  <li>Viết <code>&lt;a href="#ket-qua"&gt;Xem kết quả&lt;/a&gt;</code>.</li>
  <li>Nhấn liên kết và xác nhận trang chuyển tới phần đích.</li>
</ol>
```

Danh sách `ol` là cấu trúc phù hợp cho thao tác có thứ tự; video chỉ bổ sung minh họa.

**Bài 3:** Một cách viết:

```vtt
WEBVTT

00:00:00.000 --> 00:00:04.000
Mở menu Tệp.

00:00:04.000 --> 00:00:08.000
Chọn Lưu.

00:00:08.000 --> 00:00:12.000
[Tiếng chuông báo thành công]
```

Khai báo trong video:

```html
<track kind="captions"
       src="/media/tao-lien-ket.vi.vtt"
       srclang="vi"
       label="Tiếng Việt"
       default>
```

Đây là ví dụ cú pháp; đường dẫn VTT phải trỏ đến tệp thật khớp với video cần phát.

**Bài 4:** Cách thứ nhất: sửa lời gốc thành “Chọn **Xuất PDF** ở góc phải thanh công cụ”, rồi cập nhật captions. Cách thứ hai: cung cấp audio description hoặc hướng dẫn HTML rõ vị trí và tên nút; nếu dùng track descriptions cần kiểm tra khả năng hỗ trợ thực tế của trình phát.

**Bài 5:** Trình duyệt vẫn có thể hỗ trợ phần tử video, nên chữ nằm trong `video` không tự hiện khi tệp trả 404. Cần đặt danh sách thao tác và transcript/mô tả cần thiết **bên ngoài** `video`, đồng thời sửa URL/tệp trên máy chủ.

</details>

## Ghi nhớ

- **Không để thông tin thiết yếu chỉ xuất hiện trong âm thanh hoặc video.** Đặt bước thao tác, cảnh báo, số liệu và liên kết quan trọng ngay trong HTML khi có thể.
- **Audio-only** cần văn bản thay thế đầy đủ nội dung có nghĩa; **video có tiếng** thường cần captions, và thông tin chỉ nhìn thấy còn cần được mô tả bằng cách phù hợp.
- **Transcript** giúp đọc và tra cứu độc lập; **captions** đồng bộ với âm thanh; **audio description** truyền đạt thông tin hình ảnh quan trọng chưa được lời nói gốc diễn tả.
- Dùng `<audio controls>`, `<video controls>` và `<track kind="captions">` đúng cách; kiểm tra tệp WebVTT, URL, MIME và hành vi trong trình phát thực tế.
- Nội dung dự phòng **bên trong** thẻ media không đảm bảo giải quyết được lỗi tải file. Một tài liệu HTML có ngữ nghĩa cùng phương án thay thế đặt bên ngoài trình phát mới giữ cho bài học hữu ích khi tài nguyên thất bại.

Một trang đa phương tiện tốt không bắt mọi người phải tiếp nhận thông tin theo **cùng một giác quan hoặc cùng một tốc độ tải mạng**. Khi nội dung quan trọng có đường tiếp cận tương đương bằng HTML và media được bổ sung phụ đề/mô tả phù hợp, người học có thể hiểu và thực hành kiến thức ngay cả lúc không phát được âm thanh hoặc video.
