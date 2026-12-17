# Chọn prefetch hoặc prerender bằng Speculation Rules và đánh giá chi phí tải trước

Khi người dùng đọc danh sách bài học rồi chuẩn bị bấm vào một bài cụ thể, trình duyệt có thể **tải trước tài liệu đích** hoặc thậm chí **chuẩn bị sẵn cả trang đích**. Đến lúc người dùng điều hướng, thời gian chờ có thể giảm đáng kể. Tuy nhiên, nếu người dùng không bấm vào liên kết đã dự đoán, mạng, CPU, bộ nhớ và đôi khi cả các yêu cầu máy chủ đã được sử dụng mà **không mang lại lợi ích trực tiếp**.

HTML cung cấp cơ chế **Speculation Rules API** để khai báo những trang có khả năng được mở tiếp theo. Hai hành động chính là:

- **`prefetch`**: yêu cầu trình duyệt lấy trước **phản hồi của tài liệu điều hướng**. Việc tải này không chủ động tải và chạy toàn bộ tài nguyên phụ của trang đích như một lần mở trang thật.
- **`prerender`**: yêu cầu trình duyệt **tải, phân tích, chạy script và chuẩn bị trang đích** ở trạng thái chưa hiển thị. Nếu người dùng điều hướng tới đúng đích, trình duyệt có thể kích hoạt trang đã chuẩn bị.

Ví dụ:

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "source": "list",
      "urls": ["/bai-hoc/html/co-ban"],
      "eagerness": "immediate"
    }
  ]
}
</script>
```

Đây là **gợi ý** (*hint*), không phải mệnh lệnh bắt buộc: trình duyệt có thể không thực hiện tải trước do giới hạn bộ nhớ, mạng, chế độ tiết kiệm dữ liệu, chính sách bảo mật hoặc những điều kiện khác.

Bài thuộc chương **Tải tài nguyên** của học phần **WEB_HTML**. Mục tiêu là giúp bạn chọn đúng giữa prefetch và prerender, mô tả quy tắc bằng HTML, kiểm tra tác dụng thực tế, định lượng chi phí do dự đoán sai và giữ cho trang vẫn hoạt động khi tính năng không được hỗ trợ hay khi tài nguyên tải chậm, thất bại.

> **Nguyên tắc:** Chỉ tải trước khi **khả năng điều hướng thực sự đủ cao**, trang đích **an toàn để yêu cầu sớm**, và lợi ích về tốc độ lớn hơn chi phí mạng, CPU, bộ nhớ, máy chủ cùng rủi ro quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `prefetch` với `prerender` theo lượng công việc và rủi ro tài nguyên.
2. Viết JSON hợp lệ trong `<script type="speculationrules">`.
3. Dùng quy tắc `"urls"` (*list rules*) hoặc `"where"` (*document rules*) để chọn trang đích.
4. Dùng `"eagerness"` ở mức `immediate`, `eager`, `moderate` hoặc `conservative` theo tín hiệu điều hướng.
5. Giải thích vì sao các hành động tải trước không được bảo đảm sẽ xảy ra.
6. Xác định các URL nguy hiểm: đăng xuất, thêm giỏ, xác thực, tạo đơn, thay đổi trạng thái hay tiêu hao hạn mức.
7. Nhận diện giới hạn same-origin/same-site/cross-site và các yêu cầu về cookie, opt-in, CORS, CSP, quyền riêng tư.
8. Phân tích vòng đời prerender, hoạt động JavaScript trước khi trang xuất hiện và thời điểm **activation**.
9. Tính chi phí tải trước dự kiến, tỷ lệ trúng dự đoán, byte lãng phí, CPU và bộ nhớ bằng giả định rõ ràng.
10. Thiết kế thử nghiệm có đối chứng nhằm đánh giá lợi ích người dùng và tổng chi phí.
11. Chẩn đoán trong DevTools: rule hợp lệ, URL được dự đoán, thành công/thất bại, nguyên nhân hủy và các header HTTP.
12. Viết HTML có heading, liên kết, form và thông tin chính **không phụ thuộc** vào Speculation Rules hoặc JavaScript.
13. Áp dụng kiểm thử mạng chậm, công nghệ hỗ trợ, thiết bị yếu và các trình duyệt không hỗ trợ tính năng.

## 2. Đừng nhầm tải trước tài liệu với tải trước tài nguyên con

Trình duyệt có nhiều kỹ thuật tải sớm. Cùng tên “pre-” không có nghĩa chúng làm cùng một việc.

| Kỹ thuật | Đối tượng chính | Việc thường xảy ra | Phạm vi quyết định |
| --- | --- | --- | --- |
| `<link rel="preload">` | Một tài nguyên quan trọng của **trang hiện tại** | Tải sớm CSS, font, ảnh, script hoặc kiểu được hỗ trợ | Một URL/tài nguyên cụ thể |
| `<link rel="modulepreload">` | JavaScript module của **trang hiện tại** | Tải sớm và có thể xử lý module/dependency theo trình duyệt | Module graph |
| `<link rel="prefetch">` | Một tài nguyên có thể dùng về sau | Đưa gợi ý prefetch tài nguyên | Không có mô hình điều hướng tài liệu phong phú như Speculation Rules |
| **Speculation Rules `prefetch`** | **Tài liệu HTML** có khả năng được điều hướng tới | Lấy trước response body của tài liệu | Điều hướng tương lai |
| **Speculation Rules `prerender`** | **Toàn trang HTML** có khả năng được điều hướng tới | Chuẩn bị trang trong trạng thái ẩn, bao gồm tài nguyên con và script theo điều kiện | Điều hướng tương lai |

### 2.1. Ví dụ tình huống khác nhau

- Ảnh hero của **trang đang mở** là tài nguyên quan trọng → xem xét `preload`/`fetchpriority` hoặc cấu trúc HTML ảnh đúng, không dùng Speculation Rules chỉ để tải riêng ảnh.
- Người dùng sắp mở **trang bài học tiếp theo** → có thể dùng Speculation Rules `prefetch`.
- Người dùng rất có khả năng mở **một trang đích cùng origin** và việc khởi tạo trang ấy nặng → cân nhắc `prerender` có kiểm soát.
- Ứng dụng SPA chỉ đổi component bằng client-side routing, không tạo điều hướng tài liệu → Speculation Rules thường **không phải** cơ chế chính để prefetch dữ liệu route; cân nhắc cơ chế riêng của router.

### 2.2. Prefetch theo Speculation Rules không tự tải cả cây tài nguyên

Nếu `/lesson-2` có HTML chứa:

```html
<link rel="stylesheet" href="/css/lesson.css">
<img src="/images/diagram.svg" alt="Sơ đồ cấu trúc HTML">
<script type="module" src="/js/lesson.mjs"></script>
```

Speculation Rules `prefetch` chủ yếu tải **response của `/lesson-2`**, không có nghĩa stylesheet, ảnh và module của trang đích đều được tải và chạy trước như khi prerender.

Khi người dùng thực sự điều hướng, trình duyệt vẫn cần xử lý tài nguyên con và script theo cách bình thường.

### 2.3. Prerender làm nhiều việc hơn prefetch

Khi prerender thành công, trình duyệt có thể chuẩn bị:

```text
Trang nguồn (đang hiển thị)
        │
        │ Speculation Rules: prerender trang đích
        ▼
Yêu cầu tài liệu đích
        │
        ▼
Parse HTML → DOM → xử lý CSS
        │
        ├── Tải ảnh/font/script/tài nguyên con phù hợp
        ├── Khởi tạo và thực thi JS được phép
        ├── Tạo layout/trạng thái trang chưa hiển thị
        └── Có thể phát sinh request do JS khởi động
        │
        ▼
Trang đích sẵn sàng trong trạng thái ẩn
        │
        ├── Người dùng đi đến đúng URL → activation
        │
        └── Người dùng không đi → có thể hủy, phí tài nguyên
```

Mức tài nguyên tải được và thời điểm thực thi có thể bị hạn chế bởi chính sách của trình duyệt; không diễn giải sơ đồ thành bảo đảm mọi request đều chạy trước activation.

## 3. Prefetch và prerender khác nhau ở chi phí nào?

| Chiều so sánh | `prefetch` | `prerender` |
| --- | --- | --- |
| Chi phí mạng ban đầu | Chủ yếu HTML document response | HTML cộng nhiều subresources và fetch do script phát sinh |
| CPU trước điều hướng | Thường thấp hơn, không khởi tạo toàn trang | Có thể có parse, JS execution, style/layout và công việc nền |
| Bộ nhớ | Cache document và metadata | Có thể giữ cả document/DOM/JS state/khung trang chưa hiển thị |
| Mức tăng tốc khi dự đoán đúng | Có thể giảm thời gian chờ HTML | Có thể khiến điều hướng gần như tức thì |
| Lãng phí khi dự đoán sai | HTML download và công việc liên quan | HTML + tài nguyên phụ + CPU + bộ nhớ + yêu cầu mạng phụ |
| Tác dụng phụ khi GET | Vẫn có thể gây side effect phía server | Có thể có side effect phía server **và** từ script trên trang |
| Giới hạn origin | Có hỗ trợ cross-site có điều kiện | Thường chặt hơn; mặc định same-origin |
| Mức phù hợp | Nhiều ứng viên hợp lệ, dự đoán vừa phải | Rất ít ứng viên, xác suất cao, chi phí chấp nhận được |

Không có đáp án “prerender luôn tốt hơn”. Nó có **lợi ích tối đa cao hơn**, nhưng cũng tốn chi phí hơn và tạo nhiều điều kiện cần kiểm thử hơn.

### 3.1. Prefetch có thể tiết kiệm bao nhiêu thời gian?

Thời gian mà prefetch có thể giảm chủ yếu là phần chờ kết nối/yêu cầu/tài liệu HTML, nếu dữ liệu được tải trước, còn hợp lệ và được sử dụng.

Nếu trang đích còn script/render nặng, prefetch **không giải quyết hết** các công việc ấy.

### 3.2. Prerender có phải luôn “tức thì” không?

Không. Trang có thể chưa prerender xong khi người dùng click, bị hủy do chính sách, không đủ bộ nhớ, có API không tương thích hoặc đường điều hướng không khớp. Trình duyệt có thể tải theo cách thông thường.

“Gần tức thì” là **kết quả tiềm năng của một lần prerender được kích hoạt thành công**, không phải SLA của một rule JSON.

## 4. Khai báo Speculation Rules trong HTML

Một ví dụ nhỏ:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Danh sách bài học</title>

  <script type="speculationrules">
  {
    "prefetch": [
      {
        "source": "list",
        "urls": ["/bai-hoc/2"],
        "eagerness": "immediate"
      }
    ]
  }
  </script>
</head>

<body>
  <main>
    <h1>Danh sách bài học</h1>
    <p>Chọn bài tiếp theo khi bạn sẵn sàng.</p>
    <a href="/bai-hoc/2">Bài học 2</a>
  </main>
</body>
</html>
```

Đoạn `script` là **dữ liệu JSON mô tả quy tắc**, không phải JavaScript thực thi trực tiếp. Trình duyệt **có thể** dùng các rule để tải sớm trang theo điều kiện hệ thống.

### 4.1. Cấu trúc JSON tổng quát

```json
{
  "prefetch": [
    {
      "source": "list",
      "urls": ["/bai-hoc/2"]
    }
  ],
  "prerender": [
    {
      "source": "document",
      "where": {
        "selector_matches": "a.prerender-candidate"
      },
      "eagerness": "moderate"
    }
  ]
}
```

Hai khóa ở cấp cao nhất thể hiện hai loại công việc:

- `"prefetch"`: một mảng các rule yêu cầu tải trước tài liệu.
- `"prerender"`: một mảng các rule yêu cầu chuẩn bị trước toàn trang.

Các khóa `"source"`, `"urls"`, `"where"`, `"eagerness"` nằm **trong object của từng rule**, không phải ở mọi vị trí JSON.

### 4.2. Phải là JSON hợp lệ

Sai:

```html
<script type="speculationrules">
{
  prefetch: [
    { urls: ["/bai-hoc/2"], }
  ]
}
</script>
```

Vì JSON yêu cầu tên thuộc tính dùng dấu nháy kép và không cho dấu phẩy thừa.

Đúng:

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "urls": ["/bai-hoc/2"]
    }
  ]
}
</script>
```

JSON ở đây cho phép suy ra `"source": "list"` vì có `urls` và không có `where`. Khi học, bạn có thể viết `source` tường minh để dễ đọc.

### 4.3. Speculation Rules khác import map

Không nhầm:

```html
<script type="importmap">...</script>
<script type="speculationrules">...</script>
```

- Import map giải quyết **tên module JavaScript thành URL module**.
- Speculation Rules gợi ý **URL tài liệu sẽ được điều hướng tới trong tương lai**.

Một trang có thể sử dụng cả hai, nhưng chúng có cú pháp, mô hình và mục đích khác nhau.

### 4.4. Các thuộc tính trên script speculationrules

Rule nên được đặt **inline** trong `<script type="speculationrules">`. Đừng thêm `src`, `async`, `defer`, `nomodule`, `crossorigin` hay `integrity` lên chính thẻ này rồi nghĩ chúng hoạt động như trên script tải JS.

Nếu không thể sửa HTML để chèn script inline, có thể dùng **HTTP response header `Speculation-Rules`** trỏ tới tệp JSON theo cơ chế phù hợp, sẽ được giải thích sau.

## 5. Quy tắc `source: "list"` và mảng `urls`

List rule nêu trực tiếp một danh sách địa chỉ cụ thể:

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "source": "list",
      "urls": [
        "/bai-hoc/html/chuong-2",
        "/bai-hoc/html/chuong-3"
      ]
    }
  ]
}
</script>
```

Với list rule, `"eagerness"` mặc định là `"immediate"` nếu không khai báo. Điều này có nghĩa rule gợi ý **khởi động sớm** cho các URL, nhưng trình duyệt vẫn có quyền hạn chế hoặc bỏ qua.

### 5.1. Khi nào list phù hợp?

- Máy chủ biết chắc **một hoặc hai trang tiếp theo** trong luồng học tập.
- Người dùng đang ở bước cuối và nút **Tiếp tục** dẫn tới một URL cụ thể.
- Một trang tài liệu có liên kết “Bài tiếp theo” rõ ràng và có xác suất sử dụng cao.

### 5.2. Rủi ro list quá rộng

Không nên viết:

```json
{
  "prerender": [
    {
      "urls": [
        "/bai/1",
        "/bai/2",
        "/bai/3",
        "/bai/4",
        "/bai/5",
        "/bai/6"
      ]
    }
  ]
}
```

để yêu cầu prerender sáu bài ngay lập tức chỉ vì chúng xuất hiện trên trang. Nếu người dùng chỉ xem một bài, phần lớn tài nguyên được chuẩn bị có thể bị bỏ phí. Trình duyệt cũng có giới hạn đồng thời nên không bảo đảm sáu trang sẽ được prerender.

### 5.3. Mức khuyến nghị ban đầu

Với URL chắc chắn là trang hợp lệ và không có side effect, có thể **thử một URL** trước. Mở rộng danh sách chỉ khi số liệu cho thấy xác suất dùng đủ cao và tác động đến mạng/CPU/bộ nhớ vẫn chấp nhận được.

Không có quy tắc chuẩn “được phép tối đa N URL” áp dụng cho mọi trình duyệt và thiết bị. Các giới hạn thực tế có thể thay đổi.

## 6. Quy tắc `source: "document"` và điều kiện `where`

Thay vì liệt kê từng URL, document rule chọn **những liên kết trong tài liệu** theo điều kiện:

```html
<nav aria-label="Bài học liên quan">
  <a class="prefetch-safe" href="/bai-hoc/html/lien-ket">
    Học về liên kết
  </a>

  <a class="prefetch-safe" href="/bai-hoc/html/bang">
    Học về bảng
  </a>

  <a href="/tai-khoan/dang-xuat">
    Đăng xuất
  </a>
</nav>

<script type="speculationrules">
{
  "prefetch": [
    {
      "source": "document",
      "where": {
        "selector_matches": "a.prefetch-safe"
      },
      "eagerness": "moderate"
    }
  ]
}
</script>
```

Rule chỉ xem xét liên kết phù hợp với selector `a.prefetch-safe`. Liên kết đăng xuất **không** mang class này, vì yêu cầu sớm URL đăng xuất có thể gây tác dụng phụ nghiêm trọng nếu server thiết kế sai.

### 6.1. `selector_matches`

```json
{
  "where": {
    "selector_matches": "a.next-lesson"
  }
}
```

Kết hợp với những phần tử liên kết `a` được chọn bởi CSS selector. Đừng nghĩ `selector_matches` có nghĩa là “mọi phần tử có class sẽ trở thành tài liệu mới”; rule hoạt động theo các **liên kết điều hướng** phù hợp.

### 6.2. `href_matches`

Có thể chọn bằng URL pattern:

```json
{
  "where": {
    "href_matches": "/bai-hoc/*"
  }
}
```

Ví dụ chọn những liên kết có URL khớp pattern theo quy tắc của API. Các pattern được hiểu theo quy tắc **URL Pattern**, không phải một regex tùy ý.

### 6.3. Kết hợp `and`, `not`, `or`

Ví dụ:

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "source": "document",
      "where": {
        "and": [
          { "href_matches": "/bai-hoc/*" },
          { "not": { "selector_matches": ".no-speculation" } }
        ]
      },
      "eagerness": "conservative"
    }
  ]
}
</script>
```

Rule thể hiện “liên kết tới bài học **và** không có class loại trừ”.

**Nhưng:** bộ lọc không thay thế việc rà soát URL. Nếu endpoint `/bai-hoc/x` tự phát sinh hành động phụ khi GET, việc rule khớp đúng cú pháp vẫn không làm nó an toàn.

### 6.4. Chọn bằng class hay bằng URL pattern?

- **Class allowlist** giúp biết rõ liên kết nào đã được duyệt về độ an toàn.
- **URL pattern** thuận tiện cho một nhóm trang rộng, nhưng có nguy cơ chọn cả URL mới được bổ sung sau này mà chưa được kiểm thử.
- **Kết hợp** cho phép hạn chế theo cả khu vực URL và nhãn an toàn.

Khi mới triển khai, ưu tiên **allowlist rõ ràng** cho những trang đã được kiểm tra side effect.

## 7. `eagerness`: browser nên đoán sớm tới mức nào?

Speculation Rules cho phép bốn mức gợi ý:

| Mức | Ý định của tác giả | Tín hiệu thường liên quan |
| --- | --- | --- |
| `immediate` | Bắt đầu càng sớm càng hợp lý | Rule được xử lý, URL là ứng viên sẵn sàng |
| `eager` | Bắt đầu từ dấu hiệu nhẹ về khả năng điều hướng | Link nổi bật, hover/focus hoặc tín hiệu nhẹ tùy browser |
| `moderate` | Cân bằng lợi ích với tải dư | Tương tác gần điều hướng hơn |
| `conservative` | Chỉ bắt đầu khi dấu hiệu rất mạnh | Người dùng bắt đầu kích hoạt, ví dụ pointerdown/mousedown |

Đây là **mức gợi ý**, không phải cam kết “sau đúng 100 ms hover” hoặc lịch hẹn cố định. Trình duyệt có thể dùng heuristic riêng và bỏ qua rule.

### 7.1. Default rất dễ bị bỏ quên

- **List rule** với `urls` không khai báo `eagerness`: mặc định **`immediate`**.
- **Document rule** với `where` không khai báo `eagerness`: mặc định **`conservative`**.

Ví dụ:

```json
{
  "prefetch": [
    {
      "urls": ["/next"]
    },
    {
      "where": {
        "selector_matches": ".related"
      }
    }
  ]
}
```

Hai rule **không có cùng mức mặc định**. Với bài toán kiểm soát chi phí, nên khai báo tường minh thay vì dựa vào default mà nhóm phát triển không để ý.

### 7.2. `immediate` không phải lựa chọn mặc định an toàn cho mọi trang

Một list gồm mười URL nhưng không viết `eagerness` có thể thể hiện ý định tải sớm **rất nhiều tài liệu**. Điều này dễ gây lãng phí, nhất là trên thiết bị yếu.

Hãy kiểm tra số ứng viên, độ lớn phản hồi và tỷ lệ được dùng trước khi mở rộng.

### 7.3. `eager` có khác `immediate` không?

Có sự khác biệt về **ý định quy tắc**. Tuy nhiên, trong một số triển khai hiện tại, với **list rules**, `eager` có thể có tác dụng gần hoặc giống `immediate` vì danh sách URL đã biết ngay.

Đừng tự thiết kế phép đo thời gian dựa vào giả định mọi browser luôn tạo ra bốn khoảng trì hoãn khác nhau.

### 7.4. Chiến lược thực hành

- Nút “Bài tiếp theo” rất có khả năng dùng: thử **prefetch list immediate**.
- Nhiều liên kết bài liên quan: thử **prefetch document moderate**.
- Một nút xem chi tiết mà số liệu cho thấy tỷ lệ click cao và trang nặng: cân nhắc **prerender moderate/conservative** cho cùng origin.
- URL có side effect hoặc nhạy cảm: **không đưa vào speculation**, bất kể `eagerness` thấp đến đâu.

## 8. Cây quyết định: khi nào không làm gì, prefetch hoặc prerender?

```text
Có trang điều hướng tương lai rõ ràng không?
             │
       ┌─────┴─────┐
      Không        Có
       │            │
       ▼            ▼
 Không dùng     GET của URL đích an toàn,
 Speculation    không gây side effect?
 Rules?             │
               ┌────┴────┐
              Không      Có
               │          │
               ▼          ▼
            Không      Xác suất
            đoán       người dùng vào?
                         │
                 ┌───────┴────────┐
                Thấp           Vừa/cao
                 │                │
                 ▼                ▼
           Không tải sớm     Chênh lệch
           hoặc thử very     tốc độ có đáng kể?
           conservative          │
                             ┌───┴───┐
                            Không   Có
                             │       │
                             ▼       ▼
                          Không    Chi phí
                          tải      prefetch?
                                   │
                             ┌─────┴─────┐
                            Hợp lý     Quá cao
                             │           │
                             ▼           ▼
                           Thử        Giảm tập
                          prefetch     ứng viên
                             │
                             ▼
                       Có đáng trả thêm
                      CPU, RAM, network
                      để prerender không?
                             │
                       ┌─────┴─────┐
                      Không       Có
                       │           │
                       ▼           ▼
                     Giữ        Thử prerender
                    prefetch    rất chọn lọc
```

### 8.1. Không tải trước vẫn là một quyết định đúng

Nếu trang nhẹ, người dùng hiếm khi nhấn link, thiết bị đang tiết kiệm dữ liệu hoặc nội dung nhạy cảm dễ thay đổi, việc **không dùng speculation** có thể tốt hơn.

Tối ưu hóa không đồng nghĩa “bật mọi API có sẵn”.

### 8.2. Thứ tự thử nghiệm hợp lý

1. Sửa trang đích: cache, script, CSS, ảnh và HTML.
2. Xác định những điều hướng có tỷ lệ cao.
3. Thử prefetch ít URL an toàn.
4. Đo tác dụng trên người dùng thực.
5. Chỉ thử prerender nếu lợi ích của việc chuẩn bị cả trang rõ ràng và có budget.
6. Giữ cơ chế tắt/thu hẹp rule khi thấy tác động tiêu cực.

## 9. Xác suất đoán đúng và chi phí của một lần đoán sai

Để chọn giữa hai kỹ thuật, cần một mô hình chi phí dù đơn giản.

Đặt:

- `N`: số lần một rule có cơ hội được kích hoạt trong giai đoạn đo.
- `p`: xác suất người dùng thực sự điều hướng đến URL được dự đoán **trước khi kết quả tải trước không còn dùng được**.
- `B_p`: số byte tải do **một prefetch tài liệu**.
- `B_r`: số byte tải do **một prerender** đã thực hiện đầy đủ, gồm tài liệu và tài nguyên phụ.
- `C_r`: CPU tính bằng mili giây của một prerender đầy đủ.
- `M_r`: dung lượng bộ nhớ trung bình mà prerender sử dụng trong lúc tồn tại.
- `T_r`: thời gian lưu trạng thái prerender tương ứng.

Trong mô hình đơn giản **một ứng viên, mỗi cơ hội có một lần speculation thành công và đầy đủ**, ta có:

\[
\text{Lần đoán đúng kỳ vọng}=N\times p
\]

\[
\text{Lần không dùng kỳ vọng}=N\times(1-p)
\]

\[
\text{Byte prefetch không dùng}\approx N(1-p)B_p
\]

\[
\text{Byte prerender không dùng}\approx N(1-p)B_r
\]

\[
\text{CPU prerender không dùng}\approx N(1-p)C_r
\]

Và để ước lượng ngân sách bộ nhớ theo thời gian:

\[
\text{Memory-time}\approx N\times M_r\times T_r
\]

### 9.1. Những giả định phải công khai

Các công thức trên là **mô hình giáo dục**, không phải phép đo chính xác trực tiếp của browser. Chúng giả định:

1. Mỗi cơ hội thực sự bắt đầu đúng một speculation.
2. Dữ liệu đã tải không được dùng lại ở chỗ khác nếu người dùng không điều hướng.
3. Không có cache hit chung, hủy tải giữa chừng hay chuyển mức ưu tiên.
4. Chi phí mỗi lần gần như bằng nhau.
5. Không có tương tác phức tạp giữa các ứng viên.

Thực tế trình duyệt **có thể bỏ qua gợi ý, hủy sớm, dùng cache, giảm mức tải hoặc thay đổi chi phí theo thiết bị**. Số liệu hiện trường phải được đo riêng.

### 9.2. Tỷ lệ click không hoàn toàn bằng tỷ lệ prefetch được dùng

Một người dùng có thể click sau khi cache hết hạn, đổi URL qua redirect, mở ở chế độ khác hoặc không kích hoạt đúng bản prerender.

Vì thế:

- `CTR` của link là tín hiệu dự đoán.
- **Prefetch reuse rate / prerender activation rate** mới gần hơn với lợi ích thực tế.
- **Speculation failure/cancellation rate** giúp giải thích vì sao một gợi ý không tạo lợi ích.

Không lấy 70% CTR rồi kết luận chắc chắn 70% speculation được dùng.

## 10. Bài toán mẫu: 1.000 cơ hội và hai mức chi phí

Giả sử một trang có liên kết “Xem chi tiết bài học”. Nhóm ghi nhận, trong một cửa sổ thời gian hợp lý:

- Có **1.000 cơ hội** tải trước.
- **30%** cơ hội dẫn tới điều hướng dùng được dự đoán.
- Prefetch một tài liệu cần trung bình **160 KiB**.
- Prerender một trang hoàn chỉnh cần trung bình **1 MiB** tài nguyên mạng.
- Prerender tiêu thụ thêm **180 ms CPU** cho mỗi lần hoàn thành.
- Bỏ qua cache và browser throttling để dễ tính.

### 10.1. Số lần đúng và không dùng

\[
N_{\text{đúng}}=1000\times0.30=300
\]

\[
N_{\text{không dùng}}=1000\times0.70=700
\]

### 10.2. Với prefetch

Tổng dữ liệu tải trước:

\[
1000\times160\ \text{KiB}=160\,000\ \text{KiB}
\]

Theo `1\ \text{MiB}=1024\ \text{KiB}`:

\[
160\,000/1024=156.25\ \text{MiB}
\]

Dữ liệu không được dùng:

\[
700\times160=112\,000\ \text{KiB}
\]

\[
112\,000/1024=109.375\ \text{MiB}
\]

Dữ liệu tải trước **có cơ hội được dùng**:

\[
300\times160/1024=46.875\ \text{MiB}
\]

**Ý nghĩa:** ngay cả prefetch chỉ tải HTML, 70% dự đoán sai vẫn có thể tạo hơn 109 MiB dữ liệu tải trước không dùng trong mô hình.

### 10.3. Với prerender

Tổng dữ liệu:

\[
1000\times1\ \text{MiB}=1000\ \text{MiB}
\]

Dữ liệu không dùng:

\[
700\times1\ \text{MiB}=700\ \text{MiB}
\]

CPU dành cho tất cả lần prerender:

\[
1000\times180\ \text{ms}=180\,000\ \text{ms}=180\ \text{s}
\]

CPU dành cho các lần không dùng:

\[
700\times180\ \text{ms}=126\,000\ \text{ms}=126\ \text{s}
\]

Tổng kết:

| Chỉ tiêu | Prefetch | Prerender |
| --- | ---: | ---: |
| Ứng viên được tải | 1.000 | 1.000 |
| Dự đoán được dùng | 300 | 300 |
| Không dùng | 700 | 700 |
| Tổng mạng tải trước | 156,25 MiB | 1.000 MiB |
| Mạng có nguy cơ lãng phí | 109,375 MiB | 700 MiB |
| CPU prerender đã giả định | Không áp dụng trong mô hình | 180 giây |
| CPU prerender ở lần không dùng | Không áp dụng | 126 giây |

Các con số **chỉ là dữ liệu giả định để học tính toán**, không phải định mức hay benchmark của Chrome hoặc một website cụ thể.

### 10.4. Có nên lập tức chọn prefetch?

Chưa thể kết luận chỉ từ số byte. Cần biết:

- Prerender tiết kiệm thêm bao nhiêu thời gian so với prefetch khi **được dùng thật**?
- Người dùng có đang ở mạng đắt hoặc thiết bị yếu không?
- Website có nhiều người dùng đồng thời khiến tải phụ tăng chi phí server không?
- Có thể hạ `eagerness` để bớt cơ hội bị kích hoạt sai không?
- Có thể chỉ áp dụng cho một nhóm link có xác suất cao hơn không?

Mục tiêu là đánh giá **lợi ích và chi phí cùng lúc**.

## 11. So sánh nhiều ứng viên: tổng xác suất không tự biến thành 100%

Giả sử trang có ba liên kết, với tỷ lệ điều hướng sau khi xuất hiện trên màn hình:

| Liên kết | Tỷ lệ mở trong thời gian liên quan | HTML dự kiến |
| --- | ---: | ---: |
| Bài tiếp theo | 60% | 120 KiB |
| Bài liên quan A | 20% | 180 KiB |
| Bài liên quan B | 5% | 220 KiB |

15% còn lại là rời trang hoặc một hành động khác. Giả sử một người chỉ mở tối đa một trong ba đích trong cửa sổ đánh giá.

### 11.1. Prefetch ngay cả ba liên kết

Tải trước mỗi cơ hội:

\[
120+180+220=520\ \text{KiB}
\]

Dữ liệu được dùng kỳ vọng:

\[
0.60(120)+0.20(180)+0.05(220)=119\ \text{KiB}
\]

Dữ liệu không dùng kỳ vọng:

\[
520-119=401\ \text{KiB}
\]

Tức là phần lớn byte tải sớm có thể **không được dùng** nếu prefetch cả ba.

### 11.2. Chỉ prefetch bài tiếp theo

Tải trước: `120 KiB`.

Dữ liệu được dùng kỳ vọng:

\[
0.60(120)=72\ \text{KiB}
\]

Lãng phí kỳ vọng:

\[
0.40(120)=48\ \text{KiB}
\]

Chi phí giảm rất nhiều, nhưng số điều hướng được tăng tốc cũng giảm.

### 11.3. Kết luận đúng

Không có phương án luôn tối ưu vì còn phụ thuộc giá trị thời gian tiết kiệm được trên từng đích. Tuy nhiên, các con số cho thấy **ưu tiên ứng viên xác suất cao** là cách kiểm soát chi phí hữu hiệu hơn việc prerender mọi link.

## 12. Đặt ngân sách tải trước theo sản phẩm

Một dự án nên đưa ra giới hạn **có thể đo**, thay vì chỉ ghi “trang đã nhanh hơn”.

Các ví dụ tiêu chí nội bộ để thử nghiệm:

- Không prerender các trang có GET làm thay đổi trạng thái.
- Bắt đầu với **một ứng viên prerender** có độ tin cậy cao mỗi ngữ cảnh.
- Giữ tỷ lệ activation/reuse đủ cao mới mở rộng.
- Đo **extra bytes**, CPU, bộ nhớ và tác động đến kết nối mạng yếu.
- Tạm giảm hoặc tắt chiến lược nếu core metrics của trang nguồn xấu đi.
- Không để speculation cạnh tranh tài nguyên với nội dung đang hiển thị.

Các ngưỡng cụ thể phải được lựa chọn theo dữ liệu của hệ thống. Ví dụ “chỉ prerender nếu activation ≥ 50%” có thể là **giả thuyết thử nghiệm**, không phải quy định chuẩn của HTML.

### 12.1. Phân nhóm thiết bị và mạng

Một rule có thể hợp lý trên máy desktop mạnh và mạng tốt nhưng không tốt trên thiết bị:

- Ít RAM.
- CPU chậm.
- Dữ liệu di động đắt.
- Đang trong chế độ tiết kiệm pin/dữ liệu.
- Có nhiều tab hoặc app đang chạy.

Trình duyệt có heuristic và giới hạn riêng; ứng dụng nên **tôn trọng quyết định** của nó, không cố tạo một hệ thống tải sớm riêng để vượt qua giới hạn của người dùng.

### 12.2. Không đo chỉ trang đích

Nếu prefetch/prerender cạnh tranh băng thông và CPU với trang hiện tại, nó có thể làm **trang nguồn chậm hơn** hoặc phản hồi kém hơn.

Cần đo đồng thời:

- Hiệu suất điều hướng **khi dùng dự đoán**.
- Hiệu suất trang nguồn **trong lúc tải trước**.
- Tổng byte, CPU và số request ngoài ý định.
- Tỷ lệ người dùng không điều hướng đến đích.

## 13. Rủi ro lớn nhất: URL GET có tác dụng phụ

Một yêu cầu speculative **có thể được gửi trước khi người dùng có ý định truy cập trang**. Nếu server hiểu việc GET URL là lệnh hành động, tải trước có thể gây sự cố.

Những URL cần tránh:

- `/logout`: có thể đăng xuất.
- `/cart/add?id=42`: có thể thêm hàng vào giỏ.
- `/account/delete`: không được tạo hành động xóa bằng GET.
- `/otp/send`: có thể gửi SMS mã OTP.
- URL làm tiêu hao “lượt đọc miễn phí”.
- URL bắt đầu thanh toán, đặt chỗ hoặc gửi email.
- URL kích hoạt tracking nghiệp vụ chỉ vì tài liệu bị yêu cầu.

### 13.1. Quy tắc HTTP đúng về mặt thiết kế

**GET nên an toàn theo ý nghĩa HTTP**: lấy tài nguyên, không thực hiện thay đổi trạng thái mà người dùng không yêu cầu. Với thao tác thay đổi dữ liệu, dùng phương thức và kiểm tra CSRF/quyền tương ứng.

Ví dụ:

```html
<!-- Trang xem thông tin: phù hợp để cân nhắc prefetch. -->
<a href="/san-pham/42">Xem sản phẩm</a>

<!-- Thao tác thêm vào giỏ: dùng biểu mẫu/action đúng. -->
<form action="/gio-hang/them" method="post">
  <input type="hidden" name="product_id" value="42">
  <button type="submit">Thêm vào giỏ</button>
</form>
```

Máy chủ phải kiểm tra dữ liệu/CSRF/quyền; HTML form không tự bảo đảm an toàn. Nhưng cách dùng POST cho hành động đổi trạng thái tránh biến **một link GET** thành lệnh có thể bị gọi sớm.

### 13.2. Không đưa URL tác dụng phụ vào rule

Sai về chủ đích:

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "urls": ["/logout", "/gio-hang/them?product_id=42"]
    }
  ]
}
</script>
```

Ngay cả khi trang dùng `prefetch` thay vì `prerender`, request GET có thể đủ để kích hoạt hành vi sai ở server.

### 13.3. Header `Sec-Purpose` để nhận diện request speculative

Yêu cầu speculative có thể mang:

```http
Sec-Purpose: prefetch
```

hoặc với prerender:

```http
Sec-Purpose: prefetch;prerender
```

Máy chủ có thể dùng header để nhận diện các request thử nghiệm, ghi log có kiểm soát hoặc xử lý khác. **Tuy nhiên:**

- Không biến header này thành cơ chế xác thực.
- Không giả định mọi request không có header đều là hành động thật của người dùng.
- Không dùng nó thay thiết kế GET an toàn và các kiểm tra trên server.
- Không phụ thuộc hoàn toàn vào header của một trình duyệt để xác định nghiệp vụ.

Nếu endpoint có side effect, cần **sửa endpoint** chứ không chỉ thêm điều kiện đặc biệt cho prefetch.

## 14. Prefetch không chạy JS, prerender có thể chạy JS trước khi người dùng nhìn thấy trang

Điểm này quan trọng với hệ thống thực.

### 14.1. Khi prefetch

Trình duyệt lấy trước document response. JavaScript của tài liệu đích **không được thực thi chỉ vì response HTML được prefetch**.

Nhưng server đã nhận một yêu cầu HTTP, vì thế side effect ở **GET phía server** vẫn nguy hiểm.

### 14.2. Khi prerender

Trang đích có thể:

- Phân tích HTML.
- Tải CSS/JS/ảnh và tài nguyên phụ.
- Chạy JavaScript được phép trong trạng thái ẩn.
- Gửi request fetch do script khởi tạo.
- Gây thống kê sai nếu ứng dụng coi `DOMContentLoaded` là “đã được người dùng xem”.

Nếu script có:

```js
recordPageView();
startBillingTimer();
sendWelcomeEmail();
```

ngay khi module chạy, những hành động ấy có thể xảy ra **trong prerender** dù người dùng chưa hề mở trang.

**Không nên** thực hiện những hành động có tác dụng phụ không thể đảo ngược ở thời điểm khởi tạo trang mà không xét trạng thái prerender.

### 14.3. Hoãn hành vi phụ thuộc việc người dùng thật sự xem trang

Một mẫu minh họa:

```js
function onPageVisibleToUser() {
  // Chỉ chạy logic cho lần trang thực sự được kích hoạt.
  // Việc đếm pageview cũng cần cơ chế tránh đếm trùng.
  initializeVisiblePageAnalytics();
}

if ("prerendering" in document && document.prerendering) {
  document.addEventListener(
    "prerenderingchange",
    onPageVisibleToUser,
    { once: true }
  );
} else {
  onPageVisibleToUser();
}
```

**Giới hạn:** hàm `initializeVisiblePageAnalytics` là tên minh họa, không có sẵn trong nền tảng. Code thực tế cần cài đặt và kiểm tra tránh đếm trùng với analytics SDK khác.

### 14.4. Không phải mọi API đều hoạt động bình thường trong prerender

Một số API cần focus/hiển thị, ví dụ clipboard, hộp thoại, mở cửa sổ, chia sẻ hoặc API nhạy cảm khác, có thể bị **hoãn, hạn chế hoặc khiến prerender bị hủy**. Script viết cho trang chỉ chạy ở foreground cần được kiểm thử khi trang bắt đầu ở trạng thái prerender.

Đừng cố vượt qua các giới hạn ấy bằng cách ép API chạy; hãy hoãn công việc đến activation khi phù hợp.

## 15. Vòng đời prerender và các mốc hiệu năng

Một sơ đồ khái niệm:

```text
Trang nguồn có quy tắc prerender
               │
               ▼
Browser quyết định khởi động?
       ┌───────┴────────┐
      Không             Có
       │                 │
       ▼                 ▼
Điều hướng thường    Tạo trang ẩn
                         │
                  ┌──────┴──────┐
                  │             │
            Tiếp tục chạy    Bị hủy/thất bại
                  │             │
                  ▼             ▼
          Người dùng mở?   Điều hướng thường
             ┌────┴────┐
            Có        Không
             │          │
             ▼          ▼
        Activation    Hủy/loại bỏ
             │
             ▼
   Trạng thái trang trở thành
   trang đích được người dùng xem
```

### 15.1. `document.prerendering`

Trong môi trường hỗ trợ, property này giúp xác định tài liệu có đang trong trạng thái prerender hay không.

```js
if (document.prerendering) {
  console.log("Đang chuẩn bị trang trong nền.");
}
```

Đây không phải dấu hiệu tất cả trang **đã từng** prerender trong lịch sử đều còn có `document.prerendering === true`. Sau activation, nó không còn trong trạng thái ấy.

### 15.2. `prerenderingchange`

Sự kiện được dùng để phát hiện chuyển từ prerender sang trạng thái được kích hoạt:

```js
document.addEventListener("prerenderingchange", () => {
  console.log("Prerender đã chuyển sang trạng thái hiển thị.");
}, { once: true });
```

Không nên đăng ký duy nhất sự kiện này rồi chờ mãi trên một trang **không prerender**. Hãy dùng mẫu có nhánh `else` như phần 14.

### 15.3. `PerformanceNavigationTiming.activationStart`

Có thể quan sát:

```js
const nav = performance.getEntriesByType("navigation")[0];

if (nav) {
  console.log("activationStart:", nav.activationStart);
}
```

Trong những môi trường hỗ trợ, `activationStart > 0` có thể là tín hiệu trang được kích hoạt từ prerender. Cần xác nhận ý nghĩa và sự hỗ trợ của API trên browser mục tiêu; đây không phải cờ “tất cả hoạt động speculation đã thành công”.

### 15.4. `performance.getEntriesByType("navigation")` còn dùng đo gì?

Navigation Timing cung cấp các mốc thời gian như response, DOM và load. Nhưng với prerender, thời điểm trước activation và sau activation có thể khác thường so với điều hướng thường.

Khi phân tích dữ liệu, không lấy một dấu thời gian mà không cân nhắc **activationStart** và mô hình đo của chỉ số muốn báo cáo.

## 16. Prefetch reuse và bộ nhớ đệm: tải trước không phải lúc nào cũng được dùng

Khi một response HTML được prefetch:

- Browser có thể giữ nó trong cache phục vụ điều hướng tương lai.
- Cache có thời hạn, ngân sách hoặc điều kiện sử dụng.
- Điều hướng thực tế cần khớp các yêu cầu liên quan.
- Một số header/cookie/redirect/đặc điểm nội dung có thể ảnh hưởng khả năng reuse.

Khi trang đích đổi nội dung nhanh, người dùng có nguy cơ thấy **nội dung cũ** nếu sử dụng prefetch trước đó. Ví dụ giá hàng, số ghế còn, tình trạng bài kiểm tra, quyền truy cập vừa thay đổi.

### 16.1. Không dùng prefetch cho dữ liệu cần chính xác tuyệt đối mà không có cơ chế cập nhật

Ví dụ trang “Số chỗ còn trống” có trạng thái thay đổi từng giây. Một bản HTML prefetch có thể không còn mới khi người dùng click.

Giải pháp tùy trường hợp:

1. Không prefetch trang nhạy cảm về thời gian.
2. Chỉ prefetch phần tài liệu ổn định, lấy dữ liệu mới sau điều hướng.
3. Dùng API xác nhận dữ liệu ở bước quyết định.
4. Kiểm tra cache policy và các cơ chế làm mới liên quan.

### 16.2. HTTP cache và speculation cache không đồng nhất

Một bản prefetch có thể được giữ trong cache riêng liên quan document/điều hướng; không nên suy rằng:

> “Tôi nhìn thấy response đã tải, nên mọi lần điều hướng trong tương lai sẽ dùng nó mãi.”

Cache có thể bị loại khi rời trang, hết hạn hoặc do điều kiện trình duyệt. Hãy đo **response thực sự được sử dụng**.

### 16.3. Prerender còn có trạng thái JavaScript cũ

Nếu trang đã prerender và một dữ kiện thay đổi ở trang nguồn (ví dụ người dùng thêm món vào giỏ), state của trang đã chuẩn bị có thể không còn đúng.

Cần xử lý tái đồng bộ hoặc tránh prerender những trang phụ thuộc quá nhiều vào trạng thái đang thay đổi.

## 17. Same-origin, same-site và cross-site: giới hạn bảo mật/riêng tư

Ba khái niệm không nên trộn lẫn:

- **Same-origin:** cùng scheme, host và port.
- **Same-site:** có quan hệ site theo quy tắc của trình duyệt, có thể khác origin, ví dụ các subdomain trong cùng site.
- **Cross-site:** khác site.

### 17.1. Prefetch có thể hỗ trợ cross-site, nhưng có hạn chế

Speculation Rules prefetch có cơ chế cho tài liệu trên site khác trong những điều kiện được cho phép. **Không được** suy rằng mọi URL ngoài site đều được prefetch:

- Cookie của site đích có thể khiến browser từ chối việc prefetch cross-site theo chính sách riêng tư.
- Có thể có yêu cầu hoặc tùy chọn liên quan bảo vệ địa chỉ IP và referrer.
- Browser có thể áp dụng các hạn chế khác theo phiên bản và chế độ người dùng.

Trong lần triển khai đầu, nên ưu tiên **URL cùng origin** mà bạn kiểm soát để dễ đánh giá chi phí và side effect.

### 17.2. Prerender mặc định thường giới hạn same-origin

Các triển khai phổ biến của cơ chế prerender hiện đại thường chỉ cho prerender **same-origin** theo mặc định.

Prerender **cross-origin nhưng same-site** có thể được cho phép nếu origin đích opt-in bằng HTTP header:

```http
Supports-Loading-Mode: credentialed-prerender
```

Đây là một trường hợp triển khai có yêu cầu bảo mật riêng, không phải cờ giúp prerender mọi trang Internet. Prerender cross-site không nên được coi là tính năng có sẵn.

### 17.3. Không cố né hạn chế riêng tư

Nếu browser bỏ qua speculation do Data Saver, giới hạn cookie hoặc quan ngại riêng tư, hãy để điều hướng thường hoạt động. Đừng tạo request chạy nền bằng script để ép tải cùng URL trái với các chính sách người dùng.

### 17.4. Cẩn trọng với nội dung cá nhân hóa

Trang tài khoản chứa thông tin cá nhân có thể không phù hợp cho chiến lược tải trước rộng. Rủi ro gồm:

- Request không cần thiết mang thông tin phiên.
- Nội dung thay đổi khi user đang thao tác ở trang nguồn.
- Bộ đếm lượt sử dụng.
- Dữ liệu nhạy cảm được đưa vào bộ nhớ trước khi cần.

Cần đánh giá riêng về quyền riêng tư và phiên làm việc, không chỉ xem tốc độ.

## 18. `referrer_policy`, `requires` và vấn đề nguồn dữ liệu

Một rule có thể mang những cấu hình bổ sung cho một số trường hợp:

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "source": "list",
      "urls": ["https://docs.example.org/guide"],
      "requires": ["anonymous-client-ip-when-cross-origin"],
      "referrer_policy": "no-referrer"
    }
  ]
}
</script>
```

Ví dụ này minh họa **cú pháp có thể dùng khi phù hợp**, không bảo đảm một trang trên origin khác được tải trước trong mọi browser.

- `referrer_policy` chỉ dẫn chính sách referrer cho request theo quy tắc được hỗ trợ.
- `requires` có thể nêu các điều kiện hoặc khả năng nhất định mà môi trường cần đáp ứng.
- Yêu cầu mang ý nghĩa riêng tư như `anonymous-client-ip-when-cross-origin` chỉ hoạt động trong điều kiện phù hợp của browser.

### 18.1. Không dùng `requires` tùy tiện

Một điều kiện không thể thỏa có thể khiến speculation **không diễn ra**. Vì vậy, đừng thêm `requires` từ một ví dụ trên mạng mà không hiểu mục đích, giá trị hỗ trợ và tác động.

### 18.2. Đánh giá request thực tế

Khi thử URL cross-origin, kiểm tra trong DevTools và ở phía server thử nghiệm:

- URL nào được request?
- Có cookie hay không?
- Header `Sec-Purpose` và `Referer` có gì?
- Có redirect không?
- Browser có hủy vì chính sách riêng tư không?

Không ghi thông tin nhạy cảm vào báo cáo test hoặc analytics.

## 19. CSP và cách phân phối rule bằng HTTP header

### 19.1. Inline `script type="speculationrules"` có thể chịu CSP

Nếu website đặt Content Security Policy, script inline chứa speculation rules cần được cho phép theo chính sách phù hợp, ví dụ source expression `'inline-speculation-rules'` hoặc nonce/hash được hỗ trợ.

Ví dụ minh họa **một đoạn chính sách**, không phải cấu hình bảo mật đầy đủ cho sản phẩm:

```http
Content-Security-Policy: script-src 'self' 'inline-speculation-rules'
```

Một ứng dụng có CSP phức tạp cần đánh giá ảnh hưởng của toàn bộ policy. Không mở rộng `script-src` bằng `'unsafe-inline'` chỉ để làm demo hoạt động nếu có cách cho phép hẹp hơn.

### 19.2. Tệp rule ngoài qua `Speculation-Rules` header

Máy chủ có thể gửi:

```http
Speculation-Rules: "/rules/lesson-navigation.json"
```

Tệp được tham chiếu phải chứa JSON Speculation Rules hợp lệ và được phục vụ bằng MIME phù hợp:

```http
Content-Type: application/speculationrules+json
```

Nội dung tệp minh họa:

```json
{
  "prefetch": [
    {
      "source": "document",
      "where": {
        "selector_matches": "a.prefetch-safe"
      },
      "eagerness": "moderate"
    }
  ]
}
```

**Lợi ích:** server/CDN có thể cấu hình speculation mà không cần nhúng JSON vào từng trang HTML. **Rủi ro:** phải quản lý response header, MIME, cache policy, đường URL và điều kiện tải rule.

### 19.3. Đừng nhầm với `<script src="/rules.json">`

Không nên dùng:

```html
<script type="speculationrules" src="/rules/lesson-navigation.json"></script>
```

như cách thay thế chuẩn cho HTTP header. Theo mô hình tài liệu, thẻ `speculationrules` dùng nội dung inline; tệp ngoài được chỉ định bằng **header `Speculation-Rules`**.

### 19.4. Nhiều bộ quy tắc có thể cùng tồn tại

Tài liệu có thể nhận rule từ inline script và từ header. Nhưng nhiều rule chồng nhau có thể làm tăng số ứng viên/công việc, không tự biến thành một budget bạn đã dự kiến.

Hãy quản lý một chính sách chung: URL nào hợp lệ, hành động gì, mức eagerness nào và ai chịu trách nhiệm đo tác động.

## 20. Đo sự khác biệt giữa “rule tồn tại” và “trình duyệt đã tải”

Một rule parse đúng **không bảo đảm** browser đã thực hiện request. Cần tách các trạng thái đo:

```text
Rule được viết
      │
      ▼
Rule được browser parse thành công
      │
      ▼
URL trở thành candidate
      │
      ▼
Browser quyết định có speculation?
      │
  ┌───┴───┐
 Không    Có
  │        │
  ▼        ▼
Bỏ qua  Bắt đầu tải/chuẩn bị
           │
       ┌───┴─────────┐
       │             │
   Hoàn thành    Thất bại/hủy
       │
       ▼
Người dùng thật sự đi tới?
       │
   ┌───┴───┐
   Có     Không
   │        │
   ▼        ▼
Reuse/    Lãng phí
Activate  hoặc bị loại
```

### 20.1. Những tỷ lệ nên phân biệt

- **Candidate rate:** số URL được rule chọn trên mỗi phiên.
- **Attempt rate:** bao nhiêu ứng viên được browser thực sự bắt đầu tải.
- **Success/ready rate:** bao nhiêu lần đã tải/sẵn sàng.
- **Use/activation rate:** bao nhiêu kết quả đã chuẩn bị được dùng.
- **Cancellation/failure rate:** bao nhiêu lần bị hủy hoặc lỗi.

Không dùng mỗi số “100 rule matched” như bằng chứng 100 điều hướng đã nhanh hơn.

### 20.2. Tính đúng đơn vị

Nếu mỗi phiên tạo ba ứng viên, đừng lấy số ứng viên chia cho số phiên rồi gọi là “tỷ lệ hit của phiên”. Nên xác định rõ mẫu số:

\[
\text{Reuse rate}
=\frac{\text{số prefetch được dùng}}{\text{số prefetch đã thực hiện}}
\]

\[
\text{Activation rate}
=\frac{\text{số prerender được kích hoạt}}{\text{số prerender đã thực hiện}}
\]

Các định nghĩa ở đây là cách tính **nội bộ** minh họa; cần xác định trạng thái “đã thực hiện” nhất quán trong hệ thống đo.

## 21. DevTools: kiểm tra rule, request và lý do thất bại

Trong Chrome DevTools ở các phiên bản hỗ trợ, có nhóm công cụ về **Speculative loads** (vị trí/tab có thể đổi theo phiên bản).

### 21.1. Các bước kiểm thử

1. Mở DevTools **trước khi tải lại trang** để công cụ có thể quan sát các speculation khởi tạo sớm.
2. Tải lại trang nguồn qua HTTP/HTTPS.
3. Tìm **Application → Background services → Speculative loads**, hoặc mục tương ứng.
4. Xem **Rules**: JSON có được nhận không, source có đúng không.
5. Xem **Speculations**: URL candidate nào được tạo, trạng thái nào, có thất bại/hủy không.
6. Kiểm tra **Network** để thấy request tài liệu và tài nguyên phụ; lọc các request speculative khi công cụ hỗ trợ.
7. Nhấn liên kết đúng URL để kiểm tra việc dùng prefetch hoặc activation prerender.
8. Xem thông tin trên trang đích: có dấu hiệu trang được prerender và kích hoạt không.
9. Lặp lại khi mạng bị điều tiết và trên thiết bị/điều kiện khác.
10. Ghi lại phiên bản browser vì UI và chính sách có thể thay đổi.

### 21.2. Header request

Đối với request speculative:

```http
Sec-Purpose: prefetch
```

hoặc:

```http
Sec-Purpose: prefetch;prerender
```

Kiểm tra request thực tế để phân biệt prefetch với prerender, đồng thời đối chiếu response headers.

### 21.3. Tại sao một prerender bị hủy?

Các lý do có thể gồm:

- Không phù hợp giới hạn origin/site.
- Browser thiếu bộ nhớ hoặc đổi ưu tiên.
- User bật chế độ tiết kiệm tài nguyên.
- URL/response không đủ điều kiện.
- Một API của trang đích không tương thích prerender.
- Chuyển hướng hoặc điều kiện điều hướng không được hỗ trợ.
- Trang nguồn thay đổi hoặc người dùng rời đi.
- CSP, policy hoặc các hạn chế khác.

Không đoán bằng một nguyên nhân duy nhất. DevTools có thể hiển thị **lý do cụ thể**; hãy lưu chúng làm dữ liệu cải thiện rule.

### 21.4. Đừng nhầm tải trước với browser cache thông thường

Một request 200 từ Network khi đã click chưa chắc chứng minh prefetch **không** hoạt động; có thể trình duyệt đã dùng response từ cache theo cách công cụ hiển thị riêng. Ngược lại, không thấy request thứ hai cũng chưa chắc là prerender.

Cần đối chiếu **Speculations state**, timing và những thông tin kết quả điều hướng được công cụ cung cấp.

## 22. Đo từ chính trang đích khi phù hợp

### 22.1. Phát hiện trang đang prerender

```js
const currentlyPrerendering =
  "prerendering" in document && document.prerendering;

console.log("Prerender đang hoạt động?", currentlyPrerendering);
```

Mã này chỉ giúp hiểu trạng thái tại thời điểm chạy.

### 22.2. Phát hiện trang được kích hoạt từ prerender

```js
const nav = performance.getEntriesByType("navigation")[0];

const activatedFromPrerender =
  Boolean(nav && nav.activationStart > 0);

console.log("Có dấu hiệu activation từ prerender?",
            activatedFromPrerender);
```

Cần kiểm tra tương thích API và ý nghĩa timing trên môi trường thật. Không xem đây là cách đo đầy đủ số lần browser **đã thử nhưng thất bại**.

### 22.3. Quan sát prefetch được dùng

Trong môi trường hỗ trợ, `PerformanceResourceTiming.deliveryType` của navigation có thể cho giá trị `"navigational-prefetch"`:

```js
const nav = performance.getEntriesByType("navigation")[0];

if (nav && "deliveryType" in nav) {
  console.log("Delivery type:", nav.deliveryType);
}
```

Nhưng một kết quả khác không chứng minh chắc chắn browser chưa từng prefetch URL, vì request có thể không được dùng hoặc API chưa hỗ trợ theo cách kỳ vọng.

### 22.4. Không gửi dữ liệu người dùng mà không có cơ sở

Khi đo rule, chỉ gửi metric cần thiết và tránh URL query chứa dữ liệu cá nhân. Cần có chính sách quyền riêng tư, lưu trữ và mục đích xử lý rõ ràng. Không gửi nội dung form nhạy cảm vào analytics chỉ để đo thời gian điều hướng.

## 23. Đánh giá hiệu quả bằng thử nghiệm có đối chứng

Một triển khai tốt cần so sánh với **nhóm không có speculation** hoặc một chiến lược đối chứng tương đương.

Ví dụ ba nhóm:

- **A — Control:** không có Speculation Rules.
- **B — Prefetch:** chỉ prefetch bài tiếp theo, moderate/immediate tùy thiết kế.
- **C — Prerender:** chỉ prerender một trang đích có xác suất cao với eagerness thận trọng.

### 23.1. Nhóm chỉ số cần xem

| Nhóm | Chỉ số minh họa | Câu hỏi |
| --- | --- | --- |
| Điều hướng | LCP, thời gian đến nội dung có thể dùng, activationStart khi có | Người dùng mở trang nhanh hơn thật không? |
| Trang nguồn | INP hoặc độ trễ tương tác, tài nguyên mạng | Speculation có làm trang đang đọc kém mượt không? |
| Speculation | attempts, ready, reused, activated, canceled | Dự đoán có được tận dụng không? |
| Chi phí máy khách | Extra bytes, CPU time, memory pressure | Thiết bị có phải trả chi phí quá lớn? |
| Máy chủ/CDN | Request rate, băng thông, CPU backend | Tải phụ có tăng đáng kể không? |
| Chất lượng nghiệp vụ | Tỷ lệ hoàn tất tác vụ, lỗi, nội dung cũ | Tối ưu có gây sai hành vi không? |

### 23.2. Đọc LCP của prerender cẩn thận

Một trang đã prerender có một phần công việc hoàn tất **trước activation**. Khi dùng các metric hiệu năng, phải hiểu quy tắc điều chỉnh/diễn giải thời điểm cho prerender. Không tự lấy timestamp cũ làm thời gian người dùng chờ sau click.

Sử dụng thư viện đo hoặc phương pháp RUM được cập nhật cho prerender khi phù hợp, ghi phiên bản và định nghĩa metric.

### 23.3. Tránh thiên lệch mẫu

Chỉ đo các lần speculation **thành công** sẽ làm kết quả quá đẹp. Người dùng bị giới hạn tài nguyên và những lần speculation thất bại cũng nằm trong trải nghiệm thật.

Đánh giá nên bao gồm:

- Người dùng **được phân vào chiến lược**.
- Người dùng **không click**.
- Người dùng **click nhưng không có speculation sẵn**.
- Người dùng **click và activation thành công**.
- Thiết bị/mạng có kết quả xấu.

### 23.4. Chi phí và lợi ích ở cấp phiên

Một lần prerender có thể tăng tốc một lần điều hướng, nhưng nếu mỗi phiên browser đã bắt đầu bốn lần prerender mà chỉ dùng một, tổng chi phí có thể rất khác.

Hãy đo **per session**, **per successful navigation** và **per candidate**. Không chỉ đo một con số tốc độ trang đích.

## 24. Ví dụ hoàn chỉnh: bài học có prefetch chọn lọc và prerender thận trọng

Giả sử website bài học đã xác nhận:

- Trang bài tiếp theo cùng origin là nội dung GET an toàn.
- Trang từ vựng cũng là nội dung tĩnh, nhưng xác suất được mở thấp hơn.
- Trang tài khoản và các URL thay đổi trạng thái **không được speculation**.
- JS là phần bổ sung; tài liệu, liên kết và form nền luôn có sẵn.

### 24.1. Tệp `index.html`

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>HTML: Bài 1 | WEB_HTML</title>
  <meta name="description"
        content="Bài học HTML và liên kết học tiếp.">

  <style>
    body {
      max-width: 48rem;
      margin: 0 auto;
      padding: 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
    }

    :focus-visible {
      outline: 3px solid #0753bc;
      outline-offset: 3px;
    }

    nav a {
      display: inline-block;
      padding: 0.35rem;
    }
  </style>

  <script type="speculationrules">
  {
    "prefetch": [
      {
        "source": "document",
        "where": {
          "selector_matches": "a.prefetch-safe"
        },
        "eagerness": "moderate"
      }
    ],
    "prerender": [
      {
        "source": "document",
        "where": {
          "selector_matches": "a.prerender-safe"
        },
        "eagerness": "conservative"
      }
    ]
  }
  </script>
</head>

<body>
  <a href="#main">Bỏ qua điều hướng</a>

  <header>
    <nav aria-label="Điều hướng chính">
      <a href="/">Trang chủ</a>
      <a href="/khoa-hoc/html">Khóa HTML</a>
      <a href="/ho-tro">Hỗ trợ</a>
    </nav>
  </header>

  <main id="main">
    <h1>HTML: Bài 1 — Cấu trúc tài liệu</h1>

    <p>
      Một trang HTML có thể đọc được bằng heading,
      đoạn văn, liên kết và biểu mẫu ngay cả khi JS lỗi.
    </p>

    <section aria-labelledby="follow-up">
      <h2 id="follow-up">Học tiếp</h2>

      <p>
        <a
          class="prerender-safe"
          href="/bai-hoc/html/bai-2">
          Bài 2 — Liên kết và điều hướng
        </a>
      </p>

      <p>
        <a
          class="prefetch-safe"
          href="/bai-hoc/html/tu-vung">
          Từ vựng HTML
        </a>
      </p>
    </section>

    <section aria-labelledby="feedback-title">
      <h2 id="feedback-title">Phản hồi về bài học</h2>

      <form action="/phan-hoi" method="post">
        <label for="message">Góp ý</label>
        <textarea
          id="message"
          name="message"
          rows="3"
          required></textarea>

        <button type="submit">Gửi góp ý</button>
      </form>
    </section>

    <p>
      <a href="/tai-khoan">
        Xem tài khoản
      </a>
    </p>
  </main>

  <footer>
    <p>Nội dung học phần WEB_HTML.</p>
  </footer>
</body>
</html>
```

### 24.2. Vì sao phân loại hai liên kết khác nhau?

- **Bài 2:** liên kết học tiếp có độ quan tâm cao theo giả định sản phẩm và cùng origin, nên được **xem xét prerender** nhưng chọn `conservative` để giảm việc chạy quá sớm.
- **Từ vựng:** có thể xem nhưng không chắc; **prefetch moderate** có chi phí thấp hơn.
- **Tài khoản:** không được gắn class speculation vì cần đánh giá riêng nội dung cá nhân hóa.
- **Form phản hồi:** POST là hành động thay đổi trạng thái, không nằm trong quy tắc tài liệu GET.

**Chú ý:** đây là thiết kế ví dụ, không phải bằng chứng thực nghiệm rằng bài 2 có xác suất cao. Website thật phải thu số liệu và điều chỉnh.

### 24.3. Khi JavaScript bị vô hiệu hóa

- Heading và nội dung chính vẫn hiện.
- Link Bài 2 và Từ vựng vẫn điều hướng bằng `href` bình thường.
- Form có `action` và `method`; máy chủ cần xử lý endpoint.
- Browser không hỗ trợ Speculation Rules có thể bỏ qua script rule và điều hướng như thường lệ.

### 24.4. Khi CSS tải lỗi

Các phần tử vẫn nằm trong DOM theo thứ tự có nghĩa. Link vẫn dùng được, focus vẫn có thể điều hướng bằng bàn phím theo cơ chế mặc định, và form vẫn có nhãn.

### 24.5. Khi prerender bị hủy

Click vào Bài 2 **không phải thao tác đã thất bại**. Browser có thể thực hiện điều hướng thường. Đó là nền tảng quan trọng của progressive enhancement: **không tạo phụ thuộc chức năng vào việc speculation có thành công**.

### 24.6. Khi module trang đích khởi tạo analytics

Nếu Bài 2 có JavaScript đếm pageview, mã trang đích phải tính đến `document.prerendering` và activation như phần 14, không đếm một lượt xem chỉ vì trang đã được chuẩn bị trong nền.

## 25. Cách thiết kế rule an toàn cho website nhiều liên kết

Một trang có thể có hàng trăm link. Không nên bắt đầu bằng rule toàn bộ `"href_matches": "/*"` để prerender mọi URL rồi chỉ hy vọng browser tự giới hạn.

### 25.1. Ưu tiên allowlist

Trong template HTML server:

```html
<a class="may-prefetch" href="/docs/intro">
  Giới thiệu
</a>

<a href="/cart/add?item=7">
  Thêm vào giỏ
</a>
```

Chỉ những link đã được phân loại an toàn được gắn class.

Rule:

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "where": {
        "selector_matches": "a.may-prefetch"
      },
      "eagerness": "moderate"
    }
  ]
}
</script>
```

### 25.2. Loại trừ bằng `not` chỉ là một lớp bảo vệ

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "where": {
        "and": [
          { "href_matches": "/docs/*" },
          {
            "not": {
              "selector_matches": ".no-speculation"
            }
          }
        ]
      },
      "eagerness": "moderate"
    }
  ]
}
</script>
```

Kỹ thuật này hữu ích, nhưng nếu một endpoint mới dưới `/docs/` gây side effect, rule vẫn có thể chọn nhầm. Server phải bảo đảm GET an toàn; để giảm rủi ro vận hành, allowlist cụ thể đôi khi dễ kiểm soát hơn.

### 25.3. Thử quy tắc khi HTML thay đổi động

Document rules có thể xét những link hiện có hoặc được thêm vào tài liệu theo hành vi triển khai. Khi ứng dụng thêm/xóa link bằng JS, hãy kiểm tra:

- Link mới có được chọn không?
- Rule có tạo speculation mới không?
- URL được tạo có cần kiểm tra trạng thái đăng nhập không?
- Có xảy ra nhiều request không mong muốn?
- Khi link bị xóa, trình duyệt xử lý speculation thế nào?

Không chỉ thử với bản HTML tĩnh nếu sản phẩm thật thay DOM liên tục.

## 26. Tình huống 1: trang bài học có nút Tiếp tục

Dữ kiện giả định:

- Trang tiếp theo có HTML **90 KiB**.
- 75% lượt đọc kết thúc bằng click **Tiếp tục** trong khoảng thời gian có thể reuse.
- Chi phí prerender hoàn chỉnh **850 KiB**, thêm **120 ms CPU**.
- Có 2.000 cơ hội mỗi ngày.
- Trang đích chỉ đọc nội dung, không có side effect GET hoặc script.

### 26.1. Prefetch có chi phí lãng phí bao nhiêu?

\[
N_{\text{không dùng}}=2000(1-0.75)=500
\]

\[
B_{\text{lãng phí, prefetch}}=500(90)=45\,000\ \text{KiB}
\]

\[
45\,000/1024\approx43.95\ \text{MiB}
\]

### 26.2. Prerender có chi phí lãng phí bao nhiêu?

\[
B_{\text{lãng phí, prerender}}
=500(850)=425\,000\ \text{KiB}
\]

\[
425\,000/1024\approx415.04\ \text{MiB}
\]

\[
CPU_{\text{không dùng}}
=500(120\ \text{ms})=60\ \text{s}
\]

### 26.3. Nên thử gì trước?

Vì tỷ lệ điều hướng cao, cả hai có thể đáng cân nhắc, nhưng mô hình cho thấy prerender lãng phí nhiều hơn. Một chiến lược có kiểm soát:

1. Thử **prefetch list** cho một URL bài tiếp theo.
2. Đo reuse và tốc độ sau click.
3. Thử **prerender conservative** trên một phần traffic hoặc thiết bị phù hợp.
4. So sánh lợi ích của prerender so với phần byte/CPU/bộ nhớ tăng.
5. Giữ cách tốt hơn theo dữ liệu thực, không chỉ dựa vào giả định.

Nếu trang đích load chậm chủ yếu do JavaScript, prerender **có tiềm năng** hơn prefetch, nhưng chính điều đó cũng làm CPU prerender đắt hơn.

## 27. Tình huống 2: trang thương mại điện tử với giá và tồn kho

Giả sử:

- Trang danh mục có 50 sản phẩm.
- Người dùng thường mở 1–2 sản phẩm.
- Giá và tồn kho thay đổi liên tục.
- Một số link thao tác cũ dùng GET để thêm vào giỏ.

### 27.1. Vì sao prerender cả 50 trang là lựa chọn xấu?

- Nhiều ứng viên sẽ không được dùng.
- CPU, mạng, bộ nhớ tăng rất mạnh.
- Nội dung cá nhân hóa hoặc tồn kho có thể cũ.
- Các request từ script trong prerender có thể gây hệ quả không mong muốn.
- Browser có thể bỏ qua/hủy nhiều ứng viên do ngân sách.

### 27.2. Một phương án an toàn hơn

- **Không speculate** các URL thao tác thay đổi trạng thái.
- Chuyển các hành động thêm vào giỏ sang POST và bảo vệ server.
- Chọn một số trang sản phẩm bằng tín hiệu mạnh như người dùng bắt đầu tương tác, sau khi xác minh endpoint GET an toàn.
- Thử **prefetch moderate** cho liên kết được quan tâm cao.
- Chỉ cân nhắc prerender một ứng viên same-origin khi lợi ích rõ.
- Khi điều hướng tới sản phẩm, **xác nhận lại tồn kho và giá** trước khi mua.

### 27.3. Chỉ tối ưu tốc độ có đủ không?

Không. Nếu hiển thị giá cũ rồi người dùng thanh toán thất bại, trải nghiệm có thể tệ hơn dù trang mở nhanh hơn vài trăm mili giây.

Chiến lược tải trước phải phục vụ **nhiệm vụ đúng**, không làm sai dữ liệu nghiệp vụ.

## 28. Tình huống 3: liên kết đăng nhập, đăng xuất và tài liệu bên ngoài

Giả sử một trang có:

```html
<nav aria-label="Tài khoản và hỗ trợ">
  <a href="/tai-khoan/dang-xuat">Đăng xuất</a>
  <a href="/tai-lieu/cong-khai">Tài liệu công khai</a>
  <a href="https://external.example.org/guide">Hướng dẫn ngoài</a>
</nav>
```

### 28.1. Đăng xuất

Không prefetch/prerender. Endpoint GET đăng xuất nên được xem xét sửa thiết kế, vì một request lấy tài liệu không nên làm thay đổi phiên theo cách không chủ ý.

### 28.2. Tài liệu công khai cùng origin

Có thể cân nhắc prefetch nếu biết xác suất điều hướng, chi phí thấp và dữ liệu ổn định. Prerender chỉ nếu thật sự có lợi ích đáng kể.

### 28.3. Hướng dẫn ngoài

Không mặc định prerender: giới hạn origin/site và quyền riêng tư áp dụng. Prefetch cross-site có các hạn chế về cookie và môi trường; đừng xây trải nghiệm quan trọng dựa vào việc nó chắc chắn chạy.

### 28.4. Có nên thêm `requires` để ép tải không?

Không. `requires` diễn đạt điều kiện/khả năng mà browser cần có, **không ép browser bỏ qua chính sách riêng tư**. Điều hướng bằng `<a href>` vẫn là cách hoạt động cơ bản.

## 29. Những lỗi tư duy thường gặp

**“Prefetch và prerender đều tải toàn bộ trang trước.”** Sai. Prefetch tài liệu nhẹ hơn; prerender mới chuẩn bị cả trang cùng nhiều công việc phụ.

**“Có rule là browser phải tải.”** Sai. Đây là gợi ý; browser có thể bỏ qua.

**“Prerender luôn nhanh hơn trong mọi lần click.”** Sai. Chỉ khi đúng URL, kết quả còn có thể dùng và được kích hoạt phù hợp.

**“Mọi link an toàn vì chỉ là GET.”** Không. Server có thể thiết kế GET gây side effect; cần kiểm tra và sửa.

**“Prefetch không chạy JS nên chắc chắn không gây side effect.”** Sai. GET ở server vẫn có thể đổi trạng thái nếu endpoint sai.

**“Prerender không có ai nhìn nên JavaScript không chạy.”** Sai. Nhiều script có thể chạy trước activation.

**“DOMContentLoaded trong prerender = một pageview thật.”** Sai. Người dùng có thể chưa hề mở trang.

**“Tỷ lệ click của link bằng tỷ lệ activation.”** Không. Browser có thể không bắt đầu, thất bại, hủy hoặc kết quả không được dùng.

**“List rule mặc định conservative.”** Sai. List mặc định immediate.

**“Document rule mặc định immediate.”** Sai. Document mặc định conservative.

**“`eager` và `moderate` là mốc thời gian cố định.”** Sai. Chúng thể hiện mức gợi ý, browser quyết định cụ thể.

**“Có thể dùng Speculation Rules để tải trước đúng một ảnh.”** Sai mục đích. API hướng tới document navigation, không phải prefetch một subresource cụ thể.

**“Prerender cross-site luôn được.”** Không. Giới hạn origin/site nghiêm ngặt.

**“`<script type=speculationrules src=...>` là cách tải tệp JSON.”** Không theo cơ chế này; dùng inline hoặc `Speculation-Rules` HTTP header.

**“Chỉ cần nhìn Network có request là đã tăng tốc điều hướng.”** Sai. Cần kiểm tra reuse/activation và hiệu quả thực.

**“Cache chứa prefetch thì có thể dùng mãi.”** Sai. Có thời hạn, giới hạn và điều kiện sử dụng.

**“Tối ưu trang đích không ảnh hưởng trang nguồn.”** Sai. Speculation có thể cạnh tranh mạng/CPU/bộ nhớ trong khi người dùng đang dùng trang nguồn.

**“Càng nhiều candidate càng nhiều lợi ích mà không có giá.”** Sai. Dự đoán sai gây lãng phí, tăng yêu cầu server và có thể ảnh hưởng môi trường yếu.

**“Một kết quả A/B nhanh hơn ở nhóm đã activation chứng minh tính năng có lợi cho tất cả.”** Không. Cần xem cả các lần thất bại, không click và chi phí toàn phiên.

**“Speculation Rules là yêu cầu bắt buộc để trang vẫn dùng được.”** Sai. Nó là tăng cường hiệu năng; nội dung và điều hướng HTML phải vẫn sử dụng được khi không có.

## 30. Bài tập thực hành

### Bài 1: Phân biệt hai hành động

Hãy giải thích trong 3–5 câu sự khác nhau giữa `prefetch` và `prerender` về dữ liệu tải, thực thi JS, bộ nhớ và lợi ích khi dự đoán đúng. Nêu một tình huống thích hợp với mỗi loại.

### Bài 2: Viết list rule tối thiểu

Viết `<script type="speculationrules">` prefetch duy nhất trang `/khoa/html/bai-2`, `source: "list"`, `eagerness: "immediate"`. Thêm một liên kết HTML thực sự dẫn tới trang đó.

### Bài 3: Dự đoán default eagerness

Hai rule:

```json
{
  "prefetch": [
    { "urls": ["/next"] },
    { "where": { "selector_matches": ".related" } }
  ]
}
```

Hãy nêu eagerness mặc định của từng rule và hệ quả với chi phí tài nguyên.

### Bài 4: Document rule có allowlist

Trang có link:

```html
<a class="safe-doc" href="/docs/a">Tài liệu A</a>
<a href="/account/logout">Đăng xuất</a>
<a class="safe-doc" href="/docs/b">Tài liệu B</a>
```

Viết rule `prefetch` chỉ áp dụng với `a.safe-doc` ở mức `moderate`. Giải thích vì sao link đăng xuất không được chọn.

### Bài 5: Chọn hành động theo xác suất

Có ba đích:

- A: xác suất mở 70%, HTML 100 KiB, render thêm 900 KiB và 150 ms CPU.
- B: xác suất mở 15%, HTML 120 KiB, render thêm 600 KiB.
- C: xác suất mở 5%, HTML 150 KiB, render thêm 700 KiB.

Giả sử người dùng tối đa mở một đích. Nêu ứng viên nên thử trước và tại sao chưa nên prerender cả ba.

### Bài 6: Tính chi phí prefetch

Có 500 cơ hội, browser thực hiện prefetch ở tất cả, tỷ lệ được dùng 40%, mỗi document 200 KiB, bỏ qua cache/hủy giữa chừng. Tính:

1. Số prefetch được dùng.
2. Số prefetch không dùng.
3. Tổng MiB tải sớm.
4. MiB lãng phí.

Dùng `1 MiB = 1024 KiB`.

### Bài 7: Tính chi phí prerender

Dữ kiện bài 6 nhưng mỗi prerender tải 1.200 KiB và dùng 250 ms CPU. Tính byte và CPU không dùng. So sánh với prefetch, nêu một lý do vẫn có thể thử prerender ở tỷ lệ cao hơn.

### Bài 8: Nhận diện side effect

Các URL:

```text
/lesson/overview
/logout
/cart/add?id=1
/article/123
/send-otp
/seat-availability
```

Hãy phân loại URL nào có thể là ứng viên **sau khi kiểm tra an toàn** và URL nào không nên đưa vào rule. Giải thích rủi ro nội dung stale.

### Bài 9: Prerender và analytics

Một trang đích chạy `sendPageView()` ngay khi script được thực thi. Khi được prerender nhưng người dùng không click, sự kiện pageview có thể bị ghi nhận sai. Viết đoạn JavaScript hoãn lời gọi đến khi activation hoặc chạy ngay nếu trang đang hiển thị bình thường.

### Bài 10: HTTP header nhận diện

Server thấy:

```http
Sec-Purpose: prefetch;prerender
```

Hãy giải thích đây là loại request nào; nêu hai việc server nên làm và hai điều không được dựa vào header để suy luận.

### Bài 11: Cross-origin

Website ở `https://learn.example.org` muốn prerender `https://support.example.org/help`. Nêu điểm khác same-origin, yêu cầu opt-in cùng site có thể cần và vì sao không được mặc định cross-site prerender hoạt động.

### Bài 12: CSP và JSON

Sửa JSON:

```html
<script type="speculationrules">
{
  prefetch: [
    { urls: ["/next"], }
  ]
}
</script>
```

Nêu một vấn đề CSP có thể khiến inline rule bị chặn và một phương án cấp phép hẹp hơn `'unsafe-inline'`.

### Bài 13: External rules

Viết ví dụ header `Speculation-Rules` trỏ tới `/rules/prefetch.json`, MIME response phù hợp và nội dung JSON prefetch link `a.prefetch-safe`. Vì sao không chỉ thêm `src` vào thẻ speculationrules?

### Bài 14: Đọc DevTools

Browser không prefetch dù rule đúng JSON. Hãy nêu ít nhất bảy yếu tố cần kiểm tra trong Application, Network, Console và điều kiện người dùng.

### Bài 15: Thiết kế progressive enhancement

Một trang chỉ tạo liên kết bài tiếp theo bằng JS sau khi prerender đã sẵn sàng. Trên trình duyệt không hỗ trợ Speculation Rules, người dùng không có liên kết để chuyển trang. Hãy sửa bằng cấu trúc HTML gốc và mô tả vị trí của rule.

### Bài 16: Đọc mô hình A/B

Nhóm A có median navigation 850 ms và không tải dư. Nhóm B có median 600 ms nhưng 75% speculation không được dùng và tăng 300 MiB mạng trên 1.000 phiên. Nêu những dữ liệu còn thiếu trước khi quyết định phát hành.

### Bài 17: Hai ứng viên và chi phí kỳ vọng

Có 1.000 cơ hội; A được mở 65%, HTML 120 KiB; B được mở 20%, HTML 180 KiB. Giả sử tối đa một liên kết được mở, và luôn prefetch cả A lẫn B. Tính tổng KiB tải trước và số KiB có nguy cơ không được dùng theo mô hình.

### Bài 18: Kiểm thử đầy đủ

Lập checklist có ít nhất tám ca gồm: trình duyệt không hỗ trợ, rule JSON sai, mạng chậm, browser tiết kiệm dữ liệu, prefetch trúng, prerender activation, URL side effect, màn hình nhỏ, bàn phím và công nghệ hỗ trợ.

## 31. Đáp án tham khảo

### Đáp án bài 1

Prefetch lấy trước tài liệu đích và thường không chạy JS hoặc tải mọi tài nguyên con. Prerender có thể chuẩn bị toàn trang trong một ngữ cảnh ẩn, làm tăng chi phí mạng, CPU và bộ nhớ. Prefetch phù hợp với một số trang tài liệu có khả năng được mở; prerender đáng cân nhắc khi có **rất ít ứng viên**, xác suất cao và lợi ích UX từ việc chuẩn bị trang đáng kể. Cả hai đều là gợi ý, không phải bảo đảm.

### Đáp án bài 2

```html
<a href="/khoa/html/bai-2">Học bài 2</a>

<script type="speculationrules">
{
  "prefetch": [
    {
      "source": "list",
      "urls": ["/khoa/html/bai-2"],
      "eagerness": "immediate"
    }
  ]
}
</script>
```

Link hoạt động dù browser bỏ qua rule.

### Đáp án bài 3

- Rule dùng `urls`: `immediate` mặc định.
- Rule dùng `where`: `conservative` mặc định.

Nếu `urls` có rất nhiều URL, mặc định immediate có thể khiến nhiều tài liệu được yêu cầu sớm; vì vậy phải kiểm tra số ứng viên và chi phí.

### Đáp án bài 4

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "source": "document",
      "where": {
        "selector_matches": "a.safe-doc"
      },
      "eagerness": "moderate"
    }
  ]
}
</script>
```

Link đăng xuất không mang class allowlist. Ngoài ra, endpoint logout không nên có hành động thay đổi trạng thái khi GET theo thiết kế HTTP an toàn.

### Đáp án bài 5

A đáng thử trước vì xác suất mở cao nhất. Có thể bắt đầu bằng prefetch A rồi mới cân nhắc prerender A với một nhóm thử nghiệm nhỏ. Prerender cả ba sẽ tốn byte và CPU cho B/C có xác suất thấp; cần tính thêm chi phí mỗi trang, lợi ích khi được dùng và tỷ lệ browser thực hiện.

### Đáp án bài 6

- Được dùng: `500 × 0,40 = 200`.
- Không dùng: `500 − 200 = 300`.
- Tổng: `500 × 200 = 100.000 KiB = 97,65625 MiB`.
- Lãng phí: `300 × 200 = 60.000 KiB = 58,59375 MiB`.

Đây là mô hình bỏ qua cache, giới hạn browser và hủy tải.

### Đáp án bài 7

- Byte không dùng: `300 × 1.200 = 360.000 KiB`, tương đương `351,5625 MiB`.
- CPU không dùng: `300 × 250 ms = 75.000 ms = 75 giây`.
- Prefetch ở bài 6 lãng phí khoảng `58,59 MiB`, thấp hơn nhiều theo các giả định.

Prerender vẫn có thể đáng thử nếu xác suất được dùng **tăng đáng kể** nhờ chỉ chọn URL đặc biệt tin cậy, hoặc lợi ích về thời gian tương tác khi activation đủ lớn.

### Đáp án bài 8

- Có thể xem xét sau khi kiểm tra GET an toàn: `/lesson/overview`, `/article/123`.
- Không nên speculation: `/logout`, `/cart/add?id=1`, `/send-otp` nếu các URL thực hiện hành động.
- `/seat-availability` cần rất thận trọng vì dữ liệu thay đổi nhanh; có thể tránh prefetch hoặc yêu cầu cập nhật lại trước quyết định đặt chỗ.

Chỉ tên URL không chứng minh server xử lý gì: phải kiểm tra endpoint thực tế.

### Đáp án bài 9

```js
function registerRealView() {
  // Hàm gửi pageview phải được ứng dụng cài đặt.
  sendPageView();
}

if ("prerendering" in document && document.prerendering) {
  document.addEventListener(
    "prerenderingchange",
    registerRealView,
    { once: true }
  );
} else {
  registerRealView();
}
```

Cần kiểm thử trên browser hỗ trợ và chống đếm trùng nếu một SDK analytics khác đã tự xử lý prerender.

### Đáp án bài 10

Đây là request liên quan **prerender**, thường mang `Sec-Purpose: prefetch;prerender`.

Server nên ghi log/đo có kiểm soát và bảo đảm GET không có side effect. Server có thể chọn cách phản hồi phù hợp với speculative request nếu nghiệp vụ yêu cầu, nhưng không coi header là quyền truy cập hoặc bằng chứng người dùng đã nhìn trang. Không lấy nó làm xác thực, cũng không cho rằng mọi GET không có header là click thật.

### Đáp án bài 11

`learn.example.org` và `support.example.org` là **khác origin** nhưng có thể cùng site trong điều kiện thích hợp. Prerender mặc định thường chỉ same-origin; prerender cross-origin cùng site có thể cần origin đích opt-in bằng:

```http
Supports-Loading-Mode: credentialed-prerender
```

Browser phải thực sự hỗ trợ đường đó và còn có thể không chạy do các giới hạn khác. Không áp dụng suy luận này cho trang cross-site tùy ý.

### Đáp án bài 12

Sửa:

```html
<script type="speculationrules">
{
  "prefetch": [
    {
      "urls": ["/next"]
    }
  ]
}
</script>
```

Lỗi: tên key thiếu nháy kép và dấu phẩy cuối object. Với CSP, inline speculation rules có thể bị chặn nếu `script-src` không cho phép. Có thể dùng `'inline-speculation-rules'`, nonce hoặc hash phù hợp theo CSP thay vì mở rộng bằng `'unsafe-inline'`.

### Đáp án bài 13

Response HTML:

```http
Speculation-Rules: "/rules/prefetch.json"
```

Response cho tệp JSON:

```http
Content-Type: application/speculationrules+json
```

Nội dung JSON:

```json
{
  "prefetch": [
    {
      "where": {
        "selector_matches": "a.prefetch-safe"
      },
      "eagerness": "moderate"
    }
  ]
}
```

Thẻ `speculationrules` được dùng inline; nguồn tệp JSON ngoài được tham chiếu qua HTTP header, không thay bằng `src` như một script JavaScript thông thường.

### Đáp án bài 14

Kiểm tra:

1. Trình duyệt có hỗ trợ tính năng không?
2. Speculation Rules có bị CSP chặn không?
3. Rule có được parse và hiển thị trong Rules panel không?
4. Có ứng viên khớp `where` hoặc URL `urls` không?
5. `eagerness` đã đạt tín hiệu cần thiết chưa?
6. Browser có tiết kiệm dữ liệu/pin hoặc thiếu bộ nhớ không?
7. Origin/site/cookie có giới hạn không?
8. URL có redirect hoặc response không đủ điều kiện không?
9. DevTools có mở đủ sớm rồi reload không?
10. Có trạng thái hủy/failure reason trong Speculations không?
11. Thử Network xem `Sec-Purpose` và response status?
12. CSS/DOM có làm link không tồn tại hoặc class không đúng không?

Không kết luận chỉ từ việc Network chưa thấy request.

### Đáp án bài 15

Nên có trong HTML ban đầu:

```html
<main>
  <h1>Bài học HTML</h1>
  <p>Đọc bài và tiếp tục học khi sẵn sàng.</p>
  <a href="/bai-hoc/html/bai-2">Bài 2</a>
</main>

<script type="speculationrules">
{
  "prefetch": [
    {
      "urls": ["/bai-hoc/html/bai-2"]
    }
  ]
}
</script>
```

Link thật được người dùng dùng bất kể Speculation Rules hoặc JavaScript có hoạt động hay không. Rule chỉ có thể giúp tăng tốc, không quyết định link có tồn tại.

### Đáp án bài 16

Cần thêm:

- Lợi ích ở percentile thấp/cao, không chỉ median.
- Thiết bị/mạng theo nhóm, đặc biệt thiết bị yếu.
- Extra byte/CPU/bộ nhớ ở **trang nguồn**.
- Reuse/activation rate thật.
- Tỷ lệ canceled/failed.
- Tác động tới LCP/INP và hoàn tất nhiệm vụ.
- Chi phí request server/CDN.
- Dữ liệu có bị stale hoặc có side effect không.
- Mẫu thử có chọn ngẫu nhiên và đủ tin cậy không.
- Người dùng không click có bị giảm trải nghiệm không.

Chưa đủ dữ liệu để kết luận B tốt hơn cho toàn bộ người dùng.

### Đáp án bài 17

Tổng prefetch mỗi cơ hội:

\[
120+180=300\ \text{KiB}
\]

Với 1.000 cơ hội:

\[
300\times1000=300\,000\ \text{KiB}
\]

Dữ liệu được dùng kỳ vọng mỗi cơ hội:

\[
0.65(120)+0.20(180)=78+36=114\ \text{KiB}
\]

Dữ liệu không dùng kỳ vọng:

\[
300-114=186\ \text{KiB/cơ hội}
\]

\[
186\times1000=186\,000\ \text{KiB}
\]

Kết quả phụ thuộc giả định không có cache và chỉ mở tối đa một đích.

### Đáp án bài 18

Checklist tham khảo:

1. Không hỗ trợ API: link HTML vẫn điều hướng.
2. JSON sai: Console có lỗi, trang không mất nội dung.
3. Mạng chậm: trang nguồn vẫn có thể đọc và thao tác.
4. Data Saver: browser có thể bỏ qua speculation; không phát sinh nút chết.
5. Prefetch trúng: đo response có được dùng và điều hướng nhanh hơn.
6. Prerender trúng: quan sát activation và hành vi JS sau activation.
7. Side effect: không có GET nào làm đổi trạng thái bất ngờ.
8. Mobile: layout và focus vẫn đúng.
9. Bàn phím: người dùng Tab/Enter vào link bình thường.
10. Trình đọc màn hình: heading, link và trạng thái có ngữ nghĩa.
11. CSS lỗi: nội dung chính vẫn hiện.
12. Module 404: chức năng cơ bản không bị khóa.

## 32. Checklist trước khi xuất bản

1. **Mục đích:** tải trước **tài liệu điều hướng**, không nhầm với preload một tài nguyên con?
2. **Loại hành động:** có hiểu chính xác prefetched document vs prerender full page?
3. **URL:** ứng viên là URL thật, GET an toàn và được phục vụ đúng?
4. **Side effect:** không có logout, add-to-cart, OTP, booking, payment, xóa dữ liệu hoặc tiêu hao hạn mức qua GET?
5. **Ngữ nghĩa HTML:** link dùng `<a href>`, form gửi đổi trạng thái dùng cấu trúc thích hợp?
6. **Script:** rule dùng `type="speculationrules"`, không thực thi JS trực tiếp?
7. **JSON:** object/mảng/key hợp lệ, không có comment hay trailing comma?
8. **Nguồn:** dùng `urls` cho danh sách cụ thể, `where` cho link phù hợp?
9. **Defaults:** biết list default immediate và document default conservative?
10. **Eagerness:** mức chọn có dựa vào xác suất và chi phí không?
11. **Candidate count:** có giới hạn số URL/nhóm được chọn?
12. **Allowlist:** link chưa được duyệt an toàn không tự lọt vào rule rộng?
13. **Origin:** có xét same-origin/same-site/cross-site và cookie restrictions?
14. **Prerender opt-in:** nếu cross-origin same-site, phía đích có yêu cầu header phù hợp?
15. **Quyền riêng tư:** có tránh tải trước dữ liệu cá nhân hóa không cần thiết?
16. **CSP:** inline rule có được cho phép bằng nguồn hẹp thay vì mở quyền bừa bãi?
17. **Header:** nếu dùng tệp ngoài, `Speculation-Rules` trỏ đúng URL, MIME `application/speculationrules+json`?
18. **Cache:** có đánh giá phản hồi cũ, nội dung thay đổi nhanh và cơ chế làm mới?
19. **JS trước activation:** có hoãn analytics, side effect và API cần tương tác người dùng?
20. **Điều kiện browser:** có tôn trọng Data Saver, Battery Saver và giới hạn tài nguyên?
21. **Chi phí mạng:** có đo extra bytes và byte không được dùng?
22. **CPU:** có đo công việc nền trên thiết bị thật?
23. **RAM:** có quan sát memory pressure và tình huống nhiều tab?
24. **Server:** có đo request rate, băng thông/CDN và backend load?
25. **Nguồn:** có đo trang nguồn không bị chậm hoặc khó tương tác hơn?
26. **Đích:** có đo thời gian điều hướng, LCP và khả năng dùng sau activation?
27. **Tỷ lệ:** có phân biệt candidate, attempt, ready, reuse, activation và canceled?
28. **A/B:** có nhóm đối chứng, mẫu số rõ và phân nhóm thiết bị/mạng?
29. **DevTools:** có kiểm tra Rules, Speculations, Network và failure reason?
30. **No API:** khi không hỗ trợ, link và form vẫn hoạt động như thường?
31. **No JS:** thông tin cốt lõi không phụ thuộc vào một module phải tải thành công?
32. **No CSS:** thứ tự nội dung, heading, tên link và label vẫn hiểu được?
33. **Trợ năng:** Tab, focus, screen reader, zoom và cảm ứng vẫn dùng được?
34. **Tài liệu hóa:** có nêu giả định xác suất, kích thước tài nguyên, thời gian reuse và giới hạn mô hình?
35. **Vận hành:** có kế hoạch thu hẹp/tắt rule nếu phát sinh side effect, lỗi hoặc chi phí tăng?

## 33. Tài liệu tham khảo

- **WHATWG HTML Living Standard — Speculative loading:** https://html.spec.whatwg.org/multipage/speculative-loading.html
- **MDN — Speculation Rules API:** https://developer.mozilla.org/en-US/docs/Web/API/Speculation_Rules_API
- **MDN — `<script type="speculationrules">`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/script/type/speculationrules
- **Chrome for Developers — Prerender pages in Chrome for instant navigations:** https://developer.chrome.com/docs/web-platform/prerender-pages
- **Chrome for Developers — Debug speculation rules with DevTools:** https://developer.chrome.com/docs/devtools/application/debugging-speculation-rules
- **Chrome for Developers — Speculation Rules codelab:** https://developer.chrome.com/codelabs/speculation-rules
- **MDN — PerformanceNavigationTiming.activationStart:** https://developer.mozilla.org/en-US/docs/Web/API/PerformanceNavigationTiming/activationStart
- **MDN — Document.prerendering:** https://developer.mozilla.org/en-US/docs/Web/API/Document/prerendering
- **MDN — `<link rel="prefetch">`:** https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/prefetch

Các tài liệu trên gồm đặc tả HTML và hướng dẫn triển khai/kiểm thử. **Speculation Rules có mức hỗ trợ khác nhau giữa trình duyệt và chưa phải tính năng Baseline phổ quát**, nên tránh tuyên bố nó hoạt động ở mọi nơi. Một số giới hạn, heuristic, tên panel DevTools hoặc API đo có thể thay đổi; hãy đối chiếu tiêu chuẩn hiện hành và thử trên môi trường người dùng thực.

**Ghi nhớ:** `prefetch` giúp lấy trước **tài liệu**, còn `prerender` có thể chuẩn bị **gần như toàn bộ trang** và chạy JavaScript trước khi người dùng nhìn thấy trang. Chọn giải pháp bằng xác suất điều hướng, mức tiết kiệm thời gian và tổng chi phí của dự đoán sai, không chỉ bằng cảm giác trang “nhanh hơn”. Dùng `urls` hoặc `where` có kiểm soát, chọn `eagerness` phù hợp, loại trừ URL có side effect, theo dõi reuse/activation và đo mạng–CPU–bộ nhớ ở cả trang nguồn lẫn trang đích. Sau cùng, Speculation Rules chỉ là **lớp tăng cường hiệu năng**: các liên kết, nội dung và biểu mẫu HTML phải vẫn có ý nghĩa và sử dụng được ngay cả khi trình duyệt bỏ qua rule, JavaScript lỗi hoặc mạng tải chậm.
