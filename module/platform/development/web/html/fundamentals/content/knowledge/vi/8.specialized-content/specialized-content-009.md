# `ruby`, `bdi`, `bdo` và nội dung có yêu cầu ngôn ngữ đặc biệt

Trong chương **Nội dung chuyên biệt** của **WEB_HTML**, không phải mọi đoạn văn đều chỉ có tiếng Việt đọc từ trái sang phải. Trang học ngoại ngữ có thể cần ghi cách đọc trên chữ Hán; diễn đàn có tên người dùng bằng tiếng Ả Rập hoặc tiếng Do Thái; tài liệu lưu trữ đôi khi phải tái hiện một cách hiển thị ký tự đặc biệt. HTML có các phần tử chuyên biệt để mô tả những trường hợp này: `<ruby>` cho chú thích ngắn đặt cạnh chữ, `<bdi>` cho nội dung cần **cách ly hướng chữ**, và `<bdo>` cho trường hợp cần **ép hướng hiển thị**.

Mục tiêu không phải chỉ “làm chữ trông đúng” bằng CSS. Một cấu trúc HTML có ngữ nghĩa rõ ràng giúp trình duyệt phân tích tài liệu, tạo DOM và hỗ trợ người đọc ngay cả khi một phần CSS, JavaScript hoặc tài nguyên mạng chưa tải xong. Với nội dung đa ngôn ngữ, cần phối hợp đúng các phần tử này với `lang` và `dir` để nội dung hiển thị, đọc và sao chép đáng tin cậy hơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Tạo chú âm (*ruby annotation*) bằng `<ruby>`, `<rt>` và `<rp>`.
- Phân biệt **ngôn ngữ** (`lang`) với **hướng văn bản** (`dir`).
- Dùng `<bdi>` để cách ly tên hoặc nội dung chưa biết trước hướng viết trong một câu hỗn hợp trái/phải.
- Dùng `<bdo dir="ltr|rtl">` khi thật sự cần ghi đè thuật toán hiển thị hai chiều.
- Tránh các lỗi như dùng CSS để thay cho khai báo hướng ở nội dung, đảo thứ tự ký tự bằng JavaScript, hoặc sử dụng `<bdo>` thay cho cách xử lý văn bản hai chiều bình thường.
- Kiểm tra DOM, cách hiển thị, khả năng truy cập và phương án dự phòng trong trường hợp trình duyệt hỗ trợ khác nhau.

## 2. Hai vấn đề độc lập: cách đọc và hướng chữ

Ba phần tử trong bài giải quyết **hai nhóm vấn đề khác nhau**:

| Nhu cầu | Công cụ HTML | Tác dụng |
|---|---|---|
| Hiện cách đọc hoặc chú thích ngắn cạnh ký tự | `<ruby>` cùng `<rt>` và khi cần `<rp>` | Gắn chú âm với phần chữ gốc, thường gặp trong văn bản Đông Á. |
| Đặt một đoạn chưa biết hướng viết trong câu đang có hướng khác | `<bdi>` | Cách ly việc xử lý hướng của đoạn đó khỏi nội dung xung quanh. |
| Cố ý ép các ký tự hiển thị theo hướng trái→phải hoặc phải→trái | `<bdo dir="ltr">` hoặc `<bdo dir="rtl">` | Ghi đè cách xác định hướng của thuật toán hai chiều cho đoạn được bao. |
| Cho biết ngôn ngữ để trình duyệt/công nghệ hỗ trợ xử lý phù hợp | Thuộc tính `lang` | Khai báo ngôn ngữ của phần tử hoặc đoạn văn bản. |
| Cho biết hướng cơ sở của một phần tử hoặc đoạn văn | Thuộc tính `dir` | Khai báo hướng `ltr`, `rtl` hoặc để trình duyệt tự xác định bằng `auto`. |

Ví dụ, tiếng Nhật có thể cần **chú âm** dù phần chữ chính không có vấn đề về hướng phải→trái. Trong khi đó, tên tiếng Ả Rập cần xử lý **hướng viết** dù không cần chú âm. `<ruby>` không tự đổi hướng văn bản; `<bdi>` và `<bdo>` cũng không tự dịch hoặc phiên âm từ ngữ.

## 3. `<ruby>`: gắn chú âm với chữ gốc

### 3.1. Vai trò của `<ruby>`, `<rt>` và `<rp>`

*Ruby annotation* là phần chữ nhỏ đặt gần văn bản chính để giải thích cách đọc hoặc đưa một chú thích ngắn. Ví dụ phổ biến là **furigana** (kana nhỏ chỉ cách đọc kanji trong tiếng Nhật) và **pinyin** đi kèm chữ Hán trong tài liệu tiếng Trung.

- `<ruby>`: nhóm văn bản gốc với các thành phần chú âm tương ứng.
- `<rt>` (*ruby text*): chứa nội dung chú âm.
- `<rp>` (*ruby parentheses*): chứa dấu ngoặc hoặc ký tự dự phòng dành cho môi trường không trình bày được ruby theo kiểu chuyên biệt.

Một ví dụ ngắn bằng tiếng Nhật:

```html
<p>
  Từ tiếng Nhật:
  <ruby lang="ja">漢字<rp>(</rp><rt>かんじ</rt><rp>)</rp></ruby>.
</p>
```

Trong trình duyệt có hỗ trợ ruby, `かんじ` thường xuất hiện bằng chữ nhỏ ở gần/trên `漢字` và nội dung trong `<rp>` được ẩn khỏi cách trình bày thông thường. Nếu môi trường không hỗ trợ cách bố trí ruby, dấu ngoặc có thể giúp phần đọc dự phòng có dạng gần như `漢字(かんじ)`, dễ hiểu hơn khi nội dung đứng liền nhau. **Vị trí và cách đọc thực tế** có thể thay đổi theo trình duyệt, font và công nghệ hỗ trợ.

Không bắt buộc phải có `<rp>` trong mọi trường hợp. Với mục tiêu tương thích và dễ hiểu, nên cân nhắc thêm chúng quanh `<rt>` khi thiết kế nội dung giáo dục.

### 3.2. Chú âm cho từng ký tự

Có thể gắn cách đọc riêng cho các ký tự:

```html
<p lang="ja">
  <ruby>
    漢<rp>(</rp><rt>かん</rt><rp>)</rp>
    字<rp>(</rp><rt>じ</rt><rp>)</rp>
  </ruby>
</p>
```

Ví dụ này có hai đơn vị chú âm: `漢` được đọc `かん`, `字` được đọc `じ`. Nếu mục đích chỉ là chú giải cách đọc cả cụm, cách viết với một `<rt>` cho toàn từ ở mục trước sẽ gọn hơn. Chọn cấu trúc theo **quan hệ giữa phần chữ và chú âm**, không chỉ theo mong muốn canh lề.

Một ví dụ tiếng Trung:

```html
<p>
  Từ tiếng Trung:
  <ruby lang="zh-Hans">汉字<rp>(</rp><rt>hànzì</rt><rp>)</rp></ruby>.
</p>
```

Giá trị `lang="zh-Hans"` thể hiện tiếng Trung chữ giản thể cho văn bản được bao; nó **không tự tạo** pinyin, không dịch nghĩa và không thay đổi nội dung `<rt>`. Khi chú âm dùng một hệ ngôn ngữ khác với phần chữ gốc, có thể cân nhắc khai báo `lang` riêng cho `<rt>` nếu cần để công nghệ hỗ trợ phát âm phù hợp.

### 3.3. `<ruby>` không thay thế nội dung giải thích

Chú âm ngắn hữu ích khi người đọc cần kết nối trực tiếp giữa chữ gốc và cách đọc. Với **định nghĩa dài**, bản dịch cả câu hoặc giải thích nhiều đoạn, hãy dùng văn bản bình thường, danh sách mô tả hoặc các phần nội dung phù hợp.

```html
<p>
  <ruby lang="ja">山<rp>(</rp><rt>やま</rt><rp>)</rp></ruby>
  có nghĩa là “núi” trong ví dụ này.
</p>
```

Phần `<rt>` chứa cách đọc; câu văn ngoài `<ruby>` chứa **nghĩa**. Hai thông tin không nên bị nhập làm một nếu người học cần phân biệt phát âm với dịch nghĩa.

### 3.4. Hình thức là việc của CSS

Bạn có thể điều chỉnh vị trí chú âm khi cần, nhưng vẫn giữ `<ruby>` và `<rt>` trong HTML:

```css
ruby {
  ruby-position: over;
}
rt {
  font-size: 0.65em;
}
```

Thuộc tính CSS `ruby-position` hỗ trợ kiểm soát vị trí trình bày ruby ở môi trường có hỗ trợ. Mức độ hỗ trợ và kết quả bố cục có thể khác nhau. Nếu CSS không áp dụng, **nội dung văn bản gốc và chú âm vẫn còn trong DOM**. Đừng dùng các phần tử `<span>` được đặt tuyệt đối bằng CSS để thay thế hoàn toàn quan hệ ngữ nghĩa giữa chữ và chú âm.

## 4. `lang` và `dir`: khác nhau từ gốc

Đây là hai thuộc tính toàn cục nhưng giải quyết hai câu hỏi khác nhau:

- `lang`: **Đây là ngôn ngữ gì?** Ví dụ `vi`, `en`, `ja`, `ar`, `he`.
- `dir`: **Hướng cơ sở để hiển thị văn bản là gì?** `ltr` (trái sang phải), `rtl` (phải sang trái), hoặc `auto` (tự tìm theo nội dung).

Ví dụ một trang tiếng Việt có một đoạn tiếng Ả Rập:

```html
<!DOCTYPE html>
<html lang="vi" dir="ltr">
<head>
  <meta charset="utf-8">
  <title>Ví dụ nội dung nhiều ngôn ngữ</title>
</head>
<body>
  <main>
    <h1>Chào hỏi</h1>
    <p>Tiếng Việt: Xin chào.</p>
    <p lang="ar" dir="rtl">مرحبا</p>
  </main>
</body>
</html>
```

Trang có ngôn ngữ chính `vi` và hướng cơ sở `ltr`. Đoạn tiếng Ả Rập có `lang="ar"` và `dir="rtl"` để chỉ rõ cả ngôn ngữ lẫn hướng. **Chỉ khai báo `lang="ar"` không đồng nghĩa đã đặt `dir="rtl"`**. Trình duyệt vẫn áp dụng thuật toán hai chiều của Unicode cho các ký tự, nhưng việc chỉ rõ hướng cơ sở giúp dấu câu, số và bố cục văn bản được diễn giải đúng bối cảnh.

### Vì sao một dòng có thể chứa hai hướng?

Một câu tiếng Việt có thể xen chữ Ả Rập, chữ Do Thái, chữ Latin và các con số. Theo thuật toán hai chiều của Unicode (*Unicode Bidirectional Algorithm*), trình duyệt cố gắng sắp xếp thứ tự hiển thị theo đặc tính hướng của từng ký tự. Dấu hai chấm, ngoặc, dấu gạch ngang và số thường gây khó dự đoán hơn vì không phải ký tự nào cũng có hướng mạnh như chữ cái.

Quan trọng: **Thứ tự ký tự trong mã nguồn/DOM khác với thứ tự chữ người đọc nhìn thấy trên màn hình**. Thay đổi `dir` hoặc sử dụng `<bdi>`/`<bdo>` không có nghĩa phải đảo chuỗi dữ liệu đã lưu.

## 5. `<bdi>`: cách ly đoạn có hướng không biết trước

`<bdi>` viết tắt của *bidirectional isolation*. Phần tử này **cách ly** đoạn văn bản khỏi nội dung xung quanh để hướng viết của nó không ảnh hưởng ngoài ý muốn đến cách bố trí các dấu câu hoặc phần văn bản bên ngoài.

Trường hợp điển hình: một website tiếng Việt hiển thị **tên người dùng được nhập từ nhiều nơi**, có thể bằng chữ Latin, tiếng Ả Rập hoặc tiếng Do Thái. Tại thời điểm lập trình, ta không biết mỗi tên dùng hướng nào.

```html
<ul>
  <li>Người gửi: <bdi>An</bdi> — 3 bài viết</li>
  <li>Người gửi: <bdi>سارة</bdi> — 5 bài viết</li>
  <li>Người gửi: <bdi>דני</bdi> — 2 bài viết</li>
</ul>
```

Các tên trong `<bdi>` được xử lý như **các đoạn hướng độc lập**. Mặc định, `<bdi>` có hành vi hướng tương đương `dir="auto"`: hướng cơ sở được suy ra từ nội dung, chủ yếu theo ký tự có hướng mạnh xuất hiện đầu tiên. Bạn cũng có thể viết tường minh:

```html
<p>Tác giả: <bdi dir="auto">سارة</bdi> (đã xác minh)</p>
```

Khi hướng của dữ liệu **đã biết chắc**, phần tử tương ứng cũng có thể dùng `dir="rtl"` hoặc `dir="ltr"`. Nhưng khi xử lý tên nhập từ nhiều nguồn, `<bdi>` không chỉ là cách chọn hướng tự động: **đặc tính cách ly** mới là lý do quan trọng để dùng nó cho một đoạn nội dòng độc lập.

### 5.1. Khi nào dùng `<bdi>` thay vì chỉ dùng `dir="auto"`?

| Tình huống | Cách chọn |
|---|---|
| Cả đoạn văn tiếng Ả Rập đã biết ngôn ngữ và hướng | `<p lang="ar" dir="rtl">...`. |
| Một dòng nội dung tự do mà hướng của cả dòng chưa biết | Có thể dùng `dir="auto"` trên phần tử chứa dòng. |
| Một tên người dùng không biết hướng, xen giữa lời văn tiếng Việt | Bao **chính tên đó** trong `<bdi>`. |
| Một đoạn chỉ cần làm đẹp bằng cách căn phải | Dùng CSS căn lề thích hợp; căn lề không tương đương hướng văn bản. |

`<bdi>` **không chuyển văn bản thành tiếng Ả Rập/Do Thái**, không đổi ngôn ngữ được khai báo và không bảo đảm mọi tên đều có cách hiển thị tối ưu nếu chứa ký tự điều khiển hai chiều phức tạp. Với tên người dùng, cần tiếp tục xử lý dữ liệu đầu vào an toàn.

### 5.2. Ví dụ thêm tên động bằng JavaScript

Với một danh sách tên trả về từ ứng dụng, hãy dùng `textContent` để đưa dữ liệu người dùng vào DOM và bao tên trong `<bdi>`:

```html
<ul id="thanh-vien"></ul>

<script>
  const usernames = ["An", "سارة", "דני"];
  const list = document.getElementById("thanh-vien");

  for (const username of usernames) {
    const item = document.createElement("li");
    const name = document.createElement("bdi");
    name.textContent = username;

    item.append("Thành viên: ", name, " — đang hoạt động");
    list.append(item);
  }
</script>
```

`textContent` giúp đưa tên vào như **văn bản** thay vì diễn giải tên đó như HTML. `<bdi>` chỉ xử lý hướng hiển thị, **không phải cơ chế chống chèn HTML**. Trong ứng dụng thực, nội dung chủ chốt nên có sẵn từ server hoặc có HTML dự phòng khi JavaScript không chạy; ví dụ script này chỉ minh họa cách thêm các tên động.

## 6. `<bdo>`: cố ý ghi đè hướng hiển thị

`<bdo>` viết tắt của *bidirectional override*. Khác với `<bdi>`, nó không chỉ cách ly một đoạn chưa biết hướng: `<bdo>` **buộc các ký tự trong đoạn được xử lý theo hướng chỉ định**, ghi đè hành vi xác định hướng thông thường của thuật toán hai chiều.

Với `<bdo>`, phải chỉ rõ `dir="ltr"` hoặc `dir="rtl"` theo ý định sử dụng:

```html
<p>Chuỗi bình thường: ABC</p>
<p>Minh họa ghi đè: <bdo dir="rtl">ABC</bdo></p>
```

Ví dụ cố ý yêu cầu các chữ Latin `ABC` hiển thị theo hướng phải sang trái. Điều này **không dịch**, **không sửa chuỗi trong DOM** và cũng không phải cách triển khai thông thường cho văn bản tiếng Ả Rập. Tùy kiểu nội dung và ngữ cảnh, kết quả có thể khác về cách đặt dấu câu; hãy kiểm tra bằng trình duyệt.

### 6.1. Dùng `<bdo>` khi nào?

- Cần **tái hiện chính xác** một đoạn văn bản trong ví dụ học về hướng ký tự.
- Có yêu cầu **định dạng đặc biệt có chủ ý** mà thuật toán hai chiều mặc định không đáp ứng.
- Phải hiển thị một đoạn theo hướng chỉ định để so sánh hành vi, trong phạm vi nhỏ và được kiểm thử kỹ.

Không nên dùng `<bdo dir="rtl">` cho mọi đoạn tiếng Ả Rập. Đối với văn bản tiếng Ả Rập bình thường, thường chỉ cần `lang="ar"` và `dir="rtl"` trên phần tử chứa văn bản. `<bdo>` có thể khiến đoạn hỗn hợp chữ và số trở nên khó đọc nếu áp dụng không đúng.

### 6.2. `<bdi>`, `<bdo>` và `dir` không hoán đổi được

| Công cụ | Hướng xử lý | Tình huống đúng điển hình |
|---|---|---|
| `dir="rtl"` trên `<p>` | Đặt **hướng cơ sở** của đoạn; các ký tự vẫn chịu thuật toán hai chiều bình thường. | Đoạn văn tiếng Ả Rập/Do Thái đã biết hướng. |
| `dir="auto"` trên một phần tử | Tự xác định hướng cơ sở từ văn bản của phần tử. | Nội dung cả đoạn được nhập từ nguồn chưa biết hướng. |
| `<bdi>` | **Cách ly** một đoạn khỏi văn bản bao quanh; mặc định tự xác định hướng. | Tên người dùng đa ngôn ngữ nằm giữa một câu. |
| `<bdo dir="rtl">` | **Ghi đè** hướng hiển thị ký tự của đoạn. | Thí nghiệm hoặc yêu cầu hiển thị chuyên biệt có chủ ý. |

## 7. Ví dụ hoàn chỉnh: trang giới thiệu từ vựng có thành viên đa ngôn ngữ

Trang sau kết hợp **chú âm tiếng Nhật**, **tên người dùng cần cách ly** và **một minh họa ghi đè hướng**. Ví dụ không cần ảnh hoặc JavaScript để trình bày nội dung chính.

```html
<!DOCTYPE html>
<html lang="vi" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Từ vựng và thành viên đa ngôn ngữ</title>
  <style>
    ruby { ruby-position: over; }
    rt { font-size: 0.7em; }
  </style>
</head>
<body>
  <header>
    <h1>Góc học từ vựng</h1>
  </header>

  <main>
    <article aria-labelledby="tu-moi">
      <h2 id="tu-moi">Từ mới</h2>
      <p>
        <ruby lang="ja">日本語<rp>(</rp><rt>にほんご</rt><rp>)</rp></ruby>
        là một cách viết “tiếng Nhật”.
      </p>
      <p>
        Phần trên từ gốc là chú âm, giúp người mới học
        kết nối chữ viết với cách đọc.
      </p>
    </article>

    <section aria-labelledby="thanh-vien">
      <h2 id="thanh-vien">Thành viên đóng góp</h2>
      <ul>
        <li>Người đóng góp: <bdi>Lan</bdi> — 4 từ</li>
        <li>Người đóng góp: <bdi>سارة</bdi> — 3 từ</li>
        <li>Người đóng góp: <bdi>דני</bdi> — 2 từ</li>
      </ul>
    </section>

    <aside aria-labelledby="thi-nghiem">
      <h2 id="thi-nghiem">Thí nghiệm hướng ký tự</h2>
      <p>Thứ tự thông thường: ABC.</p>
      <p>Ghi đè có chủ đích: <bdo dir="rtl">ABC</bdo>.</p>
    </aside>

    <p>
      <a href="/hoc-tieng-nhat">Xem thêm bài học tiếng Nhật</a>
    </p>
  </main>
</body>
</html>
```

Trong ví dụ:

1. `<html lang="vi" dir="ltr">` mô tả ngôn ngữ chính và hướng cơ sở của tài liệu.
2. `<ruby lang="ja">` chứa từ Nhật và cách đọc; `<rp>` hỗ trợ biểu diễn dự phòng trong môi trường không bố trí ruby.
3. Tên thành viên được bọc bằng `<bdi>`, vì hướng của từng tên không được giả định trước.
4. `<bdo dir="rtl">` chỉ dùng trong **phần minh họa chuyên biệt**. Nội dung bình thường không cần bị ép hướng.
5. `<article>`, `<section>`, `<aside>`, các heading và đường dẫn `<a href>` giữ cấu trúc rõ ràng ngay cả khi CSS không tải được. URL ví dụ cần được thay bằng đường dẫn thực nếu triển khai website.

## 8. Khả năng tiếp cận và tải tài nguyên

### 8.1. Khai báo đúng ngôn ngữ

`lang` trên toàn trang hỗ trợ công cụ xử lý tiếng Việt, còn `lang` trên đoạn khác ngôn ngữ giúp trình đọc màn hình **có cơ sở** lựa chọn cách phát âm phù hợp. Tuy nhiên, cách đọc chú âm ruby, ngôn ngữ trộn lẫn và ký tự hai chiều phụ thuộc vào trình duyệt, công nghệ hỗ trợ, cấu hình giọng đọc và font. Không nên giả định mọi trình đọc màn hình sẽ công bố cả chữ gốc lẫn chú âm theo cùng một thứ tự.

Nếu chú âm là kiến thức bắt buộc, hãy **bổ sung lời giải thích bằng văn bản**, nhất là trong bài giảng:

```html
<p>
  <ruby lang="ja">水<rp>(</rp><rt>みず</rt><rp>)</rp></ruby>
  có cách đọc “mizu”, nghĩa là “nước”.
</p>
```

Người dùng có thể hiểu cách đọc và ý nghĩa dù vị trí chú âm nhỏ không hiển thị như mong đợi.

### 8.2. Đừng dùng hướng chữ để thay cho thứ tự dữ liệu

Khi thu thập hoặc lưu trữ tên đa ngôn ngữ, **giữ nguyên chuỗi Unicode**. Đừng tự đảo các ký tự bằng JavaScript để “sửa” giao diện. Điều đó có thể làm sai tên khi sao chép, tìm kiếm hoặc gửi đến hệ thống khác. Hãy khai báo `dir` hoặc dùng `<bdi>` đúng ngữ cảnh để trình duyệt xử lý cách hiển thị.

### 8.3. Kiểm tra cả trạng thái không có CSS và JavaScript

- Tắt CSS để xác nhận chữ gốc và phần chú âm vẫn có mặt, tên người dùng và nội dung giải thích vẫn đọc được. Cách trình bày ruby mặc định có thể khác nhau giữa các trình duyệt.
- Tắt JavaScript để kiểm tra nội dung cốt lõi vẫn xuất hiện. Nếu tên do script thêm vào, trang cần thiết kế dữ liệu và phương án dự phòng phù hợp; HTML không tự tạo danh sách khi script bị tắt.
- Kiểm tra font có hỗ trợ ký tự Nhật, Trung, Ả Rập và Do Thái. Font thiếu ký tự có thể tạo ô trống hoặc ký hiệu thay thế; `lang` và `dir` không tự tải font.
- Dùng phóng to 200% hoặc bố cục trên màn hình hẹp để xem chú âm có đè lên dòng khác hay không. Đừng làm chú âm quá nhỏ tới mức khó đọc.
- Nếu dùng hình minh họa, cung cấp `alt` phù hợp và mô tả văn bản khi thông tin trong hình là cần thiết; chú âm và hướng chữ phải được trình bày bằng văn bản thật khi có thể.

## 9. Kiểm tra và gỡ lỗi trong Developer Tools

### 9.1. Kiểm tra DOM

Mở trang bằng trình duyệt, chọn **Inspect / Elements** và xác nhận `<ruby>` bao phần chữ gốc và `<rt>`, còn tên người dùng nằm đúng trong `<bdi>`.

Có thể chạy đoạn mã sau trong Console:

```js
const rubyElements = document.querySelectorAll("ruby");
const bdiElements = document.querySelectorAll("bdi");
const bdoElements = document.querySelectorAll("bdo");

console.log("Ruby:", rubyElements.length);
console.log("BDI:", bdiElements.length);
console.log("BDO:", bdoElements.length);

for (const element of bdoElements) {
  console.log("Hướng ép:", element.dir, "Chuỗi gốc:", element.textContent);
}
```

Trong ví dụ hoàn chỉnh ở mục 7, kết quả dự kiến là **1 ruby, 3 bdi và 1 bdo**. Thuộc tính `textContent` cho thấy **chuỗi gốc** mà DOM giữ, ngay cả khi thứ tự nhìn thấy trên màn hình đã thay đổi vì xử lý hai chiều.

### 9.2. Kiểm tra bằng các trường hợp đối chứng

1. Sao chép trang ví dụ thành hai bản. Ở bản thứ nhất giữ `<bdi>` quanh tên tiếng Ả Rập; ở bản thứ hai chỉ bỏ phần tử bao tên đó. Quan sát sự khác biệt ở dấu gạch ngang, ngoặc và các con số xung quanh trên trình duyệt đang dùng.
2. So sánh một `<p lang="ar" dir="rtl">` với cùng nội dung bị bọc trong `<bdo dir="rtl">`. Ghi lại sự khác nhau giữa **hướng cơ sở** và **ghi đè**.
3. Tắt CSS để xem chữ gốc và chú âm ruby còn đọc được không. Sau đó bật lại và kiểm tra kích thước chú âm trên màn hình nhỏ.
4. Dùng chức năng sao chép văn bản từ trang rồi dán vào trình soạn thảo để xác nhận chuỗi dữ liệu không bị sửa chỉ vì thay đổi hướng hiển thị.
5. Nếu có trình đọc màn hình, kiểm tra phần tiếng Nhật và chú âm. Nếu người dùng khó nhận được cách đọc, bổ sung phiên âm bằng chữ trong câu giải thích.

Đây là bài kiểm tra **thực tế trên trình duyệt và công nghệ hỗ trợ đang dùng**, không phải phép thử bảo đảm mọi hệ điều hành sẽ hiện cùng một hình ảnh.

## 10. Những lỗi thường gặp

| Lỗi | Vì sao chưa phù hợp? | Cách sửa |
|---|---|---|
| Dùng `<sup>` để “vẽ” furigana thay cho ruby | `<sup>` chỉ diễn đạt dạng ký tự trên dòng; không có quan hệ chú âm ruby đúng nghĩa. | Dùng `<ruby>` và `<rt>`. |
| Đặt cách đọc trong `<rt>` nhưng thiếu chữ gốc | Người đọc không biết phần nào được chú âm. | Đưa cả chữ gốc và chú âm vào cấu trúc `<ruby>`. |
| Cho rằng `<rp>` là phần bắt buộc của mọi ruby | `<rp>` là ký tự dự phòng, không phải chú âm. | Thêm `<rp>` khi hữu ích cho khả năng đọc dự phòng. |
| Chỉ đặt `lang="ar"` rồi mong cả đoạn có hướng phải→trái | Ngôn ngữ và hướng là hai khái niệm riêng. | Đặt `dir="rtl"` khi biết hướng, phối hợp với `lang`. |
| Bọc tên người dùng chưa biết hướng bằng `<bdo dir="rtl">` | Ép hướng có thể làm hỏng cách hiển thị tên không phải RTL. | Dùng `<bdi>` để cách ly nội dung tên. |
| Thay `<bdi>` bằng `text-align: right` | Căn lề không tạo cách ly hướng Unicode. | Dùng `<bdi>`; CSS chỉ lo trình bày. |
| Đảo ký tự bằng JavaScript để hiển thị đúng thứ tự | Dữ liệu lưu trữ, sao chép và tìm kiếm có thể bị biến đổi sai. | Giữ Unicode gốc, dùng `dir`/`<bdi>`/`<bdo>` đúng mục đích. |
| Chèn tên người dùng bằng `innerHTML` không kiểm soát | Có thể diễn giải dữ liệu như mã HTML. | Gán `textContent` hoặc cơ chế escape/sanitization phù hợp; `<bdi>` không chống lỗi này. |
| Chỉ nhìn hình thức và bỏ qua công nghệ hỗ trợ | Chú âm, hướng và ngôn ngữ có thể được công bố khác nhau. | Thêm giải thích khi quan trọng và kiểm thử với công cụ thực. |

## 11. Bài tập thực hành

### Bài 1 — Gắn chú âm cho chữ Nhật

Một bài học cần hiện chữ `学校` với cách đọc `がっこう` (tiếng Nhật) và giải thích bằng tiếng Việt rằng từ này nghĩa là “trường học”.

Yêu cầu: dùng `<ruby>`, `<rt>`, cân nhắc `<rp>`; khai báo ngôn ngữ phù hợp và viết phần giải thích đủ rõ khi cách bố trí chú âm không được hỗ trợ.

### Bài 2 — Tên đa ngôn ngữ trong trang tiếng Việt

Một danh sách có ba người: `Hà`, `سليم` và `יעל`. Mỗi dòng có dạng “Người gửi: [tên] — 12 tin nhắn”.

Yêu cầu: viết danh sách HTML sao cho **phần tên** được cách ly hướng, còn văn bản tiếng Việt và con số xung quanh giữ nguyên ý nghĩa. Giải thích vì sao không dùng `<bdo dir="rtl">` cho cả ba tên.

### Bài 3 — Chọn đúng công cụ

Cho bốn yêu cầu:

1. Một đoạn tiếng Ả Rập hoàn chỉnh và đã biết hướng.
2. Một tên người dùng chưa biết trước ngôn ngữ, xuất hiện giữa một câu tiếng Việt.
3. Một bài tập cần cố tình hiển thị chuỗi Latin `ABC` theo hướng phải sang trái để minh họa thuật toán hai chiều.
4. Một chữ Hán có ghi cách đọc hiragana ở phía trên.

Hãy ghép từng yêu cầu với `dir="rtl"`, `<bdi>`, `<bdo dir="rtl">` hoặc `<ruby>`. Trình bày lý do.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Có thể viết:

```html
<p>
  <ruby lang="ja">学校<rp>(</rp><rt>がっこう</rt><rp>)</rp></ruby>
  đọc là “gakkō”, nghĩa là “trường học”.
</p>
```

**Bài 2:** Dùng `<bdi>` quanh từng tên:

```html
<ul>
  <li>Người gửi: <bdi>Hà</bdi> — 12 tin nhắn</li>
  <li>Người gửi: <bdi>سليم</bdi> — 12 tin nhắn</li>
  <li>Người gửi: <bdi>יעל</bdi> — 12 tin nhắn</li>
</ul>
```

`<bdo dir="rtl">` ép cả tên Latin đi theo hướng RTL, trong khi yêu cầu là **tự nhận biết từng tên và cách ly khỏi văn bản ngoài**.

**Bài 3:** (1) Dùng `<p lang="ar" dir="rtl">`; (2) dùng `<bdi>`; (3) dùng `<bdo dir="rtl">`; (4) dùng `<ruby>` và `<rt>`.

</details>

## 12. Ghi nhớ và tài liệu tham khảo

- `<ruby>` kết hợp chữ gốc và **chú âm ngắn**; `<rt>` là phần chú âm, `<rp>` cung cấp ký tự dự phòng khi cần.
- `<bdi>` **cách ly** đoạn văn bản có hướng không biết trước; thường hữu ích cho tên người dùng trộn LTR/RTL.
- `<bdo dir="ltr|rtl">` **cố ý ghi đè** hướng hiển thị; chỉ dùng khi thực sự cần kiểm soát khác thuật toán tự nhiên.
- `lang` xác định **ngôn ngữ**, còn `dir` xác định **hướng cơ sở**. Không thể thay thế hai thuộc tính cho nhau.
- Giữ nguyên dữ liệu Unicode, cung cấp giải thích đọc được, kiểm tra trên các trình duyệt và công nghệ hỗ trợ; cấu trúc HTML ngữ nghĩa phải tiếp tục có ích khi CSS hoặc JavaScript gặp lỗi.

Tài liệu tham khảo để tra cứu thêm:

- [HTML Standard — The ruby element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-ruby-element)
- [HTML Standard — The bdi element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-bdi-element)
- [HTML Standard — The bdo element](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-bdo-element)
- [MDN — Ruby annotations](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/ruby)
- [W3C Internationalization — Inline markup and bidirectional text](https://www.w3.org/International/articles/inline-bidi-markup/)
