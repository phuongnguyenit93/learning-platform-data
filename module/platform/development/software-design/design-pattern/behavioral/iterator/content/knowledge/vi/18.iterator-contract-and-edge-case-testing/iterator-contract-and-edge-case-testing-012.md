# Kiểm thử ảnh chụp và nhất quán yếu theo bảo đảm thay vì lịch chạy ngẫu nhiên

Khi một collection thay đổi trong lúc iterator đang hoạt động, kết quả duyệt phụ thuộc vào hợp đồng của collection cụ thể. Có iterator giữ ảnh chụp tại thời điểm được tạo, có iterator cho phép cập nhật đồng thời và phản ánh một phần thay đổi, còn iterator fail-fast có thể phát hiện thay đổi cấu trúc ngoài iterator. Vì vậy, một bài kiểm thử tốt phải bắt đầu từ bảo đảm được tài liệu hóa của kiểu collection, rồi kiểm tra đúng bảo đảm đó.

Không nên viết kiểm thử đồng thời bằng cách tạo một cuộc đua giữa hai luồng rồi mong đợi một thứ tự phần tử hoặc một số lượng kết quả cố định. Lịch chạy của hệ điều hành và máy ảo có thể thay đổi giữa các lần chạy. Hãy điều khiển những mốc cần thiết bằng latch hoặc future, đồng thời chỉ khẳng định những gì hợp đồng thực sự bảo đảm.

## 1. Ba kiểu hành vi cần phân biệt

### Iterator fail-fast

Các collection thông thường như `ArrayList` và `LinkedList` có iterator fail-fast. Nếu cấu trúc collection bị thay đổi ngoài iterator trong lúc duyệt, iterator có thể ném `ConcurrentModificationException`. Cơ chế này giúp phát hiện một số lỗi sử dụng collection, nhưng chỉ là nỗ lực tối đa (best effort). Chương trình không được dựa vào việc mọi thay đổi đồng thời đều chắc chắn làm phát sinh ngoại lệ.

Vì thế, không viết kiểm thử kiểu “cứ sửa collection trong luồng khác thì chắc chắn phải nhận `ConcurrentModificationException`”. Kết quả có thể phụ thuộc thời điểm iterator kiểm tra trạng thái sửa đổi. Nếu cần kiểm tra cách sửa phần tử trong cùng luồng, hãy dùng `Iterator.remove()` hoặc `ListIterator` theo hợp đồng của chúng.

### Iterator ảnh chụp (snapshot)

`CopyOnWriteArrayList` cung cấp iterator duyệt ảnh chụp của mảng nội bộ tại thời điểm iterator được tạo. Các thay đổi sau đó trên danh sách không làm thay đổi những phần tử mà iterator đó nhìn thấy. Một iterator mới được tạo sau thay đổi sẽ nhìn thấy trạng thái mới. Iterator ảnh chụp không ném `ConcurrentModificationException` do các thay đổi ấy; thao tác `remove()` trên iterator không được hỗ trợ và ném `UnsupportedOperationException`.

Đây là bảo đảm mạnh và có thể kiểm thử bằng thứ tự thao tác xác định: tạo iterator, thay đổi danh sách, rồi đọc iterator cũ. Không cần tạo luồng chạy đua hoặc dùng `Thread.sleep()`.

### Iterator nhất quán yếu (weakly consistent)

Một số collection đồng thời, chẳng hạn `ConcurrentHashMap`, cung cấp iterator nhất quán yếu. Iterator có thể được sử dụng trong khi collection được cập nhật; nó không ném `ConcurrentModificationException` chỉ vì những cập nhật đó. Nó có thể phản ánh một số thay đổi xảy ra sau khi iterator được tạo, nhưng không hứa tạo ra ảnh chụp cố định như `CopyOnWriteArrayList`.

Do đó, trong khi duyệt một `ConcurrentHashMap`, không nên khẳng định iterator phải thấy mọi khóa mới, phải bỏ qua mọi khóa đã xóa, phải trả về đúng một tập khóa cụ thể hoặc phải theo một thứ tự nhất định. Hãy kiểm tra những bảo đảm thực sự cần thiết, ví dụ iterator tiếp tục hoạt động mà không có `ConcurrentModificationException`, các ánh xạ được trả về thuộc miền dữ liệu hợp lệ và trạng thái cuối cùng của map phản ánh các thao tác cập nhật đã hoàn tất.

“Nhất quán yếu” không có nghĩa là kết quả tùy ý hoặc dữ liệu bị hỏng. Nó có nghĩa là iterator không cung cấp một ảnh chụp nguyên tử của toàn bộ collection; mức độ nhìn thấy thay đổi được xác định bởi hợp đồng của từng collection. Cũng cần đọc tài liệu của kiểu cụ thể thay vì suy rộng hành vi của `ConcurrentHashMap` sang mọi collection đồng thời.

| Kiểu iterator | Điều có thể khẳng định trong kiểm thử | Điều không nên khẳng định |
| --- | --- | --- |
| Fail-fast (`ArrayList`, `LinkedList`) | Dùng API sửa đổi qua iterator để giữ iterator hợp lệ; `ConcurrentModificationException` là tín hiệu phát hiện lỗi | Mọi sửa đổi ngoài iterator luôn phải làm ném ngoại lệ |
| Snapshot (`CopyOnWriteArrayList`) | Iterator cũ duyệt đúng trạng thái tại lúc tạo; iterator mới thấy trạng thái mới | Iterator cũ phải thấy các phần tử thêm sau khi nó được tạo |
| Weakly consistent (`ConcurrentHashMap`) | Có thể tiếp tục duyệt trong lúc cập nhật; không ném `ConcurrentModificationException` do cập nhật đồng thời | Tập phần tử, số lượng và thứ tự phải giống một ảnh chụp cụ thể |

## 2. Kiểm thử iterator ảnh chụp của `CopyOnWriteArrayList`

Hãy tạo iterator trước, thay đổi danh sách, rồi so sánh nội dung mà iterator cũ và danh sách hiện tại cung cấp:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class SnapshotIteratorTest {
    @Test
    void iteratorKeepsTheSnapshotTakenAtCreation() {
        CopyOnWriteArrayList<String> items =
            new CopyOnWriteArrayList<>(Arrays.asList("An", "Bình"));

        Iterator<String> oldIterator = items.iterator();

        items.add("Chi");
        items.remove("An");

        List<String> oldView = new ArrayList<>();
        oldIterator.forEachRemaining(oldView::add);

        assertEquals(Arrays.asList("An", "Bình"), oldView);
        assertEquals(Arrays.asList("Bình", "Chi"), items);
    }
}
```

Kiểm thử này có kết quả xác định vì iterator được tạo trước cả hai thay đổi. `oldView` phải chứa đúng hai phần tử của ảnh chụp ban đầu, trong khi `items` chứa trạng thái mới. Nếu tạo iterator sau khi thêm và xóa, iterator mới sẽ duyệt trạng thái mới.

Có thể kiểm tra riêng việc iterator ảnh chụp không hỗ trợ xóa:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;

class SnapshotIteratorRemoveTest {
    @Test
    void removeIsNotSupportedByCopyOnWriteArrayListIterator() {
        CopyOnWriteArrayList<String> items =
            new CopyOnWriteArrayList<>(Arrays.asList("An"));
        Iterator<String> iterator = items.iterator();

        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
    }
}
```

Không dùng `iterator.remove()` trong ví dụ này để thay đổi danh sách. Nếu muốn cập nhật `CopyOnWriteArrayList`, hãy gọi phương thức sửa đổi trên danh sách; iterator đang tồn tại vẫn giữ ảnh chụp cũ.

## 3. Kiểm thử iterator nhất quán yếu của `ConcurrentHashMap`

Với iterator của `ConcurrentHashMap`, một bài kiểm thử có thể tạo iterator, lấy một phần tử, cập nhật map từ một luồng khác trong khi iterator vẫn chưa duyệt xong, rồi tiếp tục duyệt. Các mốc được điều khiển rõ ràng: cập nhật phải hoàn tất trước khi luồng kiểm thử tiếp tục đọc iterator. Như vậy, kiểm thử không phụ thuộc vào `sleep()` hoặc giả định một luồng sẽ chạy nhanh hơn luồng kia.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class WeaklyConsistentIteratorTest {
    @Test
    void iteratorCanContinueAfterMapChangesBetweenNextCalls() throws Exception {
        ConcurrentHashMap<Integer, String> map = new ConcurrentHashMap<>();
        map.put(1, "mot");
        map.put(2, "hai");

        Iterator<Map.Entry<Integer, String>> iterator =
            map.entrySet().iterator();

        List<Map.Entry<Integer, String>> observed = new ArrayList<>();
        observed.add(iterator.next());

        ExecutorService writer = Executors.newSingleThreadExecutor();
        try {
            Future<?> update = writer.submit(() -> {
                map.remove(2);
                map.put(3, "ba");
            });

            update.get(5, TimeUnit.SECONDS);

            while (iterator.hasNext()) {
                observed.add(iterator.next());
            }

            assertTrue(observed.stream().allMatch(entry ->
                (Integer.valueOf(1).equals(entry.getKey())
                    && "mot".equals(entry.getValue()))
                || (Integer.valueOf(2).equals(entry.getKey())
                    && "hai".equals(entry.getValue()))
                || (Integer.valueOf(3).equals(entry.getKey())
                    && "ba".equals(entry.getValue()))
            ));

            assertFalse(map.containsKey(2));
            assertTrue("ba".equals(map.get(3)));
        } finally {
            writer.shutdownNow();
        }
    }
}
```

Trong ví dụ, iterator đã được tạo và trả về một phần tử trước khi luồng `writer` xóa khóa `2` và thêm khóa `3`. Sau khi `Future.get()` hoàn tất, việc duyệt tiếp tục trên iterator đang còn hoạt động. Nếu iterator ném `ConcurrentModificationException`, bài kiểm thử sẽ thất bại ngay tại vòng lặp.

Phần kiểm tra `observed` chỉ xác nhận mỗi ánh xạ được trả về thuộc một trong các ánh xạ hợp lệ đã biết. Khóa `2` có thể đã được iterator nhìn thấy trước khi bị xóa; khóa `3` có thể được nhìn thấy hoặc không, tùy cách iterator đi qua cấu trúc nội bộ. Vì thế, bài kiểm thử không so sánh `observed` với một danh sách kỳ vọng cố định, không yêu cầu số phần tử cụ thể và không kiểm tra thứ tự. Các kiểm tra cuối cùng trên `map` xác nhận riêng rằng thao tác cập nhật đã hoàn tất.

Đây là kiểm thử hợp đồng, không phải phép đo xác suất. Nếu mục tiêu của ứng dụng yêu cầu một ảnh chụp nhất quán hoặc phải thấy đầy đủ mọi thay đổi, iterator nhất quán yếu không cung cấp bảo đảm đó; cần chọn cơ chế đồng bộ hoặc cấu trúc dữ liệu có hợp đồng phù hợp.

## 4. Điều khiển thứ tự bằng công cụ đồng bộ

Khi cần kiểm thử hành vi giữa nhiều luồng, hãy xác định những mốc quan trọng trước khi viết assertion:

1. Tạo collection và iterator ở trạng thái ban đầu đã biết.
2. Dùng `CountDownLatch`, `CyclicBarrier` hoặc `Future` để xác nhận một thao tác đã xảy ra trước khi luồng kiểm thử tiếp tục.
3. Cho iterator tiếp tục duyệt sau mốc cập nhật.
4. Chỉ kiểm tra kết quả được hợp đồng bảo đảm; ghi nhận trạng thái cuối của collection bằng các thao tác đọc riêng.

`Future.get()` vừa chờ công việc hoàn tất vừa truyền lỗi từ tác vụ nền về bài kiểm thử. `CountDownLatch` hữu ích khi cần chờ một luồng tới một điểm cụ thể trước khi cho luồng khác tiếp tục. Dùng timeout hữu hạn để bài kiểm thử báo lỗi nếu tác vụ bị treo.

Tránh dùng `Thread.sleep()` để “cho luồng kia đủ thời gian chạy”. Thời gian ngủ không tạo ra quan hệ thứ tự đáng tin cậy; trên máy chậm, luồng kia có thể chưa chạy, còn trên máy nhanh, trạng thái có thể đã thay đổi nhiều hơn dự kiến. Cũng tránh vòng lặp bận chờ một biến dùng chung mà không có cơ chế đồng bộ thích hợp.

## 5. Chọn assertion theo đúng bảo đảm

Trước khi viết assertion, hãy trả lời ba câu hỏi:

- **Mốc quan sát là khi nào?** Với snapshot iterator, mốc là lúc tạo iterator. Với iterator nhất quán yếu, không có một ảnh chụp cố định cho toàn bộ lượt duyệt.
- **Điều gì được bảo đảm?** Ví dụ snapshot phải giữ nội dung cũ; iterator `ConcurrentHashMap` có thể tiếp tục trong lúc cập nhật mà không ném `ConcurrentModificationException`.
- **Điều gì không được bảo đảm?** Ví dụ iterator nhất quán yếu không cam kết thứ tự, số lượng hoặc việc nhìn thấy mọi thay đổi sau khi tạo iterator.

| Mục tiêu kiểm thử | Assertion phù hợp | Assertion dễ sai |
| --- | --- | --- |
| Snapshot iterator | So sánh toàn bộ kết quả với trạng thái tại lúc tạo iterator | Đòi iterator cũ thấy phần tử vừa thêm |
| Weakly consistent iterator | Xác nhận duyệt hoàn tất, không có `ConcurrentModificationException`, các phần tử trả về hợp lệ | So sánh chính xác tập khóa hoặc thứ tự với một kết quả duy nhất |
| Trạng thái sau cập nhật | Đọc collection sau khi `Future` hoàn tất và kiểm tra trạng thái cuối | Dùng kết quả iterator yếu làm bằng chứng rằng mọi cập nhật đều đã được quan sát |
| Fail-fast iterator | Kiểm tra mã sử dụng không sửa cấu trúc ngoài iterator; kiểm tra ngoại lệ khi có tình huống xác định theo API cụ thể | Dựa vào ngoại lệ để đồng bộ hai luồng hoặc để chứng minh mọi cuộc đua đều bị phát hiện |

Nếu cần kiểm tra thuộc tính mạnh hơn, hãy thay đổi thiết kế để có thể kiểm tra thuộc tính đó. Chẳng hạn, nếu nghiệp vụ cần đọc một tập dữ liệu nhất quán tại một thời điểm, có thể sao chép dữ liệu dưới khóa đồng bộ rồi duyệt bản sao, hoặc dùng một cấu trúc cung cấp snapshot iterator. Không nên ép một kiểm thử của weakly consistent iterator phải chứng minh ngữ nghĩa snapshot mà collection không hứa hẹn.

## 6. Những lỗi kiểm thử thường gặp

- **Khẳng định thứ tự trên `ConcurrentHashMap`:** thứ tự duyệt không được bảo đảm; kiểm tra thứ tự làm bài thử mong manh.
- **Khẳng định mọi thay đổi đều xuất hiện trong iterator yếu:** iterator có thể không phản ánh một số thay đổi sau khi được tạo.
- **Khẳng định khóa bị xóa chắc chắn không xuất hiện:** iterator có thể đã quan sát ánh xạ trước khi thao tác xóa xảy ra.
- **Dùng `sleep()` để sắp lịch:** khoảng ngủ không chứng minh luồng khác đã hoàn tất thao tác.
- **Dùng `ConcurrentModificationException` làm cơ chế phối hợp:** fail-fast là biện pháp phát hiện lỗi best-effort, không phải khóa hay giao thức đồng bộ.
- **Dùng cùng một iterator từ nhiều luồng:** iterator thông thường được thiết kế để một luồng sử dụng tại một thời điểm; tính an toàn đồng thời của collection không tự động làm iterator có thể được chia sẻ tùy ý.
- **Gộp trạng thái cuối và nội dung iterator thành một assertion:** hai thứ trả lời hai câu hỏi khác nhau; hãy kiểm tra kết quả duyệt theo hợp đồng iterator và kiểm tra trạng thái collection sau mốc đồng bộ riêng.

## Ghi nhớ

- Snapshot iterator giữ trạng thái tại lúc tạo; `CopyOnWriteArrayList` là ví dụ điển hình.
- Weakly consistent iterator cho phép duyệt trong lúc cập nhật; `ConcurrentHashMap` không hứa một ảnh chụp cố định hoặc một thứ tự cụ thể.
- Fail-fast là cơ chế phát hiện best-effort; không dựa vào việc mọi sửa đổi đồng thời đều ném `ConcurrentModificationException`.
- Điều khiển thứ tự bằng latch hoặc future, không dùng `Thread.sleep()` để đoán lịch chạy.
- Assertion phải phản ánh đúng bảo đảm được tài liệu hóa, và trạng thái cuối của collection nên được kiểm tra riêng sau khi cập nhật hoàn tất.
