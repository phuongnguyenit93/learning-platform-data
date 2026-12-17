# Gắn microdata vào nội dung bằng `itemscope`, `itemtype` và `itemprop`

Một trang HTML có thể hiển thị rõ ràng cho con người nhưng vẫn khiến chương trình khó xác định **đoạn nào là tên sản phẩm, ngày xuất bản, tác giả hoặc giá tiền**. Chẳng hạn, dòng “120.000 ₫” chỉ là văn bản hiển thị; nếu không biết ngữ cảnh, máy không thể chắc chắn đó là giá bán của sản phẩm nào. **Microdata** cho phép gắn thông tin có cấu trúc ngay trên các phần tử HTML vốn đang chứa nội dung.

Ba thuộc tính quan trọng nhất là:

- `itemscope`: tạo một **item** (một thực thể hoặc đối tượng thông tin).
- `itemtype`: cho biết **kiểu của item**, thường sử dụng URL kiểu dữ liệu từ [Schema.org](https://schema.org/).
- `itemprop`: xác định **thuộc tính của item** trên phần tử chứa giá trị tương ứng.

Ví dụ đơn giản:

```html
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Tìm hiểu microdata trong HTML</h1>
  <p itemprop="description">
    Hướng dẫn đánh dấu nội dung có cấu trúc bằng thuộc tính HTML.
  </p>
</article>
```

Người dùng vẫn thấy tiêu đề và đoạn mô tả bình thường. Công cụ hiểu microdata có thể nhận ra một item kiểu `Article` với hai thuộc tính `headline` và `description`.

Trong mô-đun **WEB_HTML**, thuộc chương **Metadata**, kỹ thuật này bổ sung thông tin cho tài liệu HTML có ngữ nghĩa và dễ tiếp cận. Nội dung trang vẫn được trình duyệt phân tích thành DOM theo cấu trúc HTML thông thường và vẫn đọc được khi CSS, JavaScript hoặc tài nguyên ngoài tải chậm hay gặp lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ giữa **item**, **type**, **property** và **value**.
2. Đặt đúng `itemscope`, `itemtype` và `itemprop` lên phần tử HTML đã có.
3. Xác định giá trị microdata được lấy từ **văn bản**, `href`, `src`, `datetime`, `content` hay `value` tùy loại phần tử.
4. Tạo item lồng nhau để biểu diễn tác giả, tổ chức hoặc đề nghị bán hàng.
5. Phát hiện lỗi phạm vi của `itemprop`, kiểu dữ liệu không hợp lệ và dữ liệu không khớp nội dung hiển thị.
6. Kiểm tra cấu trúc microdata bằng công cụ phù hợp và hiểu giới hạn của dữ liệu có cấu trúc đối với SEO.

## 2. Microdata là gì và giải quyết vấn đề nào?

HTML gốc giúp mô tả **cấu trúc và ý nghĩa của phần tử**. Ví dụ `<h1>` là tiêu đề cấp cao nhất trong ngữ cảnh trang, `<time>` biểu diễn một thời điểm hoặc khoảng thời gian, `<a>` là liên kết, `<article>` là nội dung độc lập.

Microdata bổ sung một lớp thông tin khác: một nhóm dữ liệu có thể được hiểu như **các cặp tên – giá trị** gắn với cùng một thực thể.

Giả sử trang có đoạn:

```html
<article>
  <h2>Khóa học HTML nền tảng</h2>
  <p>Biên soạn bởi Nguyễn An</p>
  <p>Cập nhật ngày 15/12/2026</p>
</article>
```

Với người đọc, đây là tiêu đề, tác giả và thời điểm cập nhật. Nhưng máy chỉ nhìn thấy văn bản nằm trong các thẻ HTML. Muốn mô tả rõ ràng bằng microdata, ta có thể viết:

```html
<article itemscope itemtype="https://schema.org/Article">
  <h2 itemprop="headline">Khóa học HTML nền tảng</h2>
  <p>Biên soạn bởi <span itemprop="author">Nguyễn An</span></p>
  <p>
    Cập nhật ngày
    <time itemprop="dateModified" datetime="2026-12-15">15/12/2026</time>
  </p>
</article>
```

Ta có thể hình dung dữ liệu được mô tả như sau:

```text
Item: Article
├── headline:     "Khóa học HTML nền tảng"
├── author:       "Nguyễn An"
└── dateModified: "2026-12-15"
```

Đây là **sơ đồ giải thích**, không phải định dạng JSON thực tế được chèn vào tài liệu. HTML trong ví dụ vẫn mang đủ ngữ nghĩa cho người sử dụng bình thường; microdata chỉ giúp công cụ xử lý nội dung có thêm nhãn dữ liệu.

**Điểm cốt lõi:** microdata không tự hiển thị giao diện mới, không tự dịch nội dung và không thay thế cấu trúc HTML. Cùng một trang có thể dễ đọc đối với người dùng, đồng thời có cấu trúc bổ sung cho phần mềm trích xuất.

## 3. Ba thuộc tính trung tâm

### 3.1. `itemscope` tạo một item

`itemscope` là thuộc tính **boolean**. Khi nó hiện diện trên một phần tử, phần tử đó tạo ra một item mới.

```html
<div itemscope>
  ...
</div>
```

Hai cách viết sau đều biểu thị sự hiện diện của thuộc tính:

```html
<div itemscope>...</div>
<div itemscope="">...</div>
```

Không viết `itemscope="false"` với ý định tắt nó. Đối với thuộc tính boolean, **có mặt là có hiệu lực**; muốn bỏ item này, hãy xóa `itemscope`.

Thông thường, khi mô tả thực thể bằng một bộ từ vựng như Schema.org, ta dùng `itemscope` cùng `itemtype` để phần mềm biết item đang đại diện cho loại thông tin nào.

### 3.2. `itemtype` xác định kiểu thực thể

`itemtype` mô tả kiểu item bằng URL tuyệt đối của bộ từ vựng:

```html
<article itemscope itemtype="https://schema.org/Article">
  ...
</article>
```

`https://schema.org/Article` là tên định danh kiểu `Article` trong từ vựng Schema.org. Đây **không phải đường dẫn yêu cầu trình duyệt tự tải thêm CSS hay JavaScript** và cũng không phải thẻ HTML mới. Nó giúp phần mềm hiểu ngữ cảnh của các thuộc tính đặt bên trong.

Ví dụ các kiểu thường gặp:

| Kiểu Schema.org | Dùng mô tả |
| --- | --- |
| `https://schema.org/Article` | Bài viết, bài đăng hoặc nội dung biên tập. |
| `https://schema.org/Person` | Một người. |
| `https://schema.org/Organization` | Tổ chức. |
| `https://schema.org/Product` | Sản phẩm. |
| `https://schema.org/Offer` | Đề nghị bán, cho thuê hoặc cung cấp thứ gì đó. |
| `https://schema.org/Event` | Sự kiện. |
| `https://schema.org/Course` | Khóa học. |

`itemtype` phải gắn với phần tử có `itemscope`, và giá trị của nó phải theo quy tắc URL tuyệt đối. Một item có thể có nhiều type theo quy tắc của chuẩn và bộ từ vựng, nhưng khi mới học, nên dùng **một kiểu phù hợp nhất**. Không tự đổi thành chuỗi tùy ý như `itemtype="Article"`.

### 3.3. `itemprop` đánh dấu một thuộc tính của item

`itemprop` gắn tên thuộc tính vào một phần tử có giá trị liên quan:

```html
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">HTML và dữ liệu có cấu trúc</h1>
  <p itemprop="description">Bài học về cách đánh dấu dữ liệu trên trang.</p>
</article>
```

Ở đây:

- `itemscope` tạo item.
- `itemtype` cho biết đây là item kiểu `Article`.
- `itemprop="headline"` đánh dấu giá trị tiêu đề bài viết.
- `itemprop="description"` đánh dấu giá trị mô tả.

Tên `headline` và `description` xuất phát từ bộ từ vựng Schema.org. Tên thuộc tính **phải phù hợp với kiểu item và mục đích dữ liệu**, không phải do tác giả tự đặt tùy hứng nếu muốn công cụ ngoài hiểu được.

Nhiều `itemprop` có thể nằm sâu trong các phần tử con; chúng không bắt buộc phải là con trực tiếp của phần tử có `itemscope`.

```html
<article itemscope itemtype="https://schema.org/Article">
  <header>
    <div class="tieu-de">
      <h1 itemprop="headline">Phân tích cú pháp HTML</h1>
    </div>
  </header>
</article>
```

`h1` vẫn là thuộc tính `headline` của item `Article` vì nó nằm trong phạm vi của item đó.

## 4. Ví dụ đầy đủ: đánh dấu một bài viết

Ví dụ này kết hợp cấu trúc trang, siêu dữ liệu trong `head` và microdata trong `body`.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Microdata trong HTML – Cẩm nang web</title>
  <meta name="description"
        content="Hướng dẫn dùng microdata để mô tả bài viết trong HTML.">
</head>
<body>
  <main>
    <article itemscope itemtype="https://schema.org/Article">
      <header>
        <h1 itemprop="headline">Microdata trong HTML</h1>
        <p>
          Tác giả:
          <span itemprop="author">Nguyễn An</span>
        </p>
        <p>
          Xuất bản:
          <time itemprop="datePublished" datetime="2026-12-15">
            15/12/2026
          </time>
        </p>
      </header>

      <p itemprop="description">
        Bài viết giải thích cách gắn dữ liệu có cấu trúc vào HTML.
      </p>

      <p>Microdata sử dụng các thuộc tính toàn cục của HTML.</p>
    </article>
  </main>
</body>
</html>
```

Điểm cần quan sát:

1. `<html lang="vi">` thông báo ngôn ngữ chính là tiếng Việt; `<meta charset="utf-8">` cho biết cách giải mã ký tự.
2. `<title>` và `<meta name="description">` là metadata ở `head` của **toàn tài liệu**, không giống các thuộc tính microdata bên trong item.
3. `<article>` phù hợp với nội dung bài viết độc lập; `itemscope` và `itemtype` thêm cấu trúc cho phần mềm.
4. `<h1>` vẫn là tiêu đề mang ngữ nghĩa HTML, đồng thời là giá trị `headline`.
5. `<time datetime="2026-12-15">` hiển thị ngày theo cách dễ đọc và cung cấp giá trị ngày rõ nghĩa cho máy.
6. Nếu CSS không tải, nội dung vẫn là một bài HTML có tiêu đề, tác giả, thời gian và đoạn văn. Nếu JavaScript không chạy, microdata trong markup vẫn có sẵn.

**Lưu ý:** đây là ví dụ để học cú pháp, chưa phải danh sách đầy đủ mọi trường mà một nền tảng tìm kiếm có thể yêu cầu cho tính năng hiển thị đặc biệt.

## 5. Trình đọc microdata lấy giá trị từ đâu?

Giá trị của một `itemprop` **không luôn là văn bản nằm giữa thẻ mở và thẻ đóng**. HTML Standard quy định giá trị dựa trên loại phần tử.

| Phần tử có `itemprop` | Nguồn giá trị microdata | Ví dụ |
| --- | --- | --- |
| `span`, `p`, `h1` và nhiều phần tử thông thường | Nội dung văn bản hậu duệ | `<h1 itemprop="name">Sổ tay HTML</h1>` |
| `a`, `link` | Thuộc tính `href` (URL được phân giải) | `<a itemprop="url" href="/khoa-hoc">...</a>` |
| `img`, `video`, `audio` và một số phần tử đa phương tiện | Thuộc tính `src` (URL được phân giải) | `<img itemprop="image" src="/anh.jpg" alt="...">` |
| `time` | Giá trị ngày/giờ từ `datetime` khi hợp lệ, nếu có | `<time itemprop="startDate" datetime="2026-12-20">20/12</time>` |
| `meta` | Thuộc tính `content` | `<meta itemprop="priceCurrency" content="VND">` |
| `data`, `meter` | Thuộc tính `value` | `<data itemprop="price" value="120000">120.000 ₫</data>` |
| Phần tử có **cả** `itemprop` và `itemscope` | Một **item lồng nhau**, không đơn thuần là chuỗi văn bản | `<span itemprop="author" itemscope itemtype="https://schema.org/Person">...` |

### 5.1. Văn bản hiển thị

```html
<section itemscope itemtype="https://schema.org/Course">
  <h2 itemprop="name">HTML nền tảng</h2>
  <p itemprop="description">Học cấu trúc tài liệu HTML đúng ngữ nghĩa.</p>
</section>
```

Giá trị `name` được lấy từ văn bản trong `h2`, còn `description` từ `p`. Không cần tạo nội dung trùng lặp chỉ để phục vụ microdata.

### 5.2. URL từ liên kết và hình ảnh

```html
<article itemscope itemtype="https://schema.org/Article">
  <h2 itemprop="headline">Bài viết về HTML</h2>
  <a itemprop="url" href="/bai-viet/html">
    Đọc bài viết
  </a>
  <img itemprop="image"
       src="/images/html-article.jpg"
       alt="Minh họa cấu trúc tài liệu HTML"
       width="480" height="270">
</article>
```

Với `<a itemprop="url">`, giá trị là URL từ `href`, **không phải** văn bản “Đọc bài viết”. Với `<img itemprop="image">`, giá trị là URL từ `src`, **không phải** văn bản `alt`. Các đường dẫn tương đối được phân giải theo URL cơ sở của tài liệu khi lấy giá trị.

Thuộc tính `alt` vẫn rất cần thiết cho khả năng tiếp cận và tình huống hình ảnh không tải được; microdata không thay thế nó. Trong website thật, đường dẫn hình ảnh cần trỏ tới tài nguyên thực tế.

### 5.3. Ngày giờ rõ nghĩa với `time`

```html
<div itemscope itemtype="https://schema.org/Event">
  <h2 itemprop="name">Buổi thực hành HTML</h2>
  <p>
    Bắt đầu:
    <time itemprop="startDate" datetime="2026-12-20T09:00:00+07:00">
      9 giờ sáng, ngày 20/12/2026
    </time>
  </p>
</div>
```

Văn bản dễ đọc vẫn giữ nguyên cho người dùng. Giá trị máy đọc được có ngày, giờ và độ lệch múi giờ rõ ràng: `2026-12-20T09:00:00+07:00`. Khi đánh dấu thời điểm diễn ra sự kiện thực, hãy sử dụng múi giờ đúng của sự kiện; không suy ra múi giờ từ vị trí của người đang đọc.

### 5.4. Số và đơn vị với `data`

```html
<div itemscope itemtype="https://schema.org/Offer">
  <p>
    Giá:
    <data itemprop="price" value="120000">120.000 ₫</data>
  </p>
  <meta itemprop="priceCurrency" content="VND">
</div>
```

Đối với người dùng, giá được trình bày theo cách quen thuộc. Microdata biểu diễn `price` bằng chuỗi `120000` và `priceCurrency` bằng `VND`. Máy không cần tự đoán dấu phân cách hàng nghìn hoặc đơn vị tiền tệ chỉ từ văn bản.

Ở đây, `<meta itemprop="priceCurrency">` nằm **trong `body` và trong item**, dùng để cung cấp một giá trị cấu trúc khó biểu đạt bằng văn bản tự nhiên tại vị trí đó. Không nên lạm dụng `meta` để nhồi dữ liệu khác biệt hoặc che giấu thông tin so với những gì người dùng thấy.

## 6. Lồng item: mô tả quan hệ giữa các thực thể

Một bài viết thường có tác giả. Nếu chỉ dùng `<span itemprop="author">Nguyễn An</span>`, giá trị `author` là chuỗi “Nguyễn An”. Khi cần mô tả chính tác giả là một đối tượng có các thuộc tính riêng, hãy tạo **item lồng nhau**.

```html
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Cấu trúc HTML rõ nghĩa</h1>

  <p>
    Tác giả:
    <span itemprop="author"
          itemscope
          itemtype="https://schema.org/Person">
      <span itemprop="name">Nguyễn An</span>
    </span>
  </p>
</article>
```

Sơ đồ:

```text
Item Article
├── headline: "Cấu trúc HTML rõ nghĩa"
└── author: Item Person
    └── name: "Nguyễn An"
```

Phân tích lần lượt:

- `<article itemscope itemtype=".../Article">` tạo **item cha**.
- `<span itemprop="author" itemscope itemtype=".../Person">` vừa tạo **item con** kiểu `Person`, vừa xác định **quan hệ `author` của item cha**.
- `<span itemprop="name">` thuộc về item `Person` vì nó nằm trong phạm vi item con.
- `name` của người viết không tự trở thành `name` của bài viết; nó là thuộc tính của item tác giả.

### Vì sao phải có `itemprop` trên phần tử tạo item con?

Hai đoạn sau mang ý nghĩa khác nhau:

**Có quan hệ với item cha:**

```html
<article itemscope itemtype="https://schema.org/Article">
  <h2 itemprop="headline">Tài liệu HTML</h2>
  <div itemprop="author"
       itemscope itemtype="https://schema.org/Person">
    <span itemprop="name">Nguyễn An</span>
  </div>
</article>
```

**Thiếu quan hệ `author`:**

```html
<article itemscope itemtype="https://schema.org/Article">
  <h2 itemprop="headline">Tài liệu HTML</h2>
  <div itemscope itemtype="https://schema.org/Person">
    <span itemprop="name">Nguyễn An</span>
  </div>
</article>
```

Trong đoạn thứ hai, phần tử `div` tạo một item `Person` nhưng **không có `itemprop="author"`** để nối nó làm giá trị `author` của `Article`. Công cụ trích xuất không được tự suy ra rằng người đó là tác giả chỉ vì phần tử nằm bên trong bài viết.

### Item lồng nhau không có nghĩa là phải dùng thêm thẻ `div`

Nếu đã có phần tử HTML phù hợp, gắn microdata trực tiếp lên nó. Ví dụ `<address>` thường dùng cung cấp thông tin liên hệ của tác giả hoặc chủ sở hữu bài viết trong phạm vi phù hợp; `<article>` diễn đạt nội dung độc lập; `<time>` diễn đạt thời điểm. Dùng các phần tử này đúng ngữ nghĩa vẫn quan trọng hơn việc thêm nhiều `div` và `span` chỉ để mang thuộc tính microdata.

## 7. Ví dụ Product và Offer: sản phẩm có giá bán

Một trang giới thiệu sản phẩm có thể đồng thời mô tả:

- `Product`: tên, mô tả, hình ảnh sản phẩm.
- `Offer`: đề nghị bán sản phẩm với giá, đơn vị tiền và trạng thái còn hàng.

```html
<article itemscope itemtype="https://schema.org/Product">
  <h2 itemprop="name">Sổ tay học HTML</h2>

  <img itemprop="image"
       src="/images/so-tay-html.jpg"
       alt="Bìa sổ tay học HTML"
       width="320" height="420">

  <p itemprop="description">
    Sổ tay tóm tắt cấu trúc trang và các phần tử HTML cơ bản.
  </p>

  <section itemprop="offers"
           itemscope
           itemtype="https://schema.org/Offer">
    <h3>Thông tin bán hàng</h3>
    <p>
      Giá:
      <data itemprop="price" value="120000">120.000 ₫</data>
    </p>
    <meta itemprop="priceCurrency" content="VND">
    <link itemprop="availability" href="https://schema.org/InStock">
    <p>Trạng thái: Còn hàng</p>
  </section>
</article>
```

Sơ đồ dữ liệu:

```text
Item Product
├── name: "Sổ tay học HTML"
├── image: URL của /images/so-tay-html.jpg
├── description: "Sổ tay tóm tắt..."
└── offers: Item Offer
    ├── price: "120000"
    ├── priceCurrency: "VND"
    └── availability: "https://schema.org/InStock"
```

Hai chi tiết cần chú ý:

1. `<section itemprop="offers" itemscope itemtype="https://schema.org/Offer">` xác định một item `Offer` là **giá trị của thuộc tính `offers`** thuộc item `Product`.
2. `<link itemprop="availability" href="https://schema.org/InStock">` cung cấp một URL dùng như giá trị dữ liệu, không tạo liên kết bấm trong giao diện như `<a>`.

Giá và tình trạng còn hàng trong microdata cần **đồng bộ với nội dung hiển thị** và dữ liệu kinh doanh thực tế. Không nên khai báo `InStock` nếu trang đang thông báo hết hàng, cũng không gắn giá cũ khi người dùng thấy giá mới.

**Lưu ý triển khai:** Để có khả năng hiển thị nâng cao trên một công cụ tìm kiếm cụ thể, có thể còn phải cung cấp những thuộc tính bắt buộc khác theo loại kết quả và chính sách của công cụ đó. Ví dụ trên tập trung vào **cú pháp microdata và quan hệ item**, không bảo đảm điều kiện hiển thị kết quả đặc biệt.

## 8. Phạm vi thuộc tính, nhiều giá trị và item riêng biệt

### 8.1. Item cha chứa nhiều phần tử lồng nhau

```html
<section itemscope itemtype="https://schema.org/Course">
  <header>
    <div>
      <h2 itemprop="name">HTML cơ bản</h2>
    </div>
  </header>
  <p itemprop="description">Tạo trang có cấu trúc và khả năng tiếp cận.</p>
</section>
```

Cả `name` và `description` đều thuộc item `Course` dù không là con trực tiếp của `section`.

### 8.2. Hai item khác nhau trên cùng trang

```html
<main>
  <article itemscope itemtype="https://schema.org/Article">
    <h2 itemprop="headline">Cấu trúc tài liệu</h2>
  </article>

  <article itemscope itemtype="https://schema.org/Article">
    <h2 itemprop="headline">Các loại thuộc tính</h2>
  </article>
</main>
```

Mỗi phần tử `article` có `itemscope` riêng, do đó tạo **hai item độc lập**. Thuộc tính `headline` của bài thứ nhất không được trộn với `headline` của bài thứ hai.

### 8.3. Một thuộc tính có thể có nhiều giá trị

```html
<article itemscope itemtype="https://schema.org/Article">
  <h2 itemprop="headline">HTML có cấu trúc</h2>
  <span itemprop="keywords">HTML</span>
  <span itemprop="keywords">microdata</span>
</article>
```

Ở mức mô hình microdata, một item có thể có nhiều giá trị cho cùng tên property. Tuy nhiên, **khả năng chấp nhận nhiều giá trị phụ thuộc định nghĩa của từng property trong bộ từ vựng và quy tắc của công cụ sử dụng dữ liệu**. Trước khi áp dụng, kiểm tra trang mô tả property trong Schema.org để chọn cách biểu diễn phù hợp.

### 8.4. Không gắn `itemprop` ngẫu nhiên bên ngoài item

```html
<!-- Không có item cha phù hợp để liên kết property này -->
<p itemprop="headline">Đây là tiêu đề</p>
```

Để xây dựng dữ liệu có cấu trúc hữu ích, phải đặt `itemprop` trong phạm vi một item thích hợp (hoặc dùng cơ chế tham chiếu hợp lệ). `itemprop` không phải nhãn CSS và không tự xác lập một thực thể mới.

## 9. Phân biệt microdata với các loại metadata khác

| Cơ chế | Mục đích chính | Ví dụ |
| --- | --- | --- |
| `<title>` | Đặt tiêu đề tài liệu trong `head`. | `<title>Học HTML</title>` |
| `<meta name="description">` | Cung cấp mô tả cho tài liệu, thường được phần mềm tìm kiếm xem xét. | `<meta name="description" content="...">` |
| `<meta charset="utf-8">` | Chỉ định cách giải mã ký tự. | `<meta charset="utf-8">` |
| `<html lang="vi">` | Cho biết ngôn ngữ tự nhiên chính của nội dung. | `lang="vi"` |
| `itemscope` + `itemtype` + `itemprop` | Gắn các thực thể và thuộc tính có cấu trúc vào nội dung. | `<article itemscope itemtype="...">` |
| JSON-LD | Mô tả dữ liệu có cấu trúc bằng đối tượng JSON trong thẻ `script` phù hợp. | `<script type="application/ld+json">...` |
| ARIA | Mô tả vai trò, trạng thái và quan hệ cho khả năng tiếp cận khi cần. | `aria-expanded="false"` |

Microdata và metadata truyền thống thường **bổ sung cho nhau**. Một trang có thể dùng `<title>` và `<meta>` cho toàn tài liệu, đồng thời dùng microdata để đánh dấu từng bài viết, sản phẩm hoặc sự kiện trong `body`.

Không nên suy luận rằng microdata tự tạo ra vai trò trợ năng cho phần tử. Ví dụ `<div itemscope itemtype="https://schema.org/Article">` vẫn là `div` đối với ngữ nghĩa HTML và công nghệ hỗ trợ; dùng `<article>` khi nội dung phù hợp để có cấu trúc tài liệu rõ nghĩa.

### Microdata và JSON-LD có khác nhau không?

Cả hai có thể biểu đạt dữ liệu có cấu trúc, nhưng phương thức viết khác nhau:

- **Microdata:** đặt trực tiếp thuộc tính trên phần tử HTML chứa nội dung; ưu điểm là dễ nhận biết sự liên hệ với văn bản hiển thị, nhưng phải giữ các thuộc tính đúng vị trí khi thay đổi markup.
- **JSON-LD:** mô tả cấu trúc dữ liệu trong một khối JSON riêng; thuận tiện cho mô hình phức tạp và thường dễ quản lý khi hệ thống tạo dữ liệu động.

Google hỗ trợ các định dạng JSON-LD, Microdata và RDFa cho dữ liệu có cấu trúc, đồng thời **khuyến nghị JSON-LD** trong nhiều trường hợp vì dễ triển khai và bảo trì. Điều đó không khiến microdata trở thành cú pháp HTML sai. Bài này tập trung vào microdata để giúp bạn hiểu cách **ngữ nghĩa dữ liệu được gắn trực tiếp vào DOM**.

## 10. Những lỗi thường gặp và cách sửa

### Lỗi 1: Dùng tên kiểu thay vì URL

```html
<!-- Sai: itemtype không phải URL tuyệt đối -->
<div itemscope itemtype="Product">
  <span itemprop="name">Sổ tay HTML</span>
</div>

<!-- Đúng -->
<div itemscope itemtype="https://schema.org/Product">
  <span itemprop="name">Sổ tay HTML</span>
</div>
```

### Lỗi 2: Đặt `itemtype` nhưng quên `itemscope`

```html
<!-- Sai: chưa tạo item -->
<article itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Bài viết</h1>
</article>

<!-- Đúng -->
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Bài viết</h1>
</article>
```

### Lỗi 3: Quên `itemprop` khi lồng item

```html
<!-- Thiếu quan hệ author với item cha -->
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Học HTML</h1>
  <div itemscope itemtype="https://schema.org/Person">
    <span itemprop="name">Nguyễn An</span>
  </div>
</article>

<!-- Đúng: tác giả là item Person có quan hệ author với bài viết -->
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Học HTML</h1>
  <div itemprop="author" itemscope itemtype="https://schema.org/Person">
    <span itemprop="name">Nguyễn An</span>
  </div>
</article>
```

### Lỗi 4: Hiểu sai giá trị trích xuất của phần tử

```html
<div itemscope itemtype="https://schema.org/Article">
  <!-- Giá trị url được trích từ href, không phải từ "Xem bài" -->
  <a itemprop="url" href="/bai-viet/123">Xem bài</a>
</div>
```

Nếu muốn đánh dấu tiêu đề, hãy đặt `itemprop="headline"` trên phần tử chứa tiêu đề thật. Không dùng `itemprop="url"` rồi trông đợi phần mềm lấy văn bản của liên kết làm tên bài.

### Lỗi 5: Giá trị cho máy và thông tin hiển thị không thống nhất

```html
<div itemscope itemtype="https://schema.org/Offer">
  <!-- Sai về nội dung: giá hiển thị khác giá microdata -->
  <data itemprop="price" value="100000">120.000 ₫</data>
  <meta itemprop="priceCurrency" content="VND">
</div>
```

**Sửa:** cập nhật cả giá trị dữ liệu và giá hiển thị từ **cùng một nguồn dữ liệu** để không mâu thuẫn. Dữ liệu có cấu trúc không nên mô tả điều khác với thứ người dùng đang thấy.

### Lỗi 6: Chỉ thêm microdata mà bỏ quên HTML cơ bản

```html
<!-- Chưa tối ưu cấu trúc cho nội dung bài viết -->
<div itemscope itemtype="https://schema.org/Article">
  <div itemprop="headline">Học HTML</div>
</div>

<!-- Cấu trúc rõ nghĩa hơn trong ngữ cảnh phù hợp -->
<article itemscope itemtype="https://schema.org/Article">
  <h2 itemprop="headline">Học HTML</h2>
</article>
```

Microdata không thay thế các phần tử mang ngữ nghĩa như `article`, `h1`–`h6`, `time`, `a`, `img` và `form`. Chọn phần tử theo chức năng của nội dung trước, sau đó gắn các thuộc tính dữ liệu vào.

## 11. Các thuộc tính liên quan: `itemid` và `itemref`

Ngoài ba thuộc tính chính, HTML còn hỗ trợ hai thuộc tính microdata đáng biết:

### `itemid`: định danh một item

`itemid` có thể cung cấp một định danh toàn cục cho item, **chỉ khi** item có `itemscope`, `itemtype` và bộ từ vựng của type đó cho phép dùng định danh toàn cục.

```html
<!-- Ví dụ cú pháp; chỉ dùng itemid khi vocabulary cho phép -->
<div itemscope
     itemtype="https://schema.org/Person"
     itemid="https://example.org/nguoi/nguyen-an">
  <span itemprop="name">Nguyễn An</span>
</div>
```

`itemid` **không giống `id` của HTML**: `id` là định danh phần tử trong tài liệu, còn `itemid` nhằm định danh thực thể được mô tả theo bộ từ vựng. Giá trị định danh phải được kiểm tra theo quy tắc của vocabulary; không phải URL tùy ý nào cũng có ý nghĩa đúng.

### `itemref`: liên kết property nằm ngoài vùng phần tử

Đôi khi giao diện hoặc cấu trúc bảng khiến một thuộc tính không nằm bên trong phần tử `itemscope`. Khi đó, `itemref` có thể tham chiếu đến phần tử khác bằng `id` của nó:

```html
<article itemscope
         itemtype="https://schema.org/Article"
         itemref="ten-tac-gia">
  <h2 itemprop="headline">HTML có cấu trúc</h2>
</article>

<p>
  Tác giả:
  <span id="ten-tac-gia" itemprop="author">Nguyễn An</span>
</p>
```

Kết quả mong muốn: item `Article` có `headline` nằm bên trong và `author` được tham chiếu từ bên ngoài. Giá trị `itemref` là **danh sách `id` phần tử** chứ không phải URL Schema.org hoặc `itemid`. Chỉ dùng cách này khi thực sự cần, vì nó làm quan hệ dữ liệu khó quan sát hơn so với lồng nội dung trực tiếp.

## 12. Kiểm tra và xác minh microdata

Không thể kết luận microdata đã đúng chỉ vì trang hiển thị đẹp. Cần kiểm tra **cả cấu trúc HTML lẫn dữ liệu được trích xuất**.

Quy trình:

1. **Xem HTML hoặc DOM thực tế** bằng DevTools. Kiểm tra phần tử tạo item có cả `itemscope` và `itemtype`; các phần tử mang `itemprop` có nằm trong đúng phạm vi item không.
2. **Đối chiếu từ vựng Schema.org.** Kiểm tra URL type và cách viết chính xác của tên property, cũng như kiểu giá trị mong đợi. Ví dụ `Article` có `headline`; `Offer` có `price` và `priceCurrency`.
3. **Đọc giá trị theo loại phần tử.** Với `<time>` xem `datetime`; với `<a>` xem `href`; với `<img>` xem `src`; với `<data>` xem `value`; với `<meta>` xem `content`.
4. **Kiểm tra quan hệ lồng nhau.** Nếu item `Person` phải là tác giả của `Article`, phần tử `Person` phải có `itemprop="author"` và `itemscope`.
5. **Dùng trình kiểm tra dữ liệu có cấu trúc.** Schema Markup Validator giúp phát hiện lỗi trong markup Schema.org. Google Rich Results Test kiểm tra các tính năng kết quả tìm kiếm nâng cao mà Google hỗ trợ; không phải mọi schema hợp lệ đều thuộc danh sách tính năng đó.
6. **Đối chiếu nội dung người dùng nhìn thấy.** Giá, ngày, tên, tác giả và tình trạng hàng hóa phải nhất quán với dữ liệu microdata.

Các công cụ tham khảo:

- [HTML Living Standard – Microdata](https://html.spec.whatwg.org/multipage/microdata.html)
- [Schema.org – Hướng dẫn bắt đầu với Microdata](https://schema.org/docs/gs.html)
- [Schema Markup Validator](https://validator.schema.org/)
- [Google Rich Results Test](https://search.google.com/test/rich-results)
- [Google Search Central – Giới thiệu dữ liệu có cấu trúc](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data)

### Có microdata thì có chắc được hiển thị nổi bật trên kết quả tìm kiếm không?

Không. Dữ liệu có cấu trúc **giúp công cụ hiểu nội dung**, nhưng việc hiển thị rich results còn phụ thuộc loại dữ liệu được hỗ trợ, yêu cầu thuộc tính cụ thể, chất lượng trang, khả năng thu thập dữ liệu và chính sách của từng nền tảng.

Bản thân công cụ tìm kiếm có thể chỉ sử dụng một phần dữ liệu; thậm chí markup hợp lệ vẫn không đảm bảo hình thức hiển thị đặc biệt. Vì thế, mục tiêu đầu tiên của bài này là **mô tả đúng dữ kiện xuất hiện trên trang**, không phải gắn các thuộc tính chỉ để nhận một nhãn SEO.

## 13. Thực hành: thêm microdata vào thẻ khóa học

**Bối cảnh:** Một trang học HTML có một thẻ giới thiệu khóa học. Nội dung hiển thị đã rõ ràng, nhưng chưa có microdata:

```html
<article class="the-khoa-hoc">
  <h2>HTML cho người mới bắt đầu</h2>
  <p>Học cấu trúc trang, liên kết, biểu mẫu và metadata.</p>
  <p>Đơn vị đào tạo: Trung tâm Web Mở</p>
  <a href="/khoa-hoc/html">Xem chi tiết</a>
</article>
```

**Yêu cầu:**

1. Gắn `itemscope` và `itemtype` để mô tả item theo kiểu `https://schema.org/Course`.
2. Đánh dấu tiêu đề là `name` và đoạn giới thiệu là `description`.
3. Tạo **item con kiểu `Organization`** cho đơn vị đào tạo, đồng thời nối vào item `Course` bằng property `provider`.
4. Đánh dấu URL trang khóa học bằng `itemprop="url"` trên liên kết đã có.
5. Giữ nguyên nội dung dễ đọc và chức năng liên kết, không thêm JavaScript.

Hãy tự giải trước khi mở phần đối chiếu.

<details>
<summary>Đáp án gợi ý</summary>

```html
<article class="the-khoa-hoc"
         itemscope
         itemtype="https://schema.org/Course">

  <h2 itemprop="name">HTML cho người mới bắt đầu</h2>

  <p itemprop="description">
    Học cấu trúc trang, liên kết, biểu mẫu và metadata.
  </p>

  <p>
    Đơn vị đào tạo:
    <span itemprop="provider"
          itemscope
          itemtype="https://schema.org/Organization">
      <span itemprop="name">Trung tâm Web Mở</span>
    </span>
  </p>

  <a itemprop="url" href="/khoa-hoc/html">Xem chi tiết</a>
</article>
```

Sơ đồ dữ liệu:

```text
Item Course
├── name: "HTML cho người mới bắt đầu"
├── description: "Học cấu trúc trang, liên kết, biểu mẫu và metadata."
├── provider: Item Organization
│   └── name: "Trung tâm Web Mở"
└── url: URL của /khoa-hoc/html
```

**Tự kiểm tra:**

- Phần tử `article` tạo item `Course`.
- `h2` và `p` chứa nội dung có thể đọc được, đồng thời lần lượt là `name` và `description`.
- `span` ngoài có **cả** `itemprop="provider"` và `itemscope`, nên item `Organization` trở thành giá trị `provider` của item `Course`.
- `span itemprop="name"` bên trong thuộc **Organization**, không thuộc Course.
- `a itemprop="url"` lấy giá trị từ `href`; người dùng vẫn bấm liên kết như bình thường.

</details>

## 14. Ghi nhớ

- **`itemscope`** tạo một item; đây là thuộc tính boolean.
- **`itemtype`** gắn kiểu cho item bằng URL từ bộ từ vựng, chẳng hạn `https://schema.org/Article`.
- **`itemprop`** xác định thuộc tính và cho biết phần tử nào chứa giá trị.
- Giá trị của `itemprop` phụ thuộc loại phần tử: văn bản, `href`, `src`, `datetime`, `content`, `value` hoặc một **item lồng nhau**.
- Muốn biểu diễn mối quan hệ item cha – item con, đặt `itemprop` phù hợp **trên chính phần tử tạo item con**.
- Microdata bổ sung ngữ nghĩa dữ liệu cho phần mềm; không thay thế `article`, `h1`–`h6`, `time`, `alt`, `lang` hay các thực hành HTML dễ tiếp cận.
- Dữ liệu có cấu trúc phải thống nhất với nội dung thực, được kiểm tra theo bộ từ vựng và quy tắc của nền tảng sẽ sử dụng nó.
- Vì microdata nằm trực tiếp trong HTML, người dùng vẫn có thể đọc và thao tác với nội dung gốc ngay cả khi CSS, JavaScript hoặc tài nguyên phụ gặp sự cố.
