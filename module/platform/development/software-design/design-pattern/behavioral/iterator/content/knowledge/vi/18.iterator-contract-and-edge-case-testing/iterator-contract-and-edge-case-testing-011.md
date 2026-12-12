# Kiểm thử thay đổi cấu trúc theo chính sách fail-fast đã công bố

Iterator cung cấp một cách duyệt tuần tự mà không buộc mã sử dụng phải biết collection lưu phần tử như thế nào. Để API có thể được dùng an toàn và dự đoán được, hợp đồng của iterator cần mô tả điều gì xảy ra khi collection thay đổi trong lúc duyệt. Một số collection chọn chính sách fail-fast: iterator cố gắng phát hiện thay đổi cấu trúc không được thực hiện thông qua chính iterator đó và báo `ConcurrentModificationException` khi tiếp tục duyệt.

Kiểm thử chính sách này cần bám vào hành vi mà API đã công bố. Không phải mọi iterator trong Java đều fail-fast; `Iterator` không áp đặt chính sách đó cho tất cả collection. Ngay cả với collection fail-fast như `ArrayList`, tài liệu Java cũng mô tả việc phát hiện là best-effort. Vì vậy, kiểm thử nên tạo tình huống thay đổi cấu trúc có thể tái lập, xác minh hành vi công khai ở thao tác duyệt được quy định và tránh biến chi tiết triển khai thành cam kết rộng hơn.

## 1. Xác định thay đổi nào được xem là thay đổi cấu trúc

Trước khi viết kiểm thử, cần xác định collection và API đang kiểm thử định nghĩa thay đổi cấu trúc như thế nào. Với `ArrayList`, các thao tác làm thay đổi số phần tử như `add`, `remove` và `clear` là thay đổi cấu trúc. Thay thế giá trị tại một vị trí bằng `set` không làm thay đổi kích thước danh sách và không được xem là thay đổi cấu trúc theo cách `ArrayList` triển khai chính sách fail-fast.

Một thay đổi thông qua iterator do chính iterator thực hiện được phép theo hợp đồng của iterator. Chẳng hạn, sau khi gọi `next()`, `Iterator.remove()` có thể xóa phần tử vừa trả về và iterator phải tiếp tục hoạt động theo quy tắc của nó. `ListIterator` còn cung cấp `add()` và `set()`; `add()` và `remove()` cập nhật cấu trúc qua iterator, còn `set()` thay thế phần tử hiện tại. Những thao tác hợp lệ này không nên làm iterator tự vô hiệu hóa.

Không nên áp dụng định nghĩa của `ArrayList` cho mọi collection. Một collection tùy chỉnh có thể định nghĩa thay đổi cấu trúc theo cách khác; một collection đồng thời có thể cung cấp iterator weakly consistent hoặc snapshot thay vì fail-fast. Hãy đọc hợp đồng của kiểu cụ thể và ghi rõ loại thay đổi mà API xem là cấu trúc.

| Thao tác | Cách hiểu khi kiểm thử `ArrayList` |
|---|---|
| Gọi `list.add(value)` sau khi tạo iterator | Thay đổi cấu trúc từ bên ngoài iterator; lần duyệt tiếp theo có thể phát hiện và ném `ConcurrentModificationException` |
| Gọi `list.remove(index)` hoặc `list.clear()` sau khi tạo iterator | Thay đổi cấu trúc từ bên ngoài iterator |
| Gọi `iterator.remove()` sau một lần `next()` hợp lệ | Thay đổi được thực hiện qua iterator; iterator tiếp tục dùng được |
| Gọi `list.set(index, value)` | Thay giá trị nhưng không thay đổi cấu trúc; không nên kỳ vọng fail-fast chỉ vì thao tác này |
| Tạo iterator mới sau khi collection đã thay đổi | Iterator mới bắt đầu theo trạng thái hiện tại của collection |

## 2. Kiểm thử một thay đổi bên ngoài iterator

Một kiểm thử fail-fast cơ bản nên thực hiện các bước trong cùng một luồng: tạo collection, lấy iterator, bắt đầu duyệt, thay đổi cấu trúc trực tiếp trên collection rồi gọi tiếp thao tác duyệt. Cách sắp xếp này làm rõ rằng iterator đã tồn tại trước thay đổi và thay đổi không đi qua iterator đó.

Ví dụ dưới đây dùng JUnit 5 để kiểm tra `ArrayList`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

import org.junit.jupiter.api.Test;

class ArrayListFailFastTest {
    @Test
    void nextThrowsAfterExternalStructuralAddition() {
        List<String> values = new ArrayList<>(List.of("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        values.add("C");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }
}
```

Các đoạn kiểm thử tiếp theo là những phương thức minh họa; khi đưa vào dự án, hãy đặt chúng trong lớp test và dùng lại các import ở đầu tệp.

`next()` được gọi sau khi danh sách đã thay đổi. Đây là điểm kiểm tra hành vi duyệt được dùng trong ví dụ; bài kiểm thử không yêu cầu exception phải xuất hiện ngay khi gọi `iterator()` hoặc `hasNext()`. Với `ArrayList`, `hasNext()` không nhất thiết kiểm tra thay đổi cấu trúc. Hợp đồng `Iterator` nói chung cũng không quy định mọi thao tác truy vấn phải phát hiện thay đổi.

Có thể kiểm tra trường hợp xóa phần tử từ bên ngoài theo cách tương tự:

```java
@Test
void nextThrowsAfterExternalStructuralRemoval() {
    List<String> values = new ArrayList<>(List.of("A", "B", "C"));
    Iterator<String> iterator = values.iterator();

    assertEquals("A", iterator.next());
    values.remove("B");

    assertThrows(ConcurrentModificationException.class, iterator::next);
}
```

Hai ví dụ này dùng thay đổi kích thước rõ ràng và thực hiện theo thứ tự xác định. Chúng kiểm tra chính sách fail-fast đã được công bố cho `ArrayList`; chúng không chứng minh rằng mọi thay đổi đồng thời trong mọi collection đều được phát hiện.

## 3. Phân biệt sửa đổi qua iterator với sửa đổi trực tiếp

Một kiểm thử quan trọng khác xác nhận rằng iterator vẫn dùng được sau thao tác xóa hợp lệ của chính nó. Nếu chỉ kiểm tra trường hợp ném exception, bộ kiểm thử có thể bỏ sót lỗi khiến iterator tự vô hiệu hóa sau `remove()`.

```java
@Test
void iteratorCanContinueAfterItsOwnRemove() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    Iterator<String> iterator = values.iterator();

    assertEquals("A", iterator.next());
    iterator.remove();

    assertEquals("B", iterator.next());
    assertEquals(List.of("B"), values);
}
```

Phép xóa ở đây được thực hiện thông qua iterator. Iterator cập nhật trạng thái nội bộ cần thiết để lần gọi `next()` kế tiếp tiếp tục đúng vị trí. Nếu thay `iterator.remove()` bằng `values.remove("A")`, đó là thay đổi trực tiếp trên collection và chính sách fail-fast có thể được kích hoạt.

`ListIterator` cũng cần được kiểm thử theo hợp đồng của nó. Ví dụ, `add()` chèn phần tử tại vị trí con trỏ và điều chỉnh con trỏ; lần `next()` kế tiếp phải tiếp tục sau phần tử vừa chèn:

```java
@Test
void listIteratorCanAddAndContinue() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    ListIterator<String> iterator = values.listIterator();

    assertEquals("A", iterator.next());
    iterator.add("X");

    assertEquals("B", iterator.next());
    assertEquals(List.of("A", "X", "B"), values);
}
```

Với `ListIterator`, nên bổ sung trường hợp `remove()` sau `next()` hoặc `previous()` và trường hợp `set()` thay thế phần tử hiện tại. Các thao tác này có quy tắc trạng thái riêng: `remove()` và `set()` chỉ hợp lệ khi iterator đã trả về phần tử phù hợp và chưa có thao tác làm mất quyền cập nhật đó. Kiểm thử `IllegalStateException` cho các lời gọi sai thứ tự thuộc về hợp đồng trạng thái của iterator; không nhầm lỗi này với `ConcurrentModificationException`.

## 4. Kiểm tra thay đổi không làm thay đổi cấu trúc

Một bộ kiểm thử cân bằng cũng cần xác nhận những thao tác không cấu trúc không bị xem nhầm là thay đổi cấu trúc. Với `ArrayList`, `set()` thay thế phần tử tại chỉ số đã có mà không đổi kích thước. Iterator hiện hữu vẫn có thể tiếp tục và đọc giá trị mới khi đến phần tử đó:

```java
@Test
void replacingAnElementDoesNotInvalidateArrayListIterator() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    Iterator<String> iterator = values.iterator();

    values.set(1, "B*");

    assertEquals("A", iterator.next());
    assertEquals("B*", iterator.next());
}
```

Đây là hành vi cụ thể của `ArrayList`. Nếu API của collection khác công bố chính sách khác, hãy viết kiểm thử theo hợp đồng đó. Đừng giả định rằng mọi thay đổi nội dung đều là thay đổi cấu trúc, hoặc rằng mọi thao tác không đổi kích thước đều không ảnh hưởng đến iterator trong tất cả thiết kế.

## 5. Kiểm thử iterator mới và các trường hợp biên

Khi collection đã thay đổi, một iterator mới phải tuân theo trạng thái và hợp đồng hiện tại. Điều này khác với việc tiếp tục dùng iterator cũ đã được tạo trước thay đổi:

```java
@Test
void newIteratorStartsFromTheUpdatedCollection() {
    List<String> values = new ArrayList<>(List.of("A", "B"));
    values.add("C");

    Iterator<String> newIterator = values.iterator();
    assertEquals("A", newIterator.next());
    assertEquals("B", newIterator.next());
    assertEquals("C", newIterator.next());
}
```

Không cần giữ iterator cũ trong kiểm thử này; trường hợp iterator cũ bị ảnh hưởng đã được bao phủ bởi kiểm thử fail-fast riêng. Tách mục tiêu kiểm thử giúp lỗi dễ định vị hơn: một kiểm thử xác minh iterator cũ bị ảnh hưởng theo chính sách, kiểm thử khác xác minh iterator mới duyệt dữ liệu hiện tại.

Các trường hợp biên nên được xem xét theo hợp đồng đã công bố:

- **Collection rỗng:** iterator mới có `hasNext()` trả về `false`; gọi `next()` khi không còn phần tử phải ném `NoSuchElementException` theo hợp đồng `Iterator`.
- **Một phần tử:** duyệt hết phần tử rồi kiểm tra hành vi khi gọi `next()` thêm lần nữa.
- **Thay đổi trước lần `next()` đầu tiên:** tạo iterator, thêm hoặc xóa phần tử trực tiếp, sau đó gọi `next()` để kiểm tra chính sách fail-fast.
- **Thay đổi sau khi đã duyệt một phần:** bắt đầu duyệt ít nhất một phần tử rồi thay đổi cấu trúc; xác minh thao tác duyệt kế tiếp theo hợp đồng.
- **Thay đổi sau khi iterator đã hết phần tử:** chỉ kiểm tra điểm phát hiện nếu API công bố rõ hành vi đó; không suy diễn thứ tự ưu tiên giữa `ConcurrentModificationException` và `NoSuchElementException` cho mọi loại iterator.
- **Gọi `remove()` sai trạng thái:** kiểm tra `IllegalStateException` khi chưa gọi `next()` hoặc khi đã xóa phần tử vừa trả về.
- **Tạo nhiều iterator:** xác minh thao tác hợp lệ trên một iterator không vô tình làm sai trạng thái của iterator khác, theo chính sách của collection.

Với `ArrayList`, kiểm thử có thể xác minh exception tại một thao tác `next()` sau thay đổi cấu trúc. Không nên yêu cầu `hasNext()` luôn ném exception hoặc yêu cầu iterator phải phát hiện thay đổi ngay tại thời điểm collection bị sửa nếu tài liệu API không hứa điều đó.

## 6. Không biến chi tiết triển khai thành hợp đồng

Một cách cài đặt fail-fast thường dùng bộ đếm phiên bản cấu trúc. Iterator ghi nhận phiên bản khi được tạo; collection tăng phiên bản khi có thay đổi cấu trúc; iterator so sánh phiên bản trước khi tiếp tục duyệt. Đây là cách triển khai phổ biến, nhưng kiểm thử API không nên truy cập trực tiếp trường như `modCount`, `expectedModCount` hoặc dùng reflection để kiểm tra chúng.

Thay vào đó, kiểm thử qua hành vi công khai:

1. Tạo collection và iterator bằng API công khai.
2. Thực hiện thay đổi cấu trúc qua một tham chiếu khác đến collection.
3. Gọi thao tác duyệt tiếp theo mà hợp đồng quy định có thể phát hiện thay đổi.
4. Xác minh loại exception và trạng thái dữ liệu theo hợp đồng.
5. Tạo iterator mới để kiểm tra khả năng duyệt trạng thái đã cập nhật.

Nếu đang kiểm thử iterator tự cài đặt, có thể dùng một bộ đếm phiên bản nội bộ để triển khai chính sách. Tuy nhiên, test vẫn nên kiểm tra các thao tác `Iterator`/`ListIterator` và kết quả quan sát được. Cách này cho phép thay đổi cấu trúc nội bộ mà không phải viết lại toàn bộ bộ kiểm thử.

Ngoài ra, không nên kiểm tra quá mức số lần gọi phương thức nội bộ, giá trị bộ đếm cụ thể hoặc chính xác dòng lệnh nơi exception được ném nếu API không công bố những chi tiết đó. Kiểm thử hợp đồng nên tập trung vào loại thay đổi, thao tác duyệt tiếp theo và kết quả mà người sử dụng API có quyền dựa vào.

## 7. Giới hạn của kiểm thử đa luồng

`ConcurrentModificationException` không phải cơ chế đồng bộ và không chứng minh rằng collection an toàn khi nhiều luồng truy cập. Một thay đổi cấu trúc từ cùng một luồng sau khi tạo iterator cũng có thể kích hoạt fail-fast. Ngược lại, khi có tranh chấp thật giữa các luồng, iterator fail-fast chỉ cố gắng phát hiện thay đổi; tài liệu Java cảnh báo không thể dựa vào phát hiện này để bảo đảm tính đúng đắn của chương trình.

Vì vậy, hãy tách hai mục tiêu:

- **Kiểm thử chính sách fail-fast:** dùng một luồng và thứ tự thao tác xác định như các ví dụ trên. Kết quả dễ lặp lại và kiểm tra trực tiếp hợp đồng iterator.
- **Kiểm thử đồng bộ và an toàn luồng:** xác minh khóa, snapshot hoặc cơ chế collection đồng thời bảo vệ dữ liệu theo thiết kế. Nếu cần điều phối luồng trong test, dùng `CountDownLatch`, `CyclicBarrier` hoặc công cụ đồng bộ phù hợp thay cho `Thread.sleep()` để tạo lịch chạy có thể kiểm soát.

Không nên viết test đa luồng kiểu khởi chạy hai luồng, ngủ một khoảng thời gian rồi khẳng định chắc chắn iterator phải ném `ConcurrentModificationException`. Lịch chạy phụ thuộc hệ điều hành và tải máy; test có thể lúc đạt lúc trượt. Với `ArrayList` được truy cập không đồng bộ từ nhiều luồng, bản thân việc truy cập đã không an toàn. Nếu collection cần được chia sẻ, hãy đồng bộ hóa đúng cách hoặc dùng collection có hợp đồng đồng thời phù hợp.

Nếu API tùy chỉnh công bố một bảo đảm phát hiện thay đổi đồng thời mạnh hơn best-effort, kiểm thử phải dựa trên chính bảo đảm đó và cơ chế đồng bộ đã thiết kế. Có thể dùng latch để buộc luồng cập nhật hoàn tất trước khi luồng duyệt tiếp tục, rồi xác minh hành vi đã hứa. Không dùng một test như vậy để suy rộng thành bảo đảm cho `ArrayList` hay mọi iterator Java.

## 8. Những lỗi thường gặp khi viết test fail-fast

- **Cho rằng mọi iterator đều fail-fast:** `Iterator` không bắt buộc tất cả collection phải ném `ConcurrentModificationException`. Trước tiên hãy xác định chính sách của kiểu đang kiểm thử.
- **Thay đổi qua iterator nhưng lại mong exception:** `Iterator.remove()` và các thao tác cập nhật hợp lệ của `ListIterator` là một phần của hợp đồng, không tương đương sửa collection trực tiếp.
- **Chỉ kiểm tra `hasNext()`:** không phải iterator nào cũng kiểm tra thay đổi cấu trúc tại lời gọi này. Chọn thao tác mà hợp đồng quy định, thường là `next()` trong test `ArrayList`.
- **Coi `set()` là thay đổi cấu trúc của `ArrayList`:** thay thế phần tử không đổi kích thước danh sách và không nên bị kiểm thử như `add()` hoặc `remove()`.
- **Dựa vào exception để bảo vệ dữ liệu:** fail-fast là tín hiệu phát hiện lỗi sử dụng iterator, không thay thế khóa hay cấu trúc dữ liệu an toàn luồng.
- **Kiểm tra trường nội bộ:** test phụ thuộc `modCount` hoặc cấu trúc riêng của một lớp sẽ dễ vỡ khi cách cài đặt thay đổi.
- **Dùng `sleep()` để đồng bộ test:** khoảng ngủ không tạo ra thứ tự thực thi chắc chắn; dùng primitive đồng bộ để thiết lập quan hệ xảy ra-trước khi kiểm thử đồng thời.
- **Gộp nhiều mục tiêu vào một test:** tách kiểm thử exception, iterator mới, thao tác xóa hợp lệ và thay đổi không cấu trúc để biết chính xác hợp đồng nào bị vi phạm.

## 9. Danh sách rà soát trước khi hoàn tất

Trước khi chấp nhận một bộ kiểm thử cho iterator fail-fast, hãy xác nhận:

- Chính sách fail-fast có được tài liệu của collection hoặc API công bố rõ không?
- Kiểm thử phân biệt thay đổi cấu trúc với thay đổi giá trị không cấu trúc không?
- Có trường hợp thêm và xóa trực tiếp sau khi iterator được tạo không?
- Có xác minh thao tác cập nhật hợp lệ qua `Iterator` hoặc `ListIterator` không làm iterator tự vô hiệu hóa không?
- Có kiểm tra iterator mới sau khi collection thay đổi không?
- Exception được kiểm tra tại thao tác duyệt mà hợp đồng quy định, thay vì giả định mọi lời gọi đều phải phát hiện không?
- Test có tránh phụ thuộc trường nội bộ và lịch chạy ngẫu nhiên của luồng không?
- Phần kiểm thử an toàn luồng có tách biệt với phần kiểm thử fail-fast không?

Một bộ kiểm thử tốt làm rõ ranh giới giữa thay đổi được phép qua iterator và thay đổi cấu trúc từ bên ngoài. Nó xác minh đúng hành vi fail-fast đã công bố, đồng thời tôn trọng giới hạn best-effort của các iterator Java tiêu chuẩn. Khi hợp đồng được mô tả chính xác và test tập trung vào hành vi quan sát được, người dùng có thể dự đoán cách iterator phản ứng khi collection thay đổi mà không phụ thuộc vào chi tiết triển khai.
