# Tạo listIterator() và listIterator(index) tại vị trí hợp lệ

*Chương: Duyệt hai chiều và chỉnh sửa bằng ListIterator<E>*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator giúp mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Với Java Collections Framework, `ListIterator<E>` mở rộng khả năng duyệt tiến của `Iterator<E>` bằng cách cho phép đi lùi, xem vị trí con trỏ và, nếu danh sách hỗ trợ, thêm, thay thế hoặc xóa phần tử ngay trong lượt duyệt.

Hai phương thức `listIterator()` và `listIterator(index)` tạo một iterator mới tại những vị trí xác định. Hiểu chính xác miền chỉ số hợp lệ và ý nghĩa vị trí con trỏ là nền tảng để duyệt hai chiều an toàn.

## 1. ListIterator dùng cho List

`ListIterator<E>` là iterator chuyên biệt cho danh sách. Có thể lấy nó từ một đối tượng triển khai `List<E>`:

```java
List<String> tasks = new ArrayList<>();
tasks.add("design");
tasks.add("implement");
tasks.add("test");

ListIterator<String> cursor = tasks.listIterator();
```

Khác với `Iterator<E>`, `ListIterator<E>` cung cấp cả hai hướng duyệt:

| Phương thức | Ý nghĩa |
|---|---|
| `hasNext()` | Còn phần tử ở phía trước con trỏ hay không |
| `next()` | Trả phần tử kế tiếp và dịch con trỏ về phía cuối danh sách |
| `hasPrevious()` | Có phần tử ở phía sau con trỏ hay không |
| `previous()` | Trả phần tử trước con trỏ và dịch con trỏ về phía đầu danh sách |
| `nextIndex()` | Chỉ số mà lần gọi `next()` tiếp theo sẽ trả về |
| `previousIndex()` | Chỉ số mà lần gọi `previous()` tiếp theo sẽ trả về |
| `add(E)` | Chèn phần tử tại vị trí con trỏ |
| `set(E)` | Thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()` |
| `remove()` | Xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()` |

`ListIterator` không có phương thức `reset()`. Muốn bắt đầu lại, hãy yêu cầu danh sách tạo iterator mới bằng `listIterator()` hoặc `listIterator(index)`.

## 2. Tạo iterator tại đầu danh sách bằng listIterator()

Phương thức không tham số `listIterator()` tạo iterator bắt đầu ở vị trí đầu danh sách, tương đương `listIterator(0)`.

```java
List<String> tasks = new ArrayList<>(
    Arrays.asList("design", "implement", "test")
);

ListIterator<String> cursor = tasks.listIterator();

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}
// design
// implement
// test
```

Lúc mới tạo, con trỏ đứng trước phần tử đầu tiên. Chưa có phần tử nào được trả về, vì vậy chưa thể gọi `set()` hoặc `remove()` hợp lệ. Khi `next()` trả về một phần tử, con trỏ chuyển sang vị trí ngay sau phần tử đó.

## 3. Tạo iterator tại một vị trí bằng listIterator(index)

Phương thức `listIterator(int index)` tạo iterator bắt đầu tại vị trí chèn hoặc vị trí giữa các phần tử được chỉ định bởi `index`. Giá trị hợp lệ nằm trong khoảng:

\[
0 \leq index \leq list.size()
\]

Điều này có nghĩa `index` có thể bằng `0` (đầu danh sách), bằng `size()` (cuối danh sách), hoặc là vị trí nằm giữa hai phần tử. Giá trị âm hoặc lớn hơn `size()` gây `IndexOutOfBoundsException`.

```java
List<String> tasks = new ArrayList<>(
    Arrays.asList("design", "implement", "test", "release")
);

ListIterator<String> cursor = tasks.listIterator(2);

System.out.println(cursor.next()); // test
System.out.println(cursor.next()); // release
```

Chỉ số `2` trỏ đến phần tử sẽ được `next()` trả về đầu tiên, tức `test`. Các phần tử có chỉ số nhỏ hơn `2` nằm phía sau con trỏ và có thể được đọc bằng `previous()`.

### 3.1. Minh họa vị trí con trỏ

Với danh sách có bốn phần tử và iterator được tạo bằng `listIterator(2)`, con trỏ đứng giữa `implement` và `test`:

```text
Chỉ số phần tử:     0          1          2       3
                   design     implement  test    release
Vị trí con trỏ:                          ^
                                        index = 2
```

Tại vị trí này:

- `nextIndex()` trả về `2`.
- `previousIndex()` trả về `1`.
- `next()` trả về `test`, sau đó con trỏ chuyển đến vị trí `3`.
- `previous()` trả về `implement`, sau đó con trỏ trở lại vị trí `1`.

Mô hình dễ nhớ là con trỏ nằm giữa các phần tử. Chỉ số của con trỏ là vị trí mà `next()` sẽ đọc, còn `previousIndex()` là chỉ số của phần tử mà `previous()` sẽ đọc.

## 4. Miền chỉ số hợp lệ và các vị trí biên

Giả sử danh sách có `n` phần tử, các vị trí có thể tạo iterator là `0` đến `n`, bao gồm cả hai đầu. Chỉ số phần tử là `0` đến `n - 1`, nhưng chỉ số vị trí con trỏ có thêm vị trí `n` sau phần tử cuối cùng.

| Cách tạo | `nextIndex()` ban đầu | `previousIndex()` ban đầu | Hành vi |
|---|---:|---:|---|
| `listIterator(0)` | `0` | `-1` | Ở đầu danh sách; chưa có phần tử theo hướng `previous()` |
| `listIterator(2)` | `2` | `1` | Đứng giữa phần tử chỉ số `1` và `2` |
| `listIterator(list.size())` | `n` | `n - 1` | Ở cuối danh sách; không còn phần tử theo hướng `next()` |

Ở hai vị trí biên:

- Tại đầu danh sách, `hasPrevious()` là `false` và `previous()` ném `NoSuchElementException`.
- Tại cuối danh sách, `hasNext()` là `false` và `next()` ném `NoSuchElementException`.
- Gọi `hasNext()` hoặc `hasPrevious()` chỉ kiểm tra khả năng di chuyển, không tự dịch chuyển con trỏ.

Danh sách rỗng vẫn có một vị trí con trỏ hợp lệ: `0`. Do đó `listIterator()` và `listIterator(0)` đều tạo được iterator; cả `hasNext()` lẫn `hasPrevious()` đều trả về `false`.

```java
List<String> empty = new ArrayList<>();
ListIterator<String> cursor = empty.listIterator(0);

System.out.println(cursor.hasNext());     // false
System.out.println(cursor.hasPrevious()); // false
System.out.println(cursor.nextIndex());  // 0
System.out.println(cursor.previousIndex()); // -1
```

Không nên dùng `listIterator(list.size() - 1)` để bắt đầu ở cuối danh sách. Cách đó trỏ trước phần tử cuối cùng, nên `next()` vẫn trả phần tử cuối. Muốn bắt đầu sau toàn bộ phần tử, dùng `listIterator(list.size())`.

## 5. Duyệt xuôi, lùi và đổi hướng

Sau khi tạo iterator, có thể đổi hướng nhiều lần. Mỗi lần gọi `next()` hoặc `previous()` đều cập nhật cùng một con trỏ:

```java
List<String> steps = new ArrayList<>(
    Arrays.asList("draft", "review", "approve")
);

ListIterator<String> cursor = steps.listIterator(1);

System.out.println(cursor.next());         // review
System.out.println(cursor.previous());     // review
System.out.println(cursor.previous());     // draft
System.out.println(cursor.nextIndex());    // 1
System.out.println(cursor.previousIndex()); // 0
```

Lần gọi `next()` đầu tiên trả `review` và đưa con trỏ sang sau `review`. Gọi `previous()` ngay sau đó trả lại chính `review` và đưa con trỏ về trước phần tử này. Vì thế, gọi `next()` rồi `previous()` liên tiếp có thể trả cùng một phần tử theo hai hướng mà không bỏ qua phần tử kế tiếp.

Một ví dụ duyệt ngược toàn bộ danh sách:

```java
ListIterator<String> reverse = steps.listIterator(steps.size());
while (reverse.hasPrevious()) {
    System.out.println(reverse.previous());
}
// approve, review, draft
```

## 6. Hiểu nextIndex() và previousIndex()

Hai phương thức chỉ số mô tả vị trí tương lai của thao tác đọc, không phải chỉ số của phần tử vừa được đọc:

- `nextIndex()` trả về chỉ số của phần tử mà `next()` sẽ trả về. Nếu con trỏ ở cuối, giá trị là `size()`.
- `previousIndex()` trả về chỉ số của phần tử mà `previous()` sẽ trả về. Nếu con trỏ ở đầu, giá trị là `-1`.

Ví dụ theo dõi chỉ số sau mỗi thao tác:

```java
List<String> letters = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);
ListIterator<String> cursor = letters.listIterator(1);

System.out.println(cursor.nextIndex());     // 1
System.out.println(cursor.previousIndex()); // 0

System.out.println(cursor.next());          // B
System.out.println(cursor.nextIndex());     // 2
System.out.println(cursor.previousIndex()); // 1

System.out.println(cursor.previous());      // B
System.out.println(cursor.nextIndex());     // 1
System.out.println(cursor.previousIndex()); // 0
```

Không dùng `nextIndex()` như số phần tử đã duyệt hoặc dùng `previousIndex()` như vị trí con trỏ. Khi cần vị trí hiện tại của con trỏ, `nextIndex()` chính là chỉ số vị trí đó.

## 7. Thêm phần tử bằng ListIterator.add()

`add(E element)` chèn phần tử tại vị trí con trỏ hiện tại. Phần tử mới được đặt trước phần tử mà `next()` sẽ trả về tiếp theo và sau phần tử mà `previous()` sẽ trả về tiếp theo.

```java
List<String> steps = new ArrayList<>(
    Arrays.asList("design", "test")
);

ListIterator<String> cursor = steps.listIterator(1);
cursor.add("implement");

System.out.println(steps); // [design, implement, test]
System.out.println(cursor.next()); // test
System.out.println(cursor.previous()); // test
System.out.println(cursor.previous()); // implement
```

Sau `add()`, con trỏ nằm sau phần tử vừa chèn. Vì thế `next()` tiếp theo vẫn trả phần tử vốn nằm ở phía trước con trỏ trước khi chèn; `previous()` trả phần tử vừa được thêm.

`add()` không phụ thuộc vào việc đã gọi `next()` hay `previous()` trước đó. Tuy nhiên, thao tác này làm mất trạng thái phần tử vừa trả về dùng cho `set()` và `remove()`. Muốn thay thế hoặc xóa, cần gọi `next()` hoặc `previous()` để xác định lại phần tử mục tiêu.

## 8. Thay thế phần tử bằng ListIterator.set()

`set(E element)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Nó không thay đổi số lượng phần tử và không tự di chuyển con trỏ.

```java
List<String> steps = new ArrayList<>(
    Arrays.asList("draft", "review", "publish")
);

ListIterator<String> cursor = steps.listIterator();
while (cursor.hasNext()) {
    String step = cursor.next();
    if (step.equals("review")) {
        cursor.set("approval");
    }
}

System.out.println(steps); // [draft, approval, publish]
```

`set()` chỉ hợp lệ sau một lần `next()` hoặc `previous()` đã trả về phần tử, và trước khi gọi `add()` hoặc `remove()` làm mất trạng thái phần tử đó. Gọi `set()` khi chưa đọc phần tử nào hoặc ngay sau `add()`/`remove()` sẽ gây `IllegalStateException`.

## 9. Xóa phần tử bằng ListIterator.remove()

`remove()` xóa phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Sau khi xóa, iterator cập nhật con trỏ để tiếp tục duyệt mà không bỏ qua phần tử kế tiếp.

```java
List<String> tasks = new ArrayList<>(
    Arrays.asList("done", "pending", "done", "blocked")
);

ListIterator<String> cursor = tasks.listIterator();
while (cursor.hasNext()) {
    String task = cursor.next();
    if (task.equals("done")) {
        cursor.remove();
    }
}

System.out.println(tasks); // [pending, blocked]
```

`remove()` chỉ hợp lệ khi `next()` hoặc `previous()` đã trả về phần tử và chưa có thao tác `add()` hoặc `remove()` kể từ lần đọc đó. Nếu gọi trước lần đọc đầu tiên, gọi hai lần liên tiếp, hoặc gọi ngay sau `add()`, iterator ném `IllegalStateException`.

`add()`, `set()` và `remove()` là các thao tác sửa đổi tùy chọn. Nếu danh sách không hỗ trợ sửa đổi, lời gọi tương ứng có thể ném `UnsupportedOperationException`.

## 10. Tạo iterator ở vị trí hợp lệ và xử lý lỗi chỉ số

`listIterator(index)` kiểm tra vị trí ngay khi tạo iterator. Không nên trì hoãn việc kiểm tra bằng cách chỉ gọi `next()` rồi chờ xem có phần tử hay không. Một vị trí ngoài miền hợp lệ là lỗi lập trình và cần được xử lý tại ranh giới nhận chỉ số.

```java
static <E> ListIterator<E> iteratorAt(List<E> values, int index) {
    if (index < 0 || index > values.size()) {
        throw new IllegalArgumentException(
            "index phải nằm trong khoảng 0.." + values.size()
        );
    }
    return values.listIterator(index);
}
```

Hàm trên chuyển lỗi đầu vào thành `IllegalArgumentException` theo hợp đồng riêng của hàm. Nếu không cần đổi loại ngoại lệ, có thể gọi trực tiếp `values.listIterator(index)` và để `IndexOutOfBoundsException` được ném theo hợp đồng của `List`.

Hãy chú ý danh sách có thể thay đổi giữa lúc kiểm tra `size()` và lúc tạo iterator nếu nhiều luồng cùng truy cập. Việc kiểm tra chỉ số rồi tạo iterator không tự tạo thành một thao tác nguyên tử. Nếu cần nhất quán khi có cập nhật đồng thời, phải dùng cơ chế đồng bộ hoặc cấu trúc dữ liệu có hợp đồng phù hợp.

## 11. ListIterator với các kiểu List khác nhau

`ListIterator` cung cấp cùng một giao diện nhưng chi phí thao tác có thể khác nhau theo cấu trúc lưu trữ:

| Loại danh sách | Tạo iterator | `next()` / `previous()` | Bắt đầu tại chỉ số giữa |
|---|---|---|---|
| `ArrayList` | Thường O(1) | Thường O(1) | Thường O(1) |
| `LinkedList` | Thường O(1) khi ở đầu | O(1) khi di chuyển qua liên kết kế tiếp/trước | Cần đi qua các nút đến vị trí; thường O(min(index, size-index)) |

Với `ArrayList`, iterator giữ chỉ số và truy cập mảng theo vị trí. Với `LinkedList`, iterator giữ tham chiếu đến nút hiện tại; tạo iterator ở chỉ số giữa cần đi qua các nút từ đầu hoặc cuối tùy vị trí gần hơn.

Nếu thuật toán thường xuyên tạo iterator ở vị trí ngẫu nhiên, lựa chọn `ArrayList` có thể phù hợp hơn. Nếu cần chèn hoặc xóa nhiều ở vị trí iterator đang đứng, `LinkedList` có thể tránh việc dịch chuyển một dãy phần tử, nhưng việc tìm vị trí ban đầu vẫn có chi phí. Hãy chọn theo toàn bộ mẫu truy cập, không chỉ dựa vào một thao tác riêng lẻ.

## 12. Thay đổi danh sách ngoài iterator

Nhiều iterator của `ArrayList` và `LinkedList` có cơ chế fail-fast. Nếu danh sách bị thay đổi cấu trúc trực tiếp qua biến danh sách trong khi iterator đang hoạt động, iterator có thể ném `ConcurrentModificationException` ở lần thao tác sau.

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

ListIterator<String> cursor = names.listIterator();
while (cursor.hasNext()) {
    String name = cursor.next();
    if (name.equals("Bình")) {
        names.add("Dũng"); // sửa cấu trúc ngoài iterator
    }
}
```

Nếu cần thêm, thay thế hoặc xóa trong khi duyệt, hãy dùng các phương thức tương ứng của chính `ListIterator`, khi danh sách hỗ trợ. Fail-fast là cơ chế phát hiện lỗi theo hướng best-effort, không phải cơ chế đồng bộ luồng hay bảo đảm an toàn đa luồng.

Các danh sách không sửa đổi vẫn có thể tạo `ListIterator` để đọc hai chiều, nhưng các thao tác thay đổi sẽ ném `UnsupportedOperationException`. Ví dụ, `List.of(...)` và `Collections.unmodifiableList(...)` không cho phép sửa đổi qua iterator.

## 13. Các trường hợp biên cần kiểm tra

Khi dùng hoặc cài đặt API dựa trên `ListIterator`, hãy kiểm tra các tình huống sau:

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Danh sách rỗng, index `0` | Tạo iterator thành công; cả hai hướng đều hết |
| Index `0` trên danh sách có phần tử | `next()` trả phần tử đầu; `previous()` chưa có phần tử |
| Index bằng `size()` | `previous()` trả phần tử cuối; `next()` chưa có phần tử |
| Index âm hoặc lớn hơn `size()` | `listIterator(index)` ném `IndexOutOfBoundsException` |
| Gọi `hasNext()` / `hasPrevious()` nhiều lần | Không làm dịch chuyển con trỏ |
| Đổi hướng ngay sau `next()` | `previous()` trả lại phần tử vừa đọc |
| Gọi `set()` hoặc `remove()` trước lần đọc đầu | Ném `IllegalStateException` |
| Gọi `remove()` hai lần liên tiếp | Lần gọi thứ hai ném `IllegalStateException` |
| Gọi `add()` rồi gọi `set()` ngay | Ném `IllegalStateException` vì chưa có phần tử được trả về hợp lệ sau `add()` |
| Danh sách không sửa đổi | Thao tác sửa đổi ném `UnsupportedOperationException` |
| Danh sách bị sửa cấu trúc ngoài iterator | Hành vi tuân theo chính sách của danh sách; iterator fail-fast có thể ném `ConcurrentModificationException` |

## Kết luận

`listIterator()` tạo con trỏ ở đầu danh sách; `listIterator(index)` tạo con trỏ tại một vị trí từ `0` đến `size()`, bao gồm cả vị trí cuối. Từ con trỏ đó, `next()` và `previous()` di chuyển theo hai hướng, còn `nextIndex()` và `previousIndex()` cho biết phần tử sẽ được đọc ở mỗi hướng. Các thao tác `add()`, `set()` và `remove()` cho phép cập nhật danh sách tại vị trí duyệt khi collection hỗ trợ và trạng thái iterator hợp lệ. Nắm vững miền chỉ số cùng quy tắc trạng thái giúp tránh lỗi biên và xây dựng vòng lặp hai chiều dễ dự đoán.
