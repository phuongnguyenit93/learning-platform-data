# Thứ tự duyệt, quyền sửa đổi và vòng đời là quyết định của từng iterator

*Chương: Vai trò, cộng tác và biến thể thiết kế Iterator*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator giúp mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Tuy nhiên, một giao diện duyệt chung không có nghĩa mọi iterator đều hoạt động giống nhau. Mỗi cách triển khai cần xác định rõ thứ tự trả phần tử, quyền sửa đổi tập hợp và cách iterator phản ứng khi dữ liệu thay đổi trong suốt lượt duyệt.

Một số ví dụ dùng `List.of`, được hỗ trợ từ Java 9.

Ba quyết định này ảnh hưởng trực tiếp đến cách client sử dụng iterator. Một iterator có thể chỉ đọc theo thứ tự chèn; iterator khác có thể đi ngược, cho phép xóa phần tử vừa trả về hoặc duyệt trên ảnh chụp dữ liệu tại thời điểm bắt đầu. Thiết kế tốt làm rõ các chính sách đó qua hợp đồng của tập hợp và iterator.

## 1. Vai trò trong thiết kế Iterator

Mẫu Iterator thường có bốn vai trò thiết kế và một phía sử dụng:

- **Aggregate (tập hợp):** công bố cách tạo iterator.
- **Concrete Aggregate (tập hợp cụ thể):** quản lý các phần tử và tạo iterator phù hợp với cách duyệt mà nó hỗ trợ.
- **Iterator (giao diện iterator):** định nghĩa các thao tác duyệt mà client có thể gọi.
- **Concrete Iterator (iterator cụ thể):** lưu trạng thái lượt duyệt và hiện thực thứ tự, quyền sửa đổi cùng chính sách nhất quán dữ liệu.
- **Client:** yêu cầu iterator và tiêu thụ phần tử thông qua hợp đồng được công bố.

Trong Java, `Iterable<T>` thường đảm nhiệm vai trò tập hợp có thể duyệt thông qua phương thức `iterator()`, còn `Iterator<T>` định nghĩa hợp đồng duyệt cơ bản. Các collection như `ArrayList`, `LinkedHashSet` hay `TreeSet` cung cấp những iterator cụ thể với hành vi phù hợp với loại collection đó.

```mermaid
flowchart LR
    Client["Client"] -->|"iterator()"| Aggregate["Iterable<T>"]
    Aggregate -. "được hiện thực bởi" .-> ConcreteAggregate["Collection cụ thể"]
    ConcreteAggregate -->|"tạo iterator"| ConcreteIterator["Iterator cụ thể"]
    ConcreteIterator -. "tuân theo" .-> Iterator["Iterator<T>"]
    ConcreteIterator -->|"đọc / cập nhật theo chính sách"| Data["Dữ liệu tập hợp"]
```

Một tập hợp có thể cung cấp nhiều cách duyệt. Chẳng hạn, một cây có thể hỗ trợ duyệt tiền thứ tự, trung thứ tự và hậu thứ tự; một danh sách có thể hỗ trợ duyệt xuôi và ngược. Mỗi iterator cụ thể giữ trạng thái riêng để thực hiện đúng biến thể được yêu cầu.

## 2. Thứ tự duyệt là một phần của hợp đồng

`Iterator<T>` chỉ quy định cách hỏi còn phần tử và lấy phần tử tiếp theo. Bản thân giao diện này không áp đặt một thứ tự chung cho mọi tập hợp. Thứ tự phụ thuộc vào hợp đồng của collection và cách iterator cụ thể được triển khai.

| Collection trong Java | Thứ tự duyệt thường được bảo đảm |
|---|---|
| `ArrayList`, `LinkedList` | Theo thứ tự phần tử trong danh sách, từ đầu đến cuối |
| `LinkedHashSet` | Theo thứ tự liên kết đã xác định, mặc định là thứ tự chèn |
| `TreeSet` | Theo thứ tự tự nhiên hoặc `Comparator` được sử dụng |
| `HashSet` | Không bảo đảm thứ tự duyệt cụ thể |

Ví dụ, hai đoạn mã dưới đây đều sử dụng `Iterator<String>`, nhưng thứ tự có ý nghĩa khác nhau vì collection đặt ra chính sách khác nhau:

```java
Set<String> insertionOrder = new LinkedHashSet<>();
insertionOrder.add("C");
insertionOrder.add("A");
insertionOrder.add("B");

Set<String> sortedOrder = new TreeSet<>();
sortedOrder.add("C");
sortedOrder.add("A");
sortedOrder.add("B");

insertionOrder.forEach(System.out::println); // C, A, B
sortedOrder.forEach(System.out::println);    // A, B, C
```

Nếu client cần thứ tự ổn định, API phải nói rõ thứ tự đó. Không nên dựa vào thứ tự quan sát được tình cờ từ `HashSet` hoặc `HashMap`; thứ tự này có thể thay đổi theo dữ liệu, cách triển khai hoặc phiên bản chạy.

### 2.1. Một tập hợp có thể cung cấp nhiều biến thể thứ tự

Với `List`, `ListIterator` hỗ trợ duyệt theo cả hai hướng. Iterator bắt đầu ở một vị trí xác định; nếu bắt đầu tại `list.size()`, client có thể đi ngược từ cuối danh sách:

```java
List<String> stages = List.of("draft", "review", "publish");
ListIterator<String> cursor = stages.listIterator(stages.size());

while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
// publish, review, draft
```

Đối với cây hoặc đồ thị, các biến thể có thể biểu diễn thuật toán khác nhau như duyệt theo chiều sâu (DFS), chiều rộng (BFS), hoặc chỉ trả về các nút thỏa điều kiện. Client chọn đúng biến thể theo nhu cầu, trong khi chi tiết cấu trúc vẫn do tập hợp quản lý.

## 3. Quyền sửa đổi trong khi duyệt

Một iterator cần công bố client được phép làm gì với dữ liệu. Có thể chia hành vi thành ba nhóm:

1. **Chỉ đọc:** iterator trả phần tử nhưng không cho phép xóa hoặc thay thế phần tử thông qua iterator.
2. **Xóa có kiểm soát:** iterator cho phép xóa phần tử vừa được trả về.
3. **Sửa đổi hai chiều:** iterator hỗ trợ thêm, thay thế hoặc xóa phần tử tại vị trí duyệt.

### 3.1. `Iterator.remove()` xóa phần tử vừa trả về

Trong Java, `Iterator.remove()` là thao tác tùy chọn. Với iterator hỗ trợ xóa, thao tác này xóa phần tử được trả về gần nhất bởi `next()`. Mỗi lần gọi `next()` chỉ cho phép một lần `remove()` tương ứng. Gọi `remove()` trước `next()` hoặc gọi hai lần liên tiếp mà không có lần `next()` mới sẽ gây `IllegalStateException`.

```java
List<String> jobs = new ArrayList<>(
    List.of("done", "running", "done", "queued")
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

Ở đây, iterator cập nhật collection theo cách được collection hỗ trợ. Client không tự xóa trực tiếp trên `jobs` trong lúc iterator đang duyệt. Cách làm đó tránh làm mất đồng bộ trạng thái duyệt ở những collection có iterator fail-fast.

Nếu iterator không hỗ trợ xóa, `remove()` ném `UnsupportedOperationException`. Ví dụ, iterator của một số collection bất biến hoặc iterator snapshot không cho phép thay đổi tập hợp.

### 3.2. `ListIterator` hỗ trợ thêm và thay thế

`ListIterator<E>` mở rộng `Iterator<E>` cho danh sách. Ngoài `hasNext()` và `next()`, nó cung cấp `hasPrevious()`, `previous()`, `nextIndex()`, `previousIndex()`, `add(E)` và `set(E)`.

- `add(value)` chèn phần tử tại vị trí con trỏ hiện tại; phần tử mới nằm trước phần tử mà `next()` sẽ trả về tiếp theo.
- `set(value)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`.
- `remove()` xóa phần tử được trả về gần nhất, theo quy tắc trạng thái tương tự iterator.

Ví dụ sau thay bước `review` thành `approval`, rồi chèn bước `notify` ngay sau đó:

```java
List<String> stages = new ArrayList<>(
    List.of("draft", "review", "publish")
);

ListIterator<String> cursor = stages.listIterator();
while (cursor.hasNext()) {
    String stage = cursor.next();
    if (stage.equals("review")) {
        cursor.set("approval");
        cursor.add("notify");
    }
}

System.out.println(stages); // [draft, approval, notify, publish]
```

`ListIterator` cho phép client thay đổi danh sách ngay tại vị trí đang duyệt mà không phải tự quản lý chỉ số. Tuy nhiên, các thao tác sửa đổi này vẫn có thể không được hỗ trợ bởi một danh sách cụ thể; khi đó chúng ném `UnsupportedOperationException`.

### 3.3. Tách quyền đọc và quyền sửa đổi

Một API có thể chỉ công bố `Iterable<T>` để người dùng duyệt, trong khi giữ quyền sửa đổi ở các phương thức nghiệp vụ như `addTask`, `completeTask` hoặc `removeTask`. Cách thiết kế này giúp giới hạn khả năng mà client có thể thực hiện và bảo vệ các bất biến của tập hợp.

Ví dụ, `Collections.unmodifiableList(source)` tạo một view không cho sửa đổi thông qua view đó. Iterator lấy từ view không thể xóa phần tử. Đây là view không sửa đổi, không phải ảnh chụp: thay đổi hợp lệ trên `source` vẫn có thể được nhìn thấy qua view và iterator có thể chịu chính sách duyệt của collection nền.

## 4. Vòng đời và trạng thái dữ liệu trong lượt duyệt

Một iterator thường giữ con trỏ hoặc trạng thái riêng. Gọi `iterator()` lần nữa thường tạo một lượt duyệt mới, bắt đầu theo quy tắc của tập hợp. Khi một iterator đã đi hết, `hasNext()` trả về `false`; gọi `next()` tiếp theo phải ném `NoSuchElementException`. Giao diện `Iterator` không có thao tác đặt lại về đầu.

Quan trọng hơn, iterator có thể quan sát dữ liệu thay đổi theo những chính sách khác nhau. Ba nhóm hành vi thường gặp là fail-fast, weakly consistent và snapshot.

### 4.1. Fail-fast: phát hiện thay đổi cấu trúc ngoài iterator

Các iterator của `ArrayList` và nhiều collection thông thường có cơ chế fail-fast. Nếu collection bị thay đổi cấu trúc trong khi duyệt bằng một cách không được iterator hỗ trợ, iterator có thể ném `ConcurrentModificationException`.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi", "Dũng"));

for (String name : names) {
    if (name.equals("Bình")) {
        names.remove(name); // có thể làm iterator fail-fast
    }
}
```

Vòng lặp `for-each` sử dụng iterator bên dưới. Vì vậy, xóa trực tiếp trên `names` trong vòng lặp có thể làm iterator phát hiện thay đổi cấu trúc. Nếu cần xóa trong lúc duyệt, hãy dùng `Iterator.remove()` khi được hỗ trợ, hoặc dùng phương thức phù hợp như `removeIf`.

Fail-fast là cơ chế phát hiện lỗi theo hướng best-effort. Tài liệu Java không xem `ConcurrentModificationException` là bảo đảm đồng bộ luồng hoặc cơ chế kiểm soát đồng thời; chương trình không được dựa vào việc ngoại lệ chắc chắn xuất hiện để đảm bảo tính đúng đắn.

### 4.2. Weakly consistent: cho phép duyệt khi có cập nhật đồng thời

Một số collection đồng thời, chẳng hạn các view của `ConcurrentHashMap`, cung cấp iterator weakly consistent. Iterator có thể quan sát một phần thay đổi xảy ra sau khi lượt duyệt bắt đầu, tiếp tục duyệt khi collection được cập nhật và không ném `ConcurrentModificationException` chỉ vì những cập nhật đó.

Điều này hữu ích khi nhiều luồng cần đọc và cập nhật dữ liệu đồng thời. Đổi lại, lượt duyệt không đại diện cho một ảnh chụp nhất quán tại một thời điểm duy nhất. Client không nên giả định nó sẽ thấy toàn bộ thay đổi mới hoặc một trạng thái nguyên tử của collection.

### 4.3. Snapshot: duyệt trên ảnh chụp tại thời điểm tạo iterator

`CopyOnWriteArrayList` sử dụng iterator snapshot. Iterator giữ tham chiếu đến mảng trạng thái tại thời điểm được tạo; các cập nhật sau đó tạo trạng thái mảng mới nhưng không làm thay đổi nội dung mà iterator hiện tại đang duyệt.

```java
CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>(List.of("A", "B"));

Iterator<String> snapshot = listeners.iterator();
listeners.add("C");

while (snapshot.hasNext()) {
    System.out.println(snapshot.next());
}
// Iterator hiện tại chỉ duyệt A, B.

System.out.println(listeners); // [A, B, C]
```

Iterator snapshot không phản ánh phần tử thêm sau khi nó được tạo. Nó cũng không hỗ trợ `remove()`. Chính sách này phù hợp khi lượt đọc cần ổn định và số lần ghi không quá nhiều, vì thao tác ghi của `CopyOnWriteArrayList` phải tạo bản sao mảng.

### 4.4. So sánh các chính sách nhất quán

| Chính sách | Thay đổi bên ngoài trong lúc duyệt | Hành vi điển hình | Phù hợp khi |
|---|---|---|---|
| Fail-fast | Có thể bị phát hiện | Có thể ném `ConcurrentModificationException` | Phát hiện sớm lỗi sửa collection sai cách trong luồng thông thường |
| Weakly consistent | Được phép xảy ra đồng thời | Tiếp tục duyệt, có thể thấy một phần cập nhật | Nhiều luồng cần duyệt và cập nhật đồng thời |
| Snapshot | Không làm thay đổi ảnh chụp đang duyệt | Iterator tiếp tục thấy trạng thái lúc tạo | Cần lượt đọc ổn định trong khi dữ liệu nền tiếp tục thay đổi |

Không có chính sách nào luôn tốt nhất. Thiết kế cần chọn hành vi phù hợp với yêu cầu về tính nhất quán, hiệu năng, tần suất đọc/ghi và mức độ phức tạp mà client có thể chấp nhận.

## 5. Vòng đời iterator và tài nguyên bên ngoài

`Iterator` tiêu chuẩn không có phương thức `close()`. Với iterator chỉ giữ con trỏ đến collection trong bộ nhớ, điều này thường không gây vấn đề: khi client không còn tham chiếu đến iterator, đối tượng có thể được thu hồi theo cơ chế quản lý bộ nhớ của Java.

Một nguồn dữ liệu có thể cần giữ tài nguyên bên ngoài như file, socket hoặc cursor cơ sở dữ liệu. Nếu iterator tự mở và giữ tài nguyên như vậy, giao diện `Iterator` đơn thuần không cho client biết khi nào phải đóng tài nguyên. Thiết kế cần công bố rõ vòng đời, chẳng hạn cung cấp một đối tượng triển khai `AutoCloseable` hoặc một API dạng `Stream` có thể đóng.

Ví dụ, khi duyệt các dòng từ `Files.lines`, cần đóng stream bằng try-with-resources. Việc lấy iterator từ stream không thay thế trách nhiệm đóng stream:

```java
try (Stream<String> lines = Files.lines(Paths.get("input.txt"))) {
    Iterator<String> cursor = lines.iterator();
    while (cursor.hasNext()) {
        System.out.println(cursor.next());
    }
}
```

Ở ví dụ này, khối `try` đóng `Stream` sau khi duyệt xong, kể cả khi có ngoại lệ. Nếu tự thiết kế iterator đọc dữ liệu từ tài nguyên bên ngoài, cần mô tả ai sở hữu tài nguyên, ai đóng nó và hành vi khi client dừng duyệt giữa chừng.

## 6. Chọn biến thể iterator theo yêu cầu

Các giao diện và collection Java cung cấp những mức năng lực khác nhau. Chọn loại phù hợp giúp API thể hiện đúng điều client cần:

| Kiểu | Năng lực chính | Điểm cần cân nhắc |
|---|---|---|
| `Iterable<T>` | Cung cấp iterator để duyệt bằng `for-each` | Không mô tả quyền sửa đổi hay thứ tự cụ thể; cần xem hợp đồng của collection |
| `Iterator<T>` | Duyệt tiến bằng `hasNext()` và `next()`; có thể hỗ trợ `remove()` | Không có duyệt ngược hoặc đặt lại |
| `ListIterator<T>` | Duyệt hai chiều, xem vị trí, thêm, thay thế và xóa | Chỉ dành cho danh sách; thao tác sửa đổi có thể không được hỗ trợ |
| `Enumeration<T>` | Giao diện duyệt tiến kiểu cũ, chủ yếu đọc | Không có `remove()`; thường gặp trong API Java cũ |
| `Spliterator<T>` | Duyệt phần tử, có thể chia phần việc và công bố đặc tính nguồn | Hữu ích cho xử lý tuần tự/song song; hợp đồng và đặc tính cần được xem xét riêng |

Khi thiết kế API, hãy tự trả lời các câu hỏi sau trước khi chọn biến thể:

1. Thứ tự có ổn định và có ý nghĩa nghiệp vụ không? Có cần nhiều thứ tự duyệt khác nhau không?
2. Client chỉ đọc hay được phép xóa, thêm hoặc thay thế phần tử?
3. Dữ liệu có thể thay đổi trong lúc duyệt không? Client cần fail-fast, weakly consistent hay snapshot?
4. Mỗi iterator có trạng thái độc lập không? Khi hết phần tử, client phải tạo lượt duyệt mới như thế nào?
5. Iterator có giữ tài nguyên bên ngoài cần đóng không? Ai chịu trách nhiệm kết thúc vòng đời đó?

## 7. Các trường hợp biên cần kiểm tra

Khi cài đặt iterator hoặc công bố một biến thể mới, hãy kiểm tra các tình huống sau:

| Trường hợp | Kết quả hoặc hợp đồng cần xác minh |
|---|---|
| Tập hợp rỗng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |
| Chỉ có một phần tử | Phần tử được trả đúng một lần; sau đó iterator hết |
| Gọi `hasNext()` nhiều lần | Không làm bỏ qua hoặc tiêu thụ phần tử |
| Gọi `remove()` sai thời điểm | Ném `IllegalStateException` theo hợp đồng khi không có phần tử hợp lệ vừa được trả về |
| Iterator chỉ đọc | Thao tác sửa đổi không được hỗ trợ và ném `UnsupportedOperationException` |
| `ListIterator` ở đầu hoặc cuối | `hasPrevious()` / `hasNext()` phản ánh đúng vị trí con trỏ |
| Thay đổi collection ngoài iterator | Hành vi khớp chính sách fail-fast, weakly consistent hoặc snapshot đã công bố |
| Tạo hai iterator | Mỗi lượt duyệt giữ trạng thái riêng theo hợp đồng của tập hợp |
| Dừng duyệt giữa chừng | Tài nguyên bên ngoài, nếu có, vẫn được đóng đúng cách |

Một iterator dễ sử dụng là iterator có chính sách nhất quán, dễ dự đoán và được mô tả rõ. Client cần biết phần tử được trả theo thứ tự nào, có thể sửa đổi dữ liệu bằng cách nào, và những thay đổi đồng thời có ảnh hưởng ra sao. Những quyết định đó làm nên biến thể cụ thể của mẫu Iterator và giúp ranh giới giữa tập hợp với mã sử dụng được giữ vững.
