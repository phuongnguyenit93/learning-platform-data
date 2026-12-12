# Giới hạn của `Map.Entry.setValue()` và thay đổi phần tử ánh xạ

Trong chương **Thay đổi collection trong khi đang duyệt** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta thường duyệt `Map` thông qua `entrySet()` để đọc cả khóa và giá trị. Khi cần cập nhật giá trị đang duyệt, `Map.Entry.setValue()` có thể là thao tác phù hợp, nhưng đây là thao tác tùy chọn và không phải entry nào cũng hỗ trợ. Ngoài ra, thay giá trị của một ánh xạ khác với thêm hoặc xóa ánh xạ; hiểu sự khác nhau này giúp tránh làm hỏng lượt duyệt hoặc dựa vào hành vi không được bảo đảm.

## 1. `Map.Entry` đại diện cho một ánh xạ

Một `Map<K, V>` lưu các ánh xạ từ khóa `K` sang giá trị `V`. Khi duyệt `map.entrySet()`, mỗi phần tử có kiểu `Map.Entry<K, V>` và cung cấp các thao tác chính:

- `getKey()` trả về khóa của ánh xạ.
- `getValue()` trả về giá trị hiện tại của ánh xạ.
- `setValue(value)` yêu cầu thay giá trị của ánh xạ tương ứng; thao tác này là tùy chọn.

Ví dụ:

```java
Map<String, Integer> inventory = new HashMap<>();
inventory.put("Pen", 12);
inventory.put("Book", 5);

for (Map.Entry<String, Integer> entry : inventory.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

`entrySet()` cho phép xử lý khóa và giá trị trong cùng một lượt duyệt. Nếu chỉ cần giá trị, có thể duyệt `values()`; nếu chỉ cần khóa, có thể duyệt `keySet()`.

## 2. `setValue()` thay giá trị của ánh xạ, không thay khóa

Phương thức `setValue(newValue)` thay giá trị gắn với khóa của entry hiện tại. Nó không thay đổi khóa, không thêm khóa mới và không xóa ánh xạ.

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 7);
scores.put("Bình", 8);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    if (entry.getKey().equals("An")) {
        Integer oldValue = entry.setValue(9);
        System.out.println(oldValue); // 7
    }
}

System.out.println(scores.get("An")); // 9
```

Với entry hỗ trợ cập nhật, `setValue()` trả về giá trị cũ trước khi thay thế. Số lượng ánh xạ trong map không đổi: khóa `An` vẫn tồn tại, chỉ có giá trị được thay từ `7` thành `9`.

Không thể đổi khóa thông qua `Map.Entry`. Nếu cần đổi khóa, về mặt dữ liệu đó là xóa ánh xạ cũ rồi thêm ánh xạ mới. Nên thực hiện thao tác này theo một quy trình riêng, tránh tự ý thêm hoặc xóa mapping trực tiếp khi đang duyệt `entrySet()`.

## 3. `setValue()` là thao tác tùy chọn

Giao diện `Map.Entry` khai báo `setValue()`, nhưng không bắt buộc mọi implementation phải hỗ trợ. Nếu entry không hỗ trợ thay đổi giá trị, lời gọi `setValue()` ném `UnsupportedOperationException`.

Ví dụ với `HashMap`, entry lấy từ `entrySet()` hỗ trợ cập nhật giá trị:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("Pen", 12);

Map.Entry<String, Integer> entry = stock.entrySet().iterator().next();
entry.setValue(15);

System.out.println(stock.get("Pen")); // 15
```

Ngược lại, `Map.of()` tạo map không sửa đổi được. Entry của map này không cho thay giá trị:

```java
Map<String, Integer> fixed = Map.of("Pen", 12);
Map.Entry<String, Integer> entry = fixed.entrySet().iterator().next();

entry.setValue(15); // UnsupportedOperationException
```

Các entry lấy từ `Collections.unmodifiableMap(map)` cũng không cho sửa qua `setValue()`, dù map nền ban đầu có thể là `HashMap` có thể thay đổi. Wrapper ngăn thao tác cập nhật thông qua view.

Không nên suy luận khả năng sửa chỉ từ kiểu biến `Map.Entry<K, V>`. Kiểu giao diện không nói entry cụ thể có hỗ trợ `setValue()` hay không; cần xem hợp đồng của map và cách entry được tạo.

## 4. Phân biệt entry gắn với map và entry độc lập

Không phải mọi đối tượng `Map.Entry` đều đại diện cho một mapping đang nằm trong map. Java có các cách tạo entry độc lập:

```java
Map.Entry<String, Integer> mutablePair =
    new AbstractMap.SimpleEntry<>("Pen", 12);

mutablePair.setValue(15);
System.out.println(mutablePair.getValue()); // 15
```

`AbstractMap.SimpleEntry` cho phép thay giá trị của chính đối tượng entry, nhưng entry này không tự cập nhật một `Map` nào. Nó là một cặp khóa-giá trị độc lập.

Trong khi đó:

```java
Map.Entry<String, Integer> immutablePair = Map.entry("Pen", 12);
immutablePair.setValue(15); // UnsupportedOperationException
```

`Map.entry(key, value)` tạo entry bất biến, không phải một view có thể cập nhật map nền. Cần phân biệt ba trường hợp:

| Nguồn tạo entry | `setValue()` | Có cập nhật một map nền không? |
|---|---|---|
| Entry từ `HashMap.entrySet()` | Được hỗ trợ | Có, cập nhật giá trị của mapping tương ứng. |
| Entry từ map không sửa đổi được hoặc unmodifiable view | Không được hỗ trợ | Không. |
| `new AbstractMap.SimpleEntry<>(key, value)` | Được hỗ trợ | Không, chỉ thay giá trị trong entry độc lập. |
| `Map.entry(key, value)` | Không được hỗ trợ | Không, entry bất biến độc lập. |

## 5. Thay giá trị khi đang duyệt `entrySet()`

Nếu map và entry hỗ trợ cập nhật, có thể gọi `entry.setValue()` ngay trong vòng duyệt để thay giá trị của mapping hiện tại:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("Pen", 4);
stock.put("Book", 2);
stock.put("Bag", 7);

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    if (entry.getValue() < 5) {
        entry.setValue(entry.getValue() + 10);
    }
}
```

Với `HashMap`, thay giá trị của mapping hiện có qua `Map.Entry.setValue()` không làm thay đổi cấu trúc map: số lượng khóa không đổi và không có bucket hay mapping mới được thêm hoặc loại bỏ. Vì thế, thao tác này không phải structural modification như thêm hoặc xóa mapping. Đây là cách phù hợp để cập nhật giá trị của entry hiện tại trong lúc duyệt, nếu implementation hỗ trợ nó.

Tuy nhiên, không nên khái quát rằng mọi map đều có cùng hành vi nội bộ hoặc mọi entry đều hỗ trợ `setValue()`. Hãy dựa vào hợp đồng của map cụ thể. Khi cần tính di động giữa nhiều implementation, kiểm tra khả năng sửa và tài liệu của map là cần thiết.

## 6. Không dùng `map.put()` tùy tiện để thay giá trị trong lúc duyệt

Với `HashMap`, gọi `put(existingKey, newValue)` để thay giá trị của khóa đã có thường không làm thay đổi cấu trúc map. Tuy vậy, hợp đồng `Map.Entry` nêu rằng hành vi của một entry không được xác định nếu map nền đã bị sửa đổi sau khi iterator trả về entry đó, ngoại trừ việc sửa thông qua chính `setValue()` của entry. Do đó, khi đang xử lý một entry lấy từ iterator, nên dùng `entry.setValue(newValue)` thay vì gọi `map.put()` cho cùng mapping.

Ví dụ nên dùng:

```java
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    if (entry.getKey().equals("Pen")) {
        entry.setValue(20);
    }
}
```

Tránh dựa vào cách viết sau trong khi đang giữ entry hiện tại:

```java
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    if (entry.getKey().equals("Pen")) {
        stock.put("Pen", 20); // Không nên dùng để cập nhật entry đang duyệt
    }
}
```

Ngay cả khi một implementation cụ thể cho phép thay giá trị của khóa đã có mà không làm iterator fail-fast, việc sửa map qua một đường khác vẫn có thể khiến trạng thái của đối tượng `Map.Entry` hiện tại không còn được bảo đảm theo hợp đồng chung.

## 7. Thay giá trị khác với thêm hoặc xóa mapping

Khi duyệt collection, cần phân biệt thay đổi giá trị của mapping với thay đổi cấu trúc của map:

| Thao tác | Điều thay đổi | Có thay đổi cấu trúc? | Cách xử lý khi đang duyệt |
|---|---|---|---|
| `entry.setValue(newValue)` | Giá trị của mapping hiện tại | Không thêm/xóa mapping | Dùng nếu entry hỗ trợ. |
| `map.put(existingKey, newValue)` | Giá trị của mapping đã tồn tại | Thông thường không với `HashMap`, nhưng entry đang giữ có thể mất bảo đảm theo hợp đồng `Map.Entry` | Ưu tiên `entry.setValue()`. |
| `map.put(newKey, value)` | Thêm mapping mới | Có | Tránh sửa trực tiếp trong lượt duyệt; dùng lượt riêng hoặc thiết kế khác. |
| `map.remove(key)` | Xóa mapping | Có | Nếu cần xóa mapping hiện tại, dùng `Iterator.remove()` khi được hỗ trợ. |
| `iterator.remove()` trên `entrySet()` | Xóa mapping vừa được iterator trả về | Có | Hợp lệ nếu iterator hỗ trợ và tuân thủ trạng thái gọi. |

Các iterator của `HashMap` là fail-fast theo hướng best-effort. Nếu map bị sửa đổi cấu trúc ngoài iterator trong khi duyệt, iterator có thể ném `ConcurrentModificationException`. Không dựa vào ngoại lệ này như cơ chế đồng bộ hoặc như một bảo đảm phát hiện mọi thay đổi.

Ví dụ xóa mapping qua iterator:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("Pen", 4);
stock.put("Book", 2);
stock.put("Bag", 7);

Iterator<Map.Entry<String, Integer>> iterator = stock.entrySet().iterator();
while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    if (entry.getValue() < 5) {
        iterator.remove();
    }
}
```

`Iterator.remove()` xóa mapping vừa được `next()` trả về. Nó có quy tắc trạng thái riêng: không gọi trước `next()` thành công và không gọi lặp lại cho cùng một entry. Nếu iterator không hỗ trợ xóa, thao tác ném `UnsupportedOperationException`.

## 8. Thay đổi đối tượng được ánh xạ khác với thay mapping

Một map có thể ánh xạ khóa tới một đối tượng có thể thay đổi, ví dụ `List`, `Set` hoặc một lớp nghiệp vụ. Cần phân biệt:

1. **Thay mapping value:** dùng `entry.setValue(newValue)` để thay đối tượng được gắn với khóa.
2. **Thay đổi trạng thái bên trong value:** gọi phương thức trên đối tượng hiện tại, không thay tham chiếu giá trị trong map.

Ví dụ:

```java
Map<String, List<String>> teams = new HashMap<>();
teams.put("Backend", new ArrayList<>(List.of("An", "Bình")));

for (Map.Entry<String, List<String>> entry : teams.entrySet()) {
    // Thay đổi nội dung List đang được ánh xạ.
    entry.getValue().add("Chi");

    // Thay toàn bộ đối tượng List được ánh xạ cho khóa Backend.
    entry.setValue(new ArrayList<>(List.of("Dũng", "Hà")));
}
```

Lệnh `entry.getValue().add("Chi")` thay đổi đối tượng `List` đang nằm trong map; nó không thay mapping từ khóa `Backend` tới đối tượng đó. Lệnh `entry.setValue(...)` thay đối tượng `List` được gắn với khóa. Cả hai thao tác có thể không được hỗ trợ nếu value bất biến hoặc entry không cho cập nhật.

Việc thay đổi trạng thái nội bộ của value có thể có ảnh hưởng đến các thành phần khác đang giữ cùng tham chiếu. Nếu cần dữ liệu nhất quán, hãy xem xét tính bất biến và cách chia sẻ đối tượng, không chỉ riêng hợp đồng của iterator.

## 9. Không giữ `Map.Entry` để sử dụng sau khi map thay đổi

Entry nhận được từ iterator thường gắn với map nền. Hợp đồng `Map.Entry` cảnh báo rằng hành vi của entry không được xác định nếu map nền bị sửa đổi sau khi entry được trả về, ngoại trừ thay đổi qua `setValue()` của chính entry đó.

Vì vậy:

- Dùng entry ngay trong lượt duyệt hiện tại.
- Nếu cần lưu khóa và giá trị để xử lý sau, hãy sao chép chúng thành các biến hoặc tạo entry độc lập.
- Không giữ entry từ iterator rồi tiếp tục sử dụng sau khi xóa hoặc thay đổi cấu trúc map.
- Không giả định entry từ mọi map đều là một snapshot bất biến.

Ví dụ sao chép dữ liệu cần giữ lại:

```java
List<Map.Entry<String, Integer>> saved = new ArrayList<>();

for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    saved.add(new AbstractMap.SimpleImmutableEntry<>(
        entry.getKey(), entry.getValue()
    ));
}
```

`SimpleImmutableEntry` lưu cặp khóa-giá trị độc lập và không cho thay giá trị. Nó phù hợp khi cần lưu một snapshot nông của cặp tại thời điểm sao chép. Nếu giá trị là đối tượng mutable, bản sao entry vẫn giữ cùng tham chiếu đến đối tượng đó.

## 10. Kiểm thử hành vi của `Map.Entry.setValue()`

Các kiểm thử JUnit 5 sau xác nhận cập nhật giá trị trên `HashMap`, hành vi không hỗ trợ của map bất biến và khác biệt giữa entry gắn với map với entry độc lập:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.AbstractMap;
import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class MapEntrySetValueTest {
    @Test
    void setValueUpdatesTheMappingInHashMap() {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("An", 7);

        Map.Entry<String, Integer> entry = scores.entrySet().iterator().next();
        Integer oldValue = entry.setValue(9);

        assertEquals(Integer.valueOf(7), oldValue);
        assertEquals(Integer.valueOf(9), scores.get("An"));
        assertEquals(1, scores.size());
    }

    @Test
    void setValueIsUnsupportedForMapOfEntry() {
        Map<String, Integer> scores = Map.of("An", 7);
        Map.Entry<String, Integer> entry = scores.entrySet().iterator().next();

        assertThrows(UnsupportedOperationException.class,
            () -> entry.setValue(9));
    }

    @Test
    void unmodifiableMapEntryCannotChangeBackingMap() {
        Map<String, Integer> backing = new HashMap<>();
        backing.put("An", 7);
        Map<String, Integer> view = java.util.Collections.unmodifiableMap(backing);
        Map.Entry<String, Integer> entry = view.entrySet().iterator().next();

        assertThrows(UnsupportedOperationException.class,
            () -> entry.setValue(9));
        assertEquals(Integer.valueOf(7), backing.get("An"));
    }

    @Test
    void simpleEntryChangesItsOwnValueButNotAMap() {
        Map.Entry<String, Integer> entry =
            new AbstractMap.SimpleEntry<>("An", 7);

        entry.setValue(9);

        assertEquals(Integer.valueOf(9), entry.getValue());
    }
}
```

Có thể bổ sung một kiểm thử duyệt nhiều mapping và thay giá trị bằng `entry.setValue()` để xác nhận số lượng mapping không đổi. Khi kiểm thử thao tác sửa trong lúc duyệt, cần phân biệt cập nhật giá trị với thêm hoặc xóa khóa, bởi hai loại thao tác có hợp đồng và ảnh hưởng đến iterator khác nhau.

## 11. Checklist khi cập nhật map trong lúc duyệt

- Xác định entry có đến từ `entrySet()` của map đang duyệt hay là một entry độc lập.
- Kiểm tra map/entry có hỗ trợ `setValue()` không.
- Dùng `entry.setValue()` để thay giá trị của chính mapping hiện tại nếu thao tác được hỗ trợ.
- Không dùng `setValue()` để thay khóa; API này chỉ thay giá trị.
- Không thêm hoặc xóa mapping trực tiếp qua map trong vòng duyệt; nếu cần xóa entry hiện tại, dùng `Iterator.remove()` khi được hỗ trợ.
- Không giữ entry từ iterator để sử dụng sau khi map nền đã thay đổi.
- Phân biệt thay mapping với thay đổi trạng thái bên trong đối tượng value.
- Không xem fail-fast là cơ chế đồng bộ hoặc bảo đảm phát hiện mọi sửa đổi.

## Ghi nhớ

`Map.Entry.setValue()` chỉ thay giá trị của ánh xạ hiện tại, không đổi khóa và không làm tăng hoặc giảm số lượng mapping. Đây là thao tác tùy chọn: entry từ `HashMap` hỗ trợ, còn entry từ `Map.of()` hoặc unmodifiable map không hỗ trợ và ném `UnsupportedOperationException`. Khi đang duyệt `entrySet()`, hãy ưu tiên `entry.setValue()` để cập nhật giá trị hiện tại; dùng `Iterator.remove()` để xóa entry hiện tại nếu được hỗ trợ, và tránh thay đổi cấu trúc map qua một tham chiếu khác. Entry không nên được giữ lại sau khi map nền thay đổi.
