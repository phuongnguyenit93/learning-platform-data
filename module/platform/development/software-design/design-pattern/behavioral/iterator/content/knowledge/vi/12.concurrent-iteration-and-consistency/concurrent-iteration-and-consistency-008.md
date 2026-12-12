# ConcurrentHashMap: iterator nhất quán yếu và khả năng quan sát thay đổi

## Mục tiêu bài học

**ConcurrentHashMap<K, V>** cho phép nhiều luồng đọc và cập nhật một map mà không cần khóa toàn bộ map cho mọi thao tác. Các iterator lấy từ những view như **keySet()**, **values()** và **entrySet()** được thiết kế để hoạt động trong khi map có thể tiếp tục thay đổi.

Iterator của ConcurrentHashMap có tính chất **weakly consistent** (nhất quán yếu). Nó không tạo một ảnh chụp bất biến tại đúng thời điểm gọi **iterator()**. Lượt duyệt phản ánh trạng thái của bảng tại một thời điểm nào đó ở hoặc sau lúc iterator được tạo; nó có thể quan sát một số cập nhật xảy ra sau thời điểm đó, nhưng không cam kết quan sát tất cả các cập nhật đang diễn ra.

Trong module Iterator, mục tiêu là giúp mã sử dụng duyệt tuần tự phần tử mà không cần biết cấu trúc lưu trữ bên trong. Với ConcurrentHashMap, cần hiểu chính sách nhất quán của iterator để diễn giải đúng dữ liệu nhìn thấy trong khi các luồng khác thêm, cập nhật hoặc xóa mapping.

Sau bài này, bạn có thể:

- Giải thích weakly consistent iterator của ConcurrentHashMap.
- Phân biệt iterator nhất quán yếu với fail-fast iterator và snapshot iterator.
- Mô tả những thay đổi có thể được hoặc không được quan sát sau khi iterator được tạo.
- Duyệt key, value và entry trong khi map được cập nhật.
- Hiểu giới hạn của bảo đảm happens-before đối với mapping và đối tượng được lưu làm value.
- Viết kiểm thử không giả định iterator phải thấy mọi cập nhật đồng thời.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. ConcurrentHashMap và các iterator của nó

**ConcurrentHashMap** là một implementation của **ConcurrentMap** và **Map**. Nó hỗ trợ thao tác đọc và cập nhật đồng thời trên các mapping. Các phương thức phổ biến gồm:

- **put(key, value)**: thêm hoặc thay thế mapping của key.
- **get(key)**: đọc value tương ứng với key.
- **remove(key)**: xóa mapping.
- **putIfAbsent(key, value)**: thêm mapping nếu key chưa có.
- **computeIfAbsent(key, function)**: tính value khi key chưa có.
- **entrySet()**, **keySet()**, **values()**: cung cấp các view để duyệt dữ liệu.

Ví dụ:

~~~java
ConcurrentHashMap<String, Integer> scores =
        new ConcurrentHashMap<>();

scores.put("An", 8);
scores.put("Bình", 9);
scores.put("Chi", 7);

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

For-each trên **entrySet()** sử dụng iterator của view. Iterator này có thể duyệt trong khi luồng khác tiếp tục cập nhật map.

ConcurrentHashMap cung cấp iterator weakly consistent:

- Iterator không ném **ConcurrentModificationException** chỉ vì map bị cập nhật đồng thời.
- Iterator phản ánh trạng thái của map tại một thời điểm nào đó ở hoặc sau thời điểm tạo iterator.
- Iterator có thể thấy một số mapping được thêm hoặc cập nhật sau khi được tạo.
- Iterator cũng có thể không thấy những thay đổi xảy ra sau thời điểm tạo.
- Kết quả không phải snapshot nguyên tử của toàn bộ map tại một thời điểm duy nhất.

Điểm cuối cùng rất quan trọng: một lượt duyệt có thể quan sát các mapping ở những thời điểm khác nhau. Không được coi toàn bộ kết quả là một bản chụp nhất quán của map.

## 2. Weakly consistent nghĩa là gì?

Hãy xem map ban đầu:

~~~text
{A=1, B=2, C=3}
~~~

Luồng chính tạo iterator:

~~~java
Iterator<Map.Entry<String, Integer>> iterator =
        map.entrySet().iterator();
~~~

Sau đó, một luồng khác thay đổi map:

~~~java
map.put("D", 4);
map.remove("B");
map.put("C", 30);
~~~

Khi luồng chính tiếp tục duyệt, iterator có thể quan sát một phần thay đổi hoặc không quan sát chúng. Ví dụ, tùy thời điểm và cách iterator đi qua các vùng của bảng, kết quả có thể chứa mapping D mới, có thể vẫn trả về B đã bị xóa, hoặc có thể trả về giá trị cũ hay mới của C.

Đây là các khả năng minh họa cho chính sách nhất quán yếu, không phải những kết quả mà chương trình được phép dự đoán chắc chắn. Không có bảo đảm rằng iterator phải thấy D, phải bỏ B hoặc phải thấy C=30.

Có thể tóm tắt:

| Tình huống | Iterator weakly consistent |
|---|---|
| Map không thay đổi trong lúc duyệt | Duyệt các mapping hiện có theo hợp đồng của view |
| Mapping mới được thêm sau khi tạo iterator | Có thể được quan sát hoặc không |
| Mapping bị xóa sau khi tạo iterator | Có thể vẫn được quan sát nếu lượt duyệt đã hoặc đang đi qua vùng tương ứng |
| Value được thay thế sau khi tạo iterator | Có thể quan sát giá trị ở một thời điểm phù hợp với lượt duyệt |
| Map tiếp tục thay đổi | Iterator có thể tiếp tục duyệt và không ném ConcurrentModificationException chỉ vì các cập nhật đó |
| Cần một ảnh chụp toàn map tại một thời điểm chính xác | Iterator này không cung cấp bảo đảm đó |

Không nên viết kiểm thử yêu cầu một mapping được thêm sau khi tạo iterator nhất định phải xuất hiện trong kết quả. Cũng không nên yêu cầu mapping bị xóa nhất định phải biến mất khỏi kết quả đang duyệt. Cả hai đều vượt quá bảo đảm của iterator.

## 3. Ví dụ: cập nhật map sau khi tạo iterator

Ví dụ sau tạo iterator trước, sau đó thay đổi map rồi tiếp tục duyệt:

~~~java
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public class WeaklyConsistentExample {
    public static void main(String[] args) {
        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();

        map.put("A", 1);
        map.put("B", 2);
        map.put("C", 3);

        Iterator<Map.Entry<String, Integer>> iterator =
                map.entrySet().iterator();

        map.put("D", 4);
        map.remove("B");
        map.put("C", 30);

        while (iterator.hasNext()) {
            Map.Entry<String, Integer> entry = iterator.next();
            System.out.println(
                    entry.getKey() + "=" + entry.getValue()
            );
        }

        System.out.println("Map hiện tại: " + map);
    }
}
~~~

Chương trình không cần khóa toàn bộ map để duyệt. Iterator không ném **ConcurrentModificationException** chỉ vì các lệnh **put()** và **remove()** xảy ra sau khi iterator được tạo.

Tuy nhiên, không thể dựa vào một thứ tự hoặc tập kết quả cụ thể cho phần in từ iterator. Dòng **Map hiện tại** được in sau các cập nhật trong ví dụ tuần tự này sẽ phản ánh trạng thái map sau những lệnh đó; danh sách entry đã duyệt không nhất thiết giống trạng thái cuối cùng.

Ví dụ cho thấy hai câu hỏi khác nhau:

- **Iterator đã quan sát những gì trong lượt duyệt?** Kết quả phụ thuộc vào thời điểm tạo iterator và các cập nhật xảy ra trong lúc duyệt.
- **Map đang chứa gì sau khi các cập nhật hoàn tất?** Có thể truy vấn map sau khi các thao tác cập nhật kết thúc để xem trạng thái hiện tại.

Không dùng kết quả iterator như báo cáo chính xác về trạng thái cuối cùng của map khi map vẫn đang thay đổi.

## 4. Quan sát thay đổi trong khi hai luồng hoạt động

Một tình huống thực tế là một luồng duyệt các entry để hiển thị hoặc tổng hợp, trong khi luồng khác thêm và xóa mapping.

~~~java
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public class ConcurrentTraversalExample {
    public static void main(String[] args) throws InterruptedException {
        ConcurrentHashMap<Integer, String> users =
                new ConcurrentHashMap<>();

        users.put(1, "An");
        users.put(2, "Bình");
        users.put(3, "Chi");

        Iterator<Map.Entry<Integer, String>> iterator =
                users.entrySet().iterator();

        Thread updater = new Thread(() -> {
            users.put(4, "Dũng");
            users.put(2, "Bình mới");
            users.remove(1);
        });

        updater.start();

        while (iterator.hasNext()) {
            Map.Entry<Integer, String> entry = iterator.next();
            System.out.println(
                    entry.getKey() + " -> " + entry.getValue()
            );
        }

        updater.join();

        System.out.println("Trạng thái sau khi updater kết thúc:");
        users.forEach((id, name) ->
                System.out.println(id + " -> " + name)
        );
    }
}
~~~

Trong lúc iterator hoạt động, thread **updater** thay đổi map. Lượt duyệt có thể phản ánh một số cập nhật, nhưng chương trình không nên giả định chắc chắn rằng:

- ID 4 sẽ xuất hiện trong iterator.
- ID 1 chắc chắn không xuất hiện.
- ID 2 chắc chắn mang value "Bình mới".
- Tập entry đã duyệt tạo thành một trạng thái map nhất quán tại một thời điểm duy nhất.

Sau khi **updater.join()** hoàn tất, các thao tác của thread cập nhật đã kết thúc. Việc duyệt map ở phần cuối ví dụ diễn ra sau các cập nhật đó, nên có thể dùng để quan sát trạng thái đã được thiết lập sau khi thread kết thúc.

Nếu cần xử lý chính xác từng sự kiện cập nhật, hãy ghi nhận sự kiện bằng một cơ chế riêng như hàng đợi thông điệp hoặc nhật ký thay đổi. Weakly consistent iterator không phải nhật ký sự kiện và không đảm bảo mỗi thay đổi đều được báo lại cho người duyệt.

## 5. Không phải snapshot iterator

Snapshot iterator duyệt dữ liệu đã được chụp tại một thời điểm xác định. Các thay đổi sau thời điểm chụp không xuất hiện trong snapshot đó.

Iterator của ConcurrentHashMap có hợp đồng khác:

- Nó không sao chép toàn bộ map khi tạo iterator.
- Nó có thể quan sát thay đổi xảy ra sau khi được tạo.
- Nó không bảo đảm nhìn thấy mọi thay đổi.
- Nó không cung cấp một snapshot nguyên tử của toàn map.

So sánh:

| Đặc điểm | ConcurrentHashMap iterator | Snapshot iterator |
|---|---|---|
| Tạo bản sao toàn bộ dữ liệu | Không | Thường có |
| Quan sát cập nhật sau khi tạo | Có thể | Không |
| Phản ánh một trạng thái tại thời điểm chụp | Không bảo đảm | Có |
| Có thể tiếp tục khi nguồn thay đổi | Có | Duyệt dữ liệu snapshot |
| Chi phí tạo snapshot | Không có chi phí sao chép toàn map | Cần chi phí tạo và lưu snapshot |

Ví dụ về snapshot do ứng dụng tự tạo:

~~~java
import java.util.AbstractMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collectors;

ConcurrentHashMap<String, Integer> source =
        new ConcurrentHashMap<>();

source.put("A", 1);
source.put("B", 2);

List<Map.Entry<String, Integer>> snapshot =
        source.entrySet().stream()
                .map(entry -> new AbstractMap.SimpleImmutableEntry<>(
                        entry.getKey(),
                        entry.getValue()
                ))
                .collect(Collectors.toList());
~~~

Đoạn trên minh họa ý tưởng tạo danh sách các cặp key/value được sao chép để duyệt độc lập sau đó, sử dụng API có từ Java 11. Đây là **snapshot nông**: cặp key/value được tạo lại, nhưng object được lưu làm value không được sao chép sâu.

Lưu ý: việc tạo snapshot từ một ConcurrentHashMap đang được cập nhật cũng không tự động bảo đảm danh sách chụp tương ứng với một thời điểm nguyên tử duy nhất. Các entry có thể được đọc tại những thời điểm khác nhau. Nếu nghiệp vụ cần snapshot nhất quán toàn map, cần phối hợp cập nhật và chụp dữ liệu bằng một cơ chế đồng bộ hoặc phiên bản dữ liệu phù hợp.

## 6. Không phải fail-fast iterator

Iterator fail-fast thường được dùng bởi các collection như **ArrayList** và **HashMap** trong cách sử dụng thông thường. Nếu collection bị sửa đổi cấu trúc từ bên ngoài iterator, iterator có thể ném **ConcurrentModificationException**.

ConcurrentHashMap được thiết kế cho cập nhật đồng thời, vì vậy iterator của nó không dùng chính sách fail-fast đó.

~~~java
Map<Integer, String> ordinaryMap = new HashMap<>();
ordinaryMap.put(1, "A");
ordinaryMap.put(2, "B");

Iterator<Integer> failFast = ordinaryMap.keySet().iterator();

ordinaryMap.put(3, "C");

// Với HashMap, lần thao tác iterator tiếp theo có thể ném
// ConcurrentModificationException.
~~~

So sánh:

| Đặc điểm | Iterator fail-fast | ConcurrentHashMap iterator |
|---|---|---|
| Chính sách khi nguồn bị sửa đổi cấu trúc | Có thể ném ConcurrentModificationException | Không ném ngoại lệ này chỉ vì cập nhật đồng thời |
| Có thể tiếp tục trong khi map thay đổi | Không được dựa vào điều đó | Có |
| Có đảm bảo thấy mọi cập nhật | Không áp dụng | Không |
| Có phải snapshot | Không | Không |
| Mục đích | Phát hiện lỗi sửa collection không đúng cách | Hỗ trợ duyệt trong môi trường cập nhật đồng thời |

Fail-fast là cơ chế phát hiện lỗi best-effort, không phải khóa đồng bộ. Weakly consistent là một hợp đồng duyệt khác, không phải một phiên bản fail-fast “ít nghiêm ngặt hơn”.

## 7. Visibility và happens-before theo từng key

Ngoài khả năng duyệt đồng thời, ConcurrentHashMap còn có bảo đảm về tính hiển thị bộ nhớ (memory consistency).

Theo hợp đồng của ConcurrentMap, hành động trong một thread trước khi đặt một object làm key hoặc value vào map có quan hệ **happens-before** với hành động truy cập hoặc gỡ object đó ở thread khác sau khi object được tìm thấy qua map.

Với ConcurrentHashMap, một thao tác cập nhật cho một key có quan hệ happens-before với thao tác truy xuất không-null cho cùng key nếu thao tác truy xuất đó báo về giá trị đã được cập nhật.

Ví dụ:

~~~java
final class Configuration {
    final String endpoint;
    final int timeoutSeconds;

    Configuration(String endpoint, int timeoutSeconds) {
        this.endpoint = endpoint;
        this.timeoutSeconds = timeoutSeconds;
    }
}

ConcurrentHashMap<String, Configuration> configs =
        new ConcurrentHashMap<>();

// Thread ghi:
Configuration config =
        new Configuration("https://service.example", 10);

configs.put("service", config);

// Thread đọc:
Configuration found = configs.get("service");

if (found != null) {
    System.out.println(found.endpoint);
    System.out.println(found.timeoutSeconds);
}
~~~

Nếu thread đọc nhận được object từ **get()**, các thao tác khởi tạo xảy ra trước khi object được đưa vào map được công bố an toàn qua cơ chế đồng bộ của ConcurrentMap.

Tuy nhiên, bảo đảm này không biến mọi object được lưu trong map thành object an toàn khi thay đổi sau khi công bố. Nếu một thread tiếp tục sửa các trường mutable của object trong khi thread khác đọc chúng, cần dùng **volatile**, kiểu dữ liệu atomic, khóa hoặc thiết kế immutable phù hợp.

Cũng cần phân biệt bảo đảm của một lần truy xuất theo key với tính nhất quán của toàn bộ lượt duyệt. Iterator weakly consistent không tạo một giao dịch đọc nguyên tử trên tất cả các mapping. Không suy luận rằng mọi entry được trả về đều thuộc cùng một phiên bản toàn map.

## 8. ConcurrentHashMap không cho phép key hoặc value null

**ConcurrentHashMap** không cho phép **null** làm key hoặc value:

~~~java
ConcurrentHashMap<String, String> map =
        new ConcurrentHashMap<>();

map.put(null, "value"); // Ném NullPointerException
map.put("key", null);   // Ném NullPointerException
~~~

Quy tắc này quan trọng khi diễn giải kết quả truy xuất. Với ConcurrentHashMap, **get(key) == null** biểu thị không có mapping cho key đó tại thời điểm truy xuất; nó không phải một value null được lưu hợp lệ.

Các iterator của **keySet()**, **values()** và **entrySet()** vì thế không trả về key hoặc value null từ mapping hợp lệ.

Nếu ứng dụng cần biểu diễn “không có giá trị” như một trạng thái dữ liệu, hãy dùng một đối tượng sentinel, **Optional** ở tầng API phù hợp, hoặc một kiểu dữ liệu biểu diễn trạng thái rõ ràng. Không dùng null làm value trong ConcurrentHashMap.

## 9. Iterator của ConcurrentHashMap và việc chia sẻ giữa các thread

Map hỗ trợ thao tác đồng thời, nhưng điều đó không có nghĩa nên chia sẻ cùng một đối tượng iterator cho nhiều thread cùng gọi **hasNext()** và **next()**.

Iterator được thiết kế để một thread sử dụng tại một thời điểm. Nếu nhiều thread cùng gọi phương thức trên một iterator, trạng thái tiến duyệt sẽ bị tranh chấp và kết quả không còn được định nghĩa theo cách sử dụng thông thường.

Nếu cần nhiều thread cùng duyệt, hãy tạo iterator riêng cho từng thread:

~~~java
Iterator<Integer> first = map.keySet().iterator();
Iterator<Integer> second = map.keySet().iterator();
~~~

Hai iterator có cursor riêng và cùng quan sát map. Vì map có thể thay đổi trong lúc mỗi lượt duyệt diễn ra, hai iterator không nhất thiết trả về cùng một tập phần tử.

Nếu yêu cầu là chia công việc để xử lý song song, hãy cân nhắc **ConcurrentHashMap.forEach()**, các bulk operation hoặc **Spliterator** và **Stream** phù hợp. Các API này cũng có hợp đồng nhất quán riêng; không mặc định rằng chúng tạo snapshot nguyên tử.

## 10. Khi nào weakly consistent iterator phù hợp?

Weakly consistent iterator hữu ích khi ứng dụng cần duyệt dữ liệu trong lúc các luồng khác vẫn cập nhật map và có thể chấp nhận kết quả không phản ánh chính xác một thời điểm duy nhất.

Ví dụ phù hợp:

- Hiển thị danh sách trạng thái dịch vụ trong dashboard, nơi lần làm mới tiếp theo sẽ cập nhật lại.
- Duyệt các phiên làm việc đang hoạt động để thực hiện tác vụ bảo trì có thể lặp lại.
- Tạo báo cáo gần thời gian thực, chấp nhận dữ liệu có thể thay đổi trong khi thu thập.
- Duyệt registry các handler khi hệ thống vẫn đăng ký hoặc hủy đăng ký handler.

Ví dụ không phù hợp nếu không có cơ chế bổ sung:

- Tính tổng tài khoản cần khớp chính xác với một thời điểm giao dịch duy nhất.
- Tạo bản sao lưu đòi hỏi mọi mapping thuộc cùng một phiên bản nhất quán.
- Kiểm tra một bất biến toàn map mà kết quả sai lệch dù chỉ một mapping cũng gây lỗi nghiệp vụ.
- Xử lý từng sự kiện cập nhật mà không được bỏ sót bất kỳ thay đổi nào.

Với các yêu cầu cần tính nhất quán mạnh hơn, hãy thiết kế snapshot hoặc giao thức đồng bộ ở cấp ứng dụng. Đừng cố suy ra trạng thái nguyên tử từ một lượt duyệt weakly consistent.

## 11. Kiểm thử không giả định iterator phải thấy mọi thay đổi

Kiểm thử cho ConcurrentHashMap cần xác nhận các bảo đảm mà API thực sự cung cấp. Không nên yêu cầu iterator luôn nhìn thấy mapping mới hoặc luôn bỏ qua mapping đã bị xóa sau khi iterator được tạo.

Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.Test;

class ConcurrentHashMapIteratorTest {

    @Test
    void iteratorCanContinueAfterMapChanges() {
        ConcurrentHashMap<Integer, String> map =
                new ConcurrentHashMap<>();

        map.put(1, "A");
        map.put(2, "B");
        map.put(3, "C");

        Iterator<Map.Entry<Integer, String>> iterator =
                map.entrySet().iterator();

        map.put(4, "D");
        map.remove(2);
        map.put(3, "C-updated");

        List<Integer> observedKeys = new ArrayList<>();

        assertDoesNotThrow(() -> {
            while (iterator.hasNext()) {
                observedKeys.add(iterator.next().getKey());
            }
        });

        assertTrue(map.containsKey(1));
        assertFalse(map.containsKey(2));
        assertEquals("D", map.get(4));

        // Không khẳng định observedKeys phải chứa hoặc bỏ một key
        // được thay đổi sau thời điểm iterator được tạo.
    }

    @Test
    void stableMapCanBeTraversedNormally() {
        ConcurrentHashMap<String, Integer> map =
                new ConcurrentHashMap<>();

        map.put("A", 1);
        map.put("B", 2);
        map.put("C", 3);

        List<String> keys = new ArrayList<>();
        map.keySet().forEach(keys::add);

        assertEquals(3, keys.size());
        assertTrue(keys.containsAll(List.of("A", "B", "C")));
    }

    @Test
    void concurrentHashMapRejectsNullKeysAndValues() {
        ConcurrentHashMap<String, String> map =
                new ConcurrentHashMap<>();

        assertThrows(NullPointerException.class,
                () -> map.put(null, "value"));

        assertThrows(NullPointerException.class,
                () -> map.put("key", null));
    }

    @Test
    void independentIteratorsHaveIndependentTraversalState() {
        ConcurrentHashMap<Integer, String> map =
                new ConcurrentHashMap<>();

        map.put(1, "A");
        map.put(2, "B");

        Iterator<Integer> first = map.keySet().iterator();
        Iterator<Integer> second = map.keySet().iterator();

        assertNotSame(first, second);
        assertTrue(first.hasNext());
        assertTrue(second.hasNext());

        first.next();

        // Tiến iterator thứ nhất không tiêu thụ phần tử của iterator thứ hai.
        assertTrue(second.hasNext());
    }
}
~~~

Kiểm thử đầu tiên tạo iterator rồi thay đổi map. Nó xác nhận lượt duyệt có thể tiếp tục mà không yêu cầu một kết quả cụ thể cho các mapping thay đổi. Các assertion về map kiểm tra trạng thái sau những cập nhật tuần tự đã hoàn tất, không suy luận trạng thái đó từ iterator.

Kiểm thử thứ hai chạy trên map ổn định, nên có thể xác nhận đủ các key hiện có được duyệt. Kiểm thử thứ ba xác nhận quy tắc không nhận null. Kiểm thử cuối cùng xác nhận hai lời gọi **iterator()** tạo hai đối tượng duyệt độc lập.

Nếu viết kiểm thử có nhiều thread thực sự chạy đồng thời, hãy dùng **CountDownLatch**, **CyclicBarrier** hoặc công cụ đồng bộ tương đương để điều khiển điểm bắt đầu. Dù có điều khiển thứ tự, vẫn không nên khẳng định iterator phải quan sát một cập nhật cụ thể nếu hợp đồng không bảo đảm điều đó.

## 12. Những hiểu nhầm thường gặp

- **“Weakly consistent nghĩa là iterator luôn thấy cập nhật mới nhất.”** Sai. Nó có thể thấy một số cập nhật sau khi tạo nhưng không bảo đảm thấy tất cả.
- **“Iterator là snapshot.”** Sai. Iterator không sao chép toàn map và không đại diện cho một trạng thái nguyên tử duy nhất.
- **“ConcurrentHashMap iterator có thể ném ConcurrentModificationException khi có update.”** Không. Cập nhật đồng thời không khiến iterator này ném ngoại lệ fail-fast đó.
- **“Không ném ngoại lệ nghĩa là lượt duyệt chính xác tuyệt đối.”** Sai. Kết quả có thể phản ánh trạng thái ở những thời điểm khác nhau.
- **“Map thread-safe nên object làm value cũng thread-safe.”** Sai. Map bảo vệ thao tác mapping; trạng thái mutable bên trong value cần cơ chế an toàn riêng.
- **“Có thể dùng chung một iterator cho nhiều thread.”** Không nên. Mỗi iterator được thiết kế để một thread sử dụng tại một thời điểm.
- **“Kết quả iterator có thể dùng làm nhật ký đầy đủ mọi thay đổi.”** Sai. Weakly consistent iterator không đảm bảo quan sát từng sự kiện cập nhật.
- **“ConcurrentHashMap cho phép null giống HashMap.”** Sai. ConcurrentHashMap không chấp nhận null key hoặc null value.

## 13. Checklist khi sử dụng ConcurrentHashMap iterator

1. Ứng dụng có chấp nhận kết quả duyệt phản ánh trạng thái ở những thời điểm khác nhau không?
2. Có đang giả định iterator phải nhìn thấy mọi mapping được thêm sau khi tạo không?
3. Có đang giả định mapping bị xóa sau khi tạo iterator chắc chắn biến mất khỏi lượt duyệt không?
4. Có nhầm iterator weakly consistent với snapshot không?
5. Có nhầm việc không ném ConcurrentModificationException với bảo đảm nhất quán toàn map không?
6. Nếu cần dữ liệu tại một thời điểm chính xác, đã thiết kế snapshot hoặc đồng bộ hóa phù hợp chưa?
7. Nếu value là object mutable, các cập nhật bên trong object có cơ chế visibility và đồng bộ riêng chưa?
8. Mỗi iterator có được một thread sử dụng tại một thời điểm không?
9. Có đang dựa vào null làm key hoặc value không?
10. Kiểm thử có tránh khẳng định những mapping thay đổi phải xuất hiện hoặc biến mất trong iterator không?

## Tự đánh giá

1. Iterator của ConcurrentHashMap có tính chất nhất quán nào?
2. Vì sao iterator có thể quan sát một số thay đổi xảy ra sau khi được tạo?
3. Vì sao không thể coi kết quả một lượt duyệt là snapshot nguyên tử của toàn map?
4. Iterator của ConcurrentHashMap có ném ConcurrentModificationException khi map được cập nhật đồng thời không?
5. Nếu mapping được thêm sau khi iterator được tạo, chương trình có thể khẳng định iterator sẽ trả về mapping đó không?
6. Bảo đảm happens-before theo từng key có ý nghĩa gì khi một object được đưa vào map rồi được thread khác truy xuất?
7. Vì sao ConcurrentHashMap không tự làm các trường mutable bên trong value an toàn khi truy cập nhiều thread?
8. Vì sao không nên chia sẻ một iterator cho nhiều thread cùng gọi next()?
9. Khi nghiệp vụ cần một trạng thái toàn map tại một thời điểm chính xác, cần bổ sung cơ chế nào?
10. Vì sao iterator weakly consistent không phù hợp làm nhật ký đầy đủ các sự kiện cập nhật?

**Gợi ý trả lời:** Iterator của ConcurrentHashMap là weakly consistent: nó phản ánh trạng thái map tại một thời điểm nào đó ở hoặc sau khi được tạo, có thể thấy một số cập nhật sau đó nhưng không bảo đảm thấy tất cả. Nó không tạo snapshot nguyên tử và không ném ConcurrentModificationException chỉ vì map được cập nhật đồng thời. Một mapping mới có thể được quan sát hoặc không. Bảo đảm happens-before theo key giúp công bố an toàn các hành động xảy ra trước khi đưa object vào map cho một lần truy xuất không-null báo về mapping đó; các thay đổi mutable sau khi công bố vẫn cần đồng bộ riêng. Mỗi iterator chỉ nên được một thread sử dụng tại một thời điểm. Nếu cần snapshot toàn map hoặc nhật ký đầy đủ, phải thiết kế cơ chế chụp dữ liệu, đồng bộ hoặc ghi nhận sự kiện riêng.
