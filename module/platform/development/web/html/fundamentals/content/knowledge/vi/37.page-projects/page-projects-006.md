# Xây dựng trang media có phụ đề, bản chép lời và nguồn dự phòng

**Chương:** Mẫu trang và thực hành  
**Học phần:** WEB_HTML

Một trang học HTML có video hướng dẫn dài 36 giây. Trên máy của người biên soạn, video phát được, nhưng ở môi trường khác có thể xảy ra nhiều vấn đề:

- Người học không nghe được âm thanh, cần **phụ đề chứa lời nói và tín hiệu âm thanh quan trọng**.
- Người học muốn đọc nhanh hoặc tìm một thuật ngữ, cần **bản chép lời bằng văn bản thật**.
- Trình duyệt không giải mã được tệp WebM, cần **nguồn MP4 thay thế** nếu môi trường hỗ trợ.
- Mạng yếu làm video dừng tải; người học vẫn cần **nội dung học bằng HTML**.
- JavaScript dùng để hiển thị trạng thái phát gặp lỗi; trình phát native và bản chép lời không nên mất theo.
- Ảnh bìa bị chặn; tiêu đề và mô tả video vẫn phải có ý nghĩa.

Bài học này xây dựng một trang media hoàn chỉnh ở mức **mã nguồn văn bản**: HTML có cấu trúc ngữ nghĩa, CSS responsive, JavaScript chỉ tăng cường thông báo, phụ đề WebVTT, bản chép lời có mốc thời gian và nhiều nguồn video. Hai tệp video nhị phân phải được người học chuẩn bị theo kịch bản ghi hình; bài không giả định có sẵn media thật ở các URL ví dụ.

Mục tiêu lớn hơn việc “làm video chạy” là **giữ nội dung học được tiếp cận và sử dụng khi cách xem video yêu thích của người dùng không khả dụng**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Dựng trang media với `header`, `nav`, `main`, `section`, `figure`, `figcaption` và liên kết có ý nghĩa.
2. Dùng `<video controls>` và nhiều `<source>` đúng vai trò; hiểu giới hạn của **fallback giữa các định dạng**.
3. Phân biệt **captions**, **subtitles**, **transcript** và **audio description**.
4. Viết tệp WebVTT hợp lệ ở mức cơ bản và kết nối qua `<track>`.
5. Gắn nhãn ngôn ngữ bằng `lang`, `srclang`, `label` và chọn `default` có chủ ý.
6. Viết **bản chép lời đầy đủ** gồm lời nói, âm thanh đáng chú ý và thông tin hình ảnh cần để hiểu nội dung.
7. Thiết kế đường đọc HTML độc lập khi video, CSS, JS, poster hoặc tệp WebVTT thất bại.
8. Dùng `poster`, `preload`, `playsinline`, `width`, `height` và `controls` với kỳ vọng đúng.
9. Nhận diện lỗi do URL, HTTP, MIME, codec, CORS, trình duyệt hoặc mạng chậm.
10. Kiểm thử bằng chuột, bàn phím, màn hình hẹp, công nghệ hỗ trợ, Network và Console.
11. Đánh giá nguồn dự phòng cùng nội dung thay vì vô tình cung cấp các video khác nhau.
12. Hoàn thành một dự án có tiêu chí nghiệm thu, ma trận lỗi và bài tập tự đối chiếu.

**Phạm vi:** Bài thực hành về HTML media căn bản, không phải hướng dẫn xây dịch vụ streaming, chuyển mã video chuyên nghiệp hay hệ thống phụ đề trực tiếp. Những phần nâng cao sẽ được phân biệt rõ khi xuất hiện.

---

## 1. Thế nào là một trang media có thể sử dụng được?

Một trang media phục vụ học tập cần trả lời được các câu hỏi sau, kể cả khi video không phát:

- Video nói về chủ đề gì?
- Nội dung quan trọng nằm ở đâu?
- Người dùng có thể **bắt đầu, dừng, tìm vị trí, điều chỉnh âm lượng** bằng công cụ phát phù hợp không?
- Có cách tiếp cận lời nói khi không nghe được không?
- Có cách tiếp cận thông tin hình ảnh khi không nhìn được không?
- Có bản văn bản để đọc, tìm kiếm hoặc sao chép không?
- Nếu một định dạng video không hỗ trợ, có định dạng tương đương khác không?
- Nếu cả hai nguồn không tải, trang còn thông tin và đường hỗ trợ nào không?

### 1.1. Một số lớp dự phòng khác nhau

| Lớp | Thành phần | Giải quyết vấn đề |
| --- | --- | --- |
| Điều khiển native | `<video controls>` | Phát/dừng/tua/âm lượng tùy môi trường |
| Nguồn media | Nhiều `<source>` | Cho trình duyệt chọn định dạng mà nó có thể dùng |
| Phụ đề/captions | `<track>` + `.vtt` | Cung cấp lời thoại và âm thanh cần thiết ở dạng chữ đồng bộ |
| Bản chép lời | HTML ngay trên trang | Đọc nội dung mà không phải tải/phát video |
| Mô tả thông tin hình | Lời dẫn, transcript, audio description | Giữ kiến thức chỉ có trong hình ảnh |
| Nội dung nền tảng | Heading, đoạn văn, list, link | Giữ bài học hữu ích nếu cả player không hoạt động |
| Tài nguyên phụ | Poster, CSS, JS | Có thể lỗi mà không làm mất nội dung cốt lõi |

### 1.2. Nhiều định dạng không đồng nghĩa hỗ trợ mọi người dùng

Hai file:

```text
lesson.webm
lesson.mp4
```

có thể giúp tăng khả năng giải mã video. Nhưng người dùng không nghe được vẫn cần captions; người dùng không xem video được có thể cần transcript hoặc một hình thức khác.

**Codec fallback** và **accessibility alternatives** là hai chiều khác nhau. Một trang tốt cân nhắc cả hai.

### 1.3. Mục tiêu cần đo được

Thay vì:

> Video đẹp và có thể truy cập.

Hãy viết:

> Ở cấu hình thử nghiệm được chọn, người dùng có thể phát/dừng bằng bàn phím, chọn captions tiếng Việt, đọc bản chép lời khi chặn request video, và mở nội dung chính khi tắt JavaScript rồi tải lại.

Đây là những tiêu chí kiểm tra được.

---

## 2. Bốn khái niệm dễ nhầm: captions, subtitles, transcript, audio description

### 2.1. Captions – phụ đề tiếp cận cho nội dung âm thanh

**Captions** mô tả lời nói và những âm thanh có ý nghĩa trong video. Ví dụ:

```text
[Tiếng chuông nhẹ]
Người dẫn: Hãy mở phần bài tập bên dưới.
```

Nếu chỉ ghi:

```text
Hãy mở phần bài tập bên dưới.
```

thì người xem không nghe được sẽ bỏ lỡ thông tin rằng một tiếng chuông đã báo hiệu chuyển phần, nếu tiếng chuông có ý nghĩa trong bài.

Captions có thể cần:

- Lời nói được đồng bộ theo thời gian.
- Nhận diện người nói nếu có nhiều người và dễ nhầm.
- Các âm thanh quan trọng như tiếng chuông báo, tiếng vỗ tay, tiếng cảnh báo.
- Thuật ngữ và ký hiệu chính xác.

### 2.2. Subtitles – phụ đề ngôn ngữ

**Subtitles** thường thể hiện lời thoại bằng một ngôn ngữ khác hoặc giúp hiểu lời thoại. Ví dụ video nói tiếng Việt nhưng có bản dịch tiếng Anh.

Trong HTML:

```html
<track
  kind="subtitles"
  srclang="en"
  label="English"
  src="./tracks/lesson-en.vtt"
>
```

Đối với người khiếm thính, **captions** chứa cả thông tin âm thanh phi lời nói thường là lựa chọn phù hợp hơn bản dịch chỉ có lời thoại.

Trong tiếng Việt đời thường, “phụ đề” có thể chỉ cả captions và subtitles. Khi thiết kế, cần nói rõ **loại nội dung** đang cung cấp.

### 2.3. Transcript – bản chép lời

**Transcript** là nội dung văn bản có thể đọc độc lập, không phải track chữ luôn xuất hiện bên trên video.

Nó có thể bao gồm:

- Lời thoại đầy đủ.
- Mốc thời gian.
- Người nói.
- Âm thanh quan trọng.
- Mô tả hình ảnh cần thiết để hiểu bài học.
- Tên tài nguyên hoặc đường dẫn nhắc đến trong video.

Một transcript tốt giúp:

- Người dùng đọc thay vì xem video.
- Tìm nhanh một thuật ngữ.
- Sao chép ví dụ.
- Đọc lại khi kết nối yếu.
- Dùng công cụ đọc văn bản hoặc công nghệ hỗ trợ.

**Một file `.vtt` không tự thay thế transcript HTML dễ tìm.** Có thể tận dụng nội dung VTT để tạo transcript, nhưng cần kiểm tra độ đầy đủ và trình bày.

### 2.4. Audio description – mô tả âm thanh cho hình ảnh

Giả sử video chỉ hiển thị một hình chữ nhật đỏ báo lỗi nhưng người dẫn không nói gì. Captions ghi lời nói cũng **không truyền đạt tín hiệu hình ảnh đó cho người không nhìn được**.

Cần cân nhắc:

- Người dẫn **nói ra thông tin hình ảnh quan trọng** trong bản thu gốc.
- Cung cấp video có audio description bổ sung khi cần.
- Đưa mô tả hình ảnh vào transcript.
- Cung cấp nội dung HTML riêng với thông tin tương đương.

Đừng giả định rằng thêm:

```html
<track kind="descriptions" ...>
```

sẽ được mọi trình duyệt **đọc thành tiếng**. Hỗ trợ text descriptions và cách phát lại phụ thuộc nền tảng; nếu cần audio description thật, hãy cung cấp và kiểm thử một đường nghe phù hợp.

### 2.5. Khi nào mỗi loại là bắt buộc?

Yêu cầu khả năng tiếp cận phụ thuộc loại media, nội dung và chuẩn áp dụng cho sản phẩm. Chẳng hạn các tiêu chí WCAG có quy định khác nhau với nội dung video ghi sẵn, audio-only, live media và audio description.

Trong bài thực hành, ta chọn cách vững chắc:

- Video có **captions tiếng Việt** được đồng bộ.
- Có **subtitles tiếng Anh** như lựa chọn dịch.
- Có **transcript HTML luôn hiện**.
- Mọi thông tin hình ảnh có ý nghĩa đều được **nói trong lời dẫn hoặc giải thích trong transcript**.

Đây là thiết kế dạy học; không tự nhận rằng bốn mục này đủ để chứng nhận mọi cấp tuân thủ WCAG của mọi video.

---

## 3. Thành phần HTML chính của dự án

### 3.1. Phần tử `<video>`

Mẫu cơ bản:

```html
<video controls width="960" height="540">
  <source src="./media/lesson.webm" type="video/webm">
  <source src="./media/lesson.mp4" type="video/mp4">

  Trình duyệt của bạn không hỗ trợ phần tử video.
</video>
```

Ý nghĩa:

- `<video>` là trình phát media trong HTML.
- `controls` đề nghị trình duyệt cung cấp các điều khiển native.
- `width` và `height` giúp dự trù vùng hiển thị và tỷ lệ khung hình.
- `<source>` liệt kê các **ứng viên nguồn** theo thứ tự.
- `type` là gợi ý về MIME của file, giúp trình duyệt loại nhanh định dạng không hỗ trợ.

### 3.2. Nguồn dự phòng được chọn thế nào?

Một sơ đồ khái quát:

```text
<video>
  |
  +--> lesson.webm (type video/webm)
  |        |
  |        +-- trình duyệt không dùng được? Xét nguồn tiếp
  |
  +--> lesson.mp4 (type video/mp4)
           |
           +-- trình duyệt có thể dùng? Chọn để phát
```

Đây không phải lời hứa rằng **mọi lỗi mạng hoặc phát giữa chừng** sẽ khiến trình duyệt tự chuyển liền mạch sang file tiếp theo. Việc chọn source phụ thuộc thuật toán media, mức hỗ trợ codec, trạng thái tải và loại lỗi.

### 3.3. `type` không bảo đảm codec

`video/mp4` mô tả container thường gặp, nhưng file MP4 có thể chứa những codec khác nhau. Tương tự, WebM có các cấu hình codec.

Một browser có thể:

- Nhận biết container nhưng không giải mã được codec cụ thể.
- Giải mã hình nhưng gặp vấn đề với luồng âm thanh.
- Đọc metadata nhưng không phát bình thường.

Muốn tăng tính tương thích, hãy **kiểm tra chính file đã mã hóa** trên các môi trường mục tiêu, không chỉ nhìn phần đuôi `.mp4`/`.webm`.

### 3.4. `<track>` cho captions và subtitles

Ví dụ:

```html
<track
  kind="captions"
  src="./tracks/lesson-vi.vtt"
  srclang="vi"
  label="Tiếng Việt (CC)"
  default
>

<track
  kind="subtitles"
  src="./tracks/lesson-en.vtt"
  srclang="en"
  label="English"
>
```

- `kind="captions"`: track chữ dành cho lời nói và âm thanh có ý nghĩa.
- `kind="subtitles"`: phụ đề ngôn ngữ.
- `src`: URL tới tệp WebVTT.
- `srclang`: mã ngôn ngữ của track.
- `label`: tên hiển thị trong bộ chọn track khi trình duyệt hỗ trợ.
- `default`: gợi ý chọn một track ban đầu trong nhóm phù hợp.

Không đặt `default` tùy tiện lên **cả hai** track captions/subtitles; chỉ chọn một mặc định có chủ ý trong nhóm này.

### 3.5. Cú pháp không cần thẻ đóng `</track>`

`<track>` và `<source>` là **void elements** trong HTML. Mẫu:

```html
<track src="./tracks/lesson-vi.vtt" kind="captions" srclang="vi">
```

không cần thẻ đóng. Các công cụ template có thể xuất HTML theo cách khác, nhưng người học cần hiểu đây không phải phần tử chứa nội dung text giữa cặp thẻ.

### 3.6. Poster không phải bản thay thế văn bản

```html
<video poster="./media/poster.svg" controls>
```

Poster là hình trước khi phát, giúp nhận diện bài học. Nó **không phải `alt` của video** và không bảo đảm người dùng hiểu nội dung nếu file poster hoặc video không tải.

Luôn có heading, đoạn mô tả và transcript bên ngoài player.

---

## 4. Các thuộc tính quan trọng khi xây trình phát

| Thuộc tính | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `controls` | Hiển thị điều khiển của browser | Nên có với nội dung học để không phụ thuộc JS tự tạo player |
| `preload="none"` | Gợi ý chưa tải trước media | Browser có quyền quyết định theo ngữ cảnh |
| `preload="metadata"` | Gợi ý tải thông tin như thời lượng | Không bảo đảm chỉ tải đúng một lượng byte cố định |
| `preload="auto"` | Gợi ý browser có thể tải nhiều hơn | Không đồng nghĩa chắc chắn tải toàn bộ |
| `poster` | Ảnh bìa trước khi phát | Không thay nội dung thay thế/trancript |
| `width`/`height` | Kích thước nội tại trình bày | Kết hợp CSS responsive để không tràn |
| `playsinline` | Đề nghị phát nội tuyến khi môi trường hỗ trợ | Hữu ích trên thiết bị di động |
| `loop` | Lặp lại sau khi kết thúc | Không mặc định phù hợp với bài giảng |
| `muted` | Bắt đầu ở trạng thái tắt tiếng | Không dùng để che các yêu cầu âm thanh/captions |
| `autoplay` | Đề nghị tự phát khi có thể | Hạn chế bởi browser; có thể gây khó chịu |
| `crossorigin` | Điều chỉnh chế độ CORS cho media/track | Cần hiểu nguồn tài nguyên và header server |

### 4.1. Chọn `preload="metadata"` cho bản demo

```html
<video controls preload="metadata">
```

Đây là lựa chọn cân bằng thường dùng cho trang có video mà người dùng chưa yêu cầu phát. Media có thể dài hoặc nặng; không nên bắt mọi người tải toàn bộ ngay khi chỉ muốn đọc transcript.

**`preload` là gợi ý**, không phải cam kết chính xác về lượng dữ liệu tải.

### 4.2. Tránh autoplay cho bài học mặc định

Một trang tự phát tiếng khi vừa mở có thể gây giật mình, khó kiểm soát hoặc ảnh hưởng người dùng công nghệ hỗ trợ.

Một số browser chỉ cho autoplay trong những điều kiện như media tắt tiếng. Điều đó không làm autoplay trở thành lựa chọn UX tốt cho bài học.

Mặc định:

```html
<video controls preload="metadata">
```

và để người học tự chọn khi nào phát.

### 4.3. `playsinline` không phải điều kiện chạy video

```html
<video controls playsinline>
```

Đây là gợi ý về cách hiển thị phát trên một số môi trường di động. Nếu không hỗ trợ, browser có thể dùng trình phát khác hoặc toàn màn hình; điều này không tự có nghĩa video hỏng.

### 4.4. CSS responsive

```css
video {
  display: block;
  width: 100%;
  max-width: 100%;
  height: auto;
}
```

Giữ trình phát không tràn khung. Với ảnh/video có kích thước nội tại, có thể dùng `aspect-ratio` phù hợp. Nhưng CSS chỉ điều chỉnh trình bày, không sửa file video bị lỗi hay WebVTT không khớp.

---

## 5. WebVTT: phụ đề đồng bộ theo thời gian

WebVTT (*Web Video Text Tracks*) là định dạng text thường dùng với phần tử `<track>`.

### 5.1. Cấu trúc tối thiểu

```vtt
WEBVTT

00:00:00.000 --> 00:00:03.000
Xin chào, đây là bài học HTML.

00:00:03.000 --> 00:00:06.000
Chúng ta sẽ tìm hiểu nguồn media dự phòng.
```

Các điểm quan trọng:

1. Tệp bắt đầu bằng chữ ký `WEBVTT`.
2. Có dòng trống trước các cue đầu tiên.
3. Mỗi cue có mốc bắt đầu và kết thúc theo cú pháp phù hợp.
4. Dùng dấu `-->` giữa hai thời điểm.
5. Nội dung cue nằm dưới dòng thời gian.
6. Có dòng trống phân cách các cue.
7. Tệp dùng UTF-8 để giữ nguyên tiếng Việt có dấu.

### 5.2. Thời gian phải khớp video thật

Nếu câu “Xin chào” xuất hiện từ giây 0 đến giây 3 thì cue cần đặt quanh đoạn đó. Không chỉ tạo cue đủ đẹp để qua kiểm tra cú pháp.

Kiểm thử bằng **phát video và quan sát khớp lời**. Một file VTT hợp lệ nhưng lời xuất hiện sai 10 giây vẫn là phụ đề kém chất lượng.

### 5.3. Cách ghi người nói và âm thanh

Ví dụ:

```vtt
WEBVTT

00:00:00.000 --> 00:00:04.000
Người dẫn: Chào mừng bạn đến bài học.

00:00:04.000 --> 00:00:06.000
[Tiếng chuông thông báo]
```

Không bắt buộc cue nào cũng có tên người nói. Hãy thêm khi **cần phân biệt** nhiều giọng, lời thoại ngoài khung hình hoặc một tình huống dễ nhầm.

Âm thanh không mang ý nghĩa có thể không cần mô tả; âm thanh **ảnh hưởng nội dung** nên được ghi.

### 5.4. Điều cần tránh

- Tạo VTT từ lời thoại không đúng video.
- Để một cue dài suốt cả video, che nội dung quan trọng.
- Để hai cue chồng lấn ngẫu nhiên khi không có chủ ý.
- Ghi tiếng Việt không dấu dù ngôn ngữ học là tiếng Việt.
- Thiếu nhãn người nói khi nhiều người nói xen kẽ.
- Chỉ viết “Âm thanh” thay vì mô tả âm thanh quan trọng cụ thể.
- Dùng từ dịch sai khiến công thức/thuật ngữ HTML mất nghĩa.

### 5.5. Server phải trả tài nguyên đúng

Đối với `.vtt`, máy chủ nên phục vụ với MIME type phù hợp:

```http
Content-Type: text/vtt
```

Nếu file trả `404`, HTML lỗi thay vì VTT, hoặc cấu hình cross-origin không được phép, track có thể không tải.

Cần kiểm tra trong Network và Console, không giả định `src` có đuôi `.vtt` là đủ.

---

## 6. Bản chép lời: một phần nội dung HTML thật

Bản chép lời không nên chỉ được nhúng trong JavaScript rồi **chờ ứng dụng tạo ra**.

### 6.1. Ví dụ HTML có transcript

```html
<section id="ban-chep-loi" aria-labelledby="tieu-de-chep-loi">
  <h2 id="tieu-de-chep-loi">Bản chép lời video</h2>

  <p>
    [00:00–00:06] Người dẫn: Xin chào.
    Đây là bài học về media HTML.
  </p>

  <p>
    [00:06–00:12] Người dẫn: Trình phát sử dụng
    điều khiển của trình duyệt.
  </p>
</section>
```

Khi CSS bị chặn hoặc JavaScript không chạy, nội dung vẫn là đoạn văn trong DOM.

### 6.2. Transcript phải có đủ ý nghĩa

Một bản yếu:

```text
00:00 Xin chào.
00:10 Và sau đây...
00:20 Hết.
```

nếu video có hướng dẫn quan trọng ở giữa thì không phải transcript hữu ích.

Một bản tốt:

- Giữ các bước hướng dẫn.
- Ghi thuật ngữ đúng.
- Có mô tả thông tin xuất hiện chỉ trên màn hình.
- Có âm thanh có ý nghĩa.
- Phân đoạn, người nói và mốc thời gian hợp lý.

### 6.3. Bản chép lời không cần giống VTT từng ký tự

VTT chia câu thành cue ngắn để đọc khi phát. Transcript có thể gộp thành đoạn để dễ đọc.

**Tuy nhiên, nội dung quan trọng phải giống nhau.** Không được để VTT nói “nhấn nút Lưu” còn transcript nói “nhấn nút Xóa”.

### 6.4. Thêm liên kết đi thẳng tới transcript

```html
<a href="#ban-chep-loi">Đọc bản chép lời</a>
```

Với `<section id="ban-chep-loi">` có trong HTML, đây là fragment navigation native, không cần JavaScript.

### 6.5. Không bắt người dùng phải đăng nhập chỉ để đọc transcript của video công khai

Nếu bài học media được phép đọc công khai, nên tránh khóa phiên bản text phía sau một công cụ viewer không cần thiết. Tất nhiên, chính sách truy cập phải nhất quán với quyền nội dung của sản phẩm; điều này là **nguyên tắc thiết kế**, không phải yêu cầu bỏ kiểm soát truy cập.

---

## 7. Thiết kế nguồn dự phòng ở nhiều mức

### 7.1. Cấp 1: hai encoding của cùng nội dung

```html
<video controls>
  <source src="./media/lesson.webm" type="video/webm">
  <source src="./media/lesson.mp4" type="video/mp4">
</video>
```

Hai file phải là **cùng bài học**, cùng lời dẫn và các mốc thời gian mà captions được biên tập theo.

Nếu WebM dài 36 giây nhưng MP4 bị cắt còn 28 giây, một file VTT dùng chung có thể sai phần cuối.

### 7.2. Cấp 2: captions và subtitles

```html
<track
  kind="captions"
  src="./tracks/lesson-vi.vtt"
  srclang="vi"
  label="Tiếng Việt (CC)"
  default
>
```

Đây là nguồn tiếp cận **khi media phát nhưng người dùng cần chữ đồng bộ**. Nó không sửa một video bị lỗi codec hoặc mạng.

### 7.3. Cấp 3: bản chép lời HTML

```html
<section id="ban-chep-loi">
  <h2>Bản chép lời</h2>
  <p>...</p>
</section>
```

Nếu cả video và VTT lỗi, trang vẫn có văn bản cần thiết.

### 7.4. Cấp 4: tài nguyên bổ sung có thể tải

Có thể cung cấp:

```html
<a href="./media/lesson.mp4">Mở tệp video MP4 trực tiếp</a>
```

Link có thể hữu ích khi trình phát nhúng gặp trục trặc nhưng browser khác hoặc ứng dụng ngoài vẫn phát được. Tuy nhiên, **nếu chính URL MP4 cũng không tải được**, link đó không cứu được lỗi mạng.

Vì thế không xem link tải file là **thay thế cho transcript độc lập**.

### 7.5. Văn bản giữa `<video>` không cứu được mọi lỗi nguồn

Ví dụ:

```html
<video controls>
  <source src="./media/missing.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ video HTML.
</video>
```

Văn bản giữa cặp thẻ `<video>` chủ yếu là **fallback khi phần tử media không được hỗ trợ**. Nếu browser **hỗ trợ `<video>` nhưng `missing.mp4` bị 404**, trình duyệt không nhất thiết hiển thị đoạn chữ đó.

**Giải pháp chính:** ghi thông báo/đường đến transcript **ngoài** phần tử video, luôn hiện được.

### 7.6. Không mặc định source dự phòng là video chất lượng thấp

Một source WebM và một source MP4 chủ yếu để **tương thích định dạng/codec**. Trình duyệt không tự xem hai `<source>` là một hệ thống adaptive bitrate có thể đổi bitrate theo mạng bất kỳ lúc nào.

Nếu mục tiêu là streaming thích ứng, cần hạ tầng và định dạng khác, kiểm thử riêng. Không dùng hai thẻ `<source>` rồi tuyên bố đã có adaptive streaming.

---

## 8. Dự án mẫu: trang media học HTML

Chúng ta sẽ xây dựng một trang **giải thích cách làm chính bài media có thể tiếp cận**. Video mẫu dài khoảng **36 giây**, có sáu đoạn lời dẫn. Người học sẽ ghi một video phù hợp hoặc dùng clip do mình có quyền sử dụng, rồi tạo hai bản mã hóa có cùng nội dung.

### 8.1. Cấu trúc thư mục

```text
media-accessible-project/
├── index.html
├── styles.css
├── media-status.js
├── tracks/
│   ├── lesson-vi.vtt
│   └── lesson-en.vtt
└── media/
    ├── lesson.webm
    ├── lesson.mp4
    └── poster.svg
```

**Trong bài này cung cấp toàn bộ nội dung văn bản cho sáu tệp:** `index.html`, `styles.css`, `media-status.js`, hai `.vtt` và `poster.svg`. **Hai tệp `.webm`/`.mp4` là media nhị phân cần tự chuẩn bị** theo kịch bản ở mục 9. Nếu chưa có chúng, trang vẫn trình bày được transcript nhưng không thể phát video — đó là giới hạn được nêu rõ.

### 8.2. Dữ liệu nội dung cố định cho hai nguồn

| Đoạn | Thời gian | Ý chính của lời dẫn |
| --- | --- | --- |
| 1 | 00:00–00:06 | Giới thiệu trang media có thể tiếp cận |
| 2 | 00:06–00:12 | Trình phát dùng `<video>` và controls native |
| 3 | 00:12–00:18 | WebM và MP4 cho cùng nội dung |
| 4 | 00:18–00:24 | Captions ghi lời nói và âm thanh quan trọng, có chuông |
| 5 | 00:24–00:30 | Transcript ở dưới video |
| 6 | 00:30–00:36 | Khi media lỗi, vẫn đọc được nội dung |

Các mốc này là **kịch bản tạo video**, không phải mốc đã đo từ một file video có sẵn. Khi ghi âm và chỉnh video thật, phải chỉnh lại VTT cho khớp lời và thời lượng cuối cùng nếu có sai số.

---

## 9. Kịch bản video 36 giây: lời nói, âm thanh và hình ảnh

Một nguồn media dự phòng chỉ có ý nghĩa khi các bản mã hóa giữ cùng nội dung.

### 9.1. Bảng ghi hình

| Mốc | Lời nói cần thu | Hình ảnh/hành động trên màn hình |
| --- | --- | --- |
| 00:00–00:06 | “Xin chào. Đây là bài học về một trang video có thể tiếp cận.” | Tiêu đề “Media HTML có thể tiếp cận”. |
| 00:06–00:12 | “Trình phát dùng thẻ video và các điều khiển của trình duyệt.” | Minh họa nút phát và thanh thời gian. |
| 00:12–00:18 | “Hai tệp WebM và MP4 là các lựa chọn mã hóa cho cùng nội dung.” | Hai nhãn “WebM” và “MP4” bên cạnh một video. |
| 00:18–00:24 | “[Tiếng chuông nhẹ] Phụ đề ghi cả lời nói và âm thanh quan trọng.” | Biểu tượng captions và ghi chú âm thanh. |
| 00:24–00:30 | “Bản chép lời nằm ngay dưới video và đọc được dưới dạng HTML.” | Trỏ tới phần transcript trên trang. |
| 00:30–00:36 | “Nếu video không phát, bạn vẫn đọc được hướng dẫn thực hành.” | Trang chỉ có văn bản hướng dẫn và liên kết. |

Trong bản thu thật, bạn có thể nói thêm chi tiết về hình ảnh nếu cần để người nghe hiểu mà không nhìn màn hình. Bài demo đã đưa những nhãn và cấu trúc hình chính vào lời dẫn; nếu bổ sung sơ đồ mới, hãy bổ sung cả lời dẫn hoặc mô tả âm thanh thích hợp.

### 9.2. Dựng hai định dạng

Sau khi ghi được video gốc:

1. Xuất một file `lesson.webm` với cấu hình codec có thể sử dụng ở môi trường mục tiêu.
2. Xuất một file `lesson.mp4` với cấu hình codec có thể sử dụng ở môi trường mục tiêu.
3. Đảm bảo cùng hình, lời, tiếng chuông và thời lượng tương ứng.
4. Kiểm tra độc lập từng file trong trình phát thông thường.
5. So sánh thời điểm tiếng chuông và lời thoại để bảo đảm VTT dùng chung.
6. Ghi nhận file nào được browser chọn trong từng môi trường.

Không dùng video có nội dung khác chỉ để “đủ hai source”. Không giả định đuôi file tự khẳng định codec.

### 9.3. Khi video dài hơn hoặc ngắn hơn 36 giây

Nếu bản ghi 39 giây, không nên giữ cue kết thúc ở giây 36 mà bỏ ba giây có lời. Hãy căn lại **tất cả cue cần thiết**, đồng bộ hai bản mã hóa và cập nhật transcript nếu nội dung thay đổi.

---

## 10. `index.html`: toàn bộ cấu trúc trang

Tạo tệp `index.html` với nội dung sau:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta
    name="viewport"
    content="width=device-width, initial-scale=1"
  >
  <title>Video HTML có phụ đề và bản chép lời</title>
  <meta
    name="description"
    content="Thực hành video HTML với captions, subtitles, transcript và các nguồn dự phòng."
  >

  <link rel="stylesheet" href="./styles.css">
  <script src="./media-status.js" defer></script>
</head>

<body>
  <a class="skip-link" href="#noi-dung">
    Bỏ qua điều hướng
  </a>

  <header class="site-header">
    <p>Học phần WEB_HTML</p>

    <nav aria-label="Điều hướng bài học">
      <ul>
        <li><a href="#trinh-phat">Xem video</a></li>
        <li><a href="#ban-chep-loi">Đọc bản chép lời</a></li>
        <li><a href="#thuc-hanh">Làm bài thực hành</a></li>
      </ul>
    </nav>
  </header>

  <main id="noi-dung">
    <h1>Video HTML có thể tiếp cận</h1>

    <p>
      Video ngắn giới thiệu cách dùng nguồn media dự phòng,
      phụ đề và bản chép lời.
      Nội dung học quan trọng còn xuất hiện bằng văn bản.
    </p>

    <section id="trinh-phat" aria-labelledby="tieu-de-video">
      <h2 id="tieu-de-video">Video: Trang media chịu lỗi</h2>

      <p id="mo-ta-video">
        Thời lượng dự kiến 36 giây. Chọn biểu tượng phụ đề
        của trình phát nếu muốn bật captions tiếng Việt
        hoặc subtitles tiếng Anh. Giao diện chọn track
        phụ thuộc trình duyệt.
      </p>

      <figure>
        <video
          id="video-bai-hoc"
          aria-labelledby="tieu-de-video"
          aria-describedby="mo-ta-video"
          controls
          playsinline
          preload="metadata"
          poster="./media/poster.svg"
          width="960"
          height="540"
        >
          <source
            src="./media/lesson.webm"
            type="video/webm"
          >
          <source
            src="./media/lesson.mp4"
            type="video/mp4"
          >

          <track
            kind="captions"
            src="./tracks/lesson-vi.vtt"
            srclang="vi"
            label="Tiếng Việt (CC)"
            default
          >
          <track
            kind="subtitles"
            src="./tracks/lesson-en.vtt"
            srclang="en"
            label="English"
          >

          Trình duyệt của bạn không hỗ trợ phần tử video.
        </video>

        <figcaption>
          Trình phát HTML native với hai nguồn media
          và hai lựa chọn phụ đề.
        </figcaption>
      </figure>

      <p id="trang-thai-media" role="status">
        Nếu video không phát hoặc phụ đề không hiện,
        hãy đọc bản chép lời ngay bên dưới.
      </p>

      <p>
        <a href="#ban-chep-loi">
          Đến bản chép lời và mô tả hình ảnh
        </a>
      </p>

      <p>
        Nếu trình phát gặp vấn đề, bạn có thể thử
        <a href="./media/lesson.mp4">mở tệp MP4 trực tiếp</a>.
        Liên kết này cũng cần chính tệp MP4 tải thành công;
        bản chép lời là phương án độc lập hơn.
      </p>
    </section>

    <section
      id="ban-chep-loi"
      aria-labelledby="tieu-de-chep-loi"
    >
      <h2 id="tieu-de-chep-loi">
        Bản chép lời và mô tả hình ảnh
      </h2>

      <p>
        Dưới đây là nội dung theo kịch bản 36 giây.
        Các mốc thời gian phải được cập nhật nếu
        video gốc được thu/chỉnh lại.
      </p>

      <ol class="transcript">
        <li>
          <p>
            <strong>00:00–00:06 — Người dẫn:</strong>
            Xin chào. Đây là bài học về một trang video
            có thể tiếp cận.
          </p>
          <p>
            <strong>Hình:</strong>
            Tiêu đề “Media HTML có thể tiếp cận”.
          </p>
        </li>

        <li>
          <p>
            <strong>00:06–00:12 — Người dẫn:</strong>
            Trình phát dùng thẻ video và các điều khiển
            của trình duyệt.
          </p>
          <p>
            <strong>Hình:</strong>
            Nút phát và thanh thời gian trong trình phát.
          </p>
        </li>

        <li>
          <p>
            <strong>00:12–00:18 — Người dẫn:</strong>
            Hai tệp WebM và MP4 là các lựa chọn mã hóa
            cho cùng nội dung.
          </p>
          <p>
            <strong>Hình:</strong>
            Hai nhãn “WebM” và “MP4” đặt cạnh một video.
          </p>
        </li>

        <li>
          <p>
            <strong>00:18–00:24:</strong>
            [Tiếng chuông nhẹ]
          </p>
          <p>
            <strong>Người dẫn:</strong>
            Phụ đề ghi cả lời nói và âm thanh quan trọng.
          </p>
          <p>
            <strong>Hình:</strong>
            Biểu tượng captions xuất hiện.
          </p>
        </li>

        <li>
          <p>
            <strong>00:24–00:30 — Người dẫn:</strong>
            Bản chép lời nằm ngay dưới video
            và đọc được dưới dạng HTML.
          </p>
          <p>
            <strong>Hình:</strong>
            Phần bản chép lời được đánh dấu trên trang.
          </p>
        </li>

        <li>
          <p>
            <strong>00:30–00:36 — Người dẫn:</strong>
            Nếu video không phát, bạn vẫn đọc được
            hướng dẫn thực hành.
          </p>
          <p>
            <strong>Hình:</strong>
            Trang vẫn còn tiêu đề, các đoạn văn và liên kết.
          </p>
        </li>
      </ol>
    </section>

    <section id="thuc-hanh" aria-labelledby="tieu-de-thuc-hanh">
      <h2 id="tieu-de-thuc-hanh">Tự kiểm tra</h2>

      <p>
        Không bắt buộc phải phát video mới làm được
        những bước thực hành dưới đây.
      </p>

      <ol>
        <li>
          Tìm phần tử video và hai nguồn WebM, MP4.
        </li>
        <li>
          Đọc nội dung track captions tiếng Việt
          và kiểm tra cue có mốc thời gian.
        </li>
        <li>
          Thử chặn một source trong Network.
        </li>
        <li>
          Thử chặn cả hai source rồi đọc bản chép lời.
        </li>
        <li>
          Tắt JavaScript, tải lại trang và
          kiểm tra điều khiển media native.
        </li>
      </ol>

      <details>
        <summary>Vì sao cần bản chép lời riêng?</summary>
        <p>
          Captions chỉ hữu ích cùng một video có thể phát
          và hiển thị track đúng. Bản chép lời HTML vẫn
          đọc được ngay cả khi video không tải hoặc
          người dùng không muốn xem theo thời gian thực.
        </p>
      </details>
    </section>
  </main>

  <footer>
    <p>
      Trang thực hành không thu thập dữ liệu người dùng.
      Tất cả nội dung cốt lõi đều có trong HTML.
    </p>
  </footer>
</body>
</html>
```

### 10.1. Vì sao dùng các phần tử ngữ nghĩa?

- `header` chứa phần giới thiệu và điều hướng.
- `nav` có tên phân biệt nhóm link trong trang.
- `main` chứa nội dung chính.
- `section` chia các vùng video, transcript, thực hành.
- `h1`, `h2` tạo cấu trúc heading.
- `figure`/`figcaption` cung cấp ngữ cảnh cho trình phát.
- `<a href="#ban-chep-loi">` tạo đường tới văn bản không cần JS.
- `ol` đưa transcript và bước kiểm tra theo thứ tự rõ ràng.
- `details`/`summary` mở phần giải thích native.

### 10.2. Vì sao transcript không đặt bên trong `<video>`?

Nếu video được hỗ trợ nhưng các request media đều lỗi, fallback text **bên trong `<video>` không được đảm bảo hiện**.

Transcript nằm trong `<section>` riêng, nên parser tạo và hiển thị nó độc lập với trạng thái video.

### 10.3. Vì sao không cần JavaScript để tạo transcript?

Nội dung bài học là dữ liệu **quan trọng và ổn định**. Nếu JS hoặc file JSON tạo transcript tải lỗi, người học sẽ mất bản dự phòng chính.

Giữ nó trong HTML là giải pháp phù hợp cho bài thực hành này.

### 10.4. `role="status"` có tác dụng gì?

Đoạn trạng thái:

```html
<p id="trang-thai-media" role="status">
  ...
</p>
```

được JavaScript tăng cường cập nhật khi có sự kiện media. Trạng thái luôn có một **thông điệp hữu ích ngay từ HTML**, không để người dùng chờ JS mới biết phải làm gì khi player lỗi.

---

## 11. `styles.css`: giao diện responsive nhưng không phụ thuộc CSS để hiểu bài

Tạo `styles.css`:

```css
:root {
  color-scheme: light;
}

body {
  max-width: 60rem;
  margin: 0 auto;
  padding: 1rem;
  font: 1rem/1.65 system-ui, sans-serif;
  color: #18212c;
  background: #fff;
}

.site-header,
footer {
  border-block: 1px solid #97a3b0;
  padding-block: 1rem;
}

nav ul {
  display: flex;
  flex-wrap: wrap;
  gap: 0.8rem;
  padding-inline-start: 1.5rem;
}

section {
  margin-block: 2.5rem;
}

figure {
  margin: 1rem 0;
}

video {
  display: block;
  width: 100%;
  max-width: 100%;
  height: auto;
  background: #101c27;
}

figcaption {
  margin-block-start: 0.6rem;
}

.transcript {
  padding-inline-start: 1.5rem;
}

.transcript li {
  padding-block: 0.6rem;
  border-block-end: 1px solid #c5cbd1;
}

.transcript li p {
  margin-block: 0.3rem;
}

:where(a, button, summary, video):focus-visible {
  outline: 3px solid #174b88;
  outline-offset: 4px;
}

.skip-link {
  display: inline-block;
  margin-block: 0.5rem 1rem;
}

@media (max-width: 38rem) {
  body {
    padding: 0.75rem;
  }

  nav ul {
    display: block;
  }

  .transcript {
    padding-inline-start: 1.2rem;
  }
}
```

### 11.1. CSS không chứa thông tin bắt buộc

Không có đoạn nội dung quan trọng nào chỉ được tạo bằng:

```css
content: "...";
```

Nếu chặn `styles.css`, tiêu đề, transcript, link và danh sách vẫn tồn tại ở thứ tự hợp lý.

### 11.2. Giữ focus nhìn thấy được

Người dùng điều hướng bằng bàn phím cần biết phần tử đang nhận focus. CSS có style `:focus-visible`; khi CSS không tải, trình duyệt có thể dùng focus indicator mặc định.

Không xóa mọi `outline` chỉ để giao diện giống bản thiết kế.

### 11.3. Không kiểm soát được mọi kiểu của native controls

Các nút phát/tua/âm lượng bên trong player do browser/OS cung cấp. Chúng có thể khác nhau về kích thước và cách hiển thị trên desktop/mobile.

Đừng giả định CSS của trang có thể sửa mọi chi tiết bộ điều khiển native. Hãy thử thao tác thật.

---

## 12. `media-status.js`: chỉ tăng cường thông báo

Tạo `media-status.js`:

```js
const video = document.querySelector("#video-bai-hoc");
const statusText = document.querySelector("#trang-thai-media");

if (video && statusText) {
  video.addEventListener("loadedmetadata", () => {
    statusText.textContent =
      "Trình phát đã nhận metadata. Bạn có thể nhấn Phát.";
  });

  video.addEventListener("playing", () => {
    statusText.textContent =
      "Video đang phát. Bạn có thể chọn phụ đề hoặc đọc bản chép lời.";
  });

  video.addEventListener("waiting", () => {
    statusText.textContent =
      "Video đang chờ thêm dữ liệu. Bản chép lời vẫn ở bên dưới.";
  });

  video.addEventListener("stalled", () => {
    statusText.textContent =
      "Việc tải video có thể đang bị gián đoạn. Hãy thử lại hoặc đọc bản chép lời.";
  });

  video.addEventListener("error", () => {
    statusText.textContent =
      "Không thể tải hoặc phát video. Bạn vẫn có thể đọc bản chép lời.";
  });
}
```

### 12.1. Vì sao dùng `defer`?

HTML đã có:

```html
<script src="./media-status.js" defer></script>
```

Với script classic ngoài, `defer` giúp thực thi sau khi HTML được parse, nên `querySelector()` có thể tìm các phần tử đã khai báo trong body nếu file chạy thành công.

### 12.2. Nếu JavaScript lỗi thì sao?

- Native controls thuộc `<video>` vẫn có thể hoạt động.
- Các `<source>` và `<track>` được khai báo trong HTML vẫn tồn tại.
- Transcript không bị xóa.
- Fragment links và `<details>` không cần JS.
- Đoạn trạng thái ban đầu đã ghi đường tới transcript.

Đó là mục tiêu **progressive enhancement**: script tăng cường, không độc quyền nội dung.

### 12.3. Sự kiện `error` không phát hiện mọi tình huống

Một số lỗi theo từng `<source>` hoặc trạng thái tải không tạo ra đúng một sự kiện `error` như người mới học dự đoán trên phần tử `<video>`. Có thể browser thử một nguồn khác hoặc giữ trạng thái chưa tải xong.

Vì vậy, thông báo **độc lập với JS** luôn hiện dưới player. Không lấy việc listener `error` chưa chạy làm bằng chứng video đã phát được.

### 12.4. Không tự gọi `video.play()` khi tải trang

Bài thực hành không tự phát video. Người học quyết định khi nào bắt đầu; điều này cũng tránh phụ thuộc chính sách autoplay của trình duyệt.

### 12.5. Vì sao không cập nhật trạng thái theo `timeupdate`?

`timeupdate` có thể phát liên tục trong lúc phát. Nếu cập nhật live region quá thường xuyên, người dùng công nghệ hỗ trợ có thể bị làm phiền.

Chỉ thông báo ở các mốc có ý nghĩa như bắt đầu, chờ dữ liệu hoặc lỗi.

---

## 13. `tracks/lesson-vi.vtt`: captions tiếng Việt

Tạo thư mục `tracks`, lưu file `lesson-vi.vtt` bằng UTF-8:

```vtt
WEBVTT

00:00:00.000 --> 00:00:06.000
Người dẫn: Xin chào. Đây là bài học
về một trang video có thể tiếp cận.

00:00:06.000 --> 00:00:12.000
Người dẫn: Trình phát dùng thẻ video
và các điều khiển của trình duyệt.

00:00:12.000 --> 00:00:18.000
Người dẫn: Hai tệp WebM và MP4 là
các lựa chọn mã hóa cho cùng nội dung.

00:00:18.000 --> 00:00:24.000
[Tiếng chuông nhẹ]
Người dẫn: Phụ đề ghi cả lời nói
và âm thanh quan trọng.

00:00:24.000 --> 00:00:30.000
Người dẫn: Bản chép lời nằm ngay dưới
video và đọc được dưới dạng HTML.

00:00:30.000 --> 00:00:36.000
Người dẫn: Nếu video không phát, bạn
vẫn đọc được hướng dẫn thực hành.
```

### 13.1. Kiểm tra trước khi dùng file

- Dòng đầu chính xác là `WEBVTT`.
- Có dòng trống sau chữ ký.
- Mọi cue có mốc bắt đầu nhỏ hơn mốc kết thúc.
- Không mất dấu tiếng Việt.
- Thời gian khớp file video thực.
- Tiếng chuông được ghi vì nó báo hiệu một bước của video.
- Không có đoạn lời nói nào bị bỏ sót.

### 13.2. Đồng bộ với video thật, không chỉ với bảng kịch bản

Video có thể cần thêm một giây để mở đầu hoặc chuyển cảnh. Hãy xem video **thật** và chỉnh cue theo đúng âm thanh. Kịch bản 36 giây là điểm xuất phát, không phải bằng chứng đã đồng bộ.

### 13.3. Khả năng hiển thị phụ thuộc browser

Thuộc tính `default` yêu cầu chọn track mặc định theo quy tắc tương ứng, nhưng tùy browser/OS, cách bật captions, giao diện chọn track và chính sách người dùng có thể khác nhau.

Hãy thử chọn captions bằng controls trên môi trường mục tiêu và kiểm tra chữ thực sự xuất hiện, không chỉ kiểm tra DOM có `<track>`.

---

## 14. `tracks/lesson-en.vtt`: bản dịch tiếng Anh

Tạo `lesson-en.vtt`:

```vtt
WEBVTT

00:00:00.000 --> 00:00:06.000
Narrator: Hello. This lesson shows
how to build an accessible video page.

00:00:06.000 --> 00:00:12.000
Narrator: The player uses the video
element and the browser's controls.

00:00:12.000 --> 00:00:18.000
Narrator: WebM and MP4 are alternative
encodings of the same content.

00:00:18.000 --> 00:00:24.000
[Soft bell]
Narrator: Captions include speech
and important sounds.

00:00:24.000 --> 00:00:30.000
Narrator: The transcript is right below
the video and can be read as HTML.

00:00:30.000 --> 00:00:36.000
Narrator: If the video cannot play,
you can still read the practice guide.
```

Bản này dịch **ý nghĩa** của lời dẫn tiếng Việt. `kind="subtitles"` và `srclang="en"` mô tả ngôn ngữ track. Mặc dù đây là subtitles, ví dụ vẫn chuyển tiếng chuông có ý nghĩa để người đọc không mất dấu hiệu chuyển phần.

### 14.1. Không chỉ đổi `srclang`

Nếu bạn có text tiếng Việt nhưng viết:

```html
<track srclang="en" label="English">
```

thì giao diện báo tiếng Anh trong khi nội dung lại là tiếng Việt. Phải tạo **file dịch thật**.

### 14.2. Không thêm default cho cả hai

Trong ví dụ, captions tiếng Việt có `default`. English subtitles chỉ là lựa chọn khác.

### 14.3. Dịch thuật ngữ kỹ thuật

Giữ đúng ý các từ:

- WebM, MP4: tên định dạng/container.
- Captions: lời nói và âm thanh quan trọng.
- Transcript: bản chép lời có thể đọc độc lập.
- HTML: nền tảng nội dung tài liệu.

Nếu bản tiếng Anh diễn giải khác nghiệp vụ, người học dùng subtitles sẽ nhận thông tin sai.

---

## 15. `media/poster.svg`: ảnh bìa tự tạo bằng văn bản nguồn

Để dự án có poster mà không cần tải ảnh từ Internet, tạo `media/poster.svg`:

```xml
<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 960 540"
  width="960"
  height="540"
  role="img"
  aria-labelledby="poster-title"
>
  <title id="poster-title">
    Video bài học HTML có thể tiếp cận
  </title>

  <rect
    width="960"
    height="540"
    fill="#173d62"
  />

  <rect
    x="80"
    y="85"
    width="800"
    height="370"
    fill="#f3f6fa"
    rx="20"
  />

  <g
    font-family="sans-serif"
    text-anchor="middle"
    fill="#173d62"
  >
    <text x="480" y="200" font-size="40">
      Media HTML
    </text>

    <text x="480" y="265" font-size="25">
      Captions · Transcript · Fallback
    </text>
  </g>

  <circle cx="480" cy="355" r="44" fill="#173d62"/>
  <path d="M468 331 L468 379 L509 355 Z" fill="#fff"/>
</svg>
```

Ảnh bìa thể hiện tiêu đề video, nhưng không chứa thông tin học thuật duy nhất. Nếu poster lỗi, `<h2>` và `<p>` bên ngoài vẫn giải thích bài học.

**Lưu ý:** SVG được dùng như file poster cho media. Khả năng xử lý/đọc tên SVG phụ thuộc ngữ cảnh nhúng; đừng coi `<title>` trong poster là thay thế cho accessible name và transcript của toàn bộ video.

---

## 16. Lắp ráp, chạy và kiểm tra trạng thái ban đầu

### 16.1. Chuẩn bị các file

Làm theo thứ tự:

1. Tạo thư mục dự án.
2. Tạo `index.html`, `styles.css`, `media-status.js`.
3. Tạo `tracks/lesson-vi.vtt` và `tracks/lesson-en.vtt`.
4. Tạo `media/poster.svg`.
5. Thu và xuất `media/lesson.webm` và `media/lesson.mp4` theo kịch bản.
6. Đảm bảo đường dẫn trong HTML khớp chính xác tên file.
7. Mở trang qua một HTTP server cục bộ phù hợp.

### 16.2. Vì sao nên dùng HTTP server local?

Mở trực tiếp `file://` có thể giúp xem HTML tĩnh, nhưng việc tải media, cross-origin restrictions, MIME type, phụ đề, request blocking và cache có thể **khác trang HTTP thực tế**.

Để đánh giá lỗi tải và tài nguyên, nên dùng HTTP local, kiểm tra địa chỉ và response trong Network.

Không yêu cầu phải chọn một framework; một static file server phù hợp là đủ.

### 16.3. Nếu chưa có tệp video?

Bạn vẫn có thể kiểm tra:

- Cấu trúc HTML.
- Heading, nav, transcript.
- Tệp VTT ở mức văn bản.
- CSS responsive.
- Poster.
- Đường fallback khi media lỗi.

Nhưng **chưa thể kết luận** video phát đúng, captions đồng bộ hoặc WebM/MP4 fallback hoạt động. Những bài kiểm thử này phải chờ có **file media thật**.

### 16.4. Điều kiện thành công khi có media thật

- Trình phát nhận một trong hai source.
- Video phát đủ bài.
- Captions tiếng Việt xuất hiện khi được chọn.
- English subtitles hiển thị đúng khi được chọn.
- Transcript khớp nội dung quan trọng và thứ tự.
- Các điều khiển native hoạt động.
- Khi tắt JavaScript và reload, trang vẫn có media + transcript.
- Khi chặn cả hai source, transcript vẫn có.

---

## 17. Kiểm thử nguồn media dự phòng

### 17.1. Thử từng source độc lập

Trong DevTools Network, quan sát URL media được yêu cầu. Có thể kiểm thử bằng cách **tạm bỏ một thẻ `<source>` trong bản thử** hoặc dùng Request Blocking với URL chính xác, rồi reload.

Thử:

1. Chỉ WebM: browser có phát được trên môi trường đó không?
2. Chỉ MP4: browser có phát được không?
3. Có cả hai: browser chọn URL nào?
4. Chặn WebM trước khi phát: browser có dùng MP4 theo hành vi hỗ trợ không?
5. Chặn MP4 ở môi trường chỉ hỗ trợ MP4: player báo lỗi thế nào?
6. Chặn cả hai: nội dung HTML nào còn đọc được?

### 17.2. `currentSrc` giúp xem nguồn đã chọn

Trong Console:

```js
const video = document.querySelector("#video-bai-hoc");

console.log(video.currentSrc);
console.log(video.networkState);
console.log(video.readyState);
console.log(video.error);
```

Các giá trị giúp chẩn đoán, nhưng phải đọc theo trạng thái tải thực tế:

- `currentSrc` có thể còn rỗng trước khi nguồn được chọn.
- `readyState` diễn tả mức dữ liệu media sẵn sàng, không phải số phần trăm tải.
- `networkState` mô tả trạng thái nạp ở mức media element.
- `error` có thể `null` khi chưa có MediaError cụ thể được thiết lập.

### 17.3. `canPlayType()` không phải phép thử phát thật

```js
const probe = document.createElement("video");

console.log(probe.canPlayType("video/webm"));
console.log(probe.canPlayType("video/mp4"));
```

Kết quả có thể là chuỗi rỗng, `"maybe"` hoặc `"probably"` tùy định dạng/codec được cung cấp. Nó là **gợi ý khả năng**, không bảo đảm chính file codec/audio thực tế phát đúng.

Muốn kiểm chứng phải **phát các file thật**, nghe âm thanh, quan sát hình và tua.

### 17.4. `type` và HTTP `Content-Type`

HTML:

```html
<source src="./media/lesson.mp4" type="video/mp4">
```

Server nên phục vụ tài nguyên với MIME phù hợp, ví dụ:

```http
Content-Type: video/mp4
```

Không nên tin rằng server luôn đoán đúng MIME chỉ từ đuôi file. Trong Network hãy xem cả Response Headers và nội dung thực.

### 17.5. Hỗ trợ yêu cầu khoảng byte (range)

Một số trình phát cần hoặc hưởng lợi từ hỗ trợ HTTP Range requests để tua và tải từng phần. Có thể thấy request/response liên quan `Range` và `206 Partial Content`.

Không phải mọi tải video đều luôn dùng cùng mẫu request. Với server thật, cần thử **seek** tại nhiều thời điểm, không chỉ xem video bắt đầu được.

### 17.6. Không tự chuyển codec khi video đang phát giữa chừng

Nếu WebM đã được chọn và phát 10 giây rồi lỗi do mạng, đừng mặc định browser tự nối tiếp ở giây 10 bằng MP4. Cần kiểm thử hành vi thực và có thông báo/đường đọc khi lỗi.

---

## 18. Kiểm thử captions và subtitles

### 18.1. Đừng chỉ kiểm tra file VTT trả 200

Cần kiểm tra:

1. `.vtt` được phục vụ đúng `text/vtt`.
2. Trình duyệt thực sự nhận và parse cue.
3. Captions có thể bật trong trình phát.
4. Cue xuất hiện đúng thời điểm lời nói.
5. Cue tiếng Việt có dấu đúng.
6. Lời nói của nhiều người được phân biệt khi cần.
7. Âm thanh có ý nghĩa được mô tả.
8. Captions không che nội dung quan trọng liên tục.
9. Có thể đổi sang English subtitles nếu hỗ trợ.
10. Khi file VTT bị chặn, transcript vẫn có.

### 18.2. Kiểm tra `textTracks` trong DevTools

```js
const video = document.querySelector("#video-bai-hoc");

for (const track of video.textTracks) {
  console.log({
    kind: track.kind,
    language: track.language,
    label: track.label,
    mode: track.mode
  });
}
```

Một track có thể ở trạng thái `disabled`, `hidden` hoặc `showing`. Điều này phản ánh mode theo nền tảng tại thời điểm kiểm tra.

Chú ý: không phải mọi trình duyệt đều tải nội dung cue của tất cả các track ngay khi mở trang; một số chỉ tải khi track được kích hoạt.

### 18.3. Kiểm tra trạng thái tải của `<track>`

```js
const elements = document.querySelectorAll(
  "#video-bai-hoc track"
);

for (const element of elements) {
  console.log(
    element.src,
    element.readyState,
    element.track?.mode
  );
}
```

`readyState` ở mức `HTMLTrackElement` và `mode` ở mức `TextTrack` có vai trò khác nhau. Đừng coi có thẻ trong DOM là file VTT chắc chắn đã tải.

### 18.4. Ngôn ngữ và âm thanh

Nếu video nói tiếng Việt nhưng captions gắn `srclang="en"` hoặc dịch sang tiếng Anh nhưng vẫn ghi `srclang="vi"`, giao diện hiển thị nhãn không đúng, ảnh hưởng chọn track.

Hãy kiểm tra từ **nội dung thực** chứ không chỉ thuộc tính.

### 18.5. File captions bị lỗi vẫn có thể không làm video hỏng

Nếu WebM/MP4 phát được nhưng `.vtt` trả 404, video có thể vẫn phát **không có captions**. Đây là lỗi nghiêm trọng với người phụ thuộc captions, dù người nghe bình thường thấy video vẫn “chạy”.

Tiêu chí nghiệm thu phải bao gồm **khả năng tiếp cận**, không chỉ tình trạng media.

---

## 19. Kiểm thử bản chép lời khi media không thể phát

### 19.1. Chặn media trong Network

Chặn hai file:

```text
/media/lesson.webm
/media/lesson.mp4
```

rồi reload.

Kỳ vọng:

- Player có thể không phát.
- Bản chép lời vẫn được parser tạo.
- Heading và các bước thực hành vẫn có.
- Liên kết tới `#ban-chep-loi` vẫn hoạt động.
- Người dùng đọc được mục tiêu của bài mà không cần video.

### 19.2. Thử tắt JavaScript rồi reload

Tắt JavaScript trong DevTools **trước khi tải lại** trang.

- Transcript vẫn có.
- Link fragment vẫn hoạt động.
- `<details>` vẫn có thể mở/đóng trong môi trường hỗ trợ.
- Trình phát native có thể hoạt động nếu browser hỗ trợ và nguồn hợp lệ.
- Đoạn trạng thái ban đầu vẫn có.

Không chỉ tắt JS sau khi trang đã chạy; các thay đổi DOM đã xảy ra có thể vẫn còn.

### 19.3. Thử chặn CSS

Chặn `styles.css` rồi reload:

- `<h1>`, `<h2>` có ý nghĩa dù không có kiểu chữ riêng.
- Danh sách transcript vẫn theo thứ tự.
- Link vẫn nhận focus và đi tới đoạn đích.
- Không có lời thoại quan trọng nào nằm trong CSS pseudo-content.

### 19.4. Thử chặn poster

Chặn `poster.svg`. Trình phát có thể mất ảnh bìa, nhưng h2 và mô tả vẫn chỉ rõ nội dung.

Đừng dùng poster làm nơi duy nhất hiển thị tiêu đề bài, thời hạn hoặc cảnh báo quan trọng.

### 19.5. Khi mất cả HTTP document?

Nếu người học offline rồi mở URL chưa có cache hoặc offline fallback, trình duyệt có thể **không lấy được HTML**. Một transcript trong HTML chưa tải không thể hiển thị.

Đây là giới hạn cần báo đúng. Muốn hỗ trợ offline navigation phải xây chiến lược cache/service worker/download riêng và thử nghiệm phù hợp.

---

## 20. Kiểm thử bàn phím và công nghệ hỗ trợ

### 20.1. Bàn phím

Một vòng thử:

1. Nhấn `Tab` để đến link “Bỏ qua điều hướng”.
2. Nhấn `Enter`, xác minh đi tới nội dung chính.
3. Tab qua các link điều hướng trong trang.
4. Tiếp cận trình phát media bằng bàn phím.
5. Thử phát, dừng, điều chỉnh và tua bằng **các phím mà browser/player hỗ trợ**.
6. Tìm khả năng bật/tắt captions và chọn ngôn ngữ.
7. Tab tới link “Đến bản chép lời”.
8. Nhấn `Enter`, xác minh đi tới transcript.
9. Đọc các đoạn theo thứ tự.
10. Dùng `Enter`/`Space` mở `<details>` khi phù hợp.

Không tự khẳng định mọi browser có cùng tổ hợp phím điều khiển media. Cần ghi kết quả trên **môi trường thực được thử**.

### 20.2. Accessibility tree và nhãn

Kiểm tra:

- Có một `<h1>` phù hợp.
- Có tên và mô tả rõ cho nội dung media.
- Link có nhãn mô tả tác vụ.
- Nội dung transcript được công bố như văn bản thật.
- Mốc thời gian và chú thích người nói đọc được.
- Status không liên tục làm phiền trình đọc màn hình.
- Focus không bị ẩn bởi lớp phủ CSS.

### 20.3. Trình đọc màn hình

Khi có thiết bị/công nghệ phù hợp:

- Người dùng có tìm được vùng video theo heading không?
- Họ có điều khiển phát/dừng được không?
- Họ có mở captions hoặc chọn transcript theo nhu cầu không?
- Họ có nghe/đọc được mô tả hình ảnh quan trọng không?
- Nếu video lỗi, họ có tìm đường tới phần văn bản không?

Đừng kết luận đạt accessibility chỉ vì HTML có `aria-label` hoặc `role="status"`.

### 20.4. Kiểm tra zoom và màn hình hẹp

Thử:

- Viewport điện thoại hẹp.
- Zoom 200% hoặc text scaling.
- Orientation portrait/landscape.
- Transcript dài.
- URL dài trong phần hướng dẫn.
- Player có bị tràn hoặc che phần khác không?

Một video phát được nhưng transcript chỉ đọc được bằng cách cuộn ngang liên tục vẫn cần cải tiến UX.

---

## 21. Mở rộng cho trang audio-only

Nếu nội dung chỉ là bài nói hoặc podcast, dùng `<audio>`:

```html
<section aria-labelledby="audio-title">
  <h2 id="audio-title">
    Bài nói: Lợi ích của HTML ngữ nghĩa
  </h2>

  <audio controls preload="metadata">
    <source
      src="./media/audio-lesson.ogg"
      type="audio/ogg"
    >
    <source
      src="./media/audio-lesson.mp3"
      type="audio/mpeg"
    >

    Trình duyệt không hỗ trợ phần tử audio.
  </audio>

  <p>
    Không nghe được bài nói?
    <a href="#audio-transcript">
      Đọc bản chép lời
    </a>.
  </p>

  <section
    id="audio-transcript"
    aria-labelledby="audio-transcript-title"
  >
    <h3 id="audio-transcript-title">
      Bản chép lời bài nói
    </h3>

    <p>
      [00:00] Người dẫn: HTML ngữ nghĩa giúp
      cấu trúc tài liệu dễ hiểu hơn.
    </p>
  </section>
</section>
```

Các file audio ở đây là **đường dẫn minh họa**; muốn phát cần chuẩn bị file nhị phân thật.

### 21.1. Audio-only có transcript vẫn rất hữu ích

Người không nghe được nội dung âm thanh cần có một bản văn bản đủ đầy. Một link tới file MP3 khác **không phải phương án tiếp cận tương đương**.

### 21.2. Video không có lời nói vẫn có thể cần mô tả

Một clip minh họa thao tác với màn hình mà không có thoại có thể cần bản mô tả từng bước hoặc audio description. Caption chỉ có dòng `[Nhạc nền]` không truyền đạt các thao tác quan trọng trong hình.

### 21.3. Đừng nhầm `<audio>`/`<video>` với iframe nhúng dịch vụ ngoài

Nếu nhúng player của nền tảng khác bằng `<iframe>`, cần thêm tên iframe, xem chính sách của dịch vụ, khả năng captions, tracking, tải chậm và fallback link/transcript.

Không giả định iframe tự đáp ứng các yêu cầu của một `<video>` native có track được quản lý bởi trang.

---

## 22. Sự cố thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Player có mặt nhưng không phát | URL lỗi, codec không hỗ trợ, server/MIME, mạng | Network, Console, `currentSrc`, thử file trực tiếp |
| WebM không chạy, MP4 chạy | Khác khả năng hỗ trợ container/codec | Kiểm tra encoding và thứ tự source |
| MP4 không chạy dù đuôi đúng | Codec/audio profile không phù hợp hoặc file hỏng | Thử file thật trên thiết bị đích |
| Captions không xuất hiện | Track chưa bật, VTT lỗi, URL lỗi, MIME/CORS | Controls, Network, textTracks |
| Tiếng Việt bị lỗi dấu | File VTT không phải UTF-8/encoding sai | Kiểm tra file và response |
| Captions hiện sai thời điểm | VTT không khớp bản media thật | Phát video đối chiếu timestamp |
| Bản English vẫn là tiếng Việt | Chỉ sửa `srclang`/`label` | Dịch nội dung thật |
| Video phát nhưng không nghe | Người dùng muted, file thiếu audio, codec, output | Kiểm tra track âm thanh và điều khiển |
| Video dừng khi tua | Range request/server/file | Network 206, thử seek |
| Video tắt ở 10s, không tự đổi MP4 | Browser không chuyển tự động sau lỗi phát giữa chừng | Đừng hứa auto recovery; giữ transcript |
| Poster không hiện | URL SVG lỗi, bị chặn, media state | Network, URL poster |
| Status JS không cập nhật | Script lỗi hoặc sự kiện chưa phát | Console, Network, không ảnh hưởng transcript |
| Chặn video, fallback bên trong `<video>` không hiện | Browser vẫn hỗ trợ phần tử video | Đặt text/links **ngoài** video |
| Transcript chỉ được tạo bằng JS nên mất | JS bị tắt hoặc lỗi | Đưa transcript vào HTML |
| Có VTT nhưng nội dung hình không được mô tả | Captions chỉ có lời nói | Mở rộng lời dẫn/audio description/transcript |
| `preload="auto"` mà video chưa tải xong | Preload là hint | Không dùng làm bảo đảm |
| Trang trống khi offline reload | HTML chưa có cache/offline support | Phân biệt offline navigation và lỗi subresource |
| Điều khiển custom không dùng được bằng bàn phím | Thiếu semantics/focus/keyboard | Ưu tiên native controls hoặc thiết kế UI đầy đủ |
| Một bản video dài hơn bản kia | Hai encoding được xuất từ hai edit khác nhau | Đồng bộ nội dung và timestamp |
| Ảnh/video làm nhảy bố cục | Không dự trù kích thước | Width/height, aspect ratio phù hợp |

### 22.1. Lỗi tải khác lỗi thực thi

Video có thể không phát vì network/codec dù JS không có lỗi. Ngược lại `media-status.js` có thể ném exception nhưng native player vẫn phát bình thường.

Hãy xem **Network và Console** riêng để tìm nguyên nhân, không “sửa lỗi video” bằng cách đổi `defer` thành `async` một cách tùy ý.

### 22.2. CORS và file cross-origin

Nếu video, poster hoặc VTT đến từ một origin khác, cần kiểm tra cấu hình CORS cho yêu cầu tương ứng, đặc biệt khi **text tracks** được tải cross-origin.

Một nguồn dùng được trong trang phát trực tiếp không bảo đảm file VTT cross-origin được phép tải. Cần xem response headers và thiết lập `crossorigin` đúng nếu kiến trúc sử dụng.

Trong dự án mẫu, toàn bộ tệp nằm **cùng origin HTTP local**, giúp người mới học tập trung vào HTML.

### 22.3. Quyền sử dụng nội dung media

Nếu dùng video/âm thanh của người khác, phải có quyền sử dụng/chỉnh sửa/phân phối phù hợp. Captions/transcript có thể cũng cần xem xét quyền nội dung.

Trong bài thực hành, cách đơn giản nhất là **tự ghi clip theo kịch bản đã cho**.

---

## 23. Ma trận kiểm thử dự án

| Mã | Tình huống | Cách tạo | Kết quả chấp nhận |
| --- | --- | --- | --- |
| MEDIA-01 | HTML/heading | Mở trang | Có một h1, các vùng nội dung rõ |
| MEDIA-02 | Điều hướng nội bộ | Tab/Enter link | Đến đúng vùng transcript/thực hành |
| MEDIA-03 | Phát video | Dùng nguồn hợp lệ | Phát được hình và âm thanh |
| MEDIA-04 | Dừng và tua | Controls native | Có thể dừng/tua trên môi trường mục tiêu |
| MEDIA-05 | WebM đơn lẻ | Chỉ để WebM | Ghi kết quả hỗ trợ codec thật |
| MEDIA-06 | MP4 đơn lẻ | Chỉ để MP4 | Ghi kết quả hỗ trợ codec thật |
| MEDIA-07 | Fallback WebM→MP4 | Chặn WebM phù hợp | Trình duyệt được hỗ trợ có thể chọn MP4 |
| MEDIA-08 | Cả hai nguồn lỗi | Chặn cả hai | Transcript vẫn đầy đủ |
| MEDIA-09 | Captions vi | Chọn track vi | Chữ tiếng Việt khớp lời |
| MEDIA-10 | English subtitles | Chọn track en | Bản dịch đúng nội dung |
| MEDIA-11 | VTT lỗi | Chặn `.vtt` vi | Đường transcript còn |
| MEDIA-12 | VTT không hợp lệ | Sửa cue trong bản test | Lỗi được nhận ra qua QA/DevTools |
| MEDIA-13 | Âm thanh có ý nghĩa | Nghe chuông ở 18–24s | Captions và transcript có ghi |
| MEDIA-14 | Transcript không JS | Disable JS, reload | Đọc được mọi đoạn |
| MEDIA-15 | Native controls không JS | Disable JS, có media thật | Trình phát còn đường điều khiển phù hợp |
| MEDIA-16 | CSS bị chặn | Block styles.css | Cấu trúc và link còn dùng |
| MEDIA-17 | JS bị chặn | Block media-status.js | Không mất media/transcript |
| MEDIA-18 | Poster bị chặn | Block poster.svg | Tiêu đề và mô tả còn |
| MEDIA-19 | Mạng chậm | Network throttling | Transcript có trước khi video hoàn tất |
| MEDIA-20 | Mạng gián đoạn giữa phát | Throttle/offline sau khi tải | Không đánh đồng ngắt phát với tự fallback codec |
| MEDIA-21 | Offline reload | Offline trước khi điều hướng | Ghi đúng giới hạn không có offline cache |
| MEDIA-22 | Audio description | Nghe không nhìn màn hình | Nội dung hình chính vẫn có đường mô tả |
| MEDIA-23 | Bàn phím | Tab/Enter/Space + controls | Hoàn thành phát/dừng/tìm transcript |
| MEDIA-24 | Screen reader | Browser + AT cụ thể | Tìm được player và transcript |
| MEDIA-25 | Zoom lớn | Zoom 200% | Không mất điều khiển/nội dung |
| MEDIA-26 | Mobile | Viewport hẹp | Player không tràn, transcript dễ đọc |
| MEDIA-27 | MIME media | Xem response headers | Media/VTT được phục vụ đúng loại |
| MEDIA-28 | Range seek | Tua nhiều điểm | Ghi rõ hành vi trên server thực |
| MEDIA-29 | Hai file đồng nội dung | So bản WebM/MP4 | Lời và thời điểm tương đương |
| MEDIA-30 | Ngôn ngữ | Kiểm tra lang/srclang | Nhãn track phản ánh ngôn ngữ thật |

### 23.1. PASS, PARTIAL và FAIL

- **PASS:** Tác vụ đạt đầy đủ trên môi trường được thử.
- **PARTIAL:** Một tính năng nâng cao không hoạt động nhưng fallback phù hợp giúp hoàn thành tác vụ, cần ghi chi tiết.
- **FAIL:** Người dùng mất nội dung chính hoặc không có đường tiếp cận tương đương khi môi trường thuộc phạm vi cần hỗ trợ.

Có thể ghi **playback FAIL nhưng đọc bài PASS** nếu mục tiêu tối thiểu là tiếp cận kiến thức. Tuy nhiên, không vì thế mà bỏ qua yêu cầu captions nếu sản phẩm cam kết video tiếp cận được cho người cần captions.

### 23.2. Bug report mẫu

```text
Tiêu đề: Captions tiếng Việt không tải trên thiết bị thử

Môi trường: Browser/OS/phiên bản được thử
URL: URL thử nghiệm, không dùng token riêng của người khác
Tệp: tracks/lesson-vi.vtt

Bước tái tạo:
1. Mở trang.
2. Phát video.
3. Chọn "Tiếng Việt (CC)".
4. Quan sát phụ đề và Network.

Thực tế:
- Video phát nhưng captions không hiện.
- Network trả status ... (ghi số thực).

Mong đợi:
- Captions xuất hiện và đồng bộ với lời nói.
- Transcript vẫn truy cập được khi captions lỗi.

Bằng chứng:
- Network request/response headers.
- Console log nếu có.
- Thời điểm playback và ảnh chụp trong môi trường QA.
```

Không tự điền status 404 hoặc CORS nếu chưa quan sát thực tế.

---

## 24. Bài tập thực hành

Hãy làm bài trước khi xem đáp án. Các file video trong bài là dữ kiện giả định hoặc do bạn tạo; **không có media nhị phân đính kèm bài Markdown**.

### Bài 1 — Nhận diện các lớp

Một video có hai nguồn MP4/WebM, nhưng không có captions hoặc transcript. Hãy nêu hai rủi ro còn lại và bổ sung các lớp phù hợp.

### Bài 2 — Viết hai source

Viết đoạn `<video>` dùng `./media/lesson.webm` và `./media/lesson.mp4`, có controls, preload metadata và kích thước 960 × 540.

### Bài 3 — WebVTT cơ bản

Viết WebVTT cho lời dẫn “Xin chào!” ở 0–3 giây và “Bắt đầu học HTML.” ở 3–6 giây.

### Bài 4 — Captions khác subtitles

Video nói tiếng Việt, có tiếng chuông báo chuyển chủ đề. Người học có một track tiếng Việt và một track tiếng Anh. Hãy chọn `kind` và nêu nội dung cần đưa vào từng track.

### Bài 5 — `default` và ngôn ngữ

Chỉ ra vấn đề khi cả `captions` vi và `subtitles` en đều có `default`, hoặc tệp tiếng Việt nhưng gắn `srclang="en"`.

### Bài 6 — Nội dung media lỗi

Một lập trình viên chỉ ghi:

```html
<video controls>
  <source src="missing.mp4" type="video/mp4">
  Không phát được video.
</video>
```

Vì sao không nên coi câu chữ bên trong là fallback đầy đủ? Hãy đề xuất cấu trúc ngoài player.

### Bài 7 — Transcript đầy đủ

Video chiếu sơ đồ `document → html → head/body` nhưng người dẫn chỉ nói “Đây là sơ đồ”. Hãy viết bổ sung vào transcript để người không nhìn hình vẫn hiểu quan hệ.

### Bài 8 — Poster và alt

Video có poster `./media/poster.svg`. Có thể viết `alt` trên `<video>` rồi coi như đã có mô tả bài giảng không? Hãy đề xuất cách cung cấp ngữ cảnh đúng.

### Bài 9 — Preload và autoplay

Với video bài học dài, vì sao không nên mặc định `autoplay`? `preload="metadata"` có cam kết browser chỉ tải phần metadata không?

### Bài 10 — Nguồn không khớp thời gian

WebM dài 36 giây, MP4 dài 29 giây, VTT có cue đến 36 giây. Hãy giải thích rủi ro và cách khắc phục.

### Bài 11 — Lỗi `.vtt`

Video phát nhưng captions không hiện. Liệt kê tối thiểu sáu bước kiểm tra để phân biệt file không tải, MIME sai, track chưa bật và cue không khớp.

### Bài 12 — Bản chép lời không JavaScript

Một trang tải transcript bằng `fetch()` rồi chèn DOM. Nếu JS lỗi, transcript mất. Hãy thiết kế lại HTML phù hợp hơn.

### Bài 13 — CORS

Video và VTT được đặt ở CDN khác origin; video phát nhưng captions lỗi tải. Những vấn đề nào cần kiểm tra trong Network và trên server?

### Bài 14 — Bàn phím và accessibility

Liệt kê ít nhất tám phép thử cho trình phát và transcript, bao gồm controls, captions, focus, màn hình hẹp, công nghệ hỗ trợ và âm thanh có ý nghĩa.

### Bài 15 — Tình huống không có file video

Bạn chỉ tạo được `index.html`, `styles.css`, `media-status.js`, hai `.vtt` và `poster.svg`, chưa có MP4/WebM. Những điều gì đã có thể xác minh, và những điều gì **chưa được tuyên bố PASS**?

### Bài 16 — Chọn fallback theo lỗi

Hãy đề xuất phương án tương ứng với:

1. WebM không hỗ trợ nhưng MP4 có thể phát.
2. Captions tiếng Việt lỗi nhưng video còn phát.
3. Cả hai nguồn media lỗi.
4. Poster lỗi.
5. JavaScript trạng thái lỗi.
6. Người học offline trước khi truy cập URL chưa cache.

---

## 25. Đáp án tự đối chiếu

### Đáp án bài 1

Có hai rủi ro lớn:

- Người không nghe được chưa có captions cho lời thoại/âm thanh.
- Người không thể xem video hoặc muốn đọc chưa có transcript và mô tả hình ảnh.

Bổ sung WebVTT captions và transcript HTML; với thông tin hình ảnh chỉ được nhìn thấy, bổ sung lời dẫn/audio description hoặc mô tả đầy đủ tương ứng.

### Đáp án bài 2

```html
<video
  controls
  preload="metadata"
  width="960"
  height="540"
>
  <source src="./media/lesson.webm" type="video/webm">
  <source src="./media/lesson.mp4" type="video/mp4">
</video>
```

Để hoàn thành yêu cầu trang có thể tiếp cận, cần bổ sung caption track và bản chép lời độc lập.

### Đáp án bài 3

```vtt
WEBVTT

00:00:00.000 --> 00:00:03.000
Xin chào!

00:00:03.000 --> 00:00:06.000
Bắt đầu học HTML.
```

### Đáp án bài 4

- Track tiếng Việt: `kind="captions"`, `srclang="vi"`, gồm lời nói và `[Tiếng chuông báo]` có ý nghĩa.
- Track tiếng Anh: `kind="subtitles"`, `srclang="en"`, dịch lời nói đúng nghĩa; có thể diễn đạt tín hiệu âm thanh quan trọng tương ứng.
- Transcript: HTML độc lập, có lời và mô tả cảnh quan trọng.

### Đáp án bài 5

Chỉ có **một track mặc định thích hợp trong nhóm captions/subtitles** theo cấu hình cơ bản. Hai `default` tạo chỉ dẫn mâu thuẫn/không đúng ý định. `srclang="en"` cho nội dung tiếng Việt khiến trình duyệt/người dùng hiểu sai ngôn ngữ. Chọn ngôn ngữ và default phản ánh dữ liệu thật.

### Đáp án bài 6

Khi browser hỗ trợ `<video>` nhưng file không tải, nội dung fallback **bên trong video** không chắc hiển thị. Thêm văn bản ngoài:

```html
<p>
  Không phát được video?
  <a href="#ban-chep-loi">Đọc bản chép lời</a>.
</p>

<section id="ban-chep-loi">
  <h2>Bản chép lời</h2>
  <p>...</p>
</section>
```

### Đáp án bài 7

Một đoạn transcript thích hợp:

```text
[Hình: Sơ đồ cây DOM]
Document đứng ở đầu mô hình đối tượng tài liệu.
Document có phần tử html. Bên trong html có
head chứa metadata và body chứa nội dung chính.
```

Với kiến thức quan trọng, tốt hơn là người dẫn cũng **nói ra quan hệ này** trong bản video thay vì để nó chỉ tồn tại bằng hình ảnh.

### Đáp án bài 8

Không. `<video>` không có `alt` mang ý nghĩa tương đương `<img>`. Poster cũng không thay mô tả nội dung.

Dùng heading, mô tả xung quanh, `figure/figcaption`, transcript; khi cần, đặt tên media rõ qua nội dung/ARIA phù hợp và kiểm thử công nghệ hỗ trợ.

### Đáp án bài 9

Autoplay có thể khiến âm thanh xuất hiện bất ngờ và bị browser chặn theo chính sách. `preload="metadata"` là **gợi ý**, không đảm bảo lượng dữ liệu duy nhất hoặc thời điểm tải chính xác. Dùng `controls` và cho người học chủ động phát.

### Đáp án bài 10

VTT 36 giây không khớp bản MP4 29 giây; người học MP4 có thể mất nội dung hoặc cue vượt thời lượng. Cần xuất lại **cùng edit 36 giây**, hoặc tạo bộ captions/transcript tương ứng theo từng phiên bản nếu thực sự khác nội dung, không dùng chung một VTT không khớp.

### Đáp án bài 11

1. Bật đúng captions trong controls.
2. Xem Network request `.vtt` có tồn tại không.
3. Kiểm tra HTTP status và response body.
4. Kiểm tra `Content-Type: text/vtt`.
5. Kiểm tra CORS nếu khác origin.
6. Kiểm tra VTT bắt đầu `WEBVTT` và cue syntax.
7. Kiểm tra encoding UTF-8.
8. Kiểm tra thời gian cue có nằm trong video thật không.
9. Xem `textTracks` và `HTMLTrackElement.readyState` nếu cần.
10. Thử trên browser khác để phân biệt lỗi triển khai.

### Đáp án bài 12

Đặt transcript trong HTML trước:

```html
<section id="ban-chep-loi">
  <h2>Bản chép lời</h2>
  <p>[00:00] Người dẫn: Xin chào...</p>
</section>
```

JavaScript chỉ nên tăng cường chức năng tìm kiếm, đồng bộ highlight hoặc điều hướng theo thời gian nếu có yêu cầu; không nên là điều kiện duy nhất để nội dung thiết yếu tồn tại.

### Đáp án bài 13

Kiểm tra:

- URL `.vtt` và HTTP status.
- MIME `text/vtt`.
- Response có phải nội dung WebVTT thật không.
- CORS headers của CDN và chế độ request media/track.
- Thuộc tính `crossorigin` trên `<video>` nếu cần để tải text track cross-origin theo thiết kế.
- CSP của trang có cho phép media/tài nguyên đó không.
- Redirect tới origin khác.
- Track đã được bật hay chưa.

Không chỉ sửa `src` thành một URL khác mà chưa xem Console/Network.

### Đáp án bài 14

Ví dụ:

1. Tab tới player.
2. Phát/dừng qua điều khiển bàn phím phù hợp.
3. Tua/điều chỉnh âm lượng.
4. Bật captions tiếng Việt.
5. Chọn English subtitles.
6. Kiểm tra tiếng chuông có ghi trong captions.
7. Dùng link tới transcript không JS.
8. Dùng screen reader tìm heading/media.
9. Xác minh status không thông báo quá dày.
10. Thử zoom 200% và màn hình hẹp.
11. Chặn video rồi đọc transcript.
12. Kiểm tra không có trap focus.
13. Kiểm tra hình quan trọng có mô tả tương ứng.
14. Thử CSS lỗi hoặc JS lỗi nhưng nội dung chính vẫn hiện.

### Đáp án bài 15

**Có thể kiểm tra:** HTML parser, semantic structure, transcript, link fragment, CSS, poster SVG, nội dung VTT, một phần Network/Console, trang khi JS bị chặn.

**Chưa thể PASS:** video phát thật, có tiếng, hỗ trợ codec, lựa chọn source dự phòng, seek, đồng bộ captions với âm thanh, đúng thời lượng và lỗi media giữa chừng. Cần hai file media thật để thử.

### Đáp án bài 16

1. Có MP4 cùng nội dung làm `<source>` dự phòng; kiểm thử codec thật.
2. Giữ transcript và sửa VTT/CORS, không coi video phát là đủ.
3. Transcript và nội dung HTML vẫn đọc được.
4. Tiêu đề/mô tả vẫn hiện, không phụ thuộc poster.
5. Native controls và transcript không phụ thuộc file JS trạng thái.
6. Không thể bảo đảm HTML mới tải được khi offline chưa có cache; cần thiết kế offline riêng hoặc tải sẵn nội dung hợp lệ.

---

## 26. Checklist nghiệm thu trước khi phát hành

1. **Có một `<h1>` rõ chủ đề không?** Không chỉ vẽ tiêu đề trong poster.
2. **Video có mô tả/ngữ cảnh quanh trình phát không?** Giúp người đọc biết nội dung trước khi phát.
3. **Có `controls` không?** Tránh player phụ thuộc hoàn toàn JS nếu không cần.
4. **Có hai nguồn media thật và phù hợp không?** Không chỉ đặt tên file.
5. **WebM/MP4 có cùng nội dung và thời lượng tương ứng không?** Dùng chung captions phải khớp.
6. **Đã thử codec thực tế chưa?** Không suy từ `.mp4`.
7. **MIME media đúng không?** Kiểm tra response.
8. **Seek/range hoạt động trên server không?** Thử tua.
9. **Không tự autoplay gây khó chịu không?** Người học chủ động phát.
10. **`preload` có chọn có chủ ý không?** Tránh tải media nặng không cần thiết.
11. **Có captions tiếng Việt WebVTT UTF-8 không?** Gồm lời và âm thanh có ý nghĩa.
12. **Có subtitles ngôn ngữ khác nếu cung cấp không?** Nội dung dịch thật.
13. **`srclang` và `label` khớp ngôn ngữ không?**
14. **Chỉ một track captions/subtitles mặc định đúng ý định không?**
15. **VTT đã được so thời gian với video thật chưa?**
16. **Bản chép lời HTML có luôn hiện và đủ nội dung không?**
17. **Hình ảnh chỉ chứa kiến thức đã có mô tả tương ứng chưa?**
18. **Có đường tới transcript từ vùng video không?** Không buộc JS.
19. **Fallback quan trọng có nằm ngoài `<video>` không?** Không chỉ dùng fallback text bên trong.
20. **Link mở media trực tiếp có đúng URL và không bị coi là fallback độc lập duy nhất không?**
21. **Poster có thể lỗi mà bài vẫn hiểu được không?**
22. **CSS lỗi vẫn còn heading, transcript và link không?**
23. **JS lỗi vẫn có native controls và nội dung không?**
24. **Chặn cả hai nguồn media vẫn đọc được bài không?**
25. **Chặn captions nhưng video phát: có phát hiện đây là lỗi accessibility không?**
26. **Đã thử bàn phím và công nghệ hỗ trợ chưa?**
27. **Đã thử mobile, zoom, text scaling chưa?**
28. **Đã kiểm tra CORS/CSP nếu dùng CDN khác origin chưa?**
29. **Đã ghi rõ nguồn video và quyền sử dụng chưa?**
30. **Đã đo/ghi kết quả kiểm thử chứ không đoán chưa?**
31. **Đã thử lại sau mỗi thay đổi nguồn hoặc lời thoại chưa?**
32. **Đã nói rõ giới hạn offline nếu sản phẩm không có cache chưa?**

---

## 27. Tài liệu tham khảo

- [MDN – The `<video>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/video): video, nguồn, controls, poster và thuộc tính tải.
- [MDN – The `<audio>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/audio): media chỉ có âm thanh và nhiều nguồn.
- [MDN – The `<source>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/source): lựa chọn nguồn theo khả năng hỗ trợ định dạng.
- [MDN – The `<track>` element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/track): captions, subtitles, WebVTT và thuộc tính liên quan.
- [MDN – WebVTT API](https://developer.mozilla.org/en-US/docs/Web/API/WebVTT_API): cú pháp cue, thời gian và xử lý track.
- [MDN – `HTMLMediaElement`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLMediaElement): các trạng thái, sự kiện và API media.
- [MDN – `HTMLMediaElement.canPlayType()`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLMediaElement/canPlayType): gợi ý hỗ trợ định dạng.
- [W3C WAI – Audio and Video Media](https://www.w3.org/WAI/media/av/): hướng dẫn captions, transcripts, audio descriptions và trình phát có thể tiếp cận.
- [W3C WAI – Captions](https://www.w3.org/WAI/media/av/captions/): nội dung captions và cách xây dựng.
- [W3C WAI – Transcripts](https://www.w3.org/WAI/media/av/transcripts/): bản chép lời có thể tiếp cận.
- [W3C WAI – Audio Descriptions](https://www.w3.org/WAI/media/av/description/): mô tả những gì thể hiện bằng hình ảnh.
- [WCAG 2.2 – Guideline 1.2 Time-based Media](https://www.w3.org/TR/WCAG22/#time-based-media): các tiêu chí tiếp cận media theo trường hợp.
- [WHATWG HTML Living Standard – Media elements](https://html.spec.whatwg.org/multipage/media.html): thuật toán chọn nguồn, media controls và text tracks.
- [WebVTT specification](https://www.w3.org/TR/webvtt1/): định dạng WebVTT.
- [Chrome DevTools – Network](https://developer.chrome.com/docs/devtools/network/): quan sát request, MIME, cache, throttling và lỗi tài nguyên.

**Ghi nhớ cốt lõi:** Một trang media đáng tin cậy không chỉ có `<video>` và hai file. **Nguồn WebM/MP4** giải quyết một phần tương thích codec, **captions/subtitles** giúp tiếp cận lời nói theo thời gian, **audio description hoặc lời dẫn có mô tả** giúp không bỏ lỡ thông tin hình ảnh, còn **transcript HTML độc lập** bảo vệ nội dung khi người dùng không thể hoặc không muốn xem video. Luôn thử file media thật, thời điểm cue, bàn phím, công nghệ hỗ trợ, màn hình hẹp và tình huống chặn tài nguyên. Khi video không tải, người học vẫn phải **đọc được kiến thức và tiếp tục bài thực hành**.
