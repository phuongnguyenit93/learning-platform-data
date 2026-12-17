# `poster`, `preload` và quyết định tải trước theo ngữ cảnh

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `poster` là ảnh đại diện của **video trước khi phát**, không phải dữ liệu video và cũng không phải thuộc tính dành cho `audio`.
- Phân biệt `preload="none"`, `preload="metadata"` và `preload="auto"` trên `video`/`audio`, hiểu đây là **gợi ý cho trình duyệt**, không phải giới hạn tải tuyệt đối.
- Chọn chiến lược tải phù hợp theo vị trí, nhu cầu người dùng, kích thước tệp và điều kiện mạng.
- Hiểu tác động của `autoplay`, `controls`, `muted` và `playsinline` lên trải nghiệm phát phương tiện.
- Thiết kế video/audio có khả năng tiếp cận bằng phụ đề, bản chép lời và thông tin thay thế trong HTML.
- Kiểm tra các yêu cầu mạng, sự kiện tải và tình huống lỗi để trang vẫn có ích khi ảnh poster, media hoặc JavaScript không hoạt động.

## 1. Phân biệt ba loại tài nguyên khi hiển thị video

Một trang giới thiệu phòng có thể cung cấp video tham quan. Trước khi người dùng nhấn Phát, họ cần nhận ra nội dung của video mà **không phải chờ tải cả tệp lớn**.

```html
<video
  controls
  poster="/media/phong-101-poster.webp"
  preload="none"
  width="960"
  height="540"
>
  <source src="/media/phong-101-tour.mp4" type="video/mp4">
  Trình duyệt của bạn không hỗ trợ phần tử video.
</video>
```

Trong ví dụ:

1. `<video>` là phần tử phát video có ngữ nghĩa của HTML.
2. `poster` tham chiếu **tệp ảnh riêng** để hiển thị khi video chưa phát hoặc chưa có khung hình thích hợp.
3. `preload="none"` gợi ý trình duyệt **không chủ động lấy dữ liệu video trước khi người dùng yêu cầu phát**.
4. `controls` yêu cầu trình duyệt hiển thị bộ điều khiển phát cơ bản.
5. `<source>` chỉ ra một tệp video và kiểu tài nguyên mà trình duyệt có thể kiểm tra khả năng hỗ trợ.

Ảnh poster, dữ liệu video và mã HTML **không phải cùng một tài nguyên**. Trình duyệt có thể tải ảnh poster trong khi chưa yêu cầu dữ liệu video. Vì vậy, `preload="none"` **không có nghĩa trang sẽ không tải bất kỳ byte nào liên quan tới vùng video**: ảnh poster là một yêu cầu riêng.

Đường dẫn trong các ví dụ là đường dẫn minh họa. Website thực tế phải cung cấp các tệp ảnh, video, audio và phụ đề đúng vị trí, đúng định dạng.

### Chuỗi xử lý đơn giản hóa

```text
HTML chứa <video poster="..." preload="none">
         │
         ├── Trình duyệt phân tích HTML → tạo DOM
         │
         ├── Phát hiện URL ảnh poster → có thể tải ảnh
         │                               và hiển thị đại diện
         │
         └── Xem xét preload của dữ liệu video
                ├── none: thường đợi tương tác
                ├── metadata: có thể tải một phần dữ liệu
                └── auto: có thể tải nhiều dữ liệu hơn
                     │
                Người dùng nhấn Phát
                     │
                Tải/đọc media theo nhu cầu
                     │
                Giải mã → phát khung hình và âm thanh
```

Quy trình thực tế còn phụ thuộc cache, nguồn phát, hỗ trợ codec, chính sách autoplay, khả năng kết nối và lựa chọn của trình duyệt. Đặc biệt, các giá trị `preload` **không bảo đảm một số byte tải cụ thể**.

## 2. `poster`: ảnh đại diện trước khi phát

`poster` là thuộc tính của **`video`**, nhận URL trỏ đến một hình ảnh, thường là ảnh chụp hoặc khung hình có ý nghĩa đại diện cho clip.

```html
<figure>
  <video
    controls
    poster="/media/phong-101-dai-dien.jpg"
    preload="none"
    width="960"
    height="540"
  >
    <source src="/media/phong-101.mp4" type="video/mp4">
    Trình duyệt không thể hiển thị video bằng phần tử này.
  </video>
  <figcaption>Video tham quan phòng 101, thời lượng khoảng 2 phút.</figcaption>
</figure>
```

Ảnh đại diện giúp người đọc dự đoán video sẽ giới thiệu gì trước khi quyết định sử dụng dữ liệu mạng để xem. Một poster có bố cục rõ, dung lượng vừa phải và tỉ lệ tương ứng khung video có thể cải thiện cảm nhận khi trang đang tải.

### Khi nào poster được hiển thị?

- Thông thường ảnh poster được hiển thị trước khi video bắt đầu phát và khi chưa có khung hình video được trình bày.
- Khi video bắt đầu phát và có khung hình để vẽ, trình duyệt chuyển sang hiển thị nội dung video.
- Sau khi video đã phát, **không nên giả định poster luôn tự xuất hiện lại mỗi lần nhấn Tạm dừng hoặc khi video kết thúc**. Hành vi hiển thị khung hình cuối/khung hình đang tạm dừng có thể khác với trạng thái ban đầu.
- Nếu `poster` không có hoặc tải lỗi, vùng video vẫn có thể tồn tại và hiển thị một khung trống, nền mặc định hoặc khung hình video tùy thời điểm/khả năng xử lý của trình duyệt.

Đừng dùng poster làm cách duy nhất để truyền đạt giá thuê, thời hạn hoặc điều kiện sử dụng quan trọng. Poster là **ảnh hiển thị**, không thay thế văn bản HTML hoặc bản chép lời.

### Chọn poster có ích

| Tiêu chí | Cách làm |
| --- | --- |
| Nội dung đại diện | Dùng ảnh đúng với video: góc phòng hoặc khung hình mở đầu có ý nghĩa. |
| Trung thực | Không sử dụng ảnh một phòng khác rồi gắn nhãn video của phòng đang xem. |
| Kích thước | Tạo ảnh phù hợp kích thước hiển thị; tránh tải tệp nhiều megabyte chỉ để làm ảnh xem trước nhỏ. |
| Tỉ lệ | Phù hợp với tỉ lệ khung video, ví dụ 16:9 nếu nội dung video 16:9. |
| Văn bản trong ảnh | Tránh nhúng thông tin quan trọng chỉ trong ảnh poster; nếu buộc phải có chữ, trình bày lại bằng HTML. |
| Khả năng đọc | Đặt tiêu đề/chú thích gần video và bảo đảm điều khiển không bị ảnh che khuất. |

Poster là URL của hình ảnh; `video` **không có thuộc tính `alt` dành riêng cho poster** giống `img`. Muốn tên phương tiện dễ hiểu, cung cấp tiêu đề, `figcaption` hoặc tên truy cập phù hợp cho `video` theo ngữ cảnh.

```html
<section aria-labelledby="video-tham-quan">
  <h2 id="video-tham-quan">Tham quan phòng 101 qua video</h2>
  <video
    controls
    aria-label="Video tham quan phòng 101"
    poster="/media/phong-101-dai-dien.webp"
    preload="none"
    width="960"
    height="540"
  >
    <source src="/media/phong-101.mp4" type="video/mp4">
  </video>
  <p>Video cho thấy vị trí giường, khu bếp và cửa sổ.</p>
</section>
```

Không phải trang nào cũng cần thêm cả tiêu đề, `aria-label` và chú thích lặp lại cùng một câu. Chọn cách đặt tên giúp công nghệ hỗ trợ nhận diện đúng phương tiện, tránh thông tin thừa không cần thiết.

### Không dùng `poster` trên `audio`

Ví dụ sau là cách dùng **không đúng ý nghĩa**:

```html
<!-- Sai mục đích: audio không hỗ trợ thuộc tính poster như video -->
<audio controls poster="/media/anh-bia.jpg">
  <source src="/media/gioi-thieu.mp3" type="audio/mpeg">
</audio>
```

Nếu cần ảnh bìa cho một đoạn ghi âm, dùng `img` tách biệt:

```html
<figure>
  <img
    src="/media/anh-bia-gioi-thieu.webp"
    alt="Ảnh minh họa cẩm nang thuê phòng"
    width="480"
    height="270"
  >
  <figcaption>Nghe phần giới thiệu cẩm nang thuê phòng.</figcaption>
  <audio controls preload="none">
    <source src="/media/gioi-thieu.mp3" type="audio/mpeg">
    Trình duyệt không hỗ trợ phát âm thanh bằng phần tử này.
  </audio>
</figure>
```

Với ảnh bìa chỉ để trang trí cạnh một tiêu đề đã đầy đủ thông tin, `alt=""` có thể phù hợp; nếu ảnh mang nội dung, `alt` nên diễn đạt ngắn gọn nội dung đó.

## 3. `preload`: ba lựa chọn và giới hạn của chúng

`preload` có thể khai báo trên cả `video` và `audio`. Thuộc tính này là **gợi ý về lượng dữ liệu trình duyệt nên chủ động lấy trước khi người dùng phát phương tiện**.

| Giá trị | Ý định của tác giả | Hành vi có thể quan sát | Tình huống thường hợp lý |
| --- | --- | --- | --- |
| `none` | Không cần tải trước dữ liệu media. | Trình duyệt thường trì hoãn lấy dữ liệu video/audio cho đến khi cần. | Clip dài, ở sâu dưới trang, người dùng ít khi phát, mạng cần tiết kiệm. |
| `metadata` | Chỉ cần thông tin cơ bản của media trước. | Có thể tải đủ byte để đọc thời lượng, kích thước khung hình, thông tin định dạng… | Media nhìn thấy sớm, người dùng cần biết thời lượng nhưng chưa chắc muốn phát. |
| `auto` | Cho phép tải sẵn nhiều dữ liệu nếu trình duyệt thấy phù hợp. | Có thể tải một phần đáng kể hoặc toàn bộ media, nhưng không được bảo đảm. | Media có khả năng được phát ngay và chi phí tải được cân nhắc chấp nhận. |

Nếu **bỏ** thuộc tính `preload`, trình duyệt tự chọn cách xử lý. Cũng có thể gặp cú pháp `preload=""` hoặc `preload` không gán giá trị; trong HTML, giá trị rỗng tương ứng trạng thái `auto`. Để người đọc mã hiểu rõ, nên ghi giá trị tường minh khi có chủ đích.

```html
<!-- Hạn chế tải trước video -->
<video controls poster="/media/demo.jpg" preload="none">
  <source src="/media/demo.mp4" type="video/mp4">
</video>

<!-- Có thể lấy metadata của tệp âm thanh -->
<audio controls preload="metadata">
  <source src="/media/huong-dan.mp3" type="audio/mpeg">
</audio>

<!-- Cho phép trình duyệt cân nhắc tải sẵn nhiều dữ liệu -->
<video controls preload="auto">
  <source src="/media/clip-ngan.mp4" type="video/mp4">
</video>
```

### `preload` là gợi ý, không phải lệnh bắt buộc

Trình duyệt có thể hạn chế hoặc bỏ qua gợi ý dựa trên:

- Chính sách tiết kiệm dữ liệu, chất lượng mạng, bộ nhớ và pin.
- Cách người dùng đã cấu hình trình duyệt hoặc hệ điều hành.
- Bộ nhớ đệm (cache) và dữ liệu đã tải từ trước.
- Quy tắc của nguồn media, định dạng tệp và hỗ trợ codec.
- Trạng thái tương tác, `autoplay` và việc phương tiện đã được yêu cầu phát hay chưa.

Vì vậy:

- `preload="none"` **không bảo đảm bằng 0 request** hoặc 0 byte liên quan tới trình phát trong mọi trình duyệt. Ảnh poster cũng có request riêng.
- `preload="metadata"` không có nghĩa luôn chỉ tải một vài byte: bộ chứa media có thể đặt metadata ở vị trí đòi hỏi nhiều thao tác đọc hoặc tải hơn mong đợi.
- `preload="auto"` không phải lời hứa tải hết video/audio trước khi phát.

Khi cần kiểm soát chặt giới hạn dữ liệu vì chi phí hoặc quyền riêng tư, không thể chỉ dựa vào `preload`. Ứng dụng phải thiết kế cơ chế lấy tài nguyên phù hợp và kiểm tra request thật.

## 4. `autoplay` có thể làm quyết định `preload` thay đổi

Nếu phương tiện được yêu cầu **tự động phát**, trình duyệt có lý do để tải media dù tác giả khai báo `preload="none"`. Nói cách khác, **nhu cầu phát thực tế có thể quan trọng hơn gợi ý tải trước**.

```html
<!-- Mâu thuẫn về ý định: muốn tự phát nhưng lại gợi ý không lấy media trước -->
<video autoplay preload="none">
  <source src="/media/gioi-thieu.mp4" type="video/mp4">
</video>
```

Hơn nữa, tự động phát không phải lúc nào cũng được phép. Nhiều trình duyệt chặn autoplay có âm thanh nếu chưa có tương tác của người dùng. Video `muted` có thể dễ được phép tự phát hơn, nhưng **không có bảo đảm chung** về hành vi trên mọi thiết bị.

Nếu có lý do thiết kế rất rõ để video nền tự phát:

```html
<video
  autoplay
  muted
  playsinline
  loop
  poster="/media/khong-gian-poster.webp"
  width="960"
  height="540"
>
  <source src="/media/khong-gian-ngan.mp4" type="video/mp4">
</video>
```

Trong ví dụ:

- `autoplay` yêu cầu phát tự động **nếu trình duyệt cho phép**.
- `muted` tắt âm, hỗ trợ trường hợp autoplay bị hạn chế vì tiếng.
- `playsinline` gợi ý phát nội tuyến trên những thiết bị có thể mặc định phát toàn màn hình.
- `loop` phát lặp lại, có thể gây phân tâm hoặc tiêu thụ dữ liệu liên tục.
- `poster` vẫn có thể giúp người dùng thấy một hình ảnh ban đầu nếu video chưa phát.

**Không nên dùng autoplay theo mặc định cho video thông tin.** Video tự phát, đặc biệt có âm thanh hoặc chuyển động liên tục, có thể gây mất tập trung và trở ngại cho người dùng. Với media dài hoặc có lời nói, nên để người dùng chủ động nhấn Phát. Nếu dùng chuyển động tự phát có thời lượng dài, cần xem xét cơ chế tạm dừng/dừng/ẩn phù hợp với yêu cầu khả năng tiếp cận; `muted` không giải quyết tác động của chuyển động.

Một trình phát chỉ dựa vào autoplay để cho người dùng xem nội dung mà không có `controls` có thể trở nên khó hoặc không thể sử dụng khi autoplay bị chặn. Thiết kế nội dung thường nên cung cấp `controls` hoặc điều khiển thay thế dùng được bằng bàn phím.

## 5. Quyết định tải trước theo bối cảnh thực tế

Không có một giá trị `preload` tốt nhất cho tất cả media. Hãy xem **vị trí của trình phát**, **xác suất người dùng phát**, **thời lượng/dung lượng media**, **nhu cầu biết metadata** và **chi phí tải tài nguyên khác**.

| Bối cảnh | Gợi ý khởi đầu | Vì sao? | Cần kiểm tra |
| --- | --- | --- | --- |
| Video tham quan phòng ở đầu trang, người dùng chủ động nhấn Phát | `poster` rõ ràng, `preload="metadata"` hoặc `none` | Có hình xem trước; metadata có thể giúp hiển thị thời lượng, còn `none` tiết kiệm hơn. | Thời gian bắt đầu phát và byte tải trước khi nhấn. |
| Video dài ở cuối bài viết | `poster` nhỏ, `preload="none"` | Phần lớn người đọc có thể không cuộn tới hoặc phát video. | Poster có tải quá nặng không, đường dẫn fallback có rõ không. |
| Danh sách 20 video có ảnh xem trước | Poster được tối ưu; ưu tiên `preload="none"` cho từng video | Tránh nhiều yêu cầu media cạnh tranh cùng lúc. | Tổng số request ở lần tải trang và khi cuộn. |
| Đoạn audio hướng dẫn ngắn, nhiều người nghe ngay | `preload="metadata"` hoặc cân nhắc `auto` sau khi đo | Có thể hiển thị thời lượng hoặc giảm độ trễ bắt đầu phát. | Tổng dữ liệu tải và mức độ người dùng thực sự phát. |
| Audio dài như podcast, không chắc người dùng nghe | `preload="none"` hoặc `metadata` | Không cần sớm tải toàn bộ bản ghi dài. | Thời lượng hiển thị, độ trễ khi nhấn Phát. |
| Video nền tự chạy và lặp | Không dựa vào `preload="none"` để ngăn tải | `autoplay` có thể khiến trình duyệt tải ngay; media nền tiêu thụ dữ liệu. | Chính sách autoplay, điều khiển dừng, mức dữ liệu và hiệu năng. |
| Trang phục vụ người dùng mạng yếu | Nghiêng về `none`, ảnh poster nhẹ, bản chép lời | Ưu tiên nội dung HTML thiết yếu. | Trải nghiệm thực trên mạng chậm, không chỉ mô phỏng desktop. |

Các mục trong bảng là **điểm xuất phát để thử nghiệm**, không phải quy tắc bắt buộc. Trên cùng một trang, trình phát đầu tiên có thể dùng `metadata` trong khi những video phía dưới dùng `none`. Khi đo cho thấy người dùng thường nhấn Phát ngay và độ trễ ảnh hưởng trải nghiệm, có thể cân nhắc mức tải trước lớn hơn cho **một phương tiện thật sự cần thiết**.

### Đừng nhầm "hiện đầu trang" với "cần tải toàn bộ video ngay"

Một trang có video tour nằm ngay sau tiêu đề chưa chắc cần `preload="auto"`. Người dùng có thể muốn đọc giá và mô tả trước; khi đó **poster + HTML ngữ nghĩa + nút Phát** thường đủ để tạo trải nghiệm có ích mà không tiêu tốn dữ liệu video quá sớm.

Khác với ảnh thông thường, video có thể lớn hơn nhiều và cho phép người dùng quyết định có phát hay không. **Ảnh poster là nội dung xem trước**, còn tải toàn bộ video là một quyết định khác. Nếu poster hiển thị đầu trang nhưng tải rất chậm vì tệp quá lớn, trang vẫn có thể trông trì trệ dù `preload="none"` đang tiết kiệm dữ liệu media.

### Những yếu tố ngoài thuộc tính HTML

Khi quyết định, còn cần:

1. **Định dạng được hỗ trợ:** trình duyệt cần giải mã được media/codec. Nếu không hỗ trợ, tải trước nhiều dữ liệu không giúp phát được.
2. **Cấu trúc tệp:** vị trí metadata trong tệp media có thể ảnh hưởng lượng dữ liệu cần tải để xác định thời lượng.
3. **Hạ tầng phân phối:** máy chủ có thể hỗ trợ yêu cầu theo khoảng byte (*HTTP Range*), giúp trình duyệt lấy những phần cần thiết; hành vi cụ thể tùy nguồn và trình duyệt.
4. **Kích thước media:** video nhiều phút cần khác chiến lược với đoạn clip vài giây.
5. **Thiết bị/ngữ cảnh sử dụng:** kết nối di động, pin thấp, gói dữ liệu giới hạn có thể khiến chi phí tải trước đáng chú ý.

`preload` chỉ là một công cụ điều phối phía HTML, **không thay thế tối ưu hóa tệp, máy chủ và kiến trúc phân phối**.

## 6. Khai báo nhiều nguồn để dự phòng định dạng

`<video>` và `<audio>` có thể chứa một hoặc nhiều `<source>`. Trình duyệt xét các nguồn theo thứ tự và hỗ trợ định dạng/codec, rồi chọn nguồn phù hợp.

```html
<video
  controls
  poster="/media/phong-101-poster.webp"
  preload="metadata"
  width="960"
  height="540"
>
  <source src="/media/phong-101.webm" type="video/webm">
  <source src="/media/phong-101.mp4" type="video/mp4">
  Trình duyệt của bạn không hỗ trợ phần tử video.
</video>
```

```html
<audio controls preload="none">
  <source src="/media/huong-dan.ogg" type="audio/ogg">
  <source src="/media/huong-dan.mp3" type="audio/mpeg">
  Trình duyệt của bạn không hỗ trợ phần tử audio.
</audio>
```

Thuộc tính `type` giúp trình duyệt có thể loại bớt những định dạng mà nó biết không hỗ trợ mà không cần tải thử toàn bộ tệp. Tuy nhiên, phần mở rộng và MIME type chung không luôn mô tả chính xác **codec** bên trong; nhà phát triển cần kiểm thử trên trình duyệt mục tiêu. Một tệp `.mp4` không tự động bảo đảm rằng mọi thiết bị có thể giải mã nội dung của nó.

**Văn bản fallback bên trong `video`/`audio` thường dành cho trường hợp trình duyệt không hỗ trợ phần tử media**, không phải cơ chế bảo đảm thông báo khi một URL video hợp lệ về phần tử nhưng tải bị lỗi. Nếu cần phương án lỗi rõ ràng, hãy đặt liên kết thay thế và văn bản hỗ trợ bên ngoài trình phát:

```html
<video controls preload="none" poster="/media/demo.jpg"
       width="960" height="540">
  <source src="/media/demo.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ phát video HTML.
</video>

<p>
  Nếu trình phát không hoạt động,
  <a href="/media/demo.mp4">mở hoặc tải tệp video tham quan</a>.
</p>
```

Đường dẫn tệp cũng có thể lỗi; liên kết thay thế chỉ hữu ích nếu máy chủ thực sự cung cấp tài nguyên. Với sản phẩm thực tế, nên có thêm bản mô tả văn bản để người dùng không bắt buộc phải xem video mới biết nội dung thiết yếu.

## 7. Nội dung tiếp cận được khi video hoặc audio không phát

Các thuộc tính `poster` và `preload` chủ yếu giải quyết **cảm nhận ban đầu và thời điểm tải dữ liệu**, không tự làm cho video/audio dễ tiếp cận. Cần thiết kế nội dung và khả năng điều khiển riêng.

### Sử dụng `controls` và tiêu đề rõ ràng

```html
<section aria-labelledby="tieu-de-tour">
  <h2 id="tieu-de-tour">Video tham quan phòng 101</h2>
  <p>Video giới thiệu không gian phòng, cửa sổ và khu bếp.</p>

  <video controls
         poster="/media/phong-101-poster.webp"
         preload="none"
         width="960" height="540">
    <source src="/media/phong-101.mp4" type="video/mp4">
    Trình duyệt không hỗ trợ video HTML.
  </video>
</section>
```

`controls` sử dụng bộ điều khiển gốc của trình duyệt, thường hỗ trợ các thao tác phát/tạm dừng và thanh tiến trình. Cách hiển thị cụ thể có thể khác nhau giữa trình duyệt và hệ điều hành; cần kiểm tra bằng bàn phím, công nghệ hỗ trợ và thiết bị mục tiêu. Nếu tự xây bộ điều khiển bằng JavaScript, phải xử lý khả năng dùng bàn phím, tên truy cập, trạng thái và trường hợp JS bị lỗi.

### Phụ đề cho lời thoại và âm thanh có ý nghĩa

`<track>` có thể cung cấp tệp phụ đề WebVTT cho video:

```html
<video controls preload="metadata"
       poster="/media/tour-poster.jpg"
       width="960" height="540">
  <source src="/media/tour.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/tour-vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default
  >
  Trình duyệt không hỗ trợ video HTML.
</video>
```

Nội dung tệp `tour-vi.vtt` (phải được cung cấp thực tế):

```vtt
WEBVTT

00:00:00.000 --> 00:00:03.500
Đây là phòng 101, với cửa sổ bên trái.

00:00:03.500 --> 00:00:06.000
[Tiếng mở cửa]
Phía sau là khu bếp nhỏ.
```

Phụ đề kiểu `captions` nên diễn đạt **lời nói và âm thanh quan trọng** mà người xem cần biết; không chỉ chép lời thoại nếu âm thanh khác cũng truyền tải ý nghĩa. Thuộc tính `default` cho biết track được ưu tiên bật theo mặc định trong những điều kiện phù hợp, nhưng người dùng và trình duyệt vẫn có thể thay đổi lựa chọn.

### Bản chép lời và thông tin văn bản

Với video có nội dung hướng dẫn, cung cấp bản chép lời (*transcript*) hoặc phần mô tả đồng đẳng nếu phù hợp. Với audio như cuộc phỏng vấn, podcast hoặc hướng dẫn bằng lời, bản chép lời giúp người dùng không thể nghe, người dùng mạng yếu và người thích đọc vẫn tiếp cận thông tin.

```html
<section aria-labelledby="tieu-de-audio">
  <h2 id="tieu-de-audio">Nghe hướng dẫn xem phòng</h2>
  <audio controls preload="none">
    <source src="/media/huong-dan-xem-phong.mp3" type="audio/mpeg">
    Trình duyệt không hỗ trợ phát audio HTML.
  </audio>

  <h3>Bản chép lời</h3>
  <p>
    Khi đến xem phòng, trước tiên hãy kiểm tra khóa cửa,
    hệ thống điện và điều kiện thông gió...
  </p>
</section>
```

Nếu nội dung quan trọng như giá, điều kiện thuê, cách liên hệ hoặc cảnh báo an toàn chỉ xuất hiện trong đoạn video/audio, người dùng có thể không nhận được nó khi phương tiện lỗi hoặc không thể phát. Hãy đặt những thông tin thiết yếu trong HTML dưới dạng tiêu đề, đoạn văn, bảng hoặc danh sách phù hợp.

## 8. Ví dụ hoàn chỉnh: trang thông tin phòng có video và audio

Ví dụ sau dành cho trang giới thiệu phòng của ứng dụng cho thuê. Video tham quan ở đầu trang dùng poster và không lấy sẵn dữ liệu video; audio hướng dẫn dài hơn nằm dưới phần thông tin chính và cũng không cần tải ngay. Đây là **dữ liệu minh họa**, không phải thông tin bất động sản có thật.

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Phòng 101 – Tham quan và thông tin | Ví dụ</title>
    <style>
      .media {
        display: block;
        max-width: 100%;
        height: auto;
      }

      figure {
        margin-inline: 0;
        margin-block: 1rem;
      }

      .nhan-noi-dung {
        max-width: 65ch;
      }
    </style>
  </head>
  <body>
    <header>
      <h1>Phòng 101</h1>
      <p class="nhan-noi-dung">
        Phòng minh họa rộng 28 m², có cửa sổ và khu bếp.
      </p>
    </header>

    <main>
      <article>
        <section aria-labelledby="tham-quan-video">
          <h2 id="tham-quan-video">Tham quan phòng bằng video</h2>
          <p>
            Clip dài khoảng 2 phút giới thiệu giường,
            bàn làm việc, cửa sổ và khu bếp.
          </p>
          <figure>
            <video
              class="media"
              controls
              poster="/media/phong-101-poster.webp"
              preload="none"
              width="960"
              height="540"
            >
              <source src="/media/phong-101.webm" type="video/webm">
              <source src="/media/phong-101.mp4" type="video/mp4">
              <track kind="captions"
                     src="/media/phong-101-vi.vtt"
                     srclang="vi"
                     label="Tiếng Việt"
                     default>
              Trình duyệt không hỗ trợ phần tử video HTML.
            </video>
            <figcaption>
              Video giới thiệu không gian chính của phòng 101.
            </figcaption>
          </figure>

          <p>
            <a href="#mo-ta-video">Đọc mô tả nội dung video</a>.
          </p>
        </section>

        <section aria-labelledby="thong-tin-phong">
          <h2 id="thong-tin-phong">Thông tin chính</h2>
          <ul>
            <li>Diện tích: 28 m².</li>
            <li>Tiện ích: cửa sổ, bàn làm việc và khu bếp.</li>
            <li>Cần xác nhận giá thuê và điều kiện đặt cọc trực tiếp.</li>
          </ul>
          <p>
            <a href="/lien-he?phong=101">Liên hệ để hỏi về phòng 101</a>
          </p>
        </section>

        <section aria-labelledby="mo-ta-video">
          <h2 id="mo-ta-video">Mô tả nội dung video</h2>
          <p>
            Video bắt đầu từ cửa ra vào, đi qua giường ngủ,
            bàn làm việc cạnh cửa sổ, rồi giới thiệu khu bếp.
          </p>
        </section>

        <section aria-labelledby="huong-dan-audio">
          <h2 id="huong-dan-audio">Hướng dẫn nghe: kiểm tra phòng</h2>
          <audio controls preload="none">
            <source src="/media/kiem-tra-phong.mp3" type="audio/mpeg">
            Trình duyệt không hỗ trợ phần tử audio HTML.
          </audio>
          <h3>Bản chép lời tóm tắt</h3>
          <p>
            Trước khi thuê, hãy kiểm tra khóa cửa, điện, nước,
            thiết bị và điều kiện hoàn lại tiền cọc.
          </p>
        </section>
      </article>
    </main>

    <footer>
      <p>Ví dụ minh họa về HTML, không phải tin cho thuê thật.</p>
    </footer>
  </body>
</html>
```

### Phân tích từng quyết định

1. `<video>` nằm ngay đầu nội dung, nhưng mục tiêu của trang là **cung cấp thông tin và tùy chọn xem tour**, không bắt người dùng tải clip ngay; `preload="none"` phù hợp làm điểm khởi đầu.
2. Ảnh `poster` làm vùng video có hình xem trước. Đây là tài nguyên **ảnh**, cần được nén và kiểm tra riêng, không mặc nhiên miễn phí băng thông.
3. `width="960" height="540"` mô tả tỉ lệ 16:9 của khung video; CSS làm khung co theo chiều rộng khả dụng để hạn chế vượt màn hình.
4. `controls` hỗ trợ người dùng chủ động phát/tạm dừng, giảm phụ thuộc JavaScript tự viết.
5. Hai `source` là những phương án tệp video; phải xác nhận codec/định dạng thực tế tương thích và mỗi URL tồn tại.
6. `track kind="captions"` gắn phụ đề tiếng Việt; bản thân tệp WebVTT phải được cung cấp và có nội dung đồng bộ với video.
7. Vùng mô tả và thông tin chính nằm sẵn trong HTML, nên người dùng vẫn biết nội dung thiết yếu nếu video tải chậm hoặc không phát.
8. `audio` không dùng `poster`; `preload="none"` giúp tránh chủ động tải một bản ghi âm mà người dùng chưa yêu cầu nghe.
9. Liên kết `#mo-ta-video` đến `id` thật trong trang, còn `/lien-he?phong=101` là URL điều hướng thực sự nếu ứng dụng cung cấp trang đích.

**Lưu ý:** “Bản chép lời tóm tắt” ở đây là bản tóm tắt cho ví dụ. Với nội dung audio dài có ý nghĩa đầy đủ, một bản chép lời thực sự phải bao quát thông tin đã nói; không được gọi đoạn tóm tắt ngắn là bản chép lời đầy đủ.

## 9. Mạng chậm, phương tiện lỗi và tiến trình tải

Một trang có thể hiển thị HTML và ảnh poster dù media chưa có dữ liệu. Khi người dùng bấm Phát, request video/audio có thể bắt đầu, nhưng vẫn có thể thất bại vì mạng, máy chủ, tệp lỗi hoặc codec không được hỗ trợ. Để trang hữu ích trong tình huống này:

- **Giữ thông tin cốt lõi trong HTML**: tiêu đề, mô tả, giá và điều kiện cần biết không chỉ nằm trong video.
- **Dùng `controls`** để người dùng có thể quyết định thời điểm phát; không bắt họ chờ video tự phát.
- **Tạo poster nhẹ và trung thực**, nhưng không coi poster là nội dung thay thế hoàn toàn cho clip.
- **Cung cấp phụ đề và bản chép lời** phù hợp cho nội dung có lời nói, âm thanh quan trọng hoặc hướng dẫn.
- **Có liên kết thay thế** nếu ứng dụng cung cấp một URL tải/mở media đáng tin cậy.
- **Thông báo lỗi rõ ràng** khi tính năng phát thất bại, thay vì chỉ để màn hình trống.

### Theo dõi trạng thái media bằng JavaScript khi cần

Một trình phát tự xây có thể lắng nghe các sự kiện tải/phát để cập nhật giao diện. Nhưng với nội dung thông thường, bộ điều khiển gốc thường đơn giản và bền vững hơn. Ví dụ cải tiến có trạng thái cơ bản:

```html
<video id="video-gioi-thieu" controls
       poster="/media/gioi-thieu-poster.jpg"
       preload="none"
       width="960" height="540">
  <source src="/media/gioi-thieu.mp4" type="video/mp4">
</video>
<p id="trang-thai-video" role="status"></p>

<script>
  const video = document.getElementById('video-gioi-thieu');
  const trangThai = document.getElementById('trang-thai-video');

  if (video && trangThai) {
    video.addEventListener('waiting', () => {
      trangThai.textContent = 'Đang tải dữ liệu để tiếp tục phát...';
    });

    video.addEventListener('playing', () => {
      trangThai.textContent = '';
    });

    video.addEventListener('error', () => {
      trangThai.textContent =
        'Không thể phát video. Bạn vẫn có thể đọc phần mô tả trên trang.';
    });
  }
</script>
```

Đây là ví dụ đơn giản, không phải xử lý lỗi media đầy đủ. Với nguồn được khai báo trong `<source>`, **sự kiện lỗi của nguồn có thể cần được xử lý riêng**, và một số lỗi xảy ra trước khi listener được gắn. Trong ứng dụng thực tế, cần kiểm tra trạng thái lỗi và các lựa chọn nguồn một cách đầy đủ nếu muốn thông báo đáng tin cậy.

Khi JavaScript không tải, `controls` và các đoạn văn HTML vẫn tồn tại. Tránh thiết kế trình phát chỉ có một nút giả bằng `div` hoặc `span` với `onclick`, vì kiểu đó dễ làm mất điều hướng bàn phím và không có phương án dự phòng.

### Vì sao metadata đôi khi vẫn tải tương đối nhiều?

Trình duyệt có thể cần đọc một phần tệp media để biết thời lượng, kích thước khung hình hoặc thông tin codec. Nếu metadata nằm ở vị trí không thuận lợi trong tệp, hoặc máy chủ không đáp ứng kiểu request phù hợp, lượng dữ liệu truyền có thể lớn hơn mức người phát triển mong đợi.

Do đó, đừng kết luận rằng mọi `preload="metadata"` đều rẻ chỉ dựa trên tên gọi. Cần đo request thực tế của từng tài nguyên ở môi trường triển khai, nhất là khi có **nhiều** video hoặc audio trong một trang.

## 10. Kiểm tra bằng DevTools và thiết bị thật

Một vòng kiểm tra có thể thực hiện ngay trên trang đang phát triển:

1. **Kiểm tra HTML nguồn:** xem `poster`, `preload`, `controls`, các nguồn `source` và đường dẫn `track` có đúng không.
2. **Mở DevTools → Network:** bật chế độ mạng chậm phù hợp và tùy chọn tránh cache khi muốn đo lần tải đầu.
3. **Tải lại nhưng chưa nhấn Phát:** quan sát ảnh poster có tải không và video/audio có request nào xảy ra với `none`, `metadata` hay `auto`.
4. **Thử thay một giá trị tại một thời điểm:** so sánh `preload="none"` với `metadata`, rồi `auto` trên cùng media và cùng điều kiện; ghi nhận số request, byte được tải và thời gian bắt đầu phát.
5. **Nhấn Phát:** kiểm tra độ trễ và khả năng tiếp tục phát trên mạng chậm. Xem request có dùng mã trạng thái `206 Partial Content` hoặc header `Range` hay không nếu hạ tầng hỗ trợ; không phải lúc nào cũng bắt buộc xuất hiện.
6. **Chặn poster hoặc URL media:** xác nhận người dùng vẫn đọc được tiêu đề, mô tả, phụ đề/bản chép lời hoặc thông báo lỗi phù hợp.
7. **Tắt JavaScript:** với HTML tĩnh và `controls`, trình phát còn hoạt động theo khả năng gốc của trình duyệt không? Nội dung thiết yếu có vẫn hiển thị?
8. **Dùng bàn phím:** Tab tới trình phát, dùng các thao tác có sẵn và kiểm tra tên vùng video, văn bản phụ trợ.
9. **Thử trên màn hình nhỏ và dữ liệu hạn chế:** một lựa chọn tối ưu trên desktop chưa chắc phù hợp với thiết bị di động.

### Những chỉ số quan sát hữu ích

| Điều cần quan sát | Câu hỏi |
| --- | --- |
| Request ảnh poster | Ảnh xem trước có đủ nhẹ và tải đúng nguồn không? |
| Request media trước khi phát | Giá trị `preload` có dẫn tới việc tải sớm theo cách dự kiến không? |
| Byte tải trước tương tác | Một trang nhiều video/audio có đang tốn dữ liệu quá mức không? |
| Thời gian từ nhấn Phát đến phát được | `none` có gây chờ lâu đáng kể, hay `metadata` đã đủ tốt? |
| Lỗi định dạng/codec | Trình duyệt có chọn được một nguồn tương thích không? |
| Khả năng tiếp cận | Người dùng có tên media, điều khiển, phụ đề và nội dung thay thế không? |
| Trạng thái khi lỗi mạng | Khi poster hoặc media lỗi, trang có còn giải thích rõ nội dung không? |

Trình duyệt có thể thay đổi chính sách tải giữa các phiên bản và thiết bị. **Không so sánh kết quả tải từ cache với một lần tải mới rồi kết luận thuộc tính `preload` đã thay đổi hiệu năng.** Để kết quả có ý nghĩa, giữ điều kiện thử tương đương và lặp lại nhiều lần.

## 11. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Dùng `poster` trên `audio`. | Thuộc tính poster dành cho video, không tạo ảnh bìa cho audio. | Dùng `img`/`figure` riêng cho ảnh bìa của đoạn ghi âm. |
| Đặt ảnh poster rất lớn để “video trông đẹp”. | Ảnh có thể làm trang tải chậm dù video chưa tải. | Nén ảnh, dùng kích thước và định dạng hợp lý. |
| Cho rằng `preload="none"` ngăn mọi request. | Trình duyệt có quyền quyết định, poster tải riêng và autoplay có thể tác động. | Xem Network và thiết kế kiểm soát dữ liệu ở mức phù hợp. |
| Cho rằng `preload="auto"` luôn tải toàn bộ video. | Giá trị là gợi ý, không phải cam kết. | Đo byte thực tế và điều kiện phát. |
| Dùng `preload="metadata"` cho hàng chục video mà không đo. | Mỗi tệp vẫn có thể tạo request hoặc tải lượng đáng kể. | Cân nhắc `none` cho danh sách dài; đo tổng dữ liệu. |
| Kết hợp `autoplay` và `preload="none"` để tin rằng không tốn băng thông. | Nhu cầu phát có thể khiến trình duyệt lấy media ngay. | Chọn hành vi thực sự cần, tránh autoplay không cần thiết. |
| Dùng video tự phát có tiếng và không có điều khiển. | Có thể bị chặn; người dùng không chủ động dừng/phát được. | Ưu tiên `controls`, phát theo yêu cầu. |
| Đưa tất cả thông tin thuê phòng vào clip. | Khi media lỗi hoặc người dùng không thể xem, dữ liệu thiết yếu biến mất. | Trình bày giá, mô tả, điều kiện và liên hệ trong HTML. |
| Chỉ thêm poster rồi nghĩ rằng đã có văn bản thay thế. | Poster không cung cấp `alt` của `img` và không thay cho phụ đề. | Cung cấp tiêu đề, mô tả, phụ đề và bản chép lời phù hợp. |
| Đặt nhiều `source` nhưng tệp không đúng codec. | Có thể không phát được trên thiết bị mục tiêu. | Kiểm tra định dạng, MIME type, codec và trình duyệt thực. |
| Ẩn hoàn toàn trình phát khi JS chưa khởi tạo. | Người dùng không có đường phát khi script lỗi. | Giữ `video controls`/`audio controls` trong HTML nếu phù hợp. |

## 12. Bài thực hành

Một trang có ba loại nội dung:

1. **Video A:** clip tham quan phòng dài khoảng 2 phút, nằm ngay gần đầu trang. Người dùng **tự quyết định** có phát không. Trang cần ảnh xem trước.
2. **Video B:** clip hướng dẫn dài 15 phút, nằm cuối bài, ít người xem ngay khi mở trang.
3. **Audio C:** bản ghi hướng dẫn dài 20 phút, nằm sau bài viết; trang có bản chép lời bằng văn bản.

Mã ban đầu:

```html
<h1>Hướng dẫn thuê phòng</h1>

<video autoplay preload="auto">
  <source src="/media/tour.mp4" type="video/mp4">
</video>

<video preload="auto" poster="/media/huong-dan-poster.jpg">
  <source src="/media/huong-dan.mp4" type="video/mp4">
</video>

<audio poster="/media/audio-bia.jpg" preload="auto">
  <source src="/media/huong-dan.mp3" type="audio/mpeg">
</audio>
```

**Yêu cầu:**

1. Chỉ ra những quyết định tải trước không phù hợp với ngữ cảnh.
2. Sửa Video A để có `poster`, `controls` và không tự phát.
3. Sửa Video B để hạn chế tải trước khi người dùng quyết định xem.
4. Sửa Audio C để không dùng `poster` trên `audio`; cung cấp ảnh bìa riêng nếu cần.
5. Bổ sung kích thước khung video, tiêu đề và văn bản mô tả hoặc bản chép lời cần thiết.
6. Giải thích vì sao không thể chỉ nhìn `preload` mà cam kết chính xác lượng dữ liệu được tải.

### Đáp án gợi ý để tự đối chiếu

```html
<main>
  <h1>Hướng dẫn thuê phòng</h1>

  <section aria-labelledby="tieu-de-video-a">
    <h2 id="tieu-de-video-a">Tham quan phòng bằng video</h2>
    <p>Clip khoảng 2 phút, cho thấy cửa sổ, bàn làm việc và khu bếp.</p>
    <video
      controls
      poster="/media/tour-poster.webp"
      preload="none"
      width="960"
      height="540"
    >
      <source src="/media/tour.mp4" type="video/mp4">
      Trình duyệt không hỗ trợ video HTML.
    </video>
  </section>

  <section aria-labelledby="tieu-de-video-b">
    <h2 id="tieu-de-video-b">Video hướng dẫn chi tiết</h2>
    <p>Clip dài khoảng 15 phút, hướng dẫn kiểm tra phòng và hợp đồng.</p>
    <video
      controls
      poster="/media/huong-dan-poster.webp"
      preload="none"
      width="960"
      height="540"
    >
      <source src="/media/huong-dan.mp4" type="video/mp4">
      Trình duyệt không hỗ trợ video HTML.
    </video>
    <p>Các nội dung chính: kiểm tra thiết bị, phí dịch vụ và tiền cọc.</p>
  </section>

  <section aria-labelledby="tieu-de-audio-c">
    <h2 id="tieu-de-audio-c">Nghe hướng dẫn thuê phòng</h2>
    <img
      src="/media/audio-bia.webp"
      alt=""
      width="480"
      height="270"
    >
    <audio controls preload="none">
      <source src="/media/huong-dan.mp3" type="audio/mpeg">
      Trình duyệt không hỗ trợ audio HTML.
    </audio>

    <h3>Bản chép lời</h3>
    <p>
      Trước khi ký hợp đồng, cần xác nhận tổng chi phí,
      mức tiền cọc và điều kiện hoàn lại cọc...
    </p>
  </section>
</main>
```

**Giải thích:** Video A gần đầu trang nhưng người dùng không bắt buộc xem, vì vậy `poster + preload="none" + controls` là lựa chọn tiết kiệm và rõ ràng. Nếu thử nghiệm cho thấy độ trễ khi nhấn Phát quá lớn và phần lớn người dùng thực sự xem video, có thể cân nhắc `preload="metadata"`. Video B ở cuối trang dài hơn nên `none` là điểm xuất phát hợp lý. Audio C không nhận `poster`; ảnh bìa dùng `img` và `alt=""` vì trong ví dụ ảnh chỉ là trang trí cạnh tiêu đề đã đầy đủ. Một bản chép lời **thực tế** phải bao quát nội dung của bản ghi; đoạn ngắn trên chỉ minh họa cách đặt khu vực bản chép lời.

Vì mỗi trình duyệt có quyền tối ưu tải, ảnh poster có request riêng, cache có thể làm sai lệch quan sát và `autoplay` có thể thay đổi hành vi, các lựa chọn `preload` không phải giới hạn byte cứng.

### Tự kiểm chứng

1. Lưu mã trong một tài liệu có `<!doctype html>`, `html lang="vi"`, `head` và `body`; đảm bảo URL media và poster tồn tại khi thử thực tế.
2. Bật Network throttling, tắt cache rồi tải trang nhưng chưa nhấn Phát. Ghi nhận request của hai poster, video và audio.
3. Nhấn Phát Video A, đo độ trễ trước khi phát; thử đổi `preload="metadata"` và so sánh trong cùng điều kiện.
4. Kiểm tra Video B và Audio C có bị lấy dữ liệu không cần thiết khi người dùng chưa tương tác không, nhưng không coi một lần thử là bảo đảm cho mọi trình duyệt.
5. Chặn request video/audio, dùng bàn phím và đọc nội dung: người dùng còn biết thông tin chính hay không?
6. Tắt JavaScript rồi tải lại. Xác nhận tiêu đề, mô tả, liên kết và bộ điều khiển gốc của media vẫn có mặt theo khả năng trình duyệt.

## Ghi nhớ

- `poster` chỉ áp dụng cho `video` và giúp cung cấp **ảnh xem trước**, không phải dữ liệu video hoặc bản thay thế cho phụ đề.
- `preload` áp dụng cho cả `video` và `audio` với `none`, `metadata`, `auto`; đây là **gợi ý**, không phải cam kết về số request hoặc byte.
- Chọn tải trước theo **ngữ cảnh người dùng**: nhu cầu phát, vị trí trình phát, thời lượng, chi phí mạng và chất lượng trải nghiệm. Đừng tự động dùng `auto` cho mọi media hoặc gắn autoplay không cần thiết.
- `controls`, phụ đề `track`, bản chép lời và văn bản HTML có ngữ nghĩa giúp nội dung dễ tiếp cận và còn giá trị khi mạng chậm hoặc phát thất bại.
- Cần kiểm tra Network, thời gian bắt đầu phát, lỗi codec và hành vi ở thiết bị thực tế trước khi quyết định tối ưu cuối cùng.
