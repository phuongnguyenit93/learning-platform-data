# Khái niệm tập hợp, iterator, con trỏ duyệt và phần tử hiện tại

Trong chương **Bản chất và phạm vi áp dụng mẫu Iterator** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta tìm hiểu cách duyệt tuần tự một tập hợp mà mã sử dụng không cần biết dữ liệu được lưu bằng mảng, danh sách liên kết hay một cấu trúc khác. Để hiểu được lợi ích đó, trước hết cần phân biệt tập hợp, iterator, vị trí con trỏ duyệt và phần tử mà một lần duyệt vừa trả về.

## 1. Tập hợp là nơi chứa dữ liệu cần duyệt

Trong mẫu Iterator, **tập hợp** (aggregate) là đối tượng quản lý một nhóm phần tử và cung cấp cách để truy cập chúng. Tập hợp có thể lưu dữ liệu bằng nhiều cấu trúc khác nhau:

- Mảng hoặc danh sách mảng: phần tử thường được truy cập bằng chỉ số.
- Danh sách liên kết: phần tử được nối với nhau bằng các liên kết giữa nút.
- Tập hợp không trùng lặp: cách tổ chức và thứ tự duyệt phụ thuộc vào kiểu tập hợp.
- Cấu trúc chuyên biệt: cây, đồ thị, hàng đợi, kết quả truy vấn hoặc dữ liệu được tải theo từng trang.

Mã phía sử dụng thường cần biết cách yêu cầu phần tử kế tiếp và khi nào việc duyệt kết thúc. Nó không nhất thiết cần biết tập hợp đang dùng mảng hay danh sách liên kết, hoặc cách cấu trúc đó tìm phần tử tiếp theo.

Trong Java, `Collection<E>` biểu diễn nhiều kiểu tập hợp thông dụng và mở rộng `Iterable<E>`. `Iterable<E>` mô tả khả năng cung cấp một iterator thông qua phương thức `iterator()`. Một đối tượng có thể triển khai `Iterable` mà không cần là `Collection`; ví dụ, một lớp biểu diễn dãy số do ứng dụng tự định nghĩa có thể cho phép duyệt bằng `for-each`.

Không nên đồng nhất mọi nguồn dữ liệu có thể duyệt với `Collection`: mảng Java cũng dùng được trong vòng lặp `for-each`, nhưng bản thân mảng không triển khai `Iterable`. `Map<K, V>` cũng không phải `Collection`; muốn duyệt dữ liệu của nó, ta thường lấy `keySet()`, `values()` hoặc `entrySet()`.

## 2. Iterator là đối tượng điều khiển một lượt duyệt

**Iterator** là đối tượng đại diện cho trạng thái và thao tác của một lượt duyệt qua tập hợp. Nó che giấu chi tiết cách tìm phần tử tiếp theo sau một giao diện nhỏ, nhất quán. Trong Java, giao diện `Iterator<E>` có hai thao tác cốt lõi:

- `hasNext()` cho biết lượt duyệt còn phần tử tiếp theo hay không. Phương thức này không lấy phần tử và không tiến con trỏ.
- `next()` trả về phần tử kế tiếp rồi tiến trạng thái duyệt qua phần tử đó. Nếu không còn phần tử, `next()` phải ném `NoSuchElementException`.

`Iterator<E>` còn khai báo `remove()`, một thao tác tùy chọn để xóa phần tử được trả về gần nhất. Không phải iterator nào cũng hỗ trợ xóa; nếu không hỗ trợ, lời gọi có thể ném `UnsupportedOperationException`. Quy tắc sử dụng `remove()` được trình bày ở phần về thay đổi tập hợp.

Một iterator thường giữ tham chiếu tới tập hợp hoặc nguồn dữ liệu, vị trí duyệt và đôi khi trạng thái phụ như phần tử được trả về gần nhất. Những chi tiết này thuộc về iterator cụ thể; mã sử dụng chỉ làm việc với các thao tác mà giao diện công bố.

### `Iterable` và `Iterator` có vai trò khác nhau

| Thành phần | Vai trò | Câu hỏi mà nó trả lời |
|---|---|---|
| Tập hợp (aggregate) | Quản lý các phần tử | Dữ liệu nào đang được chứa? |
| `Iterable<E>` | Cung cấp iterator | Làm thế nào để bắt đầu một lượt duyệt? |
| `Iterator<E>` | Theo dõi và thực hiện một lượt duyệt | Còn phần tử không, và phần tử kế tiếp là gì? |

Vì vậy, `iterator()` tạo hoặc cung cấp một đối tượng iterator; còn `hasNext()` và `next()` được gọi trên chính iterator đó. Một tập hợp có thể cung cấp nhiều iterator để nhiều lượt duyệt có trạng thái riêng.

## 3. Con trỏ duyệt là vị trí giữa các phần tử

**Con trỏ duyệt** (cursor) biểu diễn vị trí mà iterator sẽ tiếp tục đọc. Cách hình dung hữu ích là xem con trỏ nằm **giữa các phần tử**, thay vì luôn trỏ trực tiếp vào một phần tử. Với dãy `A`, `B`, `C`, trạng thái có thể được minh họa như sau:

```text
Trước lần next() đầu tiên:   ^ A   B   C
Sau next() trả về A:         A   ^ B   C
Sau next() trả về B:         A   B   ^ C
Sau next() trả về C:         A   B   C   ^
```

Ký hiệu `^` chỉ vị trí tiếp theo mà iterator sẽ đọc. Ban đầu nó đứng trước phần tử đầu tiên. Mỗi lần `next()` thành công, iterator trả về phần tử ở vị trí đó rồi chuyển con trỏ qua phía sau phần tử vừa đọc. Khi con trỏ đã qua phần tử cuối cùng, `hasNext()` trả về `false`.

Đây là mô hình khái niệm, không phải yêu cầu mọi iterator phải lưu một chỉ số nguyên. Iterator của mảng có thể dùng chỉ số; iterator của danh sách liên kết có thể giữ tham chiếu tới nút kế tiếp; iterator của cây có thể dùng ngăn xếp để ghi nhớ đường đi; iterator đọc dữ liệu theo trang có thể giữ mã đánh dấu trang tiếp theo.

## 4. Phần tử hiện tại là phần tử vừa được trả về

Trong một lượt duyệt tiến, **phần tử hiện tại** thường được hiểu là phần tử mà lời gọi `next()` gần nhất đã trả về. Khái niệm này cần được phân biệt với vị trí con trỏ:

- Trước lần gọi `next()` đầu tiên, chưa có phần tử nào được trả về.
- Sau khi `next()` trả về `A`, `A` là phần tử vừa được duyệt; con trỏ đã nằm sau `A`.
- Sau lần `next()` kế tiếp, phần tử vừa được duyệt chuyển thành `B`; con trỏ lại tiến thêm một vị trí.
- `hasNext()` chỉ kiểm tra khả năng tiếp tục, không làm thay đổi phần tử vừa được trả về.

Giao diện `Iterator` của Java **không có phương thức `current()`** để hỏi lại phần tử hiện tại. Nếu chương trình cần sử dụng giá trị đó sau khi gọi `next()`, chương trình nên giữ giá trị trả về trong một biến. Không nên giả định iterator luôn lưu một trường `current` có thể truy cập từ bên ngoài.

Ví dụ, sau câu lệnh `Integer value = iterator.next();`, biến `value` giữ phần tử vừa được lấy. Con trỏ bên trong iterator đã chuyển sang vị trí tiếp theo; vì thế `value` và vị trí con trỏ là hai khái niệm khác nhau.

## 5. Cài đặt một iterator đơn giản trong Java

Ví dụ dưới đây định nghĩa `IntSequence`, một tập hợp nhỏ lưu các số nguyên trong mảng. Lớp triển khai `Iterable<Integer>` và trả về một iterator có con trỏ riêng cho mỗi lượt duyệt.

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class IntSequence implements Iterable<Integer> {
    private final int[] values;

    IntSequence(int... values) {
        this.values = values.clone();
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int cursor = 0;

            @Override
            public boolean hasNext() {
                return cursor < values.length;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException("Đã duyệt hết dãy số");
                }

                return values[cursor++];
            }
        };
    }
}
```

Trong ví dụ này:

1. `IntSequence` giữ dữ liệu và triển khai `Iterable<Integer>` để cung cấp khả năng duyệt.
2. Mỗi lần gọi `iterator()`, một đối tượng iterator mới được tạo với `cursor = 0`.
3. `hasNext()` so sánh con trỏ với độ dài mảng mà không thay đổi trạng thái.
4. `next()` kiểm tra còn dữ liệu hay không, lấy phần tử tại `cursor`, rồi tăng `cursor` lên một.
5. Khi đã duyệt hết, `next()` ném `NoSuchElementException` thay vì trả về một giá trị giả như `null` hoặc `0`.

Ta có thể sử dụng iterator trực tiếp:

```java
IntSequence sequence = new IntSequence(10, 20, 30);
Iterator<Integer> iterator = sequence.iterator();

while (iterator.hasNext()) {
    Integer current = iterator.next();
    System.out.println(current);
}
```

Hoặc dùng `for-each` vì `IntSequence` triển khai `Iterable`:

```java
for (Integer value : sequence) {
    System.out.println(value);
}
```

Về ý tưởng, vòng lặp `for-each` lấy một iterator, kiểm tra `hasNext()` và gọi `next()` cho từng phần tử. Người viết vòng lặp không phải tự quản lý chỉ số mảng hay nút của danh sách liên kết. Đây là lợi ích cốt lõi của mẫu Iterator: tách logic duyệt khỏi cách tổ chức dữ liệu.

## 6. Một tập hợp có thể có nhiều iterator độc lập

Trạng thái con trỏ thuộc về từng iterator, không phải một vị trí duyệt toàn cục duy nhất của tập hợp. Ví dụ:

```java
IntSequence sequence = new IntSequence(10, 20, 30);
Iterator<Integer> first = sequence.iterator();
Iterator<Integer> second = sequence.iterator();

System.out.println(first.next());  // 10
System.out.println(first.next());  // 20
System.out.println(second.next()); // 10
```

`first` đã tiến qua hai phần tử, trong khi `second` mới bắt đầu. Việc dùng `first` không tự động di chuyển con trỏ của `second`. Điều này cho phép hai đoạn mã thực hiện các lượt duyệt riêng trên cùng một nguồn dữ liệu.

Tuy nhiên, **trạng thái duyệt độc lập không có nghĩa dữ liệu được sao chép độc lập**. Hai iterator có thể cùng tham chiếu tới một tập hợp nền. Nếu tập hợp thay đổi trong lúc duyệt, kết quả quan sát được phụ thuộc vào hợp đồng của iterator và kiểu tập hợp đó.

## 7. `ListIterator` mở rộng mô hình con trỏ cho danh sách

`Iterator` tiêu chuẩn duyệt theo một chiều. Với `List`, Java còn cung cấp `ListIterator<E>`, cho phép di chuyển tiến và lùi. Con trỏ của `ListIterator` cũng được hiểu là vị trí giữa các phần tử:

- `hasNext()` và `next()` kiểm tra, lấy phần tử theo chiều tiến.
- `hasPrevious()` và `previous()` kiểm tra, lấy phần tử theo chiều lùi.
- `nextIndex()` và `previousIndex()` cho biết chỉ số liên quan đến lần di chuyển kế tiếp.
- `set(value)` thay thế phần tử được trả về gần nhất bởi `next()` hoặc `previous()`.
- `add(value)` chèn phần tử tại vị trí con trỏ.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(
    Arrays.asList("An", "Bình", "Chi")
);

ListIterator<String> cursor = names.listIterator();
String current = cursor.next(); // "An", con trỏ nằm giữa "An" và "Bình"
cursor.set(current.toUpperCase());
cursor.add("Bảo");

System.out.println(names); // [AN, Bảo, Bình, Chi]
```

`ListIterator` hữu ích khi cần duyệt hai chiều hoặc cập nhật danh sách ngay tại vị trí đang duyệt. Nó chỉ áp dụng cho `List`; không phải mọi `Iterable` đều có khái niệm chỉ số hoặc hỗ trợ đi lùi.

## 8. Liên hệ các khái niệm với mẫu thiết kế Iterator

Trong mô tả mẫu thiết kế, các vai trò thường được hiểu như sau:

| Vai trò | Trách nhiệm |
|---|---|
| Aggregate | Định nghĩa cách tạo iterator cho tập hợp. |
| Concrete Aggregate | Lưu trữ dữ liệu cụ thể và tạo iterator phù hợp với cấu trúc đó. |
| Iterator | Công bố các thao tác duyệt mà phía sử dụng cần biết. |
| Concrete Iterator | Quản lý con trỏ, tìm phần tử tiếp theo và xử lý trạng thái của một lượt duyệt. |
| Client | Yêu cầu iterator và sử dụng giao diện duyệt, không phụ thuộc vào cấu trúc lưu trữ bên trong. |

Trong Java, `Iterable` và `Iterator` là các giao diện tiêu chuẩn thường được dùng để hiện thực ý tưởng này. Tuy vậy, mẫu thiết kế Iterator là ý tưởng kiến trúc rộng hơn hai giao diện: một hệ thống khác có thể dùng giao diện duyệt riêng, iterator bất đồng bộ hoặc cơ chế đọc từng trang mà vẫn giữ nguyên mục tiêu tách biệt việc duyệt khỏi việc lưu trữ.

Mẫu này phù hợp khi một cấu trúc dữ liệu cần cung cấp cách duyệt nhất quán, khi muốn hỗ trợ nhiều cách duyệt, hoặc khi cần giữ kín cấu trúc nội bộ. Với kiểu dữ liệu đơn giản đã có cơ chế duyệt chuẩn, nên ưu tiên giao diện có sẵn thay vì tự tạo iterator chỉ để lặp lại chức năng tương tự.

## 9. Thay đổi tập hợp trong lúc duyệt

Iterator và tập hợp có thể cùng tham chiếu tới dữ liệu đang thay đổi. Vì thế, cần hiểu hợp đồng của kiểu iterator cụ thể:

- Với nhiều iterator của các collection thông dụng như `ArrayList`, việc sửa đổi cấu trúc tập hợp trực tiếp trong lúc duyệt có thể khiến iterator fail-fast ném `ConcurrentModificationException` khi phát hiện thay đổi không được thực hiện qua iterator.
- Fail-fast là cơ chế phát hiện lỗi theo hướng best-effort; nó không phải khóa đồng bộ và không bảo đảm phát hiện mọi tranh chấp giữa các luồng.
- Nếu iterator hỗ trợ `remove()`, hãy dùng thao tác đó để xóa phần tử vừa được `next()` trả về. Theo hợp đồng `Iterator`, không thể gọi `remove()` trước lần `next()` thành công hoặc gọi lặp lại hai lần cho cùng một phần tử; các trường hợp sai này dẫn tới `IllegalStateException`.
- Một số iterator không hỗ trợ xóa. Một số collection đồng thời có iterator với hợp đồng khác, chẳng hạn iterator weakly consistent. Không được mặc định mọi iterator đều là snapshot hoặc đều fail-fast.

Khi có nhiều luồng cùng truy cập và thay đổi dữ liệu, cần chọn cấu trúc dữ liệu và cơ chế đồng bộ phù hợp với yêu cầu của ứng dụng. Việc chỉ tạo hai iterator không tự làm cho tập hợp nền an toàn khi truy cập đồng thời.

## 10. Các trường hợp biên cần kiểm tra

Khi tự cài đặt iterator, hãy kiểm tra cả trạng thái dữ liệu lẫn trình tự gọi phương thức:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Tập hợp rỗng | `hasNext()` trả về `false` ngay từ đầu. |
| Tập hợp có một phần tử | `next()` trả về đúng phần tử đó; lần kiểm tra sau trả về `false`. |
| Tập hợp có nhiều phần tử | Mỗi phần tử được trả về đúng một lần theo thứ tự mà iterator quy định. |
| Gọi `hasNext()` nhiều lần liên tiếp | Kết quả không làm con trỏ tiến lên. |
| Gọi `next()` sau khi đã hết phần tử | Ném `NoSuchElementException`. |
| Tạo hai iterator từ cùng một tập hợp | Mỗi iterator bắt đầu và tiến trạng thái riêng. |
| Gọi `remove()` sai thời điểm | Nếu thao tác được hỗ trợ, vi phạm hợp đồng phải được báo bằng `IllegalStateException`. |
| Tập hợp bị sửa trong lúc duyệt | Hành vi phải phù hợp với hợp đồng của kiểu iterator; không tự giả định mọi iterator xử lý giống nhau. |

Ví dụ kiểm tra trường hợp rỗng và đọc quá cuối bằng JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntSequenceTest {
    @Test
    void emptySequenceHasNoNextElement() {
        Iterator<Integer> iterator = new IntSequence().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextReturnsEachElementAndThenEnds() {
        Iterator<Integer> iterator = new IntSequence(7, 9).iterator();

        assertEquals(Integer.valueOf(7), iterator.next());
        assertEquals(Integer.valueOf(9), iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Các bài kiểm tra này xác nhận rằng iterator giữ đúng ranh giới giữa phần tử cuối cùng và trạng thái đã kết thúc. Khi triển khai iterator cho cấu trúc dữ liệu phức tạp hơn, cần bổ sung kiểm thử cho thứ tự duyệt, trạng thái con trỏ khi đi lùi, thao tác cập nhật được hỗ trợ và hành vi khi nguồn dữ liệu thay đổi.

## Ghi nhớ

- Tập hợp quản lý dữ liệu; `Iterable` cung cấp cách tạo iterator; `Iterator` điều khiển một lượt duyệt.
- Con trỏ duyệt là vị trí sẽ đọc tiếp. Trong mô hình duyệt tiến, `next()` trả về phần tử tại vị trí đó rồi tiến con trỏ.
- Phần tử hiện tại theo nghĩa thông dụng là giá trị `next()` vừa trả về. Java `Iterator` không cung cấp phương thức `current()`.
- Mỗi iterator giữ trạng thái duyệt riêng, nhưng nhiều iterator vẫn có thể cùng truy cập một tập hợp nền.
- Luôn tuân theo hợp đồng của iterator cụ thể khi duyệt, xóa hoặc thay đổi tập hợp.
