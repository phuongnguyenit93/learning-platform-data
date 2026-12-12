# Checklist hợp đồng, cấu trúc, khả năng mở rộng và kiểm thử trước khi hoàn tất

Một iterator có thể chạy đúng với ví dụ đơn giản nhưng vẫn có lỗi khi danh sách rỗng, khi xóa liên tiếp, khi collection thay đổi hoặc khi có nhiều iterator cùng tồn tại. Trước khi hoàn tất một implementation theo mẫu thiết kế **Iterator**, cần đánh giá đồng thời hợp đồng API, cấu trúc dữ liệu, khả năng mở rộng, độ phức tạp và chất lượng kiểm thử.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mục tiêu là để mã sử dụng duyệt tuần tự các phần tử mà không cần biết cách lưu trữ bên trong. Checklist dưới đây giúp người viết và người review xác nhận rằng abstraction này thực sự che giấu chi tiết triển khai, đồng thời giữ hành vi dễ dự đoán khi collection được thay đổi.

Sau bài học, bạn có thể:

- Đối chiếu implementation với hợp đồng `Iterable`, `Iterator` và `ListIterator`.
- Kiểm tra bất biến của cấu trúc lưu trữ và trạng thái con trỏ sau từng thao tác.
- Đánh giá API có đủ khả năng mở rộng mà không để lộ chi tiết nội bộ.
- Nhận diện rủi ro khi collection thay đổi trong lúc duyệt và khi nhiều luồng truy cập.
- Lập ma trận kiểm thử cho trường hợp bình thường, biên, lỗi và hiệu năng.
- Đưa ra quyết định review có căn cứ trước khi đánh dấu công việc hoàn tất.

## 1. Review theo từng lớp trách nhiệm

Không nên chỉ chạy một ví dụ rồi kết luận iterator đã hoàn thiện. Hãy review theo thứ tự từ hợp đồng bên ngoài đến trạng thái bên trong, sau đó mới xem xét khả năng mở rộng và hiệu năng.

| Lớp review | Câu hỏi chính | Bằng chứng cần có |
|---|---|---|
| Hợp đồng API | Mỗi phương thức có đúng hành vi và ngoại lệ được mô tả không? | Kiểm thử lời gọi hợp lệ, không hợp lệ và tại biên |
| Cấu trúc dữ liệu | Mọi thao tác có giữ đúng liên kết, kích thước và vị trí con trỏ không? | Bất biến được kiểm tra sau thao tác thêm/xóa |
| Tách biệt abstraction | Mã sử dụng có phụ thuộc vào nút, mảng hoặc chỉ số nội bộ không? | Ví dụ dùng `Iterable` và `Iterator` qua kiểu giao diện |
| Khả năng mở rộng | API có cho phép thêm implementation mà không phá mã gọi không? | Hợp đồng rõ, generic đúng và không lộ trạng thái nội bộ |
| Đồng thời và thay đổi | Hành vi khi sửa collection trong lúc duyệt có được xác định không? | Kiểm thử fail-fast hoặc chính sách nhất quán được tài liệu hóa |
| Hiệu năng | Chi phí duyệt, tìm và xóa có phù hợp với cách dùng dự kiến không? | Phân tích Big-O và benchmark khi cần |
| Kiểm thử | Các trường hợp biên và chuỗi thao tác có được bao phủ không? | Test matrix, kiểm thử mô hình và kết quả tái lập được |

Một review tốt phải chỉ ra được bằng chứng cho từng lớp. Nếu một quyết định phụ thuộc vào implementation cụ thể, hãy ghi rõ implementation đó thay vì khái quát thành quy tắc cho mọi `Iterator`.

## 2. Checklist hợp đồng Iterator và Iterable

`Iterable<E>` cho phép đối tượng cung cấp một `Iterator<E>`. `Iterator<E>` định nghĩa cách kiểm tra và lấy phần tử tiếp theo. Các điểm sau cần được xác minh:

| Thành phần | Hành vi cần xác nhận | Lỗi thường gặp |
|---|---|---|
| `iterator()` | Tạo iterator ở vị trí bắt đầu theo hợp đồng collection | Dùng chung một iterator mutable cho mọi lượt duyệt |
| `hasNext()` | Trả lời còn phần tử hay không và không tiêu thụ phần tử | Tăng con trỏ ngay trong `hasNext()` |
| `next()` | Trả về đúng phần tử tiếp theo và tiến trạng thái đúng một bước | Bỏ qua phần tử hoặc trả lại cùng phần tử ngoài ý muốn |
| `next()` khi hết | Ném `NoSuchElementException` | Trả về `null` làm lẫn phần tử null với hết dữ liệu |
| `remove()` | Nếu hỗ trợ, xóa phần tử được trả về gần nhất bởi `next()` | Xóa sai phần tử hoặc cho phép xóa lặp lại |
| `remove()` khi không hợp lệ | Ném `IllegalStateException` theo hợp đồng khi chưa có phần tử hợp lệ hoặc đã xóa rồi | Cho phép gọi trước `next()` hoặc gọi hai lần liên tiếp |
| Thao tác không hỗ trợ | Ném `UnsupportedOperationException` khi API không hỗ trợ thay đổi | Công bố khả năng xóa nhưng implementation không thực hiện được |

Một số iterator chỉ hỗ trợ đọc. Theo hợp đồng Java, `remove()` là thao tác tùy chọn; implementation không hỗ trợ có thể ném `UnsupportedOperationException`. Tài liệu API phải nói rõ khả năng này để mã gọi không dựa vào một hành vi chưa được cam kết.

Các câu hỏi review nên bao gồm:

- Gọi `hasNext()` nhiều lần trước `next()` có cho cùng một kết quả mà không thay đổi trạng thái không?
- Mỗi lần `next()` có trả về đúng một phần tử theo thứ tự duyệt không?
- Khi hết phần tử, `next()` có ném `NoSuchElementException` không?
- Nếu hỗ trợ `remove()`, phương thức có chỉ xóa phần tử vừa được trả về và chỉ cho phép xóa một lần cho mỗi lần `next()` không?
- Mỗi lần gọi `iterator()` có tạo trạng thái duyệt độc lập theo thiết kế không?
- Vòng lặp for-each có hoạt động thông qua `Iterable` mà không cần truy cập cấu trúc nội bộ không?

Ví dụ kiểm tra cơ bản cho một collection có thể xóa:

```java
List<Integer> values = new ArrayList<>(List.of(10, 20));
Iterator<Integer> iterator = values.iterator();

assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext()); // Không tiêu thụ phần tử.
assertEquals(10, iterator.next());
iterator.remove();              // Xóa đúng phần tử vừa trả về.
assertThrows(IllegalStateException.class, iterator::remove);
assertEquals(20, iterator.next());
assertThrows(NoSuchElementException.class, iterator::next);
assertEquals(List.of(20), values);
```

Với iterator chỉ đọc, hãy thay phần kiểm tra `remove()` bằng kiểm thử `UnsupportedOperationException` trên một collection có hợp đồng không hỗ trợ xóa.

## 3. Checklist bất biến của cấu trúc dữ liệu

Iterator thường chỉ là lớp nhìn thấy được của một collection. Nếu cấu trúc bên dưới sai, iterator không thể sửa được lỗi đó. Hãy xác định bất biến riêng cho implementation và kiểm tra sau mọi thao tác làm thay đổi cấu trúc.

### Danh sách liên kết đơn

- Danh sách rỗng khi và chỉ khi `head == null`, `tail == null` và `size == 0`.
- Nếu danh sách không rỗng, `head` và `tail` đều tồn tại.
- `tail.next == null`.
- Số nút đi được từ `head` bằng `size`; không có chu trình.
- Xóa đầu cập nhật `head`; xóa cuối cập nhật `tail`; xóa nút duy nhất đặt cả hai về `null`.
- Iterator giữ đúng nút kế tiếp và nút đứng trước cần thiết cho thao tác xóa.

### Danh sách liên kết đôi

- `head.prev == null` và `tail.next == null` khi danh sách không rỗng.
- Với mỗi cặp nút liền kề `a` và `b`, phải có `a.next == b` đồng thời `b.prev == a`.
- Số nút đếm xuôi và đếm ngược đều bằng `size`.
- Xóa hoặc chèn một nút phải cập nhật cả hai chiều liên kết.
- `ListIterator` phải giữ đúng vị trí giữa hai phần tử khi đổi hướng hoặc thay đổi danh sách.

### Mảng hoặc ArrayList

- `size` nằm trong khoảng từ `0` đến dung lượng mảng.
- Chỉ vùng phần tử đang có hiệu lực được xem là dữ liệu của collection; dung lượng dự phòng không phải kích thước logic.
- Xóa phần tử phải dồn phần tử phía sau đúng một vị trí và cập nhật `size`.
- Iterator không được bỏ qua hoặc lặp phần tử sau khi xóa trong lúc duyệt.
- Mở rộng dung lượng không được làm thay đổi thứ tự phần tử quan sát được.

### Trạng thái iterator

Hãy vẽ hoặc ghi lại trạng thái trước và sau mỗi thao tác quan trọng. Với iterator trên danh sách liên kết đơn, có thể cần `nextNode`, `nextPrev`, `lastReturned` và `lastReturnedPrev`. Với iterator trên mảng, thường có chỉ số phần tử tiếp theo và trạng thái phần tử vừa trả về. Cấu trúc trường có thể khác nhau, nhưng phải trả lời được:

1. Phần tử tiếp theo là phần tử nào?
2. Phần tử nào vừa được trả về và còn đủ điều kiện để xóa?
3. Nếu xóa phần tử vừa trả về, vị trí duyệt tiếp theo có thay đổi không?
4. Nếu collection rỗng đi hoặc mất phần tử cuối, trạng thái đầu/cuối có còn nhất quán không?

Đừng chỉ kiểm tra giá trị cuối cùng của danh sách. Một `tail` sai có thể chưa làm lượt duyệt hiện tại thất bại nhưng sẽ làm lần thêm tiếp theo nối sai nút. Một bộ đếm `size` sai có thể khiến lỗi chỉ lộ ra khi gọi `isEmpty()` hoặc khi cấp phát lại mảng.

## 4. Checklist chất lượng API và khả năng mở rộng

Mục đích của Iterator là tách mã sử dụng khỏi cách lưu trữ. API đạt yêu cầu khi có thể thay đổi implementation mà không buộc mọi đoạn mã gọi phải viết lại.

### Giữ abstraction ổn định

- Mã gọi nhận `Iterable<E>`, `Iterator<E>` hoặc `ListIterator<E>` khi chỉ cần hợp đồng tương ứng.
- Không trả về `Node`, mảng nội bộ hoặc tham chiếu có thể sửa trực tiếp cấu trúc lưu trữ.
- Không yêu cầu mã gọi biết chỉ số hoặc liên kết nội bộ nếu thao tác chỉ cần duyệt tuần tự.
- Dùng generic để giữ kiểu phần tử; tránh raw type và ép kiểu không cần thiết.
- Mỗi iterator quản lý trạng thái duyệt của riêng nó; không lưu con trỏ duyệt dùng chung trong collection.

### Chọn đúng mức API

| Nhu cầu của người dùng | Abstraction phù hợp | Cân nhắc khi review |
|---|---|---|
| Chỉ duyệt tuần tự | `Iterable<E>` / `Iterator<E>` | API đơn giản, có thể dùng for-each |
| Duyệt hai chiều hoặc chèn/thay thế tại vị trí duyệt | `ListIterator<E>` | Kiểm tra hợp đồng cursor, `add`, `set`, `remove` |
| Đọc dữ liệu nhưng không sửa collection | Iterator chỉ đọc | Tài liệu rõ `remove()` không hỗ trợ |
| Duyệt snapshot hoặc dữ liệu thay đổi đồng thời | Collection có chính sách snapshot/weakly consistent phù hợp | Xác định rõ dữ liệu nhìn thấy trong lượt duyệt |

Không nên triển khai `ListIterator` nếu ứng dụng chỉ cần đi tới. Mỗi phương thức bổ sung tạo thêm trạng thái và quy tắc phải duy trì. Ngược lại, nếu API công bố `ListIterator`, phải kiểm tra đầy đủ cả đổi hướng, chỉ số con trỏ và các chuỗi thao tác thay đổi.

### Mở rộng implementation mà không phá hợp đồng

- Có thể thêm implementation collection mới mà mã gọi qua interface vẫn hoạt động.
- Tài liệu nêu rõ thứ tự duyệt: thứ tự chèn, thứ tự tự nhiên, thứ tự khóa hay thứ tự khác.
- Tài liệu nêu rõ khả năng null, khả năng sửa đổi và ngoại lệ có thể phát sinh.
- Tài liệu độ phức tạp của các thao tác quan trọng, đặc biệt là `next()` và `remove()`.
- Tránh cam kết chi tiết nội bộ như cách cấp phát mảng hoặc cách bố trí nút nếu đó không phải yêu cầu của API.
- Nếu cần thay đổi hợp đồng, đánh giá ảnh hưởng tới mã gọi và test trước khi phát hành.

## 5. Checklist thay đổi collection và duyệt đồng thời

Java collection có thể quy định iterator fail-fast, snapshot hoặc weakly consistent tùy implementation. Không được giả định tất cả iterator có cùng hành vi khi collection thay đổi.

Với iterator fail-fast như iterator của `ArrayList` và `LinkedList`:

- Thay đổi cấu trúc thông qua chính iterator khi thao tác đó được hỗ trợ.
- Thay đổi cấu trúc trực tiếp trên collection trong khi duyệt có thể khiến một thao tác iterator tiếp theo ném `ConcurrentModificationException`.
- `set()` thay giá trị tại vị trí trong `List` thường không phải thay đổi cấu trúc; `add()` và `remove()` làm thay đổi kích thước thường là thay đổi cấu trúc.
- Cơ chế fail-fast chỉ là best-effort, không phải bảo đảm phát hiện mọi sửa đổi.
- `ConcurrentModificationException` không phải khóa và không làm collection trở nên thread-safe.

Khi review, hãy hỏi:

1. Có đoạn mã nào gọi `collection.add()` hoặc `collection.remove()` trong lúc iterator đang hoạt động không?
2. Nếu có nhiều luồng, quyền sở hữu và đồng bộ hóa collection được quy định ở đâu?
3. Ứng dụng cần nhìn thấy dữ liệu mới trong cùng lượt duyệt, hay cần snapshot ổn định?
4. Có thể dùng `removeIf`, iterator riêng hoặc một collection phù hợp hơn để thể hiện ý định không?
5. Test có phân biệt được thay đổi do iterator thực hiện với thay đổi từ bên ngoài không?

Không bắt test phải luôn nhận `ConcurrentModificationException` trong mọi tình huống sửa đổi đồng thời. Đây là cơ chế phát hiện lỗi theo kiểu best-effort; test nên kiểm tra hợp đồng được tài liệu hóa của implementation cụ thể.

## 6. Checklist độ phức tạp và hiệu năng

Đánh giá hiệu năng cần tách chi phí tìm vị trí khỏi chi phí thao tác tại vị trí đó.

| Thao tác | Mảng / `ArrayList` | Danh sách liên kết |
|---|---|---|
| Duyệt toàn bộ | `O(n)` | `O(n)` |
| Lấy phần tử theo chỉ số | `O(1)` với mảng và `ArrayList` | `O(n)` với `LinkedList` |
| Xóa phần tử cuối đã xác định | `O(1)` với `ArrayList` | `O(1)` nếu giữ `tail` hoặc dùng danh sách liên kết đôi |
| Xóa tại vị trí iterator hiện tại | Có thể `O(n)` do dịch phần tử phía sau | Có thể `O(1)` khi iterator giữ đủ liên kết cần thiết |
| Duyệt và xóa nhiều phần tử | Xóa lặp lại có thể thành `O(n²)` | Có thể `O(n)` nếu mỗi lần tháo nút là `O(1)` |

Khi review một tuyên bố hiệu năng, hãy kiểm tra điều kiện đi kèm. Xóa nút của danh sách liên kết chỉ là `O(1)` khi đã xác định nút và có đủ thông tin để nối lại liên kết. Tìm nút theo giá trị hoặc chỉ số vẫn có thể tốn `O(n)`. Với `ArrayList`, xóa cuối không phải dịch chuyển; xóa giữa có thể phải dồn một đoạn phần tử.

Các điểm cần xem xét thêm:

- Iterator có cấp phát đối tượng hoặc tạo bản sao collection không cần thiết không?
- `hasNext()` và `next()` có giữ chi phí hằng số như mong đợi không?
- Mỗi lần xóa có lặp lại thao tác tìm kiếm từ đầu danh sách không?
- Có lưu dư thừa nhiều tham chiếu làm tăng bộ nhớ mà không cần thiết không?
- Dữ liệu có đủ lớn và đủ đại diện để benchmark có ý nghĩa không?

Không dùng một phép đo `System.nanoTime()` đơn lẻ để kết luận. Nếu cần so sánh hiệu năng Java nghiêm túc, hãy dùng JMH, chạy đủ warm-up và nhiều lần đo, dùng dữ liệu tương đương và tách riêng thời gian tạo collection khỏi thời gian duyệt/xóa. Big-O giải thích xu hướng tăng theo `n`; benchmark giúp hiểu hằng số, cache và chi phí cấp phát trong môi trường thực tế.

## 7. Ma trận kiểm thử trước khi hoàn tất

Ma trận dưới đây là điểm khởi đầu cho một implementation iterator. Điều chỉnh theo khả năng mà API thực sự công bố.

| Nhóm | Trường hợp | Kết quả cần xác nhận |
|---|---|---|
| Rỗng | Tạo iterator trên collection rỗng | `hasNext()` là `false`; `next()` ném `NoSuchElementException` |
| Một phần tử | Duyệt hết một phần tử | Trả đúng phần tử, sau đó hết |
| Thứ tự | Nhiều phần tử khác nhau | Không lặp, không bỏ sót, đúng thứ tự đã cam kết |
| Kiểm tra lặp | Gọi `hasNext()` nhiều lần | Không làm thay đổi phần tử tiếp theo |
| Xóa đầu | Xóa phần tử đầu khi duyệt | Head/cursor và kích thước đúng |
| Xóa giữa | Xóa một phần tử ở giữa | Liên kết hoặc phần tử dịch chuyển đúng |
| Xóa cuối | Xóa phần tử cuối | Tail và trạng thái hết dữ liệu đúng |
| Xóa liên tiếp | Xóa hai hoặc nhiều phần tử liền nhau | Không bỏ qua phần tử kế tiếp |
| Hợp đồng remove | Gọi trước `next()` hoặc gọi hai lần | `IllegalStateException` khi thao tác được hỗ trợ |
| Không hỗ trợ sửa | Gọi thao tác tùy chọn trên iterator chỉ đọc | `UnsupportedOperationException` theo hợp đồng |
| Đổi hướng | `next()` rồi `previous()` và ngược lại | Phần tử và cursor đúng với `ListIterator` |
| Chỉ số | Đầu, giữa, cuối và sau add/remove | `nextIndex()` / `previousIndex()` đúng |
| Nhiều iterator | Tạo hai iterator trên cùng collection | Trạng thái duyệt độc lập theo thiết kế |
| Thay đổi bên ngoài | Thêm/xóa collection khi iterator đang mở | Hành vi đúng với chính sách đã công bố |
| Null | Collection cho phép `null` | Không nhầm phần tử null với hết dữ liệu |
| Dữ liệu lớn | Duyệt collection có nhiều phần tử | Không tràn ngăn xếp, không bỏ sót; hiệu năng hợp lý |

### Kiểm thử nhiều iterator độc lập

Một lỗi thiết kế thường gặp là đặt chỉ số duyệt trong collection thay vì trong từng iterator. Khi đó hai vòng lặp có thể ảnh hưởng lẫn nhau. Kiểm thử sau giúp phát hiện lỗi này:

```java
List<String> values = new ArrayList<>(List.of("A", "B", "C"));
Iterator<String> first = values.iterator();
Iterator<String> second = values.iterator();

assertEquals("A", first.next());
assertEquals("A", second.next());
assertEquals("B", first.next());
assertEquals("B", second.next());
```

Hai iterator có thể cùng bắt đầu ở đầu danh sách mà không chia sẻ cursor. Nếu collection có chính sách đặc biệt khác, chính sách đó phải được mô tả và kiểm thử tương ứng.

### Kiểm thử theo mô hình tham chiếu

Với collection tự cài đặt, hãy dùng một `ArrayList` làm mô hình tham chiếu. Tạo chuỗi thao tác thêm, duyệt và xóa có thể tái lập bằng seed cố định; sau mỗi thao tác, so sánh nội dung, `size` và trạng thái rỗng của hai cấu trúc. Với danh sách liên kết, kiểm tra thêm bất biến head/tail và liên kết. Cách này giúp phát hiện lỗi chỉ xuất hiện sau một chuỗi thao tác dài mà ví dụ thủ công chưa bao phủ.

## 8. Ví dụ checklist review có thể dùng trong pull request

Khi review thay đổi liên quan đến iterator, ghi nhận kết quả theo từng mục thay vì chỉ ghi “đã kiểm tra”:

```text
Iterator design review

[ ] Hợp đồng hasNext/next/remove được thực hiện đúng.
[ ] next() khi hết phần tử ném NoSuchElementException.
[ ] remove() tuân thủ trạng thái và ngoại lệ được công bố.
[ ] Bất biến head/tail/size/liên kết được giữ sau mọi thao tác.
[ ] Mỗi iterator có cursor riêng và không làm lộ cấu trúc nội bộ.
[ ] Chính sách thay đổi collection và fail-fast được mô tả.
[ ] Độ phức tạp next/remove phù hợp với trường hợp sử dụng.
[ ] Test bao phủ rỗng, một phần tử, đầu/giữa/cuối và xóa liên tiếp.
[ ] Test bao phủ nhiều iterator và thay đổi từ bên ngoài nếu áp dụng.
[ ] Tài liệu nêu rõ thứ tự duyệt và thao tác không được hỗ trợ.

Review outcome: PASS / CHANGES REQUESTED
Evidence: tên test, kết quả chạy và các giới hạn còn lại.
```

Một mục chỉ được đánh dấu khi có bằng chứng cụ thể. Nếu API không hỗ trợ `remove()`, mục đó vẫn có thể đạt khi giới hạn được công bố và `UnsupportedOperationException` được kiểm thử. Nếu fail-fast không thuộc hợp đồng của implementation, hãy ghi rõ chính sách thực tế thay vì bắt buộc thêm `modCount` một cách máy móc.

## 9. Tiêu chí hoàn tất

Trước khi kết thúc công việc, người triển khai và reviewer nên thống nhất các điều kiện sau:

1. **Hợp đồng rõ ràng:** Người gọi biết cách duyệt, khả năng sửa đổi, thứ tự phần tử và ngoại lệ có thể phát sinh.
2. **Cấu trúc đúng:** Bất biến của collection và trạng thái iterator được giữ sau các chuỗi thao tác hợp lệ.
3. **Abstraction có ích:** Mã gọi phụ thuộc vào interface phù hợp và không cần truy cập chi tiết lưu trữ.
4. **Khả năng mở rộng có kiểm soát:** API không công bố khả năng không được hỗ trợ và không tạo thêm trạng thái không cần thiết.
5. **Thay đổi được xác định:** Hành vi khi collection bị sửa trong lúc duyệt được tài liệu hóa; fail-fast không bị nhầm với đồng bộ hóa.
6. **Hiệu năng có căn cứ:** Độ phức tạp được phân tích theo đúng điều kiện thao tác; benchmark được dùng khi cần thiết.
7. **Kiểm thử có độ bao phủ:** Trường hợp bình thường, biên, ngoại lệ, nhiều iterator và bất biến đều có bằng chứng phù hợp.

Iterator hoàn thiện khi hợp đồng bên ngoài dễ hiểu, cấu trúc bên trong giữ đúng bất biến và các trường hợp sử dụng quan trọng được kiểm thử. Checklist này giúp review có hệ thống, tránh kết luận dựa trên một ví dụ đơn lẻ và tạo cơ sở rõ ràng để quyết định implementation đã sẵn sàng cho bước tiếp theo hay còn cần chỉnh sửa.
