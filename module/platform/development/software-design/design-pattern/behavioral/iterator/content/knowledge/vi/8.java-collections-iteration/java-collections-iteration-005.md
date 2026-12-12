# Phân biệt thứ tự duyệt của HashMap, LinkedHashMap và TreeMap

Khi duyệt một `Map` trong Java, thứ tự phần tử phụ thuộc vào implementation cụ thể. `HashMap` không cam kết thứ tự; `LinkedHashMap` duy trì thứ tự liên kết, thường là thứ tự chèn hoặc thứ tự truy cập; `TreeMap` duyệt khóa theo thứ tự tự nhiên hoặc theo `Comparator` được cung cấp. Nếu thuật toán, báo cáo hoặc giao diện người dùng phụ thuộc vào thứ tự, cần chọn đúng loại map và kiểm thử theo hợp đồng mà loại đó bảo đảm.

Các phương thức `keySet()`, `values()` và `entrySet()` đều cung cấp view để duyệt nội dung map. Thứ tự duyệt của các view này tương ứng với thứ tự duyệt của map. Khi cần cả khóa lẫn giá trị, `entrySet()` thường là lựa chọn phù hợp nhất vì mỗi phần tử là một `Map.Entry<K, V>`.

## 1. Thứ tự duyệt là một phần của hợp đồng

Một `Map<K, V>` lưu ánh xạ giữa khóa và giá trị. Khóa phải duy nhất theo quy tắc so sánh của implementation, còn giá trị có thể trùng. Interface `Map` không bắt mọi implementation phải duy trì cùng một thứ tự. Vì vậy, client nên dựa trên hợp đồng của implementation thực tế thay vì giả định mọi map duyệt theo thứ tự thêm vào.

Ba implementation thường gặp có mục đích khác nhau:

| Implementation | Thứ tự duyệt | Khi phù hợp |
| --- | --- | --- |
| `HashMap<K, V>` | Không được bảo đảm | Tra cứu theo khóa khi không cần thứ tự |
| `LinkedHashMap<K, V>` | Thứ tự chèn hoặc thứ tự truy cập | Giữ thứ tự nhập vào hoặc xây dựng cache kiểu LRU |
| `TreeMap<K, V>` | Thứ tự khóa theo natural ordering hoặc `Comparator` | Cần dữ liệu được sắp xếp theo khóa, truy vấn theo khoảng |

Các ví dụ trong bài sử dụng khóa là tên và giá trị là điểm số để dễ quan sát thứ tự.

## 2. HashMap: không dựa vào thứ tự duyệt

`HashMap<K, V>` tổ chức dữ liệu dựa trên mã băm của khóa. Khi gọi `put(key, value)`, map dùng `hashCode()` và `equals()` để xác định vị trí lưu trữ và nhận diện khóa tương đương. Khi duyệt, thứ tự phụ thuộc vào tổ chức bucket nội bộ và có thể thay đổi khi map thay đổi hoặc khi triển khai Java thay đổi.

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("Binh", 9);
scores.put("An", 8);
scores.put("Chi", 10);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

Không có cam kết rằng kết quả sẽ theo thứ tự `Binh`, `An`, `Chi`, thứ tự chữ cái hoặc bất kỳ thứ tự cụ thể nào. Một lần chạy có thể tình cờ cho ra thứ tự giống thứ tự chèn, nhưng đó không phải hợp đồng của `HashMap`. Không nên viết logic nghiệp vụ hoặc kiểm thử phụ thuộc vào thứ tự quan sát được trong một lần chạy.

Nếu cần thứ tự ổn định, hãy chọn `LinkedHashMap` hoặc `TreeMap`, hoặc lấy dữ liệu từ map rồi sắp xếp riêng trước khi hiển thị.

### Duyệt các view của HashMap

```java
// Duyệt khóa
for (String key : scores.keySet()) {
    System.out.println(key);
}

// Duyệt giá trị
for (Integer value : scores.values()) {
    System.out.println(value);
}

// Duyệt cả khóa và giá trị
for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

Ba view phản ánh cùng chính sách thứ tự của map. `values()` có thể chứa giá trị trùng vì nhiều khóa khác nhau có thể ánh xạ tới cùng một giá trị. `keySet()` không chứa khóa trùng theo quy tắc nhận diện khóa của map.

## 3. LinkedHashMap: giữ thứ tự chèn

`LinkedHashMap<K, V>` mở rộng ý tưởng của `HashMap` bằng cách duy trì liên kết giữa các entry. Ở chế độ mặc định, thứ tự duyệt là thứ tự các khóa được chèn lần đầu.

```java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("Binh", 9);
scores.put("An", 8);
scores.put("Chi", 10);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
// Binh: 9
// An: 8
// Chi: 10
```

Thứ tự duyệt phản ánh thứ tự chèn đầu tiên. Ghi một giá trị mới cho khóa đã tồn tại không tạo thêm entry và không chuyển khóa đó tới cuối danh sách trong chế độ insertion-order:

```java
scores.put("An", 11); // Cập nhật giá trị, vị trí của An được giữ nguyên.
```

Nếu xóa một khóa rồi thêm lại, entry mới được chèn ở cuối:

```java
scores.remove("Binh");
scores.put("Binh", 12);
```

`LinkedHashMap` vẫn cho phép khóa `null` và giá trị `null`, giống `HashMap`. Khóa vẫn phải duy nhất theo quy tắc `equals()` và `hashCode()`.

## 4. LinkedHashMap theo thứ tự truy cập

`LinkedHashMap` còn có chế độ access-order. Khi bật chế độ này, entry được sắp xếp từ ít được truy cập gần đây nhất đến được truy cập gần đây nhất. Chế độ này hữu ích khi xây dựng cache kiểu LRU (Least Recently Used).

Constructor có tham số `accessOrder`:

```java
LinkedHashMap<String, Integer> cache =
    new LinkedHashMap<>(16, 0.75f, true);

cache.put("An", 8);
cache.put("Binh", 9);
cache.put("Chi", 10);

cache.get("An");

System.out.println(cache.keySet());
// [Binh, Chi, An]
```

Ban đầu thứ tự là `An`, `Binh`, `Chi`. Sau khi truy cập `An`, entry này được chuyển về cuối, trở thành entry được truy cập gần nhất. Vì vậy, thứ tự duyệt của access-order map có thể thay đổi ngay cả khi chỉ gọi phương thức đọc như `get()`.

Điểm này có hệ quả với iterator: thay đổi thứ tự liên kết trong access-order map được xem là thay đổi cấu trúc. Nếu một iterator đang hoạt động và một thao tác truy cập làm thay đổi thứ tự, iterator fail-fast có thể ném `ConcurrentModificationException` ở lần thao tác tiếp theo. Không nên duyệt một access-order map rồi gọi `get()` trên chính map đó trong thân vòng lặp nếu việc truy cập có thể di chuyển entry.

### Dùng LinkedHashMap để tạo cache LRU đơn giản

Có thể giới hạn số entry bằng cách ghi đè `removeEldestEntry`:

```java
Map<String, Integer> cache = new LinkedHashMap<String, Integer>(16, 0.75f, true) {
    private static final int MAX_ENTRIES = 3;

    @Override
    protected boolean removeEldestEntry(Map.Entry<String, Integer> eldest) {
        return size() > MAX_ENTRIES;
    }
};

cache.put("An", 8);
cache.put("Binh", 9);
cache.put("Chi", 10);
cache.get("An");
cache.put("Dung", 7); // Binh là entry ít được truy cập gần đây nhất.
```

Khi thêm entry thứ tư, `removeEldestEntry` yêu cầu loại entry đứng đầu thứ tự truy cập. Ví dụ này minh họa chính sách sắp xếp và loại bỏ; cache thực tế còn cần xác định hành vi khi giá trị null, đồng bộ hóa, thời hạn hết hạn và tải lại dữ liệu.

## 5. TreeMap: duyệt theo thứ tự khóa

`TreeMap<K, V>` lưu khóa trong cấu trúc cây cân bằng. Các khóa được duyệt theo thứ tự tự nhiên (natural ordering) nếu không truyền comparator, hoặc theo thứ tự do `Comparator<? super K>` quy định.

Ví dụ dùng thứ tự tự nhiên của `String`:

```java
Map<String, Integer> scores = new TreeMap<>();
scores.put("Binh", 9);
scores.put("An", 8);
scores.put("Chi", 10);

System.out.println(scores.keySet());
// [An, Binh, Chi]
```

Thứ tự không phụ thuộc thứ tự gọi `put()`. Khi duyệt, khóa được sắp xếp theo thứ tự tự nhiên của kiểu khóa.

### Tùy chỉnh thứ tự bằng Comparator

Nếu cần thứ tự giảm dần, truyền comparator khi tạo map:

```java
Map<String, Integer> descending = new TreeMap<>(Comparator.reverseOrder());
descending.put("Binh", 9);
descending.put("An", 8);
descending.put("Chi", 10);

System.out.println(descending.keySet());
// [Chi, Binh, An]
```

Comparator có thể biểu diễn quy tắc nghiệp vụ, chẳng hạn sắp xếp theo độ dài chuỗi rồi theo thứ tự chữ cái:

```java
Comparator<String> byLengthThenName =
    Comparator.comparingInt(String::length)
              .thenComparing(Comparator.naturalOrder());

Map<String, Integer> byNameLength = new TreeMap<>(byLengthThenName);
byNameLength.put("An", 8);
byNameLength.put("Chi", 10);
byNameLength.put("Binh", 9);

System.out.println(byNameLength.keySet());
// [An, Chi, Binh]
```

Trong `TreeMap`, comparator không chỉ quyết định thứ tự mà còn quyết định hai khóa có được xem là cùng vị trí hay không. Nếu `compare(a, b) == 0`, map xem chúng là cùng khóa và giá trị mới sẽ thay thế ánh xạ trước đó. Vì vậy comparator nên nhất quán với `equals()` nếu muốn tuân thủ đầy đủ hợp đồng tổng quát của `Map`.

### Khóa null trong TreeMap

Với thứ tự tự nhiên, `TreeMap` không chấp nhận khóa `null` vì không thể gọi `compareTo()` trên khóa đó. Nếu dùng comparator riêng có hỗ trợ null, có thể định nghĩa vị trí cho null, ví dụ:

```java
Comparator<String> nullsFirst = Comparator.nullsFirst(Comparator.naturalOrder());
Map<String, Integer> map = new TreeMap<>(nullsFirst);
map.put(null, 0);
map.put("An", 8);
map.put("Binh", 9);
```

Không nên giả định mọi `TreeMap` đều cho phép khóa null; hành vi phụ thuộc comparator.

## 6. So sánh cách nhận diện khóa và giá trị null

Ba implementation có quy tắc nhận diện khóa khác nhau:

| Đặc điểm | `HashMap` | `LinkedHashMap` | `TreeMap` |
| --- | --- | --- | --- |
| Nhận diện khóa | `hashCode()` và `equals()` | `hashCode()` và `equals()` | `compareTo()` hoặc `Comparator` |
| Khóa `null` | Cho phép một khóa null | Cho phép một khóa null | Không với natural ordering; comparator có thể cho phép |
| Giá trị `null` | Cho phép | Cho phép | Cho phép |
| Khóa trùng | Ghi đè ánh xạ theo `equals()` | Ghi đè ánh xạ theo `equals()` | Ghi đè khi comparator trả về `0` |
| Thứ tự duyệt | Không bảo đảm | Chèn hoặc truy cập | Theo thứ tự khóa |

Với `HashMap` và `LinkedHashMap`, nếu hai object khóa bằng nhau theo `equals()` thì chúng phải có `hashCode()` tương thích. Với `TreeMap`, comparator phải tạo ra một thứ tự nhất quán và nên nhất quán với `equals()` để tránh hành vi bất ngờ khi hai object khác nhau theo `equals()` nhưng comparator lại xem là bằng nhau.

## 7. Độ phức tạp và chi phí duyệt

Các implementation cũng khác nhau về chi phí thao tác:

| Thao tác | `HashMap` | `LinkedHashMap` | `TreeMap` |
| --- | --- | --- | --- |
| `get` / `put` / `remove` | Trung bình `O(1)` khi hash phân bố tốt | Trung bình `O(1)` | `O(log n)` |
| Duyệt toàn bộ | `O(capacity + size)` | `O(size)` | `O(size)` |
| Duy trì thứ tự | Không | Có liên kết entry | Có cây sắp xếp |
| Bộ nhớ bổ sung | Bucket và entry | Thêm liên kết trước/sau cho entry | Nút cây và liên kết cha/con |

Độ phức tạp của `HashMap` phụ thuộc vào phân bố hash và kích thước bảng; va chạm nhiều có thể làm thao tác chậm hơn. `LinkedHashMap` phải duy trì thêm liên kết để giữ thứ tự, nhưng việc duyệt chỉ đi qua các entry đang có. `TreeMap` trả giá bằng thao tác tìm kiếm, thêm và xóa `O(log n)` để luôn giữ khóa có thứ tự.

Không nên chọn `TreeMap` chỉ vì muốn kết quả hiển thị theo chữ cái nếu map nhỏ và có thể sắp xếp một danh sách kết quả khi cần. Ngược lại, nếu thường xuyên cần truy vấn khóa nhỏ nhất/lớn nhất, lấy một khoảng khóa hoặc duyệt theo thứ tự, `TreeMap` cung cấp các thao tác chuyên dụng như `firstKey()`, `lastKey()`, `headMap()`, `tailMap()` và `subMap()`.

## 8. Thứ tự duyệt của các view

Các view do `Map` cung cấp có cùng chính sách thứ tự với map:

```java
Map<String, Integer> scores = new LinkedHashMap<>();
scores.put("Binh", 9);
scores.put("An", 8);
scores.put("Chi", 10);

System.out.println(scores.keySet());
// [Binh, An, Chi]

System.out.println(scores.values());
// [9, 8, 10]

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

`keySet()` duyệt khóa theo thứ tự map; `values()` duyệt giá trị theo thứ tự tương ứng với các khóa; `entrySet()` duyệt cặp khóa-giá trị. Các view này là view liên kết với map, không phải bản sao độc lập. Thay đổi map có thể được phản ánh trong view và có thể ảnh hưởng iterator đang hoạt động theo chính sách của implementation.

Khi cần tạo kết quả độc lập để sắp xếp hoặc hiển thị, có thể sao chép các entry hoặc khóa sang một danh sách riêng. Việc sao chép cũng giúp tách vòng đời kết quả khỏi thay đổi tiếp theo của map, nhưng cần xác định rõ có cần sao chép sâu object giá trị hay chỉ sao chép tham chiếu.

## 9. Thay đổi map trong lúc duyệt

Iterator của `HashMap`, `LinkedHashMap` và `TreeMap` đều có hành vi fail-fast đối với một số thay đổi cấu trúc ngoài iterator. Nếu thêm hoặc xóa entry trong lúc duyệt trực tiếp trên view, iterator có thể ném `ConcurrentModificationException` ở lần kiểm tra tiếp theo. Đây là cơ chế phát hiện lỗi best-effort, không phải bảo đảm đồng bộ.

Nếu cần xóa entry đang duyệt, dùng `Iterator.remove()` khi iterator hỗ trợ:

```java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 8);
scores.put("Binh", 4);
scores.put("Chi", 10);

Iterator<Map.Entry<String, Integer>> iterator = scores.entrySet().iterator();
while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    if (entry.getValue() < 5) {
        iterator.remove();
    }
}
```

Nếu chỉ cần lọc dữ liệu, có thể tạo map mới hoặc dùng `entrySet().removeIf(...)` khi collection hỗ trợ thao tác đó. Không nên gọi `scores.remove(key)` trực tiếp trong vòng lặp đang dùng iterator của `scores`.

Với access-order `LinkedHashMap`, thao tác `get()` có thể thay đổi thứ tự entry. Do đó, ngay cả một thao tác đọc cũng có thể làm iterator đang hoạt động mất hiệu lực nếu thứ tự truy cập thay đổi. Đây là khác biệt quan trọng so với insertion-order `LinkedHashMap`.

## 10. Duyệt đồng thời và đồng bộ hóa

`HashMap`, `LinkedHashMap` và `TreeMap` không được đồng bộ hóa để nhiều luồng đọc/ghi đồng thời. Nếu nhiều luồng có thể cập nhật map, cần chọn chiến lược rõ ràng:

- Đồng bộ hóa mọi thao tác trên cùng khóa, và giữ khóa trong toàn bộ lượt duyệt nếu cần trạng thái nhất quán.
- Tạo snapshot dưới cơ chế đồng bộ phù hợp rồi duyệt bản sao.
- Dùng collection đồng thời như `ConcurrentHashMap` nếu yêu cầu phù hợp, nhưng nhớ rằng iterator của nó weakly consistent và không có thứ tự duyệt được bảo đảm.

`Collections.synchronizedMap(...)` đồng bộ các thao tác riêng lẻ. Khi duyệt view của map này, tài liệu Java yêu cầu đồng bộ trên map wrapper trong suốt vòng lặp:

```java
Map<String, Integer> synchronizedScores =
    Collections.synchronizedMap(new HashMap<>());

synchronizedScores.put("An", 8);
synchronizedScores.put("Binh", 9);

synchronized (synchronizedScores) {
    for (Map.Entry<String, Integer> entry : synchronizedScores.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

Nếu cần thứ tự trong khi vẫn xử lý cập nhật đồng thời, `ConcurrentHashMap` không tự cung cấp thứ tự đó. Có thể lấy snapshot của entry rồi sắp xếp theo khóa, hoặc phối hợp đồng bộ hóa với một cấu trúc duy trì thứ tự theo yêu cầu.

## 11. Kiểm thử thứ tự theo hợp đồng

Kiểm thử nên xác nhận đúng những gì implementation cam kết. Với `HashMap`, hãy kiểm tra tập khóa và ánh xạ, không kiểm tra thứ tự. Với insertion-order `LinkedHashMap`, kiểm tra thứ tự chèn. Với `TreeMap`, kiểm tra thứ tự khóa theo natural ordering hoặc comparator.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import org.junit.jupiter.api.Test;

class MapIterationOrderTest {
    @Test
    void hashMapContainsMappingsWithoutAnOrderAssumption() {
        Map<String, Integer> map = new HashMap<>();
        map.put("Binh", 9);
        map.put("An", 8);
        map.put("Chi", 10);

        assertEquals(3, map.size());
        assertEquals(8, map.get("An"));
        assertEquals(9, map.get("Binh"));
        assertEquals(10, map.get("Chi"));
    }

    @Test
    void linkedHashMapUsesInsertionOrderByDefault() {
        Map<String, Integer> map = new LinkedHashMap<>();
        map.put("Binh", 9);
        map.put("An", 8);
        map.put("Chi", 10);

        assertEquals(Arrays.asList("Binh", "An", "Chi"),
            new ArrayList<>(map.keySet()));
    }

    @Test
    void treeMapUsesNaturalKeyOrder() {
        Map<String, Integer> map = new TreeMap<>();
        map.put("Binh", 9);
        map.put("An", 8);
        map.put("Chi", 10);

        assertEquals(Arrays.asList("An", "Binh", "Chi"),
            new ArrayList<>(map.keySet()));
    }

    @Test
    void treeMapCanUseAReverseComparator() {
        Map<String, Integer> map = new TreeMap<>(java.util.Comparator.reverseOrder());
        map.put("Binh", 9);
        map.put("An", 8);
        map.put("Chi", 10);

        assertEquals(Arrays.asList("Chi", "Binh", "An"),
            new ArrayList<>(map.keySet()));
    }
}
```

Không viết kiểm thử kiểu `assertEquals(Arrays.asList("An", "Binh", "Chi"), ...)` cho `HashMap`. Một phiên bản JDK hoặc kích thước bảng khác có thể trả ra thứ tự khác mà vẫn đúng hợp đồng. Nếu cần khẳng định thứ tự, hãy kiểm thử `LinkedHashMap` hoặc `TreeMap` theo chính sách đã chọn.

### Kiểm thử access-order LinkedHashMap

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import org.junit.jupiter.api.Test;

class LinkedHashMapAccessOrderTest {
@Test
void accessOrderMovesRecentlyReadEntryToTheEnd() {
    LinkedHashMap<String, Integer> map =
        new LinkedHashMap<>(16, 0.75f, true);
    map.put("An", 8);
    map.put("Binh", 9);
    map.put("Chi", 10);

    map.get("An");

    assertEquals(Arrays.asList("Binh", "Chi", "An"),
        new ArrayList<>(map.keySet()));
}
}
```

Kiểm thử này xác nhận chế độ access-order. Có thể bổ sung kiểm thử iterator bị fail-fast khi một thao tác truy cập làm thay đổi thứ tự trong lúc duyệt.

## 12. Chọn implementation theo nhu cầu

Hãy bắt đầu từ yêu cầu về thứ tự và thao tác thường dùng:

- Chọn `HashMap` khi cần tra cứu theo khóa và không quan tâm thứ tự duyệt.
- Chọn `LinkedHashMap` khi cần giữ thứ tự chèn, ví dụ dữ liệu nhập từ file cần hiển thị theo đúng thứ tự đầu vào.
- Chọn `LinkedHashMap` ở chế độ access-order khi cần theo dõi mức độ truy cập gần đây, ví dụ cache LRU có giới hạn.
- Chọn `TreeMap` khi cần khóa được sắp xếp liên tục, duyệt theo khoảng hoặc lấy khóa nhỏ nhất/lớn nhất.
- Nếu thứ tự chỉ cần cho một lần báo cáo, cân nhắc sao chép entry sang danh sách và sắp xếp để không phải duy trì cấu trúc có thứ tự trong mọi thao tác cập nhật.

Không nên dùng thứ tự quan sát được của `HashMap` như một tính năng. Nếu yêu cầu nghiệp vụ thay đổi và cần thứ tự, hãy đổi implementation hoặc thêm bước sắp xếp có chủ đích.

## Kết luận

`HashMap` tối ưu cho tra cứu khi không cần thứ tự và không bảo đảm thứ tự duyệt. `LinkedHashMap` duy trì thứ tự chèn hoặc thứ tự truy cập, tùy constructor. `TreeMap` duyệt khóa theo natural ordering hoặc comparator. Các view `keySet()`, `values()` và `entrySet()` phản ánh cùng chính sách thứ tự. Khi thiết kế và kiểm thử, hãy dựa vào hợp đồng cụ thể, phân biệt insertion-order với access-order, và không giả định `HashMap` sẽ luôn trả về cùng một thứ tự.
