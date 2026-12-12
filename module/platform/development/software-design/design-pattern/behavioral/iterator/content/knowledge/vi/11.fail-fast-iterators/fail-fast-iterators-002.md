# Fail-fast là phát hiện lỗi theo nỗ lực tốt nhất

*Chương: Iterator fail-fast và phát hiện thay đổi cấu trúc*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator cho phép mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Nhiều iterator trong Java Collections Framework có cơ chế *fail-fast*: chúng cố gắng phát hiện khi collection bị thay đổi cấu trúc ngoài những thao tác được iterator cho phép và có thể ném `ConcurrentModificationException`.

Fail-fast giúp phát hiện sớm lỗi lập trình trong lúc duyệt. Tuy nhiên, đây chỉ là cơ chế phát hiện theo nỗ lực tốt nhất (*best effort*). Java không bảo đảm mọi thay đổi không hợp lệ đều sẽ được phát hiện, vì vậy chương trình không được dựa vào ngoại lệ này để đảm bảo tính đúng đắn, đồng bộ luồng hoặc kiểm soát truy cập đồng thời.

## 1. Fail-fast giải quyết vấn đề gì?

Iterator thường lưu trạng thái để xác định phần tử tiếp theo. Trạng thái đó có thể là chỉ số trong mảng, tham chiếu đến nút kế tiếp, hoặc một vị trí trong cấu trúc dữ liệu. Nếu collection bị thêm hoặc xóa phần tử trực tiếp trong khi iterator đang hoạt động, trạng thái duyệt có thể không còn phù hợp với cấu trúc hiện tại.

Ví dụ, một `ArrayList` có ba phần tử. Iterator đã đọc phần tử đầu và đang chuẩn bị đọc phần tử tiếp theo. Nếu mã sử dụng gọi `list.add(...)` trực tiếp, kích thước danh sách và trạng thái cấu trúc thay đổi trong khi iterator vẫn giữ trạng thái cũ. Iterator fail-fast có thể phát hiện sự không nhất quán này và ném `ConcurrentModificationException` thay vì tiếp tục duyệt với giả định sai.

Fail-fast có ba mục đích thực tế:

- Báo sớm rằng collection bị sửa đổi theo cách không phù hợp với lượt duyệt hiện tại.
- Giúp lập trình viên tìm vị trí cập nhật collection sai cách trong vòng lặp.
- Giảm nguy cơ thuật toán tiếp tục với trạng thái duyệt không còn đáng tin cậy.

Fail-fast không tự sửa collection, không khôi phục iterator và không giải quyết tranh chấp dữ liệu giữa các luồng. Khi ngoại lệ xảy ra, cần xem lại cách tổ chức thao tác đọc và ghi.

## 2. Khi nào thay đổi cấu trúc có thể làm iterator fail-fast?

Với các collection thông thường như `ArrayList`, `HashSet` và `HashMap`, iterator thường phát hiện thay đổi cấu trúc được thực hiện ngoài iterator sau khi iterator được tạo.

Các thay đổi cấu trúc thường gặp gồm:

- Thêm phần tử vào danh sách hoặc tập hợp.
- Xóa phần tử khỏi danh sách hoặc tập hợp.
- Thêm một ánh xạ mới hoặc xóa một ánh xạ trong map.
- Thay đổi cấu trúc liên kết hoặc thứ tự duyệt mà implementation xem là structural modification.

Không phải mọi thay đổi giá trị đều là thay đổi cấu trúc. Ví dụ, `ArrayList.set(index, value)` thay giá trị tại vị trí hiện có mà không đổi kích thước danh sách. `HashMap.put(existingKey, newValue)` thay giá trị của khóa đã tồn tại mà không thêm hoặc xóa ánh xạ. Các thao tác đó thường không làm iterator fail-fast chỉ vì chúng được thực hiện.

| Thao tác | Thay đổi cấu trúc thường gặp? | Ghi chú |
|---|---|---|
| `ArrayList.add(value)` | Có | Thêm phần tử mới |
| `ArrayList.remove(index)` | Có | Xóa phần tử và dịch chuyển các vị trí sau nó |
| `ArrayList.set(index, value)` | Không | Thay giá trị tại vị trí có sẵn |
| `HashMap.put(newKey, value)` | Có | Thêm ánh xạ mới |
| `HashMap.put(existingKey, newValue)` | Không | Thay giá trị ánh xạ hiện có |
| `HashMap.remove(key)` | Có | Xóa ánh xạ |
| Sửa một trường thông thường của object trong `List` | Không | Không thay đổi cấu trúc danh sách |

Đây là các ví dụ điển hình, không phải quy tắc áp dụng cho mọi lớp collection. Hợp đồng của collection cụ thể mới là căn cứ quyết định. Một implementation có thứ tự đặc biệt có thể xem một thao tác tưởng như chỉ đọc là thay đổi thứ tự duyệt.

## 3. Ví dụ fail-fast với ArrayList

Đoạn mã sau thay đổi danh sách trực tiếp trong lúc iterator đang duyệt:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

Iterator<String> cursor = names.iterator();
while (cursor.hasNext()) {
    String name = cursor.next();
    if (name.equals("Binh")) {
        names.add("Dung"); // thay đổi cấu trúc ngoài iterator
    }
}
```

Với implementation `ArrayList` thông dụng của JDK, lần gọi `next()` tiếp theo phát hiện collection đã bị thay đổi cấu trúc và ném `ConcurrentModificationException`. Đây là ví dụ minh họa cơ chế fail-fast của implementation đó. Không được coi ngoại lệ này là kết quả được bảo đảm cho mọi `List` hoặc mọi tình huống thay đổi.

Vòng lặp `for-each` cũng có thể gặp vấn đề tương tự vì nó sử dụng iterator ở bên dưới:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

for (String name : names) {
    if (name.equals("Binh")) {
        names.add("Dung");
    }
}
```

Không nên kết luận rằng `for-each` có thể tự quản lý mọi thay đổi danh sách. Khi cần xóa hoặc thêm phần tử trong quá trình duyệt, hãy chọn API có hợp đồng sửa đổi rõ ràng.

## 4. Vì sao tên ngoại lệ không có nghĩa chỉ xảy ra khi nhiều luồng?

`ConcurrentModificationException` có thể xuất hiện trong chương trình chỉ có một luồng. Từ “concurrent” trong tên ngoại lệ nói đến việc collection bị sửa đổi trong khi một lượt duyệt đang diễn ra, không nhất thiết là hai luồng CPU cùng chạy.

Ví dụ đơn luồng:

```java
List<Integer> values = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);

Iterator<Integer> cursor = values.iterator();
while (cursor.hasNext()) {
    Integer value = cursor.next();
    if (value == 2) {
        values.remove(value); // sửa trực tiếp collection
    }
}
```

Iterator và mã sử dụng cùng tồn tại trong một luồng, nhưng mã sử dụng đã thay đổi cấu trúc danh sách ngoài iterator. Iterator fail-fast của `ArrayList` có thể phát hiện sự thay đổi đó.

Ngược lại, việc nhiều luồng cùng truy cập không có nghĩa chắc chắn sẽ có `ConcurrentModificationException`. Ngoại lệ có thể không xuất hiện, xuất hiện muộn hoặc không được phát hiện trong một số tình huống. Vì vậy, không dùng ngoại lệ này để nhận biết có bao nhiêu luồng đang hoạt động.

## 5. Best-effort nghĩa là gì?

Tài liệu Java mô tả hành vi fail-fast là best-effort. Collection có thể dùng cơ chế phát hiện thay đổi để ném ngoại lệ, nhưng không cam kết phát hiện mọi thay đổi cấu trúc trái phép trong mọi điều kiện.

Điều này đặc biệt quan trọng khi có nhiều luồng. Nếu một luồng sửa collection trong khi luồng khác duyệt mà không có đồng bộ phù hợp, chương trình có thể có data race. Các thao tác đọc và ghi không được bảo đảm nhìn thấy trạng thái theo thứ tự mong muốn. Cơ chế fail-fast không phải hàng rào bộ nhớ, không khóa collection và không thiết lập quan hệ happens-before.

Hãy hiểu đúng ba điểm sau:

1. **Có thể ném ngoại lệ:** khi iterator phát hiện thay đổi cấu trúc ngoài iterator, nó có thể ném `ConcurrentModificationException`.
2. **Không bảo đảm phát hiện:** không có cam kết rằng mọi thay đổi trái phép đều sẽ bị phát hiện.
3. **Không bảo đảm an toàn luồng:** ngay cả khi iterator không ném ngoại lệ, chương trình vẫn có thể có lỗi đồng thời hoặc dữ liệu không nhất quán.

Do đó, fail-fast là công cụ chẩn đoán lỗi lập trình, không phải cơ chế đồng bộ hay một phần của logic nghiệp vụ.

## 6. Vì sao không nên bắt ngoại lệ để tiếp tục vòng lặp?

Một cách xử lý sai thường gặp là bắt `ConcurrentModificationException` rồi tiếp tục dùng iterator cũ:

```java
try {
    while (cursor.hasNext()) {
        process(cursor.next());
    }
} catch (ConcurrentModificationException ex) {
    // Không nên tiếp tục sử dụng cursor cũ ở đây.
}
```

Khi ngoại lệ xảy ra, trạng thái duyệt không còn đáng tin cậy theo hợp đồng mà mã sử dụng đang dựa vào. Iterator không cung cấp thao tác chung để đồng bộ lại hoặc khôi phục vị trí. Bắt ngoại lệ rồi tiếp tục có thể bỏ sót phần tử, xử lý trùng hoặc tạo kết quả không xác định theo kỳ vọng của ứng dụng.

Nếu ứng dụng cần xử lý dữ liệu mới, hãy kết thúc lượt duyệt hiện tại và tạo một lượt duyệt mới theo chính sách nhất quán đã chọn. Nếu cần cập nhật collection trong lúc duyệt, hãy dùng phương thức sửa đổi của iterator hoặc tổ chức thay đổi ở một giai đoạn riêng.

## 7. Sửa collection an toàn qua Iterator

Nếu mục tiêu là xóa phần tử đang duyệt, dùng `Iterator.remove()` khi collection hỗ trợ:

```java
List<String> jobs = new ArrayList<>(
    Arrays.asList("done", "running", "done", "queued")
);

Iterator<String> cursor = jobs.iterator();
while (cursor.hasNext()) {
    String job = cursor.next();
    if (job.equals("done")) {
        cursor.remove();
    }
}

System.out.println(jobs); // [running, queued]
```

Iterator quản lý trạng thái sau khi xóa và cập nhật thông tin cần thiết để tiếp tục. `remove()` chỉ xóa phần tử được trả về gần nhất bởi `next()`. Gọi trước `next()` hoặc gọi hai lần liên tiếp mà không có lần `next()` mới sẽ ném `IllegalStateException`.

Nếu cần thay phần tử vừa đọc, dùng `ListIterator.set(value)` khi danh sách hỗ trợ:

```java
List<String> stages = new ArrayList<>(
    Arrays.asList("draft", "review", "publish")
);

ListIterator<String> cursor = stages.listIterator();
while (cursor.hasNext()) {
    String stage = cursor.next();
    if (stage.equals("review")) {
        cursor.set("approval");
    }
}
```

`set()` thay giá trị phần tử vừa được trả về mà không thêm hoặc xóa phần tử. `ListIterator.add(value)` có thể chèn phần tử tại vị trí con trỏ. Các thao tác này được định nghĩa bởi `ListIterator`; chúng vẫn có thể ném `UnsupportedOperationException` nếu danh sách không hỗ trợ sửa đổi.

## 8. Dùng removeIf hoặc tạo collection kết quả mới

Nếu chỉ cần loại bỏ các phần tử thỏa điều kiện, `Collection.removeIf(predicate)` thường diễn đạt ý định rõ hơn việc tự sửa danh sách trong vòng lặp:

```java
List<String> jobs = new ArrayList<>(
    Arrays.asList("done", "running", "done", "queued")
);

jobs.removeIf(job -> job.equals("done"));
System.out.println(jobs); // [running, queued]
```

`removeIf` được thiết kế để loại bỏ phần tử thỏa điều kiện theo hợp đồng của collection. Nếu collection không hỗ trợ xóa, phương thức có thể ném `UnsupportedOperationException`.

Một lựa chọn khác là giữ nguyên collection nguồn trong lúc duyệt và tạo danh sách kết quả:

```java
List<String> source = Arrays.asList("done", "running", "queued");
List<String> remaining = new ArrayList<>();

for (String job : source) {
    if (!job.equals("done")) {
        remaining.add(job);
    }
}
```

Cách này hữu ích khi cần giữ nguyên dữ liệu gốc hoặc khi việc biến đổi phức tạp hơn xóa đơn thuần. Hãy cân nhắc chi phí bộ nhớ và việc các phần tử là tham chiếu đến object có thể thay đổi.

## 9. Cơ chế phát hiện trong implementation

Nhiều collection trong JDK triển khai fail-fast bằng một bộ đếm thay đổi cấu trúc, thường được gọi là `modCount`. Iterator lưu một giá trị kỳ vọng khi được tạo. Khi iterator thực hiện thao tác cần kiểm tra, nó so sánh giá trị kỳ vọng với bộ đếm hiện tại. Nếu khác nhau, implementation ném `ConcurrentModificationException`.

Mô hình khái quát:

```text
Tạo iterator:
    expectedModCount = collection.modCount

Mỗi thao tác iterator cần kiểm tra:
    nếu expectedModCount != collection.modCount:
        ném ConcurrentModificationException

Sau khi iterator tự xóa phần tử hợp lệ:
    expectedModCount = collection.modCount
```

Đây là mô hình giải thích thường gặp, không phải mã giả của hợp đồng `Iterator` và không áp dụng bắt buộc cho mọi collection. `modCount` là chi tiết triển khai nội bộ; client không được truy cập hoặc dựa vào giá trị này.

Một iterator có thể chỉ kiểm tra ở một số thao tác như `next()` hoặc `remove()`. Vì thế, không giả định mọi lời gọi `hasNext()` đều kiểm tra thay đổi cấu trúc. Thời điểm phát hiện cụ thể phụ thuộc implementation.

## 10. Fail-fast khác với iterator của collection đồng thời

Một số collection đồng thời không dùng chính sách fail-fast theo cách của `ArrayList` hay `HashMap`. Chúng cung cấp iterator với hợp đồng khác để cho phép cập nhật đồng thời ở mức độ nhất định.

| Loại iterator | Hành vi khi collection thay đổi | Ví dụ |
|---|---|---|
| Fail-fast | Có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc ngoài iterator | `ArrayList`, `HashMap` |
| Weakly consistent | Tiếp tục duyệt khi collection thay đổi; có thể quan sát một phần cập nhật | `ConcurrentHashMap`, `ConcurrentSkipListSet` |
| Snapshot | Duyệt trạng thái tại thời điểm tạo iterator; không phản ánh cập nhật sau thời điểm đó | `CopyOnWriteArrayList`, `CopyOnWriteArraySet` |

Iterator weakly consistent không đại diện cho một ảnh chụp nguyên tử và không nhất thiết nhìn thấy mọi cập nhật mới. Iterator snapshot giữ trạng thái duyệt ổn định, nhưng thao tác ghi lên collection copy-on-write có thể tốn chi phí sao chép. Hãy chọn collection dựa trên yêu cầu nhất quán, tần suất đọc/ghi và hiệu năng.

## 11. Kiểm thử và cách diễn giải kết quả

Có thể viết một ví dụ kiểm thử để quan sát fail-fast của một implementation cụ thể, chẳng hạn `ArrayList` trong JDK đang sử dụng:

```java
List<Integer> values = new ArrayList<>(
    Arrays.asList(1, 2, 3, 4)
);
Iterator<Integer> cursor = values.iterator();

assertEquals(Integer.valueOf(1), cursor.next());
values.add(5);

assertThrows(ConcurrentModificationException.class, cursor::next);
```

Đây là kiểm thử hành vi của implementation `ArrayList` đang chạy. Không dùng nó để khẳng định mọi `Iterator` đều phải ném ngoại lệ sau một thay đổi cấu trúc. Cũng không dùng việc kiểm thử này làm cơ chế điều khiển luồng xử lý của ứng dụng.

Các bài kiểm thử quan trọng khác nên xác nhận cách sửa đổi được hỗ trợ:

```java
List<String> values = new ArrayList<>(
    Arrays.asList("remove", "keep")
);
Iterator<String> cursor = values.iterator();

assertEquals("remove", cursor.next());
cursor.remove();
assertEquals("keep", cursor.next());
assertEquals(List.of("keep"), values);
```

Khi kiểm thử một API tổng quát nhận `Collection`, đừng bắt buộc tất cả implementation phải có cùng hành vi fail-fast. Hãy kiểm tra hợp đồng mà API yêu cầu: phần tử được xử lý đúng, thao tác sửa đổi được thực hiện qua con đường được hỗ trợ, và collection có chính sách nhất quán được mô tả rõ.

## 12. Các trường hợp biên cần xem xét

| Trường hợp | Điều cần xác minh |
|---|---|
| Collection bị thêm phần tử ngoài iterator | Iterator fail-fast có thể phát hiện ở thao tác sau; không dựa vào việc chắc chắn ném ngoại lệ |
| Collection bị xóa phần tử ngoài iterator | Trạng thái duyệt có thể không còn phù hợp; hành vi theo implementation |
| Giá trị phần tử hiện có được thay thế | Không mặc định coi là thay đổi cấu trúc; kiểm tra hợp đồng collection |
| Xóa bằng `Iterator.remove()` | Iterator tiếp tục theo trạng thái đã cập nhật nếu thao tác được hỗ trợ |
| Gọi `remove()` trước `next()` | Ném `IllegalStateException` theo hợp đồng iterator hỗ trợ xóa |
| Collection không cho phép sửa đổi | Thao tác sửa đổi ném `UnsupportedOperationException` |
| Chỉ một luồng thay đổi collection trong lúc duyệt | Vẫn có thể gặp `ConcurrentModificationException` |
| Nhiều luồng cùng đọc và ghi không đồng bộ | Không thể dùng fail-fast để bảo đảm an toàn luồng |
| Iterator weakly consistent | Không giả định lượt duyệt là ảnh chụp đầy đủ tại một thời điểm |
| Iterator snapshot | Không mong đợi lượt duyệt hiện tại nhìn thấy cập nhật sau lúc tạo iterator |

## Kết luận

Fail-fast là cơ chế phát hiện theo nỗ lực tốt nhất giúp báo sớm một số thay đổi cấu trúc ngoài iterator. `ConcurrentModificationException` có thể xuất hiện cả trong chương trình đơn luồng, nhưng không được bảo đảm xuất hiện trong mọi tình huống và không chứng minh chương trình có hoặc không có lỗi đồng thời. Khi cần thay đổi collection trong lúc duyệt, hãy dùng thao tác được iterator hỗ trợ như `Iterator.remove()` hoặc `ListIterator` phù hợp; khi cần cập nhật đồng thời, hãy chọn cơ chế đồng bộ hoặc collection có hợp đồng concurrent. Hãy xem fail-fast là tín hiệu tìm lỗi, không phải cơ chế bảo vệ dữ liệu.
