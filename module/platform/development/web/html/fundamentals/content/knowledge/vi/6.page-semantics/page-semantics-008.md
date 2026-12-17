# `aside` cho nội dung bổ trợ có liên quan

Khi đọc một bài về HTML, bạn có thể thấy một khung “Đọc thêm”, một mẹo thực hành hoặc phần giải thích thuật ngữ nằm bên cạnh nội dung chính. Phần này **liên quan đến chủ đề đang đọc** nhưng không phải mắt xích bắt buộc của mạch trình bày. Trong HTML, phần tử `<aside>` được tạo ra để diễn đạt loại **nội dung bổ trợ có liên quan theo ngữ cảnh** đó.

Ví dụ:

```html
<article>
  <h1>Cấu trúc tài liệu HTML</h1>
  <p>Trình duyệt phân tích HTML để xây dựng cây DOM.</p>

  <aside>
    <h2>Đọc thêm</h2>
    <p>DOM là mô hình đối tượng biểu diễn tài liệu dưới dạng cây.</p>
  </aside>

  <p>Tiếp theo, chúng ta tìm hiểu mối quan hệ cha – con giữa các phần tử.</p>
</article>
```

Ở đây, `<aside>` giải thích thêm về DOM; bài viết vẫn có mạch nội dung chính dù bỏ khung bổ trợ này ra. Nhờ gắn đúng phần tử, trình duyệt và công nghệ hỗ trợ có thêm thông tin về **vai trò của vùng nội dung**, còn người đọc vẫn thấy các đoạn văn và tiêu đề bình thường.

Bài này thuộc chương **Ngữ nghĩa trang** của mô-đun **WEB_HTML**, hướng đến xây dựng tài liệu HTML đúng ngữ nghĩa và dễ tiếp cận. Cách tổ chức nội dung cũng cần giữ được trải nghiệm sử dụng khi CSS chưa tải, JavaScript bị lỗi hoặc tài nguyên mạng phản hồi chậm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khi nào nên dùng `<aside>` cho nội dung bổ trợ có liên quan.
- Chọn vị trí đặt `<aside>` để thể hiện rõ nó bổ trợ cho **bài viết** hay **toàn trang**.
- Phân biệt `<aside>` với `<main>`, `<section>`, `<nav>`, `<div>`, `<figure>` và `<details>`.
- Đặt tiêu đề, tên dễ tiếp cận và liên kết có ý nghĩa trong vùng bổ trợ.
- Sắp xếp thứ tự DOM và dùng CSS responsive mà vẫn giữ được nội dung khi giao diện chưa tải xong.
- Nhận diện những lỗi sử dụng `<aside>` thường gặp và tự sửa một bố cục trang thực tế.

## 2. `<aside>` mang ngữ nghĩa gì?

Theo mô hình nội dung của HTML, `<aside>` biểu diễn một phần tài liệu có nội dung **chỉ liên quan gián tiếp hoặc mang tính bên lề** so với nội dung xung quanh. Phần này có thể đứng riêng dưới dạng một khung ghi chú, thanh bên, danh sách bài liên quan hoặc thông tin bổ sung.

Một cách tự đánh giá là đặt ba câu hỏi:

1. **Nội dung này bổ trợ cho chủ đề nào?** Có liên hệ rõ với bài viết, mục hoặc toàn trang hay không?
2. **Nếu bỏ vùng bổ trợ, người đọc còn hiểu được mạch chính không?** Với một `<aside>` điển hình, câu trả lời thường là có.
3. **Đây có thực sự là một phần nội dung có ý nghĩa riêng, hay chỉ là hộp dùng để chia cột?** Nếu chỉ cần khung bố cục, `<div>` có thể phù hợp hơn.

Ví dụ phù hợp:

- Trong bài hướng dẫn biểu mẫu: mẹo chọn nhãn `<label>` dễ hiểu.
- Bên cạnh bài tin: danh sách bài viết cùng chủ đề.
- Trên trang sản phẩm: thông tin “Thuật ngữ kỹ thuật” giải thích ngắn một khái niệm dùng trong phần mô tả.
- Ở trang nội dung: vùng “Tài liệu tham khảo” cung cấp đường đọc thêm.
- Trên trang báo: một khung thông tin bổ sung hoặc nội dung tài trợ được phân biệt rõ với nội dung biên tập.

Không nên suy luận rằng `<aside>` có nghĩa là “nội dung không quan trọng”. Nội dung bổ trợ vẫn có thể **rất hữu ích**, nhưng nó khác với các bước bắt buộc để hoàn thành tác vụ hoặc luận điểm chính của bài viết.

### `<aside>` không phải tên của một vị trí trên màn hình

Chữ “aside” thường gợi đến **sidebar** ở mép trái hoặc phải, nhưng HTML chỉ mô tả **vai trò nội dung**. CSS mới quyết định nó xuất hiện ở cột bên, sau bài viết hay dưới cùng trên màn hình nhỏ.

```html
<aside>
  <h2>Thuật ngữ liên quan</h2>
  <p>DOM viết tắt của Document Object Model.</p>
</aside>
```

Nếu không có CSS, đoạn nội dung vẫn nằm trong luồng tài liệu và có thể đọc được. Đây là một ưu điểm thực tế khi thiết kế trang hoạt động được trong điều kiện mạng kém.

## 3. Khi nào đặt `<aside>` trong `<article>`?

Nếu nội dung bổ trợ chỉ liên quan đến **một bài viết cụ thể**, đặt `<aside>` ngay trong `<article>` là cách diễn đạt tự nhiên.

```html
<main>
  <article>
    <h1>Đặt tên biến có ý nghĩa</h1>

    <p>Tên biến nên thể hiện rõ dữ liệu mà chương trình lưu giữ.</p>

    <aside aria-labelledby="meo-dat-ten">
      <h2 id="meo-dat-ten">Mẹo thực hành</h2>
      <p>
        Khi chọn tên biến, hãy thử đọc lại câu lệnh như một câu tiếng Việt
        hoặc tiếng Anh tự nhiên.
      </p>
    </aside>

    <p>Ở phần tiếp theo, chúng ta luyện đặt tên cho một số biến thực tế.</p>
  </article>
</main>
```

Trong ví dụ:

- `<main>` là vùng nội dung chính của trang.
- `<article>` chứa bài viết độc lập.
- `<aside>` bổ trợ cho chính bài viết đó.
- `<h2>` làm rõ mục đích của khung.
- `aria-labelledby="meo-dat-ten"` dùng tiêu đề có `id="meo-dat-ten"` để đặt **tên dễ tiếp cận** cho vùng bổ trợ.

Với một bài viết có nhiều đoạn, bạn có thể đặt `<aside>` gần đoạn mà nó giải thích. Tuy nhiên, không nên ngắt một câu hoặc đoạn văn giữa chừng bằng một phần tử khối chỉ để tạo hiệu ứng hiển thị; hãy tạo các đoạn hoàn chỉnh và đặt aside tại ranh giới hợp lý của nội dung.

### Mô hình DOM

```text
main
└── article
    ├── h1       (tiêu đề bài viết)
    ├── p        (mạch nội dung chính)
    ├── aside    (thông tin bổ trợ cho bài viết)
    │   ├── h2
    │   └── p
    └── p        (tiếp tục mạch nội dung chính)
```

Nhờ cấu trúc này, kể cả khi CSS biến `<aside>` thành cột nhỏ, DOM vẫn cho biết nó gắn với bài viết nào.

## 4. Khi nào đặt `<aside>` ngoài `<main>`?

Nếu có một khu vực bổ trợ cho **toàn trang**, chẳng hạn danh sách tài nguyên chuyên đề hoặc thông tin phụ xuất hiện bên cạnh nội dung chính, có thể đặt `<aside>` cùng cấp với `<main>` trong bố cục trang.

```html
<body>
  <header>
    <p>Thư viện học tập</p>
  </header>

  <div class="bo-cuc-trang">
    <main id="noi-dung-chinh">
      <article>
        <h1>Học HTML có ngữ nghĩa</h1>
        <p>Phần này trình bày cách chọn phần tử phù hợp với nội dung.</p>
      </article>
    </main>

    <aside aria-labelledby="tai-lieu-them">
      <h2 id="tai-lieu-them">Tài liệu tham khảo</h2>
      <ul>
        <li><a href="/html/cau-truc">Cấu trúc HTML</a></li>
        <li><a href="/html/kha-nang-truy-cap">Khả năng tiếp cận</a></li>
      </ul>
    </aside>
  </div>
</body>
```

Trong bố cục này, `<main>` và `<aside>` là hai vùng nội dung khác vai trò. `<div class="bo-cuc-trang">` chỉ phục vụ việc chia cột bằng CSS, vì bản thân phép chia cột không cần một phần tử HTML mang ngữ nghĩa riêng.

**Không có quy tắc** rằng mọi `<aside>` phải nằm ngoài `<main>` hoặc mọi `<aside>` phải nằm trong `<article>`. Chọn vị trí theo **mối quan hệ nội dung**:

| Mối quan hệ | Cấu trúc thường phù hợp |
| --- | --- |
| Mẹo dành riêng cho một bài học | `<article> … <aside> … </aside> … </article>` |
| Danh sách bài cùng chủ đề bên cạnh nội dung trang | `<main>…</main>` và `<aside>…</aside>` cùng trong bố cục |
| Bước bắt buộc của quy trình chính | Dùng phần tử thuộc mạch chính, như `<section>` hoặc đoạn văn trong `<main>` |
| Điều hướng chính của website | `<nav>`, thường trong `<header>`, không cần gọi là aside |

Trên trang có nhiều bài viết, cần bảo đảm mỗi `<aside>` nằm ở nơi thể hiện đúng bài viết hoặc vùng nội dung mà nó đang bổ trợ.

## 5. Phân biệt `<aside>` với những phần tử dễ nhầm

| Phần tử | Ngữ nghĩa chính | Khi nên dùng |
| --- | --- | --- |
| `<main>` | Nội dung chính, nổi bật của tài liệu | Phần người dùng đến trang để đọc hoặc thực hiện tác vụ |
| `<article>` | Nội dung có thể đứng tương đối độc lập | Bài báo, bài đăng, bài học, thẻ tin có nội dung độc lập |
| `<section>` | Một phần theo chủ đề trong tài liệu, thường có tiêu đề | Chương, mục hoặc phần cấu thành mạch chính |
| `<aside>` | Nội dung bổ trợ, liên quan gián tiếp đến nội dung quanh nó | Mẹo, giải thích phụ, bài liên quan, tài nguyên đọc thêm |
| `<nav>` | Tập hợp liên kết điều hướng quan trọng | Menu chính, mục lục, điều hướng giữa các phần hoặc trang |
| `<div>` | Nhóm nội dung không mang ngữ nghĩa riêng | Khung chia cột, nhóm phần tử để áp dụng CSS |
| `<figure>` | Nội dung minh họa hoặc tự chứa được tham chiếu trong dòng tài liệu | Ảnh, sơ đồ, đoạn mã minh họa có chú thích |
| `<details>` | Vùng người dùng có thể mở/đóng để xem nội dung bổ sung | Câu trả lời, giải thích có thể thu gọn |

### `<aside>` hay `<section>`?

Xem hai đoạn sau:

```html
<article>
  <h1>Học biểu mẫu HTML</h1>

  <section>
    <h2>Bước 1: Tạo trường nhập</h2>
    <p>Thêm phần tử input và liên kết với label.</p>
  </section>

  <aside>
    <h2>Mẹo kiểm tra</h2>
    <p>Thử dùng phím Tab để xem thứ tự di chuyển tiêu điểm.</p>
  </aside>
</article>
```

“Bước 1” thuộc **quy trình học chính**, nên là `<section>`. “Mẹo kiểm tra” giúp hiểu và thực hành tốt hơn nhưng chỉ mang tính bổ trợ, nên `<aside>` phù hợp.

Nếu tất cả nội dung trong trang đều được đưa vào `<aside>` vì muốn làm nhiều hộp đẹp mắt, cấu trúc ngữ nghĩa sẽ sai.

### `<aside>` hay `<nav>`?

`<aside>` mô tả tính **bổ trợ**; `<nav>` mô tả tính **điều hướng**. Một vùng có thể mang cả hai ý nghĩa nếu danh sách liên kết là tài nguyên liên quan:

```html
<aside aria-labelledby="doc-them">
  <h2 id="doc-them">Đọc thêm về HTML</h2>
  <ul>
    <li><a href="/html/heading">Phân cấp tiêu đề</a></li>
    <li><a href="/html/link">Liên kết trong HTML</a></li>
  </ul>
</aside>
```

Danh sách liên kết ngắn như trên **không bắt buộc** phải bọc thêm `<nav>`. Nếu nó thực sự là một khu vực điều hướng quan trọng, có thể dùng `<nav aria-label="Bài liên quan">`, hoặc đặt `<nav>` bên trong `<aside>` khi cấu trúc cần phân biệt rõ cả hai vai trò.

Ngược lại, menu điều hướng chính luôn hiển thị bên trái trang vẫn nên dùng `<nav>`, dù CSS gọi nó là `sidebar`.

### `<aside>` hay `<figure>`?

Một biểu đồ giải thích trực tiếp dữ liệu đang được phân tích thường là một phần minh họa của mạch chính, phù hợp với `<figure>` và `<figcaption>`. Vùng “Đọc thêm cách tạo biểu đồ” có tính bổ trợ thì có thể là `<aside>`. Không dùng `<aside>` chỉ vì muốn đẩy hình ảnh sang mép phải.

## 6. `<aside>` và khả năng tiếp cận: landmark `complementary`

Trong ánh xạ trợ năng HTML, phần tử `<aside>` thường cung cấp **landmark `complementary`** theo mặc định. Landmark là những vùng có tên hoặc vai trò mà một số công nghệ hỗ trợ, như trình đọc màn hình, có thể cho phép người dùng liệt kê và chuyển nhanh tới.

Một trang có thể có các vai trò vùng như:

```text
Trang học HTML
├── banner             (thường từ header cấp trang)
├── navigation         (từ nav chính)
├── main               (từ main)
│   └── article        (một bài học)
└── complementary      (từ aside bổ trợ)
```

Sơ đồ trên minh họa vai trò, **không có nghĩa mọi trình đọc màn hình đều trình bày danh sách giống hệt nhau**. Kết quả phụ thuộc cấu trúc trang, trình duyệt và công nghệ hỗ trợ.

### Một `<aside>`: tiêu đề thường đủ giúp hiểu nội dung

```html
<aside>
  <h2>Thuật ngữ liên quan</h2>
  <p>DOM là cây đối tượng do trình duyệt xây dựng từ tài liệu.</p>
</aside>
```

Tiêu đề `<h2>` làm rõ ý nghĩa của vùng đối với người đọc và giúp điều hướng theo heading. Tuy nhiên, **heading không tự động đặt tên landmark trong mọi trường hợp**. Khi cần đặt tên trực tiếp cho landmark, dùng `aria-labelledby` hoặc `aria-label`.

### Nhiều `<aside>`: đặt tên riêng để dễ phân biệt

Nếu trang có hai vùng bổ trợ, đặt tên dễ tiếp cận rõ ràng cho từng vùng giúp người dùng nhận ra đích điều hướng:

```html
<main>
  <h1>Giới thiệu HTML</h1>
  <p>HTML cung cấp cấu trúc và ý nghĩa cho nội dung web.</p>
</main>

<aside aria-labelledby="chu-giai">
  <h2 id="chu-giai">Giải thích thuật ngữ</h2>
  <p>DOM là mô hình đối tượng của tài liệu.</p>
</aside>

<aside aria-labelledby="tai-lieu">
  <h2 id="tai-lieu">Tài liệu đọc thêm</h2>
  <ul>
    <li><a href="/html-co-ban">Bài về cấu trúc HTML</a></li>
  </ul>
</aside>
```

Cần nhớ:

- `aria-labelledby="chu-giai"` tham chiếu đến `id="chu-giai"`. Giá trị `id` phải duy nhất trong tài liệu.
- `aria-label="Tài liệu đọc thêm"` cũng có thể đặt tên khi không có tiêu đề nhìn thấy phù hợp, nhưng **ưu tiên tham chiếu tiêu đề đã hiện diện** nếu có.
- Không cần thêm `role="complementary"` chỉ để lặp lại vai trò mặc định của `<aside>`.
- Không đặt tên mơ hồ như “Thanh bên 1”, “Thanh bên 2” nếu có thể mô tả mục đích bằng “Tài liệu tham khảo”, “Giải thích thuật ngữ”.
- Không nên dùng quá nhiều `<aside>` không cần thiết: mỗi vùng có thể làm danh sách landmark dài hơn.

### Không ẩn vùng bổ trợ khỏi công nghệ hỗ trợ chỉ vì nó “phụ”

```html
<!-- Không phù hợp nếu nội dung vẫn cần người đọc tiếp cận -->
<aside aria-hidden="true">
  <h2>Hướng dẫn bổ sung</h2>
  <a href="/tro-giup">Mở tài liệu trợ giúp</a>
</aside>
```

`aria-hidden="true"` có thể khiến nội dung không có mặt trong cây trợ năng trong khi liên kết vẫn tương tác được bằng các cách khác. Đây là một trải nghiệm không nhất quán. Nếu vùng bổ trợ hữu ích và đang hiển thị, thông thường nên để nó **có thể truy cập được**.

## 7. Viết nội dung trong `<aside>` sao cho dễ hiểu

Một `<aside>` vẫn là nội dung HTML bình thường. Bạn có thể dùng tiêu đề, đoạn văn, danh sách, liên kết, hình ảnh hoặc phương tiện khác tùy nhu cầu. Những nguyên tắc cơ bản của HTML dễ tiếp cận vẫn áp dụng.

### Tiêu đề diễn đạt đúng mục đích

```html
<aside aria-labelledby="meo-nho">
  <h2 id="meo-nho">Mẹo ghi nhớ</h2>
  <p>Hãy chọn phần tử HTML dựa trên ý nghĩa nội dung trước khi nghĩ đến CSS.</p>
</aside>
```

Không cần mặc định dùng `<h2>` cho mọi aside. Cấp độ heading nên phù hợp với tổ chức tiêu đề của trang hoặc bài viết, giúp người dùng hiểu quan hệ nội dung. Tránh nhảy cấp tùy tiện chỉ để có kiểu chữ lớn hoặc nhỏ.

### Liên kết phải nói rõ trang đích

```html
<aside aria-labelledby="bai-lien-quan">
  <h2 id="bai-lien-quan">Bài liên quan</h2>
  <ul>
    <li><a href="/html/main">Cách dùng main trong HTML</a></li>
    <li><a href="/html/article">Khi nào dùng article</a></li>
  </ul>
</aside>
```

Các tên liên kết này hữu ích hơn một danh sách nhiều liên kết đều ghi “Xem thêm”, vì chúng có ý nghĩa cả khi được đọc độc lập bởi công nghệ hỗ trợ.

### Hình ảnh cần mô tả thay thế khi mang thông tin

```html
<aside aria-labelledby="so-do-lien-quan">
  <h2 id="so-do-lien-quan">Sơ đồ tham khảo</h2>
  <img src="/images/dom-tree.png"
       alt="Cây DOM gồm phần tử html, phần tử head và phần tử body.">
  <p>Sơ đồ minh họa quan hệ cha – con giữa các phần tử.</p>
</aside>
```

Nếu tệp ảnh không tải, văn bản `alt` vẫn giúp truyền tải thông tin chính của ảnh. Nếu ảnh chỉ mang tính trang trí, có thể dùng `alt=""` phù hợp. Vai trò `<aside>` không thay thế yêu cầu cung cấp nội dung thay thế cho hình ảnh.

### Nội dung tài trợ cần được phân biệt rõ

```html
<aside aria-labelledby="noi-dung-tai-tro">
  <h2 id="noi-dung-tai-tro">Nội dung tài trợ</h2>
  <p>Giới thiệu một tài nguyên học tập có liên quan.</p>
</aside>
```

Việc dùng `<aside>` không tự tạo nhãn quảng cáo hay chứng minh nội dung có liên quan. Tác giả vẫn cần thông tin rõ ràng, trung thực để người đọc phân biệt nội dung chính với nội dung bổ trợ.

## 8. Ví dụ trang hoàn chỉnh với bố cục responsive

Ví dụ sau dùng HTML có ngữ nghĩa trước, sau đó thêm CSS để đặt `<aside>` ở cột phụ trên màn hình rộng và xuống dưới `<main>` trên màn hình hẹp.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Ngữ nghĩa trang HTML</title>

  <style>
    body {
      margin: 0;
      font-family: system-ui, sans-serif;
      line-height: 1.6;
    }

    .bo-cuc {
      display: grid;
      grid-template-columns: minmax(0, 2fr) minmax(14rem, 1fr);
      gap: 2rem;
      max-width: 70rem;
      margin: auto;
      padding: 1.5rem;
    }

    .bo-cuc > aside {
      border: 1px solid #999;
      border-radius: 0.5rem;
      padding: 1rem;
      align-self: start;
    }

    @media (max-width: 48rem) {
      .bo-cuc {
        grid-template-columns: 1fr;
      }
    }
  </style>
</head>
<body>
  <header>
    <p>Học HTML có ngữ nghĩa</p>
  </header>

  <div class="bo-cuc">
    <main id="noi-dung">
      <article>
        <h1>Chọn phần tử theo vai trò nội dung</h1>

        <p>
          Phần tử HTML nên mô tả đúng mục đích của thông tin,
          không phụ thuộc vị trí hiển thị.
        </p>

        <section aria-labelledby="vi-du">
          <h2 id="vi-du">Ví dụ</h2>
          <p>
            Dùng main cho nội dung chính và aside cho phần bổ trợ có liên quan.
          </p>
        </section>
      </article>
    </main>

    <aside aria-labelledby="doc-them">
      <h2 id="doc-them">Đọc thêm</h2>
      <p>Tìm hiểu các thành phần khác của trang.</p>
      <ul>
        <li><a href="/html/article">Phần tử article</a></li>
        <li><a href="/html/nav">Phần tử nav</a></li>
      </ul>
    </aside>
  </div>
</body>
</html>
```

Cách trang hoạt động:

1. **Trình duyệt phân tích HTML và xây dựng DOM.** `<main>`, `<article>` và `<aside>` đã có vai trò ngay từ markup, trước khi CSS được áp dụng.
2. **Màn hình rộng:** CSS Grid tạo hai cột; nội dung chính nằm ở cột rộng, aside ở cột hẹp.
3. **Màn hình hẹp:** quy tắc `@media` cho bố cục một cột; aside vẫn nằm sau main theo thứ tự trong HTML.
4. **Không tải được CSS:** các phần tử vẫn theo thứ tự đọc hợp lý: tiêu đề trang, nội dung chính, tài liệu đọc thêm.
5. **Không có JavaScript:** trang vẫn cho phép đọc nội dung và dùng liên kết; không phụ thuộc script để xuất hiện phần bổ trợ.

Địa chỉ như `/html/article` và `/html/nav` trong ví dụ là đường dẫn minh họa; khi triển khai thật phải trỏ đến trang có nội dung tương ứng.

### Tránh đảo thứ tự chỉ bằng CSS khi gây lệch trải nghiệm

CSS Grid hoặc Flexbox có thể đổi vị trí hiển thị mà **không thay đổi thứ tự DOM**. Người dùng công nghệ hỗ trợ hoặc bàn phím thường tiếp cận nội dung theo thứ tự DOM và quy tắc tiêu điểm, không theo thứ tự bạn vẽ trên màn hình.

Vì thế, hãy chọn thứ tự trong HTML sao cho tự nhiên trước; sau đó chỉ thay đổi bố cục trực quan theo cách không làm người dùng hiểu nhầm mạch nội dung.

Nếu một mẹo cần đọc **ngay trước** bước giải thích, đặt nó gần bước đó trong HTML. Nếu chỉ là danh sách tài liệu tham khảo chung, để nó sau nội dung chính là cách dễ hiểu trên cả màn hình nhỏ và khi CSS chưa có.

## 9. Những lỗi thường gặp

### Lỗi 1: Dùng `<aside>` cho toàn bộ nội dung chính

```html
<!-- Không phù hợp: đây là phần nội dung chính của bài -->
<aside>
  <h1>Hướng dẫn tạo biểu mẫu HTML</h1>
  <p>Bước đầu tiên là tạo form và các trường nhập.</p>
</aside>
```

Khi nội dung chính của trang là một bài hướng dẫn, nên tổ chức trong `<main>` hoặc `<article>`:

```html
<main>
  <article>
    <h1>Hướng dẫn tạo biểu mẫu HTML</h1>
    <p>Bước đầu tiên là tạo form và các trường nhập.</p>
  </article>
</main>
```

### Lỗi 2: Chọn `<aside>` chỉ vì tên lớp CSS là `sidebar`

```html
<!-- Sidebar này thực chất là điều hướng chính -->
<aside class="sidebar">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
</aside>
```

Nếu vùng chủ yếu dùng để điều hướng chính, chọn `<nav>`:

```html
<nav class="sidebar" aria-label="Điều hướng chính">
  <a href="/">Trang chủ</a>
  <a href="/khoa-hoc">Khóa học</a>
</nav>
```

Tên lớp CSS không quyết định ngữ nghĩa HTML.

### Lỗi 3: Lạm dụng `<aside>` cho mọi đoạn “được đóng khung”

```html
<!-- Chưa phù hợp nếu đây là bước bắt buộc của quy trình -->
<aside>
  <h2>Bước 2: Nhập thông tin bắt buộc</h2>
  <p>Người dùng cần nhập email trước khi gửi biểu mẫu.</p>
</aside>
```

Đây là bước của **mạch chính** nên `<section>` thường phù hợp hơn:

```html
<section>
  <h2>Bước 2: Nhập thông tin bắt buộc</h2>
  <p>Người dùng cần nhập email trước khi gửi biểu mẫu.</p>
</section>
```

### Lỗi 4: Nhiều aside nhưng không có dấu hiệu phân biệt

```html
<!-- Khó nhận biết khi danh sách landmark có hai vùng complementary -->
<aside><p>Mẹo thực hành.</p></aside>
<aside><p>Đường đọc thêm.</p></aside>
```

Hãy dùng heading rõ ràng và tên truy cập tương ứng:

```html
<aside aria-labelledby="meo">
  <h2 id="meo">Mẹo thực hành</h2>
  <p>Thử kiểm tra trang bằng bàn phím.</p>
</aside>

<aside aria-labelledby="tai-nguyen">
  <h2 id="tai-nguyen">Tài nguyên đọc thêm</h2>
  <p><a href="/html">Xem tài liệu HTML</a></p>
</aside>
```

### Lỗi 5: Nội dung không liên quan đến ngữ cảnh

Không nên đặt một đoạn quảng bá hoàn toàn không liên quan vào `<aside>` của bài học rồi cho rằng cách đánh dấu này tự tạo quan hệ ngữ nghĩa phù hợp. Hãy phân loại nội dung theo vai trò thực tế; nếu vùng quảng cáo cần xuất hiện thì công bố nhãn phù hợp, chọn vị trí hợp lý và tránh làm gián đoạn tác vụ chính của người đọc.

### Lỗi 6: Vô tình giấu liên kết bổ trợ khỏi người dùng công nghệ hỗ trợ

```html
<!-- Không nên ẩn nếu liên kết vẫn đang hiển thị và có ích -->
<aside aria-hidden="true">
  <a href="/tro-giup">Tìm hiểu thêm</a>
</aside>
```

Một aside đúng ngữ nghĩa giúp người dùng tìm nội dung liên quan. Đừng ẩn nó khỏi cây trợ năng khi người dùng vẫn cần đọc hoặc điều hướng tới các liên kết bên trong.

## 10. Quy trình kiểm tra một `<aside>`

Khi kiểm tra trang HTML sau khi triển khai, làm theo các bước sau:

1. **Kiểm tra ý nghĩa:** nội dung trong aside có bổ trợ cho nội dung quanh nó không? Nó có phải bước bắt buộc hoặc chức năng chính không?
2. **Kiểm tra vị trí DOM:** aside nằm trong article nếu chỉ liên quan đến bài viết, hoặc ở vùng bổ trợ trang nếu liên quan đến toàn trang? Có nằm gần nội dung phù hợp không?
3. **Kiểm tra tiêu đề:** có tiêu đề dễ hiểu khi nội dung đủ lớn để cần một vùng riêng không? Nhiều aside có tên landmark rõ và khác nhau không?
4. **Kiểm tra liên kết:** tên liên kết có cho biết trang đích khi đọc riêng lẻ không? Đường dẫn có hoạt động không?
5. **Kiểm tra khả năng tiếp cận:** có thể tìm vùng complementary trong công cụ đọc màn hình khi công nghệ hỗ trợ thích hợp không? Các liên kết bên trong có truy cập được bằng bàn phím không?
6. **Tắt CSS hoặc mô phỏng tải chậm:** thứ tự đọc vẫn hợp lý và nội dung bổ trợ vẫn hiển thị dưới dạng HTML cơ bản chứ?
7. **Kiểm tra màn hình hẹp:** aside có bị tràn khỏi màn hình hay che khuất nội dung chính không?
8. **Kiểm tra script:** nếu JavaScript lỗi, thông tin và liên kết quan trọng trong aside có còn dùng được không?

Với nhiều vùng landmark, có thể dùng bảng Accessibility trong DevTools và thử một trình đọc màn hình phổ biến như NVDA hoặc VoiceOver nếu có điều kiện. Không nên chỉ dựa vào sự tồn tại của thẻ `<aside>` để kết luận toàn bộ trang đã đạt yêu cầu truy cập.

## 11. Thực hành: tổ chức bài học có khung “Đọc thêm”

**Bối cảnh:** Một trang học HTML đang dùng `<div class="sidebar">` để chứa các đường dẫn liên quan; đồng thời đặt một bước chính của quy trình vào cùng khung đó.

Mã ban đầu:

```html
<main>
  <article>
    <h1>Tạo trang HTML đầu tiên</h1>

    <p>Trước tiên, tạo tài liệu HTML có phần head và body.</p>

    <div class="sidebar">
      <h2>Bước 2: Thêm nội dung chính</h2>
      <p>Thêm tiêu đề và đoạn văn vào body.</p>

      <h2>Đọc thêm</h2>
      <ul>
        <li><a href="/html/heading">Phần tử tiêu đề</a></li>
        <li><a href="/html/paragraph">Đoạn văn trong HTML</a></li>
      </ul>
    </div>
  </article>
</main>
```

**Yêu cầu:**

1. Giữ “Bước 2” trong mạch chính của bài học, sử dụng phần tử theo chủ đề phù hợp.
2. Chuyển riêng khung “Đọc thêm” sang `<aside>` vì đây là nội dung bổ trợ liên quan đến bài học.
3. Đặt tên landmark aside bằng `aria-labelledby`, tham chiếu đến tiêu đề nhìn thấy.
4. Giữ nguyên thứ tự đọc hợp lý khi chưa có CSS và giữ các liên kết có thể dùng mà không cần JavaScript.
5. Giải thích vì sao không nên đổi toàn bộ `div.sidebar` ban đầu thành `aside` mà không tách “Bước 2”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

```html
<main>
  <article>
    <h1>Tạo trang HTML đầu tiên</h1>

    <p>Trước tiên, tạo tài liệu HTML có phần head và body.</p>

    <section aria-labelledby="buoc-hai">
      <h2 id="buoc-hai">Bước 2: Thêm nội dung chính</h2>
      <p>Thêm tiêu đề và đoạn văn vào body.</p>
    </section>

    <aside aria-labelledby="doc-them">
      <h2 id="doc-them">Đọc thêm</h2>
      <ul>
        <li><a href="/html/heading">Phần tử tiêu đề</a></li>
        <li><a href="/html/paragraph">Đoạn văn trong HTML</a></li>
      </ul>
    </aside>
  </article>
</main>
```

**Giải thích:**

- “Bước 2” là một phần bắt buộc của quy trình tạo trang, nên dùng `<section>` trong mạch chính.
- Danh sách bài liên quan là phần bổ trợ, nên dùng `<aside>`.
- `aria-labelledby="doc-them"` lấy tên từ tiêu đề `<h2 id="doc-them">` để người dùng công nghệ hỗ trợ dễ phân biệt vùng bổ trợ.
- Khi không có CSS, trình duyệt vẫn trình bày lần lượt: tiêu đề, hướng dẫn đầu tiên, Bước 2, Đọc thêm.
- Nếu đổi nguyên `div.sidebar` thành `aside`, bạn sẽ vô tình gắn ngữ nghĩa bổ trợ cho cả một **bước chính** của bài học.

</details>

## 12. Tự đánh giá nhanh

Hãy thử quyết định phần tử phù hợp cho từng trường hợp:

| Tình huống | Phần tử ưu tiên | Lý do |
| --- | --- | --- |
| Các bước chính của bài hướng dẫn | `section` trong `article` | Là mạch nội dung bắt buộc |
| Ghi chú “Bạn có thể đọc thêm về DOM” | `aside` | Liên quan gián tiếp, mang tính bổ trợ |
| Menu chính đặt ở cột trái | `nav` | Chức năng chính là điều hướng |
| Nhóm hai cột để áp dụng CSS Grid | `div` | Nhóm trình bày không cần ngữ nghĩa mới |
| Hình minh họa trực tiếp cho một phép đo, kèm chú thích | `figure` | Là nội dung minh họa gắn với mạch giải thích |
| Danh sách tài liệu tham khảo cuối bài | `aside` hoặc `section` tùy vai trò thực tế | Chọn theo mức độ bổ trợ hay là một phần nội dung chính |

Điều quan trọng là giải thích được **mối quan hệ ngữ nghĩa** giữa vùng ấy với nội dung xung quanh, thay vì chọn thẻ chỉ vì nhìn nó giống một chiếc hộp.

## 13. Ghi nhớ

- `<aside>` dùng cho **nội dung bổ trợ có liên quan** đến nội dung quanh nó, không chỉ để tạo một cột ở bên phải hoặc bên trái.
- `<aside>` có thể đặt trong `<article>` khi bổ trợ cho bài viết, hoặc nằm ở vùng bổ trợ của trang khi liên quan đến toàn trang.
- Phần tử thường mang vai trò landmark **`complementary`**; khi có nhiều aside, đặt tên truy cập rõ ràng bằng `aria-labelledby` hoặc `aria-label`.
- Dùng `<main>` cho nội dung chính, `<section>` cho phần chủ đề của mạch chính, `<nav>` cho điều hướng, `<div>` cho khung trình bày không có ngữ nghĩa riêng.
- Bên trong aside vẫn cần tiêu đề hợp lý, liên kết có nghĩa, hình ảnh có văn bản thay thế và nội dung dễ tiếp cận.
- Hãy ưu tiên **thứ tự DOM phù hợp**, sau đó mới bố trí cột bằng CSS; như vậy nội dung vẫn có ích khi tài nguyên tải chậm hoặc thất bại.
- `<aside>` bổ sung ý nghĩa cho trang HTML, nhưng không thay thế việc kiểm tra khả năng tiếp cận thực tế.

**Tài liệu tham khảo:** [HTML Living Standard – The aside element](https://html.spec.whatwg.org/multipage/sections.html#the-aside-element), [MDN – `<aside>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/aside), [W3C WAI – Landmark regions](https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/).
