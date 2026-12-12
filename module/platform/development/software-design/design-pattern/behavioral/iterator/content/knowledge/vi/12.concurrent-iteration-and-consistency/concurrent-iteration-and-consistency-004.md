# Chọn đối tượng khóa đúng khi duyệt khung nhìn của collection được đồng bộ

Các wrapper đồng bộ trong `Collections` bảo vệ những thao tác riêng lẻ trên collection bằng một khóa chung. Tuy nhiên, iterator, spliterator và stream không tự giữ khóa đó trong suốt quá trình duyệt. Vì vậy, mã ứng dụng phải đồng bộ hóa toàn bộ lượt duyệt trên **đúng đối tượng khóa mà wrapper sử dụng**.

Với `Collections.synchronizedList(...)`, đối tượng khóa là chính list wrapper được trả về. Với `Collections.synchronizedMap(...)`, khi duyệt các khung nhìn `keySet()`, `values()` hoặc `entrySet()`, phải khóa trên map wrapper, không phải trên khung nhìn. Khóa nhầm đối tượng tạo ra một vùng đồng bộ khác và không bảo vệ cấu trúc map đang được chia sẻ.

Sau bài học này, bạn có thể:

- Giải thích vì sao các thao tác riêng lẻ được đồng bộ vẫn chưa bảo vệ một lượt duyệt.
- Chọn đúng monitor cho `synchronizedList`, `synchronizedSet` và các khung nhìn của `synchronizedMap`.
- Nhận diện lỗi khóa trên `keySet()`, `entrySet()` hoặc collection nền thay vì wrapper.
- Giữ khóa trong toàn bộ lượt duyệt và bảo đảm các luồng ghi tuân theo cùng chính sách.
- Tạo snapshot dưới khóa khi cần xử lý dữ liệu lâu bên ngoài vùng đồng bộ.
- Kiểm thử việc duyệt list và các khung nhìn map theo đúng hợp đồng.

## 1. Wrapper đồng bộ bảo vệ thao tác, không tự khóa cả vòng lặp

`Collections.synchronizedList`, `synchronizedSet`, `synchronizedCollection` và `synchronizedMap` tạo các wrapper có đồng bộ hóa. Những lời gọi phương thức như `get()`, `put()`, `add()` hoặc `remove()` được wrapper bảo vệ bằng monitor nội bộ dùng chung.

Một vòng lặp iterator gồm nhiều thao tác riêng biệt: lấy iterator, kiểm tra `hasNext()`, gọi `next()` và xử lý phần tử. Nếu mỗi lời gọi chỉ khóa trong thời gian thực thi phương thức rồi nhả khóa, một luồng khác vẫn có thể thay đổi cấu trúc collection giữa hai bước. Lượt duyệt khi đó không được bảo vệ như một thao tác tổng thể.

Ví dụ, đoạn mã sau không an toàn chỉ vì `list` là một synchronized wrapper:

```java
List<String> list = Collections.synchronizedList(
    new ArrayList<>(Arrays.asList("An", "Binh", "Chi"))
);

for (String name : list) {
    System.out.println(name);
}
```

Vòng `for-each` sử dụng iterator. Wrapper không tự giữ monitor xuyên suốt vòng lặp. Nếu luồng khác thêm hoặc xóa phần tử trong lúc duyệt, iterator có thể phát hiện thay đổi và ném `ConcurrentModificationException`, hoặc ứng dụng có thể quan sát hành vi không đáp ứng yêu cầu nhất quán.

Hợp đồng của các synchronized collection yêu cầu mã gọi tự đồng bộ hóa trên collection wrapper trong khi duyệt bằng iterator, spliterator hoặc stream. Khóa phải được giữ từ trước khi bắt đầu duyệt cho đến khi hoàn tất lượt duyệt.

## 2. Khóa chính wrapper khi duyệt synchronized list hoặc set

Với một synchronized list, hãy dùng chính đối tượng list được trả về bởi `Collections.synchronizedList(...)` làm monitor:

```java
List<String> list = Collections.synchronizedList(
    new ArrayList<>(Arrays.asList("An", "Binh", "Chi"))
);

synchronized (list) {
    Iterator<String> iterator = list.iterator();
    while (iterator.hasNext()) {
        String name = iterator.next();
        System.out.println(name);
    }
}
```

Khóa được giữ trong toàn bộ vòng lặp. Một luồng khác gọi `list.add(...)` hoặc `list.remove(...)` thông qua cùng wrapper phải lấy cùng monitor, nên sẽ chờ đến khi lượt duyệt nhả khóa.

Quy tắc tương tự áp dụng cho `Collections.synchronizedSet(...)` và `Collections.synchronizedCollection(...)`: khóa trên chính wrapper collection được trả về.

```java
Set<String> names = Collections.synchronizedSet(new HashSet<>());
names.add("An");
names.add("Binh");

synchronized (names) {
    for (String name : names) {
        System.out.println(name);
    }
}
```

Đừng tạo wrapper rồi tiếp tục khóa trên collection nền ban đầu. Ví dụ:

```java
List<String> backing = new ArrayList<>();
List<String> synchronizedList = Collections.synchronizedList(backing);

// Sai: monitor của backing không phải monitor nội bộ của wrapper.
synchronized (backing) {
    for (String value : synchronizedList) {
        System.out.println(value);
    }
}
```

Trong trường hợp thông thường, wrapper dùng chính nó làm mutex. Khóa `backing` không khiến các phương thức đồng bộ của `synchronizedList` phải chờ khóa đó. Sau khi bọc collection, hãy chia sẻ và sử dụng wrapper làm điểm truy cập chung; tránh tiếp tục sửa collection thông qua tham chiếu nền.

## 3. Khi duyệt khung nhìn của synchronized map, khóa map wrapper

`Map` cung cấp ba khung nhìn collection chính:

- `keySet()` trả về khung nhìn các khóa.
- `values()` trả về khung nhìn các giá trị.
- `entrySet()` trả về khung nhìn các cặp khóa-giá trị.

Các khung nhìn này gắn với map nền; chúng không phải bản sao độc lập. Khi map thay đổi, nội dung các khung nhìn cũng thay đổi. Với map được tạo bằng `Collections.synchronizedMap(...)`, phải đồng bộ hóa trên **map wrapper** khi duyệt bất kỳ khung nhìn nào trong ba khung nhìn đó.

```java
Map<String, Integer> scores = Collections.synchronizedMap(
    new HashMap<>()
);
scores.put("An", 8);
scores.put("Binh", 9);

// Duyệt keySet: khóa map wrapper.
synchronized (scores) {
    for (String key : scores.keySet()) {
        System.out.println(key);
    }
}

// Duyệt values: vẫn khóa cùng map wrapper.
synchronized (scores) {
    for (Integer value : scores.values()) {
        System.out.println(value);
    }
}

// Duyệt entrySet: vẫn khóa cùng map wrapper.
synchronized (scores) {
    for (Map.Entry<String, Integer> entry : scores.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

Ba khung nhìn có thể là ba đối tượng khác nhau, nhưng chúng cùng đại diện cho dữ liệu của một map và cùng dựa trên mutex của synchronized map wrapper. Do đó, tất cả lượt duyệt cần phối hợp bằng cùng một monitor: `scores`.

| Đối tượng đang duyệt | Đối tượng phải khóa |
| --- | --- |
| `synchronizedList` trực tiếp | List wrapper |
| `synchronizedSet` trực tiếp | Set wrapper |
| `synchronizedCollection` trực tiếp | Collection wrapper |
| `synchronizedMap.keySet()` | Map wrapper |
| `synchronizedMap.values()` | Map wrapper |
| `synchronizedMap.entrySet()` | Map wrapper |

## 4. Vì sao khóa trên `keySet()` hoặc `entrySet()` là sai?

Một lỗi phổ biến là khóa trên khung nhìn đang được duyệt:

```java
Map<String, Integer> scores = Collections.synchronizedMap(new HashMap<>());
Set<String> keys = scores.keySet();

// Sai: keys không phải mutex của synchronized map.
synchronized (keys) {
    for (String key : keys) {
        System.out.println(key);
    }
}
```

Khối `synchronized (keys)` chỉ khóa monitor của đối tượng khung nhìn `keys`. Các thao tác `scores.put(...)` hoặc `scores.remove(...)` đồng bộ trên mutex của map wrapper, không phải monitor của `keys`. Vì hai luồng không tranh cùng một khóa, writer vẫn có thể thay đổi map trong khi reader đang duyệt.

Tương tự, đoạn mã dưới đây cũng sai:

```java
Set<Map.Entry<String, Integer>> entries = scores.entrySet();

// Sai: khóa entrySet thay vì map wrapper.
synchronized (entries) {
    for (Map.Entry<String, Integer> entry : entries) {
        System.out.println(entry);
    }
}
```

Cách đúng là:

```java
synchronized (scores) {
    for (Map.Entry<String, Integer> entry : scores.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

Hãy ghi nhớ: **đối tượng được duyệt và đối tượng cần khóa có thể khác nhau**. Với view của synchronized map, view là nguồn phần tử, còn map wrapper là monitor.

## 5. Khóa phải bao trùm toàn bộ lượt duyệt

Khóa chỉ lúc tạo iterator là chưa đủ:

```java
Iterator<String> iterator;
synchronized (list) {
    iterator = list.iterator();
}

// Sai: khóa đã được nhả trước khi phần tử được duyệt.
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Khóa riêng từng lời gọi `hasNext()` hoặc `next()` cũng không bảo vệ cả lượt duyệt. Luồng ghi có thể chen vào giữa hai lần khóa và thay đổi collection. Cần giữ cùng monitor qua toàn bộ đoạn tạo và sử dụng iterator:

```java
synchronized (list) {
    Iterator<String> iterator = list.iterator();
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

Đối với map view, dùng map wrapper cho toàn bộ khối:

```java
synchronized (scores) {
    Iterator<Map.Entry<String, Integer>> iterator =
        scores.entrySet().iterator();

    while (iterator.hasNext()) {
        Map.Entry<String, Integer> entry = iterator.next();
        process(entry.getKey(), entry.getValue());
    }
}
```

Các luồng ghi cũng phải thay đổi map thông qua cùng synchronized wrapper hoặc tuân thủ cùng monitor. Nếu một luồng giữ tham chiếu đến map nền và sửa trực tiếp mà không khóa wrapper, quy tắc đồng bộ đã bị phá vỡ.

## 6. Đồng bộ hóa stream và spliterator

Hợp đồng của synchronized collection cũng yêu cầu đồng bộ hóa khi duyệt bằng `Spliterator` hoặc `Stream`, không chỉ với iterator và `for-each`. Với stream tuần tự, giữ monitor của wrapper trong khi terminal operation chạy:

```java
synchronized (scores) {
    scores.entrySet().stream()
        .forEach(entry -> System.out.println(
            entry.getKey() + " = " + entry.getValue()
        ));
}
```

`parallelStream()` cần được cân nhắc riêng. Khối `synchronized` vẫn giữ monitor trên thread gọi trong khi terminal operation chờ các tác vụ hoàn tất, nên writer tuân thủ cùng monitor không thể sửa collection trong khoảng thời gian đó. Tuy nhiên, các worker không tự sở hữu monitor; nếu callback của pipeline gọi phương thức trên chính synchronized wrapper, worker có thể chờ monitor mà thread gọi đang giữ trong lúc chờ worker hoàn tất. Để tránh kiểu phụ thuộc này và rút ngắn thời gian giữ khóa, cách rõ ràng hơn là tạo snapshot dưới khóa rồi xử lý snapshot song song bên ngoài.

## 7. Giảm thời gian giữ khóa bằng snapshot

Giữ khóa trong toàn bộ lượt duyệt đảm bảo các luồng tuân thủ cùng khóa không sửa collection trong lúc đọc. Tuy nhiên, nếu xử lý mỗi phần tử mất nhiều thời gian, việc giữ khóa lâu có thể làm writer phải chờ lâu.

Một lựa chọn là sao chép dữ liệu trong khi giữ khóa, sau đó xử lý bản sao bên ngoài:

```java
List<String> snapshot;
synchronized (list) {
    snapshot = new ArrayList<>(list);
}

// Xử lý ngoài khóa; writer có thể tiếp tục làm việc với list gốc.
for (String value : snapshot) {
    process(value);
}
```

Với map, nếu cần snapshot các cặp khóa-giá trị, hãy sao chép cả khóa lẫn giá trị trong khi đang giữ khóa map wrapper:

```java
List<Map.Entry<String, Integer>> snapshot = new ArrayList<>();
synchronized (scores) {
    for (Map.Entry<String, Integer> entry : scores.entrySet()) {
        snapshot.add(new AbstractMap.SimpleImmutableEntry<>(
            entry.getKey(), entry.getValue()
        ));
    }
}

// Snapshot không còn phụ thuộc vào entry view của map gốc.
for (Map.Entry<String, Integer> entry : snapshot) {
    process(entry.getKey(), entry.getValue());
}
```

Đây là snapshot nông: danh sách hoặc các entry mới được tạo, nhưng nếu khóa hoặc giá trị là đối tượng mutable thì bản sao vẫn giữ tham chiếu đến các đối tượng đó. Nếu cần ảnh chụp sâu, ứng dụng phải xác định cách sao chép các đối tượng phần tử.

Snapshot đại diện cho dữ liệu tại thời điểm sao chép hoàn tất dưới khóa. Các thay đổi sau đó trên collection gốc không làm thay đổi cấu trúc snapshot. Đổi lại, snapshot có chi phí bộ nhớ O(n) và không tự phản ánh dữ liệu mới.

## 8. Chọn chính sách nhất quán phù hợp

Synchronized wrapper là một lựa chọn để tuần tự hóa truy cập thông qua một monitor chung. Nó không phải lựa chọn duy nhất cho mọi workload.

| Giải pháp | Cách duyệt | Phù hợp khi |
| --- | --- | --- |
| `Collections.synchronizedList/Map` | Khóa wrapper trong toàn bộ lượt duyệt | Cần một khóa chung và muốn bảo vệ các thao tác trên collection |
| Snapshot tự tạo | Sao chép dưới khóa, duyệt bản sao ngoài khóa | Cần dữ liệu ổn định trong lúc xử lý lâu |
| `CopyOnWriteArrayList` | Iterator duyệt snapshot tại thời điểm tạo | Đọc nhiều, ghi ít và chấp nhận iterator không thấy thay đổi mới |
| `ConcurrentHashMap` | Iterator weakly consistent | Cần truy cập đồng thời với chính sách duyệt cho phép quan sát một phần thay đổi |

Iterator của `CopyOnWriteArrayList` không hỗ trợ `remove()`, `set()` hoặc `add()`; các thao tác đó ném `UnsupportedOperationException`. Iterator của `ConcurrentHashMap` weakly consistent: không phải snapshot tại một thời điểm duy nhất và không dùng fail-fast theo cách của `HashMap` thông thường. Chọn giải pháp theo yêu cầu nhất quán, tỷ lệ đọc/ghi và chi phí bộ nhớ.

## 9. Quy tắc thiết kế khóa và tránh deadlock

Để việc khóa có hiệu lực, mọi luồng cần thống nhất cùng một đối tượng monitor:

1. Tạo synchronized wrapper một lần và chia sẻ chính wrapper đó.
2. Khi duyệt list/set/collection wrapper, khóa wrapper tương ứng.
3. Khi duyệt `keySet()`, `values()` hoặc `entrySet()` của synchronized map, khóa map wrapper.
4. Không sửa collection nền qua tham chiếu thô bên ngoài wrapper.
5. Giữ khóa trong thời gian ngắn cần thiết; nếu xử lý lâu, cân nhắc snapshot.

Nếu một thao tác cần khóa nhiều collection, mọi luồng phải lấy khóa theo cùng một thứ tự cố định. Hai luồng lấy các khóa theo thứ tự ngược nhau có thể chờ lẫn nhau và tạo deadlock. Cũng nên tránh gọi callback hoặc mã bên ngoài không kiểm soát trong khi đang giữ khóa, vì callback có thể thực hiện công việc lâu hoặc cố lấy thêm khóa khác.

## 10. Kiểm thử việc khóa đúng đối tượng

Kiểm thử nên thể hiện rõ cách duyệt từng loại wrapper và cách tạo snapshot. Ví dụ với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.AbstractMap;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class SynchronizedCollectionIterationTest {
    @Test
    void traversesSynchronizedListWhileHoldingListMonitor() {
        List<String> list = Collections.synchronizedList(
            new ArrayList<>(Arrays.asList("A", "B", "C"))
        );
        List<String> visited = new ArrayList<>();

        synchronized (list) {
            for (String value : list) {
                visited.add(value);
            }
        }

        assertEquals(Arrays.asList("A", "B", "C"), visited);
    }

    @Test
    void traversesAllMapViewsWhileHoldingMapMonitor() {
        Map<String, Integer> map = Collections.synchronizedMap(
            new LinkedHashMap<>()
        );
        map.put("A", 1);
        map.put("B", 2);

        List<String> keys = new ArrayList<>();
        List<Integer> values = new ArrayList<>();
        List<String> entries = new ArrayList<>();

        synchronized (map) {
            for (String key : map.keySet()) {
                keys.add(key);
            }
            for (Integer value : map.values()) {
                values.add(value);
            }
            for (Map.Entry<String, Integer> entry : map.entrySet()) {
                entries.add(entry.getKey() + "=" + entry.getValue());
            }
        }

        assertEquals(Arrays.asList("A", "B"), keys);
        assertEquals(Arrays.asList(1, 2), values);
        assertEquals(Arrays.asList("A=1", "B=2"), entries);
    }

    @Test
    void snapshotEntriesRemainStableAfterMapChanges() {
        Map<String, Integer> map = Collections.synchronizedMap(
            new LinkedHashMap<>()
        );
        map.put("A", 1);
        map.put("B", 2);

        List<Map.Entry<String, Integer>> snapshot = new ArrayList<>();
        synchronized (map) {
            for (Map.Entry<String, Integer> entry : map.entrySet()) {
                snapshot.add(new AbstractMap.SimpleImmutableEntry<>(
                    entry.getKey(), entry.getValue()
                ));
            }
        }

        map.put("C", 3);
        map.remove("A");

        assertEquals(2, snapshot.size());
        assertEquals("A=1", snapshot.get(0).getKey() + "=" + snapshot.get(0).getValue());
        assertEquals("B=2", snapshot.get(1).getKey() + "=" + snapshot.get(1).getValue());
    }
}
```

Các bài kiểm thử trên xác nhận dữ liệu được đọc trong khối khóa phù hợp và snapshot không phụ thuộc vào những thay đổi cấu trúc sau khi sao chép. Khi kiểm thử phối hợp nhiều thread, dùng `CountDownLatch` hoặc `CyclicBarrier` để điều khiển thứ tự thay vì dựa vào `sleep()` và lịch chạy ngẫu nhiên.

## 11. Lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Duyệt synchronized collection mà không khóa | Luồng ghi có thể chen vào giữa các bước duyệt | Khóa wrapper trong toàn bộ lượt duyệt |
| Khóa `keySet()` hoặc `entrySet()` của synchronized map | Khóa sai monitor; writer vẫn có thể sửa map | Khóa map wrapper |
| Khóa collection nền trước khi bọc | Không dùng cùng mutex với wrapper | Khóa đối tượng wrapper được trả về |
| Chỉ khóa lúc tạo iterator | Khóa được nhả trước khi iterator đọc phần tử | Giữ khóa cho đến khi vòng lặp kết thúc |
| Khóa riêng từng lần `next()` | Writer có thể chen vào giữa các lần gọi | Khóa toàn bộ thao tác duyệt |
| Dùng `parallelStream()` dưới monitor của caller | Worker thread không tự sở hữu monitor đó | Tạo snapshot dưới khóa rồi xử lý song song ngoài khóa |
| Giữ khóa quá lâu để xử lý nghiệp vụ | Writer phải chờ, giảm khả năng đáp ứng | Sao chép snapshot rồi xử lý ngoài khóa |
| Coi fail-fast là cơ chế đồng bộ | Không bảo đảm an toàn giữa các luồng | Dùng đúng monitor hoặc collection đồng thời phù hợp |

Khi duyệt khung nhìn của một synchronized collection, hãy xác định đối tượng sở hữu mutex trước khi viết vòng lặp. Với list hoặc set wrapper, khóa chính wrapper đó. Với `keySet()`, `values()` và `entrySet()` của synchronized map, khóa map wrapper. Giữ khóa xuyên suốt lượt duyệt để các thao tác ghi tuân theo cùng monitor; nếu không muốn giữ khóa lâu, hãy tạo snapshot bên trong vùng đồng bộ rồi xử lý bản sao bên ngoài.
