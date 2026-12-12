# Thay đổi qua khung nhìn subList(), keySet() và entrySet()

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao `subList()`, `keySet()` và `entrySet()` là các khung nhìn (view) gắn với collection gốc.
- Phân biệt sửa đổi thông qua view hoặc iterator của view với sửa đổi trực tiếp collection gốc khi đang duyệt.
- Xóa phần tử an toàn qua iterator của `subList`, `keySet` và `entrySet`.
- Cập nhật giá trị của map qua `Map.Entry.setValue()` mà không thay đổi cấu trúc map.
- Hiểu giới hạn của `subList` khi danh sách nền bị sửa đổi từ nơi khác.
- Chọn snapshot, fail-fast hoặc collection đồng thời theo yêu cầu và kiểm thử các trường hợp biên.

## View là gì và vì sao cần chú ý?

Một số API của Java trả về một đối tượng đại diện cho một phần hoặc một góc nhìn của collection khác. Đối tượng đó thường được gọi là **view**. View cho phép client thao tác với dữ liệu thông qua một giao diện hẹp hơn mà không cần tạo một collection độc lập.

Ba ví dụ quan trọng:

- `List.subList(fromIndex, toIndex)` trả về một view của một đoạn trong danh sách.
- `Map.keySet()` trả về view tập hợp các khóa của map.
- `Map.entrySet()` trả về view tập hợp các cặp khóa-giá trị của map.

Các view này thường được **backed by** collection gốc: thay đổi được thực hiện qua view phản ánh vào collection gốc, và những thay đổi phù hợp ở collection gốc cũng có thể được nhìn thấy qua view. Vì vậy, view không phải bản sao độc lập.

Điều này quan trọng khi duyệt. Iterator của view đang theo dõi trạng thái của dữ liệu nền. Nếu client thay đổi collection gốc trực tiếp trong lúc iterator của view đang hoạt động, iterator có thể mất hiệu lực hoặc hành vi của view có thể không còn được xác định. Cách an toàn thường là thực hiện thao tác thay đổi qua chính iterator hoặc view đang được duyệt, hoặc tạo snapshot trước khi duyệt.

```mermaid
flowchart TD
    A[Collection gốc] --> B[View]
    B --> C[Iterator của view]
    C --> D[Đọc phần tử]
    C --> E[Thay đổi qua iterator]
    E --> A
    F[Thay đổi trực tiếp collection gốc] --> G{Iterator/view đang hoạt động?}
    G -->|Có| H[Có thể vô hiệu hóa iterator hoặc làm view mất hiệu lực]
    G -->|Không| A
```

## Phân biệt view với bản sao

| Cách lấy dữ liệu | Quan hệ với collection gốc | Hệ quả khi collection gốc thay đổi |
|---|---|---|
| `list.subList(a, b)` | View có backing list. | Thay đổi qua view phản ánh vào list; sửa đổi cấu trúc list bên ngoài view có thể làm semantics của view trở nên undefined. |
| `map.keySet()` | View các khóa được backing bởi map. | Thêm/xóa mapping trong map phản ánh vào view và ngược lại qua thao tác được hỗ trợ. |
| `map.entrySet()` | View các entry được backing bởi map. | Thay đổi mapping phản ánh vào view; thao tác xóa qua iterator của view xóa mapping tương ứng. |
| `new ArrayList<>(list.subList(a, b))` | Bản sao cấu trúc độc lập. | Thêm/xóa trong list gốc không thay đổi danh sách bản sao. |
| `new ArrayList<>(map.keySet())` | Bản sao các tham chiếu khóa tại thời điểm sao chép. | Thêm/xóa mapping sau đó không thay đổi danh sách khóa đã sao chép. |

Một bản sao thường chỉ độc lập về cấu trúc. Nếu phần tử là đối tượng mutable, bản sao và collection gốc vẫn có thể cùng tham chiếu đến các đối tượng đó. Sao chép danh sách các khóa cũng không làm bản thân các đối tượng khóa trở nên bất biến.

## Thay đổi qua subList()

### subList là view của một đoạn liên tục

Với `List<E>`, lời gọi:

```java
List<E> range = list.subList(fromIndex, toIndex);
```

tạo view của đoạn từ `fromIndex` (bao gồm) đến `toIndex` (không bao gồm). Các chỉ số phải thỏa mãn:

\[
0 \leq fromIndex \leq toIndex \leq list.size()
\]

Kích thước ban đầu của view bằng `toIndex - fromIndex`. Thêm, xóa hoặc thay thế phần tử qua view sẽ tác động lên danh sách gốc ở đoạn tương ứng.

```java
List<String> names = new ArrayList<>(Arrays.asList(
    "An", "Bình", "Chi", "Dung", "Giang"
));

List<String> middle = names.subList(1, 4);
middle.set(0, "Bình mới");
middle.remove(1);

System.out.println(names);
// [An, Bình mới, Dung, Giang]
```

`middle` không phải danh sách độc lập. `set` thay giá trị tại vị trí trong danh sách gốc; `remove` xóa phần tử tương ứng khỏi danh sách gốc và làm các phần tử sau dịch chỉ số.

### Xóa phần tử trong đoạn qua iterator của view

Nếu cần xóa có điều kiện, lấy iterator từ chính `subList` và gọi `Iterator.remove()` sau khi đã đọc phần tử:

```java
List<String> tasks = new ArrayList<>(Arrays.asList(
    "Draft", "Temporary note", "Review", "Temporary tag", "Publish"
));

List<String> editableRange = tasks.subList(1, 4);
Iterator<String> iterator = editableRange.iterator();

while (iterator.hasNext()) {
    String task = iterator.next();
    if (task.startsWith("Temporary")) {
        iterator.remove();
    }
}

System.out.println(tasks);
// [Draft, Review, Publish]
```

Iterator đang làm việc trên view, nhưng thao tác xóa được phản ánh vào danh sách gốc. Iterator cũng cập nhật trạng thái của chính nó sau khi xóa nên có thể tiếp tục mà không bỏ qua phần tử kế tiếp.

Với điều kiện lọc đơn giản, `removeIf` trên view thường ngắn gọn hơn:

```java
tasks.subList(1, tasks.size()).removeIf(task -> task.startsWith("Temporary"));
```

`removeIf` xóa các phần tử thỏa điều kiện khỏi view và do đó khỏi danh sách nền. Tránh sửa trực tiếp `tasks` bên trong predicate, vì điều đó tạo một đường sửa đổi khác trong lúc view đang thực hiện thao tác duyệt.

### Xóa toàn bộ một đoạn

Một cách ngắn gọn để xóa một đoạn liên tục là gọi `clear()` trên view:

```java
List<String> queue = new ArrayList<>(Arrays.asList(
    "A", "B", "C", "D", "E", "F"
));

queue.subList(2, 5).clear();

System.out.println(queue); // [A, B, F]
```

Thao tác này xóa các phần tử tại chỉ số 2, 3 và 4 của danh sách gốc. Đây là một cách diễn đạt rõ ý định hơn việc tự dịch phần tử trong vòng lặp.

### Không sửa cấu trúc danh sách gốc ngoài view khi view còn được dùng

Hợp đồng `List.subList` quy định semantics của view trở nên undefined nếu danh sách nền bị sửa đổi cấu trúc theo cách khác ngoài view được trả về. Một số implementation phổ biến như `ArrayList` thường phát hiện tình huống này và ném `ConcurrentModificationException`, nhưng không nên dựa vào ngoại lệ đó như một bảo đảm chung.

Ví dụ không nên dùng:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Bình", "Chi", "Dung"));
List<String> range = names.subList(1, 3);
Iterator<String> iterator = range.iterator();

names.add("Giang"); // Sửa cấu trúc backing list ngoài view.
iterator.next();     // Với ArrayList, thường phát hiện và ném ConcurrentModificationException.
```

Nếu cần thay đổi danh sách gốc độc lập với view, hãy kết thúc việc sử dụng view trước, tạo view mới sau khi sửa đổi, hoặc tạo bản sao nếu cần một dãy ổn định:

```java
List<String> snapshot = new ArrayList<>(names.subList(1, 3));
names.add("Giang");

for (String name : snapshot) {
    System.out.println(name);
}
```

Snapshot giữ các phần tử đã được sao chép tại thời điểm tạo. Nó không còn phản ánh các thao tác thêm/xóa tiếp theo trên `names`.

## Thay đổi qua keySet() của Map

### keySet là view được backing bởi Map

`Map<K, V>.keySet()` trả về một `Set<K>` chứa các khóa hiện có. Set này được backing bởi map:

- Thêm hoặc xóa mapping trong map sẽ làm view phản ánh tập khóa mới.
- Xóa khóa qua view sẽ xóa mapping tương ứng khỏi map.
- View không hỗ trợ thêm khóa độc lập, vì một khóa mới cần có giá trị đi kèm.

Ví dụ:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("Pen", 12);
stock.put("Book", 5);
stock.put("Ruler", 8);

Set<String> keys = stock.keySet();
keys.remove("Ruler");

System.out.println(stock.containsKey("Ruler")); // false
System.out.println(stock.size());                // 2
```

Thao tác `keys.remove("Ruler")` xóa mapping khỏi `stock`, không chỉ xóa tên khóa khỏi một danh sách độc lập.

### Xóa khóa an toàn khi đang duyệt

Khi đang duyệt `keySet`, hãy gọi `remove()` trên iterator của view:

```java
Iterator<String> keyIterator = stock.keySet().iterator();
while (keyIterator.hasNext()) {
    String key = keyIterator.next();
    if (key.startsWith("Old")) {
        keyIterator.remove();
    }
}
```

`keyIterator.remove()` xóa mapping tương ứng khỏi map và giữ iterator ở trạng thái hợp lệ theo hợp đồng của iterator. Với `HashMap`, iterator là fail-fast đối với các thay đổi cấu trúc bên ngoài iterator; fail-fast là best-effort.

Có thể dùng `removeIf` trực tiếp trên view nếu predicate chỉ đọc khóa và không sửa map bằng một đường khác:

```java
stock.keySet().removeIf(key -> key.startsWith("Old"));
```

Không làm như sau trong khi đang duyệt `keySet`:

```java
for (String key : stock.keySet()) {
    if (key.startsWith("Old")) {
        stock.remove(key); // Sửa map trực tiếp ngoài iterator.
    }
}
```

Đoạn mã trên có thể ném `ConcurrentModificationException` ở iterator fail-fast như `HashMap`. Dùng `keyIterator.remove()` hoặc `removeIf` để thao tác xóa đi qua view đang được duyệt.

## Thay đổi qua entrySet() của Map

### entrySet cho phép làm việc với cả khóa và giá trị

`entrySet()` trả về view tập hợp các `Map.Entry<K, V>`. Mỗi entry biểu diễn một mapping của map. Khi cần kiểm tra cả khóa lẫn giá trị, đây thường là view phù hợp hơn `keySet()`.

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 8);
scores.put("Bình", 5);
scores.put("Chi", 9);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

Thứ tự của vòng lặp phụ thuộc vào implementation của map. `HashMap` không bảo đảm thứ tự; `LinkedHashMap` giữ thứ tự chèn hoặc truy cập tùy cấu hình; `TreeMap` duyệt theo thứ tự khóa.

### Xóa mapping qua iterator của entrySet

Khi cần xóa theo cả khóa và giá trị, dùng iterator của `entrySet`:

```java
Iterator<Map.Entry<String, Integer>> entryIterator = scores.entrySet().iterator();
while (entryIterator.hasNext()) {
    Map.Entry<String, Integer> entry = entryIterator.next();
    if (entry.getValue() < 6) {
        entryIterator.remove();
    }
}
```

`entryIterator.remove()` xóa mapping vừa được trả về khỏi map. Sau thao tác này, iterator có thể tiếp tục duyệt theo hợp đồng của nó.

Có thể dùng `entrySet().removeIf` cho thao tác lọc:

```java
scores.entrySet().removeIf(entry -> entry.getValue() < 6);
```

View sẽ xóa những mapping có entry thỏa điều kiện. Tránh gọi `scores.remove(...)` hoặc thêm khóa mới vào `scores` bên trong predicate, vì thao tác đó sửa backing map qua một đường khác.

### Cập nhật giá trị bằng Map.Entry.setValue

Nếu chỉ muốn thay giá trị của mapping hiện tại mà không thêm hoặc xóa khóa, có thể dùng `Map.Entry.setValue()` nếu implementation hỗ trợ:

```java
for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    if (entry.getValue() < 10) {
        entry.setValue(entry.getValue() + 1);
    }
}
```

Thao tác này thay giá trị gắn với khóa của entry. Nó không thay đổi số lượng mapping và thông thường không phải thay đổi cấu trúc map. Với các implementation chuẩn như `HashMap`, cập nhật giá trị hiện tại bằng `entry.setValue()` không làm iterator fail-fast vì `modCount` cấu trúc không tăng.

Tuy nhiên, `Map.Entry.setValue()` là thao tác tùy chọn; implementation không hỗ trợ sửa đổi có thể ném `UnsupportedOperationException`. Tài liệu `Map.Entry` cũng cảnh báo rằng hành vi của entry không được xác định nếu map nền bị sửa đổi sau khi entry được trả về, ngoại trừ thông qua `setValue()` của entry đó. Vì vậy, khi đang duyệt, ưu tiên cập nhật entry hiện tại bằng `setValue()` thay vì gọi `map.put(key, value)` ở nơi khác.

### keySet, values và entrySet khác nhau thế nào?

Map còn cung cấp `values()`, một view collection chứa các giá trị. Ba view có đặc tính:

| View | Nội dung | Xóa qua view có tác động gì? | Có thể thêm qua view? |
|---|---|---|---|
| `keySet()` | Các khóa duy nhất. | Xóa mapping có khóa đó. | Không, vì thiếu giá trị đi kèm. |
| `values()` | Các giá trị; giá trị trùng có thể xuất hiện nhiều lần. | `remove(value)` xóa một mapping có giá trị khớp; iterator/removeIf có thể xóa từng mapping tương ứng. | Không, vì không có khóa để tạo mapping. |
| `entrySet()` | Các cặp khóa-giá trị. | Xóa mapping tương ứng với entry. | Không, các view chuẩn không hỗ trợ thêm mapping qua `add`. |

Các thao tác sửa đổi có thể ném `UnsupportedOperationException` nếu map hoặc view không hỗ trợ sửa đổi, ví dụ view của `Map.of(...)` hoặc `Collections.unmodifiableMap(...)`.

## Structural modification và non-structural modification

Để hiểu vì sao một số thay đổi làm iterator mất hiệu lực, cần phân biệt thay đổi cấu trúc với thay đổi giá trị.

| Collection | Thay đổi thường được xem là structural | Thay đổi thường không structural |
|---|---|---|
| `ArrayList` | Thêm, xóa phần tử; làm thay đổi kích thước. | `set(index, value)` thay giá trị tại vị trí hiện có. |
| `HashMap` | Thêm khóa mới hoặc xóa mapping. | Thay giá trị của khóa đã tồn tại. |
| `LinkedHashMap` | Thêm/xóa mapping; trong access-order map, truy cập có thể đổi thứ tự liên kết. | Thay giá trị hiện có. |

Đây là mô tả cho các implementation phổ biến; cần đọc hợp đồng cụ thể nếu dùng một implementation khác. Fail-fast iterator thường kiểm tra một bộ đếm thay đổi cấu trúc, không phải mọi thay đổi giá trị. Do đó, không phải mọi sửa đổi đều dẫn đến `ConcurrentModificationException`.

Đối với `Map.Entry`, hãy phân biệt cập nhật entry đang được duyệt qua `setValue()` với thay đổi map bằng một lời gọi bên ngoài. `setValue()` được thiết kế cho việc cập nhật giá trị của entry hiện tại. Việc sửa map ngoài iterator có thể làm entry hoặc iterator mất hiệu lực theo hợp đồng của implementation.

## Snapshot khi cần thay đổi collection gốc theo cách khác

Đôi khi thao tác nghiệp vụ yêu cầu duyệt một tập khóa hoặc một đoạn danh sách đã chụp, đồng thời sửa collection gốc độc lập. Khi đó, tạo snapshot trước:

```java
Map<String, Integer> counters = new HashMap<>();
counters.put("active", 3);
counters.put("obsolete-a", 0);
counters.put("obsolete-b", 0);

List<String> keysSnapshot = new ArrayList<>(counters.keySet());
for (String key : keysSnapshot) {
    if (key.startsWith("obsolete")) {
        counters.remove(key);
    }
}
```

Iterator của `keysSnapshot` duyệt danh sách độc lập, nên xóa mapping khỏi `counters` không làm thay đổi cấu trúc của danh sách snapshot. Cách này tiêu tốn bộ nhớ O(n) để lưu các khóa đã chụp.

Với đoạn list:

```java
List<String> rangeSnapshot = new ArrayList<>(names.subList(1, 4));
names.add("New item");
```

`rangeSnapshot` giữ dãy phần tử được sao chép tại thời điểm tạo. Hãy chọn snapshot khi cần tính ổn định; chọn view khi muốn thay đổi có chủ đích phản ánh vào collection gốc.

## Collection đồng bộ và collection đồng thời

### Synchronized map

Các wrapper như `Collections.synchronizedMap(map)` yêu cầu đồng bộ hóa trên map được bọc trong suốt quá trình duyệt view. Chỉ lấy iterator rồi duyệt mà không giữ khóa là chưa đủ.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> synchronizedMap =
        Collections.synchronizedMap(new HashMap<>());

synchronized (synchronizedMap) {
    for (Map.Entry<String, Integer> entry : synchronizedMap.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

Khối `synchronized` giữ khóa trên map bọc trong suốt vòng lặp. Nếu bỏ khóa giữa chừng, luồng khác có thể sửa map trong khi iterator đang hoạt động. Khi cần sửa đổi, thực hiện trong cùng vùng đồng bộ và tuân theo hợp đồng của view/iterator.

### ConcurrentHashMap

`ConcurrentHashMap` cung cấp iterator weakly consistent. Iterator của `keySet()` và `entrySet()` không ném `ConcurrentModificationException` chỉ vì map được cập nhật đồng thời; iterator có thể phản ánh một phần cập nhật xảy ra trong quá trình duyệt. Nó không đại diện cho snapshot nhất quán tại một thời điểm duy nhất.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Integer> counts = new ConcurrentHashMap<>();
counts.put("read", 10);
counts.put("write", 4);

for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
    counts.putIfAbsent("export", 1);
}
```

Ví dụ minh họa thao tác đồng thời an toàn ở mức API của `ConcurrentHashMap`; không được giả định vòng lặp luôn nhìn thấy khóa `export` vừa thêm. Nếu cần một snapshot để tính toán nhất quán, hãy tạo bản sao theo một quy trình đồng bộ phù hợp hoặc dùng cấu trúc có semantics snapshot.

## Các lỗi thường gặp

| Lỗi | Vì sao có vấn đề? | Cách xử lý |
|---|---|---|
| Xem `subList()` như bản sao | Thay đổi qua view làm đổi danh sách gốc. | Dùng `new ArrayList<>(subList)` nếu cần bản sao. |
| Sửa list gốc ngoài `subList` đang dùng | Semantics của view trở nên undefined; implementation có thể fail-fast. | Sửa qua view, kết thúc dùng view trước khi sửa gốc hoặc tạo snapshot. |
| Gọi `map.remove(key)` trong vòng lặp `keySet()` | Sửa backing map ngoài iterator. | Dùng `iterator.remove()` hoặc `keySet().removeIf()`. |
| Gọi `map.remove(key)` trong vòng lặp `entrySet()` | Có thể vô hiệu hóa iterator đang duyệt. | Dùng `entryIterator.remove()` hoặc `entrySet().removeIf()`. |
| Thêm khóa mới khi đang duyệt `entrySet()` | Là thay đổi cấu trúc map. | Thu thập dữ liệu cần thêm rồi thêm sau vòng lặp, hoặc dùng collection đồng thời nếu phù hợp. |
| Dùng `entry.setValue()` trên view không sửa đổi | Thao tác có thể không được hỗ trợ. | Kiểm tra loại map/view và xử lý `UnsupportedOperationException`. |
| Dùng fail-fast như cơ chế đồng bộ | Không bảo đảm phát hiện mọi thay đổi và không khóa luồng khác. | Dùng khóa hoặc collection được thiết kế cho truy cập đồng thời. |
| Giả định iterator ConcurrentHashMap là snapshot | Có thể bỏ lỡ hoặc nhìn thấy cập nhật trong lúc duyệt. | Chấp nhận weak consistency hoặc tạo snapshot rõ ràng. |

## Kiểm thử các view và iterator

Kiểm thử nên xác nhận hai chiều quan hệ giữa view và collection gốc, cùng với cách iterator xử lý thay đổi hợp lệ.

| Trường hợp | Kỳ vọng |
|---|---|
| `subList.set()` | Giá trị tương ứng trong list gốc thay đổi. |
| `subList` iterator xóa phần tử | Phần tử bị xóa khỏi list gốc và iterator tiếp tục đúng. |
| `subList.clear()` | Đoạn tương ứng bị xóa khỏi list gốc. |
| Sửa cấu trúc list gốc ngoài subList | Không dựa vào semantics của view sau thay đổi; implementation có thể ném `ConcurrentModificationException`. |
| `keySet().remove(key)` | Mapping tương ứng bị xóa khỏi map. |
| `keySet` iterator xóa | Mapping bị xóa và iterator tiếp tục. |
| `entrySet` iterator xóa | Entry tương ứng biến mất khỏi map. |
| `entry.setValue()` | Giá trị của mapping hiện tại thay đổi nếu implementation hỗ trợ. |
| View của map không sửa đổi | Thao tác thay đổi ném `UnsupportedOperationException`. |
| Snapshot được tạo trước khi sửa map | Snapshot không thay đổi cấu trúc khi map được cập nhật sau đó. |

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class CollectionViewMutationTest {
    @Test
    void subListMutationChangesBackingList() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C", "D"));
        List<String> view = values.subList(1, 3);

        view.set(0, "B2");
        view.clear();

        assertEquals(Arrays.asList("A", "D"), values);
    }

    @Test
    void removeThroughSubListIteratorIsSafe() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "temp-1", "B", "temp-2"));
        Iterator<String> iterator = values.subList(1, 4).iterator();

        while (iterator.hasNext()) {
            if (iterator.next().startsWith("temp")) {
                iterator.remove();
            }
        }

        assertEquals(Arrays.asList("A", "B"), values);
    }

    @Test
    void keySetIsBackedByMap() {
        Map<String, Integer> values = new HashMap<>();
        values.put("A", 1);
        values.put("B", 2);

        values.keySet().remove("A");

        assertFalse(values.containsKey("A"));
        assertEquals(1, values.size());
    }

    @Test
    void entryIteratorCanRemoveMapping() {
        Map<String, Integer> values = new HashMap<>();
        values.put("A", 1);
        values.put("B", 2);
        Iterator<Map.Entry<String, Integer>> iterator = values.entrySet().iterator();

        while (iterator.hasNext()) {
            if (iterator.next().getValue() == 1) {
                iterator.remove();
            }
        }

        assertFalse(values.containsKey("A"));
        assertEquals(1, values.size());
    }

    @Test
    void entrySetValueUpdatesCurrentMapping() {
        Map<String, Integer> values = new HashMap<>();
        values.put("A", 1);
        Iterator<Map.Entry<String, Integer>> iterator = values.entrySet().iterator();

        Map.Entry<String, Integer> entry = iterator.next();
        entry.setValue(10);

        assertEquals(Integer.valueOf(10), values.get("A"));
    }

    @Test
    void snapshotKeysAreIndependentFromMapStructure() {
        Map<String, Integer> values = new HashMap<>();
        values.put("A", 1);
        values.put("B", 2);
        List<String> keys = new ArrayList<>(values.keySet());

        values.remove("A");
        values.put("C", 3);

        assertEquals(2, keys.size());
        assertFalse(keys.contains("C"));
    }
}
```

Các kiểm thử trên xác nhận thao tác hợp lệ qua view và iterator. Không nên viết kiểm thử phụ thuộc vào việc fail-fast luôn ném ngoại lệ trong mọi tình huống; đó là cơ chế phát hiện best-effort. Với `subList`, đặc biệt không dùng view sau khi đã sửa cấu trúc danh sách nền từ một đường khác.

## Kết luận

`subList()`, `keySet()` và `entrySet()` là các view giúp thao tác trên một phần collection hoặc một khía cạnh của map mà vẫn phản ánh vào dữ liệu gốc. Khi đang duyệt, hãy thay đổi qua iterator hoặc view đang được sử dụng: `Iterator.remove()` cho xóa, `Map.Entry.setValue()` cho cập nhật giá trị hiện tại nếu được hỗ trợ, và `removeIf()` cho lọc. Với `subList`, tránh sửa cấu trúc danh sách nền ngoài view vì semantics của view có thể trở nên undefined. Nếu cần duyệt ổn định trong khi sửa collection gốc độc lập, hãy tạo snapshot; nếu cần cập nhật đồng thời, chọn cơ chế đồng bộ hoặc collection có chính sách đồng thời rõ ràng.
