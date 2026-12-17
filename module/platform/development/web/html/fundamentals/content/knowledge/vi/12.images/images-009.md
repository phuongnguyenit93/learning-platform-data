# Bản đồ ảnh, vùng tương tác và giới hạn về khả năng sử dụng

Một sơ đồ tầng có ba phòng, một bản vẽ máy có các bộ phận hoặc một hình minh họa khuôn viên có nhiều tòa nhà thường đặt ra cùng một yêu cầu: **người dùng chọn một vùng cụ thể trên hình để mở thông tin tương ứng**. HTML có cơ chế **bản đồ ảnh** (*image map*) dùng phần tử `<img>` kết hợp `<map>` và `<area>` để làm điều đó.

Bản đồ ảnh có thể phù hợp với một hình đơn giản, kích thước và các vùng tương đối ổn định. Nhưng một vùng nhấp nhìn có vẻ rõ ràng bằng chuột chưa chắc dễ sử dụng bằng bàn phím, trình đọc màn hình, màn hình cảm ứng hoặc khi ảnh bị co giãn. Thiết kế tốt phải xét **nội dung hình, tên liên kết, vùng tương tác, cách thay thế khi ảnh không tải và giới hạn của mô hình tọa độ**.

Trong chương **Hình ảnh** của học phần **WEB_HTML**, bài học này giúp bạn dùng bản đồ ảnh đúng cú pháp và ngữ nghĩa, hiểu trình duyệt liên kết hình với các vùng trong DOM, đồng thời quyết định khi nào nên dùng danh sách liên kết, SVG hoặc một giao diện khác thay vì image map. Mục tiêu chung là xây dựng trang HTML dễ tiếp cận, có nội dung hữu ích ngay cả khi CSS, JavaScript hay tài nguyên đa phương tiện tải chậm hoặc gặp lỗi.

## 1. Bản đồ ảnh là gì?

**Bản đồ ảnh phía trình duyệt** (*client-side image map*) là hình ảnh có nhiều vùng được xác định bằng tọa độ. Mỗi vùng có thể hoạt động như một liên kết dẫn đến một URL hoặc một vị trí trong tài liệu.

Ba phần tử chính:

| Phần tử | Vai trò | Thuộc tính cần chú ý |
| --- | --- | --- |
| `<img>` | Hiển thị hình dùng làm nền của bản đồ | `src`, `alt`, `usemap`, thường có `width`/`height` |
| `<map>` | Khai báo tập hợp các vùng tương ứng với hình | `name` |
| `<area>` | Xác định một vùng có hình dạng, tọa độ và đích tương tác | `shape`, `coords`, `href`, `alt` |

Ví dụ tối giản:

```html
<img
  src="/images/so-do-tang-1.png"
  alt="Sơ đồ tầng 1 có khu vực học tập và phòng hỗ trợ"
  width="800"
  height="400"
  usemap="#so-do-tang">

<map name="so-do-tang">
  <area
    shape="rect"
    coords="40,60,270,230"
    href="/phong-hoc"
    alt="Xem phòng học">

  <area
    shape="rect"
    coords="450,60,740,230"
    href="/phong-ho-tro"
    alt="Xem phòng hỗ trợ">
</map>
```

Trong ví dụ:

1. `img` hiển thị tệp ảnh.
2. `usemap="#so-do-tang"` tham chiếu đến bản đồ có `name="so-do-tang"`; dấu `#` là một phần của giá trị `usemap`, không nằm trong tên `map`.
3. Mỗi `area` khai báo một vùng hình chữ nhật trên ảnh.
4. `href` là đích liên kết của vùng; `alt` mô tả **ý nghĩa hoặc đích đến của vùng**, thay vì chỉ nói “vùng hình chữ nhật”.
5. Các đường dẫn là minh họa; sản phẩm thật phải triển khai trang đích và thay hình bằng tài nguyên có nội dung/tọa độ tương ứng.

Khi người dùng nhấp vào khu vực thuộc `area` đầu tiên, trình duyệt điều hướng tới `/phong-hoc`. Khi nhấp `area` thứ hai, nó mở `/phong-ho-tro` theo hành vi liên kết thông thường.

**Điểm quan trọng:** `map` và `area` xác định các *vùng của một hình ảnh*, không vẽ hình mới lên màn hình và không tự tạo giao diện phóng to, tìm đường hay kéo thả bản đồ.

## 2. Liên kết giữa `img`, `map` và `area` trong HTML

### 2.1. `usemap` trỏ đến `name`, không phải văn bản nhìn thấy

Cặp khai báo đúng:

```html
<img src="/images/ban-do.png" alt="Sơ đồ khu vực" usemap="#khu-vuc">

<map name="khu-vuc">
  <area
    shape="rect"
    coords="10,10,120,90"
    href="/khu-a"
    alt="Đến khu A">
</map>
```

Nếu `img` dùng `usemap="#khu-vuc"` nhưng bản đồ lại có `name="so-do"` thì chúng không khớp. Đừng nhầm `usemap` với `id` của hình; đích mà `usemap` chọn là tên bản đồ tương ứng.

Trong cùng tài liệu, hãy dùng tên `map` duy nhất để tránh liên kết nhầm. Nếu đặt thêm `id` cho `map` vì mục đích khác, cách thực hành dễ bảo trì là dùng tên và ID nhất quán.

### 2.2. `area` là phần tử rỗng

`area` không chứa đoạn văn, liên kết con hay nội dung HTML khác:

```html
<map name="so-do">
  <area
    shape="circle"
    coords="150,150,60"
    href="/diem-a"
    alt="Thông tin điểm A">
</map>
```

Không viết:

```html
<!-- Không đúng cấu trúc: area không chứa nội dung con. -->
<area href="/diem-a">Thông tin điểm A</area>
```

Tên có thể truy cập của một vùng liên kết cần được cung cấp bằng `alt` có ý nghĩa. **Không dùng `title` thay cho `alt`** vì tooltip khi rê chuột không đáp ứng đầy đủ nhu cầu của bàn phím, cảm ứng và công nghệ hỗ trợ.

### 2.3. Phân biệt `alt` của ảnh và `alt` của từng vùng

`img alt` trả lời câu hỏi: **bức hình tổng thể truyền đạt gì?**

`area alt` trả lời câu hỏi: **vùng tương tác này dẫn đến đâu hoặc có ý nghĩa gì?**

Ví dụ:

```html
<img
  src="/images/so-do-thu-vien.png"
  usemap="#thu-vien"
  alt="Sơ đồ thư viện với khu đọc sách và quầy mượn trả">

<map name="thu-vien">
  <area
    shape="rect"
    coords="20,20,230,180"
    href="/khu-doc"
    alt="Xem thông tin khu đọc sách">

  <area
    shape="rect"
    coords="300,20,540,180"
    href="/quay-muon-tra"
    alt="Xem quầy mượn và trả sách">
</map>
```

Không viết tất cả vùng đều có `alt="Nhấp vào đây"`. Khi các vùng được liệt kê riêng trong giao diện của trình đọc màn hình, tên như vậy không giúp người dùng biết mình sẽ đi đâu.

Nếu ảnh là sơ đồ rất phức tạp, một câu `alt` ngắn có thể **không truyền tải đủ mọi mối quan hệ không gian**. Khi đó cần phần mô tả chi tiết bằng văn bản, bảng thông tin hoặc liên kết thay thế ở cạnh hình.

## 3. Các hình dạng và cách xác định tọa độ

Thuộc tính `shape` cho biết hình dạng vùng. `coords` chứa dãy tọa độ, thường là các số nguyên, phân tách bằng dấu phẩy. Điểm gốc nằm ở **góc trên bên trái của ảnh**; trục `x` đi về bên phải, trục `y` đi xuống dưới.

Sơ đồ tư duy với hình 800 × 400:

```text
(0,0) ───────────────────────────────► x
   │
   │       Ảnh: chiều rộng 800
   │
   │                 • (400,200)
   │
   │
   ▼ y
(0,400)                            (800,400)

Đơn vị và cách đối chiếu tọa độ cần kiểm tra
trên ảnh được hiển thị trong trình duyệt.
```

### 3.1. Hình chữ nhật: `shape="rect"`

Cú pháp:

```html
<area
  shape="rect"
  coords="x1,y1,x2,y2"
  href="/khu-a"
  alt="Xem khu A">
```

Trong đó `(x1,y1)` và `(x2,y2)` là hai góc đối diện của hình chữ nhật. Ví dụ:

```html
<area
  shape="rect"
  coords="30,40,260,180"
  href="/khu-a"
  alt="Xem khu A">
```

Vùng minh họa bao phủ khu vực từ khoảng x = 30 đến 260, y = 40 đến 180 theo hệ tọa độ dùng để thiết kế bản đồ. Không nên nhập một chuỗi tọa độ chỉ vì nó “có đủ bốn số”: các số phải tương ứng với vị trí thật của vật thể trên ảnh.

### 3.2. Hình tròn: `shape="circle"`

Cú pháp:

```html
<area
  shape="circle"
  coords="tam-x,tam-y,ban-kinh"
  href="/khu-b"
  alt="Xem khu B">
```

Ví dụ:

```html
<area
  shape="circle"
  coords="430,120,65"
  href="/khu-b"
  alt="Xem khu B">
```

`430` và `120` là tọa độ tâm; `65` là bán kính. Dùng hình tròn khi khu vực tương tác có thể được mô tả hợp lý bằng một vùng tròn, chẳng hạn biểu tượng địa điểm có kích thước lớn hoặc khu vực tròn trên bản đồ.

### 3.3. Đa giác: `shape="poly"`

Cú pháp là dãy cặp tọa độ các đỉnh:

```html
<area
  shape="poly"
  coords="x1,y1,x2,y2,x3,y3,..."
  href="/khu-c"
  alt="Xem khu C">
```

Ví dụ:

```html
<area
  shape="poly"
  coords="590,55,750,55,770,155,680,215,590,175"
  href="/khu-c"
  alt="Xem khu C">
```

Mẫu này có năm điểm tạo đường bao của một vùng không đều. Đa giác phù hợp với hình vẽ có một số vùng không phải hình chữ nhật hoặc hình tròn. Cần kiểm tra các đỉnh theo trình tự, tránh đa giác tự cắt hoặc có các phần quá mảnh khiến thao tác cảm ứng khó chính xác.

### 3.4. Vùng mặc định: `shape="default"`

`default` đại diện cho vùng toàn ảnh và không cần khai báo `coords`:

```html
<area
  shape="default"
  href="/tong-quan"
  alt="Xem tổng quan sơ đồ">
```

Vì vùng mặc định phủ toàn bộ ảnh, việc kết hợp nó với các vùng chi tiết cần kiểm tra **thứ tự khớp vùng và các phần chồng lấn**. Không dùng `default` để “vá” các tọa độ chưa chính xác, vì nó có thể khiến người dùng kích hoạt đích khác với khu vực đang thấy.

### Bảng đối chiếu nhanh

| `shape` | `coords` cần gì? | Phù hợp khi |
| --- | --- | --- |
| `rect` | 4 số: hai góc đối diện | Phòng hoặc khu chữ nhật |
| `circle` | 3 số: tâm x, tâm y, bán kính | Điểm tròn, khu tròn |
| `poly` | Các cặp tọa độ đỉnh | Khu vực có đường bao không đều |
| `default` | Không cần tọa độ | Phạm vi toàn ảnh khi thực sự có đích chung |

**Lưu ý:** tọa độ không phải một lớp vector tự co giãn hoặc tự nhận diện vật thể. Nếu ảnh được đổi kích thước, cắt xén hoặc thay bằng một ảnh bố cục khác, bạn cần kiểm tra lại điểm nóng (*hotspot*).

## 4. Ví dụ hoàn chỉnh: sơ đồ chọn ba khu vực

Tình huống học tập: một hình `800 × 400` minh họa ba khu vực A, B và C. Người dùng có thể chọn vùng trên hình hoặc chọn liên kết văn bản tương đương.

Mã HTML:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Sơ đồ khu vực học tập | WEB_HTML</title>
  <meta
    name="description"
    content="Chọn khu vực A, B hoặc C trên sơ đồ hoặc bằng liên kết văn bản.">
  <style>
    .map-image {
      display: block;
      max-width: 100%;
      height: auto;
    }
  </style>
</head>
<body>
  <main>
    <h1>Chọn khu vực học tập</h1>
    <p>
      Chọn một vùng trên sơ đồ hoặc sử dụng các liên kết bên dưới.
    </p>

    <figure>
      <img
        class="map-image"
        src="/images/khu-hoc-tap-800x400.png"
        alt="Sơ đồ vị trí ba khu vực A, B và C của trung tâm"
        width="800"
        height="400"
        usemap="#so-do-khu-vuc">

      <map name="so-do-khu-vuc">
        <area
          shape="rect"
          coords="30,40,260,180"
          href="/khu-vuc/a"
          alt="Xem khu vực A">

        <area
          shape="circle"
          coords="430,120,65"
          href="/khu-vuc/b"
          alt="Xem khu vực B">

        <area
          shape="poly"
          coords="590,55,750,55,770,155,680,215,590,175"
          href="/khu-vuc/c"
          alt="Xem khu vực C">
      </map>

      <figcaption>
        Sơ đồ minh họa các khu vực học tập trên một mặt bằng.
      </figcaption>
    </figure>

    <nav aria-label="Danh sách khu vực">
      <h2>Chọn khu vực bằng liên kết</h2>
      <ul>
        <li><a href="/khu-vuc/a">Khu vực A</a></li>
        <li><a href="/khu-vuc/b">Khu vực B</a></li>
        <li><a href="/khu-vuc/c">Khu vực C</a></li>
      </ul>
    </nav>
  </main>
</body>
</html>
```

### Tại sao mẫu này có thêm danh sách liên kết?

Mỗi `area` có `href`, nhưng không phải mọi người đều có thể dễ dàng chọn một vị trí trên ảnh. Liên kết văn bản cho phép:

- Người không nhìn rõ ảnh vẫn biết có những lựa chọn nào.
- Người dùng màn hình cảm ứng nhỏ không phải nhắm vào một vùng quá hẹp.
- Người dùng thiết bị trợ năng hoặc trình duyệt có hỗ trợ image map hạn chế vẫn có đường đi rõ ràng.
- Trang còn sử dụng được khi ảnh lỗi hoặc chưa tải xong, miễn là các URL đích hoạt động.

Trong mẫu, danh sách và vùng bản đồ **trỏ đến cùng các trang**, không tạo hai bộ hành động khác nhau. Tuy nhiên, liên kết trong `area` và liên kết ở danh sách có thể tạo **điểm Tab trùng lặp**. Với nhiều khu vực, hãy cân nhắc ưu tiên danh sách liên kết làm cách điều hướng chính, hoặc sử dụng hình chỉ để minh họa, thay vì bắt mọi người đi qua hai bộ liên kết dài.

Hình và tọa độ chỉ minh họa; **không có tệp ảnh thật đi kèm bài học này**. Khi triển khai, bạn phải dùng ảnh có các khu đúng vị trí, xác định lại hotspot và kiểm tra theo kích thước hiển thị. CSS `max-width: 100%` ở mẫu giúp ảnh không tràn vùng chứa, nhưng **chưa đủ để bảo đảm hotspot khớp khi ảnh thu nhỏ**. Phần tiếp theo giải thích giới hạn này.

## 5. Vấn đề lớn nhất: ảnh responsive và tọa độ có thể lệch

Một ảnh có thể được hiển thị ở kích thước khác với kích thước mà người viết dùng để xác định `coords`.

Giả sử:

- Tọa độ được thiết kế trên ảnh tham chiếu rộng `800`, cao `400`.
- Giao diện điện thoại hiển thị ảnh ở kích thước khoảng `400 × 200`.
- Người viết vẫn khai báo `coords="30,40,260,180"`.

Các điểm nhấp thực tế có thể không còn khớp với phần ảnh người dùng nhìn thấy, tùy cách bố trí và cách môi trường xử lý image map. **Không được mặc định chỉ cần `max-width: 100%` là mọi trình duyệt và kích thước màn hình đều tự hiệu chỉnh tọa độ theo đúng nội dung.**

### 5.1. Tại sao `width` và `height` không tự giải quyết việc căn vùng?

`width="800"` và `height="400"` trên `img` hữu ích để cung cấp kích thước/thông tin tỷ lệ ảnh, hạn chế bố cục dịch chuyển trong lúc tải. Nhưng:

- Chúng không xác nhận rằng các con số trong `coords` đã đo đúng từng khu.
- CSS có thể khiến ảnh được hiển thị nhỏ hơn, lớn hơn hoặc bị cắt.
- Hình thay thế ở từng kích thước màn hình có thể đổi vị trí các đối tượng.
- Tọa độ được viết bằng số không tự “theo dõi” vật thể khi ảnh bị đổi tỷ lệ hoặc bố cục.

Nếu cần thay đổi kích thước hiển thị, hãy kiểm tra **vị trí có thể kích hoạt trên ảnh thực tế** ở từng kích thước mục tiêu, không chỉ nhìn CSS hoặc DOM.

### 5.2. Cách tính tỷ lệ giúp hiểu vấn đề

Với ảnh gốc `800 × 400`, nếu ảnh hiển thị `400 × 200` và hệ tọa độ vùng cần chuyển đổi theo tỷ lệ tương ứng, ta có:

```text
scaleX = 400 / 800 = 0.5
scaleY = 200 / 400 = 0.5

Ví dụ tọa độ góc (260,180):
x mới = 260 × 0.5 = 130
y mới = 180 × 0.5 = 90
```

Phép tính này minh họa **nguyên lý biến đổi hình học**, không phải lệnh rằng mọi trình duyệt đều cần hoặc đều không cần bạn tính lại. Nếu dùng cách cập nhật tọa độ bằng JavaScript hoặc công cụ riêng, phải xác minh cách trình duyệt hiện tại diễn giải `coords` để tránh hiệu chỉnh hai lần. Với hình tròn, khi ảnh bị kéo méo theo hai tỷ lệ khác nhau, một bán kính đơn sẽ không còn biểu diễn đúng hình dạng đã biến đổi.

### 5.3. Những thay đổi đặc biệt nguy hiểm

- `object-fit: cover`: ảnh có thể bị cắt để lấp đầy khung, khiến vị trí vùng theo ảnh nguồn khác vị trí đang thấy.
- Thay ảnh bằng `picture` hoặc nguồn *art direction*: ảnh mới có thể cắt/căn lại bố cục, không còn cùng tọa độ với ảnh ban đầu.
- Phóng to ảnh bằng CSS `transform` hoặc thư viện zoom: vị trí và kích thước vùng tương tác cần được kiểm thử theo cơ chế biến đổi.
- Giao diện thay đổi tỷ lệ chiều ngang và dọc không đồng nhất: khu vực tròn có thể hiển thị thành elip, khó biểu diễn bằng `shape="circle"`.
- Tạo nhiều lớp phủ, vùng bị che, hoặc đặt hình ở trong khung có `overflow: hidden`: người dùng có thể không nhìn thấy hoặc không chạm được phần vùng tương tác.

Với nội dung hình quan trọng trên màn hình nhỏ, đôi khi giải pháp tốt hơn là **chuyển sang danh sách liên kết rõ ràng** thay vì cố giữ một image map có các hotspot nhỏ.

### 5.4. Khi nào cần giải pháp khác?

Nếu bản đồ cần phóng to, kéo, thay đổi dữ liệu liên tục hoặc bảo đảm các vùng luôn bám theo đường bao khi co giãn, hãy cân nhắc **SVG có liên kết hoặc điều khiển được thiết kế tiếp cận**, hoặc giao diện vùng/địa điểm dưới dạng danh sách và bảng. SVG có hệ tọa độ `viewBox` phù hợp với đồ họa vector co giãn, nhưng **không tự bảo đảm khả năng tiếp cận**: tên vùng, hỗ trợ bàn phím, focus và mô tả thay thế vẫn phải được thiết kế và kiểm thử.

## 6. Bàn phím và công nghệ hỗ trợ: vùng nhấp phải có tên

### 6.1. Dùng `area href` như một liên kết có ý nghĩa

Một vùng tương tác có `href` là liên kết trong image map và có thể được trình duyệt/công nghệ hỗ trợ đưa vào quá trình điều hướng bằng bàn phím. Tuy nhiên, cách làm nổi bật vùng focus hoặc mô tả vị trí trên ảnh **không nhất quán hoàn toàn** giữa các nền tảng.

Ví dụ tốt:

```html
<map name="phong">
  <area
    shape="rect"
    coords="20,20,200,160"
    href="/phong/101"
    alt="Thông tin phòng 101">

  <area
    shape="rect"
    coords="230,20,410,160"
    href="/phong/102"
    alt="Thông tin phòng 102">
</map>
```

Khi người dùng duyệt các liên kết, tên `Thông tin phòng 101` và `Thông tin phòng 102` giúp họ hiểu lựa chọn. Không nên đặt `alt="Hình chữ nhật 1"`, `alt="Vùng số 2"` hoặc một nhãn không cho biết nội dung đích.

### 6.2. Thử thao tác bằng bàn phím

Khi kiểm tra bản đồ ảnh:

1. Mở trang và dùng **Tab** để tìm các vùng có liên kết.
2. Kiểm tra tên hoặc vị trí focus có nhận biết được không. Đừng chỉ nhìn dấu chuột.
3. Nhấn **Enter** trên một vùng; xác nhận đích URL đúng.
4. Dùng **Shift+Tab** để quay về; kiểm tra không bị mắc kẹt.
5. Thử cả **danh sách liên kết thay thế** để bảo đảm có cách chọn rõ ràng nếu focus trên image map khó theo dõi.

Không nên đặt `tabindex="-1"` lên mọi `area` để “ẩn bớt Tab” nếu không có phương án tương tác tương đương. Điều đó có thể làm người dùng bàn phím mất quyền tiếp cận các vùng.

### 6.3. Không dựa vào tooltip hay màu sắc

Một số giao diện chỉ hiển thị tên phòng khi rê chuột. Người dùng chỉ dùng bàn phím hoặc cảm ứng có thể không nhìn thấy tooltip đó.

Tương tự, nếu “vùng màu đỏ” và “vùng màu xanh” là hai lựa chọn, người dùng có hạn chế nhận biết màu sắc hoặc khi ảnh tải lỗi có thể không phân biệt được. Cần tên vùng bằng văn bản, thông tin bổ trợ và cách chọn không phụ thuộc duy nhất vào màu.

### 6.4. Hình nền có thể nhìn thấy nhưng tên vùng vẫn thiếu

Ví dụ chưa đủ:

```html
<img src="/images/ban-do.png" alt="Bản đồ" usemap="#map1">

<map name="map1">
  <area shape="rect" coords="10,10,200,100" href="/diem-1">
</map>
```

Vùng có liên kết nhưng thiếu `alt` mô tả đích, khiến một số công nghệ hỗ trợ không thể công bố tên liên kết có ích. Cần viết:

```html
<map name="map1">
  <area
    shape="rect"
    coords="10,10,200,100"
    href="/diem-1"
    alt="Xem điểm tham quan số 1">
</map>
```

Nếu không có `href` thì vùng không còn là đường dẫn điều hướng; khi đó không nên mô tả nó như một liên kết có thể bấm.

## 7. Vùng tương tác trên cảm ứng và khi phóng to

Một khu vực có diện tích đủ lớn với chuột có thể **quá nhỏ khi ảnh thu gọn về màn hình điện thoại**. Người dùng cảm ứng còn có thể che khuất chính vùng muốn chạm bằng ngón tay.

Khi thiết kế, hãy chú ý:

- **Diện tích vùng nhấp:** tránh khu vực rất mỏng, nhiều góc nhọn hoặc nằm sát khu vực khác.
- **Khoảng cách giữa các vùng:** nếu hai đích sát nhau, rất dễ chạm nhầm.
- **Khả năng phóng to:** đừng chặn phóng to bằng viewport; thử ở mức zoom lớn để kiểm tra vị trí và độ dễ chọn.
- **Hình thay đổi kích thước:** thử đúng các điểm ở ranh giới vùng chứ không chỉ nhấp tâm vùng.
- **Cách thay thế bằng văn bản:** với nhiều đích, danh sách hoặc bảng địa điểm thường dễ thao tác hơn trên điện thoại.

Không phải mọi bản đồ ảnh đều cần biến thành ứng dụng tương tác phức tạp. Nếu người dùng chỉ muốn mở thông tin về ba phòng, **ba liên kết văn bản có tên rõ ràng** có thể đáp ứng mục tiêu tốt hơn một sơ đồ chứa hotspot nhỏ.

### Điều gì xảy ra khi các vùng chồng lên nhau?

Nếu hai vùng `area` chồng lấn, một điểm trên ảnh có thể phù hợp với nhiều vùng. Hành vi lựa chọn vùng có quy tắc của trình duyệt, nhưng người dùng không nhìn thấy “thứ tự so khớp” trong mã HTML. Họ chỉ thấy một vị trí có thể dẫn đến một trong các đích.

Cách thực hành tốt:

1. Thiết kế các vùng khác đích sao cho **không chồng lấn**, trừ khi có lý do nghiệp vụ rõ ràng.
2. Nếu có vùng `default` phủ toàn bộ ảnh, kiểm tra các điểm thuộc vùng chi tiết có đến đúng đích không.
3. Tránh dùng đa giác phức tạp vượt ra ngoài ranh giới đối tượng được vẽ.
4. Kiểm tra các góc, cạnh và vùng tiếp giáp giữa hai hotspot.

## 8. Mô tả thay thế khi hình không thể truyền đạt đủ thông tin

Image map không chỉ có một yêu cầu là “mọi `area` đều có `alt`”. Hãy tự hỏi hình truyền đạt những thông tin nào **không thể suy ra từ danh sách các đường dẫn**.

Ví dụ một sơ đồ di tản có vị trí lối ra, điểm tập kết, hướng đi và khu vực hạn chế. Danh sách ba liên kết “Cửa A/B/C” không diễn đạt đầy đủ đường đi. Với nội dung quan trọng như vậy, nên cung cấp mô tả văn bản chi tiết về hướng đi, chú giải ký hiệu và các chỉ dẫn cần thiết ngay trong trang.

### 8.1. `figure`, `figcaption` và nội dung mô tả

```html
<figure>
  <img
    src="/images/so-do-khu-a.png"
    usemap="#map-khu-a"
    alt="Sơ đồ khu A với lối vào phía nam và quầy thông tin ở giữa">

  <map name="map-khu-a">
    <area
      shape="rect"
      coords="30,180,130,260"
      href="/loi-vao"
      alt="Thông tin lối vào phía nam">

    <area
      shape="circle"
      coords="280,140,55"
      href="/quay-thong-tin"
      alt="Thông tin quầy hướng dẫn">
  </map>

  <figcaption>Sơ đồ khu A và các điểm có thể chọn.</figcaption>
</figure>

<section aria-labelledby="chi-dan-khu-a">
  <h2 id="chi-dan-khu-a">Chỉ dẫn bằng văn bản</h2>
  <p>
    Lối vào nằm phía nam của khu A. Quầy hướng dẫn
    ở khu vực trung tâm, phía trước dãy phòng học.
  </p>
  <ul>
    <li><a href="/loi-vao">Thông tin lối vào phía nam</a></li>
    <li><a href="/quay-thong-tin">Thông tin quầy hướng dẫn</a></li>
  </ul>
</section>
```

- `figcaption` đặt chú thích cho hình, không thay thế mọi phần mô tả chi tiết.
- `img alt` diễn đạt ý nghĩa tổng quan.
- `area alt` đặt tên cho **đích liên kết** tương ứng.
- Phần văn bản phía dưới giúp người dùng hiểu quan hệ không gian và sử dụng thông tin mà không cần nhấp vào ảnh.

Nếu danh sách lựa chọn trong sơ đồ rất dài, tránh lặp hai tập hợp tương tác không cần thiết. Có thể dùng hình như **minh họa** và giữ các liên kết trong danh sách làm cách điều hướng chính.

### 8.2. Trường hợp ảnh không tải

Một tệp hình có thể lỗi vì sai URL, mạng yếu hoặc định dạng không được hỗ trợ. Khi đó, trình duyệt có thể không hiển thị bản đồ như dự kiến; các hotspot có thể trở nên khó hoặc không thể sử dụng. Đừng dựa vào image map như **con đường duy nhất** đến thông tin quan trọng.

Nội dung thay thế nên có sẵn trong **HTML ban đầu**:

```html
<h2>Các địa điểm</h2>
<ul>
  <li><a href="/dia-diem/a">Địa điểm A</a></li>
  <li><a href="/dia-diem/b">Địa điểm B</a></li>
  <li><a href="/dia-diem/c">Địa điểm C</a></li>
</ul>
```

Liên kết thật với `href` vẫn điều hướng mà không cần JavaScript. Cách này phù hợp với nguyên tắc *progressive enhancement*: nội dung và đường đi cơ bản có sẵn trước khi ảnh, CSS hoặc script hoàn tất.

## 9. Khi nào nên chọn image map, SVG hoặc danh sách?

| Bài toán | Lựa chọn đáng cân nhắc | Lý do |
| --- | --- | --- |
| Hình tĩnh, vài khu vực lớn, ổn định | `img` + `map` + `area` và phương án thay thế | Cú pháp HTML gọn, có liên kết theo vùng |
| Ảnh cần co giãn liên tục, vùng có hình dạng phức tạp | SVG tương tác được thiết kế cẩn thận | Đường bao vector và hệ tọa độ có thể phù hợp hơn với nhiều kích thước |
| Người dùng chỉ cần chọn một trong vài địa điểm | Danh sách `ul` với `a href` | Dễ đọc, chạm và dùng bằng bàn phím |
| Nhiều điểm cần tìm kiếm, lọc hoặc sắp xếp | Danh sách, bảng hoặc form kết hợp minh họa | Truy cập thông tin trực tiếp, không cần đoán vị trí trên ảnh |
| Bản đồ cần kéo, zoom, đổi lớp và cập nhật dữ liệu | Giải pháp bản đồ tương tác chuyên dụng **có giao diện thay thế** | Image map thuần HTML không đủ cho tương tác phức tạp |
| Sơ đồ mang thông tin quan trọng về lộ trình hoặc an toàn | Văn bản hướng dẫn chi tiết, có thể kèm hình | Không phụ thuộc duy nhất vào nhận biết không gian bằng thị giác |

SVG không phải “giải pháp thần kỳ” cho khả năng tiếp cận. Một SVG có hàng chục hình không có tên, không nhận focus đúng hoặc chỉ điều khiển được bằng chuột vẫn khó sử dụng. Dù chọn công nghệ nào, cần **đích có tên rõ ràng, chức năng bàn phím, thông tin thay thế và thử nghiệm trên thiết bị thật**.

### Vì sao không ưu tiên image map phía máy chủ?

HTML còn có dạng bản đồ ảnh phía máy chủ thông qua `ismap` trên ảnh được đặt trong một liên kết. Cơ chế đó gửi tọa độ điểm bấm cho máy chủ xử lý, thay vì khai báo vùng và đích riêng bằng `area`.

Ví dụ minh họa cơ chế cũ:

```html
<a href="/xu-ly-toa-do">
  <img
    src="/images/so-do.png"
    ismap
    alt="Sơ đồ chọn vị trí">
</a>
```

Nó dựa nhiều vào tọa độ con trỏ và xử lý phía máy chủ, nên đặc biệt khó xây dựng trải nghiệm tương đương cho người không dùng chuột. Với ứng dụng mới, nên ưu tiên điều hướng bằng các liên kết có tên và phương án tiếp cận độc lập với điểm bấm chính xác.

## 10. Cách kiểm tra bằng DevTools và DOM

### 10.1. Kiểm tra liên kết cấu trúc

Trong **Elements/Inspector**, xác nhận:

1. `img` có `src` hợp lệ, `alt` phù hợp và `usemap` đúng giá trị.
2. `map` có `name` khớp với `usemap` (bỏ dấu `#`).
3. Mỗi `area` có `shape` và `coords` phù hợp, `href` trỏ đến đích thật và `alt` diễn đạt đích.
4. Không có tên `map` hay `id` bị dùng trùng không mong muốn.
5. Bản đồ còn có thể được kích hoạt sau khi CSS responsive và JavaScript chạy.

### 10.2. Kiểm tra nhanh trong Console

```js
const image = document.querySelector('img[usemap]');
const mapName = image?.getAttribute("usemap")?.replace(/^#/, "");

const map = [...document.querySelectorAll("map")]
  .find((item) => item.name === mapName);

console.log("Tên bản đồ:", mapName);
console.log("Đã tìm thấy map:", Boolean(map));

if (map) {
  const areas = [...map.querySelectorAll("area[href]")];

  console.table(
    areas.map((area) => ({
      shape: area.shape,
      coords: area.coords,
      destination: area.getAttribute("href"),
      label: area.getAttribute("alt")
    }))
  );
}
```

Đoạn mã chỉ giúp bạn **xác minh DOM và dữ liệu khai báo**. Nó không khẳng định tọa độ đã khớp với ảnh hoặc vùng chạm đủ lớn. Cần kiểm tra trực tiếp bằng mắt, bàn phím, cảm ứng và khi có điều kiện là trình đọc màn hình.

### 10.3. Quan sát kích thước ảnh hiển thị

```js
const img = document.querySelector('img[usemap]');

if (img) {
  console.log("Kích thước tự nhiên:", img.naturalWidth, img.naturalHeight);

  const box = img.getBoundingClientRect();
  console.log("Khung hiển thị:", box.width, box.height);
}
```

Sự khác biệt giữa kích thước tự nhiên và kích thước hiển thị là một **dấu hiệu cần kiểm tra hotspot**, nhất là với trang responsive. Các số đó không tự nói vùng nào đã lệch; hãy nhấp/thử điểm ở từng khu vực, đặc biệt gần đường biên.

### 10.4. Kiểm tra keyboard, screen reader và thiết bị chạm

- Thử `Tab`/`Shift+Tab` để điều hướng từng vùng có `href`.
- Thử `Enter` để kích hoạt và kiểm tra URL đích.
- Kiểm tra liệu người dùng có biết vùng nào đang focus hay không; nếu không có dấu trực quan đủ rõ, cân nhắc danh sách liên kết.
- Dùng trình đọc màn hình để kiểm tra tên liên kết từ `area alt` và ý nghĩa tổng quan từ `img alt`.
- Thu nhỏ viewport, phóng to trang và thao tác bằng cảm ứng trên vùng ở gần rìa.
- Thử tắt ảnh hoặc mô phỏng lỗi tải ảnh, xác nhận các liên kết văn bản vẫn dùng được.

Không phải mọi công nghệ hỗ trợ đều công bố image map theo một cách giống nhau. Tránh giả định “có `alt` là đã đạt mọi yêu cầu” mà không đánh giá trải nghiệm thực tế.

## 11. Những lỗi thường gặp

**“Chỉ cần `img alt`, không cần `area alt`.”** Sai cho vùng là liên kết: ảnh tổng thể và từng vùng có chức năng khác nhau. Từng `area href` phải có tên có ý nghĩa.

**“`<map>` tự vẽ ra sơ đồ và vùng màu.”** Không. `map` khai báo vùng nhấp; hình ảnh vẫn đến từ `img src`, còn hình thức đánh dấu khu vực trên ảnh thường đã nằm trong tệp hình hoặc phải được xây dựng bằng giải pháp khác.

**“Vùng `area` có thể chứa văn bản như `a`.”** Không. `area` là phần tử rỗng; dùng `alt` cho tên vùng và nội dung HTML riêng cho mô tả dài.

**“Có thể dùng `title` để thay `alt`.”** Không nên. Tooltip không bảo đảm truy cập được trên bàn phím, cảm ứng hay trình đọc màn hình.

**“Dùng `max-width: 100%` thì tọa độ luôn chính xác trên mọi màn hình.”** Không có bảo đảm chung. Khi ảnh co giãn, bị cắt hoặc thay bản minh họa, phải kiểm thử vị trí hotspot thực tế.

**“Các vùng được kích hoạt tốt bằng chuột thì đương nhiên dễ dùng bằng bàn phím.”** Chưa chắc. Focus có thể khó nhận diện và tên vùng không rõ; cần thử Tab, Enter và công nghệ hỗ trợ.

**“Nếu ảnh lỗi, người dùng vẫn chọn được vùng vì `area` còn trong DOM.”** Không được dựa vào giả định này. Khi ảnh không hiển thị, việc chọn tọa độ rất khó hoặc không thể; cần phương án điều hướng bằng văn bản.

**“Danh sách liên kết dưới sơ đồ là thừa.”** Với nhiều người dùng, danh sách là cách chọn trực tiếp, rõ ràng. Tuy vậy, nếu có quá nhiều lựa chọn, cũng cần tránh lặp các điểm Tab không cần thiết và chọn cách điều hướng chính hợp lý.

**“Dùng `shape="poly"` là giải quyết được mọi đường bao phức tạp.”** Đa giác có thể mô tả vùng không đều, nhưng tọa độ dễ sai, vùng quá nhỏ khó chạm và biến đổi responsive vẫn cần kiểm tra.

**“SVG luôn dễ tiếp cận hơn image map.”** Không tự động. SVG cần tên đối tượng, chức năng bàn phím, focus, tương phản và mô tả thay thế được thiết kế cẩn thận.

## 12. Tự luyện tập

### Bài 1: Chọn đúng ba thành phần

Bạn có một tệp ảnh sơ đồ tầng ở `/images/tang-2.png`. Vùng phòng học A là hình chữ nhật từ `(20,30)` đến `(220,150)`; vùng phòng B là hình tròn tâm `(360,100)` bán kính `55`. Hai trang đích là `/phong/a` và `/phong/b`.

Hãy viết `img`, `map` và hai `area`. Dùng tên bản đồ `tang-2`, mô tả toàn ảnh bằng `alt`, và đặt tên vùng giúp người dùng biết đích đến. Giả sử sơ đồ được thiết kế ở kích thước tham chiếu `600 × 300`.

### Bài 2: Tìm lỗi liên kết và khả năng tiếp cận

Xét mã:

```html
<img
  src="/images/so-do.png"
  usemap="#phong"
  alt="Sơ đồ">

<map name="tang">
  <area shape="rect" coords="10,10,100,90" href="/phong-1">
  <area shape="circle" coords="200,70,30" href="/phong-2" title="Phòng 2">
</map>
```

Nêu ít nhất **ba** vấn đề và cách sửa.

### Bài 3: Tọa độ và ảnh thu nhỏ

Bạn tạo `coords="20,40,300,200"` trên bản ảnh tham chiếu `800 × 400`. Trang điện thoại hiển thị ảnh rộng `400`, cao `200`.

1. Tính tọa độ tương ứng nếu **cần biến đổi tuyến tính theo tỷ lệ 0,5**.
2. Giải thích vì sao kết quả tính chưa đủ để khẳng định image map sẽ hoạt động đúng trên mọi trình duyệt.
3. Nêu một cách thay thế khi hotspot quá nhỏ trên điện thoại.

### Bài 4: Lựa chọn công nghệ

Hãy chọn cách trình bày phù hợp hơn cho ba tình huống sau và giải thích:

- A: một sơ đồ tĩnh, ba phòng lớn, không thay đổi bố cục thường xuyên;
- B: hệ thống bản đồ có phóng to/kéo, hàng trăm vị trí thay đổi theo dữ liệu;
- C: trang chỉ cần người dùng chọn một trong bốn cơ sở từ danh sách tên.

### Bài 5: Đường đi dự phòng

Một sơ đồ chọn địa điểm chứa ba `area` có liên kết, nhưng khi ảnh không tải, người dùng không biết lựa chọn nào đang có. Hãy viết một danh sách liên kết `ul` cho ba điểm A/B/C, dùng các đích `/diem/a`, `/diem/b` và `/diem/c`, kèm một câu hướng dẫn đặt cạnh hình.

### Bài 6: Kiểm tra trên trình duyệt

Với bất kỳ bản đồ ảnh HTML nào bạn đã viết:

1. Mở DevTools để kiểm tra `usemap` có khớp `map name` không.
2. Kiểm tra `shape`, `coords`, `href`, `alt` của từng vùng.
3. Thử Tab và Enter trên vùng.
4. Thử hai kích thước ảnh hiển thị khác nhau.
5. Thử khi tệp ảnh không tải được.

Hãy ghi lại điều gì **đã được xác nhận bằng kiểm tra thực tế** và điều gì mới chỉ là giả định từ mã nguồn.

## 13. Đáp án tham khảo

### Bài 1

```html
<img
  src="/images/tang-2.png"
  alt="Sơ đồ tầng 2 có phòng học A và phòng B"
  width="600"
  height="300"
  usemap="#tang-2">

<map name="tang-2">
  <area
    shape="rect"
    coords="20,30,220,150"
    href="/phong/a"
    alt="Xem phòng học A">

  <area
    shape="circle"
    coords="360,100,55"
    href="/phong/b"
    alt="Xem phòng B">
</map>
```

Phải dùng ảnh đúng vị trí minh họa và kiểm tra khi hiển thị; đoạn mã chỉ thể hiện **cú pháp đúng theo dữ kiện bài tập**, chưa chứng minh tọa độ trùng vật thể trên một ảnh thực tế.

### Bài 2

Ba lỗi chính:

1. `usemap="#phong"` không khớp `name="tang"`. Sửa để cả hai dùng cùng tên.
2. `area` đầu thiếu `alt` mô tả đích.
3. `area` thứ hai chỉ có `title` mà chưa có `alt` cho tên liên kết.

Ngoài ra, `img alt="Sơ đồ"` có thể quá chung chung nếu ảnh mang ý nghĩa cụ thể. Nên mô tả sơ đồ liên quan đến những khu vực nào và cung cấp danh sách liên kết khi phù hợp.

### Bài 3

Nếu áp dụng tỷ lệ `0,5` lên cả hai trục:

```text
x1 = 20 × 0.5 = 10
y1 = 40 × 0.5 = 20
x2 = 300 × 0.5 = 150
y2 = 200 × 0.5 = 100

Tọa độ biến đổi: 10,20,150,100
```

Đây là bài tính hình học, chưa kết luận rằng trình duyệt có cần bạn ghi đè `coords` hay đã áp dụng biến đổi nào khác; cần kiểm tra vùng nhấp ở kích thước ảnh đang hiển thị. Nếu hotspot quá nhỏ hoặc sai lệch khi co giãn, dùng **danh sách liên kết rõ ràng** hoặc công nghệ phù hợp hơn như SVG được triển khai tiếp cận.

### Bài 4

- **A:** có thể dùng image map phía trình duyệt với vùng lớn và liên kết dự phòng; kiểm tra ảnh và tọa độ.
- **B:** cân nhắc ứng dụng bản đồ/vector có tương tác được thiết kế riêng, kèm danh sách hoặc bảng tìm kiếm thay thế; image map thuần HTML không cung cấp đủ zoom/kéo/dữ liệu động.
- **C:** ưu tiên `ul` chứa bốn `a href`. Image map không bổ sung giá trị rõ ràng cho một lựa chọn không cần vị trí không gian.

### Bài 5

```html
<p>
  Nếu không thể chọn trên sơ đồ, hãy dùng các
  liên kết địa điểm dưới đây.
</p>

<ul>
  <li><a href="/diem/a">Xem địa điểm A</a></li>
  <li><a href="/diem/b">Xem địa điểm B</a></li>
  <li><a href="/diem/c">Xem địa điểm C</a></li>
</ul>
```

Danh sách này tồn tại trong HTML và không phụ thuộc vào việc tải ảnh hay JavaScript để điều hướng.

### Bài 6

Đây là bài kiểm tra thực nghiệm, không có một kết quả cố định cho mọi trình duyệt. Một bản ghi tốt cần có: thiết bị/trình duyệt, kích thước ảnh, vùng thử, kết quả đích, khả năng nhận focus/đọc tên, và tình trạng khi ảnh lỗi. Việc thấy các thẻ trong DOM **không đủ** để chứng minh hotspot khớp hình hoặc thao tác tốt trên màn hình cảm ứng.

## 14. Checklist trước khi sử dụng image map

1. **Mục đích:** người dùng có thực sự cần chọn một vị trí trên hình, hay danh sách liên kết đã đủ?
2. **Quan hệ HTML:** `img usemap` có trỏ đúng `map name` duy nhất không?
3. **Vùng tương tác:** mỗi `area` có `shape`, `coords` và `href` đúng mục đích không?
4. **Tên vùng:** mỗi vùng liên kết có `alt` nêu rõ đích, không dùng tên chung chung?
5. **Ảnh tổng quan:** `img alt` có mô tả ý nghĩa của hình, khác với tên từng vùng?
6. **Tọa độ:** các hotspot có khớp nội dung thật, không chồng lấn hoặc vượt vùng quá mức?
7. **Responsive:** khi ảnh thu nhỏ, phóng to, đổi tỷ lệ hoặc thay nguồn, các vùng vẫn chọn chính xác?
8. **Cảm ứng:** vùng nhấp có đủ lớn và cách nhau đủ xa để tránh chạm nhầm?
9. **Bàn phím:** có thể Tab đến các vùng, nhận biết focus và Enter kích hoạt đúng đích?
10. **Công nghệ hỗ trợ:** tên liên kết và ý nghĩa toàn ảnh có được công bố phù hợp?
11. **Dự phòng:** nếu ảnh không tải hoặc image map khó dùng, người dùng vẫn có liên kết văn bản hoặc thông tin tương đương?
12. **Chịu lỗi:** HTML cơ bản vẫn đọc được khi CSS, JavaScript và tải tài nguyên gặp sự cố?
13. **Công nghệ phù hợp:** với sơ đồ động/phức tạp, đã đánh giá SVG hoặc giao diện dữ liệu thay thế chưa?

**Nguyên tắc cốt lõi:** bản đồ ảnh chỉ có giá trị khi các vùng trên hình giúp người dùng **đi đến thông tin một cách rõ ràng và đáng tin cậy**. Cú pháp `img` + `map` + `area` mới là bước đầu; tên liên kết, giới hạn tọa độ, kích thước cảm ứng, điều hướng bàn phím và phương án thay thế bằng văn bản mới quyết định trải nghiệm thực tế. Một website dễ tiếp cận không buộc người dùng phải nhìn thấy hoặc nhấp chính xác vào ảnh để hoàn thành nhiệm vụ.
