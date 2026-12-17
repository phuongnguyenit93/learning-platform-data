# `ruby` và chú giải cách đọc khi ngôn ngữ yêu cầu

Một trang học HTML viết bằng tiếng Việt giới thiệu từ tiếng Nhật **今日**. Người đọc biết đây là hai chữ Hán nhưng chưa chắc biết cách đọc theo ngữ cảnh. Nếu tác giả chỉ chèn một hình ảnh có chữ nhỏ phía trên, thông tin sẽ khó chọn, phóng to, tìm kiếm và tiếp cận khi ảnh không tải. Nếu viết luôn `今日 (きょう)` thì dễ đọc, nhưng chưa thể hiện rõ quan hệ trình bày giữa chữ gốc và chú giải.

HTML có phần tử **`<ruby>`** để đánh dấu những đoạn văn bản có **chú giải ngắn đặt sát chữ gốc**, đặc biệt phục vụ cách đọc trong hệ chữ Đông Á. Trong tiếng Nhật, chú giải cách đọc chữ Hán thường gọi là *furigana*; trong tiếng Trung, có thể dùng chữ Latin có dấu thanh (*pinyin*) hoặc ký hiệu *zhuyin/bopomofo* làm chú giải tùy đối tượng học.

Ví dụ ngắn:

```html
<ruby lang="ja">今日<rt>きょう</rt></ruby>
```

Trình duyệt hỗ trợ ruby có thể trình bày **きょう** cạnh hoặc phía trên **今日**, cho thấy cách đọc của toàn bộ từ. Hai chuỗi vẫn là văn bản thật trong DOM. Ruby **không tự tính cách đọc**; tác giả phải cung cấp nội dung chú giải phù hợp.

Bài thuộc chương **Ngôn ngữ và quốc tế hóa**, module **WEB_HTML**: xây dựng tài liệu HTML đúng ngữ nghĩa, dễ tiếp cận, hiểu cách trình duyệt phân tích DOM và tải tài nguyên để trang vẫn dùng được khi mạng chậm hoặc gặp lỗi. Nội dung tập trung vào **khi nào cần ruby, cách viết đúng, mức độ gắn chú giải, ngôn ngữ của nội dung và khả năng tiếp cận** chứ không biến ruby thành một cơ chế dịch tự động.

Sau bài học, bạn có thể:

1. Giải thích vai trò của `<ruby>`, `<rt>` và `<rp>` trong HTML.
2. Chọn giữa chú giải **cả từ/cụm từ** và **từng ký tự** theo cách đọc thực tế.
3. Viết ví dụ furigana tiếng Nhật, pinyin hoặc zhuyin tiếng Trung với `lang` thích hợp.
4. Hiểu sự khác biệt giữa cấu trúc HTML, cách đặt chú giải bằng CSS và fallback khi không hỗ trợ.
5. Tránh dùng ruby khi chỉ cần dịch nghĩa, ghi chú dài hoặc giải thích thuật ngữ.
6. Kiểm tra nội dung trên màn hình nhỏ, khi tăng cỡ chữ, khi phông chữ thiếu và khi dùng công nghệ hỗ trợ.
7. Xây dựng tài liệu song ngữ có nội dung nền rõ ràng, không phụ thuộc JavaScript.

## 1. Ruby trong HTML là gì?

**Ruby annotation** là cách trình bày một đoạn chữ nhỏ gần đoạn chữ chính (*base text*) để hỗ trợ cách đọc hoặc thêm chú giải ngắn. Cách trình bày này đặc biệt phổ biến trong các hệ chữ Đông Á.

Trong HTML:

- `<ruby>` bao quanh một hoặc nhiều cặp **văn bản gốc – chú giải**.
- `<rt>` chứa nội dung chú giải (*ruby text*).
- `<rp>` tùy chọn chứa ký hiệu phân tách dự phòng, thường là dấu ngoặc, dành cho môi trường không hỗ trợ hiển thị ruby đúng cách.

Ví dụ:

```html
<p>
  Từ tiếng Nhật:
  <ruby lang="ja">日本<rt>にほん</rt></ruby>.
</p>
```

Cách đọc có thể hiểu là:

```text
Chữ gốc:    日本
Chú giải:   にほん
Ý nghĩa:    Nhật Bản (trong ngữ cảnh này)
```

Ở ví dụ trên, **にほん** là cách đọc, không phải câu giải nghĩa bằng tiếng Việt. Ruby giúp liên kết **chữ viết và chú giải cách đọc**, còn lời giải nghĩa có thể được viết trong câu như văn bản thông thường.

**Đừng nhầm Ruby của HTML với ngôn ngữ lập trình Ruby.** `<ruby>` ở đây là phần tử đánh dấu ngữ nghĩa trong tài liệu web.

## 2. Vì sao một số ngôn ngữ cần chú giải cách đọc?

Không phải mọi hệ chữ đều bộc lộ cách phát âm của một từ một cách trực tiếp đối với mọi người đọc.

Trong tiếng Nhật:

- Chữ Hán (*kanji*) có thể có nhiều cách đọc.
- Cách đọc có thể phụ thuộc từ ghép, ngữ cảnh và từ vựng cụ thể.
- Trẻ em, người mới học hoặc người đọc văn bản chuyên môn đôi khi cần *furigana*.

Trong tiếng Trung:

- Chữ Hán có thể được chú giải bằng **pinyin** (chữ Latin, dấu thanh) phục vụ học phát âm tiếng Quan thoại.
- Một số tài liệu dùng **zhuyin/bopomofo**, với quy tắc trình bày riêng, nhất là trong giáo dục tại Đài Loan.
- Cách đọc và hệ phiên âm cần đúng **ngôn ngữ, phương ngữ và đối tượng sử dụng**, không thể áp dụng ngẫu nhiên.

Ví dụ cùng dạng chữ **学校**:

```html
<p lang="vi">
  Tiếng Nhật:
  <ruby lang="ja">学校<rt>がっこう</rt></ruby>.
</p>

<p lang="vi">
  Tiếng Trung giản thể:
  <ruby lang="zh-Hans">学校<rt lang="zh-Latn">xuéxiào</rt></ruby>.
</p>
```

Hai ví dụ có **chú giải cách đọc khác nhau** dù chữ gốc giống nhau. Trình duyệt không tự lựa chọn phiên âm dựa trên ký tự; **tác giả phải đưa cách đọc đã được kiểm tra**.

Không phải mọi chữ trong tiếng Nhật hoặc tiếng Trung đều cần ruby. Dùng khi cách đọc có ích hoặc cần thiết cho đối tượng học, tài liệu, tên riêng, thuật ngữ hiếm, thay vì gắn chú giải tràn lan.

## 3. Cấu trúc cơ bản của `<ruby>` và `<rt>`

Mẫu tối giản:

```html
<ruby>chữ gốc<rt>chú giải</rt></ruby>
```

Ví dụ thật:

```html
<ruby lang="ja">山<rt>やま</rt></ruby>
```

Trong tiếng Nhật, **山** có thể mang nghĩa “núi”, đọc **やま** khi là từ độc lập trong ví dụ này.

| Thành phần | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `<ruby>` | Đánh dấu vùng có chú giải ruby. | Bao gồm văn bản gốc và chú giải. |
| Văn bản gốc | Chuỗi mà người đọc thấy như nội dung chính. | Vẫn là văn bản HTML, có thể chọn/sao chép tùy trình duyệt. |
| `<rt>` | Chứa cách đọc/chú giải ngắn. | Phải đặt trong `<ruby>`. |
| `lang` | Khai báo ngôn ngữ của nội dung. | Ảnh hưởng cách đọc của công nghệ hỗ trợ và lựa chọn phông chữ khi thích hợp. |

Một lỗi là đặt `<rt>` không có `<ruby>`:

```html
<!-- Không đúng cấu trúc ruby -->
<p>日本<rt>にほん</rt></p>
```

`<rt>` không phải thẻ dùng để chèn chữ nhỏ bất kỳ. Nó có nghĩa **chú giải của nội dung ruby** và cần nằm trong cấu trúc phù hợp.

Một lỗi khác là chỉ ghi chú giải mà không có chữ gốc:

```html
<!-- Không đạt mục đích chú giải chữ gốc -->
<ruby><rt>にほん</rt></ruby>
```

Hãy xác định rõ văn bản nào cần chú giải, rồi đặt `<rt>` đúng vị trí tương ứng.

## 4. `<rp>`: dấu ngoặc dự phòng khi ruby không được hiển thị đúng

Khi trình duyệt hỗ trợ ruby, `<rt>` có thể được trình bày như chú giải nhỏ gần chữ gốc. Trong môi trường không hỗ trợ cơ chế này, tác giả có thể muốn nội dung trông như **日本 (にほん)** thay vì hai chuỗi dính nhau.

`<rp>` dành cho nhu cầu **fallback** đó:

```html
<ruby lang="ja">日本<rp>(</rp><rt>にほん</rt><rp>)</rp></ruby>
```

Về mặt ý tưởng:

```text
Có hỗ trợ ruby:
      にほん
       日本

Không hỗ trợ ruby đúng cách:
  日本(にほん)
```

Hai `<rp>` chứa dấu ngoặc mở và đóng được đặt **trước/sau `<rt>`**. Khi ruby được hỗ trợ, các dấu ngoặc dự phòng này thường không xuất hiện trong cách trình bày.

Lưu ý:

- `<rp>` **không thay thế** `<rt>`.
- Nội dung trong `<rp>` thường là dấu ngoặc hoặc dấu tách dễ hiểu, không phải câu giải thích dài.
- Nếu bỏ `<rp>`, phần chú giải vẫn có thể xuất hiện trong môi trường không hỗ trợ nhưng ranh giới chữ gốc – cách đọc có thể khó phân biệt.
- Thêm `<rp>` là lựa chọn có ích cho tài liệu muốn đọc được trong nhiều môi trường, nhưng không bảo đảm mọi bộ đọc màn hình sẽ đọc theo một thứ tự giống nhau.

```html
<!-- Có thể dùng dấu ngoặc kiểu Nhật -->
<ruby lang="ja">明日<rp>（</rp><rt>あした</rt><rp>）</rp></ruby>
```

Chọn cặp dấu ngoặc nhất quán theo phong cách tài liệu. Với bài học tiếng Việt, dấu ngoặc tròn thông thường dễ hiểu; với tài liệu Nhật, dấu ngoặc toàn chiều rộng có thể phù hợp hơn.

## 5. Furigana tiếng Nhật: chú giải đúng cả từ

Một sai lầm ngôn ngữ là thấy hai chữ Hán liền nhau rồi **ép mỗi chữ có một cách đọc độc lập**. Trong nhiều từ ghép, cách đọc của **toàn bộ từ** không đơn thuần là nối cách đọc phổ biến của từng chữ.

Ví dụ **今日** trong câu nói về “hôm nay”:

```html
<p>
  Trong tiếng Nhật, từ
  <ruby lang="ja">今日<rt>きょう</rt></ruby>
  có thể đọc là “きょう”.
</p>
```

Gắn chú giải cho cả từ `今日` là phù hợp với cách đọc **きょう** trong ngữ cảnh này. Không nên tùy tiện cắt thành hai ký tự và tự tạo cách đọc từng phần sai nghĩa.

Ví dụ khác:

```html
<p lang="vi">
  Ngày mai:
  <ruby lang="ja">明日<rt>あした</rt></ruby>.
</p>
```

Cách đọc **あした** là một cách đọc thông dụng của `明日` trong ngữ cảnh này; từ đó có những cách đọc khác trong các ngữ cảnh/kiểu văn phong khác. Ruby chỉ đánh dấu **cách đọc mà tác giả đã chọn cho câu hiện tại**, không tuyên bố đó là cách đọc duy nhất của mọi chữ.

**Quy tắc học thuật:** Trước khi viết markup, phải xác nhận cách đọc từ tài liệu ngôn ngữ đáng tin cậy hoặc người am hiểu ngôn ngữ. HTML không kiểm tra xem chú giải ngữ âm đúng hay sai.

## 6. Khi nào nên chú giải theo từng ký tự?

Với một số từ, cách đọc có thể chia chính xác theo từng ký tự và người học cần nhìn thấy quan hệ đó.

Ví dụ **漢字**:

```html
<ruby lang="ja">漢<rt>かん</rt>字<rt>じ</rt></ruby>
```

Ở đây:

- `漢` đi với `かん`.
- `字` đi với `じ`.
- Hai cặp cùng nằm trong một `<ruby>`.

Nếu bài giảng không cần phân tách từng chữ, có thể ghi:

```html
<ruby lang="ja">漢字<rt>かんじ</rt></ruby>
```

Cả hai cấu trúc đều dùng để thể hiện chú giải, nhưng chúng phục vụ **mức độ học khác nhau**.

| Nhu cầu | Cách chọn đơn vị ruby | Ví dụ |
| --- | --- | --- |
| Chỉ cho biết cách đọc từ | Cả từ hoặc cụm ngắn | `<ruby>漢字<rt>かんじ</rt></ruby>`. |
| Giảng sự tương ứng từng chữ | Từng ký tự khi thật sự có thể tách | `<ruby>漢<rt>かん</rt>字<rt>じ</rt></ruby>`. |
| Từ có cách đọc không tách đơn giản theo ký tự | Cả từ | `<ruby>今日<rt>きょう</rt></ruby>`. |
| Cả câu dài | Chia thành các đơn vị có nghĩa | Tránh một `<rt>` rất dài cho toàn câu. |

Không chia ruby theo hình dáng để “cho đẹp” nếu làm sai quan hệ ngôn ngữ. Người học có thể ghi nhớ một cách đọc **sai** dù HTML hợp lệ.

## 7. Chú giải của một cụm từ: chọn phạm vi vừa đủ

Ruby không bắt buộc chỉ bao một chữ đơn lẻ. Nó có thể bao một từ hoặc nhóm ngắn khi chú giải áp dụng cho toàn bộ nhóm.

```html
<p lang="vi">
  Thủ đô Nhật Bản là
  <ruby lang="ja">東京都<rt>とうきょうと</rt></ruby>
  (Tokyo Metropolis).
</p>
```

Khi phạm vi quá rộng, chẳng hạn một câu dài cùng một `<rt>`, trình duyệt có thể khó dàn chú giải phù hợp với chỗ xuống dòng và kích thước màn hình. Người đọc cũng khó nhận ra **đoạn nào tương ứng với âm nào**.

Nguyên tắc thực hành:

1. Chọn đơn vị **từ/cụm ngắn có nghĩa**.
2. Giữ chú giải ngắn, tương ứng nội dung gốc.
3. Không gộp nhiều từ không liên quan chỉ để tiết kiệm thẻ.
4. Nếu bài yêu cầu phân tích từng ký tự, chia các cặp theo ngữ nghĩa thực.
5. Kiểm tra trên màn hình hẹp và khi phóng to chữ.

Ví dụ câu có **hai từ** cần chú giải:

```html
<p lang="ja">
  <ruby>学校<rt>がっこう</rt></ruby>で
  <ruby>日本語<rt>にほんご</rt></ruby>を学びます。
</p>
```

Người học có thể thấy cách đọc của **学校** và **日本語** mà không phải nhìn một chú giải dài phủ toàn bộ câu.

## 8. Tiếng Trung giản thể và pinyin có dấu thanh

Một ví dụ giáo dục tiếng Trung:

```html
<p lang="vi">
  Từ “trường học” trong tiếng Trung:
  <ruby lang="zh-Hans">学校<rt lang="zh-Latn">xuéxiào</rt></ruby>.
</p>
```

Giải thích:

- `学校` là chữ Hán giản thể được dùng trong ví dụ.
- `xuéxiào` là cách phiên âm pinyin của từ.
- `lang="zh-Hans"` khai báo nội dung gốc là tiếng Trung viết bằng chữ Hán giản thể.
- `lang="zh-Latn"` trên `<rt>` cho biết phần chú giải dùng chữ Latin để ghi âm tiếng Trung, thay vì nhầm toàn bộ nội dung thành từ tiếng Anh.
- Dấu thanh trong `xuéxiào` là **dữ liệu có ý nghĩa**, không phải hiệu ứng trình bày.

Trình duyệt không tự kiểm tra dấu thanh và cũng không biến pinyin thành âm thanh. Nếu tác giả viết sai âm tiết hoặc dấu thanh, ruby vẫn có thể hiển thị bình thường nhưng nội dung học sẽ sai.

### Đừng làm mất dấu thanh khi xử lý chuỗi

Pinyin có thể dùng ký tự Unicode có dấu:

```text
xuéxiào
Zhōngguó
hànzì
```

Hãy giữ nguyên dấu thanh theo quy tắc của học liệu. Không thay thành chuỗi không dấu chỉ để “dễ hiển thị” nếu mục đích bài là học phát âm.

Ở phần HTML document, dùng `<meta charset="utf-8">` hoặc bảo đảm mã hóa UTF-8 được khai báo phù hợp từ máy chủ, như ví dụ tích hợp ở cuối bài.

## 9. Tiếng Trung phồn thể và zhuyin/bopomofo

Tại một số ngữ cảnh giáo dục, đặc biệt liên quan chữ Hán phồn thể, chú giải dùng **zhuyin** thay vì pinyin.

Ví dụ đơn giản:

```html
<p lang="vi">
  Chữ “Hán tự” có thể chú giải:
  <ruby lang="zh-Hant">漢字<rt>ㄏㄢˋ ㄗˋ</rt></ruby>.
</p>
```

Ở đây, `ㄏㄢˋ ㄗˋ` là ký hiệu zhuyin cho cách đọc trong ví dụ. Tác giả chọn hệ chú giải theo **mục tiêu học**, không theo khả năng trình duyệt tự đoán.

### Vị trí chú giải có thể khác văn bản tiếng Nhật

Trong một số kiểu dàn trang truyền thống, zhuyin được đặt **theo chiều dọc bên cạnh** chữ Hán, thay vì nằm ngang phía trên. CSS Ruby Layout có giá trị `ruby-position: inter-character` hướng tới dạng trình bày này.

```css
ruby.zhuyin {
  ruby-position: inter-character;
}
```

Tuy nhiên, **khả năng hỗ trợ `inter-character` và cách đặt dấu thanh không đồng nhất giữa trình duyệt**. Không được hứa mọi môi trường sẽ hiển thị zhuyin đúng như sách giáo khoa chỉ vì thêm một dòng CSS.

Nếu vị trí và khoảng cách các ký hiệu zhuyin là yêu cầu bắt buộc của học liệu, cần kiểm tra trực tiếp trình duyệt/thiết bị mục tiêu và có giải pháp nội dung có thể đọc khi dàn trang không đạt yêu cầu. **Không dùng một hình ảnh làm nguồn chữ duy nhất** chỉ để ép vị trí, vì như vậy có thể làm mất khả năng sao chép, phóng to và đọc bằng công nghệ hỗ trợ.

## 10. `lang` cho nội dung và chú giải trong trang tiếng Việt

Trong một trang tiếng Việt, có thể có nhiều đoạn tiếng Nhật hoặc tiếng Trung. HTML hỗ trợ thay đổi ngôn ngữ ngay trên phần tử thích hợp:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Ví dụ từ vựng Đông Á</title>
</head>
<body>
  <main>
    <h1>Học cách đọc từ ngữ</h1>

    <p>
      Trong tiếng Nhật, “Nhật Bản” có thể viết:
      <ruby lang="ja">日本<rt>にほん</rt></ruby>.
    </p>

    <p>
      Trong tiếng Trung giản thể, “Trung Quốc” có thể viết:
      <ruby lang="zh-Hans">中国<rt lang="zh-Latn">Zhōngguó</rt></ruby>.
    </p>
  </main>
</body>
</html>
```

Những điểm cần hiểu:

1. `<html lang="vi">` khai báo ngôn ngữ chủ đạo của trang.
2. `<ruby lang="ja">` khai báo vùng tiếng Nhật.
3. `lang="zh-Hans"` khai báo vùng tiếng Trung chữ Hán giản thể.
4. `lang="zh-Latn"` có thể dùng cho phần pinyin viết bằng chữ Latin.
5. `lang` giúp cung cấp ngữ cảnh ngôn ngữ để trình duyệt, công nghệ hỗ trợ và cách trình bày dùng khi phù hợp.
6. **`lang` không tự dịch, không tự thêm furigana hoặc tạo pinyin.**

Mã ngôn ngữ trong `lang` tuân theo hệ thống thẻ ngôn ngữ BCP 47. Khi xây học liệu thật, hãy chọn mã mô tả đúng ngôn ngữ/kiểu chữ đã dùng, không tự tạo mã tùy ý như `lang="japanese"` rồi kỳ vọng trình duyệt hiểu như `ja`.

### `lang` khác `dir`

`lang` là **ngôn ngữ**, còn `dir` nói **hướng văn bản** như trái sang phải hoặc phải sang trái. Tiếng Nhật và tiếng Trung trong các ví dụ trên không cần `dir="rtl"`. Việc đặt ruby phía trên, phía dưới hay bên cạnh chữ là vấn đề dàn trang ruby, không phải lý do để đổi hướng văn bản thành RTL.

## 11. Phân biệt chú giải cách đọc với dịch nghĩa

Từ tiếng Nhật:

```html
<ruby lang="ja">猫<rt>ねこ</rt></ruby>
```

Cách đọc: **ねこ**. Nghĩa tiếng Việt: **mèo**.

Câu mô tả rõ hơn:

```html
<p>
  <ruby lang="ja">猫<rt>ねこ</rt></ruby>
  nghĩa là “mèo”.
</p>
```

Chú giải ruby trong ví dụ là **cách đọc của chữ gốc**; nghĩa tiếng Việt được đặt ở văn bản thông thường. Dù `<rt>` cũng có thể chứa một số dạng chú giải ngắn khác tùy hệ thống chữ và mục đích, không nên tùy tiện đặt **bản dịch nguyên câu** lên trên từng từ như thể đó là cách phát âm.

| Nội dung tác giả muốn trình bày | Công cụ thường phù hợp |
| --- | --- |
| Cách đọc chữ Hán | `<ruby>` và `<rt>`. |
| Pinyin của từ tiếng Trung | `<ruby>` và `<rt>`. |
| Giải nghĩa một từ | Văn bản thường, danh sách thuật ngữ hoặc `<dfn>` khi đang định nghĩa. |
| Viết đầy đủ một chữ viết tắt | Văn bản hiển thị; đôi khi `<abbr>` với lời giải thích thích hợp. |
| Ghi chú dài, ví dụ minh họa | Đoạn văn, danh sách, `<aside>` hoặc liên kết tài liệu bổ sung. |
| Bản dịch song song nhiều câu | Cấu trúc đoạn/nhóm văn bản song ngữ có `lang` thích hợp. |

**Ruby không phải công cụ dịch máy.** Hãy dùng đúng ngữ nghĩa để người đọc không nhầm một phiên âm với một lời giải nghĩa.

## 12. Dấu ngoặc thông thường và `<ruby>` khác nhau ở đâu?

Đôi khi cách trình bày đơn giản nhất là:

```html
<p>日本 (にほん) có nghĩa là Nhật Bản.</p>
```

Ưu điểm: dễ đọc, hoạt động trong mọi trình duyệt có hiển thị văn bản và ít cấu trúc. Nhược điểm: không thể hiện bằng markup rằng **にほん** là ruby annotation cho **日本**; chúng chỉ là hai cụm văn bản liên tiếp.

Dùng ruby:

```html
<p>
  <ruby lang="ja">日本<rp>(</rp><rt>にほん</rt><rp>)</rp></ruby>
  có nghĩa là Nhật Bản.
</p>
```

Ưu điểm: trình duyệt có thể dàn chú giải đúng kiểu ruby, và DOM giữ quan hệ chú giải.

**Không phải lúc nào ruby cũng bắt buộc.** Nếu tài liệu chỉ cần một lần giải thích cách đọc trong câu, dấu ngoặc thông thường có thể đủ. Nếu mục tiêu là học đọc tiếng Nhật/Trung và cần nhiều cặp chữ–âm, ruby mang lại cấu trúc và cách trình bày phù hợp hơn.

Điểm quan trọng là **người học không mất thông tin cách đọc** khi CSS lỗi hoặc khi môi trường hiển thị chú giải khác dự kiến.

## 13. Một ký tự, nhiều cách đọc: chú giải phải theo ngữ cảnh

Ví dụ chữ `生` trong tiếng Nhật có nhiều cách đọc trong những từ khác nhau. Không nên tạo một quy tắc “gặp `生` luôn đọc X” rồi tự gắn ruby cho mọi lần xuất hiện.

Với dữ liệu học từ vựng:

- Tên riêng cần kiểm tra cách đọc chính xác theo người/tổ chức.
- Từ ghép nên dùng cách đọc của **từ đang xuất hiện**.
- Chữ có nhiều cách đọc có thể cần giải thích bằng văn bản riêng nếu bài học bàn về hiện tượng đó.
- Thông tin chú giải phải được biên tập và kiểm tra ngôn ngữ giống những nội dung khác.

Ví dụ hai dạng của `今日` trong các bối cảnh văn phong có thể có cách đọc khác nhau; tác giả phải chọn cách đọc dựa vào câu, không thể nhờ thẻ `<ruby>` đoán.

**Sai:** Mã phát hiện Unicode Han rồi tự áp một âm đọc cố định cho từng ký tự.

**Đúng:** Xác định đơn vị từ và cách đọc theo **ngữ cảnh ngôn ngữ**, sau đó dùng HTML biểu diễn những cặp đã được biên soạn.

Đây là lý do ví dụ trong bài ưu tiên các từ có cách đọc được ghi rõ, thay vì giả định mọi ký tự đều ánh xạ một-một sang một âm.

## 14. Chú giải theo âm tiết và chú giải theo từ không phải lúc nào cũng trùng

Với các chữ có thể phân tách tương ứng rõ, gắn nhiều `<rt>` trong cùng `<ruby>` là hợp lý:

```html
<ruby lang="ja">漢<rt>かん</rt>字<rt>じ</rt></ruby>
```

Với từ đọc theo toàn khối:

```html
<ruby lang="ja">今日<rt>きょう</rt></ruby>
```

Hãy tránh:

```html
<!-- Phân đoạn không có cơ sở ngôn ngữ -->
<ruby lang="ja">今<rt>き</rt>日<rt>ょう</rt></ruby>
```

Ví dụ sai trên **cắt bừa** âm tiết để khớp số ký tự, làm người học hiểu nhầm sự tương ứng. Khi không thể gắn cách đọc đúng cho từng ký tự, **bao cả từ trong một cặp ruby** là lựa chọn tốt hơn.

Một chiến lược biên tập:

1. Chọn đoạn chữ gốc có nghĩa.
2. Xác nhận cách đọc đúng trong ngữ cảnh.
3. Hỏi liệu việc chia nhỏ có phục vụ mục tiêu học và có đúng ngữ âm không.
4. Nếu có, ghi nhiều cặp; nếu không, ghi một cặp cho cả từ.
5. Kiểm tra trình bày khi xuống dòng và phóng to văn bản.

## 15. Có cần `<rb>` và `<rtc>` không?

Một số tài liệu cũ hoặc những ví dụ ruby phức tạp dùng:

- `<rb>`: đánh dấu đoạn văn bản gốc (*ruby base*).
- `<rtc>`: vùng chứa các chú giải ruby bổ sung.

Tuy nhiên, **MDN hiện đánh dấu `<rb>` và `<rtc>` là deprecated và khuyên tránh dùng cho dự án mới**. Đối với mục tiêu **chú giải cách đọc đơn giản, dễ tương thích**, chỉ cần `<ruby>`, `<rt>` và có thể thêm `<rp>`.

Ví dụ nên ưu tiên:

```html
<ruby lang="ja">漢字<rt>かんじ</rt></ruby>
```

Không cần làm phức tạp thành nhiều tầng ruby chỉ để đọc một từ. Nếu gặp markup có `<rb>` hoặc `<rtc>` trong nội dung cũ, hãy hiểu chức năng lịch sử và kiểm tra tương thích trước khi chỉnh sửa, thay vì sao chép làm mẫu mặc định cho học liệu mới.

Trường hợp cần **nhiều tầng chú giải song song** thực sự là bài toán dàn trang nâng cao; phải xác định rõ trình duyệt đích, kiểu trình bày, thứ tự đọc và phương án fallback. Đừng dùng nhiều phần tử ít được hỗ trợ nếu một lời giải thích tách ra thành đoạn văn đã đáp ứng mục tiêu học.

## 16. CSS `ruby-position` chỉ điều khiển vị trí, không tạo nội dung

Phần tử HTML nói **đoạn nào là chữ gốc, đoạn nào là chú giải**. CSS có thể điều chỉnh vị trí tương đối:

```css
ruby {
  ruby-position: over;
}
```

Những giá trị thường được nhắc đến:

| Giá trị CSS | Ý định trình bày | Lưu ý |
| --- | --- | --- |
| `ruby-position: over` | Chú giải phía trên chữ gốc trong văn bản ngang. | Phù hợp nhiều ví dụ furigana. |
| `ruby-position: under` | Chú giải phía dưới chữ gốc trong văn bản ngang. | Cần thử thiết bị mục tiêu và khoảng cách dòng. |
| `ruby-position: inter-character` | Chú giải cạnh ký tự theo mô hình giữa ký tự, thường nhắc tới zhuyin. | Hỗ trợ và căn dấu thanh còn hạn chế/không đồng nhất. |
| Không khai báo | Để trình duyệt dùng cách bố trí mặc định. | Đôi khi là lựa chọn đơn giản, bền vững nhất. |

Ví dụ:

```html
<p class="vi-du-ruby">
  <ruby lang="ja">日本<rt>にほん</rt></ruby>
</p>
```

```css
.vi-du-ruby ruby {
  ruby-position: over;
}
```

Nếu CSS không được tải, **cấu trúc ruby vẫn còn trong HTML**. Nếu một giá trị CSS chưa được trình duyệt hỗ trợ, trình duyệt có thể bỏ qua khai báo và dùng cách hiển thị khác.

Không dùng `position: absolute` tùy tiện để tự đặt mỗi cách đọc lên trên từng chữ nếu chưa kiểm tra các vấn đề tăng kích thước chữ, xuống dòng và công nghệ hỗ trợ. CSS Ruby Layout được tạo ra để xử lý mối quan hệ đó tốt hơn các tọa độ cứng.

## 17. Cỡ chữ, khoảng cách dòng và màn hình nhỏ

Ruby thường dùng chú giải nhỏ hơn chữ gốc. Nhưng “nhỏ hơn” không nên biến thành **quá nhỏ để đọc**.

Ví dụ CSS điều chỉnh thận trọng:

```css
.lesson-reading {
  font-size: 1.15rem;
  line-height: 2.2;
}

.lesson-reading rt {
  font-size: 0.75em;
}

.lesson-reading ruby {
  ruby-position: over;
}
```

Đây chỉ là **điểm bắt đầu**. Kết quả thực phụ thuộc phông chữ, hệ chữ, nội dung chú giải và trình duyệt.

Cần thử:

- Màn hình điện thoại hẹp và màn hình máy tính.
- Phóng to trang 200% hoặc hơn, cũng như tăng cỡ chữ trong cài đặt trình duyệt.
- Văn bản dài có nhiều ruby liên tiếp.
- Cách xuống dòng quanh các đoạn có chú giải.
- Chế độ chữ lớn/độ tương phản cao nếu có.
- Trường hợp hệ thống thay phông chữ do font web chưa tải.

Không đặt `height` cố định nhỏ lên đoạn văn chứa ruby rồi dùng `overflow: hidden`, vì chú giải có thể bị cắt mất.

Không giảm kích thước `rt` đến mức người học không thể đọc trên màn hình nhỏ chỉ để giữ giao diện “gọn”. Khi nội dung giảng dạy phụ thuộc cách đọc, **khả năng đọc của chú giải quan trọng hơn tính trang trí**.

## 18. Phông chữ Unicode, UTF-8 và tải tài nguyên

Một trang có chữ Hán, kana và ký hiệu zhuyin cần **mã hóa văn bản đúng** và **phông chữ hỗ trợ glyph**.

HTML tối thiểu:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Chú giải cách đọc</title>
</head>
<body>
  <p>
    <ruby lang="ja">学校<rt>がっこう</rt></ruby>
  </p>
</body>
</html>
```

`<meta charset="utf-8">` giúp khai báo mã hóa UTF-8 trong tài liệu HTML; máy chủ cũng cần gửi dữ liệu đúng mã hóa. Nếu tệp đã bị lưu sai encoding trước đó, thêm meta **không tự khôi phục ký tự đã hỏng**.

Phông chữ có thể khai báo bằng một danh sách dự phòng:

```css
.reading-example {
  font-family: system-ui, sans-serif;
}
```

Trình duyệt và hệ thống có thể chọn các phông chữ bổ sung cho ký tự mà phông chính không có. Với học liệu yêu cầu kiểu chữ cụ thể, thử trên thiết bị mục tiêu để bảo đảm **kanji, kana, pinyin có dấu và zhuyin** đều hiển thị.

Không nên:

- Thay chú giải bằng một ảnh duy nhất vì phông web tải chậm.
- Tạo chữ bằng pseudo-element `::before` rồi loại mất chú giải khỏi HTML.
- Đưa cách đọc vào ảnh nền CSS mà không có văn bản tương đương.
- Xóa diacritics trong pinyin để tránh vấn đề phông chữ mà không thông báo đây là phiên bản đã thay đổi.

Khi font web lỗi, **chữ gốc và chú giải vẫn nên là dữ liệu văn bản** để trình duyệt dùng font dự phòng.

## 19. Khả năng tiếp cận: trình đọc màn hình có thể xử lý ruby khác nhau

Đây là một điểm quan trọng: **dùng đúng thẻ không bảo đảm mọi trình đọc màn hình sẽ công bố chú giải theo một cách giống nhau**.

Tùy trình duyệt và công nghệ hỗ trợ, người dùng có thể gặp:

- Chữ gốc được đọc bằng bộ tổng hợp giọng nói.
- Chú giải `<rt>` được đọc bổ sung trong một số ngữ cảnh.
- Chữ gốc và chú giải được đọc liền hoặc lặp khiến người nghe khó hiểu.
- Chú giải bị bỏ qua hoặc được công bố theo thứ tự khác dự kiến.

Không có quy tắc thực dụng “mọi screen reader luôn đọc base rồi rt một lần”. Vì thế:

1. Viết `lang` đúng trên nội dung ngôn ngữ khác.
2. Giữ chú giải ngắn và tương ứng chữ gốc.
3. Không lạm dụng nhiều tầng ruby.
4. Với cách đọc **thiết yếu** cho bài tập, cân nhắc một dòng giải thích bằng chữ thông thường ngoài markup ruby.
5. Kiểm tra với trình đọc màn hình và trình duyệt mục tiêu.
6. Không tự thêm nhiều lớp ARIA ẩn mà chưa kiểm tra có gây **đọc lặp** hay không.

Ví dụ dự phòng hữu ích trong học liệu:

```html
<p>
  Từ tiếng Nhật:
  <ruby lang="ja">今日<rt>きょう</rt></ruby>.
</p>
<p>
  Cách đọc trong ví dụ này: <span lang="ja">きょう</span>.
</p>
```

Đoạn thứ hai **cố ý giải thích lại** cho mục tiêu dạy cách đọc. Với một từ vốn đã rõ, không nhất thiết phải lặp như vậy. Dùng khi cần đảm bảo người học nhìn thấy cách đọc ngay cả khi cách trình bày ruby không thuận lợi hoặc khi đang trao đổi nội dung qua công cụ khác.

### Có nên gắn `aria-label` lên mọi `<ruby>`?

Không. `<ruby>` không phải nút hay ô nhập cần đặt tên truy cập theo cơ chế tương tác. Gắn `aria-label` tùy tiện có thể làm thay đổi cách tính tên/đọc hoặc dẫn đến nội dung bị lặp/mất trong một số tổ hợp công nghệ hỗ trợ.

Ưu tiên **markup ngữ nghĩa, lang phù hợp và kiểm thử thực tế**, chỉ dùng ARIA khi đã xác định được vấn đề cụ thể và kiểm tra được cách khắc phục.

## 20. Sao chép văn bản, DOM và tìm kiếm trong học liệu

Ruby giữ cả chữ gốc lẫn chú giải trong DOM. Điều này hữu ích, nhưng cũng có một hệ quả: **`textContent` của `<ruby>` không nhất thiết chỉ là chữ gốc**.

Ví dụ:

```html
<ruby id="tu-tieng-nhat" lang="ja">日本<rp>(</rp><rt>にほん</rt><rp>)</rp></ruby>
```

JavaScript:

```javascript
const ruby = document.querySelector("#tu-tieng-nhat");

ruby.textContent;
// Có thể là "日本(にほん)" theo nội dung text node trong markup.

ruby.querySelector("rt")?.textContent;
// "にほん"
```

`textContent` lấy văn bản từ các nút hậu duệ, kể cả những dấu ngoặc fallback trong `rp`. Nó **không phải API tự động lấy “chữ chính của ruby”**.

Nếu một ứng dụng cần lưu từ vựng, hãy quản lý **dữ liệu gốc** rõ ràng:

```javascript
const vocabulary = {
  writing: "日本",
  reading: "にほん",
  language: "ja"
};
```

Sau đó tạo markup từ hai trường bằng DOM API hoặc render HTML an toàn. Đừng cố phân tích chuỗi `ruby.textContent` rồi đoán phần nào là kanji, phần nào là âm đọc, đặc biệt khi có nhiều cặp `<rt>`.

Khi người dùng sao chép văn bản ruby, nội dung trong clipboard có thể khác nhau theo trình duyệt và phương thức sao chép. Nếu đây là dữ liệu nghiệp vụ quan trọng, cung cấp các giá trị chữ gốc và cách đọc rõ ràng thay vì dựa vào kết quả copy của một trình duyệt duy nhất.

## 21. Sinh ruby động bằng DOM API: phải giữ quan hệ dữ liệu

Tài liệu có thể được tạo từ danh sách từ vựng. Khi đó, nên tách **dữ liệu từ vựng** khỏi **markup hiển thị**.

Ví dụ:

```javascript
const word = {
  writing: "漢字",
  reading: "かんじ",
  lang: "ja"
};

const ruby = document.createElement("ruby");
ruby.lang = word.lang;

ruby.append(document.createTextNode(word.writing));

const rt = document.createElement("rt");
rt.textContent = word.reading;

ruby.append(rt);

document.querySelector("#vocabulary")?.append(ruby);
```

HTML chứa vùng kết quả:

```html
<div id="vocabulary">
  <h2>Từ vựng</h2>
</div>
```

Trong thực tế nên đặt ruby **trong đoạn văn hoặc mục danh sách phù hợp** để không làm nội dung bị ngắt quãng kỳ lạ.

Vì sao dùng `textContent` và `createTextNode()`?

- Không cần ghép chuỗi HTML cho từng ký tự.
- Dữ liệu văn bản người dùng nhập sẽ không tự bị phân tích thành thẻ HTML.
- Chú giải vẫn được gắn đúng vào `<rt>`.

**Nhưng mã này không tự chứng minh cách đọc đúng.** Nếu `word.reading` sai, DOM API vẫn tạo ra ruby sai nội dung. Dữ liệu ngôn ngữ cần được xác thực/biên tập ở nguồn.

Ngoài ra, nếu trang **chỉ tạo từ vựng bằng JavaScript** và script lỗi, nội dung có thể không xuất hiện. Với bài học quan trọng, ưu tiên render nội dung nền từ HTML/máy chủ rồi chỉ dùng JavaScript để cải thiện tương tác.

## 22. Progressive enhancement: nội dung phải đọc được khi script lỗi

Một ví dụ không bền vững:

```html
<p id="tu-moi"></p>
<script src="/scripts/tao-furigana.js"></script>
```

Nếu script không tải, `<p>` trống và người dùng không nhận được chữ gốc lẫn cách đọc.

Một cách bền vững hơn:

```html
<p>
  Ví dụ:
  <ruby lang="ja">日本<rp>(</rp><rt>にほん</rt><rp>)</rp></ruby>
  (Nhật Bản).
</p>
```

Trình duyệt có thể phân tích cấu trúc này **ngay khi tải HTML**, không cần đợi mã JavaScript. Nếu CSS chưa tải, nội dung vẫn là văn bản có cấu trúc. Nếu phông chữ web lỗi, hệ thống có thể dùng phông dự phòng.

Các lớp nâng cấp có thể thêm sau:

- Nút bật/tắt **hiển thị chú giải** cho người học đã quen chữ Hán.
- Bộ lọc từ vựng hoặc chức năng nghe phát âm khi có âm thanh do tác giả cung cấp.
- Ghi nhớ tùy chọn người học, nếu ứng dụng có cơ chế lưu phù hợp.
- Tương tác giải thích khi người học chọn một từ.

**Điều không nên làm:** Chỉ cung cấp chữ gốc trong HTML rồi yêu cầu JavaScript gọi API để tải **toàn bộ cách đọc thiết yếu** mà không có phương án lỗi. Nếu mạng chậm, người học cần vẫn biết mình đang đọc bài gì và có cách tiếp tục.

## 23. Tùy chọn ẩn/hiện chú giải và rủi ro khả năng tiếp cận

Trong phần mềm học ngôn ngữ, người học có thể muốn **ẩn furigana để tự luyện đọc**. Đây là chức năng khác với việc cấu trúc ruby.

Một cách cài đặt cần bảo đảm:

1. Mặc định cung cấp nội dung cần thiết trong HTML.
2. Nút bật/tắt có tên và trạng thái rõ ràng.
3. Nếu ẩn chú giải, cần biết người dùng muốn **ẩn về mặt thị giác** hay ẩn khỏi công nghệ hỗ trợ.
4. Chức năng vẫn dùng được bằng bàn phím.
5. Khi JavaScript không chạy, lựa chọn mặc định không làm mất nội dung chính.

Ví dụ **ý tưởng** toggle chú giải:

```html
<button id="toggle-reading"
        type="button"
        aria-pressed="true">
  Hiển thị cách đọc
</button>

<p id="example-words">
  <ruby lang="ja">山<rt>やま</rt></ruby>
  <ruby lang="ja">川<rt>かわ</rt></ruby>
</p>
```

Với button này, `aria-pressed="true"` có nghĩa chế độ đang bật. Tuy nhiên, đoạn HTML trên **chưa cài đặt việc ẩn/hiện**. Nếu thêm JavaScript, phải đổi nội dung hiển thị, trạng thái `aria-pressed` và kết quả đúng lúc; không được chỉ thay thuộc tính ARIA.

Nếu dùng CSS `rt { display: none; }` để ẩn cách đọc, hãy hiểu rằng cách đó có thể ảnh hưởng cách công nghệ hỗ trợ nhìn thấy chú giải, không chỉ ảnh hưởng màn hình. Tùy mục tiêu học, cần phương án **đổi trạng thái khả năng tiếp cận** rõ ràng và kiểm thử, thay vì mặc định ẩn thị giác là vô hại.

Đối với bài HTML cơ bản, một cách đơn giản hơn là **để ruby hiển thị ổn định** và chỉ thêm chế độ luyện tập khi đã có thiết kế tương tác/công nghệ hỗ trợ phù hợp.

## 24. Ruby trong câu văn có dấu câu và xuống dòng

Ruby thường xuất hiện trong văn bản liên tục. Hãy đặt dấu câu **ngoài hoặc trong ruby** theo ngữ nghĩa của thứ cần chú giải.

Ví dụ:

```html
<p>
  Từ <ruby lang="ja">日本<rt>にほん</rt></ruby>
  có thể xuất hiện trong nhiều bài đọc.
</p>
```

Dấu chấm và dấu phẩy của câu tiếng Việt không thuộc phần chữ gốc **日本**, nên không cần đưa vào `<ruby>`.

Một lỗi bố cục là đặt quá nhiều khoảng trắng hoặc xuống dòng giữa các ký tự của một từ:

```html
<!-- Có thể tạo text node chứa khoảng trắng không mong muốn -->
<ruby lang="ja">
  日
  <rt>に</rt>
  本
  <rt>ほん</rt>
</ruby>
```

Đây không hẳn luôn là HTML sai, nhưng whitespace trong mã nguồn có thể tác động cách văn bản được phân tích/hiển thị hoặc xuất hiện khi trích xuất text. Với các cặp ruby ngắn, cách viết gọn giúp tránh khoảng cách ngoài ý muốn:

```html
<ruby lang="ja">日<rt>に</rt>本<rt>ほん</rt></ruby>
```

**Lưu ý học thuật:** Ví dụ này chỉ minh họa cách gắn từng chữ khi có thể chấp nhận phân đoạn theo từ vựng/đối tượng học; không thay mọi từ Nhật thành hai cặp từng ký tự một cách máy móc.

Để diễn đạt câu dài, tách thành những đoạn ruby ngắn, đặt dấu câu của câu theo ngữ cảnh, thử line wrapping ở màn hình hẹp và kiểm tra phóng to chữ.

## 25. Bảng so sánh các cách trình bày cách đọc

| Cách làm | Ưu điểm | Hạn chế/điểm cần chú ý |
| --- | --- | --- |
| `<ruby>字<rt>じ</rt></ruby>` | Quan hệ chữ gốc–chú giải có ngữ nghĩa; trình duyệt có cơ chế dàn ruby. | Hiển thị/đọc bằng công nghệ hỗ trợ khác nhau theo môi trường. |
| `<ruby>字<rp>(</rp><rt>じ</rt><rp>)</rp></ruby>` | Có thêm dấu ngoặc fallback khi môi trường không hỗ trợ ruby. | Không bảo đảm mọi screen reader đọc cùng một cách. |
| `字 (じ)` bằng văn bản thường | Đơn giản, không cần hỗ trợ ruby. | Không có cấu trúc ruby để dàn chú giải phía trên/cạnh chữ. |
| Dùng `title="..."` trên `<span>` | Có thể tạo tooltip ở một số môi trường. | Tooltip không phải chú giải hiển thị ổn định trên cảm ứng hoặc bàn phím; không thay thế ruby. |
| Đưa chữ và cách đọc vào ảnh | Có thể kiểm soát bố cục như một hình tĩnh. | Khó phóng to/đọc/sao chép/tìm kiếm, phụ thuộc tải ảnh, cần văn bản tương đương. |
| Tạo riêng bằng JavaScript sau khi tải API | Linh hoạt với dữ liệu động. | Có thể mất nội dung khi mạng/script lỗi; cần fallback. |

**Khuyến nghị cho học liệu:** Khi cách đọc là một phần tự nhiên của nội dung văn bản, bắt đầu từ **HTML ruby đúng ngữ nghĩa**, không bắt đầu từ ảnh hoặc thao tác JavaScript tùy biến.

## 26. Những lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Đặt `<rt>` ngoài `<ruby>`. | Sai cấu trúc ngữ nghĩa. | Cho `<rt>` vào `<ruby>` cùng chữ gốc. |
| Ghi tiếng Việt dịch nghĩa vào `<rt>` rồi gọi đó là furigana. | Người học nhầm cách đọc với nghĩa. | Ruby cho cách đọc; giải nghĩa bằng văn bản riêng khi phù hợp. |
| Cắt cách đọc của một từ ghép theo số ký tự bất chấp ngôn ngữ. | Tạo quan hệ âm đọc sai. | Chú giải cả từ khi không thể chia đúng. |
| Không khai báo `lang` cho vùng tiếng Nhật trong trang tiếng Việt. | Công nghệ hỗ trợ có thể phát âm không phù hợp. | Dùng `lang="ja"` hoặc mã đúng theo nội dung. |
| Dùng `lang="japanese"` hay mã tự đặt. | Không theo mã ngôn ngữ chuẩn. | Dùng thẻ BCP 47 phù hợp như `ja`. |
| Xóa dấu thanh pinyin để tránh font lỗi. | Mất thông tin phát âm. | Giữ Unicode và kiểm tra font/UTF-8. |
| Tin rằng ruby tự sinh cách đọc từ kanji/hanzi. | Nội dung có thể thiếu hoặc sai. | Tác giả phải cung cấp và kiểm chứng cách đọc. |
| Dùng ảnh chữ gốc–chú giải làm nguồn nội dung duy nhất. | Mất khả năng chọn, tìm kiếm, phóng to khi ảnh lỗi. | Dùng văn bản HTML và ruby. |
| Quên rằng `<rp>` là dấu ngoặc fallback. | Dấu ngoặc đặt sai vị trí hoặc chú giải lẫn trong văn bản. | Đặt `<rp>` ngay trước/sau `<rt>`. |
| Dùng `<rb>`/`<rtc>` làm mặc định cho bài đơn giản. | Cấu trúc phức tạp, không được khuyến nghị cho dự án mới. | Dùng `<ruby>` + `<rt>` + `<rp>` nếu cần. |
| Dùng `ruby-position: inter-character` rồi hứa mọi trình duyệt hiện zhuyin hoàn hảo. | Hỗ trợ chưa đồng nhất, dấu thanh có thể lệch. | Kiểm thử thiết bị và thiết kế fallback. |
| Cố định chiều cao dòng nhỏ, cắt mất `rt`. | Người học không đọc được cách đọc. | Cho dòng đủ khoảng trống, thử khi zoom. |
| Dùng CSS `display:none` trên `rt` mà không xét trợ năng. | Có thể ẩn chú giải khỏi công nghệ hỗ trợ. | Thiết kế chế độ luyện tập với kiểm thử rõ ràng. |
| Tin rằng `ruby.textContent` chỉ là chữ gốc. | Trích xuất từ vựng sai vì lẫn chú giải/dấu ngoặc. | Quản lý dữ liệu gốc/reading tách biệt. |
| Chỉ tải ruby sau API, HTML ban đầu rỗng. | Mất học liệu khi mạng lỗi. | Render HTML nền hoặc fallback server-side. |
| Gắn `aria-label` tùy tiện lên mọi ruby. | Có nguy cơ đọc lặp hoặc thay đổi tên truy cập không mong muốn. | Dùng markup chuẩn, lang đúng và thử với trình đọc màn hình. |

## 27. Tình huống tổng hợp: trang từ vựng Nhật–Trung cho người học tiếng Việt

Giả sử một trang giới thiệu các ví dụ **độc lập**: từ tiếng Nhật “ngày mai”, từ tiếng Nhật “chữ Hán”, từ tiếng Trung “trường học” và ký hiệu zhuyin. Người học cần thấy **chữ gốc, cách đọc và nghĩa tiếng Việt** mà không phải cài font chuyên biệt hoặc bật JavaScript để bắt đầu.

Một trang HTML mẫu:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Học cách đọc chữ Đông Á</title>
  <style>
    body {
      font-family: system-ui, sans-serif;
      line-height: 1.8;
    }

    .vocabulary {
      max-width: 40rem;
      margin-inline: auto;
      padding: 1rem;
    }

    .vocabulary li {
      margin-block: 1rem;
    }

    .vocabulary ruby {
      ruby-position: over;
      font-size: 1.2rem;
    }

    .vocabulary rt {
      font-size: 0.8em;
    }
  </style>
</head>
<body>
  <main class="vocabulary">
    <h1>Chú giải cách đọc</h1>
    <p>
      Chữ gốc và cách đọc nằm trong cùng cấu trúc ruby.
      Nghĩa tiếng Việt được viết riêng.
    </p>

    <h2>Tiếng Nhật</h2>
    <ul>
      <li>
        <ruby lang="ja">明日<rp>(</rp><rt>あした</rt><rp>)</rp></ruby>
        — ngày mai.
      </li>
      <li>
        <ruby lang="ja">漢字<rp>(</rp><rt>かんじ</rt><rp>)</rp></ruby>
        — chữ Hán trong tiếng Nhật.
      </li>
    </ul>

    <h2>Tiếng Trung</h2>
    <ul>
      <li>
        <ruby lang="zh-Hans">学校<rp>(</rp><rt lang="zh-Latn">xuéxiào</rt><rp>)</rp></ruby>
        — trường học.
      </li>
      <li>
        <ruby lang="zh-Hant">漢字<rp>(</rp><rt>ㄏㄢˋ ㄗˋ</rt><rp>)</rp></ruby>
        — chữ Hán, có chú giải zhuyin.
      </li>
    </ul>

    <p>
      <a href="/tu-vung">Quay lại danh mục từ vựng</a>
    </p>
  </main>
</body>
</html>
```

### Vì sao ví dụ này phù hợp với mục tiêu module?

- **Ngữ nghĩa:** Có `main`, heading, danh sách và liên kết thật.
- **Quốc tế hóa:** Có `lang="vi"` cho trang và `lang` trên các vùng ngoại ngữ.
- **Cách đọc:** Dùng `<ruby>`/`<rt>` đúng quan hệ chữ gốc–chú giải.
- **Fallback:** `<rp>` chứa dấu ngoặc khi môi trường không hiển thị ruby theo cách chuyên biệt.
- **Không phụ thuộc script:** Nội dung chính đã có ngay trong HTML.
- **Khả năng tiếp cận:** Chữ gốc, cách đọc và nghĩa đều là văn bản; vẫn cần kiểm thử screen reader thực tế.
- **Tải chậm:** Nếu CSS chưa có, chữ và chú giải không biến mất; nếu font web không tải, hệ thống còn có cơ hội thay thế bằng font sẵn có.
- **Điều hướng:** Liên kết quay lại có `href` thật; máy chủ cần phục vụ tài nguyên đích để liên kết hoạt động.

**Điểm kiểm thử:** Trang này chưa đảm bảo zhuyin sẽ nằm theo chiều dọc cạnh từng chữ ở mọi trình duyệt. Nếu đó là yêu cầu bắt buộc, cần thêm kiểm thử CSS chuyên sâu và phương án tài liệu phù hợp.

## 28. Kiểm thử trong trình duyệt và công nghệ hỗ trợ

Đừng chỉ nhìn ảnh chụp rồi kết luận ruby đã đúng. Hãy kiểm tra theo bốn lớp:

### A. Cấu trúc HTML và DOM

Với:

```html
<ruby id="ruby-test" lang="ja">日本<rp>(</rp><rt>にほん</rt><rp>)</rp></ruby>
```

Trong Console:

```javascript
const el = document.querySelector("#ruby-test");

el.tagName;
// "RUBY"

el.lang;
// "ja"

el.querySelector("rt")?.textContent;
// "にほん"

el.querySelectorAll("rp").length;
// 2

el.textContent;
// Bao gồm cả chữ gốc và nội dung rt/rp.
```

Kiểm tra rằng cách đọc đang thật sự nằm trong `rt` chứ không bị lỗi mã hóa.

### B. Khả năng hiển thị

- Chú giải có nằm cạnh hoặc trên đúng chữ gốc không?
- Có bị chạm, chồng chữ hoặc cắt khi tăng cỡ chữ không?
- Pinyin giữ dấu thanh đầy đủ không?
- Kana và zhuyin có glyph hiển thị đúng không?
- Khi tắt CSS, văn bản có còn dễ hiểu không?
- Khi chọn phông khác, chú giải có bị lệch hoặc quá nhỏ không?
- Màn hình điện thoại có yêu cầu cuộn ngang vô lý không?

### C. Không tải tài nguyên

- Chặn file CSS: HTML nội dung còn không?
- Chặn script: từ vựng còn tồn tại không?
- Mô phỏng mạng chậm: chữ gốc có xuất hiện trước khi script hoàn tất không?
- Nếu font web lỗi: có font fallback dùng được không?
- Nếu link giải thích mở trang khác, thông tin cách đọc cơ bản có vẫn nằm ngay ở trang hiện tại không?

### D. Công nghệ hỗ trợ

- Thử điều hướng đoạn văn bằng trình đọc màn hình.
- Quan sát nó đọc chữ gốc và `rt` theo thứ tự nào, có lặp hoặc bỏ chú giải không.
- Kiểm tra thay đổi `lang` khi đọc từ tiếng Việt sang tiếng Nhật/Trung.
- Thử phóng to 200% và chế độ tăng cỡ chữ của hệ điều hành.
- Với người học cần phát âm chính xác, kiểm tra họ có thể **xác định cách đọc** ngay cả khi trình đọc màn hình không cung cấp chú giải như dự kiến không.

DevTools cho phép kiểm tra DOM, nhưng **không thay thế được kiểm thử với công nghệ hỗ trợ thực tế**.

## 29. Bài thực hành: viết ruby và chọn phạm vi chú giải

Các câu hỏi dưới đây là tình huống **độc lập**, không cần truy cập mạng hay dịch vụ ngoài. Đề sử dụng cách đọc đã được cho sẵn để bạn tập trung vào HTML.

**Bài A — Cú pháp cơ bản:** Viết markup cho từ tiếng Nhật `山` đọc `やま` bằng `<ruby>` và `<rt>`. Khai báo `lang` thích hợp.

**Bài B — Fallback:** Viết lại từ `日本` đọc `にほん` với `<rp>` để môi trường không hỗ trợ ruby có thể thấy cặp dấu ngoặc.

**Bài C — Cả từ hay từng chữ:** Với `今日` đọc `きょう`, nên gắn `<rt>` cho cả từ hay tự chia theo từng ký tự? Giải thích.

**Bài D — Hai cặp trong một ruby:** Với `漢字`, giả định bài giảng muốn chỉ ra `漢 → かん` và `字 → じ`. Viết HTML có hai `<rt>` tương ứng.

**Bài E — Trang tiếng Việt:** Trang có `<html lang="vi">`, chứa từ tiếng Trung giản thể `学校` đọc pinyin `xuéxiào`. Viết markup và đặt `lang` cho phần ngoại ngữ/chú giải Latin.

**Bài F — Dịch nghĩa:** Bạn cần trình bày `猫` đọc `ねこ`, nghĩa tiếng Việt là “mèo”. Phần nào nên nằm trong `<rt>` và phần nào nên là văn bản giải nghĩa riêng?

**Bài G — Đọc mã DOM:** Với mã `<ruby>日本<rp>(</rp><rt>にほん</rt><rp>)</rp></ruby>`, liệu `ruby.textContent` chỉ là `日本` không? Giải thích cách ứng dụng nên lưu dữ liệu từ vựng.

**Bài H — Không có JavaScript:** Trang chỉ có `<div id="words"></div>` và script tạo toàn bộ ruby. Khi script lỗi, điều gì xảy ra? Đề xuất sửa HTML nền.

**Bài I — CSS:** Muốn chú giải ở trên chữ gốc, nên dùng giá trị CSS nào? Có nên mặc định `ruby-position: inter-character` luôn hiển thị zhuyin chuẩn trong mọi trình duyệt?

**Bài J — Kiểm thử trợ năng:** Một trình đọc màn hình đọc chữ gốc nhưng bỏ qua chú giải `rt`. Có thể nói “HTML ruby chắc chắn sai” chỉ dựa vào hiện tượng đó không? Nêu ba bước kiểm tra.

### Đáp án tự đối chiếu

**Bài A:**

```html
<ruby lang="ja">山<rt>やま</rt></ruby>
```

**Bài B:**

```html
<ruby lang="ja">日本<rp>(</rp><rt>にほん</rt><rp>)</rp></ruby>
```

`<rp>` tạo dấu ngoặc dự phòng, không thay `<rt>`.

**Bài C:** Nên gắn cho **cả từ**:

```html
<ruby lang="ja">今日<rt>きょう</rt></ruby>
```

Không tự chia `きょう` thành hai âm không có cơ sở ngôn ngữ chỉ vì có hai chữ Hán.

**Bài D:**

```html
<ruby lang="ja">漢<rt>かん</rt>字<rt>じ</rt></ruby>
```

Hai cặp giúp học tương ứng từng ký tự khi cách phân tách đúng với dữ liệu học.

**Bài E:**

```html
<p>
  Trường học trong tiếng Trung:
  <ruby lang="zh-Hans">学校<rt lang="zh-Latn">xuéxiào</rt></ruby>.
</p>
```

**Bài F:**

```html
<p>
  <ruby lang="ja">猫<rt>ねこ</rt></ruby>
  nghĩa là “mèo”.
</p>
```

`ねこ` là **cách đọc**; “mèo” là **nghĩa tiếng Việt**, nên được giải thích riêng.

**Bài G:** Không. `textContent` chứa cả văn bản gốc, chú giải và dấu ngoặc của `rp` trong cây DOM. Đối với ứng dụng từ vựng, giữ `writing` và `reading` thành hai trường dữ liệu rõ ràng rồi render markup từ dữ liệu, thay vì lấy `ruby.textContent` làm chữ gốc.

**Bài H:** Nếu script lỗi, `div` rỗng khiến học liệu mất nội dung. Nên đưa từ vựng thiết yếu trực tiếp vào HTML, ví dụ:

```html
<div id="words">
  <p>
    <ruby lang="ja">日本<rp>(</rp><rt>にほん</rt><rp>)</rp></ruby>
    — Nhật Bản.
  </p>
</div>
```

JavaScript chỉ bổ sung chức năng lọc hoặc luyện tập; khi không chạy, người học vẫn đọc được.

**Bài I:** Dùng `ruby-position: over` cho mục đích dàn trên chữ gốc trong văn bản ngang. `inter-character` phục vụ hướng đặt chú giải cạnh ký tự (đặc biệt zhuyin), nhưng hỗ trợ thực tế khác nhau; không thể mặc định mọi trình duyệt căn đúng ký hiệu và dấu thanh.

**Bài J:** Không nhất thiết. Cần: (1) kiểm tra DOM có `<ruby>`/`<rt>` đúng và `lang` phù hợp; (2) thử trình duyệt/trình đọc màn hình khác để biết vấn đề hỗ trợ; (3) kiểm tra cách đọc vẫn có đường truy cập bằng văn bản và quyết định có cần lời giải thích bổ sung hay không.

## 30. Checklist trước khi xuất bản học liệu ruby

- Nội dung có thực sự cần **chú giải cách đọc** của chữ gốc, hay chỉ cần một lời giải nghĩa thông thường?
- Có đặt `<rt>` **trong** `<ruby>` và tương ứng đúng đoạn chữ gốc?
- Đã chọn phạm vi chú giải theo **từ/cụm có nghĩa**, không chia bừa theo số ký tự?
- Cách đọc đã được kiểm tra về ngôn ngữ, phương ngữ, ngữ cảnh, tên riêng và dấu thanh chưa?
- Nếu cần fallback, đã đặt `<rp>` trước/sau `<rt>` với dấu ngoặc rõ ràng?
- Có tránh dùng `<rb>`/`<rtc>` làm cấu trúc mặc định cho mã mới?
- Trang có `lang` chủ đạo phù hợp, các vùng tiếng Nhật/Trung có `lang` chính xác?
- Với pinyin, có giữ đúng các dấu thanh và giải thích hệ phiên âm khi cần?
- Với zhuyin, có thử tính tương thích của cách đặt ký hiệu, không hứa CSS hoạt động hoàn hảo trên mọi browser?
- Nội dung có UTF-8, phông dự phòng và không làm mất kana/hanzi/zhuyin khi font web lỗi?
- Khi CSS không tải, người học có còn đọc được chữ gốc và cách đọc?
- Khi JavaScript không tải hoặc API thất bại, học liệu thiết yếu có sẵn trong HTML nền?
- Chú giải có đủ lớn, không bị chồng/cắt khi zoom hoặc dùng điện thoại?
- Có tránh đưa văn bản chỉ vào ảnh/tooltip/pseudo-element thay cho markup thật?
- Nếu dùng chế độ ẩn/hiện furigana, đã đồng bộ giao diện, trạng thái nút và trợ năng?
- Đã thử ít nhất một tổ hợp trình duyệt và trình đọc màn hình, không giả định mọi thiết bị sẽ đọc `rt` giống nhau?
- Khi trích xuất dữ liệu, có phân biệt chữ gốc với `rt` và `rp` thay vì đọc nhầm `textContent`?
- Các liên kết/tài liệu bổ sung vẫn hoạt động và không phải điều kiện bắt buộc để hiểu cách đọc quan trọng?
- Có giữ nghĩa tiếng Việt tách biệt với phiên âm để tránh người học hiểu sai chức năng ruby?
- Đã kiểm tra tính đúng ngữ nghĩa, trình bày, khả năng tiếp cận và phương án dự phòng trước khi phát hành?

## 31. Tài liệu chuẩn để đọc thêm

Các tài liệu dưới đây giúp đối chiếu cú pháp, hành vi và giới hạn triển khai. Bài học vẫn đầy đủ thông tin cơ bản mà không bắt buộc mở liên kết.

- [HTML Living Standard — `ruby`, `rt` và `rp`](https://html.spec.whatwg.org/multipage/text-level-semantics.html#the-ruby-element): mô tả ngữ nghĩa và mô hình nội dung HTML.
- [MDN — `<ruby>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/ruby): cú pháp và ví dụ.
- [MDN — `<rt>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/rt): phần văn bản chú giải.
- [MDN — `<rp>`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/rp): dấu ngoặc fallback.
- [W3C Internationalization — Ruby Markup](https://www.w3.org/International/articles/ruby/markup): các kiểu chú giải trong văn bản Đông Á.
- [W3C Internationalization — Ruby Styling](https://www.w3.org/International/articles/ruby/styling): vị trí và các vấn đề tương thích.
- [W3C WAI — Using the ruby element](https://www.w3.org/WAI/WCAG21/Techniques/html/H62.html): góc nhìn khả năng tiếp cận.

**Ghi nhớ:** `<ruby>` đánh dấu **quan hệ giữa chữ gốc và chú giải**, `<rt>` chứa **cách đọc hoặc chú giải ngắn**, còn `<rp>` tùy chọn cung cấp **dấu ngoặc dự phòng**. Ruby đặc biệt hữu ích cho furigana tiếng Nhật, pinyin và zhuyin tiếng Trung, nhưng **không tự dịch, không tự phát âm hoặc tạo chú giải đúng**. Hãy chọn phạm vi từ/cụm theo ngôn ngữ, khai báo `lang` chính xác, giữ Unicode và nội dung văn bản thật, kiểm tra CSS và công nghệ hỗ trợ, đồng thời bảo đảm người học vẫn đọc được bài khi script, phông web hoặc mạng gặp lỗi.
