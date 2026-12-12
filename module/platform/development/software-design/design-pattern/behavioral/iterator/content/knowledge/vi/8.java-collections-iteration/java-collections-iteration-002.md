# Duyệt Set theo bảo đảm thứ tự của từng loại tập hợp

*Chương: Sử dụng Iterator với Java Collections Framework*

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR**, mẫu Iterator giúp duyệt tuần tự các phần tử mà mã sử dụng không cần biết cấu trúc lưu trữ bên trong. Với Java Collections Framework, `Set<E>` biểu diễn tập hợp không chứa phần tử trùng lặp theo định nghĩa của loại tập hợp. Tuy nhiên, `Set` không tự cam kết một thứ tự duyệt chung. Thứ tự quan sát được phụ thuộc vào lớp triển khai và hợp đồng của nó.

Bài học này giải thích cách chọn và sử dụng `Iterator` để duyệt `Set`, phân biệt thứ tự không được bảo đảm, thứ tự chèn, thứ tự sắp xếp và thứ tự theo khai báo enum. Người học cũng cần biết cách kiểm thử đúng hợp đồng, xử lý thay đổi trong lúc duyệt và nhận diện các collection đồng thời có chính sách iterator riêng.

Các đoạn mã là ví dụ độc lập và lược bỏ phần khai báo `import` để tập trung vào cách duyệt; ví dụ kiểm thử dùng `assertEquals` của JUnit.

## 1. Hợp đồng Set và thứ tự duyệt

Giao diện `Set<E>` mở rộng `Collection<E>`. Nó quy định tính duy nhất của phần tử, nhưng bản thân `Set` không quy định thứ tự lặp qua các phần tử. Vì vậy, không thể suy ra thứ tự từ kiểu biến khai báo:

```java
Set<String> names = ...;
```

Muốn hiểu thứ tự, cần biết đối tượng thực tế được tạo từ lớp nào và tài liệu lớp đó cam kết điều gì. Ví dụ:

- `HashSet` không bảo đảm thứ tự duyệt.
- `LinkedHashSet` duyệt theo thứ tự liên kết, mặc định là thứ tự thêm vào.
- `TreeSet` duyệt theo thứ tự tự nhiên hoặc `Comparator` đã cấu hình.
- `EnumSet` duyệt theo thứ tự khai báo của các hằng enum.

Sự khác nhau này quan trọng khi hiển thị dữ liệu, tạo báo cáo, xử lý theo ưu tiên hoặc viết kiểm thử. Nếu thuật toán cần một thứ tự cụ thể, hãy chọn một loại tập hợp có cam kết phù hợp hoặc sắp xếp dữ liệu rõ ràng trước khi xử lý.

## 2. Duyệt Set bằng Iterator

`Set` kế thừa phương thức `iterator()` từ `Iterable`. Iterator cung cấp các thao tác cơ bản:

- `hasNext()` cho biết còn phần tử để đọc hay không.
- `next()` trả phần tử kế tiếp và tiến trạng thái duyệt.
- `remove()` xóa phần tử vừa được `next()` trả về nếu iterator hỗ trợ thao tác này.

Ví dụ duyệt một tập hợp bằng iterator:

```java
Set<String> tags = new LinkedHashSet<>();
tags.add("java");
tags.add("iterator");
tags.add("collections");

Iterator<String> cursor = tags.iterator();
while (cursor.hasNext()) {
    String tag = cursor.next();
    System.out.println(tag);
}
```

Vòng lặp `for-each` cũng sử dụng iterator ở bên dưới:

```java
for (String tag : tags) {
    System.out.println(tag);
}
```

Hai cách trên duyệt theo thứ tự mà `tags` cung cấp. `Iterator` không tự sắp xếp phần tử; nó chỉ phơi bày lần lượt các phần tử theo thứ tự của iterator cụ thể.

Một hàm nhận `Set` có thể xử lý nhiều loại tập hợp, nhưng nếu hàm yêu cầu thứ tự cụ thể, kiểu tham số `Set` chưa diễn đạt đủ hợp đồng. Khi đó, hãy nhận `SortedSet`/`NavigableSet`, nhận một collection có thứ tự được quy định rõ, hoặc yêu cầu caller truyền `Comparator`/danh sách đã sắp xếp.

## 3. HashSet: không dựa vào thứ tự quan sát được

`HashSet<E>` lưu trữ phần tử dựa trên mã băm và phép so sánh bằng nhau. Lớp này được tối ưu cho các thao tác như thêm, tìm và xóa phần tử trung bình nhanh trong điều kiện phân bố mã băm phù hợp. Đổi lại, nó không bảo đảm thứ tự duyệt.

```java
Set<String> codes = new HashSet<>();
codes.add("B2");
codes.add("A1");
codes.add("C3");

for (String code : codes) {
    System.out.println(code);
}
```

Đoạn mã trên hợp lệ, nhưng chương trình không được giả định kết quả luôn là `B2`, `A1`, `C3` hoặc một thứ tự cụ thể nào khác. Thứ tự có thể thay đổi khi phần tử thay đổi, bảng băm mở rộng hoặc cách triển khai thay đổi. Kể cả khi một lần chạy cho kết quả có vẻ ổn định, đó không phải cam kết API.

Hãy dùng `HashSet` khi thứ tự không quan trọng và cần tập hợp loại trùng. Nếu cần in theo thứ tự chữ cái, có thể tạo `TreeSet` hoặc sao chép sang danh sách rồi sắp xếp:

```java
List<String> sortedCodes = new ArrayList<>(codes);
Collections.sort(sortedCodes);

for (String code : sortedCodes) {
    System.out.println(code);
}
```

Trong trường hợp này, danh sách đã sắp xếp là kết quả có thứ tự rõ ràng. Việc sắp xếp không thay đổi thứ tự iterator của `codes`.

## 4. LinkedHashSet: giữ thứ tự thêm vào

`LinkedHashSet<E>` kết hợp tính duy nhất của `Set` với thứ tự liên kết. Với cách sử dụng thông thường, iterator trả phần tử theo thứ tự chúng được thêm thành công vào tập hợp.

```java
Set<String> steps = new LinkedHashSet<>();
steps.add("create");
steps.add("review");
steps.add("approve");
steps.add("review"); // phần tử đã tồn tại, không tạo phần tử mới

for (String step : steps) {
    System.out.println(step);
}
// create, review, approve
```

Lần thêm `review` thứ hai không tạo bản sao và không thay đổi vị trí hiện có của phần tử. Nếu xóa một phần tử rồi thêm lại, lần thêm mới đưa nó vào cuối thứ tự thêm vào:

```java
steps.remove("review");
steps.add("review");
// Thứ tự hiện tại: create, approve, review
```

`LinkedHashSet` phù hợp khi cần loại trùng nhưng vẫn muốn giữ thứ tự đầu vào, chẳng hạn loại các từ khóa trùng trong một tệp mà vẫn giữ lần xuất hiện đầu tiên. Nó cũng giúp kiểm thử đầu ra theo thứ tự thêm vào một cách rõ ràng.

Từ Java 21, `LinkedHashSet` còn tham gia hệ phân cấp `SequencedSet`, cung cấp các thao tác cho tập hợp có thứ tự gặp (encounter order), bao gồm truy cập view đảo ngược và thao tác thêm ở hai đầu. Nếu dự án dùng API này, hãy ghi rõ phiên bản Java yêu cầu; các ví dụ cơ bản trong bài vẫn dùng `Set` và `LinkedHashSet` truyền thống.

## 5. TreeSet: duyệt theo thứ tự sắp xếp

`TreeSet<E>` triển khai `NavigableSet<E>`. Iterator thông thường duyệt phần tử theo thứ tự tăng dần dựa trên thứ tự tự nhiên (`Comparable`) hoặc `Comparator` được cung cấp khi tạo tập hợp.

```java
NavigableSet<String> priorities = new TreeSet<>();
priorities.add("medium");
priorities.add("low");
priorities.add("high");

for (String priority : priorities) {
    System.out.println(priority);
}
// high, low, medium (thứ tự từ điển)
```

Có thể truyền comparator để xác định thứ tự nghiệp vụ:

```java
Comparator<String> byLengthThenAlphabetically =
    Comparator.comparingInt(String::length)
              .thenComparing(Comparator.naturalOrder());

Set<String> labels = new TreeSet<>(byLengthThenAlphabetically);
labels.add("pear");
labels.add("fig");
labels.add("plum");
labels.add("apple");

System.out.println(labels); // [fig, pear, plum, apple]
```

Comparator trước hết so sánh độ dài, sau đó so sánh từ điển để phân biệt các chuỗi có cùng độ dài. Nhờ đó, thứ tự duyệt phản ánh quy tắc đã định nghĩa.

### 5.1. Comparator quyết định cả thứ tự lẫn tính duy nhất

Trong `TreeSet`, hai phần tử được xem là cùng vị trí sắp xếp khi comparator trả về `0` (hoặc khi thứ tự tự nhiên cho kết quả tương đương). Phần tử thứ hai khi đó không được thêm vào tập hợp, ngay cả khi `equals()` của hai đối tượng trả về `false`.

Ví dụ, comparator không phân biệt chữ hoa chữ thường:

```java
Set<String> words = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
words.add("Java");
boolean addedAgain = words.add("JAVA");

System.out.println(addedAgain); // false
System.out.println(words);      // chỉ có một phần tử
```

Đây là hành vi có chủ đích của `TreeSet`, nhưng comparator nên nhất quán với `equals()` để tập hợp tuân thủ đầy đủ hợp đồng tổng quát của `Set`. Nếu comparator coi hai đối tượng khác nhau là bằng nhau trong khi `equals()` không coi chúng bằng nhau, các thao tác tập hợp có thể gây bất ngờ khi phối hợp với những loại `Set` khác.

`TreeSet` còn hỗ trợ các thao tác như `first()`, `last()`, `lower()`, `higher()`, `headSet()` và `tailSet()`. Dùng `descendingIterator()` hoặc `descendingSet()` khi cần thứ tự giảm dần:

```java
Iterator<String> descending = priorities.descendingIterator();

while (descending.hasNext()) {
    System.out.println(descending.next());
}
```

Khai báo bằng `NavigableSet<String>` giúp thể hiện rõ rằng client cần các thao tác điều hướng của tập hợp có thứ tự.

```java
NavigableSet<Integer> scores = new TreeSet<>();
scores.add(72);
scores.add(95);
scores.add(81);

Iterator<Integer> descendingScores = scores.descendingIterator();
while (descendingScores.hasNext()) {
    System.out.println(descendingScores.next());
}
// 95, 81, 72
```

## 6. EnumSet: thứ tự theo khai báo enum

`EnumSet<E extends Enum<E>>` là tập hợp chuyên biệt cho một kiểu enum. Iterator của nó duyệt các hằng theo thứ tự khai báo trong enum, không theo thứ tự chúng được thêm vào.

```java
enum Permission {
    READ,
    WRITE,
    EXECUTE,
    ADMIN
}

Set<Permission> permissions = EnumSet.noneOf(Permission.class);
permissions.add(Permission.ADMIN);
permissions.add(Permission.READ);
permissions.add(Permission.EXECUTE);

for (Permission permission : permissions) {
    System.out.println(permission);
}
// READ, EXECUTE, ADMIN
```

Thứ tự ở đây theo khai báo `READ`, `WRITE`, `EXECUTE`, `ADMIN`, sau đó chỉ giữ những giá trị có mặt trong tập hợp. `EnumSet` hữu ích khi biểu diễn cờ hoặc nhóm quyền có số lượng giá trị hữu hạn, đã biết trước ở thời điểm biên dịch.

## 7. Một số Set khác và chính sách iterator

Ngoài các lớp phổ biến ở trên, một số tập hợp có chính sách duyệt riêng đáng chú ý:

| Loại tập hợp | Thứ tự iterator | Đặc điểm cần nhớ |
|---|---|---|
| `Set.of(...)`, `Set.copyOf(...)` | Không được bảo đảm | Tập hợp không sửa đổi; không dựa vào thứ tự hiển thị |
| `Collections.unmodifiableSet(source)` | Theo iterator của `source` | Là view không sửa đổi; thay đổi hợp lệ ở nguồn có thể được phản ánh |
| `ConcurrentSkipListSet` | Theo thứ tự sắp xếp | Iterator weakly consistent khi có cập nhật đồng thời |
| `CopyOnWriteArraySet` | Theo thứ tự thêm vào | Iterator snapshot, không phản ánh cập nhật sau khi iterator được tạo |
| `Collections.synchronizedSet(source)` | Theo thứ tự của `source` | Khi duyệt phải tự đồng bộ trên chính tập hợp được bọc |

`Set.of` và `Set.copyOf` được bổ sung từ Java 9. Chúng không cho phép thêm, xóa hoặc thay thế phần tử. Tài liệu API không cam kết thứ tự duyệt; thứ tự quan sát được có thể thay đổi giữa các lần chạy. Nếu thứ tự có ý nghĩa, hãy sao chép sang một loại tập hợp có hợp đồng thứ tự phù hợp.

`Collections.unmodifiableSet` chỉ tạo view ngăn sửa đổi qua view. Nó không tạo bản sao độc lập. Nếu `source` là `LinkedHashSet`, iterator của view vẫn theo thứ tự của `LinkedHashSet`; nếu nguồn thay đổi hợp lệ, view có thể phản ánh thay đổi đó.

`ConcurrentSkipListSet` duy trì thứ tự sắp xếp và cung cấp iterator weakly consistent. Iterator có thể tiếp tục duyệt trong khi luồng khác cập nhật tập hợp; nó không đại diện cho một ảnh chụp nguyên tử của toàn bộ trạng thái tại một thời điểm.

`CopyOnWriteArraySet` dựa trên cơ chế copy-on-write. Iterator duyệt một ảnh chụp tại thời điểm tạo iterator, theo thứ tự các phần tử được thêm vào. Các thay đổi về sau không xuất hiện trong lượt duyệt đang diễn ra. Cách này hữu ích khi đọc nhiều, ghi ít, nhưng thao tác ghi có chi phí sao chép mảng.

Với `Collections.synchronizedSet`, việc gọi một phương thức riêng lẻ được đồng bộ, nhưng quá trình lặp qua iterator cần được bảo vệ bằng khối `synchronized` trên tập hợp được bọc:

```java
Set<String> synchronizedTags =
    Collections.synchronizedSet(new HashSet<>());

synchronizedTags.add("java");
synchronizedTags.add("collections");

synchronized (synchronizedTags) {
    Iterator<String> cursor = synchronizedTags.iterator();
    while (cursor.hasNext()) {
        System.out.println(cursor.next());
    }
}
```

Khối đồng bộ cần bao trọn lượt duyệt. Nếu bỏ khóa giữa chừng, luồng khác có thể thay đổi tập hợp trong lúc iterator đang được sử dụng.

## 8. Thay đổi Set trong khi duyệt

Với các collection thông thường như `HashSet`, `LinkedHashSet` và `TreeSet`, iterator thường có cơ chế fail-fast. Nếu cấu trúc tập hợp bị thay đổi ngoài những thao tác được iterator cho phép trong khi duyệt, iterator có thể ném `ConcurrentModificationException`.

Không xóa trực tiếp bằng `set.remove(value)` trong vòng lặp đang dùng iterator. Hãy dùng `Iterator.remove()` nếu loại tập hợp hỗ trợ:

```java
Set<String> states = new LinkedHashSet<>(
    Arrays.asList("done", "pending", "done", "failed")
);

Iterator<String> cursor = states.iterator();
while (cursor.hasNext()) {
    String state = cursor.next();
    if (state.equals("done")) {
        cursor.remove();
    }
}

System.out.println(states); // [pending, failed]
```

`Iterator.remove()` là thao tác tùy chọn. Nếu iterator không hỗ trợ, nó ném `UnsupportedOperationException`. Không phải mọi `Set` đều cho phép sửa đổi; ví dụ `Set.of` là không sửa đổi và iterator của `CopyOnWriteArraySet` không cho xóa.

Fail-fast chỉ là cơ chế phát hiện lỗi theo hướng best-effort. Nó không phải cơ chế đảm bảo an toàn đa luồng. Khi cần cập nhật đồng thời, hãy chọn collection đồng thời phù hợp và hiểu chính sách iterator của nó; đừng dựa vào `ConcurrentModificationException` để đồng bộ các luồng.

## 9. Kiểm thử thứ tự duyệt đúng cách

Kiểm thử cần phản ánh đúng cam kết của loại tập hợp:

- Với `LinkedHashSet`, có thể kiểm tra danh sách duyệt đúng thứ tự thêm vào.
- Với `TreeSet`, có thể kiểm tra thứ tự sắp xếp theo comparator.
- Với `EnumSet`, có thể kiểm tra thứ tự khai báo enum.
- Với `HashSet`, không kiểm tra một chuỗi thứ tự cụ thể. Hãy kiểm tra thành viên, kích thước hoặc quan hệ tập hợp.
- Với `Set.of` và `Set.copyOf`, không viết kiểm thử phụ thuộc thứ tự iterator.
- Với iterator snapshot hoặc weakly consistent, kiểm thử theo chính sách cập nhật tương ứng, không giả định chúng có cùng hành vi.

Ví dụ kiểm tra một tập hợp có thứ tự:

```java
Set<String> expectedOrder = new LinkedHashSet<>(
    Arrays.asList("first", "second", "third")
);

List<String> actualOrder = new ArrayList<>();
Iterator<String> cursor = expectedOrder.iterator();
while (cursor.hasNext()) {
    actualOrder.add(cursor.next());
}

assertEquals(
    Arrays.asList("first", "second", "third"),
    actualOrder
);
```

Với một `HashSet`, kiểm thử nên xác nhận nội dung theo cách không phụ thuộc thứ tự:

```java
Set<String> actual = new HashSet<>(Arrays.asList("red", "green", "blue"));
Set<String> expected = new HashSet<>(Arrays.asList("blue", "red", "green"));

assertEquals(expected, actual);
```

Theo hợp đồng `Set.equals`, hai tập hợp bằng nhau khi có cùng phần tử, không phụ thuộc thứ tự lặp. Ngược lại, `List.equals` có xét thứ tự. Vì vậy, khi cần kiểm thử thứ tự, hãy chuyển kết quả duyệt thành `List` rồi so sánh với danh sách mong đợi.

## 10. Chọn Set dựa trên yêu cầu của bài toán

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Chỉ cần loại phần tử trùng, thứ tự không quan trọng | `HashSet` |
| Giữ thứ tự phần tử được thêm vào | `LinkedHashSet` |
| Duyệt theo thứ tự tự nhiên hoặc quy tắc riêng | `TreeSet` |
| Lưu nhóm giá trị thuộc một enum | `EnumSet` |
| Duyệt có sắp xếp khi nhiều luồng cập nhật | `ConcurrentSkipListSet` |
| Nhiều lượt đọc ổn định, ít cập nhật | `CopyOnWriteArraySet` |

Trước khi chọn, hãy xác định:

1. Thứ tự duyệt có ảnh hưởng đến kết quả nghiệp vụ hoặc giao diện không?
2. Nếu có, thứ tự cần là thứ tự thêm, thứ tự sắp xếp hay thứ tự khai báo enum?
3. Tập hợp có cần thay đổi trong lúc duyệt hoặc từ nhiều luồng không?
4. Iterator có cần cho phép xóa phần tử không?
5. Bài kiểm thử có đang dựa vào một thứ tự mà API không cam kết không?

`Set` đảm bảo tính duy nhất; loại triển khai xác định thứ tự và chính sách duyệt. Khi mã sử dụng gọi `iterator()`, nó nhận đúng thứ tự mà tập hợp công bố. Chọn đúng loại `Set` và viết kiểm thử theo hợp đồng đó giúp chương trình ổn định, dễ hiểu và ít phụ thuộc vào chi tiết triển khai ngoài ý muốn.
