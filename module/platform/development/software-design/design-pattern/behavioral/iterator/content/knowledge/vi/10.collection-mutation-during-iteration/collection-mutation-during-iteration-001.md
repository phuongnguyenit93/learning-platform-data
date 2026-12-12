# Phân biệt thay đổi cấu trúc với cập nhật giá trị phần tử

*Chương: Thay đổi collection trong khi đang duyệt*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator cho phép mã sử dụng duyệt tuần tự phần tử mà không cần biết cấu trúc lưu trữ bên trong. Khi collection thay đổi trong lúc một iterator đang hoạt động, điều quan trọng là xác định thay đổi đó có làm biến đổi cấu trúc duyệt hay chỉ cập nhật giá trị của phần tử hiện có.

Hai loại thay đổi này có thể dẫn đến hành vi rất khác nhau. Thêm hoặc xóa phần tử thường là thay đổi cấu trúc và có thể làm iterator fail-fast. Thay thế giá trị tại một vị trí đã tồn tại thường không làm thay đổi cấu trúc của danh sách. Tuy nhiên, quy tắc cụ thể phụ thuộc vào hợp đồng và cách triển khai collection; không nên suy luận chỉ từ việc một lời gọi có tên `set`, `put` hay `remove`.

Các đoạn mã là ví dụ độc lập và lược bỏ phần khai báo `import`; đoạn kiểm thử dùng các assertion của JUnit. `List.of(...)` yêu cầu Java 9 trở lên.

## 1. Thay đổi cấu trúc và cập nhật giá trị

**Thay đổi cấu trúc (structural modification)** làm thay đổi cấu trúc mà iterator đang duyệt, ví dụ thêm hoặc xóa phần tử, thay đổi số lượng phần tử hoặc thay đổi cách các phần tử được liên kết và sắp xếp trong collection. Với các collection thông thường của Java, iterator thường phát hiện một số thay đổi cấu trúc ngoài iterator và có thể ném `ConcurrentModificationException`.

**Cập nhật giá trị phần tử (non-structural update)** thay đổi dữ liệu gắn với một vị trí hoặc một ánh xạ hiện có mà không làm thay đổi cấu trúc collection. Ví dụ thường gặp là thay phần tử ở một vị trí của `ArrayList` bằng `set(index, value)`, thay giá trị của một khóa đã tồn tại trong `HashMap`, hoặc sửa một trường của đối tượng đang nằm trong danh sách.

| Thao tác | Thay đổi thường gặp | Ý nghĩa đối với iterator thông thường |
|---|---|---|
| `ArrayList.add(value)` | Thêm vị trí/phần tử mới | Thay đổi cấu trúc; iterator fail-fast có thể phát hiện |
| `ArrayList.remove(index)` | Xóa phần tử, dịch các vị trí sau nó | Thay đổi cấu trúc |
| `ArrayList.set(index, value)` | Thay giá trị tại vị trí có sẵn | Không thay đổi kích thước hay cấu trúc danh sách |
| `HashMap.put(existingKey, newValue)` | Thay giá trị của ánh xạ đã có | Không thêm hoặc xóa ánh xạ |
| `HashMap.put(newKey, value)` | Thêm ánh xạ mới | Thay đổi cấu trúc |
| `HashMap.remove(key)` | Xóa ánh xạ | Thay đổi cấu trúc |
| Sửa trường thông thường của một đối tượng trong `List` | Thay đổi trạng thái đối tượng | Không thay đổi cấu trúc danh sách |

Các mô tả trong bảng là hành vi điển hình của những collection được nêu. Một lớp collection khác có thể định nghĩa hành vi riêng. Hãy đọc hợp đồng API của lớp cụ thể, đặc biệt khi sử dụng collection có thứ tự đặc biệt hoặc collection đồng thời.

## 2. Vì sao iterator quan tâm đến cấu trúc?

Iterator thường lưu trạng thái để biết phần tử tiếp theo nằm ở đâu. Trạng thái đó có thể là chỉ số, tham chiếu đến nút kế tiếp, hoặc một vị trí trong cấu trúc dữ liệu. Nếu collection bị thêm hoặc xóa phần tử ngoài iterator, vị trí tiếp theo mà iterator lưu có thể không còn hợp lệ hoặc không còn biểu diễn đúng lượt duyệt ban đầu.

Ví dụ, iterator của một danh sách liên kết có thể giữ tham chiếu đến nút kế tiếp. Nếu một phần tử bị xóa trực tiếp qua collection, các liên kết có thể thay đổi mà iterator không được thông báo. Với danh sách dựa trên mảng, thêm hoặc xóa có thể làm dịch chuyển các vị trí. Cơ chế fail-fast là cách một số iterator phát hiện tình trạng sử dụng đáng ngờ thay vì âm thầm tiếp tục với trạng thái có thể sai.

```mermaid
flowchart TD
    A["Collection đang được duyệt"] --> B{"Loại thay đổi?"}
    B -->|"Thêm / xóa / đổi cấu trúc"| C["Structural modification"]
    B -->|"Thay giá trị hiện có"| D["Non-structural update"]
    C --> E["Iterator fail-fast có thể phát hiện và ném ConcurrentModificationException"]
    D --> F["Iterator thường tiếp tục; giá trị mới có thể được quan sát"]
    E --> G["Dùng thao tác sửa đổi qua iterator hoặc thiết kế lượt duyệt khác"]
    F --> H["Xác định thời điểm đọc và chính sách của collection"]
```

Không phải mọi iterator đều fail-fast. Iterator của collection đồng thời có thể weakly consistent hoặc snapshot. Vì vậy, câu hỏi cần đặt ra là: collection cụ thể cam kết gì khi dữ liệu thay đổi trong lúc duyệt?

## 3. Cập nhật giá trị trong ArrayList

`ArrayList.set(index, value)` thay thế phần tử ở vị trí có sẵn. Số lượng phần tử không đổi, các vị trí khác không bị dịch chuyển. Vì vậy, đây không phải thay đổi cấu trúc của `ArrayList` và không làm iterator fail-fast chỉ vì thao tác `set` đó.

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

Iterator<String> cursor = names.iterator();
System.out.println(cursor.next()); // An

names.set(1, "Binh Nguyen");

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}
// Binh Nguyen
// Chi
```

Trong ví dụ này, iterator của `ArrayList` vẫn có thể tiếp tục vì kích thước và cấu trúc danh sách không đổi. Khi iterator đọc vị trí thứ hai, nó thấy giá trị mới. Đây là hành vi của iterator `ArrayList`; không nên khái quát rằng mọi collection đều phải hiển thị cập nhật theo cùng cách.

Thời điểm cập nhật cũng quan trọng. Nếu iterator đã trả về phần tử ở một vị trí rồi, việc thay giá trị tại vị trí đó không khiến iterator quay lại để trả phần tử lần thứ hai. Iterator tiến theo trạng thái hiện tại của nó.

### 3.1. Dùng ListIterator.set() khi đang duyệt

Nếu mục đích là thay phần tử vừa đọc, `ListIterator.set(value)` thể hiện rõ thao tác đó và không cần truy cập danh sách bằng chỉ số:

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

System.out.println(stages); // [draft, approval, publish]
```

`set()` thay phần tử được trả về gần nhất bởi `next()` hoặc `previous()`. Thao tác này không thêm hoặc xóa phần tử nên không làm thay đổi cấu trúc danh sách. Nó chỉ hợp lệ sau khi iterator đã trả về một phần tử và trước khi trạng thái phần tử đó bị vô hiệu bởi `add()` hoặc `remove()`. Nếu danh sách không hỗ trợ thay thế, lời gọi có thể ném `UnsupportedOperationException`.

## 4. Cập nhật giá trị trong Map

Với `HashMap`, thay giá trị của một khóa đã tồn tại không thêm hoặc xóa ánh xạ. Đây là cập nhật không cấu trúc. Ngược lại, thêm một khóa mới hoặc xóa một khóa làm thay đổi tập ánh xạ và được xem là thay đổi cấu trúc.

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("book", 4);
stock.put("pen", 10);

Iterator<Map.Entry<String, Integer>> cursor =
    stock.entrySet().iterator();

Map.Entry<String, Integer> first = cursor.next();
String firstKey = first.getKey();

stock.put(firstKey, 20); // cập nhật giá trị của khóa đã có

while (cursor.hasNext()) {
    Map.Entry<String, Integer> entry = cursor.next();
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

`HashMap` không bảo đảm thứ tự duyệt, vì vậy không giả định khóa đầu tiên là `book` hay `pen`. Ví dụ chỉ dùng `first.getKey()` để lấy một khóa chắc chắn đang tồn tại rồi thay giá trị của chính khóa đó.

Một cách khác là dùng `Map.Entry.setValue()` để thay giá trị của ánh xạ hiện tại:

```java
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    if (entry.getKey().equals("pen")) {
        entry.setValue(25);
    }
}
```

Với các entry do `HashMap` cung cấp trong quá trình duyệt, `setValue()` cập nhật giá trị ánh xạ mà không thêm hoặc xóa khóa. Hành vi của entry có thể khác với entry của map bất biến hoặc map khác; cần theo hợp đồng của implementation.

Nếu gọi `stock.put("notebook", 3)` trong khi iterator đang duyệt, một ánh xạ mới được thêm. Iterator fail-fast của `HashMap` có thể ném `ConcurrentModificationException` ở thao tác iterator tiếp theo. Tương tự, xóa một khóa trực tiếp qua map trong lúc duyệt có thể làm iterator fail-fast.

## 5. Thay đổi trạng thái của đối tượng nằm trong collection

Collection lưu tham chiếu đến đối tượng. Sửa một trường của đối tượng đó không tự động thêm hoặc xóa phần tử khỏi collection.

```java
final class Task {
    private String title;
    private boolean completed;

    Task(String title) {
        this.title = title;
    }

    String getTitle() {
        return title;
    }

    boolean isCompleted() {
        return completed;
    }

    void complete() {
        completed = true;
    }
}

List<Task> tasks = new ArrayList<>();
tasks.add(new Task("Write tests"));
tasks.add(new Task("Review code"));

Iterator<Task> cursor = tasks.iterator();
while (cursor.hasNext()) {
    Task task = cursor.next();
    task.complete();
}
```

Iterator vẫn đang duyệt cùng các tham chiếu trong danh sách. Trạng thái `completed` của từng đối tượng thay đổi, nhưng số lượng và thứ tự phần tử trong `tasks` không đổi.

Điều này không có nghĩa mọi cập nhật đối tượng đều an toàn khi nhiều luồng cùng truy cập. Iterator fail-fast chỉ liên quan đến chính sách phát hiện thay đổi của collection; nó không bảo vệ các trường của đối tượng khỏi data race. Nếu nhiều luồng đọc và ghi cùng một đối tượng, cần dùng đồng bộ, trường có cơ chế thread-safe phù hợp hoặc thiết kế bất biến.

### 5.1. Cẩn trọng với đối tượng được dùng làm phần tử Set hoặc khóa Map

Nếu `equals()` và `hashCode()` của một đối tượng dựa trên các trường có thể thay đổi, việc sửa những trường đó khi đối tượng đang nằm trong `HashSet` hoặc đang được dùng làm khóa trong `HashMap` có thể làm hỏng khả năng tìm kiếm và loại trùng. Đối tượng vẫn nằm trong bucket được xác định bởi mã băm cũ, trong khi lần tìm kiếm tiếp theo có thể tính ra mã băm mới.

Ví dụ về nguyên tắc thiết kế:

```java
// Không thay đổi các trường tham gia equals()/hashCode()
// khi đối tượng đang được dùng làm khóa trong HashMap hoặc phần tử HashSet.
```

Nếu cần thay đổi những trường đó, hãy loại đối tượng khỏi tập hợp/map trước, cập nhật trạng thái rồi thêm lại bằng một thao tác riêng biệt. Khi đang duyệt, hãy lên kế hoạch cập nhật sau lượt duyệt hoặc dùng iterator và API có hợp đồng phù hợp; không tự ý thêm lại vào cùng collection trong lúc iterator fail-fast đang hoạt động.

## 6. Thay đổi cấu trúc qua iterator và qua collection

Thao tác thêm hoặc xóa có thể là thay đổi cấu trúc, nhưng iterator có thể cung cấp phương thức cho phép một số thay đổi được thực hiện an toàn trong chính lượt duyệt.

Với `Iterator`, `remove()` xóa phần tử được trả về gần nhất bởi `next()` nếu implementation hỗ trợ:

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

Iterator quản lý trạng thái nội bộ sau khi xóa và cập nhật thông tin cần thiết để tiếp tục lượt duyệt. Gọi `jobs.remove(job)` trực tiếp là một thao tác ngoài iterator; với `ArrayList`, nó có thể làm iterator fail-fast.

Với `ListIterator`, có thể dùng `add()`, `set()` và `remove()` theo các quy tắc trạng thái của giao diện. `set()` là cập nhật giá trị không cấu trúc; `add()` và `remove()` thay đổi cấu trúc nhưng được iterator quản lý. Những thao tác này vẫn có thể ném `UnsupportedOperationException` nếu danh sách không hỗ trợ sửa đổi.

## 7. Không suy luận từ ConcurrentModificationException

Các iterator fail-fast của collection thông thường như `ArrayList` và `HashMap` thường lưu một giá trị kỳ vọng về trạng thái cấu trúc. Khi phát hiện thay đổi cấu trúc ngoài iterator, chúng có thể ném `ConcurrentModificationException`.

Trong nhiều implementation của JDK, cơ chế này được hiện thực bằng bộ đếm thay đổi như `modCount` và một giá trị kỳ vọng trong iterator. Đây là chi tiết triển khai giúp hiểu cơ chế, không phải API mà chương trình được phép dựa vào. Tài liệu Java mô tả fail-fast là best-effort: không có bảo đảm rằng mọi thay đổi không hợp lệ đều sẽ được phát hiện.

Vì vậy:

- Không dùng việc có hoặc không có `ConcurrentModificationException` để xác định liệu chương trình có an toàn đa luồng hay không.
- Không giả định mọi thay đổi giá trị đều làm iterator ném ngoại lệ.
- Không giả định mọi thao tác có tên `set` luôn không cấu trúc trong mọi collection.
- Đọc tài liệu lớp cụ thể để biết thao tác nào được phép khi iterator đang hoạt động.

Một chi tiết đáng chú ý là `LinkedHashMap` có thể được cấu hình theo thứ tự truy cập (access-order). Trong cấu hình đó, thao tác truy cập một entry có thể di chuyển entry trong thứ tự liên kết. Vì thế, một lời gọi `get()` tưởng như chỉ đọc giá trị có thể làm thay đổi thứ tự duyệt và được xem là thay đổi cấu trúc đối với iterator của map này. Đây là lý do cần xét chính sách cụ thể của implementation thay vì chỉ xét tên phương thức.

## 8. Các loại iterator khi collection thay đổi

Không phải mọi collection đều dùng chính sách fail-fast. Một số collection đồng thời có hợp đồng iterator khác:

| Chính sách | Cách phản ứng với thay đổi ngoài iterator | Ví dụ |
|---|---|---|
| Fail-fast | Có thể phát hiện thay đổi cấu trúc và ném `ConcurrentModificationException` | `ArrayList`, `HashMap` |
| Weakly consistent | Có thể tiếp tục duyệt trong khi collection được cập nhật; có thể thấy một phần cập nhật | `ConcurrentHashMap`, `ConcurrentSkipListSet` |
| Snapshot | Duyệt trạng thái tại thời điểm tạo iterator; không phản ánh cập nhật sau đó | `CopyOnWriteArrayList`, `CopyOnWriteArraySet` |

Weakly consistent không có nghĩa iterator sẽ thấy mọi thay đổi mới hoặc biểu diễn một ảnh chụp nguyên tử. Snapshot không có nghĩa collection ngừng thay đổi; chỉ lượt duyệt hiện tại giữ ảnh chụp riêng. Chọn loại collection dựa trên yêu cầu nhất quán, tần suất đọc/ghi và chi phí bộ nhớ.

## 9. Quy trình quyết định trước khi cập nhật trong lúc duyệt

Trước khi sửa dữ liệu trong một vòng lặp, hãy trả lời lần lượt:

1. **Có thay đổi cấu trúc không?** Thêm, xóa, thay đổi liên kết hoặc thứ tự duyệt có thể làm iterator mất trạng thái hợp lệ.
2. **Collection cụ thể cam kết gì?** Xem tài liệu về iterator, fail-fast, snapshot hoặc weakly consistent.
3. **Có API sửa đổi trên iterator không?** Dùng `Iterator.remove()` hoặc `ListIterator.add/set/remove()` nếu thao tác được hỗ trợ.
4. **Chỉ cần cập nhật giá trị hiện có?** Với `List`, cân nhắc `ListIterator.set()`; với `Map`, cập nhật giá trị của khóa đã có hoặc dùng `Map.Entry.setValue()` nếu entry hỗ trợ.
5. **Có nhiều luồng cùng truy cập không?** Chọn đồng bộ hoặc collection đồng thời có hợp đồng phù hợp; fail-fast không thay thế đồng bộ.
6. **Phần tử có tham gia equals/hashCode không?** Tránh thay đổi các trường đó khi đối tượng đang được lưu trong `HashSet` hoặc dùng làm khóa `HashMap`.

## 10. Kiểm thử sự khác nhau giữa hai loại thay đổi

Kiểm thử nên xác nhận hành vi theo loại collection cụ thể. Ví dụ với `ArrayList`, có thể kiểm tra rằng thay thế giá trị ở vị trí hiện có không làm hỏng iterator và iterator đọc giá trị mới nếu vị trí đó chưa được duyệt:

```java
List<String> values = new ArrayList<>(
    Arrays.asList("one", "two", "three")
);
Iterator<String> cursor = values.iterator();

assertEquals("one", cursor.next());
values.set(1, "TWO");

assertEquals("TWO", cursor.next());
assertEquals("three", cursor.next());
assertFalse(cursor.hasNext());
```

Một kiểm thử riêng xác nhận xóa qua iterator:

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

Khi kiểm thử thay đổi cấu trúc trực tiếp, có thể xác nhận iterator fail-fast của implementation cụ thể có phát hiện thay đổi trong điều kiện kiểm thử. Tuy nhiên, không viết logic sản phẩm phụ thuộc vào ngoại lệ này để đảm bảo tính đúng đắn, vì fail-fast là best-effort.

## 11. Các trường hợp biên cần kiểm tra

| Trường hợp | Điều cần xác minh |
|---|---|
| Thay giá trị ở vị trí chưa được duyệt trong `ArrayList` | Iterator tiếp tục và có thể đọc giá trị mới |
| Thay giá trị ở vị trí đã duyệt | Iterator không tự quay lại đọc lần nữa |
| Thay đổi trường của đối tượng trong `List` | Cấu trúc danh sách giữ nguyên; chính sách đồng bộ đối tượng vẫn cần được xét riêng |
| Cập nhật giá trị của khóa đã có trong `HashMap` | Không thêm hoặc xóa ánh xạ |
| Thêm khóa mới hoặc xóa khóa trong `HashMap` | Thay đổi cấu trúc; iterator fail-fast có thể phát hiện |
| Xóa phần tử qua `Iterator.remove()` | Iterator tiếp tục theo trạng thái được cập nhật |
| Gọi `remove()` trước `next()` hoặc hai lần liên tiếp | Ném `IllegalStateException` theo hợp đồng `Iterator` |
| Collection không hỗ trợ sửa đổi | Thao tác sửa đổi ném `UnsupportedOperationException` |
| Thay đổi trường tham gia `hashCode()` khi nằm trong `HashSet` | Có thể làm hỏng khả năng tìm kiếm hoặc loại trùng |
| Collection đồng thời thay đổi trong khi duyệt | Hành vi theo chính sách weakly consistent hoặc snapshot đã công bố |

## Kết luận

Thay đổi cấu trúc tác động đến cách iterator đi đến phần tử tiếp theo; cập nhật giá trị thường giữ nguyên số lượng và cấu trúc collection. Với các collection thông thường, thay thế giá trị hiện có như `ArrayList.set()` hoặc cập nhật giá trị của khóa đã tồn tại trong `HashMap` thường không làm iterator fail-fast, trong khi thêm hoặc xóa phần tử có thể làm điều đó. Hãy phân biệt rõ hai loại thay đổi, sử dụng API sửa đổi của iterator khi cần thêm hoặc xóa trong lượt duyệt, và luôn dựa vào hợp đồng của collection cụ thể.
