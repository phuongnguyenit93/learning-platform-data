# Kiểm thử remove() trước next(), gọi hai lần và gọi sau next() mới

Iterator không chỉ quy định cách lấy phần tử tiếp theo mà còn quy định chính xác thời điểm được phép xóa phần tử vừa duyệt. Với một iterator hỗ trợ remove(), thao tác này chỉ hợp lệ sau khi next() trả về một phần tử và chỉ được thực hiện một lần cho phần tử đó. Gọi remove() quá sớm hoặc gọi lại mà chưa lấy phần tử mới phải tạo ra IllegalStateException.

Kiểm thử các chuyển trạng thái này giúp phát hiện lỗi phổ biến trong iterator tự cài đặt: xóa nhầm phần tử, cho phép xóa cùng một phần tử nhiều lần, hoặc quên mở lại quyền xóa sau lần next() tiếp theo. Bài học thuộc phạm vi áp dụng mẫu Iterator: người dùng làm việc với hợp đồng duyệt mà không cần biết cấu trúc lưu trữ bên trong, còn người cài đặt phải duy trì đúng trạng thái của con trỏ.

## Mục tiêu

Sau bài học, người học có thể:

- Nêu điều kiện hợp lệ của Iterator.remove() theo hợp đồng Java.
- Phân biệt IllegalStateException với UnsupportedOperationException khi kiểm thử remove().
- Viết kiểm thử cho remove() trước next(), remove() hai lần liên tiếp và remove() sau next() mới.
- Kiểm tra ảnh hưởng của hasNext() và trường hợp xóa phần tử cuối cùng.
- Dùng cùng bộ kiểm thử hợp đồng để đánh giá iterator tự cài đặt.

## 1. Hợp đồng trạng thái của remove()

Theo hợp đồng của java.util.Iterator, remove() xóa phần tử cuối cùng được trả về bởi next(). Mỗi lần gọi next() thành công chỉ cho phép tối đa một lần gọi remove() tương ứng. Nếu chưa gọi next(), hoặc đã gọi remove() sau lần next() gần nhất, remove() phải ném IllegalStateException.

Có hai điều kiện độc lập cần kiểm tra:

1. Iterator phải hỗ trợ thao tác xóa. Đây là thao tác tùy chọn; iterator không hỗ trợ có thể ném UnsupportedOperationException.
2. Nếu iterator hỗ trợ xóa, trạng thái hiện tại phải cho phép xóa phần tử vừa trả về. Nếu không, lời gọi ném IllegalStateException.

Vì vậy, khi kiểm tra IllegalStateException, hãy dùng một iterator đã biết là hỗ trợ remove(), chẳng hạn iterator của ArrayList. Nếu dùng iterator của collection không sửa được, UnsupportedOperationException có thể xuất hiện trước khi bài kiểm thử xác nhận điều kiện trạng thái.

### Máy trạng thái tối thiểu

| Tình huống | remove() có hợp lệ? | Kết quả mong đợi với iterator hỗ trợ xóa |
|---|---|---|
| Vừa tạo iterator, chưa gọi next() | Không | IllegalStateException |
| next() trả về phần tử A | Có | Xóa A |
| Đã xóa A, chưa gọi next() tiếp | Không | IllegalStateException |
| next() tiếp theo trả về phần tử B | Có | Xóa B |
| Đã gọi hasNext() sau next(), chưa gọi next() mới | Vẫn có | Xóa phần tử đã được next() trả về gần nhất |
| next() trả về phần tử cuối, hasNext() là false | Có | Vẫn xóa được phần tử cuối |

Có thể mô tả trạng thái bằng một cờ khái niệm `canRemove`:

- Khi iterator được tạo, `canRemove` là false.
- Sau mỗi lần next() trả về thành công, `canRemove` trở thành true.
- Sau khi remove() thành công, `canRemove` trở lại false.
- hasNext() chỉ kiểm tra còn phần tử hay không; nó không thay đổi quyền xóa.

Đây là cách mô tả hành vi quan sát được. Khi cài đặt, tên biến và cấu trúc lưu trạng thái có thể khác, miễn là mọi thao tác tuân thủ hợp đồng.

## 2. Chuẩn bị bộ kiểm thử JUnit 5

Ví dụ dưới đây dùng ArrayList làm nguồn vì iterator của ArrayList hỗ trợ remove(). Mỗi bài kiểm thử tạo collection và iterator riêng để trạng thái của một ca không ảnh hưởng ca khác.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

import org.junit.jupiter.api.Test;
~~~

Các kiểm thử tập trung vào kết quả công khai: ngoại lệ được ném, phần tử nào còn trong collection và iterator có cho phép xóa phần tử tiếp theo sau một lần next() mới hay không. Không cần truy cập biến nội bộ như cursor hoặc lastReturned.

## 3. Kiểm thử remove() trước next()

Ngay sau khi tạo iterator, chưa có phần tử nào được trả về bởi next(). Vì vậy, không tồn tại phần tử hợp lệ để remove().

~~~java
class IteratorRemoveContractTest {

    @Test
    void removeBeforeNextThrowsIllegalStateException() {
        List<String> values =
                new ArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("A", "B"), values);

        // Lượt duyệt vẫn bắt đầu từ phần tử đầu tiên.
        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals(Arrays.asList("B"), values);
    }
}
~~~

Ca kiểm thử xác nhận ba điểm:

- remove() trước next() ném IllegalStateException.
- Collection không bị xóa phần tử nào bởi lời gọi không hợp lệ.
- Với ArrayList, iterator vẫn có thể tiếp tục từ phần tử đầu tiên và xóa phần tử đó sau khi next() trả về thành công.

Điểm cuối kiểm tra tính nhất quán của iterator cụ thể đang được thử. Khi viết bộ kiểm thử cho iterator tự cài đặt, đây là phép thử hữu ích để phát hiện việc cập nhật trạng thái sai dù thao tác xóa đã bị từ chối.

## 4. Kiểm thử gọi remove() hai lần liên tiếp

Sau khi next() trả về A, lần remove() đầu tiên xóa A. Lần remove() thứ hai không có next() mới ở giữa nên không được xóa B. Nó phải ném IllegalStateException và giữ nguyên các phần tử còn lại.

~~~java
class IteratorRemoveTwiceTest {

    @Test
    void secondRemoveWithoutAnotherNextThrowsIllegalStateException() {
        List<String> values =
                new ArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals(Arrays.asList("B", "C"), values);

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("B", "C"), values);
    }
}
~~~

Nếu iterator tự cài đặt quên đặt lại trạng thái sau khi xóa, lần remove() thứ hai có thể xóa nhầm B. Kiểm tra collection sau ngoại lệ giúp phát hiện lỗi này, thay vì chỉ xác nhận rằng một ngoại lệ đã xuất hiện.

## 5. Kiểm thử remove() sau next() mới

Một lần next() thành công tiếp theo mở ra quyền xóa cho phần tử vừa trả về. Sau khi xóa A, iterator tiếp tục trả về B; remove() lúc này phải xóa B thành công.

~~~java
class IteratorRemoveAfterNextTest {

    @Test
    void anotherNextAllowsRemovingTheNewlyReturnedElement() {
        List<String> values =
                new ArrayList<>(Arrays.asList("A", "B", "C"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals(Arrays.asList("B", "C"), values);

        assertEquals("B", iterator.next());
        iterator.remove();
        assertEquals(Arrays.asList("C"), values);
    }
}
~~~

Đây là ca kiểm thử quan trọng để tránh cách sửa sai thường gặp: sau khi remove() thành công, cài đặt đặt trạng thái không thể xóa vĩnh viễn. Trạng thái phải được mở lại mỗi khi next() trả về phần tử mới.

## 6. Kiểm tra hasNext() không làm mất quyền xóa

hasNext() chỉ trả lời câu hỏi còn phần tử tiếp theo hay không. Nó không lấy phần tử, không di chuyển con trỏ và không thay đổi phần tử được trả về gần nhất. Vì vậy, gọi hasNext() một hoặc nhiều lần sau next() không làm mất quyền remove().

~~~java
class IteratorRemoveAfterHasNextTest {

    @Test
    void hasNextDoesNotInvalidateTheLastReturnedElement() {
        List<String> values =
                new ArrayList<>(Arrays.asList("A", "B"));
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());

        iterator.remove();
        assertEquals(Arrays.asList("B"), values);
    }
}
~~~

Kiểm thử này giúp phát hiện cài đặt vô tình cập nhật trạng thái xóa trong hasNext(). Trạng thái xóa chỉ thay đổi khi next() trả về một phần tử thành công hoặc khi remove() xóa phần tử đó thành công.

## 7. Kiểm tra xóa phần tử cuối cùng

Không cần phải còn phần tử tiếp theo mới được gọi remove(). Điều kiện là next() đã trả về một phần tử và phần tử đó chưa bị xóa. Do đó, sau khi lấy phần tử cuối cùng, hasNext() có thể trả về false nhưng remove() vẫn hợp lệ.

~~~java
class IteratorRemoveLastElementTest {

    @Test
    void canRemoveLastReturnedElementWhenThereIsNoNextElement() {
        List<String> values =
                new ArrayList<>(Arrays.asList("only"));
        Iterator<String> iterator = values.iterator();

        assertEquals("only", iterator.next());
        assertFalse(iterator.hasNext());

        iterator.remove();
        assertTrue(values.isEmpty());
    }
}
~~~

Nếu cài đặt gắn quyền xóa với kết quả hasNext(), nó có thể từ chối xóa phần tử cuối. Ca kiểm thử này tách bạch hai trạng thái: còn phần tử để lấy tiếp và có phần tử vừa lấy đủ điều kiện để xóa.

## 8. Phân biệt IllegalStateException và UnsupportedOperationException

Hai ngoại lệ này biểu thị hai vấn đề khác nhau:

| Ngoại lệ | Ý nghĩa | Cách tạo ca kiểm thử |
|---|---|---|
| IllegalStateException | Iterator có hỗ trợ remove(), nhưng chưa có phần tử hợp lệ để xóa hoặc phần tử vừa trả về đã bị xóa | Dùng iterator của ArrayList; gọi trước next() hoặc gọi remove() hai lần liên tiếp |
| UnsupportedOperationException | Iterator không hỗ trợ thao tác xóa | Dùng iterator của collection không sửa được và gọi remove() sau next() |

Ví dụ kiểm tra iterator của danh sách chỉ đọc:

~~~java
@Test
void unmodifiableListIteratorDoesNotSupportRemove() {
    List<String> backing =
            new ArrayList<>(Arrays.asList("A", "B"));
    List<String> readOnly = Collections.unmodifiableList(backing);
    Iterator<String> iterator = readOnly.iterator();

    assertEquals("A", iterator.next());
    assertThrows(UnsupportedOperationException.class, iterator::remove);
    assertEquals(Arrays.asList("A", "B"), backing);
}
~~~

Không viết một kiểm thử duy nhất chấp nhận cả hai ngoại lệ cho cùng một iterator rồi xem đó là kiểm tra hợp đồng đầy đủ. Cách đó che khuất việc cài đặt có thực hiện đúng điều kiện trạng thái hay không. Trước khi kiểm thử, phải biết iterator đang thử có hỗ trợ remove() hay không.

## 9. Áp dụng bộ kiểm thử cho iterator tự cài đặt

Khi tự cài đặt Iterator cho một collection, hãy giữ nguyên các tình huống và thay phần tạo iterator bằng đối tượng cần kiểm thử. Ví dụ, nếu collection của bạn có phương thức iterator(), fixture sẽ tạo collection đó, lấy iterator từ nó và giữ tham chiếu tới collection để kiểm tra kết quả sau remove().

Một bộ kiểm thử hợp đồng nên xác nhận tối thiểu:

1. remove() trước next() ném IllegalStateException.
2. next() rồi remove() xóa đúng phần tử vừa trả về.
3. remove() lần thứ hai khi chưa next() mới ném IllegalStateException và không xóa phần tử kế tiếp.
4. next() mới cho phép remove() phần tử mới vừa trả về.
5. hasNext() không làm thay đổi quyền xóa.
6. Phần tử cuối vẫn xóa được sau next(), dù hasNext() trả về false.
7. Nếu thiết kế không hỗ trợ xóa, remove() ném UnsupportedOperationException theo hợp đồng đã chọn.

Không kiểm tra trực tiếp tên biến nội bộ hoặc cấu trúc lưu trữ trong bộ kiểm thử hợp đồng. Một iterator dùng mảng, danh sách liên kết hay cấu trúc khác đều có thể đáp ứng cùng hành vi bên ngoài. Nếu cần kiểm thử thuật toán cập nhật con trỏ bên trong, hãy tách chúng thành kiểm thử đơn vị cho phần cài đặt; bộ kiểm thử hợp đồng vẫn nên tập trung vào hành vi quan sát được.

### Gợi ý tổ chức fixture

Nếu có nhiều lớp iterator cần tuân thủ cùng hợp đồng, có thể tạo một lớp kiểm thử cơ sở hoặc một hàm nhận factory để mỗi lớp cung cấp iterator của nó. Ví dụ khái niệm:

~~~java
private Iterator<String> createIteratorUnderTest() {
    // Thay bằng collection/iterator của lớp đang được kiểm thử.
    return new ArrayList<>(Arrays.asList("A", "B", "C")).iterator();
}
~~~

Trong dự án thật, nên giữ tham chiếu tới collection nguồn nếu cần xác nhận phần tử đã bị xóa khỏi collection. Với iterator chỉ đọc hoặc iterator trên nguồn không sửa được, viết bộ kiểm thử riêng cho UnsupportedOperationException thay vì dùng các ca kiểm thử xóa thành công.

## 10. Những lỗi kiểm thử thường gặp

- **Dùng nguồn không hỗ trợ xóa:** kiểm thử mong IllegalStateException nhưng nhận UnsupportedOperationException. Hãy chọn ArrayList cho các ca kiểm tra trạng thái xóa.
- **Chỉ kiểm tra ngoại lệ:** một lần remove() sai có thể ném đúng ngoại lệ nhưng vẫn làm hỏng trạng thái nội bộ. Hãy kiểm tra collection và hành vi tiếp theo.
- **Gọi next() mới trước lần remove() thứ hai:** thao tác này làm cho lần remove() thứ hai trở thành hợp lệ, nên không còn kiểm tra được lỗi gọi hai lần.
- **Cho rằng hasNext() tiêu thụ phần tử:** hasNext() không thay thế next() và không làm thay đổi quyền xóa.
- **Cho rằng không còn phần tử tiếp theo thì không thể xóa:** remove() áp dụng cho phần tử vừa được next() trả về, kể cả khi đó là phần tử cuối.
- **Dùng một iterator cho nhiều ca kiểm thử:** trạng thái con trỏ và collection đã thay đổi có thể làm kết quả phụ thuộc thứ tự chạy. Mỗi ca nên tạo nguồn và iterator mới.
- **Trộn ngoại lệ trạng thái với ngoại lệ không hỗ trợ:** IllegalStateException và UnsupportedOperationException có nguyên nhân khác nhau, cần ca kiểm thử riêng.

## 11. Bài tập tự kiểm tra

1. Bỏ lời gọi next() trong ca kiểm thử removeBeforeNext. Dự đoán ngoại lệ và xác định collection có thay đổi không.
2. Trong ca kiểm thử gọi remove() hai lần, chèn một lần next() giữa hai lần remove(). Giải thích vì sao kết quả thay đổi.
3. Gọi hasNext() nhiều lần sau next() nhưng trước remove(). Kiểm tra quyền xóa có còn hợp lệ không.
4. Tạo danh sách chỉ có một phần tử. Gọi next(), xác nhận hasNext() là false rồi gọi remove(). Giải thích vì sao thao tác vẫn hợp lệ.
5. Chạy các ca kiểm thử trạng thái trên iterator của ArrayList và ca kiểm thử không hỗ trợ xóa trên Collections.unmodifiableList(). Giải thích vì sao không thể mong hai iterator ném cùng một loại ngoại lệ trong mọi tình huống.
6. Áp dụng các ca kiểm thử trên cho iterator tự cài đặt của bạn. Nếu một ca thất bại, xác định thao tác nào đã cập nhật trạng thái con trỏ hoặc trạng thái cho phép xóa sai thời điểm.

## Kết luận

Với iterator hỗ trợ xóa, mỗi lần next() trả về thành công tạo đúng một cơ hội gọi remove(). Cơ hội đó kết thúc sau khi remove() thành công và được mở lại khi next() tiếp theo trả về phần tử mới. Kiểm thử trước next(), gọi remove() hai lần, gọi lại sau next() mới, cùng các trường hợp hasNext() và phần tử cuối giúp xác nhận hợp đồng này từ góc nhìn người sử dụng API. Tách riêng IllegalStateException và UnsupportedOperationException giúp bộ kiểm thử chỉ ra chính xác loại vi phạm.
