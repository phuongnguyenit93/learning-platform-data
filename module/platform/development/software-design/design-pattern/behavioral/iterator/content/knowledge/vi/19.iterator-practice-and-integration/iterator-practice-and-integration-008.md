# So sánh duyệt có khóa, duyệt ảnh chụp và duyệt nhất quán yếu

Khi nhiều luồng cùng đọc và cập nhật một collection, cách iterator nhìn thấy dữ liệu phụ thuộc vào cơ chế đồng bộ và hợp đồng của collection. Ba cách thường gặp là giữ khóa trong suốt lượt duyệt, duyệt một ảnh chụp tại một thời điểm xác định, và dùng iterator nhất quán yếu của collection đồng thời. Mỗi cách đưa ra một bảo đảm khác nhau về dữ liệu được nhìn thấy, thời gian giữ khóa và chi phí cập nhật.

Mục tiêu của người dùng mẫu Iterator là xử lý các phần tử tuần tự mà không phụ thuộc cấu trúc lưu trữ. Tuy nhiên, khi tích hợp vào chương trình đa luồng, chỉ biết gọi `hasNext()` và `next()` là chưa đủ: cần hiểu iterator có thể nhìn thấy những thay đổi nào, và chọn cách duyệt phù hợp với yêu cầu nghiệp vụ.

## 1. Duyệt có khóa: giữ collection ổn định trong lúc duyệt

Với `Collections.synchronizedList`, các phương thức của wrapper được đồng bộ hóa. Tuy nhiên, iterator trả về vẫn cần được bảo vệ trong suốt quá trình duyệt. Tài liệu Java yêu cầu người gọi tự đồng bộ trên chính danh sách wrapper khi dùng iterator, `Spliterator` hoặc `Stream` của nó.

```java
List<String> items = Collections.synchronizedList(
    new ArrayList<>(Arrays.asList("An", "Bình", "Chi"))
);

List<String> result = new ArrayList<>();
synchronized (items) {
    Iterator<String> iterator = items.iterator();
    while (iterator.hasNext()) {
        result.add(iterator.next());
    }
}
```

Khóa được giữ từ trước khi tạo iterator cho đến khi kết thúc lượt duyệt. Một luồng khác gọi `items.add(...)` hoặc `items.remove(...)` qua wrapper sẽ phải chờ lấy cùng khóa. Vì vậy, trong vùng đồng bộ, cấu trúc danh sách không bị thay đổi bởi những thao tác tuân thủ cùng cơ chế khóa.

Điều kiện quan trọng là tất cả luồng phải dùng cùng wrapper và cùng quy tắc khóa. Không giữ tham chiếu tới danh sách nền để sửa trực tiếp, và không khóa một đối tượng khác với `items`. Nếu một luồng sửa cấu trúc danh sách mà không lấy khóa này, bảo đảm của lượt duyệt không còn hiệu lực.

Khóa giúp lượt duyệt thấy một trạng thái ổn định trong vùng tới hạn, nhưng có thể làm luồng ghi phải chờ lâu. Hãy giữ phần công việc bên trong vùng khóa ngắn gọn. Tránh gọi mã bên ngoài, callback, thao tác I/O hoặc xử lý tốn thời gian khi đang giữ khóa; những thao tác này có thể kéo dài thời gian chờ hoặc tạo nguy cơ deadlock.

## 2. Duyệt ảnh chụp: tách thời điểm lấy dữ liệu khỏi thời điểm xử lý

Có hai cách thường gặp để duyệt ảnh chụp.

**Tạo bản sao dưới khóa.** Với một danh sách được bảo vệ bằng monitor, sao chép nội dung trong vùng đồng bộ rồi duyệt bản sao sau khi thả khóa:

```java
List<String> snapshot;
synchronized (items) {
    snapshot = new ArrayList<>(items);
}

for (String item : snapshot) {
    process(item);
}
```

Bản sao có trạng thái cấu trúc được lấy tại thời điểm sao chép. Luồng khác có thể tiếp tục cập nhật danh sách gốc trong khi chương trình xử lý bản sao. Cách này giảm thời gian giữ khóa, đổi lại phải cấp phát và sao chép O(n) phần tử. Đây là bản sao nông (shallow copy): các tham chiếu phần tử được sao chép, nhưng đối tượng mà chúng trỏ tới không được nhân bản. Nếu phần tử là đối tượng mutable, thay đổi trạng thái bên trong đối tượng vẫn có thể được luồng khác nhìn thấy; muốn ảnh chụp sâu cần thiết kế sao chép đối tượng phù hợp.

**Dùng snapshot iterator có sẵn.** `CopyOnWriteArrayList` tạo iterator gắn với mảng nội bộ tại thời điểm iterator được tạo:

```java
CopyOnWriteArrayList<String> items =
    new CopyOnWriteArrayList<>(Arrays.asList("An", "Bình"));

Iterator<String> iterator = items.iterator();
items.add("Chi");
items.remove("An");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Iterator cũ vẫn duyệt `"An"` và `"Bình"`; iterator mới sẽ thấy `"Bình"` và `"Chi"`. Iterator của `CopyOnWriteArrayList` không hỗ trợ `remove()`, `set()` hoặc `add()` qua iterator. Các thao tác ghi trên danh sách tạo mảng mới, nên cách này phù hợp khi đọc và duyệt thường xuyên, còn cập nhật tương đối ít. Nếu ghi thường xuyên trên danh sách lớn, chi phí sao chép mảng cho mỗi lần sửa có thể cao.

## 3. Duyệt nhất quán yếu: tiếp tục khi collection thay đổi

Các collection đồng thời như `ConcurrentHashMap` cung cấp iterator nhất quán yếu (weakly consistent). Iterator có thể tiếp tục duyệt trong khi luồng khác cập nhật collection và không ném `ConcurrentModificationException` chỉ vì các cập nhật đó. Iterator có thể phản ánh một số thay đổi xảy ra sau khi được tạo, nhưng không cung cấp ảnh chụp cố định của toàn bộ collection.

Ví dụ với map:

```java
ConcurrentHashMap<Integer, String> map = new ConcurrentHashMap<>();
map.put(1, "mot");
map.put(2, "hai");

Iterator<Map.Entry<Integer, String>> iterator =
    map.entrySet().iterator();

map.remove(2);
map.put(3, "ba");

while (iterator.hasNext()) {
    Map.Entry<Integer, String> entry = iterator.next();
    process(entry.getKey(), entry.getValue());
}
```

Lượt duyệt có thể thấy hoặc không thấy ánh xạ mới với khóa `3`; nó cũng có thể đã quan sát ánh xạ khóa `2` trước khi thao tác xóa xảy ra. Không nên giả định thứ tự, số lượng phần tử hoặc tập khóa chính xác mà iterator sẽ trả về. Hãy dùng cách này khi ứng dụng chấp nhận quan sát gần đúng theo hợp đồng của collection và cần tránh khóa toàn bộ lượt duyệt.

Nhất quán yếu không có nghĩa là iterator được chia sẻ an toàn giữa nhiều luồng. Thông thường, một luồng nên sở hữu và gọi `hasNext()`/`next()` trên iterator; các luồng khác có thể cập nhật collection thông qua API đồng thời của nó. Tính an toàn của `ConcurrentHashMap` không tự động làm cho mọi iterator trở thành đối tượng có thể gọi đồng thời từ nhiều luồng.

## 4. So sánh ba chiến lược

| Tiêu chí | Duyệt có khóa | Duyệt ảnh chụp | Duyệt nhất quán yếu |
| --- | --- | --- | --- |
| Dữ liệu được nhìn thấy | Trạng thái ổn định trong vùng khóa nếu mọi luồng tuân thủ cùng khóa | Trạng thái tại thời điểm tạo bản sao hoặc iterator | Có thể phản ánh một phần thay đổi trong lúc duyệt |
| Cập nhật trong lúc duyệt | Luồng ghi phải chờ khóa | Luồng ghi tiếp tục trên collection gốc | Luồng ghi tiếp tục qua API đồng thời |
| Ngoại lệ do sửa đổi | Tránh sửa cấu trúc ngoài khóa; iterator thường có thể fail-fast nếu vi phạm | Snapshot iterator không bị thay đổi cấu trúc gốc làm mất ảnh chụp | Iterator được thiết kế để tiếp tục khi cập nhật đồng thời |
| Chi phí chính | Chờ khóa và thời gian giữ khóa | Cấp phát/sao chép dữ liệu; CopyOnWrite sao chép mảng khi ghi | Cấu trúc đồng thời có chi phí phối hợp riêng; không khóa toàn bộ lượt duyệt |
| Phù hợp khi | Cần thao tác trên một trạng thái ổn định và cập nhật có thể chờ | Cần xử lý ổn định ngoài vùng khóa, đọc nhiều và ghi ít | Cần tiếp tục duyệt trong lúc cập nhật và chấp nhận không có snapshot |

Không có chiến lược nào luôn tốt nhất. Quyết định phụ thuộc vào việc nghiệp vụ cần thấy một trạng thái nhất quán tại một thời điểm hay chỉ cần xử lý những phần tử mà iterator quan sát được theo hợp đồng của collection.

## 5. Kiểm thử duyệt có khóa bằng thứ tự thao tác xác định

Kiểm thử sau giữ khóa trên wrapper trong lúc duyệt. Luồng ghi báo đã bắt đầu trước khi gọi `add`; vì `add` của `synchronizedList` dùng cùng monitor, thao tác ghi chỉ có thể hoàn tất sau khi lượt duyệt thả khóa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class LockedIterationTest {
    @Test
    void writerUpdatesAfterLockedTraversalCompletes() throws Exception {
        List<String> items = Collections.synchronizedList(
            new ArrayList<>(Arrays.asList("An", "Bình"))
        );
        CountDownLatch writerStarted = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        List<String> observed = new ArrayList<>();

        try {
            Future<?> update;
            synchronized (items) {
                update = executor.submit(() -> {
                    writerStarted.countDown();
                    items.add("Chi");
                });

                assertTrue(writerStarted.await(5, TimeUnit.SECONDS));
                for (String item : items) {
                    observed.add(item);
                }
            }

            update.get(5, TimeUnit.SECONDS);
            assertEquals(Arrays.asList("An", "Bình"), observed);
            assertEquals(Arrays.asList("An", "Bình", "Chi"), items);
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Assertion trên xác nhận lượt duyệt đã đọc trạng thái trước khi thao tác ghi có thể hoàn tất, còn danh sách gốc có phần tử mới sau khi `Future` hoàn tất. Không dùng `Thread.sleep()` để đoán lúc nào writer chạy. Trong mã thực tế, mọi thao tác đọc hoặc ghi cần phối hợp trên danh sách phải tuân theo cùng quy tắc khóa.

## 6. Kiểm thử snapshot iterator

Với `CopyOnWriteArrayList`, có thể kiểm tra đầy đủ kết quả vì hợp đồng snapshot xác định chính xác nội dung iterator cũ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class SnapshotIterationTest {
    @Test
    void oldIteratorSeesTheArrayFromItsCreationTime() {
        CopyOnWriteArrayList<String> items =
            new CopyOnWriteArrayList<>(Arrays.asList("An", "Bình"));
        Iterator<String> oldIterator = items.iterator();

        items.add("Chi");
        items.remove("An");

        List<String> observed = new ArrayList<>();
        oldIterator.forEachRemaining(observed::add);

        assertEquals(Arrays.asList("An", "Bình"), observed);
        assertEquals(Arrays.asList("Bình", "Chi"), items);
    }
}
```

Nếu kiểm thử này thấy `"Chi"` trong `observed` hoặc không còn `"An"`, có thể iterator đã được tạo sai thời điểm hoặc mã không sử dụng đúng loại collection. Với snapshot tự sao chép từ một danh sách thông thường, hãy bảo vệ thao tác sao chép bằng cùng khóa mà các luồng ghi sử dụng; nếu không, chính thao tác tạo bản sao có thể gặp cập nhật giữa chừng.

## 7. Kiểm thử iterator nhất quán yếu mà không giả định kết quả chính xác

Với `ConcurrentHashMap`, hãy xác nhận iterator vẫn duyệt được sau khi map được cập nhật, đồng thời chỉ kiểm tra các ánh xạ thuộc những giá trị hợp lệ. Không so sánh toàn bộ danh sách quan sát với một thứ tự cố định:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.Test;

class WeaklyConsistentIterationTest {
    @Test
    void iteratorContinuesAcrossMapUpdates() {
        ConcurrentHashMap<Integer, String> map = new ConcurrentHashMap<>();
        map.put(1, "mot");
        map.put(2, "hai");

        Iterator<Map.Entry<Integer, String>> iterator =
            map.entrySet().iterator();
        List<Map.Entry<Integer, String>> observed = new ArrayList<>();

        observed.add(iterator.next());
        map.remove(2);
        map.put(3, "ba");

        while (iterator.hasNext()) {
            observed.add(iterator.next());
        }

        assertTrue(observed.stream().allMatch(entry ->
            (Integer.valueOf(1).equals(entry.getKey()) && "mot".equals(entry.getValue()))
                || (Integer.valueOf(2).equals(entry.getKey()) && "hai".equals(entry.getValue()))
                || (Integer.valueOf(3).equals(entry.getKey()) && "ba".equals(entry.getValue()))
        ));
        assertFalse(map.containsKey(2));
        assertTrue("ba".equals(map.get(3)));
    }
}
```

Kiểm thử này cập nhật map sau khi iterator được tạo và đã trả về một phần tử. Iterator có thể thấy hoặc không thấy thay đổi, nên assertion chỉ kiểm tra các ánh xạ quan sát được là hợp lệ và trạng thái cuối của map là đúng. Để kiểm tra phối hợp giữa hai luồng thật sự, có thể chuyển hai thao tác `remove`/`put` sang `ExecutorService` và chờ `Future.get()` trước khi tiếp tục duyệt; vẫn giữ nguyên nguyên tắc không khẳng định iterator phải thấy khóa nào hoặc phải trả về bao nhiêu phần tử.

## 8. Chọn chiến lược trong một tình huống tích hợp

Giả sử một dịch vụ xử lý danh sách công việc đang chờ. Người dùng yêu cầu xuất báo cáo tất cả công việc thuộc một thời điểm nhất định, trong khi các luồng khác tiếp tục thêm và xóa công việc.

- Nếu báo cáo bắt buộc phản ánh đúng trạng thái tại lúc bắt đầu, hãy lấy snapshot được bảo vệ bằng khóa hoặc dùng collection snapshot phù hợp. Sau đó xử lý báo cáo ngoài khóa.
- Nếu báo cáo cần duyệt trực tiếp một danh sách dùng chung và việc ghi có thể chờ trong thời gian ngắn, có thể khóa trong suốt lượt duyệt. Cần giới hạn công việc trong vùng khóa.
- Nếu đây là màn hình giám sát chỉ cần hiển thị các mục quan sát được trong lúc cập nhật, một collection có iterator nhất quán yếu có thể phù hợp. Giao diện cần chấp nhận dữ liệu thay đổi giữa các lần làm mới.

Trước khi triển khai, xác định rõ “nhất quán” có nghĩa gì với người dùng: cùng một ảnh chụp, trạng thái ổn định trong vùng khóa, hay một lượt duyệt có thể phản ánh thay đổi. Sau đó chọn collection và iterator có hợp đồng tương ứng. Không nên dựa vào kết quả tình cờ quan sát được trong một lần chạy để suy ra bảo đảm của API.

## Ghi nhớ

- Duyệt có khóa bảo vệ cấu trúc collection trong lượt duyệt khi mọi luồng cùng tuân thủ một khóa; đổi lại, luồng ghi có thể phải chờ.
- Snapshot iterator hoặc bản sao được tạo dưới khóa cho phép xử lý dữ liệu sau khi thả khóa; bản sao thông thường là bản sao nông.
- `CopyOnWriteArrayList` phù hợp với đọc nhiều, ghi ít; iterator cũ giữ ảnh chụp tại lúc tạo.
- Iterator nhất quán yếu như `ConcurrentHashMap` có thể tiếp tục khi cập nhật, nhưng không bảo đảm một tập phần tử hoặc thứ tự cố định.
- Kiểm thử phải khẳng định đúng hợp đồng của chiến lược đang dùng; không dùng `sleep()` hoặc lịch chạy ngẫu nhiên làm điều kiện kiểm thử.
