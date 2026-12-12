# `Collections.synchronizedList()`: khóa phù hợp trong toàn bộ lượt duyệt

Trong chương **Duyệt đồng thời và lựa chọn chính sách nhất quán** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta xem cách duyệt một danh sách được bọc bằng `Collections.synchronizedList()`. Wrapper này đồng bộ hóa các thao tác riêng lẻ trên danh sách, nhưng một lượt duyệt gồm nhiều lời gọi `hasNext()` và `next()`. Nếu luồng khác sửa danh sách giữa các lời gọi đó, lượt duyệt có thể quan sát trạng thái không nhất quán hoặc gặp `ConcurrentModificationException`.

Để bảo vệ lượt duyệt, cần khóa đúng đối tượng wrapper trong suốt vòng lặp. Khối `synchronized` phải bao quanh toàn bộ quá trình lấy iterator và đọc các phần tử, đồng thời mọi luồng thay đổi danh sách phải đi qua cùng wrapper để cùng tuân theo một khóa.

## 1. Tạo danh sách đồng bộ bằng `Collections.synchronizedList()`

`Collections.synchronizedList(list)` trả về một wrapper triển khai `List<E>`. Các thao tác đơn lẻ như `get`, `set`, `add`, `remove` và `size` được đồng bộ hóa trên khóa nội bộ của wrapper.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> names = Collections.synchronizedList(new ArrayList<>());
names.add("An");
names.add("Bình");
names.add("Chi");
```

Khi một luồng gọi `names.add("Dũng")`, thao tác thêm đó được thực hiện dưới khóa của wrapper. Một luồng khác gọi `names.size()` hoặc `names.get(0)` qua cùng wrapper cũng sử dụng cơ chế đồng bộ tương ứng.

Tuy nhiên, việc đồng bộ từng lời gọi riêng lẻ không làm cho một chuỗi nhiều lời gọi trở thành một thao tác nguyên tử. Vòng lặp duyệt dùng iterator, và iterator không tự giữ monitor của wrapper xuyên suốt các lời gọi `hasNext()` và `next()`. Nếu không có khóa ngoài bao trọn lượt duyệt, luồng khác vẫn có thể chen vào giữa các bước đó.

## 2. Vì sao phải khóa toàn bộ lượt duyệt?

Một iterator thường giữ trạng thái duyệt riêng, nhưng nó đọc cấu trúc dữ liệu chung của danh sách. Với `ArrayList`, iterator phụ thuộc vào cấu trúc mảng và số phần tử tại thời điểm duyệt. Nếu một luồng thêm hoặc xóa phần tử trong khi luồng khác đang dùng iterator, cấu trúc có thể thay đổi giữa hai lần gọi iterator.

Ví dụ không an toàn:

```java
List<String> names = Collections.synchronizedList(
    new ArrayList<>(List.of("An", "Bình", "Chi"))
);

// Luồng A
for (String name : names) {
    System.out.println(name);
}

// Luồng B có thể chạy đồng thời
names.add("Dũng");
```

Vòng `for-each` sử dụng iterator. Wrapper không tự giữ khóa xuyên suốt lượt duyệt; iterator được trả về cần được client bảo vệ bằng khóa ngoài. Luồng B có thể thêm phần tử sau khi iterator được tạo nhưng trước khi lượt duyệt kết thúc. Với iterator fail-fast như iterator của `ArrayList`, điều này có thể dẫn đến `ConcurrentModificationException`.

Để lượt duyệt và thao tác thay đổi không xen vào nhau, cần dùng cùng một monitor trong toàn bộ đoạn mã liên quan:

```java
synchronized (names) {
    for (String name : names) {
        System.out.println(name);
    }
}
```

Khi luồng A giữ khóa `names`, các thao tác đồng bộ hóa trên cùng wrapper từ luồng B phải chờ cho tới khi khối `synchronized` kết thúc. Nhờ đó, cấu trúc danh sách không bị thay đổi bởi các luồng tuân theo cùng khóa trong lúc iterator đang duyệt.

## 3. Khóa đúng đối tượng wrapper

Đối tượng cần khóa là danh sách được trả về bởi `Collections.synchronizedList()`, tức biến wrapper mà các luồng cùng sử dụng:

```java
List<String> backing = new ArrayList<>();
List<String> synchronizedNames = Collections.synchronizedList(backing);

synchronized (synchronizedNames) {
    for (String name : synchronizedNames) {
        System.out.println(name);
    }
}
```

Không khóa `backing` trong khi các luồng khác thao tác qua `synchronizedNames`. Wrapper dùng monitor riêng của nó làm khóa đồng bộ; khóa trên đối tượng backing không phải là khóa mà các phương thức wrapper tự động sử dụng.

```java
// Không tạo được sự phối hợp với các thao tác đồng bộ trên wrapper.
synchronized (backing) {
    for (String name : synchronizedNames) {
        System.out.println(name);
    }
}
```

Đoạn mã trên khóa một đối tượng khác với monitor mà wrapper dùng. Luồng khác gọi `synchronizedNames.add(...)` không cần lấy khóa `backing`, nên vẫn có thể sửa danh sách trong lúc duyệt.

Một quy tắc quan trọng khác: sau khi bọc danh sách, không để các luồng khác tiếp tục sửa trực tiếp qua tham chiếu `backing`. Nếu một luồng bỏ qua wrapper và gọi `backing.add(...)`, thao tác đó không lấy khóa của wrapper và có thể phá vỡ bảo vệ. Trong thiết kế thực tế, hãy giữ tham chiếu tới danh sách nền ở phạm vi nội bộ và chỉ chia sẻ wrapper.

## 4. Ví dụ đầy đủ: đọc và ghi dùng chung một khóa

Ví dụ sau tạo một lớp quản lý danh sách tên. Phương thức đọc duyệt toàn bộ danh sách dưới khóa của wrapper; phương thức thêm sử dụng wrapper để đồng bộ thao tác ghi.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

final class NameRegistry {
    private final List<String> names =
        Collections.synchronizedList(new ArrayList<>());

    public void add(String name) {
        names.add(name);
    }

    public void printAll() {
        synchronized (names) {
            for (String name : names) {
                System.out.println(name);
            }
        }
    }

    public int size() {
        return names.size();
    }
}
```

`add()` gọi phương thức đã được đồng bộ của wrapper. `printAll()` lấy cùng monitor trước khi bắt đầu vòng lặp và chỉ nhả khóa sau khi duyệt xong. Nếu một luồng đang chạy `printAll()`, luồng khác gọi `add()` phải chờ. Nếu `add()` đang chạy, `printAll()` phải chờ trước khi lấy iterator.

Việc gọi `size()` riêng lẻ là an toàn theo cơ chế wrapper, nhưng nếu cần kết hợp kiểm tra kích thước với một hành động khác thành một thao tác nguyên tử, cần bao toàn bộ chuỗi thao tác trong `synchronized (names)`.

## 5. Vì sao đồng bộ từng lời gọi chưa đủ cho một thao tác ghép?

Giả sử ứng dụng kiểm tra tên đã tồn tại chưa rồi mới thêm:

```java
if (!names.contains("An")) {
    names.add("An");
}
```

Mỗi lời gọi `contains()` và `add()` đều được wrapper đồng bộ riêng. Tuy nhiên, khóa được nhả sau `contains()` và trước `add()`. Hai luồng có thể cùng thấy tên chưa tồn tại rồi lần lượt thêm tên đó. Nếu yêu cầu là kiểm tra-và-thêm phải nguyên tử, hãy khóa toàn bộ thao tác ghép:

```java
synchronized (names) {
    if (!names.contains("An")) {
        names.add("An");
    }
}
```

Monitor Java có tính tái nhập (reentrant), nên khi khối `synchronized` đã giữ khóa wrapper, lời gọi `contains()` và `add()` trên wrapper có thể lấy lại cùng monitor từ chính luồng đó.

Tương tự, với iterator, `hasNext()` và `next()` là các bước riêng lẻ. Khóa toàn bộ lượt duyệt biến chuỗi các bước này thành một vùng thao tác không bị các luồng khác sửa danh sách qua wrapper xen vào.

## 6. Duyệt bằng `Iterator` tường minh

Vòng `for-each` gọn và dễ đọc, nhưng đôi khi cần gọi `remove()` hoặc điều khiển trạng thái iterator trực tiếp. Khi đó, vẫn đặt toàn bộ lượt duyệt bên trong cùng khối khóa:

```java
import java.util.Iterator;

synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        String name = iterator.next();
        System.out.println(name);
    }
}
```

Nếu cần xóa phần tử hiện tại trong lúc duyệt, hãy gọi `iterator.remove()` khi iterator hỗ trợ thao tác đó và vẫn giữ khóa trong suốt vòng lặp:

```java
synchronized (names) {
    Iterator<String> iterator = names.iterator();
    while (iterator.hasNext()) {
        String name = iterator.next();
        if (name.isBlank()) {
            iterator.remove();
        }
    }
}
```

Không gọi `names.remove(name)` trực tiếp trong vòng lặp. Đó là một thay đổi qua collection trong khi iterator đang hoạt động. Với danh sách nền như `ArrayList`, thay đổi cấu trúc bên ngoài iterator có thể khiến iterator fail-fast ném `ConcurrentModificationException`.

## 7. Duyệt bằng `Spliterator` hoặc `Stream`

Tài liệu của `Collections.synchronizedList()` cũng yêu cầu đồng bộ thủ công khi duyệt bằng `Iterator`, `Spliterator` hoặc `Stream`. Vì vậy, nếu sử dụng stream từ wrapper, hãy giữ khóa trong toàn bộ thao tác terminal:

```java
synchronized (names) {
    names.stream().forEach(System.out::println);
}
```

Không nên tạo stream dưới khóa rồi nhả khóa trước khi chạy terminal operation:

```java
import java.util.stream.Stream;

Stream<String> stream;
synchronized (names) {
    stream = names.stream();
}

// Không còn khóa bảo vệ khi pipeline thực sự duyệt dữ liệu.
stream.forEach(System.out::println);
```

Stream là pipeline thực thi theo cách lazy đối với nhiều thao tác trung gian. Việc chỉ tạo stream không có nghĩa dữ liệu đã được duyệt. Khóa phải bao quanh thời gian pipeline thực sự đọc collection.

Với `parallelStream()`, không nên mặc định rằng khóa ngoài sẽ làm các tác vụ song song an toàn hoặc hiệu quả. Nếu cần duyệt dưới một khóa duy nhất, dùng luồng tuần tự trong khối khóa hoặc tạo snapshot rồi xử lý snapshot song song bên ngoài.

## 8. Dùng snapshot khi không muốn giữ khóa lâu

Giữ khóa trong toàn bộ lượt duyệt đảm bảo các luồng tuân theo cùng monitor không sửa danh sách giữa chừng. Tuy nhiên, nếu vòng lặp thực hiện công việc lâu như gọi mạng, ghi file hoặc xử lý nặng, việc giữ khóa lâu sẽ làm các luồng ghi phải chờ lâu.

Một lựa chọn khác là sao chép danh sách trong lúc giữ khóa, sau đó duyệt bản sao bên ngoài:

```java
List<String> snapshot;
synchronized (names) {
    snapshot = new ArrayList<>(names);
}

for (String name : snapshot) {
    sendToRemoteService(name);
}
```

Việc tạo snapshot đọc toàn bộ cấu trúc danh sách trong khi khóa đang được giữ. Sau khi sao chép xong, khóa được nhả và luồng khác có thể tiếp tục sửa danh sách gốc. Lượt duyệt snapshot không bị ảnh hưởng bởi các thay đổi cấu trúc về sau của danh sách gốc.

Snapshot ở đây là bản sao nông: nếu phần tử là đối tượng mutable, snapshot và danh sách gốc vẫn giữ cùng tham chiếu tới các đối tượng đó. Nếu cần nhất quán cả trạng thái bên trong phần tử, ứng dụng phải dùng phần tử bất biến, sao chép sâu hoặc cơ chế đồng bộ riêng cho từng đối tượng.

| Cách duyệt | Thời gian giữ khóa | Dữ liệu quan sát |
|---|---|---|
| Khóa toàn bộ vòng lặp | Trong suốt lượt duyệt | Trạng thái danh sách không đổi bởi các luồng dùng cùng khóa trong lúc duyệt. |
| Sao chép dưới khóa rồi duyệt bản sao | Chỉ trong lúc tạo bản sao | Snapshot cấu trúc tại thời điểm sao chép; không thấy phần tử thêm/xóa sau đó. |

Chọn cách phù hợp theo yêu cầu nhất quán và thời gian xử lý. Nếu cần thấy đúng trạng thái hiện tại trong toàn bộ lượt đọc, khóa toàn bộ vòng lặp. Nếu chấp nhận snapshot tại một thời điểm và muốn giảm thời gian khóa, sao chép rồi xử lý bên ngoài.

## 9. Những giới hạn cần hiểu

`Collections.synchronizedList()` là wrapper đồng bộ hóa, không phải collection đồng thời chuyên dụng như `CopyOnWriteArrayList`. Các thao tác qua wrapper dùng một khóa chung, vì vậy chúng có thể chặn lẫn nhau.

Một số giới hạn quan trọng:

- Mọi luồng đọc hoặc ghi cần tuân theo cùng wrapper và cùng quy tắc khóa.
- Giữ khóa wrapper trong suốt lượt duyệt; đồng bộ từng lời gọi `hasNext()` hoặc `next()` riêng lẻ là chưa đủ.
- Không khóa danh sách nền thay cho wrapper.
- Không truy cập danh sách nền trực tiếp từ một tham chiếu khác để sửa dữ liệu.
- Không giữ khóa lâu hơn cần thiết; tránh gọi I/O, chờ luồng khác hoặc gọi mã bên ngoài không kiểm soát trong vùng khóa.
- Wrapper không tự bảo vệ trạng thái mutable bên trong các phần tử.
- Nếu cần snapshot hoặc khả năng đọc đồng thời với ít tranh chấp hơn, hãy cân nhắc cấu trúc dữ liệu khác phù hợp với workload.

Nếu một luồng giữ khóa `names` rồi chờ một luồng khác thực hiện công việc mà luồng kia cần chính khóa `names`, ứng dụng có thể tạo deadlock. Thiết kế vùng khóa ngắn, rõ ràng và tránh chờ công việc bên ngoài trong khi đang giữ monitor.

## 10. Kiểm thử quy tắc khóa bằng JUnit 5

Kiểm thử sau minh họa rằng một luồng ghi qua wrapper phải chờ trong khi luồng đọc đang giữ monitor của wrapper cho toàn bộ lượt duyệt:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class SynchronizedListIterationTest {
    @Test
    void writerWaitsUntilTheWholeIterationReleasesTheWrapperLock()
            throws Exception {
        List<Integer> values = Collections.synchronizedList(
            new ArrayList<>(List.of(1, 2, 3))
        );

        CountDownLatch readerHasLock = new CountDownLatch(1);
        CountDownLatch releaseReader = new CountDownLatch(1);
        CountDownLatch writerStarted = new CountDownLatch(1);
        CountDownLatch writerFinished = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<?> reader = executor.submit(() -> {
                synchronized (values) {
                    Iterator<Integer> iterator = values.iterator();
                    assertEquals(Integer.valueOf(1), iterator.next());
                    readerHasLock.countDown();

                    if (!releaseReader.await(2, TimeUnit.SECONDS)) {
                        throw new AssertionError("Không nhận được tín hiệu nhả khóa");
                    }

                    while (iterator.hasNext()) {
                        iterator.next();
                    }
                }
            });

            assertTrue(readerHasLock.await(2, TimeUnit.SECONDS));

            Future<?> writer = executor.submit(() -> {
                writerStarted.countDown();
                values.add(4);
                writerFinished.countDown();
            });

            assertTrue(writerStarted.await(2, TimeUnit.SECONDS));
            assertFalse(writerFinished.await(100, TimeUnit.MILLISECONDS));

            releaseReader.countDown();
            reader.get(2, TimeUnit.SECONDS);
            writer.get(2, TimeUnit.SECONDS);

            assertTrue(writerFinished.await(2, TimeUnit.SECONDS));
            assertEquals(List.of(1, 2, 3, 4), values);
        } finally {
            releaseReader.countDown();
            executor.shutdownNow();
        }
    }
}
```

Luồng đọc lấy monitor của `values`, đọc phần tử đầu rồi chờ tín hiệu trong khi vẫn giữ khóa. Luồng ghi báo rằng nó đã bắt đầu, sau đó gọi `values.add(4)`. Vì `add()` phải lấy cùng monitor của wrapper, nó chưa thể hoàn tất khi luồng đọc còn giữ khóa. Khi kiểm thử nhả `releaseReader`, lượt duyệt kết thúc và luồng ghi mới có thể thêm phần tử.

Đây là kiểm thử phối hợp luồng có timeout để tránh chờ vô hạn. Khi viết kiểm thử đồng thời trong ứng dụng thực tế, nên dùng latch, barrier hoặc cơ chế đồng bộ rõ ràng thay vì dựa vào `Thread.sleep()` để đoán thứ tự chạy.

## 11. Checklist khi duyệt `synchronizedList`

- Tạo wrapper bằng `Collections.synchronizedList(...)` và chia sẻ wrapper cho các luồng.
- Đọc đúng đối tượng wrapper trước khi bắt đầu duyệt.
- Bao toàn bộ vòng `for-each`, vòng `while` dùng iterator, hoặc thao tác stream terminal trong `synchronized (wrapper)`.
- Đảm bảo luồng ghi sử dụng cùng wrapper, không sửa danh sách nền qua tham chiếu khác.
- Dùng `Iterator.remove()` nếu cần xóa phần tử hiện tại và iterator hỗ trợ thao tác đó.
- Cân nhắc snapshot khi không muốn giữ khóa trong suốt công việc xử lý dài.
- Giữ vùng khóa ngắn và tránh chờ I/O hoặc luồng khác trong khi đang giữ monitor.

## Ghi nhớ

`Collections.synchronizedList()` đồng bộ hóa các thao tác riêng lẻ trên wrapper. Một lượt duyệt gồm nhiều thao tác iterator nên cần được bảo vệ như một đơn vị: lấy cùng monitor của wrapper bằng `synchronized (list)` và giữ khóa cho đến khi vòng lặp kết thúc. Mọi luồng thay đổi danh sách phải đi qua cùng wrapper để tuân theo khóa đó. Nếu không muốn giữ khóa lâu, có thể sao chép snapshot dưới khóa rồi duyệt bản sao bên ngoài, đồng thời nhớ rằng snapshot chỉ sao chép nông cấu trúc danh sách.
