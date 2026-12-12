# Tránh duyệt LinkedList bằng `get(index)` lặp lại

Khi làm việc với `List`, ta thường viết vòng lặp theo chỉ số vì cách này quen thuộc:

```java
for (int i = 0; i < items.size(); i++) {
    process(items.get(i));
}
```

Cách viết này phù hợp với `ArrayList`, nhưng có thể làm chương trình chậm đáng kể nếu `items` là `LinkedList`. Nguyên nhân nằm ở cách hai cấu trúc lưu trữ phần tử và cách `get(index)` tìm phần tử. Với `LinkedList`, hãy duyệt tuần tự bằng `Iterator`, vòng lặp `for-each` hoặc `ListIterator`.

## 1. Vì sao `get(index)` lặp lại làm `LinkedList` chậm?

`ArrayList` lưu các phần tử trong một mảng liên tiếp. Khi đã có chỉ số, chương trình tính được vị trí phần tử trực tiếp, nên `get(index)` có độ phức tạp O(1).

`LinkedList` là danh sách liên kết đôi. Mỗi nút giữ phần tử cùng liên kết đến nút trước và nút sau. Danh sách không thể tính vị trí nút thứ `index` bằng phép cộng trên một vùng nhớ liên tiếp; nó phải đi qua các nút từ đầu hoặc cuối danh sách để tìm đúng vị trí.

Trong Java, `LinkedList.get(index)` chọn đầu gần chỉ số hơn để bắt đầu tìm kiếm. Vì vậy, một lần gọi có chi phí O(1 + min(index, size - 1 - index)) trong trường hợp danh sách không rỗng. Tìm một phần tử ở gần hai đầu có thể nhanh, nhưng tìm một phần tử ở giữa vẫn cần đi qua nhiều nút.

Vấn đề xuất hiện khi gọi `get(i)` trong vòng lặp tăng `i`:

```java
List<String> names = new LinkedList<>();
names.add("An");
names.add("Bình");
names.add("Chi");
names.add("Dũng");

for (int i = 0; i < names.size(); i++) {
    System.out.println(names.get(i));
}
```

Mỗi lần gọi `get` lại phải tìm nút từ đầu hoặc cuối. Danh sách có n phần tử thì vòng lặp gọi `get` n lần; tổng số bước đi qua các nút tăng theo bậc hai của n. Độ phức tạp toàn vòng lặp là O(n²), dù bản thân vòng lặp chỉ chạy n lượt. Việc `LinkedList` tìm từ đầu gần nhất giúp giảm một phần số bước, nhưng không biến chuỗi truy cập chỉ số thành O(n).

| Thao tác | `ArrayList` | `LinkedList` |
| --- | ---: | ---: |
| `get(index)` | O(1) | O(n) trong trường hợp tổng quát |
| Duyệt từ đầu đến cuối bằng iterator | O(n) | O(n) |
| Thêm hoặc xóa tại một nút đã có iterator trỏ tới | Không áp dụng như thao tác liên kết nút; thường phải dịch chuyển phần tử | O(1) để nối hoặc tháo liên kết |

Các độ phức tạp trong bảng mô tả chi phí tổng quát. Chẳng hạn, thêm hoặc xóa ở giữa `LinkedList` vẫn cần O(n) để tìm vị trí nếu chưa có iterator trỏ đến đó.

## 2. Dùng `Iterator` hoặc `for-each` để duyệt tuần tự

`LinkedList` cung cấp iterator biết nút hiện tại và nút tiếp theo. Mỗi lần gọi `next()` chuyển sang nút kế tiếp mà không phải tìm lại từ đầu. Do đó, duyệt cả danh sách bằng một iterator chỉ cần O(n) thời gian.

Với thao tác đọc và xử lý tuần tự, vòng lặp `for-each` thường là cách viết ngắn gọn nhất:

```java
for (String name : names) {
    System.out.println(name);
}
```

Vì `LinkedList` triển khai `Iterable`, vòng lặp `for-each` sử dụng iterator ở bên dưới. Nếu cần kiểm soát rõ quá trình duyệt, có thể viết trực tiếp:

```java
for (Iterator<String> iterator = names.iterator(); iterator.hasNext();) {
    String name = iterator.next();
    process(name);
}
```

Điểm quan trọng là tạo iterator một lần rồi dùng nó đi qua các phần tử. Đừng gọi `names.get(i)` bên trong vòng lặp iterator; làm vậy vẫn giữ nguyên chi phí tìm nút theo chỉ số.

## 3. Xóa phần tử trong lúc duyệt an toàn

Một trường hợp thường gặp là xóa những phần tử không còn cần thiết. Khi duyệt bằng `for-each`, không nên gọi trực tiếp `names.remove(...)` trên chính danh sách:

```java
// Không nên: có thể phát sinh ConcurrentModificationException.
for (String name : names) {
    if (shouldRemove(name)) {
        names.remove(name);
    }
}
```

Thay đổi cấu trúc danh sách bên ngoài iterator trong lúc iterator đang hoạt động có thể làm phát sinh `ConcurrentModificationException`. Hãy dùng `Iterator.remove()` để xóa phần tử vừa được `next()` trả về:

```java
for (Iterator<String> iterator = names.iterator(); iterator.hasNext();) {
    String name = iterator.next();
    if (shouldRemove(name)) {
        iterator.remove();
    }
}
```

`remove()` chỉ hợp lệ sau một lần gọi `next()` và trước khi gọi `remove()` lần nữa cho phần tử tiếp theo. Cách này giữ iterator đồng bộ với thao tác xóa. Với điều kiện lọc đơn giản, `names.removeIf(this::shouldRemove)` cũng là một lựa chọn rõ nghĩa trên các phiên bản Java hỗ trợ API này.

## 4. Dùng `ListIterator` khi cần đi hai chiều hoặc cập nhật

`ListIterator` mở rộng khả năng của `Iterator` cho danh sách. Ngoài `next()` và `remove()`, nó còn có `hasPrevious()`, `previous()`, `set()` và `add()`. Điều này hữu ích khi cần duyệt ngược hoặc thay đổi phần tử tại vị trí con trỏ.

Ví dụ duyệt ngược từ cuối danh sách:

```java
ListIterator<String> iterator = names.listIterator(names.size());
while (iterator.hasPrevious()) {
    String name = iterator.previous();
    process(name);
}
```

Ta cũng có thể thay thế phần tử hoặc chèn phần tử tại vị trí iterator:

```java
ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.equals("bản nháp")) {
        iterator.set("đã duyệt");
    }

    if (name.equals("mốc chèn")) {
        iterator.add("phần tử mới");
    }
}
```

`set()` thay phần tử vừa được trả về bởi `next()` hoặc `previous()`. `add()` chèn phần tử tại vị trí con trỏ; trong ví dụ trên, phần tử mới được chèn sau phần tử `"mốc chèn"` vừa đọc và trước phần tử tiếp theo. Với `LinkedList`, khi iterator đã ở đúng vị trí, việc nối hoặc tháo nút không cần tìm lại nút bằng chỉ số.

## 5. Chọn cấu trúc dữ liệu và kiểu API theo cách sử dụng

Không nên suy ra rằng mọi `List` đều có `get(index)` O(1). Giao diện `List` quy định hành vi, nhưng không cam kết mọi cách triển khai có cùng chi phí truy cập. Khi chỉ cần xử lý từng phần tử, hãy nhận `Iterable<T>` nếu API không cần các thao tác riêng của danh sách; nếu cần ngữ nghĩa danh sách, nhận `List<T>` và duyệt bằng iterator khi truy cập tuần tự.

Nếu thuật toán thực sự cần truy cập ngẫu nhiên nhiều lần theo chỉ số, `ArrayList` thường phù hợp hơn `LinkedList`. Java cung cấp giao diện đánh dấu `RandomAccess` để nhận biết các danh sách hỗ trợ truy cập ngẫu nhiên hiệu quả. Một thuật toán tổng quát có thể cân nhắc kiểu danh sách trước khi chọn cách duyệt:

```java
static <T> void processAll(List<T> items) {
    if (items instanceof RandomAccess) {
        for (int i = 0; i < items.size(); i++) {
            process(items.get(i));
        }
    } else {
        for (T item : items) {
            process(item);
        }
    }
}
```

Ví dụ này chỉ phù hợp khi thuật toán cần giữ cách xử lý theo chỉ số cho danh sách có `RandomAccess`; nếu chỉ cần duyệt tuần tự thì `for-each` dùng được cho cả hai loại và đơn giản hơn. Tránh phụ thuộc vào lớp cụ thể `LinkedList` nếu hợp đồng của phương thức chỉ cần `List` hoặc `Iterable`.

## 6. Lưu ý về thay đổi danh sách và duyệt đồng thời

Iterator của các collection thông thường như `LinkedList` là fail-fast: nếu cấu trúc danh sách bị thay đổi ngoài iterator trong khi đang duyệt, iterator có thể phát hiện và ném `ConcurrentModificationException`. Đây là cơ chế phát hiện lỗi trong quá trình phát triển, không phải bảo đảm đồng bộ hóa. Tài liệu Java mô tả hành vi fail-fast là nỗ lực tối đa; chương trình không được dựa vào việc ngoại lệ chắc chắn xuất hiện.

Nếu nhiều luồng cùng truy cập và có luồng thay đổi danh sách, cần thiết kế cơ chế đồng bộ phù hợp hoặc chọn collection đồng thời đáp ứng yêu cầu. Chỉ đổi vòng lặp `get(index)` thành iterator không làm `LinkedList` trở nên an toàn khi truy cập đồng thời.

## 7. Kiểm tra hành vi và hiệu năng

Khi sửa vòng lặp, hãy kiểm tra cả kết quả lẫn cách duyệt:

- Danh sách rỗng và danh sách chỉ có một phần tử.
- Thứ tự phần tử khi duyệt từ đầu đến cuối và từ cuối về đầu.
- Xóa phần tử đầu, giữa, cuối bằng `Iterator.remove()`.
- Thay thế hoặc chèn phần tử bằng `ListIterator` nếu chức năng cần các thao tác đó.
- Không sửa cấu trúc danh sách trực tiếp trong lúc iterator đang hoạt động.
- Với danh sách lớn, xác nhận đường đi xử lý không gọi `get(index)` lặp lại.

Không nên viết kiểm thử hiệu năng chỉ bằng một lần đo thời gian với `System.nanoTime()`: kết quả dễ bị ảnh hưởng bởi JIT, bộ thu gom rác, tải máy và kích thước dữ liệu. Nếu cần so sánh định lượng, dùng công cụ benchmark như JMH, có warm-up và nhiều lần chạy; thử nhiều kích thước đầu vào để quan sát xu hướng tăng trưởng. Kiểm thử chức năng vẫn cần xác nhận đầy đủ phần tử và đúng thứ tự, vì một vòng lặp nhanh nhưng bỏ sót hoặc xử lý lặp phần tử vẫn là lỗi.

## Ghi nhớ

- `LinkedList.get(index)` phải đi qua các nút để tìm vị trí; gọi lặp lại trong vòng lặp chỉ số có thể khiến tổng thời gian thành O(n²).
- Một iterator duyệt tuần tự `LinkedList` trong O(n); `for-each` đã sử dụng iterator.
- Dùng `Iterator.remove()` hoặc `ListIterator` để cập nhật cấu trúc trong khi duyệt.
- Chọn `ArrayList` khi cần truy cập ngẫu nhiên thường xuyên; chọn API `Iterable` hoặc `List` theo đúng khả năng mà thuật toán cần.
- Fail-fast không phải cơ chế bảo vệ danh sách khi nhiều luồng cùng truy cập.
