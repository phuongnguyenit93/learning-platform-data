# Trạng thái con trỏ dùng chung và nguy cơ tranh chấp dữ liệu

Một iterator thường giữ trạng thái riêng của một lượt duyệt, chẳng hạn chỉ số `cursor`, nút kế tiếp hoặc vị trí đọc hiện tại. Trạng thái này được thiết kế để một luồng điều khiển iterator theo trình tự. Nếu nhiều luồng cùng gọi `hasNext()` và `next()` trên **cùng một đối tượng iterator**, các thao tác có thể xen kẽ và tranh chấp trên cursor. Kết quả có thể là phần tử bị trả về trùng, bị bỏ qua, hoặc lời gọi `next()` thất bại dù một luồng vừa kiểm tra thấy còn phần tử.

Cần phân biệt việc nhiều luồng cùng đọc một collection với việc nhiều luồng cùng dùng một iterator. Mỗi luồng có iterator riêng thường có cursor riêng, nhưng có thể lặp lại toàn bộ dữ liệu. Dùng chung một iterator có thể phân phối các phần tử giữa các luồng, nhưng phải phối hợp truy cập cursor một cách nguyên tử. Ngoài ra, chính sách đồng thời của collection nguồn quyết định việc thêm, xóa hoặc cập nhật dữ liệu trong lúc duyệt có an toàn hay không.

## 1. Iterator giữ trạng thái nào?

Với một iterator dựa trên mảng, trạng thái tối thiểu có thể là:

```java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class SimpleIterator<E> implements Iterator<E> {
    private final List<E> items;
    private int cursor;

    SimpleIterator(List<E> items) {
        this.items = items;
    }

    @Override
    public boolean hasNext() {
        return cursor < items.size();
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return items.get(cursor++);
    }
}
```

`cursor` là trạng thái thay đổi sau mỗi lần gọi `next()`. Một iterator trên danh sách liên kết có thể giữ tham chiếu tới nút kế tiếp; iterator trên cây có thể giữ stack các nút chờ xử lý. Dù cách biểu diễn khác nhau, trạng thái này thuộc về một lượt duyệt cụ thể.

Thông thường, `Iterable.iterator()` tạo một iterator mới. Hai luồng gọi `iterator()` riêng sẽ nhận hai cursor độc lập. Ngược lại, nếu một iterator được lưu vào field dùng chung rồi truyền cho nhiều luồng, các luồng đang cùng thao tác trên một trạng thái duyệt.

## 2. Vì sao cursor dùng chung gây data race?

Giả sử iterator có `int cursor = 0`. Hai luồng cùng gọi `next()` gần như đồng thời. Biểu thức `cursor++` không phải một thao tác nguyên tử; về bản chất nó gồm đọc giá trị, tính giá trị mới và ghi lại. Hai luồng có thể cùng đọc `0`, cùng lấy phần tử ở vị trí `0`, rồi cùng ghi `1`.

```text
Trạng thái ban đầu: cursor = 0

Thread A                         Thread B
--------                         --------
đọc cursor -> 0                  đọc cursor -> 0
đọc phần tử[0]                   đọc phần tử[0]
ghi cursor = 1                   ghi cursor = 1

Kết quả: phần tử[0] có thể bị trả về hai lần.
```

Một lịch xen kẽ khác có thể khiến một luồng ghi đè cập nhật của luồng kia. Khi đó cursor chỉ tăng một lần dù hai lời gọi `next()` đã cùng trả về phần tử. Ở các cấu trúc dữ liệu phức tạp, tranh chấp có thể làm hỏng nhiều trường trạng thái hơn một chỉ số.

Đây là data race: nhiều luồng truy cập cùng một biến có thể thay đổi, ít nhất một luồng ghi, và không có cơ chế đồng bộ hóa phù hợp. Hành vi không được bảo đảm chỉ bằng việc biến là `int` hoặc việc mỗi lời gọi phương thức riêng lẻ có vẻ ngắn.

### volatile không làm phép tăng trở thành nguyên tử

Khai báo `cursor` là `volatile` giúp các luồng nhìn thấy giá trị ghi theo quy tắc bộ nhớ của Java, nhưng không biến `cursor++` thành thao tác đọc-sửa-ghi nguyên tử. Hai luồng vẫn có thể cùng đọc một giá trị rồi ghi cùng giá trị kế tiếp.

Tương tự, việc đồng bộ riêng `hasNext()` và riêng `next()` chưa đủ để phối hợp cặp thao tác. Một luồng có thể gọi `hasNext()` và nhận `true`; trước khi nó gọi `next()`, luồng khác lấy phần tử cuối. Lúc đó lời gọi `next()` của luồng đầu có thể ném `NoSuchElementException`. Kiểm tra còn phần tử và lấy phần tử kế tiếp phải được bảo vệ trong cùng một vùng tới hạn nếu nhiều luồng chia sẻ cursor.

## 3. Hai cách dùng iterator trong nhiều luồng

Có hai tình huống thường gặp và mục tiêu của chúng khác nhau:

| Cách dùng | Trạng thái cursor | Kết quả dự kiến |
| --- | --- | --- |
| Mỗi luồng gọi `source.iterator()` riêng | Mỗi luồng có iterator riêng | Mỗi luồng duyệt nguồn theo lượt riêng; có thể xử lý trùng cùng một phần tử giữa các luồng |
| Nhiều luồng dùng chung một iterator | Một cursor được chia sẻ | Có thể phân phối các phần tử cho nhiều luồng, nhưng cần phối hợp thao tác lấy phần tử |

Nếu mỗi worker cần xử lý toàn bộ dữ liệu độc lập, iterator riêng là lựa chọn tự nhiên. Nếu cần chia công việc để mỗi phần tử chỉ được giao cho một worker, một iterator dùng chung có thể phù hợp, nhưng bước kiểm tra và lấy phần tử phải được đồng bộ hóa.

Không nên dùng iterator riêng cho từng worker rồi giả định rằng dữ liệu tự được chia đều. Ví dụ, ba luồng cùng duyệt một `ArrayList` từ đầu sẽ cùng gặp phần tử đầu tiên, phần tử thứ hai và các phần tử tiếp theo. Điều đó tạo ba lượt xử lý đầy đủ, không phải một lượt được phân chia.

## 4. Phối hợp việc lấy phần tử từ iterator dùng chung

Với một nguồn ổn định không bị sửa trong lúc duyệt, có thể dùng một khóa chung để bảo vệ cả `hasNext()` và `next()`. Sau khi lấy được phần tử, worker xử lý bên ngoài vùng khóa để các luồng khác tiếp tục lấy phần tử.

```java
Iterator<String> sharedIterator = source.iterator();
Object cursorLock = new Object();

Runnable worker = () -> {
    while (true) {
        String item;

        synchronized (cursorLock) {
            if (!sharedIterator.hasNext()) {
                return;
            }
            item = sharedIterator.next();
        }

        process(item); // Xử lý ngoài vùng khóa
    }
};
```

Tất cả worker phải sử dụng **cùng một `cursorLock`** khi truy cập iterator. Khóa làm cho cặp `hasNext()`/`next()` trở thành một thao tác phối hợp: tại một thời điểm chỉ một luồng kiểm tra và tiến cursor. Việc xử lý phần tử ở ngoài khóa giúp giảm thời gian giữ khóa.

Mẫu này bảo đảm mỗi phần tử được lấy khỏi iterator một lần trong điều kiện nguồn không bị thay đổi và mọi truy cập cursor đều tuân thủ khóa. Nó không tự bảo đảm tác vụ `process(item)` hoàn tất đúng một lần nếu worker gặp lỗi sau khi lấy phần tử. Nếu cần xử lý đáng tin cậy khi worker có thể thất bại, cần thêm cơ chế hàng đợi, xác nhận, retry hoặc lưu trạng thái công việc.

### Vì sao khóa từng phương thức là chưa đủ?

Một wrapper đồng bộ hóa riêng từng phương thức `hasNext()` và `next()` vẫn có thể cho phép hai luồng xen vào giữa hai lời gọi. Trình tự có thể là:

1. Luồng A gọi `hasNext()` và nhận `true`.
2. Luồng B gọi `hasNext()` và nhận `true`.
3. Luồng A gọi `next()` và lấy phần tử cuối.
4. Luồng B gọi `next()` nhưng không còn phần tử.

Nếu mục tiêu là phân phối từng phần tử, cần khóa bao quanh **cả cặp kiểm tra và lấy phần tử**, không chỉ khóa từng phương thức tách rời.

## 5. Cần bảo vệ cả collection nguồn khi có cập nhật

Khóa bảo vệ cursor chỉ giải quyết tranh chấp trên iterator. Nếu một luồng khác thêm hoặc xóa phần tử trực tiếp trong `ArrayList` trong lúc iterator đang duyệt, iterator vẫn có thể bị mất hiệu lực hoặc đọc trạng thái không nhất quán.

Khi cần một lượt duyệt nhất quán trên collection không hỗ trợ cập nhật đồng thời, mọi thao tác đọc/ghi liên quan phải dùng cùng một khóa trong suốt khoảng thời gian cần bảo vệ. Ví dụ với `Collections.synchronizedList`, cần đồng bộ trên chính list wrapper khi duyệt:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> names = Collections.synchronizedList(new ArrayList<>());
names.add("An");
names.add("Binh");

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
```

Các luồng ghi cũng phải thao tác qua cùng wrapper và tuân thủ cùng monitor. Nếu writer không dùng khóa đó, việc đồng bộ vòng lặp không thể bảo vệ nguồn dữ liệu. Giữ khóa trong toàn bộ lượt duyệt có thể khiến writer phải chờ; nếu xử lý từng phần tử lâu, cân nhắc tạo snapshot dưới khóa rồi xử lý bản sao ở ngoài khóa.

Không nên giữ một iterator của `ArrayList` rồi chỉ khóa riêng từng lần gọi `next()` nếu những luồng khác có thể sửa list giữa các lần gọi. Điều đó vẫn để lộ iterator với các thay đổi cấu trúc ngoài cơ chế của nó.

## 6. Phân biệt fail-fast, snapshot và weakly consistent

Các collection Java có chính sách khác nhau khi dữ liệu thay đổi trong lúc duyệt. Cần phân biệt chính sách của nguồn với tính an toàn của cursor iterator.

| Chính sách | Hành vi khi collection thay đổi | Ví dụ | Ý nghĩa với iterator dùng chung |
| --- | --- | --- | --- |
| Fail-fast | Có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc ngoài iterator | `ArrayList`, `HashMap` | Không làm cursor an toàn; khóa hoặc tránh sửa đồng thời |
| Snapshot | Iterator duyệt trạng thái đã chụp tại thời điểm tạo | `CopyOnWriteArrayList` | Snapshot ổn định, nhưng một iterator vẫn nên có một luồng điều khiển cursor |
| Weakly consistent | Có thể phản ánh một số cập nhật trong lúc duyệt, không phải snapshot nhất quán tại một thời điểm | `ConcurrentHashMap` | Collection hỗ trợ cập nhật đồng thời; không suy ra cùng một iterator có thể được nhiều luồng cùng tiến |

### Fail-fast không phải cơ chế đồng bộ

Iterator fail-fast có thể phát hiện thay đổi cấu trúc ngoài iterator bằng bộ đếm phiên bản, nhưng đây chỉ là cơ chế best-effort để tìm lỗi sử dụng. `ConcurrentModificationException` không khóa collection, không ngăn data race và không bảo đảm mọi cập nhật đồng thời đều được phát hiện.

Không nên bắt ngoại lệ này rồi tiếp tục sử dụng cùng iterator như thể trạng thái cursor đã được khôi phục. Nếu cần đồng thời, hãy chọn khóa, snapshot hoặc collection có hợp đồng đồng thời phù hợp.

### Snapshot iterator

`CopyOnWriteArrayList` tạo iterator dựa trên một snapshot của mảng tại thời điểm iterator được tạo. Các thay đổi về sau trên list không làm thay đổi tập phần tử mà iterator đó nhìn thấy. Iterator snapshot không hỗ trợ `remove()`.

```java
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.Iterator;

CopyOnWriteArrayList<String> names = new CopyOnWriteArrayList<>();
names.add("An");
names.add("Binh");

Iterator<String> snapshot = names.iterator();
names.add("Chi");

while (snapshot.hasNext()) {
    System.out.println(snapshot.next());
}
// Lượt duyệt snapshot chỉ thấy An và Binh.
```

Snapshot hữu ích khi số lượt đọc nhiều hơn số lần ghi và người đọc cần duyệt ổn định mà không khóa writer. Chi phí là mỗi lần cập nhật có thể phải sao chép mảng, nên không phù hợp với workload ghi thường xuyên hoặc collection rất lớn cần cập nhật liên tục.

### Weakly consistent iterator

Iterator của `ConcurrentHashMap` là weakly consistent. Nó không ném `ConcurrentModificationException` chỉ vì map thay đổi trong lúc duyệt, và có thể phản ánh một phần cập nhật xảy ra sau khi iterator được tạo. Nó không bảo đảm là snapshot của map tại một thời điểm duy nhất, cũng không bảo đảm nhìn thấy mọi cập nhật phát sinh trong suốt lượt duyệt.

```java
import java.util.Iterator;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> scores = new ConcurrentHashMap<>();
scores.put("An", 8);
scores.put("Binh", 9);

Iterator<Map.Entry<String, Integer>> iterator = scores.entrySet().iterator();
scores.put("Chi", 10);

while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    System.out.println(entry.getKey() + " = " + entry.getValue());
}
```

Không nên viết kiểm thử yêu cầu `"Chi"` chắc chắn xuất hiện trong iterator đã được tạo trước cập nhật. Nếu nghiệp vụ cần trạng thái chính xác tại một thời điểm, cần snapshot hoặc một cơ chế đồng bộ tạo ra trạng thái đó.

## 7. Collection thread-safe không đồng nghĩa iterator dùng chung thread-safe

Một collection có thể hỗ trợ nhiều luồng gọi các phương thức thêm, xóa hoặc tra cứu, nhưng iterator mà nó trả về vẫn có trạng thái cursor riêng. Hợp đồng an toàn luồng của collection không tự động biến một iterator thành đối tượng có thể được nhiều luồng cùng gọi `next()`.

Vì vậy, hãy tách hai câu hỏi:

1. **Nguồn dữ liệu có hỗ trợ truy cập/cập nhật đồng thời không?** Ví dụ `ConcurrentHashMap` hỗ trợ thao tác map đồng thời và cung cấp iterator weakly consistent.
2. **Một iterator cụ thể có thể được nhiều luồng cùng tiến không?** Chỉ nên làm vậy nếu API nói rõ điều đó; thông thường cần giữ cursor trong một luồng hoặc bảo vệ thao tác lấy phần tử bằng khóa.

Ví dụ, hai luồng có thể cùng gọi `map.get(key)` trên `ConcurrentHashMap`. Điều đó không có nghĩa hai luồng nên cùng gọi `next()` trên một iterator của `map.entrySet()`. Có thể tạo iterator riêng cho từng luồng nếu mỗi luồng cần một lượt duyệt độc lập; nếu muốn chia việc, dùng một cơ chế điều phối công việc được thiết kế rõ ràng.

## 8. Dùng iterator riêng, snapshot hoặc hàng đợi công việc?

Không phải mọi bài toán song song đều cần chia sẻ một iterator. Chọn cơ chế theo mục tiêu:

| Mục tiêu | Cách tiếp cận phù hợp | Lưu ý |
| --- | --- | --- |
| Mỗi worker cần phân tích toàn bộ dữ liệu | Mỗi worker có iterator riêng trên nguồn ổn định hoặc snapshot | Kết quả có thể lặp lại cùng phần tử ở các worker |
| Chia các phần tử để mỗi phần tử được giao một lần | Một iterator dùng chung, khóa quanh `hasNext()` + `next()`, hoặc hàng đợi công việc | Cần xác định xử lý lỗi sau khi lấy phần tử |
| Người đọc cần trạng thái ổn định khi writer tiếp tục cập nhật | Snapshot | Tốn bộ nhớ hoặc chi phí sao chép tùy collection |
| Nguồn cần tiếp tục nhận cập nhật trong khi duyệt | Collection đồng thời có iterator weakly consistent | Kết quả không phải snapshot chính xác |
| Cần xử lý song song theo từng đoạn dữ liệu | `Spliterator`/parallel stream hoặc phân vùng dữ liệu | Cần hiểu đặc tính phân tách và thứ tự của nguồn |

Với pipeline xử lý dữ liệu, `Spliterator` có thể phân chia nguồn thành nhiều phần bằng `trySplit()`. Stream song song sử dụng cơ chế này để phân phối phần việc. Đây thường là lựa chọn tốt hơn việc tự chia sẻ một iterator duy nhất, miễn là nguồn có thể phân tách hiệu quả và các thao tác xử lý phù hợp với chạy song song.

## 9. Mô hình thiết kế để tránh trạng thái dùng chung ngoài ý muốn

Một iterator thường nên được tạo tại nơi bắt đầu lượt duyệt và giữ cục bộ trong luồng hoặc tác vụ đó:

```java
void printAll(Iterable<String> source) {
    for (String value : source) {
        System.out.println(value);
    }
}
```

Không nên lưu iterator vào một field singleton rồi để nhiều request hoặc nhiều worker cùng gọi. Thay vào đó, lưu collection hoặc nguồn dữ liệu trong đối tượng dùng chung, rồi tạo iterator riêng cho từng lượt duyệt.

```java
import java.util.List;

final class ReportService {
    private final List<String> records;

    ReportService(List<String> records) {
        this.records = List.copyOf(records);
    }

    void printReport() {
        for (String record : records) {
            System.out.println(record);
        }
    }
}
```

Trong ví dụ, `records` là bản sao không sửa được và mỗi lần gọi `printReport()` tạo iterator mới thông qua `for-each`. Cách này tránh chia sẻ cursor giữa các lần gọi. `List.copyOf` có từ Java 10 và từ chối phần tử `null`; nếu dự án cần phiên bản cũ hơn hoặc cần cho phép `null`, hãy chọn cách tạo bản sao phù hợp.

Nếu cần chia sẻ iterator để phân phối công việc, hãy bọc việc lấy phần tử trong một phương thức có đồng bộ hóa rõ ràng, thay vì để client tùy ý gọi riêng `hasNext()` và `next()`:

```java
import java.util.Iterator;
import java.util.Objects;
import java.util.Optional;

final class SharedIterator<E> {
    private final Iterator<E> iterator;

    SharedIterator(Iterator<E> iterator) {
        this.iterator = Objects.requireNonNull(iterator);
    }

    synchronized Optional<E> takeNext() {
        if (!iterator.hasNext()) {
            return Optional.empty();
        }
        return Optional.of(iterator.next());
    }
}
```

Ví dụ wrapper này chỉ phù hợp khi phần tử không phải `null`, vì `Optional.of(null)` không hợp lệ và `Optional.empty()` được dùng làm tín hiệu hết dữ liệu. Nếu collection cho phép `null`, cần dùng một kiểu kết quả riêng có cờ `hasValue`, hoặc một phương thức callback/record thể hiện rõ trạng thái có phần tử và giá trị có thể null. Đồng bộ hóa `takeNext()` bảo vệ cursor, nhưng không tự bảo vệ collection nguồn khỏi thay đổi cấu trúc bên ngoài.

## 10. Kiểm thử việc chia sẻ iterator có đồng bộ

Kiểm thử sau dùng hai worker cùng lấy phần tử từ một iterator. Khóa chung bao quanh cả `hasNext()` và `next()`, còn kết quả được ghi vào `ConcurrentLinkedQueue` để nhiều worker có thể thêm an toàn.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Queue;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;

class SharedIteratorTest {
    @Test
    void workersConsumeEachElementOnceWhenCursorAccessIsLocked() throws Exception {
        List<Integer> source = Arrays.asList(1, 2, 3, 4, 5, 6);
        Iterator<Integer> shared = source.iterator();
        Object cursorLock = new Object();
        CountDownLatch start = new CountDownLatch(1);
        Queue<Integer> seen = new ConcurrentLinkedQueue<>();
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<Void> consume = () -> {
            start.await();
            while (true) {
                Integer value;
                synchronized (cursorLock) {
                    if (!shared.hasNext()) {
                        return null;
                    }
                    value = shared.next();
                }
                seen.add(value);
            }
        };

        try {
            Future<Void> first = pool.submit(consume);
            Future<Void> second = pool.submit(consume);
            start.countDown();
            first.get();
            second.get();
        } finally {
            pool.shutdownNow();
        }

        assertEquals(source.size(), seen.size());
        assertEquals(new HashSet<>(source), new HashSet<>(seen));
    }
}
```

Kiểm thử xác nhận trong kịch bản nguồn ổn định, mọi phần tử được lấy khỏi iterator đúng một lần khi thao tác cursor được bảo vệ. Nó không chứng minh rằng mọi iterator hoặc mọi collection đều an toàn khi dùng chung. Nếu bỏ khối `synchronized`, kiểm thử có thể vẫn qua trong một số lần chạy; data race là lỗi phụ thuộc lịch thực thi và không nên dựa vào một lần chạy để chứng minh nó không tồn tại.

## 11. Những điều cần kiểm thử thêm

Khi xây dựng API duyệt đồng thời, hãy kiểm thử theo chính sách đã chọn:

- Hai iterator riêng có cursor độc lập và có lặp lại cùng tập phần tử theo hợp đồng không?
- Một iterator dùng chung có được bảo vệ trên cả thao tác kiểm tra và lấy phần tử không?
- Nếu nhiều luồng thêm phần tử vào collection đồng thời, iterator có snapshot, weakly consistent hay fail-fast?
- Nếu worker gặp lỗi sau khi lấy phần tử, phần tử có bị mất khỏi hàng đợi công việc không?
- Nếu xử lý một phần tử mất nhiều thời gian, khóa cursor có được nhả trước khi xử lý không?
- Kết quả được ghi bởi nhiều worker có dùng collection an toàn luồng không?
- Có yêu cầu thứ tự xử lý hay chỉ yêu cầu mỗi phần tử được giao một lần?
- Có phần tử `null` không, và giao thức kết thúc có phân biệt được `null` với hết dữ liệu không?

Đặc biệt, không viết kiểm thử yêu cầu fail-fast luôn ném `ConcurrentModificationException` trong một cuộc đua đa luồng. Fail-fast là best-effort. Hãy kiểm thử logic đồng bộ bằng latch/barrier hoặc một giao thức khóa xác định; kiểm thử chính sách weakly consistent chỉ nên khẳng định những bảo đảm mà collection công bố.

## 12. Lỗi thường gặp

- Lưu một iterator trong field dùng chung rồi để nhiều request gọi `next()`.
- Nghĩ rằng `cursor++` là nguyên tử vì chỉ là một phép tăng số nguyên.
- Cho rằng `volatile int cursor` giải quyết được race condition của phép tăng.
- Đồng bộ `hasNext()` và `next()` riêng rẽ nhưng không khóa cả cặp thao tác.
- Dùng iterator riêng cho từng worker nhưng lại mong dữ liệu được chia thay vì lặp lại.
- Cho rằng `ConcurrentHashMap` thread-safe nên một iterator của nó cũng có thể được nhiều luồng cùng tiến.
- Dùng `ConcurrentModificationException` như cơ chế khóa hoặc bảo đảm tính nhất quán.
- Chỉ khóa iterator mà để writer sửa một `ArrayList` không dùng cùng khóa.
- Xử lý phần tử lâu bên trong vùng khóa, làm các worker khác không thể lấy phần tử.
- Dùng `null` làm dấu hiệu hết dữ liệu khi nguồn cho phép phần tử null.

## Kết luận

Cursor là trạng thái có thể thay đổi của một lượt duyệt. Khi nhiều luồng cùng dùng một iterator, các thao tác trên cursor có thể tranh chấp và gây trả lặp hoặc bỏ sót phần tử. Nếu cần chia sẻ iterator để phân phối công việc, hãy khóa cả cặp `hasNext()`/`next()` và xác định riêng cách bảo vệ collection nguồn. Nếu mỗi worker cần lượt duyệt độc lập, hãy tạo iterator riêng. Snapshot và weakly consistent iterator giải quyết những nhu cầu nhất quán khác nhau, nhưng không tự làm một đối tượng iterator duy nhất an toàn khi nhiều luồng cùng tiến. Thiết kế tốt cần quy định rõ ai sở hữu cursor, collection có thể thay đổi ra sao và mỗi phần tử được giao/xử lý theo chính sách nào.
