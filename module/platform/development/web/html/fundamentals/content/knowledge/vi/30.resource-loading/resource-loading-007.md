# Fetch priority và giới hạn của gợi ý ưu tiên

Trong mô-đun **WEB_HTML**, chúng ta xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, với cấu trúc trang, siêu dữ liệu, liên kết, bảng, biểu mẫu và nội dung đa phương tiện. Không chỉ **có những phần tử nào**, thứ tự trình duyệt **phát hiện, tải và xử lý tài nguyên** cũng ảnh hưởng khả năng người dùng đọc trang khi mạng chậm hoặc lỗi. Một ảnh minh họa quan trọng có thể xuất hiện muộn dù HTML đã được phân tích; một file JavaScript hoặc ảnh không cần thiết cũng có thể cạnh tranh tài nguyên với nội dung chính.

Ở chương **Tải tài nguyên**, bài học **“Fetch priority và giới hạn của gợi ý ưu tiên”** giải thích cách tác giả dùng `fetchpriority` để **gợi ý** cho trình duyệt nên ưu tiên tải tài nguyên nào hơn. Từ khóa là **gợi ý (*hint*)**, không phải lệnh tuyệt đối. Trình duyệt vẫn quyết định lịch request theo loại tài nguyên, mức độ quan trọng suy đoán, khả năng kết nối, tình trạng bộ nhớ đệm, trạng thái trang và các chính sách của chính nó.

Ví dụ: ảnh chính ở đầu trang có thể hưởng lợi từ `fetchpriority="high"`, còn một ảnh phụ không thiết yếu có thể dùng `fetchpriority="low"`. Nhưng nếu ảnh chính lại có `loading="lazy"` hoặc chỉ được tạo sau khi JavaScript chạy, việc thêm `high` **không tự xóa mọi nguyên nhân tải chậm**. Bài này giúp người học nhận biết khi nào nên dùng gợi ý, khi nào không, và **cách kiểm chứng thay vì phỏng đoán**.

> **Ý chính:** `fetchpriority` điều chỉnh **mức ưu tiên tương đối mà trình duyệt được gợi ý** cho một request. Nó **không bắt buộc tải ngay, không quyết định thứ tự tuyệt đối, không bảo đảm LCP tốt hơn, không sửa được URL lỗi và không thay thế HTML có nội dung dự phòng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **mức ưu tiên tải tài nguyên** là gì và vì sao trình duyệt tự có các quy tắc ưu tiên.
2. Phân biệt **phát hiện tài nguyên**, **xếp ưu tiên request**, **tải**, **giải mã** và **hiển thị**.
3. Sử dụng đúng ba giá trị `fetchpriority="high"`, `"low"`, `"auto"` trên những phần tử được hỗ trợ.
4. Hiểu khi nào `fetchpriority` trên `img`, `link` hoặc `script` có thể hữu ích và khi nào không nên áp dụng.
5. Kết hợp `fetchpriority` với `loading`, `decoding`, `rel="preload"`, `srcset` và `sizes` mà không nhầm vai trò.
6. Hiểu rằng `async`, `defer`, module và script parser-blocking ảnh hưởng **lập lịch thực thi**, không đồng nghĩa với fetch priority.
7. Biết vì sao gắn `high` cho tất cả ảnh, preload quá nhiều tài nguyên hoặc hạ ưu tiên sai có thể phản tác dụng.
8. Kiểm tra trong DevTools **Network/Performance** và theo dõi **LCP** với điều kiện thử nghiệm có kiểm soát.
9. Thiết kế trang vẫn có **văn bản thay thế, liên kết, biểu mẫu và thông tin chính** khi ảnh/script/CSS tải chậm hoặc thất bại.
10. Làm bài thực hành phân loại mức độ ưu tiên, sửa markup và lập kế hoạch đo trước/sau, có đáp án tự đối chiếu.

## 2. Từ HTML nguồn đến tài nguyên trên mạng

Hãy tưởng tượng trình duyệt tải một trang khóa học HTML:

```html
<head>
  <link rel="stylesheet" href="/assets/site.css">
  <script defer src="/assets/site.js"></script>
</head>
<body>
  <main>
    <h1>Học HTML qua ví dụ</h1>
    <img
      src="/images/hero.webp"
      width="1200"
      height="675"
      alt="Người học đang soạn mã HTML và xem kết quả trong trình duyệt">
  </main>
</body>
```

Có ít nhất năm câu hỏi khác nhau:

1. **Khi nào tài nguyên được phát hiện?** Parser/preload scanner có thấy URL trong HTML hay phải đợi CSS/JavaScript?
2. **Khi nào request bắt đầu?** Có bị trì hoãn bởi `loading="lazy"`, điều kiện media hoặc logic ứng dụng không?
3. **Khi đã được tải, nó được ưu tiên thế nào?** Browser xếp request tương đối với CSS, font, ảnh và JS khác.
4. **Khi response về, trình duyệt xử lý ra sao?** Script phải thực thi, ảnh phải giải mã, CSS phải được phân tích và áp dụng.
5. **Khi nào người dùng thấy/điều khiển nội dung?** DOM, bố cục, vẽ, khả năng tương tác và công nghệ hỗ trợ có các điều kiện khác nhau.

`fetchpriority` chủ yếu liên quan **câu 3**, không tự giải quyết bốn câu còn lại.

### 2.1. Sơ đồ một vòng đời tài nguyên

```mermaid
flowchart TD
  A["HTML, CSS hoặc JS chứa URL"] --> B{"Trình duyệt đã phát hiện URL?"}
  B -->|Chưa| C["Chờ parser, CSS, JS hoặc điều kiện kích hoạt"]
  B -->|Đã thấy| D{"Có đủ điều kiện bắt đầu request?"}
  D -->|Chưa| E["Ví dụ: lazy image chưa gần viewport"]
  D -->|Có| F["Lập lịch tải theo chính sách trình duyệt"]
  G["fetchpriority high / auto / low"] -.-> F
  F --> H["Cache, connection, mạng, HTTP response"]
  H --> I{"Thành công?"}
  I -->|Không| J["Báo lỗi và dùng nội dung thay thế nếu có"]
  I -->|Có| K["Giải mã ảnh / parse CSS / chạy script"]
  K --> L["Cập nhật DOM, layout, hiển thị và tương tác"]
```

Điểm cần nhớ: **mức ưu tiên có thể thay đổi theo thời gian**. Browser có thể nâng mức ưu tiên một ảnh khi layout xác định nó nằm trong vùng nhìn thấy. `fetchpriority` có thể tác động tới mức ưu tiên từ sớm hơn, nhưng không cho tác giả quyền điều khiển toàn bộ bộ lập lịch.

### 2.2. Ưu tiên là tài nguyên khan hiếm

Trong một kết nối mạng hoặc main thread có giới hạn, việc đề nghị tải một tài nguyên sớm hơn có thể ảnh hưởng các tài nguyên khác. Nếu có ba ảnh đều được đánh dấu `high`, tác giả chưa thực sự truyền được **thứ tự cần thiết** giữa chúng; browser phải tiếp tục đánh giá theo heuristic và chính sách nội bộ.

Vì vậy, câu hỏi quan trọng không phải “Tài nguyên này có đáng tải không?” mà là **“Trong lần tải trang cụ thể này, tài nguyên nào cần mạng sớm nhất để người dùng đạt mục tiêu?”**

## 3. `fetchpriority` là gì?

`fetchpriority` là một **thuộc tính HTML dạng enumerated attribute** dùng để cung cấp *Fetch Priority hint* trên những tài nguyên/phần tử có hỗ trợ. Ba giá trị quan trọng:

| Giá trị | Ý định tác giả | Điều không được suy luận |
| --- | --- | --- |
| `high` | Gợi ý tài nguyên quan trọng hơn mức mặc định browser sẽ chọn. | Không có nghĩa “tải trước mọi request khác”. |
| `low` | Gợi ý tài nguyên kém quan trọng hơn mức browser mặc định. | Không có nghĩa “chỉ tải sau khi trang hoàn tất” hoặc không bao giờ tải. |
| `auto` | Không đặt ưu tiên thủ công; cho browser quyết định. | Không đồng nghĩa một mức cố định như “medium” cho mọi loại file. |

Ví dụ:

```html
<img
  src="/images/hero.webp"
  fetchpriority="high"
  width="1200"
  height="675"
  alt="Giảng viên hướng dẫn một lớp học HTML">

<img
  src="/images/footer-decoration.webp"
  fetchpriority="low"
  width="640"
  height="320"
  alt="">
```

Trong đoạn trên, ảnh chính được gợi ý ưu tiên cao; ảnh phụ được gợi ý ưu tiên thấp. Nhưng chỉ có thể đánh giá có hợp lý hay không khi biết **vị trí hai ảnh, cách chúng được dùng và những request khác trên trang**.

### 3.1. Không phải điểm số 0–100

`fetchpriority` không phải một số tuyệt đối:

```html
<!-- Không phải giá trị hợp lệ để yêu cầu ưu tiên 100. -->
<img src="/images/a.webp" fetchpriority="100" alt="Ảnh A">
```

Không có ý nghĩa “ưu tiên 100” trong bộ ba giá trị chuẩn. Với giá trị thiếu, không hợp lệ hoặc không áp dụng, trình duyệt theo quy tắc xử lý thuộc tính, không hứa hành vi mà tác giả tưởng tượng.

### 3.2. `auto` không có nghĩa “tất cả ngang nhau”

```html
<link rel="stylesheet" href="/assets/site.css">
<img src="/images/hero.webp" alt="Ảnh mở đầu bài học">
<img src="/images/icon.webp" alt="">
```

Ngay cả khi không có `fetchpriority`, browser có thể tự ưu tiên stylesheet, ảnh đang hiển thị, script hoặc font theo những chính sách và thời điểm khác nhau. “Không chỉ định” nghĩa là **để trình duyệt chọn**, không phải xóa mọi thứ tự.

### 3.3. Có hỗ trợ không có nghĩa có tác dụng như nhau

Mức độ hỗ trợ và chính sách ưu tiên **phụ thuộc trình duyệt/phiên bản**. Trình duyệt có thể:

- Nhận thuộc tính nhưng quyết định mức ưu tiên nội bộ khác kỳ vọng.
- Thay đổi mức ưu tiên sau khi biết kích thước/hiển thị của ảnh.
- Không áp dụng hint ở những loại request hoặc ngữ cảnh không hỗ trợ.
- Hạn chế số request song song, điều chỉnh theo tình trạng mạng/cache.

Tối ưu fetch priority nên được coi là **tinh chỉnh sau khi đã có HTML và lịch tải hợp lý**, không phải cam kết một thứ tự tuyệt đối.

## 4. Những phần tử HTML nào thường dùng `fetchpriority`?

Trong các trường hợp HTML được chuẩn hóa và sử dụng phổ biến, cần chú ý:

| Phần tử | Tài nguyên liên quan | Ví dụ sử dụng |
| --- | --- | --- |
| `<img>` | Ảnh được chọn qua `src`/`srcset`. | Gợi ý ảnh LCP có độ ưu tiên cao. |
| `<link>` | Một số tài nguyên được liên kết, ví dụ `rel="preload"` hoặc stylesheet. | Preload ảnh nền hero và gợi ý mức ưu tiên. |
| `<script>` | File script ngoài với `src`. | Gợi ý script phân tích/phụ không chiếm mức ưu tiên như script thiết yếu. |

```html
<!-- Ảnh HTML. -->
<img src="/images/hero.webp"
     fetchpriority="high"
     alt="Người học viết HTML">

<!-- Tài nguyên preload. -->
<link rel="preload"
      as="image"
      href="/images/hero-background.webp"
      fetchpriority="high">

<!-- File JavaScript độc lập, chỉ là chức năng phụ. -->
<script async
        src="/assets/optional-analytics.js"
        fetchpriority="low"></script>
```

Lưu ý: `fetchpriority` **không được thêm bừa** vào mọi tag. Ví dụ `<source>` trong `<picture>` không phải nơi đặt `fetchpriority` cho ảnh: **`<img>`** là phần tử ảnh có thuộc tính đó. Với CSS background không có một `alt` hay `fetchpriority` được đặt trực tiếp trên `div` để điều khiển tải URL trong stylesheet.

### 4.1. API Fetch có tùy chọn ưu tiên riêng

Ngoài HTML, một số môi trường hỗ trợ gợi ý ưu tiên khi dùng JavaScript Fetch API:

```js
// Khi môi trường hỗ trợ RequestInit.priority.
fetch("/api/du-lieu-phu", { priority: "low" })
  .then((response) => {
    if (!response.ok) {
      throw new Error("Không lấy được dữ liệu phụ");
    }
    return response.json();
  })
  .then((data) => {
    console.log("Dữ liệu phụ:", data);
  })
  .catch((error) => {
    console.error(error);
  });
```

`priority` ở đây là **tùy chọn của Fetch API**, không phải thuộc tính `fetchpriority` trên `<div>`. Khả năng hỗ trợ và tác động tới lịch tải cần được kiểm tra theo browser. Đoạn code không có nghĩa API ví dụ tồn tại; website thực phải cung cấp endpoint.

### 4.2. Không gắn ưu tiên vào tất cả hình chỉ vì thấy thuộc tính

```html
<!-- Phản ví dụ về lạm dụng: cả ba đều high không có lý do. -->
<img src="/images/hero.webp" fetchpriority="high" alt="Ảnh chính">
<img src="/images/avatar.webp" fetchpriority="high" alt="Ảnh đại diện">
<img src="/images/footer.webp" fetchpriority="high" alt="">
```

Nếu ảnh avatar nhỏ hoặc ảnh footer không nằm trong vùng đầu trang, việc nâng mọi ảnh lên `high` có thể làm mất tác dụng phân biệt ưu tiên và tranh tải với CSS/font/ảnh chính. Nên **để phần lớn request ở `auto`**, chỉ can thiệp sau khi đo được điểm nghẽn.

## 5. Phân biệt fetch priority với khám phá, tải, thực thi và hiển thị

Các kỹ thuật tối ưu có thể cùng xuất hiện nhưng **giải quyết những điểm nghẽn khác nhau**:

| Công cụ/cơ chế | Chủ yếu ảnh hưởng | Không tự bảo đảm |
| --- | --- | --- |
| `fetchpriority` | Đề nghị mức ưu tiên tương đối của fetch. | Request bắt đầu ngay, hình được hiển thị sớm tuyệt đối. |
| `loading="lazy"` trên ảnh | Thời điểm ảnh được yêu cầu so với nhu cầu hiển thị. | Ảnh nằm gần đầu trang sẽ luôn tải ngay. |
| `loading="eager"` | Gợi ý tải ảnh mà không áp dụng chiến lược trì hoãn lazy. | Ưu tiên luôn cao nhất. |
| `decoding="async"` | Gợi ý cách giải mã ảnh so với các hoạt động khác. | Request ảnh được ưu tiên hơn. |
| `rel="preload"` | Khám phá và bắt đầu tải sớm tài nguyên cần ở trang hiện tại. | Tài nguyên được thực thi ngay hoặc được sử dụng đúng URL. |
| `rel="preconnect"` | Chuẩn bị kết nối tới origin có khả năng dùng sớm. | Tải tài nguyên cụ thể. |
| `rel="dns-prefetch"` | Gợi ý phân giải DNS trước. | Thiết lập toàn bộ kết nối hoặc tải file. |
| `rel="prefetch"` | Gợi ý lấy tài nguyên cho một lần dùng/navigation có thể xảy ra sau. | Thay thế preload của trang hiện tại. |
| `async`/`defer` cho script | Lập lịch parser/script execution theo kiểu script. | Fetch của script có priority tự động như tác giả nghĩ. |
| `type="module"` / `modulepreload` | Cách tải module graph và gợi ý preload module. | Thay thế toàn bộ quy tắc module hoặc tự xử lý lỗi. |

Một thay đổi có ích cần nhắm đúng **nguyên nhân chậm thực tế**. Nếu ảnh LCP bị phát hiện muộn do CSS background, chỉ gắn `fetchpriority="high"` lên một `img` không liên quan sẽ không giải quyết. Nếu request đã đến rất sớm nhưng ảnh giải mã/vẽ muộn, nâng ưu tiên mạng có thể không cải thiện nhiều.

## 6. Trường hợp tiêu biểu: ảnh chính có khả năng là LCP

**Largest Contentful Paint (LCP)** là một chỉ số Core Web Vitals liên quan tới thời điểm phần nội dung lớn nhất đủ điều kiện trong vùng nhìn thấy ban đầu được trình bày. Phần tử LCP có thể là **ảnh hoặc khối văn bản**, tùy nội dung/trang và cách trình duyệt tính toán. Không phải mọi trang đều có ảnh LCP.

Giả sử trang giới thiệu khóa HTML có một ảnh lớn ở đầu trang, được xác minh qua Performance rằng ảnh đó là ứng viên LCP. Markup:

```html
<main>
  <h1>Học HTML cơ bản</h1>
  <p>Tạo trang web có ngữ nghĩa và dễ tiếp cận.</p>

  <img
    src="/images/html-course-hero.webp"
    width="1200"
    height="675"
    fetchpriority="high"
    alt="Người học đang viết HTML và mở kết quả trong trình duyệt">
</main>
```

Ở đây, `fetchpriority="high"` có mục đích rõ: **gợi ý ảnh đầu trang quan trọng hơn mức ưu tiên suy đoán ban đầu**. `width`/`height` giúp trình duyệt suy ra tỷ lệ khung hình, giảm rủi ro bố cục dịch chuyển khi ảnh tải. `alt` giữ thông tin có nghĩa khi người dùng không nhìn thấy ảnh.

### 6.1. Tại sao ảnh đầu trang có thể được nâng ưu tiên muộn?

Browser có thể phát hiện URL của ảnh trong HTML tương đối sớm, nhưng chưa biết nó có nằm trong viewport hoặc chiếm kích thước lớn hay không cho tới khi đánh giá CSS/layout. `fetchpriority="high"` giúp tác giả truyền tín hiệu sớm rằng đây là một tài nguyên cần chú ý.

Tuy nhiên, việc browser thực sự thay đổi ưu tiên ra sao là **điều kiện triển khai**. Bạn phải kiểm tra Network và LCP trước/sau trên trình duyệt cần hỗ trợ.

### 6.2. Không chọn ảnh LCP chỉ bằng cách nhìn source

Một ảnh lớn trong code chưa chắc là LCP:

- CSS có thể giấu ảnh trên mobile.
- Một khối heading lớn có thể trở thành LCP.
- Ảnh có thể nằm ngoài viewport hoặc bên trong một tab chưa mở.
- LCP ứng viên có thể thay đổi trong quá trình tải, trước khi người dùng tương tác.
- Một ảnh khác trong hero hoặc background có thể được trình bày lớn hơn.

Trước khi nâng ưu tiên, **xác định phần tử LCP thực tế** qua công cụ đo; đừng gắn `high` cho ảnh đầu tiên chỉ vì nó đứng trước trong HTML.

### 6.3. Khi ảnh chính đã tải sớm, ưu tiên cao thêm có thể không giúp

Giả sử Network cho thấy request hero đã bắt đầu gần đầu quá trình tải và hoàn thành nhanh, nhưng LCP vẫn muộn vì:

- Main thread đang bị script tính toán nặng chiếm.
- CSS cần thiết chưa hoàn tất.
- Ảnh chưa được giải mã hoặc bố cục chưa sẵn sàng.
- Font hoặc đoạn text lớn mới là phần tử LCP.

Trong các trường hợp đó, `fetchpriority="high"` có thể **không tác động đáng kể tới nút thắt**. Tối ưu đúng cần nhìn cả **giai đoạn phát hiện, tải, giải mã và render**.

### 6.4. Đừng vô hiệu hóa tiết kiệm tài nguyên của browser vô cớ

Một trang có nhiều ảnh ở đầu trang có thể có các heuristic tối ưu riêng. Việc tác giả nâng toàn bộ lên `high` làm browser mất một số tín hiệu phân biệt; nếu nguồn ảnh lớn hoặc mạng hạn chế, request quan trọng khác có thể bị tranh băng thông. Hãy chọn **một số rất ít ứng viên được đo là quan trọng**.

## 7. `fetchpriority="high"` và `loading="lazy"`: không phải hai lệnh tương đương

Đây là nhầm lẫn gây tác dụng ngược phổ biến nhất:

```html
<!-- Mẫu dễ gây hiểu sai cho ảnh hero đang hiện ngay. -->
<img
  src="/images/hero.webp"
  loading="lazy"
  fetchpriority="high"
  alt="Ảnh mở đầu">
```

Tác giả có thể tưởng `high` sẽ “thắng” `lazy` và ép ảnh tải ngay. Nhưng hai thuộc tính điều khiển **khía cạnh khác nhau**:

- `loading="lazy"` báo browser **có thể hoãn việc bắt đầu tải** tới khi ảnh cần thiết/gần viewport theo chính sách của nó.
- `fetchpriority="high"` gợi ý **ưu tiên tương đối khi request đủ điều kiện và được xử lý**.

Vì vậy, một ảnh `lazy` có thể vẫn **chưa được yêu cầu** cho đến khi thỏa điều kiện lazy loading; `high` không phải thay thế cho `eager`.

### 7.1. Mẫu cho ảnh LCP đã xác minh

```html
<img
  src="/images/hero.webp"
  loading="eager"
  fetchpriority="high"
  width="1280"
  height="720"
  alt="Minh họa trang khóa học HTML">
```

Hoặc có thể **bỏ `loading`** để sử dụng hành vi mặc định phù hợp cho ảnh đầu trang. Khi đã xác minh đây là ảnh LCP và không cần lazy load, ưu tiên cao có thể là một tín hiệu hữu ích.

### 7.2. Mẫu cho ảnh ở cuối bài

```html
<section aria-labelledby="gallery-heading">
  <h2 id="gallery-heading">Thư viện ảnh minh họa</h2>

  <img
    src="/images/example-01.webp"
    loading="lazy"
    width="800"
    height="450"
    alt="Ảnh chụp mã HTML trong trình soạn thảo">

  <img
    src="/images/example-02.webp"
    loading="lazy"
    width="800"
    height="450"
    alt="Ảnh chụp kết quả HTML trong trình duyệt">
</section>
```

Ở đây **không cần `fetchpriority="low"` mặc định cho mọi ảnh lazy**. Browser đã có tín hiệu hoãn tải và có thể ưu tiên hợp lý khi ảnh tiến gần viewport. Chỉ thêm `low` khi có dữ liệu cho thấy điều đó hữu ích với trang cụ thể.

### 7.3. `loading` không thay nội dung thay thế

Ngay cả khi một ảnh được tải muộn, `alt` vẫn phải đúng theo mục đích. Với ảnh chứa thông tin quan trọng, cần cân nhắc đưa thông tin đó vào **văn bản HTML** để người dùng có thể đọc khi tải chậm/hỏng. Không giải quyết độ bền nội dung bằng cách chỉ nâng mức ưu tiên mạng.

## 8. `decoding` và kích thước ảnh: khác đường tải

Ví dụ:

```html
<img
  src="/images/hero.webp"
  width="1200"
  height="675"
  decoding="async"
  fetchpriority="high"
  alt="Người học quan sát cây DOM trong DevTools">
```

Hai thuộc tính có mục đích khác nhau:

- `fetchpriority="high"`: gợi ý lịch **fetch request** của ảnh.
- `decoding="async"`: gợi ý trình duyệt về việc **giải mã ảnh** không nhất thiết phải đồng bộ với bước trình bày khác.

Không phải cứ dùng `decoding="async"` thì ảnh sẽ tải sớm hơn. Cũng không phải cứ `fetchpriority="high"` thì trình duyệt bắt buộc giải mã tức thì.

### 8.1. Kích thước nội tại và CSS

```html
<img
  src="/images/diagram.webp"
  width="960"
  height="540"
  alt="Sơ đồ cấu trúc tài liệu: html chứa head và body">
```

Khai báo `width`/`height` phù hợp và dùng CSS responsive:

```css
img {
  max-width: 100%;
  height: auto;
}
```

giúp giữ tỷ lệ khung hình và hạn chế dịch chuyển bố cục. Điều này **khác** với ưu tiên fetch. Một trang có thể tải ảnh nhanh nhưng vẫn bị CLS do thiếu kích thước; hoặc có CLS thấp nhưng LCP muộn do ảnh tải chậm.

### 8.2. Kích thước tệp vẫn quan trọng

Đánh dấu một ảnh 5 MB là `high` không làm ảnh nhỏ đi. Hãy chọn định dạng/phương pháp nén, kích thước phù hợp, cache và CDN theo nhu cầu thực tế. Trong nhiều tình huống, **giảm số byte** hoặc chọn ảnh nguồn đúng kích thước có ích hơn tăng fetch priority.

Không có một định dạng “tốt nhất cho mọi ảnh”: ảnh chụp, đồ họa, ảnh có độ trong suốt và độ tương thích trình duyệt có yêu cầu khác nhau.

## 9. Ảnh responsive: đặt hint ở `img`, không phải từng `source`

Khi dùng `srcset`, browser chọn một nguồn ảnh phù hợp với kích thước hiển thị và mật độ điểm ảnh.

```html
<img
  src="/images/classroom-960.webp"
  srcset="
    /images/classroom-480.webp 480w,
    /images/classroom-960.webp 960w,
    /images/classroom-1440.webp 1440w"
  sizes="(max-width: 640px) 100vw, 960px"
  width="960"
  height="540"
  loading="eager"
  fetchpriority="high"
  alt="Giáo viên hướng dẫn học viên soạn trang HTML">
```

Một giá trị `fetchpriority` trên **`img`** áp dụng cho nguồn ảnh được chọn theo quy tắc của trình duyệt. Không cần gắn `high` lên từng URL trong `srcset`.

### 9.1. Với `picture`, `source` không có cùng vai trò

```html
<picture>
  <source
    media="(max-width: 640px)"
    srcset="/images/classroom-mobile.webp">
  <source
    media="(min-width: 641px)"
    srcset="/images/classroom-desktop.webp">
  <img
    src="/images/classroom-desktop.webp"
    width="960"
    height="540"
    fetchpriority="high"
    alt="Nhóm học viên thực hành HTML trong lớp">
</picture>
```

Ở đây `fetchpriority` và `alt` nằm ở **`img`**. Các `source` cung cấp các ứng viên theo media/type nhưng không phải nơi đặt `fetchpriority` của phần tử ảnh.

### 9.2. Art direction có thể khiến preload sai nguồn

Trên mobile, browser chọn `classroom-mobile.webp`; trên desktop, chọn `classroom-desktop.webp`. Nếu bạn thêm vô điều kiện:

```html
<!-- Dễ tải thừa nếu browser thực tế chọn ảnh khác. -->
<link rel="preload"
      as="image"
      href="/images/classroom-desktop.webp">
```

trang mobile có nguy cơ preload ảnh desktop rồi **lại tải ảnh mobile**, tốn băng thông. `fetchpriority="high"` trên `img` không gây tải thừa theo cách đó vì nó gắn với **request ảnh được browser chọn**; preload cần được thiết kế chính xác hơn.

### 9.3. Khi dùng preload cho ảnh responsive

Một cách khai báo ứng viên responsive trong preload, khi browser hỗ trợ:

```html
<link
  rel="preload"
  as="image"
  imagesrcset="
    /images/hero-480.webp 480w,
    /images/hero-960.webp 960w,
    /images/hero-1440.webp 1440w"
  imagesizes="(max-width: 640px) 100vw, 960px"
  fetchpriority="high">
```

Sau đó ảnh thật cần dùng tập ứng viên và điều kiện kích thước **tương ứng**:

```html
<img
  src="/images/hero-960.webp"
  srcset="
    /images/hero-480.webp 480w,
    /images/hero-960.webp 960w,
    /images/hero-1440.webp 1440w"
  sizes="(max-width: 640px) 100vw, 960px"
  fetchpriority="high"
  width="960"
  height="540"
  alt="Người học sử dụng trình duyệt để kiểm tra trang HTML">
```

**Điều kiện quan trọng:** `imagesrcset`/`imagesizes` cho preload có hỗ trợ tùy browser; cần kiểm tra candidate thực sự được chọn và số request thực tế. Tránh preload toàn bộ các kích thước và hy vọng browser tự bỏ qua hết tệp không cần dùng.

### 9.4. Chỉ preload ảnh thật sự được dùng sớm

Ngay cả khi các giá trị khớp, preload một ảnh bên dưới nhiều màn hình có thể chiếm mạng của ảnh LCP/CSS. Responsive preload **không phải** cách tự động tối ưu toàn bộ thư viện ảnh; nó dành cho tài nguyên thật sự cần phát hiện sớm.

## 10. Ảnh nền CSS: thay đổi thời điểm phát hiện quan trọng hơn chỉ tăng mức ưu tiên

Một hero có thể được vẽ qua CSS:

```html
<section class="hero" aria-labelledby="hero-title">
  <h1 id="hero-title">Học HTML từ nền tảng</h1>
  <p>Thực hành cấu trúc trang, liên kết và biểu mẫu.</p>
</section>
```

```css
.hero {
  background-image: url("/images/hero-background.webp");
  background-size: cover;
  background-position: center;
}
```

Tài nguyên background có thể chỉ được browser phát hiện sau khi CSS liên quan được tải, phân tích và xác định cần áp dụng. Nếu ảnh này thật sự là ứng viên LCP và việc phát hiện muộn là vấn đề, một preload trong `head` có thể hữu ích:

```html
<head>
  <link
    rel="preload"
    as="image"
    href="/images/hero-background.webp"
    fetchpriority="high">
  <link rel="stylesheet" href="/assets/site.css">
</head>
```

Đây là **kết hợp hai kỹ thuật**:

1. `rel="preload"` giúp **phát hiện và bắt đầu lấy tài nguyên sớm**.
2. `fetchpriority="high"` gợi ý **mức ưu tiên tương đối** cho request preload đó.

Chỉ `fetchpriority="high"` không thể gắn trực tiếp lên `section` để yêu cầu ảnh nền được fetch cao. Với một ảnh trang trí thuần túy, **không nên mặc định preload high** chỉ vì nó ở hero; giá trị thị giác và việc nó có là LCP hay không phải được đánh giá.

### 10.1. Preload phải trùng tài nguyên thực sự được CSS dùng

Nếu link preload là `/images/hero-background.webp` nhưng CSS lại dùng `/images/hero-background-v2.webp`, trình duyệt có thể tải **cả hai**. Tương tự, các khác biệt về URL, query string, kiểu request, CORS/credentials hoặc điều kiện media có thể khiến preload **không được tái sử dụng**.

Hãy kiểm tra **Network**: một request preload có được dùng cho ảnh thật hay không? Có cảnh báo “preloaded resource was not used” hoặc tải cùng nội dung hai lần không? Không dựa vào giả định rằng tên tệp gần giống nhau là đủ.

### 10.2. Background trang trí cần thông tin bằng HTML

`background-image` không có `alt` như `img`. Nếu background chứa chữ “Đăng ký trước ngày 20/12” mà văn bản đó không xuất hiện nơi khác, preload và fetch priority **không giải quyết trợ năng**. Hãy viết thời hạn trong HTML:

```html
<section class="banner">
  <h2>Thời hạn đăng ký</h2>
  <p>
    Đăng ký trước ngày
    <time datetime="2026-12-20">20/12/2026</time>.
  </p>
</section>
```

Khi ảnh/CSS lỗi, nội dung vẫn đọc được. Đây là mục tiêu của mô-đun WEB_HTML bên cạnh tối ưu tải tài nguyên.

## 11. Script: fetch priority không thay đổi việc chặn parser hoặc thứ tự thực thi

Một file script có thể quan trọng với trải nghiệm người dùng. Tuy nhiên, **mức ưu tiên tải JS** và **khi JavaScript được phép thực thi** là hai quyết định khác nhau.

### 11.1. Classic script không `async`/`defer` vẫn có thể chặn parser

```html
<head>
  <script
    src="/assets/large-classic.js"
    fetchpriority="low"></script>
</head>
<body>
  <main>
    <h1>Bài học HTML</h1>
    <p>Đoạn nội dung phía sau script.</p>
  </main>
</body>
```

Trong trường hợp **classic parser-inserted script** không `async`/`defer`, parser phải dừng ở vị trí script trong quá trình phân tích để đợi tải/thực thi (và các stylesheet chặn script liên quan). `fetchpriority="low"` **không biến script thành non-blocking**.

Ngược lại, việc hạ ưu tiên file JS mà parser cần chờ **có thể làm tình hình xấu hơn**: request được xử lý kém khẩn cấp trong khi DOM phía sau đang bị chặn. Đó là lý do không nên nghĩ “JS nặng thì gắn `low` cho tiết kiệm” mà không xét parser.

### 11.2. Gợi ý ưu tiên thấp cho script độc lập

```html
<script
  async
  src="/assets/nonessential-analytics.js"
  fetchpriority="low"></script>
```

Với một script độc lập, không cần chặn parser hoặc chạy theo thứ tự file khác, `async` có thể phù hợp. `fetchpriority="low"` gợi ý rằng request kém quan trọng về mức ưu tiên tương đối.

**Không đảm bảo:** `async` script vẫn có thể thực thi trong lúc parser đang làm việc nếu file đã sẵn sàng. Khi thực thi, nó có thể chiếm main thread; `low` không đảm bảo JavaScript chỉ chạy sau khi người dùng tương tác xong. Nếu logic không thiết yếu, cần thiết kế thời điểm **khởi tạo** độc lập ngoài fetch priority.

### 11.3. `defer` điều khiển thời điểm chạy, không phải một mức ưu tiên mạng

```html
<script
  defer
  src="/assets/page-enhancement.js"></script>
```

Với classic external script, `defer` cho phép parser tiếp tục trong lúc file được tải; code chạy sau khi phân tích HTML, trước `DOMContentLoaded` theo điều kiện của cơ chế. Không có nghĩa request `defer` luôn ở mức `low` hoặc `high` cố định.

Nếu có bằng chứng một script đang cạnh tranh mạng không hợp lý, có thể thử điều chỉnh `fetchpriority`. Nhưng phải **giữ nguyên yêu cầu phụ thuộc DOM và thứ tự thực thi** khi so sánh.

### 11.4. Kết hợp thuộc tính cần xét toàn bộ

| Markup | Điều cần hiểu |
| --- | --- |
| `<script src="/critical.js"></script>` | Classic external script thông thường có thể chặn parser. |
| `<script src="/critical.js" fetchpriority="high"></script>` | Gợi ý tải cao hơn; vẫn có tính chặn parser như trước. |
| `<script defer src="/app.js"></script>` | Parser không chờ theo cách classic sync; thực thi sau parse theo cơ chế defer. |
| `<script defer src="/app.js" fetchpriority="low"></script>` | Có thể hạ tương đối request; nếu app cần sớm, có thể trì hoãn `DOMContentLoaded`/tính năng. |
| `<script async src="/metrics.js" fetchpriority="low"></script>` | Không cần thứ tự source; hint thấp cho file không thiết yếu. |
| `<script type="module" src="/main.js"></script>` | Có hành vi module và dependency graph, không suy đồng nhất classic sync. |

### 11.5. Một script có thể “tải nhanh nhưng chạy chậm”

Ví dụ JS 10 KB tải rất nhanh nhưng chứa vòng lặp đồng bộ nặng. Khi đó vấn đề có thể là **thời gian thực thi main thread**, không phải ưu tiên mạng. Nâng `fetchpriority="high"` không làm vòng lặp nhanh hơn.

Hãy xem **Performance → Evaluate Script/long tasks** để xác định thời gian JS chạy, bên cạnh Network để xem thời gian request.

## 12. CSS: stylesheet quan trọng, nhưng không cứ cao là tốt

Một stylesheet trong `head` thường ảnh hưởng việc trang có thể hiển thị đúng bố cục. Trình duyệt có thể tự áp mức ưu tiên cao cho stylesheet quan trọng; do đó một hint `high` thủ công **không nhất thiết thay đổi đáng kể** lịch tải.

```html
<head>
  <link
    rel="stylesheet"
    href="/assets/main.css">
</head>
```

Nếu `main.css` được browser ưu tiên hợp lý ngay từ đầu, thêm `fetchpriority="high"` không có tác dụng đáng kể. Nếu CSS bị trì hoãn do đặt sau quá nhiều markup, link bị tạo muộn bằng JavaScript hoặc CSS `@import` nhiều tầng, giải pháp có thể nằm ở **đường khám phá tài nguyên**.

### 12.1. Đừng hạ ưu tiên CSS chặn hiển thị để nhường ảnh

```html
<!-- Có thể phản tác dụng nếu đây là CSS thiết yếu cho phần đầu trang. -->
<link
  rel="stylesheet"
  href="/assets/critical-layout.css"
  fetchpriority="low">
```

Nếu CSS này cần thiết cho bố cục/hiển thị đầu trang hoặc chặn script quan trọng, hạ ưu tiên có thể làm chậm toàn bộ mốc hiển thị, dù ảnh được tải nhanh hơn. **Ưu tiên không chỉ xét từng request độc lập**; cần xét đường phụ thuộc.

### 12.2. CSS không thiết yếu không nhất thiết cần `fetchpriority="low"`

Một stylesheet chỉ dành cho in:

```html
<link
  rel="stylesheet"
  href="/assets/print.css"
  media="print">
```

`media="print"` thể hiện **điều kiện áp dụng stylesheet**, còn fetch priority là một gợi ý khác. Browser có thể tự xử lý mức ưu tiên của stylesheet không khớp media khác với stylesheet đang cần hiển thị.

Hãy dùng đúng ngữ nghĩa `media` trước; chỉ thêm `fetchpriority` nếu có bằng chứng đo thực tế. Không lấy `low` thay cho `media` và không coi hai thuộc tính tương đương.

### 12.3. Vòng phụ thuộc CSS → script → HTML

Trong một số bối cảnh:

```html
<link rel="stylesheet" href="/assets/site.css">
<script src="/assets/init-classic.js"></script>
<main><h1>Nội dung bài học</h1></main>
```

Classic script ở giữa có thể phải đợi stylesheet phù hợp gặp trước, đồng thời parser chờ script. Hạ priority CSS hoặc JS không đúng lúc có thể kéo dài chuỗi chờ. Tối ưu thường hữu ích hơn là **loại bỏ/chuyển vị trí script đồng bộ không cần thiết**, rồi mới tinh chỉnh mức ưu tiên request.

## 13. `rel="preload"` và `fetchpriority`: bổ trợ nhưng có nguy cơ tải thừa

`preload` và fetch priority thường được dùng cùng nhau cho tài nguyên quan trọng phát hiện muộn. Nhưng chúng can thiệp vào **hai trục riêng**:

```html
<link
  rel="preload"
  as="image"
  href="/images/diagram-key.webp"
  fetchpriority="high">
```

Trình duyệt có thể:

1. Phát hiện URL từ link preload sớm trong `head`.
2. Bắt đầu request theo chính sách preload.
3. Áp dụng gợi ý ưu tiên cao khi việc fetch được lên lịch.
4. Sau đó **tái sử dụng response** nếu phần tử ảnh thật có request tương thích.

Nhưng preload **không bảo đảm** bước 4. Nếu browser không dùng tài nguyên preload cho lần hiển thị thực, request đã tiêu băng thông vô ích.

### 13.1. Khi nào preload không cần thiết?

Một ảnh `<img>` xuất hiện rất sớm trong HTML có thể đã được preload scanner/browser phát hiện đủ nhanh. Đặt thêm preload có thể chỉ tăng độ phức tạp mà không cải thiện LCP.

Hãy bắt đầu bằng cách kiểm tra **request hero bắt đầu ở thời điểm nào**. Nếu đã được phát hiện sớm nhưng mức ưu tiên ban đầu thấp, thử `fetchpriority="high"` trên `img` **trước khi** thêm preload trùng lặp.

### 13.2. Khi nào preload có thể đáng cân nhắc?

- Ảnh CSS background được xác định là **phần tử LCP**, CSS/selector khiến URL được biết muộn.
- Ảnh quan trọng do markup động hoặc tài nguyên khác giới thiệu muộn, nhưng vẫn có thể xác định URL **một cách ổn định** từ server.
- Font thiết yếu cho phần đầu trang, khi chiến lược preload font và `crossorigin` đúng.
- Một tài nguyên khác thật sự cần sớm, được xác minh bằng Network/Performance.

Không phải mọi mục trên đều cần `fetchpriority="high"`. **Preload** có thể đã đủ hoặc browser có quy tắc ưu tiên nội bộ phù hợp; đo để chọn.

### 13.3. Preload font phải chú ý kiểu tài nguyên và CORS

Ví dụ minh họa chiến lược tải font:

```html
<link
  rel="preload"
  href="/fonts/learning-sans.woff2"
  as="font"
  type="font/woff2"
  crossorigin>
```

Đây là ví dụ về **preload**, không bắt buộc gắn `fetchpriority`. Font preload có yêu cầu khớp kiểu request/CORS với cách font được sử dụng; nếu không, có nguy cơ tải trùng. Không preload nhiều biến thể font khi chưa biết chúng có được dùng trong viewport đầu hay không.

### 13.4. Phân biệt preload với preconnect và dns-prefetch

```html
<!-- Chuẩn bị kết nối, không yêu cầu một file cụ thể. -->
<link rel="preconnect" href="https://static.example.org">

<!-- Gợi ý phân giải DNS, không tải nội dung. -->
<link rel="dns-prefetch" href="//static.example.org">
```

Hai gợi ý này **không** tương đương một request ảnh có `fetchpriority="high"` và **không** thay preload của một tài nguyên cụ thể. Chỉ preconnect tới một số origin thật sự quan trọng: kết nối sớm có chi phí tài nguyên riêng.

### 13.5. Không hiểu `prefetch` là preload ưu tiên thấp của cùng trang

```html
<!-- Tài nguyên có thể hữu ích cho điều hướng tương lai. -->
<link rel="prefetch" href="/chuong-tiep-theo">
```

Mục đích của prefetch thường gắn với **khả năng dùng trong tương lai** theo chính sách browser. Trong khi đó, `rel="preload"` nói rằng **trang hiện tại** sẽ cần một tài nguyên. Gắn `fetchpriority="high"` vào một tài nguyên không chắc sẽ dùng có thể làm nghẽn request cốt lõi; đừng hoán đổi hai khái niệm.

### 13.6. Một bảng quyết định nhanh

| Tình huống đo được | Hướng cải thiện nên thử trước | Vì sao? |
| --- | --- | --- |
| Ảnh LCP là `img` sớm trong HTML nhưng request ban đầu kém ưu tiên | `fetchpriority="high"` trên `img`. | Vấn đề là **ưu tiên**, không hẳn khám phá. |
| Ảnh LCP là CSS background bị phát hiện muộn | Preload đúng URL; cân nhắc `high`. | Vấn đề là **phát hiện URL**. |
| Ảnh nằm nhiều màn hình phía dưới tải sớm | `loading="lazy"` khi phù hợp. | Vấn đề là **tải quá sớm**. |
| JS tùy chọn tải sớm làm cạnh tranh mạng | Phân tích dependency; cân nhắc `async` và `low`. | Cần xử lý cả **thứ tự chạy** lẫn mức ưu tiên. |
| Stylesheet quan trọng tải chậm và cản hiển thị | Xem vị trí `link`, trọng lượng CSS và phụ thuộc. | Thêm `high` chưa chắc vượt ưu tiên browser đã chọn. |
| Nhiều request preload không được dùng | Bỏ hoặc sửa preload. | Tải thừa có thể làm LCP xấu hơn. |
| Image request xong sớm nhưng LCP vẫn muộn | Kiểm tra decode/layout/long tasks. | Không phải nút thắt fetch priority. |

## 14. Những giới hạn không thể vượt bằng gợi ý ưu tiên

### 14.1. Browser giữ quyền quyết định

`fetchpriority` là **hint**, vì vậy browser có thể không áp dụng theo đúng mức tác giả yêu cầu. Mức ưu tiên hiệu dụng phụ thuộc tài nguyên, browser, thời điểm phát hiện, cache, kết nối và thuật toán nội bộ. Không có API HTML đơn giản nào cho phép tác giả “đặt request này luôn là số 1 trên toàn mạng”.

### 14.2. Chưa phát hiện tài nguyên thì chưa có request để nâng

Nếu ảnh chỉ được tạo sau thao tác người dùng:

```js
function showPhoto() {
  const img = document.createElement("img");
  img.src = "/images/photo.webp";
  img.alt = "Ảnh minh họa cho bài học";
  document.querySelector("#gallery").append(img);
}
```

Việc gắn `img.fetchPriority = "high"` lúc tạo node (nếu browser hỗ trợ) không khiến ảnh được fetch **trước khi** ứng dụng quyết định tạo/đặt URL, trừ khi có chiến lược phát hiện trước riêng. Cũng không nên preload ảnh người dùng **có thể sẽ không bao giờ mở**.

### 14.3. Không có băng thông thì ưu tiên không làm mạng nhanh hơn

Một đường truyền mất kết nối, server không đáp ứng, DNS lỗi hoặc request bị chặn sẽ **không trở nên thành công** chỉ vì hint `high`. HTML cần xử lý lỗi với alt, nội dung chữ, tài liệu thay thế hoặc giao diện phản hồi phù hợp.

### 14.4. Không kiểm soát tuyệt đối HTTP/2, HTTP/3 hoặc máy chủ

Lịch trình request phụ thuộc cả client, protocol, intermediaries, server và cách tài nguyên được phân phối. `fetchpriority` không phải một cam kết rằng server sẽ **phục vụ request theo thứ tự tuyệt đối** hoặc các tầng mạng đều ưu tiên như nhau.

Không suy luận rằng giá trị HTML tương ứng một-một với một con số priority cố định trong HTTP. Nếu cần nghiên cứu giao thức sâu, phải đo request và hiểu chính sách triển khai thực tế.

### 14.5. Mức ưu tiên trên Network có thể thay đổi

Browser có thể nâng một ảnh lên mức cao hơn sau khi xác nhận nó đang hiển thị, hoặc tự đánh giá lại khi tình trạng trang thay đổi. Vì vậy, khi DevTools có cột **Priority**, hãy kiểm tra **initial priority và final priority** nếu công cụ cho phép, không chỉ xem một nhãn cuối rồi kết luận hint vô dụng.

### 14.6. Không được phá trải nghiệm người dùng khác để giảm LCP

Một chiến lược làm LCP sớm hơn nhưng khiến nút đăng ký không dùng được, văn bản không hiện hoặc biểu mẫu mất nhãn là **không đạt mục tiêu** của WEB_HTML. Cần cân bằng hiệu năng, khả năng tiếp cận, tải lỗi và tác vụ thực sự.

## 15. Kiểm tra hiệu quả bằng DevTools thay vì đoán

Không nên chỉ đọc markup rồi tuyên bố `fetchpriority="high"` “làm nhanh hơn 30%”. Để đánh giá, cần kiểm tra **request nào được ưu tiên**, **khi nào nó bắt đầu** và **người dùng có thấy nội dung quan trọng sớm hơn** trong điều kiện tương đương không.

### 15.1. Chuẩn bị một phép so sánh công bằng

Trong môi trường thử nghiệm của chính bạn:

1. Xác định **trang và tài nguyên đang nghi là điểm nghẽn**.
2. Ghi lại **phiên bản baseline** chưa điều chỉnh `fetchpriority`.
3. Dùng cùng browser, kích thước viewport, thiết bị hoặc cấu hình CPU/mạng và điều kiện cache.
4. Chỉ thay đổi **một chiến lược** mỗi lần: ví dụ chỉ thêm `fetchpriority="high"` vào ảnh LCP đã xác minh.
5. Tải thử nhiều lần, so sánh phân bố thay vì lấy một lượt duy nhất.
6. Ghi cả **mốc LCP** lẫn **request hero**, CSS, JS và các tài nguyên cạnh tranh.
7. Thử lại với **network throttling** và điều kiện máy yếu nếu đây là môi trường người dùng cần phục vụ.

Nếu cùng lúc bạn đổi ảnh từ JPEG lớn sang WebP nhỏ, thêm preload, di chuyển script và thêm `fetchpriority`, bạn **không thể gán toàn bộ cải thiện cho riêng fetch priority**.

### 15.2. DevTools → Network

Các thông tin hữu ích tùy browser/công cụ:

| Trường thông tin | Dùng để trả lời |
| --- | --- |
| **Name/URL** | Tài nguyên nào thực sự được tải? Có đúng source mobile/desktop không? |
| **Initiator** | Request được phát hiện từ HTML, CSS, preload hay script? |
| **Start Time/Waterfall** | Request bắt đầu trước hay sau tài nguyên khác? |
| **Priority** | Browser hiện đang gắn mức ưu tiên nào, nếu DevTools hiển thị? |
| **Timing** | Thời gian xếp hàng, kết nối, chờ response, nhận dữ liệu ra sao? |
| **Size/Transferred** | Có phải ảnh quá nặng hoặc lặp request? |
| **Status** | Có 404, 5xx, lỗi mạng hoặc bị chặn không? |

Với Chrome DevTools, có thể bật cột **Priority** từ bảng Network nếu phiên bản công cụ cung cấp; một số giao diện có thể cho xem **initial priority** và ưu tiên sau khi được điều chỉnh. Những nhãn DevTools như “High”, “Low” là **cách hiển thị chính sách browser**, không bảo đảm giống nhau trên mọi browser.

### 15.3. DevTools → Performance và LCP

Để kiểm tra tác động người dùng:

1. Ghi một lượt tải trang ở Performance.
2. Quan sát mốc **Largest Contentful Paint**.
3. Xác định phần tử nào là ứng viên LCP thực tế.
4. Xem tài nguyên ảnh của phần tử đó **đã được phát hiện và tải khi nào**.
5. Nếu request đã nhanh mà LCP muộn, kiểm tra main-thread tasks, layout và giai đoạn render.
6. So sánh với lượt không dùng hint trong cùng điều kiện.

LCP có thể thay đổi ứng viên trong quá trình tải; số liệu công cụ phòng thí nghiệm và dữ liệu người dùng thực tế (**field data**) có thể khác nhau. Không dùng một trace để đại diện mọi mạng/thiết bị.

### 15.4. Có thể quan sát LCP trong JavaScript không?

Trong môi trường hỗ trợ PerformanceObserver và entry tương ứng, đoạn kiểm tra minh họa:

```js
if ("PerformanceObserver" in window) {
  try {
    const observer = new PerformanceObserver((entryList) => {
      for (const entry of entryList.getEntries()) {
        console.log({
          name: entry.name,
          startTime: entry.startTime,
          element: entry.element,
          url: entry.url
        });
      }
    });

    observer.observe({
      type: "largest-contentful-paint",
      buffered: true
    });
  } catch (error) {
    console.warn("Không hỗ trợ quan sát LCP:", error);
  }
}
```

Đây là **công cụ học tập/quan sát**, không phải hệ thống RUM hoàn chỉnh. Một số trình duyệt không hỗ trợ entry hoặc có giới hạn về thời điểm/bảo mật, LCP có thể có nhiều ứng viên, và thông tin cuối cùng cần được xử lý theo lifecycle/interaction. Không tuyên bố log đầu tiên chính là **LCP cuối cùng của trải nghiệm người dùng**.

### 15.5. Resource Timing không cung cấp một “thước đo ưu tiên” chuẩn

```js
const resources = performance.getEntriesByType("resource");
const hero = resources.find(
  (entry) => entry.name.includes("/images/hero.webp")
);

if (hero) {
  console.log({
    startTime: hero.startTime,
    duration: hero.duration,
    transferSize: hero.transferSize
  });
}
```

Resource Timing có thể giúp xem một số thời điểm và byte truyền, với giới hạn bảo mật đối với tài nguyên cross-origin. Nhưng **không được giả định** mỗi `PerformanceResourceTiming` luôn có một trường `priority` chuẩn để đọc được mức `high/low` do browser thực thi.

Muốn xem priority nội bộ, dùng công cụ Network của trình duyệt nếu có; muốn biết hiệu quả người dùng, đo LCP và tác vụ thực.

### 15.6. Cách diễn giải kết quả không vội kết luận

Giả sử thử nghiệm (số liệu **minh họa**, không phải benchmark thật) cho thấy:

- Baseline: LCP là **3,1 giây**.
- Bản gợi ý ảnh hero `high`: LCP là **2,8 giây**.
- Browser bắt đầu request hero tương tự thời điểm cũ nhưng mức ưu tiên ban đầu cao hơn.

Đây là **bằng chứng gợi ý** rằng thay đổi có thể hữu ích trong cấu hình thử, nhưng chưa chứng minh quan hệ nhân quả trên mọi thiết bị. Cần kiểm tra nhiễu do cache, tải server, điều kiện CPU, tài nguyên khác và số lượt chạy.

Nếu LCP không đổi, đó không tự động có nghĩa thuộc tính `fetchpriority` “không hoạt động”; có thể **điểm nghẽn của LCP nằm ở nơi khác**.

## 16. Ví dụ HTML hoàn chỉnh: chọn một ảnh chính để ưu tiên

Trang minh họa sau có:

- Heading, giới thiệu và form đăng ký **có sẵn trong HTML**.
- Một ảnh đại diện lớn ở đầu trang, được **giả định đã xác minh là ảnh LCP** trong điều kiện dùng của ví dụ.
- Một ảnh thông tin ở cuối bài, phù hợp để tải lười khi nằm xa viewport.
- Một họa tiết trang trí không mang nội dung cốt lõi.
- Một file phân tích độc lập **không thiết yếu**, được gợi ý ưu tiên thấp.
- Liên kết mở tài liệu dạng văn bản, dùng được khi các hình ảnh không tải.

Các URL `/images/…`, `/assets/…`, `/dang-ky` và `/huong-dan` là **đường dẫn giả định trong môi trường học tập**. Trang thực tế cần có các tài nguyên đó; form phải có backend xác thực/kiểm tra phù hợp.

### 16.1. Tài liệu HTML

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Học HTML có ngữ nghĩa</title>

    <style>
      body {
        max-width: 52rem;
        margin: 1.5rem auto;
        padding: 0 1rem;
        font: 1rem/1.6 system-ui, sans-serif;
      }
      img {
        max-width: 100%;
        height: auto;
      }
      .hero {
        padding-block: 1rem;
      }
      .course-image {
        display: block;
        width: 100%;
      }
      .gallery {
        margin-top: 5rem;
      }
      :where(a, input, button):focus-visible {
        outline: 3px solid #155e75;
        outline-offset: 3px;
      }
    </style>

    <!-- Chỉ dành cho tính năng phụ, không cần DOM để render. -->
    <script
      async
      src="/assets/nonessential-analytics.js"
      fetchpriority="low"></script>
  </head>
  <body>
    <a href="#main-content">Bỏ qua điều hướng</a>

    <header>
      <nav aria-label="Điều hướng chính">
        <a href="/">Trang chủ</a>
        <a href="/huong-dan">Hướng dẫn</a>
      </nav>
    </header>

    <main id="main-content" tabindex="-1">
      <section class="hero" aria-labelledby="hero-title">
        <h1 id="hero-title">Học HTML có ngữ nghĩa</h1>
        <p>
          Từ cấu trúc tài liệu đến bảng, biểu mẫu,
          nội dung đa phương tiện và trợ năng.
        </p>

        <img
          class="course-image"
          src="/images/html-hero-960.webp"
          srcset="
            /images/html-hero-480.webp 480w,
            /images/html-hero-960.webp 960w,
            /images/html-hero-1440.webp 1440w"
          sizes="(max-width: 640px) 100vw, 960px"
          width="960"
          height="540"
          loading="eager"
          fetchpriority="high"
          alt="Học viên soạn tài liệu HTML và quan sát DOM trong DevTools">

        <p>
          <a href="/huong-dan">
            Đọc hướng dẫn học HTML bằng văn bản
          </a>.
        </p>
      </section>

      <section aria-labelledby="signup-title">
        <h2 id="signup-title">Đăng ký nhận tài liệu</h2>
        <p>
          Biểu mẫu có thể gửi bằng HTML;
          JavaScript không bắt buộc để nhập thông tin.
        </p>

        <form action="/dang-ky" method="post">
          <label for="email">Email liên hệ</label>
          <input
            id="email"
            name="email"
            type="email"
            autocomplete="email"
            required>
          <button type="submit">Đăng ký</button>
        </form>
      </section>

      <section class="gallery" aria-labelledby="gallery-title">
        <h2 id="gallery-title">Ví dụ thực hành bổ sung</h2>
        <p>
          Phần này không thiết yếu cho việc đọc
          giới thiệu và gửi biểu mẫu ở đầu trang.
        </p>
        <figure>
          <img
            src="/images/html-dom-960.webp"
            loading="lazy"
            width="960"
            height="540"
            alt="Sơ đồ tài liệu HTML với head và body">
          <figcaption>
            Cấu trúc tài liệu HTML được minh họa bằng hình.
          </figcaption>
        </figure>
      </section>
    </main>
  </body>
</html>
```

### 16.2. Bảng giải thích các quyết định

| Tài nguyên | Kỹ thuật | Lý do |
| --- | --- | --- |
| Ảnh hero `html-hero-*.webp` | `fetchpriority="high"` trên `img`, `loading="eager"`. | Giả định đã xác minh đây là ảnh LCP cần tải sớm. |
| Bộ ảnh hero có `srcset` | `srcset` + `sizes`. | Cho browser chọn ứng viên phù hợp, không tải toàn bộ kích thước. |
| Hình DOM ở cuối nội dung | `loading="lazy"`, không cưỡng ép `low`. | Không cần tranh tải với phần đầu khi nằm xa viewport. |
| Analytics | `async` và `fetchpriority="low"`. | File độc lập, không phải điều kiện để hiện HTML. |
| Hướng dẫn học | Link HTML có `href`. | Có thể đọc khi ảnh/script lỗi. |
| Form đăng ký | `form`/`label`/`input`/`button` gốc. | Dùng được ở client không cần JS; backend vẫn phải tồn tại. |

### 16.3. Vì sao không thêm preload ảnh hero ở đây?

Ảnh hero đã xuất hiện **rất sớm trong source** và có một `img` với `srcset`. Chưa có bằng chứng nó bị **phát hiện muộn**; thêm một preload trong `head` có thể không cải thiện hoặc gây tải thừa nếu candidate không khớp.

Trong ví dụ này, chỉ dùng một hint `fetchpriority="high"` là **giả thuyết tối ưu cần đo**. Nếu Network cho thấy ảnh đã được phát hiện sớm nhưng chưa có hiệu quả LCP, hãy xem nút thắt khác trước khi thêm preload.

### 16.4. Nếu ảnh và JavaScript không tải?

- Người dùng vẫn thấy heading và đoạn giới thiệu vì chúng là HTML.
- `alt` mô tả ảnh hero cho người không nhìn được ảnh hoặc môi trường phù hợp.
- Link “Đọc hướng dẫn học HTML bằng văn bản” còn trong DOM.
- Form có nhãn, phương thức và nút submit. Việc gửi đến `/dang-ky` thành công hay không **phụ thuộc backend**, không phải fetch priority.
- File analytics lỗi không được phép phá nội dung chính.

Sự bền vững này đến từ **thiết kế HTML**, không phải từ việc đặt `high` hay `low`.

### 16.5. Khi nào cần đổi quyết định?

Nếu kết quả đo cho thấy **một khối heading là LCP**, hint `high` trên ảnh hero chưa chắc tạo giá trị. Nếu ảnh footer bị browser tải quá sớm dù chưa cần, hãy kiểm tra lazy loading. Nếu analytics thực ra phải khởi tạo thông tin tài khoản trước khi form có thể gửi, nó **không còn là file phụ độc lập** như giả định và phải thiết kế lại kiến trúc trước khi hạ ưu tiên.

## 17. Những lỗi và ngộ nhận thường gặp

| Sai lầm | Hậu quả có thể có | Cách xử lý phù hợp |
| --- | --- | --- |
| Cho **mọi ảnh** `fetchpriority="high"`. | Không còn phân biệt tài nguyên thật sự quan trọng, tranh mạng với request thiết yếu. | Chỉ thử trên một số ứng viên đã được xác minh và đo. |
| Nghĩ `high` có nghĩa “tải ngay lập tức”. | Ảnh chưa được phát hiện hoặc đang lazy vẫn có thể chưa có request. | Xem vấn đề **khám phá** hay **đủ điều kiện tải**. |
| Đặt `loading="lazy"` cho ảnh LCP ở đầu trang rồi thêm `high`. | Thời điểm bắt đầu tải có thể vẫn bị hoãn. | Bỏ lazy hoặc dùng eager cho ảnh LCP đã xác minh. |
| Hạ `fetchpriority="low"` trên script chặn parser. | Parser có thể chờ lâu hơn để đọc HTML phía sau. | Sửa lịch script bằng `defer`/module/đặt vị trí hợp lý khi áp dụng. |
| Cho mọi script `async` và dựa vào thứ tự source. | Race condition khi có dependency. | Quản lý phụ thuộc và thời điểm thực thi riêng. |
| Gắn `fetchpriority="high"` để chữa JS chạy nặng. | Mạng không phải nút thắt; main thread vẫn bị chiếm. | Đo Performance và tối ưu công việc JS. |
| Nghĩ CSS chậm không ảnh hưởng script đồng bộ. | Script có thể chờ stylesheet gặp trước, kéo dài parser-blocking. | Kiểm tra quan hệ tải CSS và script. |
| Hạ ưu tiên stylesheet thiết yếu vì muốn ảnh nhanh. | Có thể làm render/LCP muộn hơn. | Giữ đường CSS quan trọng hợp lý, đo toàn bộ trang. |
| Preload toàn bộ ảnh thư viện. | Tải thừa, tranh mạng với ảnh đầu trang. | Chỉ preload tài nguyên cần dùng sớm. |
| Preload nguồn desktop trên mọi viewport. | Mobile có thể tải cả desktop lẫn ảnh mobile. | Dùng preload responsive hoặc điều kiện media khi được hỗ trợ và kiểm thử. |
| URL preload khác URL ảnh thật. | Browser tải thêm request, preload không được tái sử dụng. | Khớp URL, request attributes và nguồn được chọn. |
| Dùng `fetchpriority` trên `<source>` để điều khiển ảnh `picture`. | Không áp dụng như tác giả tưởng. | Đặt trên `<img>`. |
| Dùng `fetchpriority` trên `div` chứa CSS background. | Không trực tiếp thay priority của URL CSS. | Nếu cần, dùng preload đúng URL trong `head`. |
| Nghĩ `decoding="async"` tăng ưu tiên tải ảnh. | Nhầm giai đoạn xử lý ảnh với giai đoạn fetch. | Phân biệt decode và network scheduling. |
| Cho ảnh nặng 5 MB `high` thay vì nén/chọn nguồn. | Không giảm dữ liệu; có thể chiếm băng thông. | Giảm byte, chọn responsive image trước. |
| Cho rằng request trong Network là node đã được tạo. | Preload scanner có thể phát hiện URL trước DOM. | So sánh DOM ở đúng thời điểm. |
| Xem một nhãn Priority cuối rồi kết luận hint không có tác dụng. | Browser có thể đổi mức ưu tiên theo giai đoạn. | Xem initial/final nếu DevTools cho phép; so sánh timing và LCP. |
| Nghĩ `auto` nghĩa là tất cả request có cùng ưu tiên. | Browser vẫn có các heuristic và loại tài nguyên khác nhau. | Coi `auto` là giao quyết định cho browser. |
| Nghĩ `high` bắt HTTP server phục vụ request đầu tiên. | Không có bảo đảm xuyên qua toàn bộ tầng mạng. | Đo thực tế trên hạ tầng cần hỗ trợ. |
| Chỉ so sánh **một** lần tải có/không hint. | Nhiễu cache, server và CPU có thể tạo khác biệt giả. | Thử lặp lại, kiểm soát điều kiện, xem median/phân bố. |
| Đồng thời sửa ảnh, script, preload và fetch priority rồi ghi công cho một thay đổi. | Không xác định tác động của từng biến. | Thử theo từng giả thuyết riêng. |
| Chỉ đo LCP mà không biết phần tử LCP. | Có thể ưu tiên ảnh không liên quan. | Xác định LCP candidate và đường tải của nó. |
| Dùng `high` để chữa ảnh 404. | Hint không sửa được URL hoặc server. | Sửa tài nguyên, dùng `alt` và thông tin HTML thay thế. |
| Tất cả nội dung chỉ nằm trong ảnh có `high`. | Khi hình không tải/người dùng không nhìn thấy, mất nội dung. | Viết chữ/biểu mẫu/link có ngữ nghĩa. |
| Tin rằng ưu tiên cao luôn tốt cho người dùng mạng yếu. | Tải sớm tài nguyên nặng có thể chiếm mạng của CSS, text và JS thiết yếu. | Kiểm thử trên mạng/thiết bị thấp và chú ý tổng chi phí. |
| Dùng mỗi `noscript` làm fallback lỗi tài nguyên. | JavaScript có thể bật nhưng file hỏng; `noscript` không nhất thiết hiện. | Đặt nội dung cốt lõi trong HTML bình thường. |

### 17.1. Quy tắc “ít thay đổi trước”

Khi đã tìm thấy một ảnh LCP thực, thử theo trình tự:

1. Xác minh HTML có `img` phù hợp, `src`/`srcset` đúng và **không lazy**.
2. Kiểm tra ảnh có **kích thước, nén, cache** và thời điểm phát hiện hợp lý chưa.
3. Nếu ảnh được phát hiện sớm nhưng priority ban đầu thấp, thử `fetchpriority="high"`.
4. Nếu ảnh không được phát hiện sớm, tìm nguyên nhân ở CSS/JS và cân nhắc **preload** đúng tài nguyên.
5. Đo lại với điều kiện tương đương, đảm bảo không làm các request quan trọng khác tệ đi.

Đây là trình tự học tập thực tế, không phải quy định rằng **mọi** dự án phải qua đủ năm bước hoặc một hint luôn có tác dụng.

## 18. Bài thực hành tình huống: ưu tiên tài nguyên cho trang khóa HTML

### 18.1. Dữ kiện đầu bài

Một nhóm đang tối ưu trang giới thiệu khóa **WEB_HTML**. Trang có các tài nguyên **giả định** sau. Tên file, vị trí và số liệu chỉ dùng cho bài tập; **không phải kết quả đo từ website thật**.

| Mã | Tài nguyên | Vai trò và vị trí | Tình trạng hiện tại |
| --- | --- | --- | --- |
| A | `/assets/site.css` | Stylesheet áp dụng cho bố cục đầu trang. | Được nạp trong `head`, quan trọng để hiển thị. |
| B | `/images/hero-960.webp` cùng biến thể 480/1440 | Ảnh minh họa lớn trong hero; đo trong kịch bản xác nhận đây là **ảnh LCP**. | Được viết sớm trong HTML bằng `img srcset`, **không cần JS tạo**. |
| C | `/images/chart.webp` | Biểu đồ đặt ở cuối bài, phía dưới vài màn hình. | Không thiết yếu cho mốc hiển thị đầu tiên; có bảng HTML đi kèm. |
| D | `/images/texture.webp` | Họa tiết nền nhỏ ở cuối trang. | Trang trí, không chứa thông tin. |
| E | `/assets/metrics.js` | Thu thập số liệu dùng nội bộ, **không phục vụ hành vi thiết yếu**. | Script ngoài độc lập. |
| F | `/assets/form-helpers.js` | JS tăng cường hiển thị trạng thái form; HTML form gốc vẫn gửi được. | Script có thể chạy sau khi DOM được tạo. |
| G | `/images/banner-bg.webp` | Background của một trang con khác, chỉ được CSS phát hiện muộn; trong trang con đó ảnh là ứng viên LCP. | **Không xuất hiện ở trang đang xét A–F.** |

Không cộng dồn trường hợp G với A–F: **G là ca độc lập** để học về preload ảnh nền.

### 18.2. Mã nguồn hiện tại

```html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <title>Khóa HTML cơ bản</title>

    <link rel="stylesheet" href="/assets/site.css">
    <script src="/assets/metrics.js"></script>
    <script src="/assets/form-helpers.js"></script>
  </head>
  <body>
    <main>
      <h1>Khóa HTML cơ bản</h1>
      <p>Học cấu trúc trang và biểu mẫu có ngữ nghĩa.</p>

      <img
        src="/images/hero-960.webp"
        srcset="
          /images/hero-480.webp 480w,
          /images/hero-960.webp 960w,
          /images/hero-1440.webp 1440w"
        sizes="(max-width: 640px) 100vw, 960px"
        loading="lazy"
        width="960"
        height="540"
        alt="Người học quan sát kết quả HTML trong trình duyệt">

      <form action="/dang-ky" method="post">
        <label for="email">Email</label>
        <input id="email" name="email" type="email" required>
        <button type="submit">Đăng ký</button>
      </form>

      <section aria-labelledby="chart-title">
        <h2 id="chart-title">Biểu đồ minh họa</h2>
        <img
          src="/images/chart.webp"
          width="800"
          height="450"
          alt="Biểu đồ số lượt đăng ký tăng qua ba tháng">
        <table>
          <caption>Số đăng ký theo tháng</caption>
          <thead>
            <tr>
              <th scope="col">Tháng</th>
              <th scope="col">Số người</th>
            </tr>
          </thead>
          <tbody>
            <tr><th scope="row">1</th><td>80</td></tr>
            <tr><th scope="row">2</th><td>110</td></tr>
            <tr><th scope="row">3</th><td>150</td></tr>
          </tbody>
        </table>
      </section>

      <footer>
        <p>Trang minh họa về tải tài nguyên.</p>
      </footer>
    </main>
  </body>
</html>
```

**Lưu ý về dữ kiện layout:** Để bài tập có nghĩa, giả định khi render thật, `chart.webp` nằm **nhiều màn hình phía dưới**, dù ví dụ markup rút gọn không có các phần nội dung dài ở giữa. Khi triển khai kiểm thử, người học phải tạo chiều dài nội dung hoặc kiểm tra vị trí thực; **vị trí CSS/layout** mới quyết định ảnh có ở ngoài viewport hay không.

### 18.3. Yêu cầu phân tích và sửa

1. Chỉ ra ít nhất **ba vấn đề** của markup hiện tại liên quan tải tài nguyên và parser.
2. Với ảnh B đã xác minh là **ảnh LCP**, nên dùng `loading` và `fetchpriority` ra sao? Vì sao `high` không giải quyết hoàn toàn `lazy`?
3. Với C ở cuối bài và đã có bảng HTML, nên ưu tiên ảnh như thế nào? Có bắt buộc đặt `fetchpriority="low"` không?
4. Với D là họa tiết, có nên gắn `high` chỉ vì ảnh đẹp không? Dữ liệu/nội dung nào cần vẫn tồn tại nếu D không tải?
5. Với E là JS không thiết yếu, cân nhắc `async` và `fetchpriority` ra sao?
6. Với F dùng để tăng cường form, giải pháp nào giúp nó **không chặn parser** nhưng vẫn truy cập DOM sau khi parse?
7. Vì sao không nên đặt `fetchpriority="low"` lên A chỉ để nhường mạng cho hero B?
8. Với B có `srcset`, đặt `fetchpriority` vào `img` hay từng `source`?
9. Trang con G có ảnh nền phát hiện muộn. Hãy đề xuất một `<link rel="preload">` đúng mục đích kèm hint và chỉ ra cách kiểm tra tránh tải trùng.
10. Nếu script E tải 404, làm sao kiểm tra người dùng vẫn đọc nội dung và gửi form cơ bản?
11. Có thể dùng `fetchpriority` để khắc phục lỗi API đăng ký trên server không? Vì sao?
12. Trình bày **kế hoạch đo** với Network và Performance để so sánh bản trước/sau, tránh kết luận chỉ từ một lượt tải.

### 18.4. Dữ liệu LCP minh họa để luyện tính toán

Đây là **hai bộ kết quả giả định** của **một môi trường thử giống nhau**, mỗi bộ có năm lần tải. Đơn vị: **mili giây (ms)**.

| Lần chạy | Baseline chưa dùng hint | Bản thử `fetchpriority="high"` trên ảnh B |
| --- | ---: | ---: |
| 1 | 3000 | 2800 |
| 2 | 3200 | 2750 |
| 3 | 3100 | 2900 |
| 4 | 2900 | 2650 |
| 5 | 3300 | 3000 |

**Câu hỏi:**

13. Sắp xếp và tính **median (trung vị)** LCP của hai nhóm.
14. Tính mức giảm median theo **ms** và **% so với baseline**.
15. Hai median khác nhau đã đủ để chứng minh fetch priority luôn cải thiện LCP trên mọi thiết bị chưa?
16. Nếu Network cho thấy ảnh B bắt đầu tải **cùng lúc** ở hai bản nhưng priority ban đầu khác, bạn cần kiểm tra gì tiếp?
17. Nếu browser đang tải **hai ảnh hero desktop và mobile** trên cùng một lần xem mobile, bạn nghi ngờ cấu hình nào trước?

### 18.5. Ca độc lập G — ảnh nền hero được phát hiện muộn

Trang con G có:

```html
<link rel="stylesheet" href="/assets/subpage.css">
<section class="subpage-hero">
  <h1>Khóa học nâng cao</h1>
  <p>Thông tin tóm tắt của khóa học.</p>
</section>
```

```css
.subpage-hero {
  background-image: url("/images/banner-bg.webp");
  background-position: center;
  background-size: cover;
}
```

Giả định đã **đo thấy background này là LCP** và URL chỉ được phát hiện muộn. Hãy:

18. Viết một link preload đặt trong `head` để thử phát hiện ảnh sớm hơn.
19. Giải thích `as="image"` và `fetchpriority="high"` làm hai việc gì khác nhau.
20. Nêu ít nhất **hai điều kiện** cần kiểm tra để không tải thừa.
21. Nếu ảnh chứa một cảnh báo học phí mà HTML không có chữ, preload ảnh có giải quyết khả năng tiếp cận không?

### 18.6. Kiểm tra hành vi lỗi và quyền ưu tiên browser

22. Tắt ảnh trong môi trường thử. Đoạn `alt` của hero có cung cấp bối cảnh hợp lý không? Thông tin đăng ký có còn ở HTML không?
23. Thử CSS chậm: form và link có sẵn trong HTML chưa chắc **vẽ ra ngay** nếu stylesheet chặn render; điều này liên quan gì tới câu “priority không bảo đảm hiển thị”?
24. Nếu browser bỏ qua hint `high` do chính sách nội bộ, có phải source sai cú pháp không?
25. Khi dùng JavaScript Fetch API, `priority:"low"` có đồng nghĩa `fetchpriority="low"` trên một `<img>` không?
26. Một kết quả LCP tốt hơn nhưng nút gửi form không còn hoạt động khi JS bị lỗi có thể coi là tối ưu thành công không?

## 19. Lời giải bài thực hành và tự đối chiếu

### 19.1. Các vấn đề chính trong markup ban đầu

**Câu 1:** Ít nhất ba điểm cần sửa hoặc kiểm tra:

1. Ảnh B là ảnh LCP đã xác minh nhưng có `loading="lazy"`, có thể khiến request bắt đầu muộn.
2. Script E độc lập và không thiết yếu nhưng là classic script đồng bộ trong `head`, có thể **chặn parser** trước khi browser tạo nội dung `body`.
3. Script F cũng là classic external script đồng bộ trong `head`, dù nhiệm vụ chỉ tăng cường form đã có HTML gốc; có thể chuyển sang `defer`.
4. Ảnh C ở cuối bài không khai báo lazy, có thể tải trước khi người dùng cần; cần kiểm tra vị trí thực và cân nhắc `loading="lazy"`.
5. Không có bằng chứng vì sao ảnh B cần `high`, nhưng đề bài đã cung cấp giả định đo LCP. Ta **có lý do để thử** hint này, không nên tuyên bố nó chắc chắn nhanh hơn trước khi đo.

### 19.2. Sửa ảnh B và C

**Câu 2 và 8:** Ảnh B:

```html
<img
  src="/images/hero-960.webp"
  srcset="
    /images/hero-480.webp 480w,
    /images/hero-960.webp 960w,
    /images/hero-1440.webp 1440w"
  sizes="(max-width: 640px) 100vw, 960px"
  width="960"
  height="540"
  loading="eager"
  fetchpriority="high"
  alt="Người học quan sát kết quả HTML trong trình duyệt">
```

`loading="eager"` (hoặc bỏ `loading` theo hành vi mặc định phù hợp) tránh một chiến lược hoãn do lazy; `fetchpriority="high"` gợi ý request ảnh đã chọn được ưu tiên tương đối cao. Hai thuộc tính không thay thế nhau. `srcset`/`sizes` chọn ứng viên, và `fetchpriority` nằm trên `img`.

**Câu 3:** C ở cuối trang:

```html
<img
  src="/images/chart.webp"
  loading="lazy"
  width="800"
  height="450"
  alt="Biểu đồ số lượt đăng ký tăng qua ba tháng">
```

Không bắt buộc thêm `fetchpriority="low"`. Với một ảnh đang nằm xa viewport, lazy load có thể là đủ; browser sẽ quyết định việc tải khi gần vùng xem. Bảng dữ liệu 80, 110, 150 trong HTML đã bảo toàn thông tin nếu ảnh không tải. Hãy kiểm tra thực tế khi người dùng cuộn đến biểu đồ: ảnh có xuất hiện kịp và nội dung còn rõ không?

### 19.3. Trang trí, CSS, script và form

**Câu 4:** D chỉ trang trí, không nên `high`. Nếu D là một `img` thuần trang trí, nên dùng `alt=""`; nếu qua CSS background, đảm bảo **không có thông tin duy nhất** chỉ nằm trong hình đó. Không cần preload vì chưa có lý do tải sớm.

**Câu 5:** Với E là metrics độc lập:

```html
<script
  async
  src="/assets/metrics.js"
  fetchpriority="low"></script>
```

`async` giảm việc **chờ tải script tại vị trí parse** so với classic sync, trong khi `low` gợi ý ưu tiên mạng thấp. Tuy nhiên, file E có thể thực thi sớm nếu tải nhanh; nếu logic thật cần DOM hoặc dependency, phải xem lại giả định “độc lập”.

**Câu 6:** Với F tăng cường form sau khi DOM có sẵn:

```html
<script defer src="/assets/form-helpers.js"></script>
```

Classic external script `defer` chạy sau khi parse HTML theo cơ chế phù hợp; không cần thêm `fetchpriority="low"` khi tính năng này hữu ích và chưa có bằng chứng cần hạ ưu tiên. Backend vẫn cần xử lý form độc lập với JS.

**Câu 7:** A là CSS bố cục đầu trang. Hạ `fetchpriority` của CSS này có thể làm render chậm, đồng thời ảnh có tải sớm hơn cũng không hiển thị như mong đợi. Giữ browser tự chọn priority và đo trước khi can thiệp.

**Câu 10:** Dùng Network để mô phỏng E trả 404; kiểm tra DOM vẫn có heading, `img`, bảng, form, nhãn và nút submit. Tắt JS và thao tác bằng bàn phím. Nếu backend `/dang-ky` tồn tại, kiểm thử request hợp lệ; nếu chưa tồn tại, chỉ có thể xác minh **đường gửi HTML**, không tuyên bố hệ thống đăng ký hoạt động đầu cuối.

**Câu 11:** Không. `fetchpriority` không kiểm tra dữ liệu, không sửa HTTP status của API và không thể thay xác thực/validation phía server.

### 19.4. Một khung `head` đã sửa

```html
<head>
  <meta charset="utf-8">
  <meta name="viewport"
        content="width=device-width, initial-scale=1">
  <title>Khóa HTML cơ bản</title>

  <link
    rel="stylesheet"
    href="/assets/site.css">

  <!-- Script độc lập, không thiết yếu. -->
  <script
    async
    src="/assets/metrics.js"
    fetchpriority="low"></script>

  <!-- Script tăng cường form, cần DOM đã parse. -->
  <script
    defer
    src="/assets/form-helpers.js"></script>
</head>
```

So với ban đầu, parser không phải chờ hai classic script đồng bộ theo cùng cách, còn CSS thiết yếu vẫn có thể tải theo ưu tiên browser. Phần `body` giữ HTML, form và bảng dữ liệu; chỉ thay `loading`/`fetchpriority` của ảnh B và `loading` của ảnh C.

### 19.5. Lời giải ca độc lập G — ảnh nền

**Câu 9, 18 và 19:** Đặt trong `head` của **trang con G**, không phải trang A–F:

```html
<head>
  <link
    rel="preload"
    as="image"
    href="/images/banner-bg.webp"
    fetchpriority="high">

  <link
    rel="stylesheet"
    href="/assets/subpage.css">
</head>
```

Ý nghĩa:

- `rel="preload"` làm tài nguyên có thể được **phát hiện sớm** từ HTML.
- `as="image"` khai báo loại đích tải.
- `fetchpriority="high"` gợi ý mức ưu tiên tương đối.
- CSS vẫn chịu trách nhiệm **dùng ảnh để vẽ background**; preload không tự vẽ hình.

**Câu 20:** Kiểm tra ít nhất:

1. URL preload và URL CSS phải chỉ tới **cùng tài nguyên thực**.
2. Media hoặc responsive variant phải khớp với nguồn thực được dùng ở viewport đó.
3. Nếu request có CORS/credentials hoặc đặc tính tải khác, preload phải tương thích để response được tái sử dụng.
4. Network không có **hai request** cho cùng vai trò hero và không báo preload bỏ phí.
5. Đây phải là ảnh **cần hiển thị sớm**, không phải một background tùy chọn trên một phần trang hiếm khi nhìn thấy.

**Câu 21:** Không. Nếu hình chứa cảnh báo học phí, cần viết cảnh báo thành **chữ HTML** (heading/đoạn văn) hoặc giải pháp tiếp cận đầy đủ. CSS background không có `alt` và preload không tạo một text alternative.

### 19.6. Lời giải phép tính LCP giả định

**Câu 13:** Sắp xếp:

```text
Baseline: 2900, 3000, 3100, 3200, 3300 ms
Median baseline = 3100 ms

Có high: 2650, 2750, 2800, 2900, 3000 ms
Median có high = 2800 ms
```

Với năm quan sát, median là **giá trị thứ ba** sau khi sắp tăng dần.

**Câu 14:** Chênh lệch median:

\[
3100 - 2800 = 300\ \text{ms}
\]

Tỷ lệ giảm so với baseline:

\[
\frac{300}{3100}\times100\%\approx9{,}68\%
\]

Trong **bộ số liệu học tập giả định này**, median giảm **300 ms**, khoảng **9,68%**.

**Câu 15:** Chưa đủ để khẳng định fetch priority luôn có lợi. Năm lượt giả định chỉ là cơ sở luyện tính; thử nghiệm thật cần nhiều lượt, cùng cấu hình cache/network/CPU, xác nhận phần tử LCP, kiểm tra các request cạnh tranh và có thể cần dữ liệu người dùng thực để kết luận.

**Câu 16:** Nếu thời điểm bắt đầu request B giống nhau nhưng mức priority khác, kiểm tra **thời gian xếp hàng, nhận dữ liệu, hoàn tất tải, decode, render và LCP**. Xem CSS/JS hoặc ảnh khác có bị chậm đi không. Priority khác không đồng nghĩa LCP chắc chắn khác.

**Câu 17:** Nghi ngờ preload không khớp `srcset`/`sizes`, preload desktop vô điều kiện trên mobile, media condition sai hoặc URL/kiểu request khác, gây request thừa. Kiểm tra **Initiator, URL và waterfall**, không đoán từ tên tệp.

### 19.7. Lời giải phép đo

**Câu 12:** Một kế hoạch kiểm thử hợp lý:

1. Chọn browser và viewport đại diện cho người dùng cần hỗ trợ.
2. Dùng bản baseline, bật Network/Performance và ghi request B, A, E, F, điểm LCP.
3. Giữ nguyên dữ liệu/tài nguyên và điều kiện thử, chỉ sửa `loading` hoặc `fetchpriority` **theo từng bước**, không thay tất cả một lúc nếu muốn xác định tác động.
4. Chạy lặp với **cold cache** và khi cần cả warm cache; ghi điều kiện ở báo cáo.
5. So sánh median/phân bố LCP, thời gian bắt đầu và hoàn tất tải B, initial/final priority khi có.
6. Kiểm tra tổng request/byte và các tài nguyên cạnh tranh có bị trì hoãn.
7. Thử mạng yếu, file ảnh hỏng/JS lỗi, bàn phím và trang khi JS tắt.

### 19.8. Lời giải kiểm thử lỗi và giới hạn

**Câu 22:** `alt` của hero truyền đạt bối cảnh hình; form có nhãn Email, input và nút gửi vẫn trong HTML; bảng dữ liệu có các giá trị 80, 110, 150 để đọc không cần ảnh.

**Câu 23:** Đúng: CSS có thể ảnh hưởng thời điểm vẽ, dù DOM/form đã có. `fetchpriority` là tín hiệu về fetch; nó không **bắt buộc vẽ ngay** hay sửa mọi render-blocking condition.

**Câu 24:** Không. Thuộc tính có thể đúng cú pháp mà browser vẫn lựa chọn lịch tải khác theo chính sách, thậm chí không hỗ trợ ở phiên bản đó. Cần kiểm tra khả năng hỗ trợ và tác động thực tế.

**Câu 25:** Hai chỗ đều liên quan gợi ý ưu tiên, nhưng một là **`RequestInit.priority` trong Fetch API** cho request JS, còn một là **thuộc tính HTML `fetchpriority` trên `img`**. Chúng không phải một thuộc tính có thể gán thay chỗ cho nhau; hỗ trợ và ngữ cảnh khác nhau.

**Câu 26:** Không. Nếu nút gửi mất hành vi quan trọng khi JS lỗi, bài tối ưu đang đánh đổi **khả năng thực hiện tác vụ** lấy một metric. Hãy giữ form HTML có `action`/`method` đúng, có nhãn, kiểm tra server, rồi tối ưu tải ảnh/script mà không phá chức năng.

## 20. Ma trận kiểm thử tình huống thực tế

Một kế hoạch chất lượng cần nhìn cả hiệu năng và tính sử dụng được, không chỉ một ảnh lớn.

| Tình huống thử | Điều nên kiểm tra | Kết quả mong muốn |
| --- | --- | --- |
| Mạng nhanh, cache nóng | Request ảnh hero và mốc LCP. | Không tải thừa; trang vẫn dùng bình thường. |
| Mạng chậm, cache lạnh | Ảnh B/C, CSS, scripts A–F và LCP. | Nội dung chữ/form có sẵn; thứ tự tải không làm trang kẹt vô lý. |
| Mobile viewport nhỏ | Ảnh được chọn từ `srcset`. | Chỉ tải ứng viên phù hợp, tránh preload desktop thừa. |
| Desktop viewport lớn | LCP candidate, ảnh đủ kích thước. | Không tải ảnh nhỏ sai mục đích; không cần tải mọi biến thể. |
| Hero image 404 | `alt`, link tài liệu, bố cục ảnh. | Người dùng vẫn hiểu nội dung và có đường tiếp tục. |
| Analytics JS 404 | Heading, form, link và Console. | Chức năng chính không phụ thuộc JS phụ. |
| Form-helper JS 404 | Nhãn, input, nút submit và server response. | Form HTML cơ bản vẫn có đường gửi. |
| CSS không tải | Cấu trúc HTML và thứ tự đọc. | Heading, đoạn văn, bảng và form giữ ngữ nghĩa. |
| Ảnh ngoài viewport | Network trước/sau khi cuộn. | Lazy load theo chính sách browser; không làm chậm ảnh đầu. |
| Trang con G không dùng ảnh nền | Preload có bị tải bỏ phí? | Không preload nguồn không sử dụng vô ích. |
| Thử với công nghệ hỗ trợ | `alt`, tên liên kết, form label, bảng. | Dùng được không cần dựa vào hình/priority. |
| CPU yếu | Script long tasks và trải nghiệm focus. | Không bị ngưng tương tác do JS nặng dù ảnh tải nhanh. |

### 20.1. Không hứa thứ tự request trong mọi môi trường

Người học có thể quan sát thứ tự tải khác nhau giữa Chrome, Firefox, Safari và các phiên bản/browser cấu hình khác. Điều đó **không có nghĩa thẻ HTML nhất thiết sai**. Hãy dựa trên đặc tả thuộc tính, tài liệu hỗ trợ của browser và đo trong môi trường thật.

### 20.2. Mất ảnh không được đồng nghĩa mất dữ liệu

Nếu ảnh là biểu đồ quan trọng, một `alt` nêu xu hướng có thể chưa đủ; hãy cung cấp **bảng dữ liệu hoặc mô tả dài bằng HTML**. Ví dụ dữ liệu bài tập:

```html
<table>
  <caption>Số đăng ký minh họa theo tháng</caption>
  <thead>
    <tr>
      <th scope="col">Tháng</th>
      <th scope="col">Số học viên</th>
    </tr>
  </thead>
  <tbody>
    <tr><th scope="row">1</th><td>80</td></tr>
    <tr><th scope="row">2</th><td>110</td></tr>
    <tr><th scope="row">3</th><td>150</td></tr>
  </tbody>
</table>
```

Không có giá trị `fetchpriority` nào biến một ảnh biểu đồ thành bảng dữ liệu dễ đọc. **Tối ưu mạng và khả năng tiếp cận là hai lớp công việc bổ sung cho nhau**.

## 21. Checklist trước khi sử dụng `fetchpriority` trong sản phẩm

### 21.1. Hiểu mục đích và trang đang tối ưu

```text
[ ] Đã xác định người dùng cần thấy/đọc/thao tác điều gì sớm.
[ ] Đã biết phần tử LCP thực tế, không đoán từ hình lớn nhất ở source.
[ ] Đã quan sát request hiện tại trong Network.
[ ] Biết vấn đề là phát hiện muộn, ưu tiên thấp, byte lớn hay render chậm.
[ ] Có baseline và điều kiện thử nghiệm được ghi rõ.
```

### 21.2. Thuộc tính và cú pháp

```text
[ ] Chỉ dùng các giá trị high, low hoặc auto.
[ ] Không gắn fetchpriority tùy tiện lên phần tử không hỗ trợ.
[ ] Với img trong picture, đặt fetchpriority ở img.
[ ] Không dùng fetchpriority thay loading hay decoding.
[ ] Với ảnh LCP thật, không vô tình dùng loading="lazy".
[ ] Với ảnh responsive, srcset và sizes khớp kích thước hiển thị.
[ ] Có width/height phù hợp để giữ tỷ lệ khung hình.
```

### 21.3. Cạnh tranh tài nguyên

```text
[ ] Không gắn high cho tất cả ảnh hoặc mọi request.
[ ] Không hạ low một classic script vẫn đang chặn parser một cách tùy tiện.
[ ] Không hạ ưu tiên CSS thiết yếu mà chưa đo hệ quả.
[ ] Đã kiểm tra script async/defer/module độc lập với fetch priority.
[ ] Đã kiểm tra request không bị preload trùng.
[ ] Link preload dùng đúng as, URL và điều kiện request.
[ ] Đã xác minh các variant responsive trên mobile và desktop.
```

### 21.4. Đo lường

```text
[ ] Dùng cùng viewport/browser/cache/network khi so sánh.
[ ] Thay từng giả thuyết kỹ thuật, không gộp nhiều tối ưu không kiểm soát.
[ ] Chạy nhiều lần và ghi median/phân bố thay vì một kết quả.
[ ] Xem Priority (và initial/final nếu có), Initiator, Start Time.
[ ] Xem LCP candidate, không chỉ tổng thời gian tải trang.
[ ] Kiểm tra CSS/JS/ảnh khác có bị chậm do thay đổi không.
[ ] Có dữ liệu thử trên thiết bị hoặc mạng yếu nếu người dùng cần.
```

### 21.5. Khả năng dùng khi tài nguyên lỗi

```text
[ ] Heading, đoạn giới thiệu và dữ liệu cốt lõi nằm trong HTML.
[ ] Ảnh thông tin có alt theo ngữ cảnh.
[ ] Biểu đồ/sơ đồ phức tạp có bảng hoặc mô tả HTML đầy đủ.
[ ] Ảnh nền trang trí không chứa thông tin duy nhất.
[ ] Link có href và tên rõ; form có label, action, method và submit.
[ ] Khi JS phụ lỗi, điều hướng và form cơ bản vẫn dùng được.
[ ] Khi ảnh hoặc CSS lỗi, thông tin thiết yếu không biến mất.
[ ] Khi preload không được dùng, không chiếm mạng vô ích.
```

## 22. Câu hỏi củng cố

**Câu 1.** `fetchpriority="high"` có bắt buộc trình duyệt tải tài nguyên đó trước tất cả request khác không?

**Đáp án:** Không. Đây là **gợi ý ưu tiên tương đối**, còn browser giữ quyền lập lịch theo loại tài nguyên, mạng, cache và chính sách nội bộ.

**Câu 2.** `fetchpriority="auto"` có luôn bằng mức priority “Medium” trong DevTools không?

**Đáp án:** Không. `auto` nghĩa là không yêu cầu ưu tiên thủ công; browser có thể tự xếp các mức khác nhau theo ngữ cảnh.

**Câu 3.** Ảnh LCP ở đầu trang đặt `loading="lazy" fetchpriority="high"` có chắc tải ngay?

**Đáp án:** Không. Lazy loading có thể hoãn **thời điểm bắt đầu request**; `high` không thay thế `loading="eager"`.

**Câu 4.** Một ảnh đã được phát hiện sớm nhưng tải ở mức ưu tiên ban đầu thấp, nên thử kỹ thuật nào trước?

**Đáp án:** Nếu đã xác minh ảnh quan trọng như LCP, có thể thử `fetchpriority="high"` trên `img` rồi đo. Chưa nhất thiết phải preload.

**Câu 5.** Một background hero chỉ được phát hiện sau CSS và thực sự là LCP. Chỉ đặt `fetchpriority` trên `section` có giải quyết không?

**Đáp án:** Không. `section` không phải nơi đặt hint cho URL background. Có thể thử `link rel="preload" as="image" href="..." fetchpriority="high"` với URL đúng để phát hiện ảnh sớm.

**Câu 6.** Preload có tự bảo đảm không tải trùng không?

**Đáp án:** Không. URL, nguồn responsive, kiểu request và các điều kiện liên quan cần khớp với tài nguyên được dùng thật; kiểm tra Network.

**Câu 7.** `fetchpriority="low"` trên classic external script không `async`/`defer` ở `head` có giải phóng parser không?

**Đáp án:** Không. Script vẫn có thể **chặn parser**. Hạ ưu tiên request của file đang chặn có thể khiến DOM phía sau được parse muộn hơn.

**Câu 8.** Nếu một script cần DOM đã xây xong và không cần chặn parser, thuộc tính nào thường phù hợp với classic external script?

**Đáp án:** `defer`. Nó ảnh hưởng **thời điểm thực thi** so với parser, không phải một mức fetch priority cố định.

**Câu 9.** File JS tải nhanh nhưng mất nhiều thời gian thực thi. Nâng `fetchpriority="high"` có làm xử lý JS nhanh hơn không?

**Đáp án:** Không. Đó là vấn đề công việc trên main thread/logic ứng dụng; cần xem Performance và tối ưu xử lý.

**Câu 10.** Ảnh thumbnail dưới cuối bài nên luôn có `fetchpriority="low"` không?

**Đáp án:** Không bắt buộc. Với ảnh nằm xa viewport, `loading="lazy"` thường có ích hơn để trì hoãn request; để browser tự chọn priority trừ khi phép đo gợi ý cần can thiệp.

**Câu 11.** `decoding="async"` có giống `fetchpriority="high"` không?

**Đáp án:** Không. `decoding` liên quan xử lý/giải mã ảnh; `fetchpriority` liên quan ưu tiên fetch trên mạng.

**Câu 12.** Có nên preload ảnh desktop 1440px trên mọi màn hình rồi để `srcset` chọn ảnh mobile 480px không?

**Đáp án:** Không nên nếu điều đó làm tải cả hai ảnh. Hãy dùng preload responsive/điều kiện media phù hợp hoặc để browser chọn `img srcset` mà không preload thêm.

**Câu 13.** Thấy request ảnh ở Network trước khi parser tới `img` có nghĩa node `img` đã có trong DOM không?

**Đáp án:** Không. Preload scanner có thể phát hiện URL sớm; tiến trình phát hiện/tải request khác với xây cây DOM.

**Câu 14.** Browser không nâng mức ưu tiên như mong đợi. `fetchpriority` có sai cú pháp không?

**Đáp án:** Không thể kết luận chỉ từ hiệu quả. Browser có thể bỏ qua hint hoặc điều chỉnh khác tùy phiên bản/chính sách. Cần kiểm tra cú pháp, hỗ trợ và dữ liệu thực.

**Câu 15.** Có thể đo hiệu quả chỉ bằng `performance.getEntriesByType("resource")` và đọc trường `priority` của mọi entry không?

**Đáp án:** Không nên giả định Resource Timing cung cấp một trường priority chuẩn cho mọi request. Nó hữu ích về timing/byte trong giới hạn áp dụng; ưu tiên browser cần xem công cụ chuyên biệt nếu hỗ trợ.

**Câu 16.** LCP cải thiện từ 3100 ms xuống 2800 ms trong ví dụ có nghĩa nhanh hơn bao nhiêu?

**Đáp án:** Chênh lệch là **300 ms**, tức khoảng **9,68% so với baseline**. Đây là phép tính trên **số liệu minh họa**, không phải kết quả đã xác minh cho một website thực.

**Câu 17.** Nếu ảnh hero đã tải xong sớm nhưng LCP vẫn muộn, nên làm gì?

**Đáp án:** Kiểm tra hình có thực sự là LCP không, thời điểm decode/layout/render, CSS, font và JS long tasks. Nâng fetch priority có thể không phải giải pháp.

**Câu 18.** Vì sao không nên đánh dấu mọi request `high`?

**Đáp án:** Ưu tiên là tương đối; nếu tất cả đều cao, tác giả không cung cấp được sự phân biệt có ích và có thể làm tài nguyên không thiết yếu cạnh tranh với nội dung chính.

**Câu 19.** Nếu image URL trả 404, `fetchpriority="high"` có cứu nội dung không?

**Đáp án:** Không. Sửa URL/tài nguyên và cung cấp `alt`, mô tả hoặc dữ liệu HTML thay thế là điều cần thiết.

**Câu 20.** Một trang có LCP tốt nhưng người dùng không đọc được biểu đồ khi ảnh bị chặn. Đã đạt mục tiêu chưa?

**Đáp án:** Chưa. Tối ưu tải không thay **khả năng tiếp cận**. Với biểu đồ quan trọng, cần bảng/mô tả dữ liệu bằng HTML.

## 23. Tài liệu tra cứu

- [WHATWG HTML Living Standard — Fetch priority attributes](https://html.spec.whatwg.org/multipage/urls-and-fetching.html#fetch-priority-attributes): ngữ nghĩa gợi ý ưu tiên trong HTML và những phần tử liên quan.
- [MDN — HTML `fetchpriority` attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/fetchpriority): cách dùng `high`, `low`, `auto` và giới hạn.
- [MDN — `HTMLImageElement.fetchPriority`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/fetchPriority): thuộc tính DOM của phần tử ảnh.
- [MDN — `HTMLLinkElement.fetchPriority`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLLinkElement/fetchPriority): gợi ý mức ưu tiên trên link.
- [MDN — `HTMLScriptElement.fetchPriority`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLScriptElement/fetchPriority): gợi ý ưu tiên của file script.
- [MDN — `Request.priority`](https://developer.mozilla.org/en-US/docs/Web/API/Request/priority): tùy chọn ưu tiên trong Fetch API và khả năng hỗ trợ.
- [MDN — `<img>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img): `src`, `srcset`, `sizes`, `loading`, `decoding` và `alt`.
- [MDN — `<picture>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/picture): lựa chọn nguồn responsive và art direction.
- [MDN — `rel="preload"`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload): resource hints, `as`, preload responsive và điều kiện dùng lại tài nguyên.
- [MDN — `<script>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script): classic script, `async`, `defer` và module.
- [MDN — `PerformanceObserver`](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceObserver): quan sát các performance entries được browser hỗ trợ.
- [MDN — `PerformanceResourceTiming`](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming): thông tin timing của tài nguyên.
- [web.dev — Fetch Priority](https://web.dev/articles/fetch-priority): ý tưởng, trường hợp sử dụng và thực hành đo.
- [web.dev — Optimize Largest Contentful Paint](https://web.dev/articles/optimize-lcp): các thành phần gây chậm LCP và hướng phân tích.
- [Chrome DevTools — Network features](https://developer.chrome.com/docs/devtools/network/): điều tra request, thứ tự tải, status, timing và độ ưu tiên khi công cụ hỗ trợ.
- [W3C WAI — Images Tutorial](https://www.w3.org/WAI/tutorials/images/): ảnh thông tin, chức năng, trang trí, ảnh phức tạp và văn bản thay thế.
- [W3C WAI — Forms Tutorial](https://www.w3.org/WAI/tutorials/forms/): giữ biểu mẫu dễ sử dụng và dễ tiếp cận.
- [Nu HTML Checker](https://validator.w3.org/nu/): kiểm tra HTML hợp lệ; không thay thử nghiệm tải tài nguyên và khả năng dùng khi lỗi.

## Ghi nhớ

**`fetchpriority` có ba giá trị `high`, `low` và `auto` để gợi ý ưu tiên tương đối cho việc tải một số tài nguyên như ảnh, link resource và script.** Nó **không bắt buộc trình duyệt tải một request ngay hoặc trước mọi request khác**. Browser có thể tự quyết định, thay đổi hoặc bỏ qua hint theo loại tài nguyên, ngữ cảnh, cache, mạng và chính sách nội bộ.

Khi tối ưu, hãy phân biệt: **khám phá URL** (HTML/CSS/JS, `preload`), **điều kiện bắt đầu tải** (`loading`), **ưu tiên fetch** (`fetchpriority`), **giải mã** (`decoding`) và **thực thi** (`async`/`defer`, module). Với ảnh LCP đã xác minh, việc bỏ lazy và thử `high` có thể có ích. Với ảnh CSS background phát hiện muộn, preload đúng nguồn có thể quan trọng hơn chỉ nâng priority. Với script cổ điển chặn parser, hạ `low` không làm parser bớt bị chặn.

**Đừng dùng `high` cho mọi tài nguyên hoặc preload tràn lan.** Hãy xác định phần tử quan trọng, đo baseline bằng Network/Performance và LCP, thay đổi có kiểm soát, kiểm tra request tải trùng, rồi thử trên mạng/thiết bị khác nhau. Cuối cùng, hiệu năng không thay thế **HTML có ngữ nghĩa**: heading, nội dung chữ, `alt`, bảng dữ liệu, link và form phải giúp người dùng tiếp tục công việc ngay cả khi ảnh, script hoặc stylesheet không tải được.
