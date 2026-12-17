# Đọc quan hệ RDFa và đối chiếu cùng một thực thể trong microdata và JSON-LD

Trong chương **Metadata** của học phần **WEB_HTML**, chúng ta tìm hiểu cách bổ sung **dữ liệu có cấu trúc** (structured data) cho tài liệu HTML. Nội dung hiển thị giúp con người đọc trang; dữ liệu có cấu trúc giúp phần mềm hiểu rõ **trang đang nói về thực thể nào, thực thể đó thuộc loại gì và có quan hệ với những thực thể nào**.

Bài này tập trung vào ba cách biểu diễn một thông tin chung: **RDFa**, **microdata** và **JSON-LD**. Đặc biệt, bạn sẽ học cách *đọc quan hệ trong RDFa* thành các phát biểu có chủ thể, thuộc tính và giá trị, rồi đối chiếu cùng thực thể với hai cú pháp còn lại. Phần HTML có ngữ nghĩa và thứ tự đọc hợp lý vẫn là nền tảng để trang dễ tiếp cận, kể cả khi CSS, JavaScript hoặc các tài nguyên khác tải chậm.

Sau bài học, bạn có thể:

- Đọc `vocab`, `typeof`, `resource`, `about`, `property`, `content` và `rel` trong RDFa.
- Phân biệt **giá trị văn bản** với **quan hệ trỏ đến một thực thể khác**.
- Đối chiếu vai trò của `itemscope`, `itemtype`, `itemid`, `itemprop` trong microdata và `@context`, `@type`, `@id` trong JSON-LD.
- Kiểm tra xem ba cách đánh dấu có thật sự mô tả **cùng định danh, cùng loại và cùng quan hệ**, thay vì chỉ có những chuỗi chữ giống nhau.
- Phát hiện các lỗi khiến dữ liệu có cấu trúc sai dù giao diện nhìn vẫn bình thường.

## 1. Từ nội dung HTML đến thực thể và quan hệ

Xét một trang giới thiệu khóa học với dữ liệu giả định như sau:

| Trường | Giá trị |
| --- | --- |
| Thực thể chính | Khóa học **HTML căn bản** |
| Định danh khóa học | `https://example.org/khoa-hoc/html-co-ban` |
| Loại thực thể | `Course` trong từ vựng Schema.org |
| Mô tả | Học tạo tài liệu HTML có ngữ nghĩa và dễ tiếp cận. |
| Ngôn ngữ | `vi` (tiếng Việt) |
| Giảng viên | **Mai Trần** |
| Định danh giảng viên | `https://example.org/nguoi/mai-tran` |
| Loại giảng viên | `Person` trong từ vựng Schema.org |

Các địa chỉ `example.org` chỉ dùng **minh họa**, không phải đường dẫn tới khóa học hoặc hồ sơ người thật. Trong ứng dụng, hãy thay chúng bằng các định danh ổn định do hệ thống quản lý.

Ở góc nhìn dữ liệu có cấu trúc, ta có **hai thực thể**:

1. Khóa học: có tên, mô tả, ngôn ngữ.
2. Giảng viên: có tên và được khóa học tham chiếu qua quan hệ **author**.

Có thể hình dung:

```text
Course
  ID: https://example.org/khoa-hoc/html-co-ban
  type: Course
  name: "HTML căn bản"
  description: "Học tạo tài liệu HTML có ngữ nghĩa và dễ tiếp cận."
  inLanguage: "vi"
  │
  └── author ──────► Person
                     ID: https://example.org/nguoi/mai-tran
                     type: Person
                     name: "Mai Trần"
```

Điểm quan trọng là **author nối khóa học đến một thực thể Person**, chứ không chỉ chứa chuỗi chữ “Mai Trần”. Nếu chỉ lưu tên, rất khó phân biệt hai người trùng tên hoặc nối thêm dữ liệu về cùng một người từ các trang khác nhau.

### Phát biểu dạng bộ ba

RDF (Resource Description Framework) biểu diễn thông tin bằng các **bộ ba** (triple):

```text
<chủ thể>  <vị từ/thuộc tính>  <đối tượng/giá trị>
```

Ví dụ:

```text
<https://example.org/khoa-hoc/html-co-ban>
    schema:name
    "HTML căn bản"

<https://example.org/khoa-hoc/html-co-ban>
    schema:author
    <https://example.org/nguoi/mai-tran>
```

Trong đó, `schema:` là cách viết tắt cho không gian tên `https://schema.org/`. Phát biểu đầu có đối tượng là **literal** (giá trị văn bản); phát biểu thứ hai có đối tượng là **IRI** (định danh tài nguyên). Định danh IRI không nhất thiết phải là đường dẫn người dùng bấm để mở trang, mặc dù dùng địa chỉ có thể truy cập và ổn định thường thuận lợi khi liên kết dữ liệu.

RDFa nhúng cách diễn đạt gần với mô hình bộ ba này **ngay trên các phần tử HTML**.

## 2. Đọc RDFa: đâu là chủ thể, thuộc tính và đối tượng?

**RDFa** (RDF in Attributes) là cú pháp biểu đạt dữ liệu có cấu trúc bằng các thuộc tính trong HTML. Trình duyệt vẫn hiển thị nội dung theo ngữ nghĩa HTML thông thường; trình xử lý RDFa có thể đọc thêm các phát biểu có cấu trúc.

Dưới đây là đánh dấu RDFa cho bộ dữ liệu khóa học:

```html
<article
  vocab="https://schema.org/"
  resource="https://example.org/khoa-hoc/html-co-ban"
  typeof="Course">

  <h1 property="name">HTML căn bản</h1>

  <p property="description">
    Học tạo tài liệu HTML có ngữ nghĩa và dễ tiếp cận.
  </p>

  <p>
    Ngôn ngữ:
    <span property="inLanguage" content="vi">Tiếng Việt</span>
  </p>

  <p>
    Giảng viên:
    <span
      property="author"
      resource="https://example.org/nguoi/mai-tran"
      typeof="Person">
      <span property="name">Mai Trần</span>
    </span>
  </p>
</article>
```

Đọc lần lượt từ ngoài vào trong:

| Vị trí trong mã | Diễn giải |
| --- | --- |
| `vocab="https://schema.org/"` | Thiết lập từ vựng mặc định cho các tên ngắn như `Course`, `name`, `author` bên trong vùng đó. |
| `resource="https://example.org/khoa-hoc/html-co-ban"` trên `article` | Nêu định danh tài nguyên mà vùng này mô tả. |
| `typeof="Course"` | Khai báo tài nguyên là một thực thể loại `https://schema.org/Course`. |
| `property="name"` trên `h1` | Gán tên khóa học bằng nội dung văn bản **HTML căn bản**. |
| `property="description"` trên `p` | Gán mô tả bằng nội dung văn bản của đoạn. |
| `property="inLanguage" content="vi"` | Giá trị dữ liệu được lấy từ `content` là `vi`, dù nội dung hiển thị là “Tiếng Việt”. |
| `property="author" resource=".../mai-tran"` | Liên kết khóa học tới thực thể giảng viên bằng IRI, thay vì chỉ tạo một chuỗi tên. |
| `typeof="Person"` trên phần tử giảng viên | Xác định đối tượng của quan hệ là thực thể loại `Person`. |
| `property="name"` bên trong `Person` | “Mai Trần” là tên **giảng viên**, không phải tên thứ hai của khóa học. |

Đây là một cách dùng **`property` cùng `resource`** để tạo quan hệ giữa các tài nguyên trong RDFa 1.1. Việc đặt `typeof="Person"` trên cùng vùng và một `property="name"` lồng bên trong cho phép mô tả tiếp thực thể đích. Không nên đọc tất cả `property="name"` trong cây HTML như thể chúng thuộc cùng một thực thể: **ngữ cảnh chủ thể thay đổi khi đi vào vùng mô tả Person**.

### Diễn giải dữ liệu trích xuất

Bỏ qua một số chi tiết kiểu dữ liệu/ngôn ngữ của literal để tập trung vào ý nghĩa, kết quả mong đợi là:

```text
Course(<https://example.org/khoa-hoc/html-co-ban>)
  rdf:type          schema:Course
  schema:name       "HTML căn bản"
  schema:description
                    "Học tạo tài liệu HTML có ngữ nghĩa và dễ tiếp cận."
  schema:inLanguage "vi"
  schema:author     <https://example.org/nguoi/mai-tran>

Person(<https://example.org/nguoi/mai-tran>)
  rdf:type          schema:Person
  schema:name       "Mai Trần"
```

**Phân biệt:** Dữ liệu “có quan hệ” nghĩa là bộ ba `Course — author → Person`. Nếu đổi `resource` thành một đoạn văn chỉ chứa tên mà không khai báo đúng quan hệ tài nguyên, kết quả có thể là literal, thực thể rỗng hoặc cấu trúc không như mong đợi, tùy đánh dấu cụ thể.

## 3. `about`, `resource`, `property` và `rel` trong RDFa

Các thuộc tính RDFa dễ nhầm với nhau vì đều xuất hiện trên cùng phần tử HTML.

| Thuộc tính | Vai trò điển hình |
| --- | --- |
| `about` | Chỉ định **chủ thể** được mô tả tại phần tử đó. |
| `resource` | Chỉ định một **tài nguyên bằng IRI**; trong ngữ cảnh `typeof` ở vùng mô tả hoặc `property` liên kết, nó giúp xác định tài nguyên thích hợp. |
| `typeof` | Khai báo lớp/loại RDF của tài nguyên, như `Course` hay `Person`. |
| `property` | Khai báo thuộc tính RDF; đối tượng có thể là literal hoặc IRI, tùy các thuộc tính đi kèm. |
| `content` | Cung cấp giá trị literal độc lập với chữ hiển thị; thường dùng với `property`. |
| `rel` | Khai báo **quan hệ thuận** từ chủ thể hiện tại đến tài nguyên đích, lấy từ `href`, `resource` hoặc cấu trúc lồng nhau. |
| `rev` | Khai báo quan hệ **ngược chiều** so với `rel`; nên dùng khi hiểu rõ mô hình dữ liệu. |
| `prefix` | Khai báo tiền tố như `schema: https://schema.org/` để dùng `schema:author` thay cho IRI đầy đủ. |

Trong ví dụ gốc, `resource` và `typeof` cùng xuất hiện trên `article` để xác định khóa học. Cách khác, có thể đặt `about` để chỉ định chủ thể một cách tường minh:

```html
<article
  vocab="https://schema.org/"
  about="https://example.org/khoa-hoc/html-co-ban"
  typeof="Course">
  <h1 property="name">HTML căn bản</h1>
</article>
```

Ở ngữ cảnh này, cả hai cách đều mô tả khóa học có cùng IRI và kiểu `Course`. Tuy nhiên, không nên coi `about` và `resource` luôn có thể thay thế cho nhau trong mọi tổ hợp lồng phần tử: chúng tham gia những quy tắc xử lý khác nhau của RDFa, đặc biệt khi tạo quan hệ giữa chủ thể và đối tượng.

### Đọc quan hệ bằng `rel`

Một ví dụ tối giản:

```html
<article
  vocab="https://schema.org/"
  about="https://example.org/khoa-hoc/html-co-ban"
  typeof="Course">

  <h2 property="name">HTML căn bản</h2>

  <p>
    Giảng viên:
    <a rel="author" href="https://example.org/nguoi/mai-tran">
      Mai Trần
    </a>
  </p>
</article>
```

Khi đọc, `rel="author"` xác lập vị từ `https://schema.org/author`; `href` cung cấp đối tượng là IRI `https://example.org/nguoi/mai-tran`. Kết quả là **khóa học có tác giả là thực thể giảng viên**. Riêng chữ “Mai Trần” trong liên kết **không tự tạo** bộ ba `schema:name` cho người đó. Nếu muốn khẳng định người này thuộc loại `Person` và có tên “Mai Trần”, cần thêm đánh dấu mô tả thực thể đích hoặc dùng mẫu lồng phù hợp như ở phần trước.

Trong RDFa 1.1, `property` kết hợp với `resource` cũng có thể biểu đạt quan hệ tới tài nguyên, nên không phải mọi liên kết RDF đều cần `rel`. Khi đọc nguồn, hãy xét **cả tập thuộc tính trên phần tử**, đừng suy ý nghĩa chỉ từ tên một thuộc tính.

### `href` HTML và quan hệ RDFa không giống nhau

Một liên kết HTML bình thường:

```html
<a href="/nguoi/mai-tran">Xem hồ sơ Mai Trần</a>
```

cho phép người dùng điều hướng. Nó không tự khẳng định rằng người này là tác giả của khóa học. Thêm RDFa `rel="author"` trong đúng ngữ cảnh chủ thể mới tạo quan hệ dữ liệu tương ứng. Tương tự, `id="khoa-hoc"` chỉ định danh phần tử trong DOM để liên kết fragment/CSS/JavaScript; **nó không mặc nhiên là IRI của thực thể trong đồ thị dữ liệu**.

## 4. Biểu diễn cùng thực thể bằng microdata

**Microdata** cũng gắn thông tin cấu trúc vào HTML, nhưng dùng bộ thuộc tính khác:

- `itemscope`: mở phạm vi của một *item*.
- `itemtype`: cho biết loại item bằng URL của từ vựng, ví dụ `https://schema.org/Course`.
- `itemid`: định danh toàn cục của item khi từ vựng hỗ trợ định danh.
- `itemprop`: khai báo một thuộc tính của item đang được mô tả.
- `itemref`: khi cần, cho phép tham chiếu các thuộc tính nằm ngoài phần tử chứa `itemscope` bằng danh sách `id` HTML.

Dữ liệu khóa học ở phần 1 có thể viết như sau:

```html
<article
  itemscope
  itemtype="https://schema.org/Course"
  itemid="https://example.org/khoa-hoc/html-co-ban">

  <h1 itemprop="name">HTML căn bản</h1>

  <p itemprop="description">
    Học tạo tài liệu HTML có ngữ nghĩa và dễ tiếp cận.
  </p>

  <p>
    Ngôn ngữ:
    <data itemprop="inLanguage" value="vi">Tiếng Việt</data>
  </p>

  <p>
    Giảng viên:
    <span
      itemprop="author"
      itemscope
      itemtype="https://schema.org/Person"
      itemid="https://example.org/nguoi/mai-tran">
      <span itemprop="name">Mai Trần</span>
    </span>
  </p>
</article>
```

Đọc cấu trúc từ ngoài vào trong:

1. `article[itemscope]` tạo item khóa học. `itemtype` nêu loại `Course`, `itemid` nêu định danh của khóa học.
2. `h1[itemprop="name"]` và `p[itemprop="description"]` cung cấp giá trị văn bản cho khóa học.
3. `data[itemprop="inLanguage"]` lấy giá trị máy đọc được từ `value="vi"`, trong khi người dùng vẫn thấy “Tiếng Việt”.
4. `span[itemprop="author"][itemscope]` tạo **item Person lồng trong thuộc tính author của Course**.
5. `itemid` trên item Person cho biết đó là cùng giảng viên có IRI `https://example.org/nguoi/mai-tran`; `span[itemprop="name"]` bên trong thuộc item Person, không phải thuộc item Course.

Với microdata, **`itemscope` quyết định phạm vi thuộc tính**. Nếu quên `itemscope` ở phần tử tác giả, `itemprop="name"` bên trong có thể bị hiểu là thuộc tính của khóa học, làm mất cấu trúc lồng mong muốn.

Lưu ý về `<data>`: trong microdata, HTML `<data value="vi">` biểu diễn giá trị máy đọc được khác với nhãn hiển thị. Không thay bằng `<span itemprop="inLanguage" content="vi">` rồi giả định `content` trên `span` hoạt động giống RDFa; **microdata có quy tắc trích xuất giá trị riêng theo từng phần tử HTML**. `<meta itemprop="inLanguage" content="vi">` cũng là một cách khai báo giá trị không hiển thị, nhưng ví dụ ở đây cố ý giữ nội dung có ích cho người đọc.

## 5. Biểu diễn cùng thực thể bằng JSON-LD

**JSON-LD** (JSON for Linked Data) trình bày dữ liệu liên kết dưới dạng JSON. Trong trang HTML, nó thường được đặt trong:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Course",
  "@id": "https://example.org/khoa-hoc/html-co-ban",
  "name": "HTML căn bản",
  "description": "Học tạo tài liệu HTML có ngữ nghĩa và dễ tiếp cận.",
  "inLanguage": "vi",
  "author": {
    "@type": "Person",
    "@id": "https://example.org/nguoi/mai-tran",
    "name": "Mai Trần"
  }
}
</script>
```

Đoạn JSON này mô tả cùng hai thực thể và cùng quan hệ tác giả:

| Thành phần JSON-LD | Vai trò |
| --- | --- |
| `@context` | Xác định cách diễn giải các thuật ngữ; ở đây dùng từ vựng Schema.org. |
| `@type: "Course"` | Loại của thực thể khóa học. |
| `@id: "https://example.org/khoa-hoc/html-co-ban"` | Định danh IRI của thực thể khóa học. |
| `name`, `description`, `inLanguage` | Các giá trị thuộc tính của khóa học. |
| `author` là một đối tượng JSON | Quan hệ dẫn đến thực thể giảng viên, thay vì chỉ gắn một chuỗi tên. |
| `author.@type: "Person"` | Loại của thực thể tác giả. |
| `author.@id: "https://example.org/nguoi/mai-tran"` | Định danh IRI của tác giả, khớp với RDFa và microdata. |
| `author.name` | Tên của tác giả. |

Thẻ `<script type="application/ld+json">` chứa **khối dữ liệu**, không phải JavaScript để thực thi. Nó không tự tạo giao diện hay thay thế nội dung `<h1>`, `<p>` và liên kết trong `<body>`. Trang vẫn cần HTML có ngữ nghĩa và nội dung hiển thị tương ứng.

Khi áp dụng thực tế, thường đặt JSON-LD trong `<head>` hoặc `<body>` của tài liệu HTML hợp lệ; không cần dùng cả RDFa lẫn microdata chỉ để lặp lại cùng một thông tin. Nếu hệ thống chọn JSON-LD, hãy bảo đảm thông tin trong JSON-LD **đồng bộ với nội dung người dùng nhìn thấy**.

JSON-LD phải là **JSON hợp lệ**: dùng dấu nháy kép cho tên khóa và chuỗi, không viết comment, không để dấu phẩy sau phần tử cuối. Nếu dữ liệu JSON-LD được tạo từ nội dung người dùng nhập trong ứng dụng, phải mã hóa an toàn cho ngữ cảnh thẻ `script`, tránh để chuỗi đầu vào đóng thẻ `</script>` ngoài ý muốn.

## 6. Đối chiếu từng khái niệm qua ba cú pháp

Đây là bảng tham chiếu khi bạn cần **đọc cùng một mô hình dữ liệu** từ ba loại mã nguồn khác nhau.

| Mục tiêu | RDFa trong HTML | Microdata trong HTML | JSON-LD |
| --- | --- | --- | --- |
| Chọn từ vựng | `vocab="https://schema.org/"` hoặc `prefix` | `itemtype="https://schema.org/Course"` cho loại item | `"@context": "https://schema.org"` |
| Khai báo thực thể Course | `typeof="Course"` | `itemscope itemtype="https://schema.org/Course"` | `"@type": "Course"` |
| Gắn định danh Course | `resource="https://example.org/khoa-hoc/html-co-ban"` hoặc `about` trong ngữ cảnh phù hợp | `itemid="https://example.org/khoa-hoc/html-co-ban"` | `"@id": "https://example.org/khoa-hoc/html-co-ban"` |
| Gắn tên khóa học | `<h1 property="name">...` | `<h1 itemprop="name">...` | `"name": "HTML căn bản"` |
| Gắn ngôn ngữ `vi` nhưng hiện “Tiếng Việt” | `<span property="inLanguage" content="vi">Tiếng Việt</span>` | `<data itemprop="inLanguage" value="vi">Tiếng Việt</data>` | `"inLanguage": "vi"` |
| Nối Course tới Person | `property="author"` và `resource=".../mai-tran"`, hoặc `rel="author"` phù hợp | `itemprop="author"` kèm item Person lồng | `"author": { "@id": ".../mai-tran", ... }` |
| Khai báo loại tác giả | `typeof="Person"` trong vùng Person | `itemscope itemtype="https://schema.org/Person"` | `"author": { "@type": "Person" }` |
| Gắn tên tác giả | `property="name"` khi ngữ cảnh là Person | `itemprop="name"` trong item Person | `"author": { "name": "Mai Trần" }` |

Ba cú pháp có **mô hình xử lý và biểu diễn riêng**, nhưng ở đây cùng truyền đạt dữ kiện về khóa học và giảng viên. Cụm “cùng thực thể” trước hết được kiểm tra bằng **định danh**, sau đó là **loại, thuộc tính và đích quan hệ**. Chỉ thấy tên “HTML căn bản” hoặc “Mai Trần” giống nhau là chưa đủ để kết luận hai đoạn dữ liệu mô tả cùng thực thể.

### Giữ ổn định IRI khi đối chiếu

Một số cặp chuỗi có thể trông gần giống nhưng là **IRI khác nhau**:

```text
https://example.org/khoa-hoc/html-co-ban
https://example.org/khoa-hoc/html-co-ban/

https://example.org/nguoi/mai-tran
http://example.org/nguoi/mai-tran
```

Dấu `/` cuối đường dẫn, giao thức `http` và `https`, cùng các phần fragment như `#person` đều có thể làm định danh khác đi. Đường dẫn tương đối trong RDFa hoặc JSON-LD phải được giải quyết theo cơ sở URI thích hợp; nếu muốn so sánh đơn giản giữa các trang, nên dùng IRI tuyệt đối nhất quán.

Trong JSON-LD, `@id` chỉ định node; nếu bỏ `@id` ở Person, đối tượng tác giả thường được biểu diễn bằng **blank node** (node chưa có IRI toàn cục). Với microdata, nếu bỏ `itemid`, item vẫn có thể tồn tại nhưng không còn định danh toàn cục rõ ràng. Trong RDFa, khi không chỉ định chủ thể/đối tượng phù hợp, trình xử lý có thể tạo node không tên hoặc suy theo ngữ cảnh tài liệu. Đó là lý do việc khớp định danh phải được kiểm tra trực tiếp.

### “Tương đương ý nghĩa” không luôn đồng nghĩa byte-for-byte

Một bộ trích xuất RDFa có thể gắn **nhãn ngôn ngữ** cho literal theo `lang` kế thừa của tài liệu HTML; JSON-LD có cơ chế khai báo ngôn ngữ bằng `@language`; microdata có mô hình trích xuất item/value riêng. Khi cần so sánh đồ thị RDF ở mức kỹ thuật, hãy xét cả **IRI, kiểu dữ liệu, nhãn ngôn ngữ, chuẩn hóa URL và cách chuyển đổi dữ liệu**. Ví dụ ở bài này chủ yếu đối chiếu các phát biểu nghiệp vụ và định danh của hai thực thể, không khẳng định ba biểu diễn sẽ có mọi chi tiết RDF giống hệt nhau trong mọi bộ xử lý.

## 7. Cách đọc và kiểm tra một đoạn RDFa chưa quen

Khi gặp trang HTML có nhiều thuộc tính RDFa, đừng đọc chúng như các thuộc tính CSS. Hãy đi theo trình tự sau:

1. **Xác định từ vựng:** tìm `vocab` hoặc `prefix`. Nếu thiếu, tên ngắn có thể được giải thích theo ngữ cảnh RDFa khác hoặc không có ý nghĩa như bạn giả định.
2. **Xác định chủ thể hiện tại:** nhìn `about`, `resource`, `typeof` và phần tử cha. Chú ý khi phần tử con chuyển sang mô tả thực thể khác.
3. **Đọc vị từ:** `property` hoặc `rel` cho biết thuộc tính/quan hệ. Mở rộng tên ngắn `author` thành `https://schema.org/author` khi cần kiểm tra.
4. **Đọc đối tượng:** nếu là nội dung chữ hoặc `content` thì thường là literal; nếu có `resource`, `href` và ngữ cảnh phù hợp thì có thể là IRI.
5. **Theo dấu quan hệ lồng:** khi thấy `author` trỏ đến Person, mọi `name` bên trong vùng Person cần được gắn cho người đó.
6. **Ghi lại bộ ba dự kiến:** liệt kê các phát biểu có chủ thể, vị từ và đối tượng rõ ràng.
7. **Đối chiếu với microdata/JSON-LD:** so sánh định danh và dữ kiện chứ không chỉ tìm cùng tên thuộc tính trong chuỗi mã.

Ví dụ kiểm tra riêng một quan hệ:

```html
<div
  vocab="https://schema.org/"
  about="https://example.org/khoa-hoc/html-co-ban">
  <a rel="author" href="https://example.org/nguoi/mai-tran">
    Xem giảng viên
  </a>
</div>
```

Khi viết lại theo dạng bộ ba:

```text
<https://example.org/khoa-hoc/html-co-ban>
    <https://schema.org/author>
    <https://example.org/nguoi/mai-tran>
```

Đoạn này cho biết **quan hệ tác giả**, nhưng chưa khai báo kiểu Person hay tên của giảng viên. Để tạo thêm phát biểu `Person name "Mai Trần"`, phải có đánh dấu mô tả thực thể Person ở đâu đó.

## 8. Các lỗi hay gặp và hướng sửa

| Dấu hiệu | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Cùng nhãn khóa học nhưng RDFa và JSON-LD có `@id`/IRI khác nhau | Hai nguồn có thể đang mô tả hai node khác nhau. | Dùng một định danh chuẩn ổn định cho cùng thực thể. |
| Trong RDFa, `property="name"` của Person nằm ngoài ngữ cảnh Person | Tên giảng viên có thể bị gắn nhầm sang khóa học. | Xem lại phần tử bao và ngữ cảnh `resource`/`typeof`. |
| RDFa dùng `rel="author"` nhưng chỉ có chữ “Mai Trần”, không có IRI đích | Không xác định rõ đối tượng của quan hệ, hoặc phụ thuộc xử lý lồng phức tạp. | Dùng `href`/`resource` rõ ràng và xác minh đồ thị được trích xuất. |
| Microdata có `itemprop="author"` nhưng quên `itemscope` cho Person | Quan hệ tác giả có thể trở thành chuỗi chữ thay vì một item Person. | Bổ sung `itemscope`, `itemtype`, `itemid` phù hợp. |
| Đặt `itemid` nhưng không khai báo `itemscope` hoặc `itemtype` hợp lệ | Không có item định danh như dự kiến. | Khai báo bộ thuộc tính microdata đúng phạm vi và từ vựng hỗ trợ. |
| JSON-LD có `"author": "Mai Trần"` nhưng muốn nối đến hồ sơ Person | Giá trị là một chuỗi tên, không phải node Person có định danh. | Dùng đối tượng `author` với `@type`, `@id`, `name`. |
| RDFa có `content="vi"` còn microdata dùng `content` trên `span` | Nhầm lẫn cơ chế lấy giá trị của hai cú pháp. | Với microdata, dùng `<data value="vi">` hoặc `<meta content="vi">` theo quy tắc của microdata. |
| JSON-LD mô tả khóa học “A”, giao diện hiển thị khóa học “B” | Dữ liệu máy đọc được bị lệch thông tin người dùng thấy. | Sinh nội dung hiển thị và dữ liệu cấu trúc từ cùng nguồn dữ liệu đáng tin cậy. |
| Đánh dấu đúng Schema.org rồi cho rằng chắc chắn có rich result | Cú pháp hợp lệ không đồng nghĩa đủ điều kiện cho mọi tính năng tìm kiếm. | Kiểm tra yêu cầu cụ thể của hệ thống tiêu thụ dữ liệu, không hứa hẹn hiệu quả SEO. |

Một công cụ kiểm tra RDFa có thể trích xuất các **RDF triples**; trình kiểm tra Schema.org có thể giúp nhận biết kiểu/thuộc tính ở mức từ vựng; bộ kiểm tra tính năng tìm kiếm của từng nền tảng còn áp dụng **quy tắc riêng**. Không nên chỉ xem trang hiển thị đúng trong trình duyệt rồi kết luận đánh dấu cấu trúc đã chính xác.

## 9. Quan hệ với DOM, ngữ nghĩa HTML và khả năng sử dụng khi tải lỗi

RDFa và microdata nằm trên các phần tử HTML thực. Những phần tử này vẫn phải được chọn theo **ý nghĩa nội dung**:

- `<article>` dùng cho nội dung độc lập về khóa học, `<h1>` cho tiêu đề chính, `<p>` cho mô tả, `<a href>` cho liên kết người dùng có thể mở.
- Thuộc tính RDFa như `property` hoặc `typeof` không làm một `<span>` tự trở thành liên kết hoặc nút.
- `itemprop` không thay thế nhãn biểu mẫu, văn bản thay thế cho ảnh, tên liên kết hay thứ tự đọc logic.
- JSON-LD không được hiển thị thành nội dung chính; nếu chỉ có khối `script` mà không có thông tin trong `body`, người dùng sẽ không có trang có nghĩa để đọc.

Trình duyệt phân tích HTML thành DOM theo các thẻ và nội dung; CSS quyết định bố cục; script có thể bổ sung tương tác. Một trình xử lý structured data đọc RDFa/microdata từ đánh dấu HTML hoặc đọc JSON-LD từ khối dữ liệu tương ứng. Các luồng xử lý này có liên hệ nhưng không thay thế nhau: **có dữ liệu cấu trúc đúng không đảm bảo giao diện dễ tiếp cận**, và một giao diện đẹp không đảm bảo metadata mô tả đúng thực thể.

Nếu CSS chưa tải, trang vẫn nên có tiêu đề, mô tả và liên kết giảng viên theo thứ tự hợp lý. Nếu JavaScript không chạy, nội dung cốt lõi và liên kết vẫn nên có sẵn trong HTML do máy chủ trả về khi có thể. Với trang sinh nội dung động, cần xác nhận cách hệ thống tiêu thụ dữ liệu thu thập HTML sau hay trước khi chạy JavaScript; không giả định mọi công cụ sẽ thực thi script giống trình duyệt của người dùng.

## 10. Bài tập thực hành

### Bài 1: Đọc quan hệ RDFa

Cho đoạn mã:

```html
<section
  vocab="https://schema.org/"
  about="https://example.org/bai-viet/a"
  typeof="Article">
  <h2 property="headline">Giới thiệu HTML</h2>
  <a rel="author" href="https://example.org/nguoi/binh">
    Tác giả
  </a>
</section>
```

Hãy xác định:

1. IRI của chủ thể và loại thực thể.
2. Vị từ và literal được tạo từ `headline`.
3. Đối tượng của quan hệ `author` là chuỗi “Tác giả” hay IRI nào?
4. Đoạn mã đã cung cấp tên và kiểu `Person` của tác giả chưa?

### Bài 2: Chuyển từ RDFa sang microdata

Dùng dữ kiện:

```text
Khóa học: "CSS căn bản"
ID: https://example.org/khoa-hoc/css
Loại: Course
Giảng viên: "Bình Lê"
ID giảng viên: https://example.org/nguoi/binh
Loại giảng viên: Person
Quan hệ: author
```

Viết một khối microdata với `itemscope`, `itemtype`, `itemid` cho khóa học, và một item Person lồng vào `itemprop="author"`. Giữ tên khóa học trong tiêu đề HTML có nghĩa.

### Bài 3: Đối chiếu với JSON-LD

Giả sử JSON-LD mô tả:

```json
{
  "@context": "https://schema.org",
  "@type": "Course",
  "@id": "https://example.org/khoa-hoc/html-co-ban",
  "name": "HTML căn bản",
  "author": {
    "@type": "Person",
    "@id": "https://example.org/nguoi/mai-tran",
    "name": "Mai Trần"
  }
}
```

Một bản RDFa khác lại sử dụng `resource="https://example.org/nguoi/mai-tran/"` cho tác giả. Hãy giải thích vì sao chỉ nhìn tên “Mai Trần” giống nhau là chưa đủ để khẳng định hai thực thể tác giả có cùng định danh, và đề xuất cách sửa.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Chủ thể là `https://example.org/bai-viet/a`, loại `https://schema.org/Article`. `headline` có giá trị literal “Giới thiệu HTML”. Quan hệ `author` có đối tượng IRI `https://example.org/nguoi/binh`; chữ “Tác giả” chỉ là nhãn liên kết trên trang. Chưa có khai báo `Person` hay tên riêng của người đó.

**Bài 2:** Một lời giải:

```html
<article itemscope
         itemtype="https://schema.org/Course"
         itemid="https://example.org/khoa-hoc/css">
  <h1 itemprop="name">CSS căn bản</h1>
  <p>
    Giảng viên:
    <span itemprop="author" itemscope
          itemtype="https://schema.org/Person"
          itemid="https://example.org/nguoi/binh">
      <span itemprop="name">Bình Lê</span>
    </span>
  </p>
</article>
```

**Bài 3:** `https://example.org/nguoi/mai-tran` và `https://example.org/nguoi/mai-tran/` là **hai IRI khác nhau** do dấu gạch chéo ở cuối. Chúng có thể cùng trỏ đến nội dung người dùng tương tự trong một số hệ thống URL, nhưng dữ liệu liên kết không nên tự giả định chúng là một thực thể. Hãy chọn một IRI chuẩn và sử dụng thống nhất trong RDFa, microdata, JSON-LD; nếu có hai IRI lịch sử, cần cơ chế khẳng định/tái hướng định danh rõ ràng thay vì âm thầm ghép dựa trên tên.

</details>

## Tài liệu tham khảo

- [W3C — RDFa 1.1 Primer](https://www.w3.org/TR/rdfa-primer/): giải thích `vocab`, `resource`, `typeof`, `property`, `rel` và cách trích xuất các phát biểu RDF.
- [W3C — HTML+RDFa 1.1](https://www.w3.org/TR/html-rdfa/): cách dùng thuộc tính RDFa trong HTML.
- [MDN — Using microdata in HTML](https://developer.mozilla.org/en-US/docs/Web/HTML/Guides/Microdata): cú pháp và quy tắc phạm vi item trong microdata.
- [W3C — JSON-LD 1.1](https://www.w3.org/TR/json-ld11/): `@context`, `@id`, `@type`, node và quan hệ trong dữ liệu liên kết.

## Ghi nhớ

Để đối chiếu một thực thể giữa RDFa, microdata và JSON-LD, hãy bắt đầu từ **định danh và loại thực thể**, sau đó lần theo từng thuộc tính. Trong RDFa, `property` có thể biểu diễn literal hoặc quan hệ đến tài nguyên, còn `rel` diễn đạt quan hệ dẫn đến IRI đích. Microdata dùng `itemscope` để phân ranh item và `itemprop` để nối thuộc tính; JSON-LD dùng `@id`, `@type` và đối tượng JSON có cấu trúc. Cả ba có thể mô tả cùng khóa học và cùng giảng viên, miễn là **IRI, thuộc tính và quan hệ được diễn đạt nhất quán**. Phần HTML có ngữ nghĩa và nội dung cho người đọc vẫn cần được xây dựng đúng, độc lập với lựa chọn cú pháp metadata.
