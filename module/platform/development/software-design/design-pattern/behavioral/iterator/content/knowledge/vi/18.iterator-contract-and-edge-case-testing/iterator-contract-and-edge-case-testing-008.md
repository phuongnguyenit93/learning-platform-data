# Kiểm thử forEachRemaining() khi mới tạo, đã duyệt dở và đã cạn

Mẫu Iterator tách cách duyệt phần tử khỏi cấu trúc lưu trữ. Trong Java, `Iterator<E>` cung cấp `hasNext()` và `next()` cho thao tác từng phần tử; từ Java 8, phương thức `forEachRemaining(Consumer<? super E> action)` cho phép xử lý tất cả phần tử còn lại bằng một hành động. Phương thức này **tiêu thụ phần còn lại của chính iterator đang gọi**. Vì vậy, kết quả kiểm thử phải phụ thuộc vào vị trí hiện tại của iterator trước lời gọi.

Bài học này tập trung vào ba trạng thái thường gặp: iterator vừa được tạo, iterator đã được duyệt một phần và iterator đã cạn. Ta cũng kiểm tra iterator rỗng, gọi lặp lại, hành động ném ngoại lệ, đối số `null`, và cách viết kiểm thử phù hợp với hợp đồng API.

## 1. Hợp đồng của forEachRemaining()

Chữ ký phương thức:

```java
default void forEachRemaining(Consumer<? super E> action)
```

Phương thức nhận một `Consumer` có thể xử lý kiểu `E` hoặc một kiểu cha của `E`. Nếu lời gọi hoàn tất bình thường, hành động được áp dụng cho từng phần tử còn lại theo thứ tự duyệt của iterator (khi collection có thứ tự được xác định). Sau đó iterator đã tiêu thụ hết phần tử còn lại.

Cách triển khai mặc định tương đương về ý nghĩa với:

```java
default void forEachRemaining(Consumer<? super E> action) {
    Objects.requireNonNull(action);
    while (hasNext()) {
        action.accept(next());
    }
}
```

Đây là mô tả hành vi, không phải yêu cầu mọi implementation phải chạy đúng vòng lặp nội bộ này. Một implementation có thể ghi đè phương thức để xử lý theo lô hoặc giảm chi phí gọi hàm. Kiểm thử nên xác nhận kết quả quan sát được theo hợp đồng, không phụ thuộc vào số lần nội bộ gọi `hasNext()` hay `next()`.

Một số điểm cần nhớ:

- `forEachRemaining` chỉ xử lý phần tử **còn lại** kể từ vị trí hiện tại; nó không quay lại đầu collection.
- Nếu hoàn tất bình thường, iterator đã cạn. Gọi lại phương thức sẽ không gọi thêm hành động nào.
- Nếu iterator vốn đã cạn, phương thức không thực hiện hành động nào.
- Nếu `action` là `null`, phương thức phải ném `NullPointerException`, kể cả khi iterator không còn phần tử.
- Nếu hành động ném ngoại lệ, ngoại lệ được truyền về bên gọi và lời gọi dừng tại đó. Hợp đồng không bảo đảm trạng thái phục hồi của iterator sau ngoại lệ giống nhau giữa mọi implementation.
- Không được giả định có một thứ tự cụ thể nếu iterator không cam kết thứ tự đó.

## 2. Ba trạng thái trước khi gọi

Giả sử nguồn có thứ tự là `[10, 20, 30, 40]`. Trạng thái iterator trước lời gọi quyết định các giá trị mà consumer nhận được.

| Trạng thái trước lời gọi | Thao tác đã thực hiện | Giá trị consumer cần nhận khi lời gọi thành công |
|---|---|---|
| Mới tạo | Chưa gọi `next()` | `[10, 20, 30, 40]` |
| Đã duyệt dở | Đã gọi `next()` hai lần | `[30, 40]` |
| Đã cạn | Đã gọi `next()` đến hết | `[]` |
| Nguồn rỗng | Không có phần tử | `[]` |

Với iterator đã duyệt dở, các phần tử đã trả về trước đó không được consumer nhận lại. Với iterator đã cạn, consumer không được gọi. Hai trường hợp này dễ bị bỏ sót nếu chỉ kiểm thử một iterator mới tạo.

## 3. Chuẩn bị bộ kiểm thử JUnit

Ví dụ sử dụng JUnit 5 và các collection chuẩn của Java:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class IteratorForEachRemainingTest {
    // Các kiểm thử được trình bày ở những phần tiếp theo.
}
```

Dùng một danh sách có thứ tự giúp xác nhận chính xác thứ tự consumer nhận dữ liệu. Mỗi kiểm thử tạo iterator mới để trạng thái của phép thử này không ảnh hưởng phép thử khác.

## 4. Iterator mới tạo: xử lý toàn bộ phần tử

Khi iterator vừa được tạo, chưa có phần tử nào được tiêu thụ. `forEachRemaining` phải chuyển tất cả phần tử cho consumer theo thứ tự của danh sách:

```java
@Test
void processesEveryElementWhenIteratorIsNew() {
    List<Integer> source = List.of(10, 20, 30, 40);
    Iterator<Integer> iterator = source.iterator();
    List<Integer> received = new ArrayList<>();

    iterator.forEachRemaining(received::add);

    assertEquals(List.of(10, 20, 30, 40), received);
    assertFalse(iterator.hasNext());
}
```

Kiểm thử này xác nhận ba điều: tất cả phần tử được xử lý, thứ tự được giữ nguyên và iterator đã cạn sau khi lời gọi hoàn tất. Nếu implementation bỏ sót phần tử đầu/cuối hoặc xử lý sai thứ tự, phép so sánh danh sách sẽ phát hiện lỗi.

Không nên chỉ kiểm tra số lượng phần tử. Hai kết quả có cùng kích thước vẫn có thể sai thứ tự hoặc chứa một phần tử lặp và thiếu một phần tử khác.

## 5. Iterator đã duyệt dở: chỉ xử lý hậu tố còn lại

Gọi `next()` trước khi gọi `forEachRemaining` làm thay đổi vị trí hiện tại. Ví dụ sau tiêu thụ hai phần tử đầu, sau đó kiểm tra consumer chỉ nhận hai phần tử cuối:

```java
@Test
void processesOnlyRemainingElementsAfterPartialTraversal() {
    List<Integer> source = List.of(10, 20, 30, 40);
    Iterator<Integer> iterator = source.iterator();

    assertEquals(10, iterator.next());
    assertEquals(20, iterator.next());

    List<Integer> received = new ArrayList<>();
    iterator.forEachRemaining(received::add);

    assertEquals(List.of(30, 40), received);
    assertFalse(iterator.hasNext());
}
```

Đây là kiểm thử quan trọng nhất để phân biệt `Iterator.forEachRemaining` với thao tác duyệt lại một collection. Phương thức không tạo iterator mới và không đặt lại con trỏ. Nó tiếp tục từ trạng thái hiện tại của đối tượng iterator.

Có thể bổ sung một kiểm tra độc lập rằng phần đã duyệt không xuất hiện lần nữa:

```java
@Test
void doesNotDeliverElementsAlreadyReturnedByNext() {
    Iterator<Integer> iterator = List.of(1, 2, 3).iterator();
    List<Integer> received = new ArrayList<>();

    int first = iterator.next();
    iterator.forEachRemaining(received::add);

    assertEquals(1, first);
    assertEquals(List.of(2, 3), received);
}
```

## 6. Iterator đã cạn: không gọi consumer

Một iterator đã tiêu thụ hết phần tử không còn việc gì để làm. `forEachRemaining` phải trả về bình thường mà không gọi consumer:

```java
@Test
void doesNothingWhenIteratorIsAlreadyExhausted() {
    Iterator<Integer> iterator = List.of(7, 8).iterator();
    assertEquals(7, iterator.next());
    assertEquals(8, iterator.next());
    assertFalse(iterator.hasNext());

    AtomicInteger calls = new AtomicInteger();
    iterator.forEachRemaining(value -> calls.incrementAndGet());

    assertEquals(0, calls.get());
    assertFalse(iterator.hasNext());
}
```

Có thể gọi lại nhiều lần để xác nhận iterator vẫn cạn và consumer không nhận thêm phần tử:

```java
@Test
void repeatedCallsAfterExhaustionDoNotInvokeConsumer() {
    Iterator<Integer> iterator = List.of(5).iterator();
    iterator.forEachRemaining(value -> {});

    AtomicInteger calls = new AtomicInteger();
    iterator.forEachRemaining(value -> calls.incrementAndGet());
    iterator.forEachRemaining(value -> calls.incrementAndGet());

    assertEquals(0, calls.get());
    assertFalse(iterator.hasNext());
}
```

Việc gọi nhiều lần sau khi iterator đã cạn không làm iterator quay lại đầu. Nếu ứng dụng cần duyệt lại, hãy yêu cầu một iterator mới từ `Iterable` hoặc collection ban đầu.

## 7. Nguồn rỗng và consumer null

Nguồn rỗng là trường hợp biên riêng: iterator mới tạo cũng đã cạn. Consumer hợp lệ không được gọi:

```java
@Test
void emptyIteratorDoesNotInvokeConsumer() {
    Iterator<Integer> iterator = List.<Integer>of().iterator();
    AtomicInteger calls = new AtomicInteger();

    iterator.forEachRemaining(value -> calls.incrementAndGet());

    assertEquals(0, calls.get());
    assertFalse(iterator.hasNext());
}
```

Đối số `null` phải bị từ chối. Nên kiểm tra cả iterator có phần tử và iterator rỗng để xác nhận hành vi không phụ thuộc trạng thái:

```java
@Test
void nullActionIsRejectedEvenWhenIteratorIsEmpty() {
    Iterator<Integer> nonEmpty = List.of(1).iterator();
    Iterator<Integer> empty = List.<Integer>of().iterator();

    assertThrows(NullPointerException.class,
            () -> nonEmpty.forEachRemaining(null));
    assertThrows(NullPointerException.class,
            () -> empty.forEachRemaining(null));
}
```

Kiểm tra này cũng nhắc người viết API rằng không nên bỏ qua xác thực đối số chỉ vì không có phần tử để xử lý.

## 8. Consumer ném ngoại lệ

Nếu consumer ném một ngoại lệ unchecked, ngoại lệ đó được truyền về bên gọi và lời gọi hiện tại dừng lại. Các phần tử đứng sau phần tử gây lỗi không được xử lý trong chính lời gọi đó:

```java
@Test
void propagatesExceptionThrownByConsumer() {
    Iterator<Integer> iterator = List.of(1, 2, 3, 4).iterator();
    List<Integer> received = new ArrayList<>();
    IllegalStateException failure = new IllegalStateException("consumer failed");

    IllegalStateException thrown = assertThrows(
            IllegalStateException.class,
            () -> iterator.forEachRemaining(value -> {
                received.add(value);
                if (value == 2) {
                    throw failure;
                }
            })
    );

    assertSame(failure, thrown);
    assertEquals(List.of(1, 2), received);
}
```

Không nên thêm một assertion chung rằng iterator chắc chắn tiếp tục từ phần tử thứ ba nếu gọi lại `forEachRemaining`. Cách implementation cập nhật trạng thái nội bộ trước, trong hay sau khi gọi consumer có thể khác nhau. Hợp đồng đảm bảo ngoại lệ được truyền ra; nó không đưa ra một quy tắc phục hồi chung đủ để mọi implementation phải có cùng vị trí iterator sau ngoại lệ. Nếu ứng dụng phụ thuộc vào hành vi phục hồi của một iterator cụ thể, hãy kiểm thử và tài liệu hóa riêng hành vi của implementation đó.

## 9. Kiểm tra trạng thái của ListIterator sau khi tiêu thụ phần còn lại

`ListIterator` có thêm `nextIndex()`, `previousIndex()` và khả năng đi lùi. Sau khi `forEachRemaining` hoàn tất bình thường, cursor đã ở cuối danh sách. Có thể kiểm tra điều này bằng cách đi lùi lấy phần tử cuối:

```java
@Test
void listIteratorCanMoveBackwardAfterForEachRemaining() {
    ListIterator<Integer> iterator =
            new ArrayList<>(List.of(11, 22, 33)).listIterator();

    assertEquals(11, iterator.next());

    List<Integer> received = new ArrayList<>();
    iterator.forEachRemaining(received::add);

    assertEquals(List.of(22, 33), received);
    assertEquals(3, iterator.nextIndex());
    assertTrue(iterator.hasPrevious());
    assertEquals(33, iterator.previous());
}
```

Phép thử này hữu ích khi API cung cấp cả duyệt tiến và duyệt lùi. Nó xác nhận lời gọi đã di chuyển cursor đến cuối phần danh sách, chứ không chỉ chạy consumer trên một bản sao tách rời.

## 10. Thay đổi collection bên trong consumer

Không viết một kiểm thử chung giả định rằng mọi iterator phải xử lý an toàn khi consumer sửa collection nguồn. Hợp đồng của `Iterator.forEachRemaining` quy định hành vi là không xác định nếu hành động sửa đổi collection theo bất kỳ cách nào, kể cả gọi `remove` hoặc phương thức thay đổi khác của chính iterator, trừ khi implementation ghi đè đã quy định chính sách sửa đổi đồng thời.

Ví dụ sau không nên được dùng làm kiểm thử khả chuyển giữa các implementation:

```java
// Không dùng làm kỳ vọng chung cho mọi Iterator.
iterator.forEachRemaining(value -> source.add(value));
```

Với một collection cụ thể như `ArrayList`, implementation thường có cơ chế fail-fast và có thể ném `ConcurrentModificationException` khi phát hiện sửa đổi cấu trúc. Đây là cơ chế phát hiện lỗi best-effort, không phải bảo đảm đồng bộ hay bảo đảm phát hiện mọi sửa đổi. Nếu cần kiểm thử hành vi fail-fast, hãy viết kiểm thử riêng cho collection cụ thể và không khái quát kết quả đó thành hợp đồng của mọi iterator.

Nếu mục tiêu là xóa phần tử trong lúc duyệt, hãy chọn cách cập nhật được API hỗ trợ, chẳng hạn `Iterator.remove()` trong một vòng lặp điều khiển tường minh. Nếu cần duyệt trên một tập ổn định trong khi nguồn có thể thay đổi, hãy cân nhắc iterator snapshot hoặc collection đồng thời có ngữ nghĩa được tài liệu hóa.

## 11. Phân biệt Iterator.forEachRemaining với các API duyệt khác

Tên phương thức tương tự có thể khiến kiểm thử nhầm đối tượng:

- `iterator.forEachRemaining(action)` tiếp tục từ vị trí hiện tại và tiêu thụ iterator đó.
- `iterable.forEach(action)` duyệt các phần tử của `Iterable`; cách triển khai mặc định tạo/nhận iterator của iterable cho lần duyệt ấy. Nó không tiếp tục một iterator đã được ứng dụng duyệt dở trước đó.
- `stream.forEach(action)` là thao tác kết thúc của Stream API với quy tắc thực thi riêng.
- `spliterator.forEachRemaining(action)` thuộc hợp đồng `Spliterator`, không phải `Iterator`.

Vì vậy, nếu cần kiểm tra một iterator đã gọi `next()` trước đó, hãy gọi trực tiếp `forEachRemaining` trên đúng biến iterator đó. Gọi `source.forEach(...)` không kiểm tra được trạng thái dở dang của iterator đang giữ.

## 12. Ma trận kiểm thử đề xuất

| Ca kiểm thử | Chuẩn bị | Kỳ vọng chính |
|---|---|---|
| Iterator mới tạo | Danh sách có nhiều phần tử | Consumer nhận toàn bộ phần tử đúng thứ tự |
| Đã duyệt dở | Gọi `next()` một hoặc nhiều lần | Consumer chỉ nhận hậu tố còn lại |
| Đã cạn | Tiêu thụ hết bằng `next()` | Consumer không được gọi |
| Gọi lặp sau khi cạn | Gọi `forEachRemaining` nhiều lần | Không phát sinh lời gọi mới |
| Nguồn rỗng | Iterator của danh sách rỗng | Hoàn tất bình thường, không callback |
| Action null | Truyền `null` | Ném `NullPointerException` |
| Consumer ném lỗi | Consumer ném ngoại lệ tại một phần tử | Ngoại lệ được truyền ra; lời gọi dừng |
| ListIterator | Tiêu thụ phần còn lại rồi gọi `previous()` | Cursor ở cuối sau khi hoàn tất bình thường |
| Sửa collection trong callback | Thay đổi cấu trúc nguồn | Chỉ kiểm thử theo chính sách của implementation cụ thể |

Một bộ kiểm thử tốt nên kiểm tra cả giá trị nhận được, thứ tự, số lần callback và trạng thái iterator sau khi lời gọi hoàn tất bình thường. Tránh kiểm tra chi tiết nội bộ như số lần gọi `hasNext()`, vì implementation được phép ghi đè phương thức để tối ưu.

## 13. Checklist khi tự viết iterator

Khi tự cài đặt `Iterator<E>`, hãy bảo đảm `forEachRemaining` kế thừa được hành vi đúng từ `hasNext()` và `next()`, hoặc nếu ghi đè thì vẫn tuân thủ cùng hợp đồng. Có thể dùng checklist sau trong review:

1. Iterator mới tạo có trả mọi phần tử đúng thứ tự không?
2. Sau một số lần gọi `next()`, `forEachRemaining` có bắt đầu đúng tại phần tử tiếp theo không?
3. Khi iterator cạn hoặc nguồn rỗng, consumer có được bỏ qua không?
4. Gọi lại sau khi đã cạn có tiếp tục không gọi consumer không?
5. `action == null` có bị từ chối bằng `NullPointerException` không?
6. Ngoại lệ từ consumer có được truyền ra thay vì bị nuốt không?
7. Có tránh hứa hẹn hành vi không được hợp đồng quy định khi callback sửa collection không?
8. Nếu implementation ghi đè phương thức, các kiểm thử có xác nhận hành vi công khai thay vì giả định về cách cài đặt không?

`forEachRemaining` là thao tác tiêu thụ trạng thái còn lại của iterator. Kiểm thử đủ ba trạng thái mới tạo, đã duyệt dở và đã cạn giúp phát hiện các lỗi phổ biến về cursor, phần tử lặp lại, phần tử bị bỏ sót và callback bị gọi ngoài dự kiến. Kết hợp các trường hợp biên và kiểm tra ngoại lệ sẽ giúp iterator tuân thủ hợp đồng Java, dễ dự đoán khi được dùng trong những vòng lặp thực tế.

