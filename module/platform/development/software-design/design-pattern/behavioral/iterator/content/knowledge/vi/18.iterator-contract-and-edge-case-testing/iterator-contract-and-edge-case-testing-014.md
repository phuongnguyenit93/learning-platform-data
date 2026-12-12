# Đối chiếu iterator tùy chỉnh với một mô hình kết quả tham chiếu

Khi tự cài đặt Iterator, lỗi thường không nằm ở một phép lấy phần tử đơn lẻ mà ở trạng thái giữa các lần gọi: con trỏ tiến quá sớm, bỏ sót phần tử sau khi xóa, trả lại phần tử hai lần hoặc xử lý sai khi đã hết dữ liệu. Một vòng lặp chạy được với vài phần tử mẫu chưa đủ chứng minh iterator tuân thủ hợp đồng.

Cách kiểm tra có hệ thống là đối chiếu kết quả của iterator tùy chỉnh với một mô hình tham chiếu đơn giản. Mô hình tham chiếu biểu diễn kết quả mà chương trình mong đợi bằng một cấu trúc quen thuộc, chẳng hạn `List` và iterator chuẩn của Java. Cả hai được khởi tạo từ cùng đầu vào, nhận cùng chuỗi thao tác, rồi kết quả quan sát được đem so sánh. Cách này giúp phát hiện sai lệch trong thứ tự, số lần xuất hiện, trạng thái xóa và các trường hợp biên.

Bài học thuộc phạm vi mẫu Iterator: mã sử dụng duyệt tuần tự mà không cần biết cấu trúc lưu trữ bên trong. Ví dụ tập trung vào Java `Iterator` và `Iterable`, đồng thời chỉ ra cách mở rộng kiểm thử cho `ListIterator`, thay đổi collection và các hợp đồng duyệt đồng thời.

## 1. Xác định hợp đồng trước khi tạo mô hình tham chiếu

Mô hình tham chiếu chỉ hữu ích khi biết chính xác hai cách triển khai phải làm cùng một việc. Trước khi viết kiểm thử, hãy ghi lại hợp đồng của iterator.

Với `Iterator<E>`, các hành vi cốt lõi gồm:

- `hasNext()` cho biết còn phần tử tiếp theo hay không. Gọi phương thức này nhiều lần không được làm tiến vị trí duyệt.
- `next()` trả về phần tử tiếp theo và tiến trạng thái duyệt. Khi không còn phần tử, nó ném `NoSuchElementException`.
- `remove()` là thao tác tùy chọn. Nếu được hỗ trợ, nó xóa phần tử mà lần gọi `next()` gần nhất trả về. Gọi trước `next()` hoặc gọi lần thứ hai mà chưa có lần `next()` mới phải bị từ chối bằng `IllegalStateException`. Iterator không hỗ trợ xóa có thể ném `UnsupportedOperationException`.

Hợp đồng của collection cũng cần được xác định: thứ tự duyệt có ổn định không, có cho phép phần tử trùng lặp không, có chấp nhận `null` không, iterator có thể được tạo nhiều lần không, và thay đổi collection trong lúc duyệt sẽ được xử lý như thế nào. Không thể chọn một mô hình tham chiếu chính xác nếu chưa biết những điều này.

Ví dụ trong bài xây dựng một `IntSequence` có thứ tự, cho phép thêm số nguyên và hỗ trợ xóa phần tử thông qua iterator. Mỗi iterator duy trì vị trí riêng. Thay đổi cấu trúc từ bên ngoài trong khi iterator đang hoạt động sẽ được phát hiện theo cơ chế fail-fast best-effort. Đây là hợp đồng được chọn cho ví dụ, không phải quy tắc bắt buộc đối với mọi iterator.

## 2. Mô hình tham chiếu là gì?

Mô hình tham chiếu (reference model) là một cách triển khai đơn giản, dễ hiểu để biểu diễn kết quả mong đợi. Khi kiểm tra một iterator tự viết, có thể tạo hai đối tượng từ cùng một dữ liệu đầu vào:

- Đối tượng thực tế dùng collection hoặc iterator tùy chỉnh cần kiểm tra.
- Đối tượng tham chiếu dùng một cấu trúc đơn giản, chẳng hạn `ArrayList`, cùng iterator chuẩn của JDK.

Sau đó áp dụng cùng thao tác lên cả hai. Ví dụ, nếu bài kiểm tra duyệt và xóa mọi số chẵn, cả iterator tùy chỉnh và iterator tham chiếu đều đọc từng phần tử, rồi cùng xóa phần tử thỏa điều kiện. Cuối cùng so sánh danh sách còn lại và chuỗi phần tử đã quan sát.

| Thành phần | Vai trò |
|---|---|
| Đầu vào chung | Bảo đảm hai phía bắt đầu từ cùng dữ liệu |
| Cài đặt tùy chỉnh | Đối tượng đang được kiểm tra |
| Mô hình tham chiếu | Cách biểu diễn đơn giản để tính kết quả kỳ vọng |
| Chuỗi thao tác | Các bước duyệt, kiểm tra, xóa hoặc thay đổi dữ liệu |
| Kết quả quan sát | Giá trị trả về, thứ tự, ngoại lệ và trạng thái cuối |
| Phép đối chiếu | Phát hiện điểm khác nhau giữa thực tế và tham chiếu |

Mô hình tham chiếu không nên sao chép nguyên thuật toán của iterator tùy chỉnh. Nếu cả hai cùng dùng một biến con trỏ và cùng logic cập nhật con trỏ, một lỗi trong cách cập nhật có thể xuất hiện ở cả hai phía. Hãy chọn cách biểu diễn đơn giản hơn và dựa trên cơ chế đã được sử dụng rộng rãi, hoặc tính kết quả kỳ vọng trực tiếp từ dữ liệu đầu vào.

Ví dụ, với thao tác chỉ đọc, danh sách kỳ vọng có thể được tạo trực tiếp từ đầu vào. Với thao tác xóa, `ArrayList` và iterator chuẩn là mô hình thuận tiện vì chúng đã định nghĩa rõ hành vi `Iterator.remove()`.

## 3. Cài đặt một iterator có thể kiểm thử

Đầu tiên, tạo một collection nhỏ để minh họa. Lớp giữ các số nguyên theo thứ tự thêm vào. Iterator lưu chỉ số phần tử kế tiếp, chỉ số phần tử vừa trả về và số lần thay đổi cấu trúc của collection.

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

public final class IntSequence implements Iterable<Integer> {
    private final List<Integer> values = new ArrayList<>();
    private int modCount;

    public void add(int value) {
        values.add(value);
        modCount++;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int cursor;
            private int lastReturned = -1;
            private int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                return cursor < values.size();
            }

            @Override
            public Integer next() {
                checkForComodification();

                if (!hasNext()) {
                    throw new NoSuchElementException();
                }

                lastReturned = cursor;
                return values.get(cursor++);
            }

            @Override
            public void remove() {
                checkForComodification();

                if (lastReturned < 0) {
                    throw new IllegalStateException();
                }

                values.remove(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;

                modCount++;
                expectedModCount = modCount;
            }
        };
    }
}
```

Ba biến trạng thái của iterator có nhiệm vụ khác nhau:

- `cursor` là vị trí của phần tử sẽ được trả về tiếp theo.
- `lastReturned` ghi nhớ vị trí mà lần gọi `next()` gần nhất đã trả về. Giá trị `-1` nghĩa là hiện không có phần tử hợp lệ để xóa.
- `expectedModCount` ghi nhận phiên bản cấu trúc mà iterator đang quan sát. Nếu collection thay đổi từ bên ngoài, giá trị này không còn khớp với `modCount`.

Chi tiết quan trọng nằm ở `remove()`. Khi xóa tại `lastReturned`, các phần tử phía sau dịch sang trái một vị trí. Vì vậy iterator phải đặt `cursor = lastReturned` để lần `next()` tiếp theo đọc đúng phần tử vừa dịch chuyển vào vị trí đó. Nếu quên cập nhật con trỏ, iterator có thể bỏ qua phần tử kế tiếp.

Sau khi iterator tự xóa một phần tử, nó tăng `modCount` và đồng bộ lại `expectedModCount`. Nhờ đó, thao tác xóa hợp lệ của chính iterator không làm nó tự xem mình là đã bị sửa từ bên ngoài.

Ví dụ này minh họa một iterator có hỗ trợ `remove()`. Nó không làm cho `IntSequence` an toàn khi nhiều luồng cùng truy cập. Cơ chế fail-fast chỉ nhằm phát hiện một số thay đổi cấu trúc ngoài dự kiến theo hướng best-effort; không được dùng nó thay cho khóa hoặc một collection đồng thời. `hasNext()` trong ví dụ không kiểm tra `modCount`, tương tự cách một số iterator JDK triển khai; việc phát hiện sửa đổi không phải bảo đảm tuyệt đối tại mọi lời gọi.

## 4. Tạo dữ liệu thực tế và dữ liệu tham chiếu độc lập

Trong kiểm thử, không lấy kết quả kỳ vọng bằng cách gọi chính iterator đang được kiểm tra. Làm như vậy sẽ khiến phép kiểm tra chỉ xác nhận iterator đồng ý với chính nó.

Có thể dùng hai hàm hỗ trợ: một hàm tạo collection tùy chỉnh từ danh sách đầu vào, một hàm thu thập các phần tử của bất kỳ `Iterable` nào thành danh sách.

```java
import java.util.ArrayList;
import java.util.List;

final class IntSequenceTestSupport {
    private IntSequenceTestSupport() {}

    static IntSequence sequenceOf(List<Integer> input) {
        IntSequence sequence = new IntSequence();

        for (int value : input) {
            sequence.add(value);
        }

        return sequence;
    }

    static List<Integer> collect(Iterable<Integer> source) {
        List<Integer> result = new ArrayList<>();

        for (int value : source) {
            result.add(value);
        }

        return result;
    }
}
```

Mỗi lần gọi `sequenceOf(input)` tạo một đối tượng riêng. Danh sách tham chiếu cũng phải là bản sao riêng, để thao tác xóa trên phía này không ảnh hưởng đến phía còn lại.

Đặt `IntSequenceTestSupport` trong cùng package với `IntSequence`. Các lớp kiểm thử bên dưới là những ví dụ test riêng, dùng chung fixture này; mỗi lớp có thể nằm trong một tệp test tương ứng.

Các ví dụ dùng `List.of()`, có từ Java 9. Với JDK cũ hơn, có thể thay bằng `Arrays.asList()` hoặc tạo `ArrayList` rồi thêm phần tử.

Với đầu vào `[5, -1, 5, 0]`, mô hình tham chiếu là một `ArrayList` chứa đúng bốn giá trị theo thứ tự đó. Kết quả của iterator tùy chỉnh phải bằng danh sách tham chiếu. Phần tử trùng lặp `5` cần xuất hiện hai lần; kiểm thử này phát hiện cả lỗi làm mất phần tử trùng và lỗi đổi thứ tự.

## 5. Đối chiếu kết quả của một lượt duyệt

Bài kiểm thử đầu tiên so sánh toàn bộ chuỗi phần tử mà iterator tùy chỉnh trả về với danh sách tham chiếu. Bộ dữ liệu nên bao gồm số âm, số không, giá trị lặp và các phần tử ở đầu/cuối.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceTest {
    @Test
    void customIteratorMatchesReferenceSequence() {
        List<Integer> input = List.of(5, -1, 5, 0);

        IntSequence actual = IntSequenceTestSupport.sequenceOf(input);
        List<Integer> reference = new ArrayList<>(input);

        assertEquals(reference, IntSequenceTestSupport.collect(actual));
    }
}
```

Phép so sánh danh sách kiểm tra đồng thời số lượng phần tử, giá trị và thứ tự. Nếu chỉ so sánh tổng các phần tử, hai kết quả sai vẫn có thể có cùng tổng. Ví dụ `[1, 2, 3]` và `[3, 2, 1]` có tổng bằng nhau nhưng thứ tự duyệt khác nhau; `[1, 1, 4]` và `[1, 2, 3]` cũng có cùng tổng nhưng nội dung khác nhau.

Khi thứ tự không thuộc hợp đồng, hãy so sánh theo đặc tính phù hợp như tập giá trị hoặc số lần xuất hiện của từng giá trị. Không tự sắp xếp kết quả trước khi so sánh nếu thứ tự thực sự là một phần của API.

## 6. Kiểm tra trạng thái rỗng, phần tử cuối và lời gọi lặp

Các trường hợp biên thường làm lộ lỗi con trỏ. Một iterator đúng cần xử lý collection rỗng, collection một phần tử và trạng thái ngay sau khi đọc phần tử cuối.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceBoundaryTest {
    @Test
    void emptySequenceHasNoNextElement() {
        Iterator<Integer> it = IntSequenceTestSupport.sequenceOf(List.of()).iterator();

        assertFalse(it.hasNext());
        assertThrows(NoSuchElementException.class, it::next);
    }

    @Test
    void repeatedHasNextDoesNotConsumeElement() {
        Iterator<Integer> it = IntSequenceTestSupport.sequenceOf(List.of(42)).iterator();

        assertTrue(it.hasNext());
        assertTrue(it.hasNext());
        assertEquals(42, it.next());
        assertFalse(it.hasNext());
        assertThrows(NoSuchElementException.class, it::next);
    }
}
```

Kiểm thử gọi `hasNext()` hai lần trước `next()` giúp xác nhận phương thức kiểm tra không làm tiêu thụ phần tử. Kiểm thử gọi `next()` sau khi hết dữ liệu xác nhận đúng ngoại lệ theo hợp đồng.

Có thể mở rộng dữ liệu theo nhiều kích thước. Một vòng lặp kiểm thử từ độ dài 0 đến 100 với dữ liệu có số âm và giá trị trùng giúp kiểm tra nhiều trạng thái con trỏ hơn một ví dụ cố định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceGeneratedInputTest {
    @Test
    void matchesReferenceForManyInputLengths() {
        for (int length = 0; length <= 100; length++) {
            List<Integer> input = new ArrayList<>();

            for (int i = 0; i < length; i++) {
                input.add((i * 37 % 23) - 11);
            }

            IntSequence actual = IntSequenceTestSupport.sequenceOf(input);
            assertEquals(input, IntSequenceTestSupport.collect(actual), "length=" + length);
        }
    }
}
```

Dữ liệu được tạo theo công thức cố định nên kiểm thử có thể lặp lại. Công thức tạo cả số âm và giá trị lặp, giúp tránh chỉ kiểm tra một dãy tăng đơn giản. Khi kiểm thử thất bại, thông báo độ dài giúp khoanh vùng đầu vào gây lỗi.

## 7. Đối chiếu thao tác xóa với iterator chuẩn

Kiểm tra chỉ đọc chưa đủ nếu iterator hỗ trợ `remove()`. Cần so sánh cùng một chuỗi thao tác trên iterator tùy chỉnh và iterator của `ArrayList`.

Ví dụ tiếp theo duyệt danh sách và xóa các số chẵn. Sau mỗi lần đọc, kiểm thử so sánh giá trị mà hai iterator trả về. Nếu giá trị chẵn, cả hai phía cùng xóa phần tử vừa đọc. Cuối cùng, danh sách còn lại phải giống nhau.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceRemovalTest {
    @Test
    void removalMatchesArrayListIteratorModel() {
        List<Integer> input = List.of(1, 2, 3, 4, 5, 6);

        IntSequence actual = IntSequenceTestSupport.sequenceOf(input);
        List<Integer> reference = new ArrayList<>(input);

        Iterator<Integer> actualIt = actual.iterator();
        Iterator<Integer> referenceIt = reference.iterator();

        while (actualIt.hasNext() && referenceIt.hasNext()) {
            Integer actualValue = actualIt.next();
            Integer referenceValue = referenceIt.next();

            assertEquals(referenceValue, actualValue);

            if (actualValue % 2 == 0) {
                actualIt.remove();
                referenceIt.remove();
            }
        }

        assertFalse(actualIt.hasNext());
        assertFalse(referenceIt.hasNext());
        assertEquals(reference, IntSequenceTestSupport.collect(actual));
    }
}
```

Phép thử này có ý nghĩa hơn việc chỉ kiểm tra danh sách cuối. So sánh từng giá trị trong quá trình duyệt sẽ phát hiện iterator trả về sai phần tử ngay tại thời điểm sai lệch xảy ra. So sánh trạng thái cuối xác nhận thao tác xóa đã cập nhật collection đúng.

Cần kiểm tra thêm các trạng thái gọi `remove()` không hợp lệ:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceRemoveStateTest {
    @Test
    void removeRequiresOneUnremovedNextCall() {
        Iterator<Integer> it = IntSequenceTestSupport
            .sequenceOf(List.of(10, 20, 30)).iterator();

        assertThrows(IllegalStateException.class, it::remove);

        assertEquals(10, it.next());
        it.remove();

        assertThrows(IllegalStateException.class, it::remove);
        assertEquals(20, it.next());
    }
}
```

Sau khi xóa phần tử đầu tiên, phần tử `20` phải là phần tử tiếp theo. Đây là trường hợp kiểm tra trực tiếp việc đặt lại `cursor` trong cài đặt mẫu. Nếu con trỏ vẫn giữ giá trị cũ sau khi xóa, iterator có thể nhảy qua `20`.

Với dữ liệu có nhiều phần tử liên tiếp thỏa điều kiện xóa, chẳng hạn `[2, 4, 6, 7]`, hãy chắc chắn iterator không bỏ qua các phần tử bị dịch chuyển vào vị trí vừa xóa. Kiểm thử đối chiếu với mô hình tham chiếu có thể thay đổi đầu vào để bao gồm trường hợp này.

## 8. Kiểm tra nhiều iterator và thay đổi collection

Nếu đối tượng triển khai `Iterable` hứa hỗ trợ nhiều lượt duyệt, mỗi lần gọi `iterator()` cần có trạng thái độc lập. Một iterator tiến lên không được làm iterator khác tiến theo.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceIndependentIteratorTest {
    @Test
    void iteratorsHaveIndependentPositions() {
        IntSequence sequence = IntSequenceTestSupport.sequenceOf(List.of(1, 2, 3));

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertEquals(1, first.next());
        assertEquals(1, second.next());
        assertEquals(2, first.next());
        assertEquals(2, second.next());
    }
}
```

Thay đổi collection từ bên ngoài khi iterator còn hoạt động phải được kiểm tra theo hợp đồng đã chọn. Với `IntSequence`, việc thêm phần tử làm thay đổi cấu trúc và lần gọi `next()` kế tiếp phải phát hiện sự không khớp phiên bản:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IntSequenceModificationTest {
    @Test
    void detectsExternalStructuralModification() {
        IntSequence sequence = IntSequenceTestSupport.sequenceOf(List.of(1, 2));
        Iterator<Integer> it = sequence.iterator();

        assertEquals(1, it.next());
        sequence.add(3);

        assertThrows(
            ConcurrentModificationException.class,
            it::next
        );
    }
}
```

Fail-fast là cơ chế phát hiện lỗi best-effort. Java không bảo đảm mọi thay đổi đồng thời đều luôn dẫn đến `ConcurrentModificationException`. Vì vậy, kiểm thử này xác nhận hành vi của cài đặt mẫu trong tình huống thay đổi tuần tự có thể tái hiện, không chứng minh iterator an toàn với nhiều luồng.

Nếu API chọn snapshot iterator, mô hình tham chiếu phải giữ bản chụp tại thời điểm tạo iterator. Nếu API chọn weakly consistent iterator, kiểm thử phải dựa trên các bảo đảm được công bố, chẳng hạn không phát sinh ngoại lệ do sửa đổi đồng thời và có thể quan sát một phần cập nhật. Không áp đặt mô hình fail-fast của `ArrayList` lên collection có hợp đồng khác.

## 9. Mở rộng đối chiếu cho ListIterator

`ListIterator` bổ sung duyệt hai chiều và thao tác `add()`, `set()`. Khi tự cài đặt giao diện này, cần kiểm tra cả hướng tiến lẫn hướng lùi, cũng như ý nghĩa của vị trí con trỏ.

Các hành vi cần đối chiếu gồm:

- `next()` trả về phần tử ở vị trí hiện tại rồi tiến con trỏ.
- `previous()` lùi con trỏ rồi trả về phần tử ở vị trí mới.
- `nextIndex()` và `previousIndex()` phản ánh vị trí theo hợp đồng.
- `set(E)` thay phần tử được trả về gần nhất bởi `next()` hoặc `previous()`, nếu thao tác được hỗ trợ.
- `add(E)` chèn phần tử tại vị trí con trỏ và làm mất quyền gọi `set()` hoặc `remove()` cho phần tử trước đó theo hợp đồng.

Một cách kiểm thử là tạo danh sách tùy chỉnh và một `ArrayList` tham chiếu có cùng dữ liệu, rồi chạy cùng chuỗi lời gọi `next()`, `previous()`, `add()`, `set()` trên hai phía. Sau từng bước, so sánh giá trị trả về và các chỉ số; cuối cùng so sánh toàn bộ danh sách.

Không nên chỉ so sánh trạng thái cuối. Hai iterator có thể tạo ra danh sách cuối giống nhau nhưng trả về phần tử sai ở một bước trung gian. Ghi lại dấu vết thao tác (operation trace) và đối chiếu sau mỗi bước giúp định vị lỗi chính xác hơn.

## 10. Tạo kiểm thử dựa trên mô hình và dữ liệu sinh

Khi logic iterator có nhiều trạng thái, có thể mô tả kiểm thử như một chuỗi thao tác. Mỗi thao tác được áp dụng lên đối tượng tùy chỉnh và mô hình tham chiếu. Sau mỗi bước, so sánh kết quả hoặc trạng thái quan sát được.

Ví dụ, một bộ thao tác có thể gồm:

| Thao tác | Phía iterator tùy chỉnh | Phía tham chiếu |
|---|---|---|
| Tạo iterator | Gọi `sequence.iterator()` | Gọi `reference.iterator()` |
| Kiểm tra còn phần tử | Gọi `hasNext()` | Gọi `hasNext()` |
| Đọc phần tử | Gọi `next()` | Gọi `next()` |
| Xóa phần tử vừa đọc | Gọi `remove()` | Gọi `remove()` |
| Thêm phần tử trước khi tạo iterator mới | Gọi `sequence.add(value)` | Gọi `reference.add(value)` |
| Kết thúc lượt duyệt | Thu thập kết quả còn lại | Đọc trạng thái danh sách tham chiếu |

Với kiểm thử sinh dữ liệu, nên bắt đầu bằng một tập thao tác hợp lệ và có seed cố định. Khi phát hiện sai lệch, lưu lại đầu vào và chuỗi thao tác để biến nó thành một kiểm thử hồi quy. Nếu dùng thư viện property-based testing, cần cấu hình để lỗi có thể tái hiện và thu nhỏ được về một chuỗi thao tác tối thiểu.

Một cách tiếp cận thực tế là kết hợp ba lớp kiểm thử:

1. **Ví dụ cố định:** bao phủ các trường hợp dễ hiểu như rỗng, một phần tử, trùng lặp, xóa đầu/cuối và gọi sai thứ tự.
2. **Đối chiếu mô hình:** chạy cùng thao tác trên iterator tùy chỉnh và iterator tham chiếu, so sánh từng kết quả.
3. **Dữ liệu sinh:** tạo nhiều đầu vào và chuỗi thao tác có kiểm soát để tìm tổ hợp trạng thái khó dự đoán.

Dữ liệu sinh không thay thế các trường hợp cố định. Những trường hợp biên quan trọng nên có tên kiểm thử riêng để khi đọc báo cáo, người bảo trì biết hợp đồng nào đang được xác nhận.

## 11. Những giới hạn của mô hình tham chiếu

Một mô hình tham chiếu cũng có thể sai hoặc không phù hợp với hợp đồng đang kiểm tra. Trước khi tin vào kết quả, hãy tự hỏi:

- Mô hình có thực hiện cùng ngữ nghĩa thứ tự, phần tử trùng lặp và xóa không?
- Mô hình có dùng chung thuật toán hoặc trạng thái với cài đặt tùy chỉnh không?
- Phép so sánh có quan sát cả kết quả trung gian, ngoại lệ và trạng thái cuối không?
- Mô hình có phù hợp với chính sách thay đổi collection và truy cập đồng thời không?
- Đầu vào có bao phủ các giá trị biên và kích thước có ý nghĩa không?

Không phải mọi iterator đều có thể đối chiếu trực tiếp với `ArrayList`. Một iterator đọc từ tệp, luồng mạng hoặc truy vấn cơ sở dữ liệu có thể chỉ cho phép đọc một lần. Một iterator snapshot có ngữ nghĩa khác iterator fail-fast. Khi đó, cần tạo mô hình tham chiếu phù hợp với nguồn dữ liệu và hợp đồng đã công bố.

Ngoài ra, kiểm thử đối chiếu xác nhận hành vi với tập đầu vào đã chạy. Nó không chứng minh mọi đầu vào đều đúng, cũng không đo hiệu năng. Hãy dùng kiểm thử đơn vị và kiểm thử sinh dữ liệu để tăng độ bao phủ; dùng benchmark riêng khi cần đánh giá tốc độ.

## 12. Quy trình áp dụng trong dự án

Khi bổ sung một iterator tùy chỉnh vào dự án Java, có thể thực hiện theo trình tự sau:

1. **Viết hợp đồng:** xác định thứ tự, khả năng duyệt lại, hỗ trợ `remove()`, hành vi khi hết dữ liệu và chính sách khi collection thay đổi.
2. **Chọn mô hình tham chiếu:** dùng `List`/iterator chuẩn hoặc một mô hình đơn giản khác có ngữ nghĩa tương ứng.
3. **Tạo đầu vào chung:** xây dựng hai đối tượng riêng từ cùng dữ liệu để tránh chia sẻ trạng thái.
4. **So sánh lượt đọc:** kiểm tra từng phần tử và thứ tự, không chỉ so sánh tổng hoặc kích thước.
5. **So sánh thao tác thay đổi:** áp dụng cùng thao tác xóa hoặc cập nhật và kiểm tra trạng thái cuối.
6. **Kiểm tra trường hợp biên:** rỗng, một phần tử, trùng lặp, gọi lặp `hasNext()`, gọi `next()` sau khi hết và gọi `remove()` sai thời điểm.
7. **Kiểm tra thay đổi nguồn:** xác nhận hành vi đúng với hợp đồng fail-fast, snapshot hoặc weakly consistent đã chọn.
8. **Lưu lỗi thành hồi quy:** khi phát hiện sai lệch, lưu dữ liệu và chuỗi thao tác gây lỗi thành một kiểm thử cố định.

Một iterator đáng tin cậy không chỉ trả về đúng phần tử trong ví dụ đơn giản. Nó duy trì hợp đồng qua toàn bộ chuỗi lời gọi, kể cả khi người gọi kiểm tra nhiều lần, xóa phần tử, tạo iterator thứ hai hoặc gặp collection rỗng. Đối chiếu với một mô hình kết quả tham chiếu biến những yêu cầu đó thành phép kiểm tra có thể lặp lại, giúp người học tự tin rằng cài đặt Iterator của mình hoạt động đúng với nhiều trạng thái sử dụng.

