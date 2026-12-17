# Xử lý lỗi tải, băng thông thấp và media không thể phát

Một trang hướng dẫn HTML có thể nhúng video thao tác và đoạn âm thanh giải thích. Tuy nhiên, không phải ai cũng có kết nối ổn định, thiết bị hỗ trợ đúng định dạng hoặc quyền tự động phát media. Nếu video hiện khung đen và đứng yên, người dùng không biết đó là lỗi mạng, định dạng không được hỗ trợ hay trình duyệt đang chặn tự phát. Khi toàn bộ bài học chỉ tồn tại trong video, lỗi này còn khiến người học không tiếp cận được kiến thức.

Bài học thuộc chương **Âm thanh và video** của module **WEB_HTML**. Trọng tâm không chỉ là làm cho tệp phát được trong điều kiện lý tưởng, mà là xây dựng HTML đúng ngữ nghĩa, dễ tiếp cận và **vẫn hữu ích khi mạng chậm hoặc media không thể phát**. Ta sẽ dùng cơ chế chuẩn của `<audio>`, `<video>`, `<source>`, `<track>`, các trạng thái DOM và những phương án thay thế phù hợp.

Sau bài học, bạn có thể:

- Phân biệt lỗi mạng, lỗi đường dẫn, thiếu định dạng/codec và lỗi do chính sách tự phát.
- Cung cấp nhiều định dạng nguồn **khi phù hợp**, không nhầm đó với cơ chế dự phòng mọi lỗi.
- Theo dõi trạng thái tải/phát bằng sự kiện và API `HTMLMediaElement`.
- Giảm rủi ro trên mạng chậm bằng `preload`, kiểm soát autoplay, kích thước tệp và lựa chọn chất lượng.
- Tạo thông báo lỗi, nút thử lại và phương án xem/đọc khác không phụ thuộc hoàn toàn vào JavaScript.
- Bảo đảm transcript, phụ đề và thông tin bài học vẫn có thể tiếp cận nếu media không hoạt động.

## 1. Ba nhóm sự cố thường bị nhầm lẫn

| Nhóm sự cố | Biểu hiện | Ví dụ nguyên nhân | Hướng xử lý chính |
| --- | --- | --- | --- |
| **Không tải được** | Trình duyệt không lấy được tệp hoặc tải bị gián đoạn. | URL sai, HTTP 404/403/500, mất mạng, máy chủ chậm, chính sách chặn. | Kiểm tra URL/Network, máy chủ và phương án thử lại. |
| **Tải được nhưng không giải mã/phát được** | Có phản hồi mạng nhưng phát lỗi hoặc không bắt đầu. | Container/codec không được hỗ trợ, tệp hỏng, metadata bất thường. | Dùng định dạng tương thích và tệp dự phòng đúng codec. |
| **Phát bị từ chối hoặc bị gián đoạn** | Media có thể phát thủ công nhưng lệnh `play()` thất bại, hoặc đang phát thì dừng. | Chính sách autoplay, thay đổi thiết bị/phần mềm, mất đủ dữ liệu đệm. | Dùng `controls`, thao tác người dùng, xử lý Promise và trạng thái chờ. |

Không thể suy ra nguyên nhân chỉ từ việc “video không chạy”. Ví dụ, `waiting` không đồng nghĩa URL sai: nó có thể chỉ cho biết dữ liệu tiếp theo chưa sẵn sàng tại thời điểm đó.

Trước khi sửa mã, hãy phân biệt **“chưa bắt đầu tải”**, **“đang tải nhưng chờ dữ liệu”**, **“tệp không dùng được”** và **“trình duyệt từ chối phát tự động”**.

## 2. Mẫu HTML tối thiểu có đường thoát khi video lỗi

Video cơ bản:

```html
<video
  controls
  preload="metadata"
  poster="/media/anh-dai-dien-bai-1.jpg"
  width="960"
  height="540"
>
  <source src="/media/bai-1.mp4" type="video/mp4">
  Trình duyệt của bạn không hỗ trợ phần tử video.
</video>
```

Các thành phần:

- `controls`: hiển thị bộ điều khiển phát chuẩn của trình duyệt, có thể hoạt động mà không cần JavaScript của trang.
- `preload="metadata"`: gợi ý chỉ chuẩn bị dữ liệu cần thiết như thời lượng/kích thước ban đầu, không chủ động yêu cầu tải hết video.
- `poster`: ảnh đại diện trước khi video hiển thị khung phát; không phải cơ chế sửa lỗi video.
- `width`/`height`: khai báo kích thước/tỷ lệ vùng video để giảm dịch chuyển bố cục.
- `<source>`: khai báo nguồn và gợi ý kiểu media.
- Văn bản trong `<video>`: nội dung fallback dành cho môi trường **không hỗ trợ phần tử video**, không phải thông báo bảo đảm xuất hiện khi URL video tải lỗi.

**Điểm quan trọng:** Khi trình duyệt hiểu `<video>` nhưng tệp `bai-1.mp4` trả 404, nó thường **không hiển thị văn bản nằm giữa `<video>` và `</video>` như một cảnh báo lỗi**. Do đó, nên có liên kết và nội dung thay thế **bên ngoài video**.

```html
<section aria-labelledby="tieu-de-video">
  <h2 id="tieu-de-video">Thao tác tạo tài liệu HTML</h2>

  <video controls preload="metadata"
         poster="/media/anh-dai-dien-bai-1.jpg"
         width="960" height="540">
    <source src="/media/bai-1.mp4" type="video/mp4">
    Trình duyệt không hỗ trợ video HTML.
  </video>

  <p>
    Không xem được video?
    <a href="/tai-lieu/huong-dan-tao-html.html">
      Đọc hướng dẫn từng bước bằng văn bản
    </a>.
  </p>
</section>
```

Nếu tài liệu bằng văn bản chứa đủ thao tác trọng yếu, bài học vẫn hữu ích khi media lỗi và người dùng không cần chờ một script tự tìm cách khôi phục.

## 3. Mẫu âm thanh có cùng nguyên tắc dự phòng

Với âm thanh, dùng `<audio>` cùng `controls`:

```html
<section aria-labelledby="tieu-de-am-thanh">
  <h2 id="tieu-de-am-thanh">Giới thiệu cấu trúc DOM</h2>

  <audio controls preload="metadata">
    <source src="/media/gioi-thieu.mp3" type="audio/mpeg">
    Trình duyệt không hỗ trợ phần tử audio.
  </audio>

  <p>
    <a href="/tai-lieu/ban-chep-noi-dung.html">
      Đọc bản chép lời của đoạn âm thanh
    </a>.
  </p>
</section>
```

Bản chép lời (*transcript*) rất hữu ích cho người không thể nghe âm thanh, người đang ở nơi không tiện bật tiếng và người có mạng hạn chế. Khi âm thanh chứa thông tin thiết yếu, **transcript cần truyền tải nội dung có ý nghĩa**, không chỉ ghi “Người dẫn chương trình nói về HTML”.

Không mặc định yêu cầu mọi người nghe/tải tệp âm thanh trước khi có thể đọc phần kiến thức cơ bản.

## 4. Container, codec và định dạng được hỗ trợ

Tên tệp như `.mp4` hoặc `.webm` chưa nói đủ nội dung bên trong. Cần phân biệt:

- **Container**: cấu trúc đóng gói các luồng media, ví dụ MP4 hoặc WebM.
- **Codec**: phương pháp mã hóa/giải mã video hoặc âm thanh bên trong, ví dụ H.264, VP9, AV1, AAC hoặc Opus.
- **Kiểu MIME**: nhãn loại tài nguyên, ví dụ `video/mp4`, `video/webm`, `audio/mpeg`.

Một tệp có container MP4 vẫn có thể dùng codec mà trình duyệt/thiết bị không giải mã được. Vì vậy, chỉ kiểm tra đuôi `.mp4` là chưa đủ.

| Ví dụ dạng tệp | Nội dung thường gặp | Cân nhắc |
| --- | --- | --- |
| MP4 chứa H.264 và AAC | Video/âm thanh tương thích rộng trong nhiều môi trường. | Vẫn phải kiểm tra codec thực tế và thiết bị mục tiêu. |
| WebM chứa VP9 và Opus | Tùy chọn hiệu quả cho web trong nhiều trình duyệt. | Không phải thiết bị nào cũng hỗ trợ mọi tổ hợp. |
| MP4 hoặc WebM chứa AV1 | Có thể tiết kiệm băng thông ở chất lượng tương đương trong một số trường hợp. | Cần kiểm tra hiệu năng giải mã trên thiết bị cũ. |
| MP3 | Âm thanh phát phổ biến. | Không cung cấp hình ảnh hay phụ đề đồng bộ. |
| Ogg/Vorbis hoặc Ogg/Opus | Một số lựa chọn âm thanh web. | Mức hỗ trợ phụ thuộc trình duyệt và môi trường. |

Đối với tệp minh họa, hãy đảm bảo **nhãn MIME đúng với nội dung đã xuất**. Đổi tên `bai.mp4` thành `bai.webm` không chuyển đổi container hoặc codec.

### Nhiều `<source>` để chọn định dạng

```html
<video controls preload="metadata" width="960" height="540">
  <source src="/media/bai-1.webm" type="video/webm">
  <source src="/media/bai-1.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ phần tử video.
</video>
```

Trình duyệt có thể xét các nguồn theo thứ tự và chọn nguồn có định dạng mà nó cho là phát được. Nếu môi trường không hỗ trợ WebM nhưng hỗ trợ MP4 phù hợp, nguồn MP4 có thể được chọn.

**Giới hạn rất quan trọng:** Các `<source>` chủ yếu hỗ trợ **lựa chọn nguồn dựa trên khả năng hỗ trợ định dạng**; chúng không bảo đảm trình duyệt tự thử mọi tệp còn lại khi nguồn đã chọn trả lỗi HTTP, bị cắt giữa chừng hoặc có dữ liệu hỏng. Phương án dự phòng lỗi mạng cần được thiết kế riêng.

Có thể thêm tham số codec vào `type` khi biết **chính xác** tệp đã mã hóa bằng codec gì, ví dụ `type='video/mp4; codecs="avc1.42E01E, mp4a.40.2"'`. Không sao chép nhãn codec chỉ để “tăng tương thích”; khai báo không khớp tệp thực có thể làm việc lựa chọn nguồn sai.

## 5. `<source>` không phải bộ chuyển chất lượng tự động

Giả sử có hai bản video:

```text
/media/bai-1-360p.mp4  → bản nhẹ
/media/bai-1-1080p.mp4 → bản nét hơn
```

Đoạn HTML sau **không phải** cơ chế tự chọn bản phù hợp băng thông:

```html
<video controls>
  <source src="/media/bai-1-1080p.mp4" type="video/mp4">
  <source src="/media/bai-1-360p.mp4" type="video/mp4">
</video>
```

Nếu nguồn MP4 đầu tiên được đánh giá là phát được, trình duyệt có thể dùng nó; việc có nguồn MP4 thứ hai không có nghĩa trình duyệt sẽ tự phân tích tốc độ mạng để chuyển sang 360p.

Để hỗ trợ mạng thấp, bạn cần lựa chọn có chủ đích:

1. Cung cấp một phiên bản mặc định đủ nhẹ và chất lượng chấp nhận được.
2. Cho người dùng **chọn bản nhẹ hơn** khi phù hợp.
3. Với sản phẩm có yêu cầu cao, dùng giải pháp streaming thích ứng thực sự (*adaptive bitrate streaming*) và kiểm thử trình duyệt.

## 6. Băng thông thấp: chọn kích thước và chất lượng hợp lý

Khi mạng chậm, một tệp video lớn có thể tải rất lâu hoặc phát ngắt quãng. Các quyết định trước khi đưa tệp lên máy chủ thường quan trọng hơn việc thêm JavaScript.

| Quyết định | Tác dụng | Lưu ý |
| --- | --- | --- |
| Giảm độ phân giải video khi nội dung cho phép | Giảm dữ liệu cần tải. | Video hướng dẫn chữ nhỏ có thể cần độ nét cao hơn video phỏng vấn. |
| Chọn bitrate phù hợp | Giảm lượng dữ liệu theo thời gian. | Bitrate quá thấp làm chữ và chi tiết chuyển động khó đọc. |
| Chọn codec phù hợp | Có thể giảm dung lượng ở chất lượng chấp nhận được. | Thiết bị cũ có thể giải mã chậm hoặc không hỗ trợ. |
| Cắt bỏ phần thừa | Giảm thời lượng và dung lượng. | Không xóa thông tin học tập quan trọng. |
| Cung cấp transcript | Người học đọc được nội dung mà không tải video. | Transcript phải có nội dung thực, dễ điều hướng. |
| Tránh autoplay | Không bắt đầu tải/phát âm thanh, hình ảnh theo cách gây bất ngờ. | Một số trình duyệt vẫn có thể yêu cầu metadata hoặc dữ liệu theo chính sách riêng. |
| Dùng `preload` hợp lý | Gợi ý lượng dữ liệu cần chuẩn bị trước khi người dùng phát. | Đây là gợi ý, không phải giới hạn băng thông cứng. |

Ví dụ video hướng dẫn đoạn mã nhiều chữ có thể cần giữ nét ở màn hình nhỏ; không nên mặc định xuất bản 240p nếu học viên không đọc được nội dung. Thay vì bắt người học phải xem chữ qua video, hãy đưa **đoạn mã và hướng dẫn quan trọng ở dạng HTML** ngay trong bài.

### Lựa chọn bản nhẹ dễ tìm

Một phương án đơn giản không cần trình phát tùy biến là cho người dùng mở trực tiếp bản nhẹ:

```html
<h2>Video: Tạo biểu mẫu HTML</h2>

<video controls preload="metadata" width="960" height="540">
  <source src="/media/tao-bieu-mau-720p.mp4" type="video/mp4">
  Trình duyệt không hỗ trợ video HTML.
</video>

<p>
  Mạng chậm?
  <a href="/media/tao-bieu-mau-360p.mp4">
    Mở bản video dung lượng thấp (360p)
  </a>.
</p>
<p>
  <a href="/tai-lieu/tao-bieu-mau.html">
    Đọc các bước thực hành bằng văn bản
  </a>.
</p>
```

Liên kết bản nhẹ có thể mở trình phát video của trình duyệt hoặc được tải xuống tùy cài đặt và phản hồi máy chủ. Hãy ghi nhãn phù hợp với hành vi thực tế; không hứa “tải xuống” nếu chưa cấu hình.

Nếu bạn xây dựng nút chọn chất lượng ngay trong trình phát, phải quản lý nguồn, vị trí đang phát, thao tác tạm dừng, phụ đề và thông báo trạng thái. Đây là chức năng ứng dụng, không xuất hiện tự động chỉ nhờ nhiều `<source>`.

## 7. `preload`: gợi ý tải trước chứ không phải bảo đảm

Thuộc tính `preload` được dùng trên `<audio>` và `<video>`. Ba giá trị phổ biến:

| Giá trị | Ý định của tác giả | Khi nào cân nhắc |
| --- | --- | --- |
| `none` | Gợi ý không chủ động nạp media trước khi người dùng cần. | Nhiều video trong một bài dài, ưu tiên tiết kiệm dữ liệu. |
| `metadata` | Gợi ý chỉ lấy dữ liệu phục vụ metadata như thời lượng và kích thước. | Video minh họa người dùng tự quyết định có xem hay không. |
| `auto` | Cho phép trình duyệt chủ động nạp dữ liệu ở mức nó lựa chọn. | Media gần như chắc chắn sẽ được phát và băng thông đã được đánh giá. |

Ví dụ:

```html
<video controls preload="none"
       poster="/media/anh-minh-hoa.jpg"
       width="960" height="540">
  <source src="/media/huong-dan.mp4" type="video/mp4">
</video>
```

Điều cần nhớ:

- `preload` là **gợi ý**; trình duyệt có thể áp dụng chính sách riêng theo chế độ tiết kiệm dữ liệu, kết nối và hệ điều hành.
- `preload="metadata"` vẫn có thể phát sinh yêu cầu mạng; tùy tệp và cách đóng gói, việc lấy metadata có thể cần nhiều dữ liệu hơn bạn dự đoán.
- Nếu cùng phần tử có `autoplay`, ưu tiên tự phát có thể khiến hành vi nạp dữ liệu không còn giống `preload` dự định.
- `poster` không thay cho video, nhưng giúp phần tử có trạng thái trực quan trước khi phát. Hình poster cũng là tài nguyên cần tải; nên tối ưu kích thước và cung cấp nội dung văn bản ngoài video.
- Đừng dùng `preload="none"` rồi kỳ vọng `duration` luôn có giá trị ngay từ lúc trang mở.

Khi có nhiều video phía dưới trang, cân nhắc `preload="none"`, đặt kích thước và cung cấp liên kết đến bản mô tả để tránh người dùng phải tải hàng loạt tệp media ngoài ý muốn.

## 8. Autoplay bị chặn không có nghĩa tệp bị lỗi

Trình duyệt hiện đại thường hạn chế **tự động phát media có âm thanh**. Lệnh `play()` từ JavaScript có thể bị từ chối khi chưa có tương tác của người dùng.

Ví dụ:

```html
<video id="video-gioi-thieu" controls
       src="/media/gioi-thieu.mp4"
       width="960" height="540"></video>

<button id="nut-phat" type="button">Phát video</button>

<p id="trang-thai-phat" role="status"></p>

<script>
  const video = document.querySelector("#video-gioi-thieu");
  const nutPhat = document.querySelector("#nut-phat");
  const thongBao = document.querySelector("#trang-thai-phat");

  nutPhat.addEventListener("click", async () => {
    try {
      await video.play();
      thongBao.textContent = "Video đang được phát.";
    } catch (error) {
      if (error.name === "NotAllowedError") {
        thongBao.textContent =
          "Trình duyệt không cho phép tự phát. Hãy dùng nút Play của video.";
      } else {
        thongBao.textContent =
          "Không thể bắt đầu phát. Hãy kiểm tra nguồn hoặc thử lại.";
      }
    }
  });
</script>
```

Ở đây, việc phát bắt đầu sau thao tác nhấn nút của người dùng; nhiều trình duyệt cho phép trường hợp này, nhưng việc phát vẫn có thể thất bại vì những lý do khác. `video.play()` trả Promise trên các trình duyệt hiện đại; **phải xử lý việc Promise bị từ chối** nếu ứng dụng chủ động gọi API này.

### `muted` và `playsinline`

Đối với video trang trí không chứa thông tin bắt buộc, một số giao diện dùng:

```html
<video autoplay muted playsinline loop
       poster="/media/anh-nen.jpg"
       width="960" height="540">
  <source src="/media/nen-dong.mp4" type="video/mp4">
</video>
```

`muted` khiến video bắt đầu không có tiếng, `playsinline` gợi ý phát trong vùng hiển thị thay vì chế độ toàn màn hình trên các môi trường có chính sách liên quan. Điều này **có thể** giúp đáp ứng điều kiện autoplay ở một số trình duyệt, nhưng không bảo đảm mọi trình duyệt sẽ tự phát. Vì autoplay làm tăng dữ liệu và chuyển động không mong muốn, hãy chỉ dùng khi có lý do thiết kế rõ ràng, chú ý người dùng nhạy cảm với chuyển động và cung cấp cách dừng khi cần.

Đối với **video bài học chứa thông tin**, cách an toàn thường là có `controls`, không tự phát và để người học lựa chọn thời điểm xem.

## 9. Trạng thái tải/phát của `HTMLMediaElement`

`<audio>` và `<video>` đều cung cấp API `HTMLMediaElement`. Một số thuộc tính giúp chẩn đoán:

| Thuộc tính | Ý nghĩa | Điều không nên suy diễn |
| --- | --- | --- |
| `networkState` | Trạng thái hoạt động của việc tìm/tải nguồn. | Không trực tiếp đo tốc độ Internet. |
| `readyState` | Mức dữ liệu media sẵn sàng cho việc phát. | Không bảo đảm phát hết video mà không bị chờ. |
| `paused` | Media đang ở trạng thái tạm dừng hay không. | Không kết luận vì sao bị tạm dừng. |
| `currentTime` | Vị trí phát hiện tại, tính bằng giây. | Không phải số giây dữ liệu đã tải. |
| `duration` | Thời lượng nếu biết; có thể chưa xác định. | Không luôn có giá trị ngay lúc trang mở. |
| `error` | Một đối tượng `MediaError` khi phần tử gặp lỗi liên quan tài nguyên media. | Không biểu diễn mọi nguyên nhân thất bại của lệnh `play()`. |
| `buffered` | Các khoảng thời gian media mà trình duyệt có dữ liệu đệm. | Không đồng nghĩa mọi dữ liệu đó đều phát trơn tru trong mọi tình huống. |

Các giá trị `networkState` của phần tử media:

| Hằng số | Giá trị | Ý nghĩa khái quát |
| --- | --- | --- |
| `NETWORK_EMPTY` | 0 | Chưa có tài nguyên được thiết lập hoặc trạng thái rỗng. |
| `NETWORK_IDLE` | 1 | Chưa chủ động sử dụng mạng ở thời điểm hiện tại. |
| `NETWORK_LOADING` | 2 | Đang tìm hoặc tải dữ liệu media. |
| `NETWORK_NO_SOURCE` | 3 | Không tìm được nguồn media thích hợp. |

Các giá trị `readyState`:

| Hằng số | Giá trị | Khả năng sẵn sàng |
| --- | --- | --- |
| `HAVE_NOTHING` | 0 | Chưa có thông tin media. |
| `HAVE_METADATA` | 1 | Có metadata, nhưng chưa đủ dữ liệu để phát frame hiện tại. |
| `HAVE_CURRENT_DATA` | 2 | Có dữ liệu cho vị trí phát hiện tại. |
| `HAVE_FUTURE_DATA` | 3 | Có dữ liệu cho vị trí hiện tại và một phần phía trước. |
| `HAVE_ENOUGH_DATA` | 4 | Trình duyệt ước lượng đủ dữ liệu để phát tiếp không gián đoạn trong điều kiện hiện tại. |

`HAVE_ENOUGH_DATA` là **ước lượng thời điểm đó**, không phải cam kết sẽ không bao giờ bị buffer. `NETWORK_IDLE` cũng không có nghĩa kết nối Internet bị hỏng.

Ví dụ xem thông tin trong Developer Tools:

```javascript
const media = document.querySelector("video");

console.table({
  networkState: media.networkState,
  readyState: media.readyState,
  paused: media.paused,
  currentTime: media.currentTime,
  duration: media.duration,
  currentSrc: media.currentSrc,
  errorCode: media.error?.code ?? null
});
```

`currentSrc` cho biết URL media được chọn. Nó có thể khác với `src` viết trên phần tử nếu dùng nhiều `<source>`.

## 10. Các sự kiện quan trọng để nhận biết tình trạng media

Một số sự kiện của media thường gặp:

| Sự kiện | Khi nào xảy ra | Ứng dụng nên làm gì? |
| --- | --- | --- |
| `loadstart` | Trình duyệt bắt đầu quá trình tải nguồn. | Có thể hiển thị trạng thái đang chuẩn bị. |
| `loadedmetadata` | Metadata có sẵn. | Có thể cập nhật thời lượng, kích thước video. |
| `canplay` | Có thể bắt đầu phát, nhưng chưa chắc phát hết không gián đoạn. | Bỏ thông báo “đang chuẩn bị” nếu phù hợp. |
| `playing` | Việc phát đã bắt đầu/tiếp tục. | Xóa thông báo chờ kéo dài. |
| `waiting` | Phát cần chờ vì thiếu dữ liệu cho bước tiếp. | Hiển thị “Đang chờ dữ liệu…” nếu kéo dài; đừng thông báo hỏng ngay. |
| `stalled` | Trình duyệt không nhận thêm dữ liệu như mong đợi trong lúc tải. | Ghi nhận khả năng mạng chậm; chưa kết luận lỗi vĩnh viễn. |
| `suspend` | Việc tải dữ liệu tạm ngưng theo quyết định của trình duyệt. | Không tự coi là lỗi. |
| `error` | Phần tử báo lỗi tài nguyên hoặc giải mã/phát. | Đọc `media.error` và cung cấp đường thoát. |
| `ended` | Phát đến cuối media. | Có thể báo hoàn tất. |

Cùng một tình huống mạng yếu có thể làm nhiều sự kiện phát sinh theo các chu kỳ khác nhau. Hãy xây dựng giao diện **theo trạng thái có ý nghĩa cho người dùng** thay vì hiện mọi sự kiện kỹ thuật thành cảnh báo liên tục.

Ví dụ `waiting` xuất hiện ngắn rồi `playing` tiếp tục là tình huống có thể hồi phục. Nên báo “Đang tải thêm dữ liệu” hơn là “Video bị hỏng”.

## 11. `MediaError` và các mã lỗi phổ biến

Khi phần tử media gặp lỗi liên quan tài nguyên, `media.error` có thể chứa đối tượng `MediaError` với `code`.

| Hằng số | Mã | Ý nghĩa khái quát |
| --- | --- | --- |
| `MEDIA_ERR_ABORTED` | 1 | Người dùng hoặc tác nhân thích hợp đã dừng việc lấy media. |
| `MEDIA_ERR_NETWORK` | 2 | Lỗi mạng xảy ra trong quá trình tải tài nguyên. |
| `MEDIA_ERR_DECODE` | 3 | Tài nguyên đã được nhận nhưng việc giải mã hoặc xử lý media gặp lỗi. |
| `MEDIA_ERR_SRC_NOT_SUPPORTED` | 4 | Không có nguồn phù hợp hoặc không thể sử dụng nguồn được chỉ định. |

Lưu ý: **mã lỗi chưa xác định nguyên nhân gốc đầy đủ**. Mã 4 có thể liên quan định dạng, codec, URL, phản hồi máy chủ hoặc cách chọn nguồn. Hãy kết hợp với thông tin trong Network, Console và kiểm tra tệp thực.

Ví dụ chẩn đoán đơn giản:

```javascript
const video = document.querySelector("#video-bai-hoc");

video.addEventListener("error", () => {
  const code = video.error?.code;

  if (code === MediaError.MEDIA_ERR_NETWORK) {
    console.warn("Có thể lỗi mạng khi tải media.");
  } else if (code === MediaError.MEDIA_ERR_DECODE) {
    console.warn("Không giải mã được media.");
  } else if (code === MediaError.MEDIA_ERR_SRC_NOT_SUPPORTED) {
    console.warn("Không tìm được nguồn media có thể sử dụng.");
  } else {
    console.warn("Media gặp lỗi hoặc không có mã lỗi cụ thể.");
  }
});
```

Đây là **log để hỗ trợ chẩn đoán**, không phải giải pháp giao diện đầy đủ. Người dùng cần được thông báo bằng ngôn ngữ dễ hiểu cùng hành động tiếp theo.

## 12. Mẫu giao diện: thông báo lỗi, thử lại và liên kết thay thế

Một mẫu dự phòng tốt có **ba lớp**:

1. **HTML tĩnh**: tiêu đề, mô tả, media có `controls` và liên kết tới nội dung thay thế luôn tồn tại.
2. **JavaScript bổ sung**: phản hồi khi media bị lỗi/chờ, cho phép thử tải lại.
3. **Nội dung học tập không phụ thuộc media**: transcript, hướng dẫn thao tác hoặc tóm tắt có đủ thông tin.

Ví dụ:

```html
<section aria-labelledby="tieu-de-bai-2">
  <h2 id="tieu-de-bai-2">Video: Tạo liên kết trong HTML</h2>

  <video id="video-bai-hoc"
         controls preload="metadata"
         poster="/media/lien-ket-poster.jpg"
         width="960" height="540">
    <source src="/media/lien-ket.webm" type="video/webm">
    <source src="/media/lien-ket.mp4" type="video/mp4">
    Trình duyệt không hỗ trợ phần tử video.
  </video>

  <p id="thong-bao-media" role="status"></p>

  <button id="thu-lai-media" type="button" hidden>
    Thử tải lại video
  </button>

  <p>
    Nếu không xem được video,
    <a href="/tai-lieu/cach-tao-lien-ket.html">
      đọc hướng dẫn tạo liên kết bằng văn bản
    </a>.
  </p>
</section>

<script>
  const player = document.querySelector("#video-bai-hoc");
  const status = document.querySelector("#thong-bao-media");
  const retry = document.querySelector("#thu-lai-media");

  player.addEventListener("waiting", () => {
    status.textContent = "Đang chờ thêm dữ liệu video…";
  });

  player.addEventListener("playing", () => {
    status.textContent = "";
    retry.hidden = true;
  });

  player.addEventListener("error", () => {
    status.textContent =
      "Không phát được video. Bạn có thể thử lại hoặc đọc bản hướng dẫn.";
    retry.hidden = false;
  });

  retry.addEventListener("click", () => {
    retry.hidden = true;
    status.textContent = "Đang thử tải lại video…";
    player.load();
    // Không tự gọi play(); người dùng dùng điều khiển để phát.
  });
</script>
```

Giải thích:

- `role="status"` cho phép công nghệ hỗ trợ được thông báo khi nội dung trạng thái được cập nhật; nên tránh cập nhật lặp liên tục để không gây nhiễu.
- Nút thử lại chỉ hiện khi có `error`. `load()` bắt đầu lại thuật toán chọn/tải nguồn với cấu hình hiện tại, **không bảo đảm sửa được lỗi mạng hoặc codec**.
- Sau khi thử lại, người dùng tự quyết định phát qua `controls`, tránh lỗi autoplay ngoài dự kiến.
- Đường dẫn tới hướng dẫn bằng văn bản nằm **ngoài `<video>` và ngoài script**, nên luôn có mặt dù JavaScript thất bại.
- Trên trình duyệt có cơ chế chờ khác nhau, giao diện nên thử nghiệm thêm các sự kiện `canplay`, `stalled` và khả năng hiển thị nút retry.

Không bắt người dùng phải thử vô hạn lần. Khi lỗi lặp, hãy giữ đường dẫn sang tài liệu khác và có thể cung cấp lựa chọn liên hệ hỗ trợ.

### Không dùng `innerHTML` cho thông điệp lấy từ nguồn ngoài

Nếu lời nhắn lỗi hoặc tên tệp do ứng dụng đưa về, chèn vào DOM bằng `textContent` khi đó chỉ là văn bản. Đưa chuỗi không đáng tin vào `innerHTML` có thể khiến trình duyệt phân tích nó như markup không mong muốn. Điều này đặc biệt quan trọng khi thông điệp chứa đường dẫn do người dùng nhập.

## 13. Những lưu ý về máy chủ và đường dẫn

Nhiều sự cố phát thực chất nằm ngoài cú pháp `<video>`.

**Kiểm tra URL:** Đường dẫn tương đối như `src="media/bai.mp4"` được phân giải dựa vào URL cơ sở của trang, có thể bị `<base href>` thay đổi. Dùng Developer Tools để xem `media.currentSrc` hoặc `media.src` cùng URL yêu cầu thực tế.

**Kiểm tra phản hồi HTTP:** Lỗi 404 nghĩa là tài nguyên không được tìm thấy; 403 có thể là không được phép; lỗi 5xx có thể đến từ máy chủ. Một trang HTML hiện thị bình thường không chứng minh endpoint media hoạt động.

**Đúng kiểu nội dung:** Máy chủ nên trả `Content-Type` phù hợp, chẳng hạn `video/mp4`, `video/webm` hoặc `audio/mpeg`, và phục vụ đúng byte của tệp đã mã hóa.

**Hỗ trợ yêu cầu theo khoảng byte:** Nhiều trình duyệt và trình phát cần cơ chế lấy từng phần dữ liệu để bắt đầu phát hoặc tua đến vị trí khác. Máy chủ/CDN nên xử lý yêu cầu HTTP `Range` hợp lý và có thể trả `206 Partial Content` khi yêu cầu khoảng hợp lệ. Không phải mọi media đều buộc dùng `206` cho mọi yêu cầu; hãy quan sát những gì trình duyệt thực sự gửi.

**Bố trí metadata trong tệp:** Với một số tệp MP4, đặt metadata cần thiết gần đầu tệp (thường gọi là cấu hình *fast start*) có thể giúp bắt đầu phát sớm hơn khi tải tiến dần. Đây là công việc ở bước đóng gói/xuất media, không sửa bằng thuộc tính HTML.

**CORS và chính sách bảo mật:** Media ở nguồn khác có thể phát trong một số trường hợp mà không cần trang bật CORS; tuy nhiên việc đọc dữ liệu qua JavaScript, xử lý đồ họa/canvas, một số track hoặc các chính sách `crossorigin` và CSP có thể đặt yêu cầu bổ sung. Không nên mặc định mọi lỗi media từ miền khác đều là CORS. Kiểm tra Console và response header để phân biệt.

## 14. Phát thích ứng: khác với danh sách `<source>`

Khi người dùng đi qua nhiều mạng có tốc độ thay đổi, một hệ thống lớn có thể cần **adaptive bitrate streaming (ABR)**: cùng nội dung được chia thành các đoạn nhỏ ở nhiều mức chất lượng; trình phát theo dõi bộ đệm và điều kiện thực tế để lựa chọn mức bitrate.

Hai công nghệ thường gặp:

- **HLS**: sử dụng playlist để mô tả các phiên bản và phân đoạn media; trình duyệt/thiết bị có mức hỗ trợ phát trực tiếp khác nhau.
- **MPEG-DASH**: dùng manifest để mô tả các phiên bản/phân đoạn; trên nhiều trình duyệt cần trình phát JavaScript sử dụng các API phù hợp, chẳng hạn Media Source Extensions.

Cấu trúc cơ chế:

```text
Media gốc
  ├── Phiên bản bitrate thấp ── các phân đoạn
  ├── Phiên bản bitrate trung bình ── các phân đoạn
  └── Phiên bản bitrate cao ── các phân đoạn
                │
                ▼
      Manifest / playlist
                │
                ▼
    Trình phát lựa chọn chất lượng
    theo thiết bị, bộ đệm, kết nối
```

ABR không có nghĩa mọi `<video>` với ba `<source>` sẽ tự động chuyển bitrate. Muốn ABR thực sự, phải có hệ thống đóng gói media, manifest, hỗ trợ trình phát và cấu hình máy chủ phù hợp.

Đối với trang học HTML nhỏ, **một tệp MP4 tương thích, một bản nhẹ hơn tùy chọn và bản hướng dẫn bằng văn bản** có thể đáp ứng nhu cầu tốt hơn một hệ thống streaming phức tạp. Chỉ nên mở rộng khi số người dùng, thời lượng video, yêu cầu tua và điều kiện mạng cho thấy lợi ích rõ ràng.

## 15. Phụ đề, transcript và nội dung không phụ thuộc media

Khả năng tiếp cận không phải phần trang trí thêm sau khi xử lý lỗi. Nếu video không phát, người học vẫn cần tiếp cận **thông tin thiết yếu**, không chỉ nhìn thấy câu “Có lỗi xảy ra”.

### Phụ đề qua `<track>`

`<track>` giúp khai báo dữ liệu thời gian như phụ đề hoặc caption. Ví dụ tệp WebVTT:

```html
<video controls preload="metadata"
       poster="/media/bai-1-poster.jpg"
       width="960" height="540">
  <source src="/media/bai-1.mp4" type="video/mp4">
  <track
    kind="captions"
    src="/media/bai-1-vi.vtt"
    srclang="vi"
    label="Tiếng Việt"
    default
  >
  Trình duyệt không hỗ trợ phần tử video.
</video>
```

Nội dung minh họa của tệp `bai-1-vi.vtt`:

```vtt
WEBVTT

00:00:00.000 --> 00:00:03.000
[Nhạc mở đầu]
Chào mừng bạn đến với bài học HTML.

00:00:03.000 --> 00:00:06.000
Hãy mở trình soạn thảo và tạo tệp index.html.
```

Lưu ý:

- `kind="captions"` thường phù hợp cho bản chữ thể hiện lời nói **và âm thanh quan trọng**, hỗ trợ người không nghe được audio. `kind="subtitles"` thường dùng cho lời thoại được dịch hoặc diễn đạt thành ngôn ngữ phụ đề.
- `srclang="vi"` chỉ ngôn ngữ của nội dung track, còn `label` là tên hiển thị cho người dùng.
- `default` là gợi ý track ưu tiên ban đầu; người dùng vẫn có thể thay đổi theo trình duyệt.
- Phụ đề cũng là một tệp mạng: tệp `.vtt` hỏng hoặc không được tải sẽ làm phụ đề không hoạt động, dù video vẫn phát.
- Một số chính sách truy cập giữa các origin ảnh hưởng đến track phụ đề. Cần kiểm tra trường hợp media và VTT nằm trên miền khác nhau.

### Transcript có cấu trúc

Ngoài track đồng bộ, cung cấp một phần nội dung dạng HTML có heading, danh sách hoặc đoạn văn để người dùng **đọc mà không cần phát**:

```html
<section aria-labelledby="ban-chep-loi">
  <h2 id="ban-chep-loi">Bản chép lời và các bước thực hành</h2>

  <p>Trong video, giảng viên hướng dẫn tạo tệp HTML đầu tiên.</p>

  <ol>
    <li>Tạo tệp index.html.</li>
    <li>Viết doctype, html, head và body.</li>
    <li>Lưu bằng UTF-8.</li>
    <li>Mở tệp trong trình duyệt.</li>
  </ol>
</section>
```

Nếu video truyền tải thông tin bằng hình ảnh không xuất hiện trong lời nói, transcript/diễn giải cần mô tả cả **những thao tác và thông tin hình ảnh thiết yếu**. Phụ đề chỉ mô phỏng lời nói không nhất thiết đủ để người không nhìn thấy video hiểu nội dung.

Với video học thuật, có thể đưa mã ví dụ ra thành `<pre><code>` trong HTML để người học sao chép, thay vì bắt họ chụp lại từng khung hình. Nếu nội dung có chuyển động nhấp nháy hoặc tự phát, cần đánh giá yêu cầu dừng/tạm dừng và cách tránh kích thích thị giác không mong muốn.

## 16. Kịch bản kiểm tra bằng DevTools và mạng chậm

Một bài thực hành kiểm thử media nên đi từ các tình huống dễ phân biệt:

| Kịch bản | Cách thử | Điều cần xác minh |
| --- | --- | --- |
| Tải bình thường | Mở trang và phát bằng `controls`. | Video/audio phát, điều khiển và track hoạt động. |
| Không có JavaScript | Tắt script ở môi trường kiểm thử. | Bộ điều khiển gốc và liên kết transcript vẫn có. |
| Mạng chậm | Giới hạn tốc độ mạng bằng DevTools khi có thể. | Người dùng thấy trạng thái chờ hợp lý; nội dung vẫn dùng được. |
| Tệp không tồn tại | Thử một URL nguồn sai trong bản thử nghiệm. | Network báo lỗi, ứng dụng đưa thông báo và liên kết thay thế. |
| Định dạng/codec không hỗ trợ | Kiểm thử tệp và trình duyệt/thiết bị đích. | Nguồn dự phòng đúng định dạng có thể được chọn. |
| Tệp hỏng | Dùng bản tệp kiểm thử đã biết có lỗi. | `error` hoặc thông báo phù hợp; không lặp thử vô hạn. |
| Autoplay bị từ chối | Gọi `play()` ngoài thao tác người dùng nếu đang kiểm tra chính sách. | Promise bị từ chối được xử lý; không báo nhầm thành lỗi URL. |
| Phụ đề không tải | Thử đường dẫn VTT không tồn tại trong bản thử nghiệm. | Không mất toàn bộ video; transcript vẫn có. |
| Tua video | Chuyển đến mốc chưa tải xong. | Máy chủ hỗ trợ yêu cầu cần thiết; hành vi chờ được mô tả. |
| Màn hình nhỏ/bàn phím | Thu nhỏ viewport, điều hướng bằng Tab. | Điều khiển sử dụng được, nội dung không tràn khung. |

Để video không tràn bề ngang khung chứa:

```css
video,
audio {
  max-width: 100%;
}

video {
  height: auto;
}
```

Với media có `width`/`height` phản ánh tỷ lệ gốc, CSS này cho phép co nhỏ khi cần. Kiểm tra thực tế trên thiết bị mục tiêu, bởi giao diện điều khiển chuẩn có thể thay đổi giữa các trình duyệt.

### Ghi nhận sự kiện phục vụ kiểm thử

Trong Console của trang kiểm thử có `<video id="video-test">`:

```javascript
const testVideo = document.querySelector("#video-test");

for (const eventName of [
  "loadstart", "loadedmetadata", "canplay",
  "waiting", "stalled", "playing", "error", "ended"
]) {
  testVideo.addEventListener(eventName, () => {
    console.log(eventName, {
      networkState: testVideo.networkState,
      readyState: testVideo.readyState,
      errorCode: testVideo.error?.code ?? null
    });
  });
}
```

Đây là công cụ ghi log khi phát triển. Trong sản phẩm thật, không nên đọc log này thành những thông báo dày đặc cho người dùng hoặc công nghệ hỗ trợ.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao chưa tốt | Hướng khắc phục |
| --- | --- | --- |
| Chỉ viết văn bản fallback bên trong `<video>` rồi tin rằng nó hiện khi video 404. | Văn bản đó chủ yếu dành cho trình duyệt không hỗ trợ phần tử video. | Đặt thông báo/đường dẫn thay thế **bên ngoài phần tử**. |
| Xếp hai bản MP4 1080p và 360p trong hai `<source>` và tin rằng trình duyệt tự chuyển khi mạng chậm. | Danh sách nguồn không phải ABR. | Có bản nhẹ rõ ràng hoặc triển khai streaming thích ứng thật. |
| Tự động thử phát lặp đi lặp lại khi `play()` bị từ chối. | Có thể vi phạm kỳ vọng của người dùng và chính sách autoplay. | Để người dùng chủ động phát; xử lý Promise. |
| Hiện “Video hỏng” ngay khi gặp `waiting`. | `waiting` có thể là trạng thái đệm tạm thời. | Hiện “Đang chờ dữ liệu” và xóa khi `playing`. |
| Tin rằng `preload="none"` ngăn mọi yêu cầu mạng trong mọi trình duyệt. | `preload` là gợi ý, không phải cam kết tuyệt đối. | Đo Network thực tế, tối ưu tệp và số media. |
| Coi `complete` hoặc `readyState` là bằng chứng phát được toàn bộ video. | Trạng thái chỉ phản ánh dữ liệu/ước lượng lúc kiểm tra. | Thử phát/tua và quan sát lỗi thực tế. |
| Nhầm lỗi autoplay với `MEDIA_ERR_SRC_NOT_SUPPORTED`. | `play()` có thể bị từ chối mà `media.error` vẫn rỗng. | Xử lý riêng Promise `play()` và sự kiện `error`. |
| Chỉ có media, không có bản chép lời hoặc hướng dẫn. | Người dùng không nhận được nội dung khi không nghe/xem được. | Thêm transcript, phụ đề và hướng dẫn HTML. |
| Dùng video độ phân giải quá thấp cho hướng dẫn mã nguồn. | Chữ không đọc được dù video tải nhanh. | Cung cấp đoạn mã trong HTML và phiên bản chất lượng đủ rõ. |
| Chỉ cung cấp phụ đề trong tệp VTT mà không có transcript. | Khi VTT lỗi hoặc video không phát, nội dung vẫn có thể không tiếp cận được. | Có bản HTML độc lập khi phù hợp. |
| Tự thay `innerHTML` bằng thông báo lỗi từ nguồn ngoài. | Có thể đưa markup không đáng tin vào DOM. | Dùng `textContent` cho nội dung dạng văn bản. |
| Giả định URL khác origin luôn lỗi CORS. | Media có quy tắc tải đặc thù; lỗi có thể do URL, codec, CSP hoặc máy chủ. | Xem Network/Console và chính sách thực tế. |

## 18. Bài thực hành: xử lý media không phát được

Giả sử một website học HTML cung cấp các tài nguyên **giả định đã tồn tại**:

| Tài nguyên | Mục đích |
| --- | --- |
| `/media/cau-truc-dom.webm` | Video hướng dẫn định dạng WebM. |
| `/media/cau-truc-dom.mp4` | Cùng video ở MP4 tương thích với môi trường mục tiêu. |
| `/media/cau-truc-dom-360p.mp4` | Phiên bản nhẹ cho kết nối chậm. |
| `/media/cau-truc-dom-vi.vtt` | Caption tiếng Việt có lời nói và âm thanh quan trọng. |
| `/tai-lieu/cau-truc-dom.html` | Hướng dẫn và transcript bằng HTML. |
| `/media/dom-poster.jpg` | Ảnh đại diện video. |

**Bài A — Mẫu HTML có dự phòng:** Viết một `<video>` có `controls`, `preload="metadata"`, poster, hai định dạng WebM/MP4, caption tiếng Việt và một liên kết transcript nằm ngoài phần tử media.

**Bài B — Nhận diện lỗi:** Video có thể bắt đầu phát nhưng đứng chờ một lúc khi mạng bị giới hạn. Sự kiện `waiting` có đủ để kết luận video hỏng không? Nên thông báo gì?

**Bài C — Bản nhẹ:** Trang có video MP4 1080p và 360p. Vì sao đặt cả hai vào `<source>` không tự tạo ABR? Hãy đề xuất một cách để người dùng tự chọn bản nhẹ.

**Bài D — Autoplay:** JavaScript gọi `video.play()` khi tải trang và nhận `NotAllowedError`. Đây có phải lỗi 404 không? Giao diện nên xử lý thế nào?

**Bài E — Lỗi mạng:** Khi `media.error.code` là 2, nó thuộc nhóm nào? Những bước kiểm tra nào nên làm trước khi nói chắc nguyên nhân?

**Bài F — Fallback sai:** Đoạn sau có bảo đảm hiện câu “Media không thể phát” khi `src` bị 404 không? Hãy sửa theo hướng người học vẫn có nội dung để đọc.

```html
<video controls src="/media/khong-ton-tai.mp4">
  Media không thể phát.
</video>
```

Hãy thử trả lời trước khi xem phần đối chiếu.

### Đáp án tự đối chiếu

**Bài A:**

```html
<h2>Video: Cấu trúc DOM</h2>

<video controls preload="metadata"
       poster="/media/dom-poster.jpg"
       width="960" height="540">
  <source src="/media/cau-truc-dom.webm" type="video/webm">
  <source src="/media/cau-truc-dom.mp4" type="video/mp4">
  <track kind="captions"
         src="/media/cau-truc-dom-vi.vtt"
         srclang="vi"
         label="Tiếng Việt"
         default>
  Trình duyệt không hỗ trợ phần tử video.
</video>

<p>
  <a href="/tai-lieu/cau-truc-dom.html">
    Đọc transcript và hướng dẫn DOM bằng văn bản
  </a>.
</p>
```

**Bài B:** `waiting` có thể chỉ là thiếu dữ liệu tạm thời. Thông báo phù hợp là “Đang chờ thêm dữ liệu…”. Nếu `playing` tiếp tục, xóa thông báo chờ; chỉ báo lỗi rõ ràng khi có tín hiệu đáng tin như `error` hoặc timeout được thiết kế cẩn trọng cho sản phẩm.

**Bài C:** Hai `<source>` được dùng để lựa chọn nguồn/định dạng, không tự theo dõi bitrate để chuyển giữa hai bản MP4. Một giải pháp là giữ bản 720p hoặc bản nhẹ làm mặc định và đặt liên kết “Mở bản dung lượng thấp (360p)” bên ngoài video. Với chuyển bitrate tự động, cần ABR.

**Bài D:** `NotAllowedError` thường gắn với việc phát không được phép theo chính sách trình duyệt hoặc quyền liên quan, không chứng minh HTTP 404. Hiển thị điều khiển phát và cho người dùng thao tác; bắt lỗi Promise từ `play()` để không bỏ qua lỗi.

**Bài E:** Mã 2 tương ứng `MEDIA_ERR_NETWORK`. Kiểm tra Network, URL, trạng thái HTTP, thời điểm mất kết nối, điều kiện máy chủ và trình duyệt; không vội kết luận “Wi-Fi người dùng hỏng” chỉ từ mã lỗi.

**Bài F:** Không. Văn bản giữa `<video>` và `</video>` thường không xuất hiện chỉ vì URL media bị lỗi. Đặt liên kết ngoài:

```html
<video controls src="/media/khong-ton-tai.mp4"
       width="960" height="540">
  Trình duyệt không hỗ trợ phần tử video.
</video>
<p>
  Không xem được video?
  <a href="/tai-lieu/cau-truc-dom.html">
    Đọc hướng dẫn và transcript bằng văn bản
  </a>.
</p>
```

Nếu cần thông báo lỗi động, bổ sung bộ lắng nghe `error` và nút thử lại như ví dụ trước; đường dẫn văn bản vẫn phải tồn tại ngay cả khi script không chạy.

## 19. Checklist trước khi xuất bản

- `<audio>`/`<video>` có `controls` khi người dùng cần chủ động phát/tạm dừng/tua?
- URL thực tế của media có tồn tại, phản hồi HTTP đúng và loại tài nguyên/codec được kiểm tra trên thiết bị mục tiêu?
- Nếu có nhiều `<source>`, mỗi tệp có thực sự khác định dạng hoặc có lý do chọn nguồn, và `type` có đúng?
- Đã phân biệt lựa chọn định dạng với **dự phòng lỗi mạng** và với **ABR**?
- `preload`, kích thước video, poster và lượng media ban đầu có phù hợp với mạng chậm?
- Có tránh autoplay không cần thiết; `play()` do JavaScript gọi có xử lý Promise bị từ chối?
- Khi `waiting`/`stalled` xuất hiện, thông báo có cho biết đang chờ chứ không kết luận media hỏng quá sớm?
- Khi `error` xảy ra, người dùng có hiểu rằng họ có thể thử lại hoặc chuyển sang cách đọc khác?
- Media quan trọng có caption/phụ đề thích hợp và transcript hoặc hướng dẫn HTML độc lập?
- Phụ đề `.vtt`, đường dẫn thay thế và giao diện điều khiển có được kiểm tra bằng bàn phím và công nghệ hỗ trợ?
- Các tệp trên máy chủ/CDN có MIME type phù hợp; thao tác tua và Range hoạt động ở môi trường sản xuất?
- Đã thử trên màn hình nhỏ, mạng bị giới hạn, JavaScript lỗi, URL nguồn lỗi và codec không hỗ trợ?
- Toàn bộ nội dung cốt lõi có còn hiểu được dù media không tải được hay không?

**Ghi nhớ:** Xử lý media bền vững bắt đầu bằng **HTML có điều khiển chuẩn và nội dung thay thế luôn sẵn có**. `<source>` giúp lựa chọn định dạng, `preload` gợi ý chiến lược tải, sự kiện và `MediaError` hỗ trợ chẩn đoán, nhưng không cơ chế nào tự sửa được mọi lỗi mạng hay codec. Với băng thông thấp, cần kết hợp tệp hợp lý, lựa chọn bản nhẹ hoặc streaming thích ứng thực sự; với khả năng tiếp cận, phụ đề và transcript giúp người học vẫn nhận được kiến thức ngay cả khi media không thể phát.
