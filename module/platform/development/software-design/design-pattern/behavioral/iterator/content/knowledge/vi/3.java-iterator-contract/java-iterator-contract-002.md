# `hasNext()`: quan sát khả năng còn phần tử mà không tiến con trỏ

Trong Java, `Iterator<E>` tách việc kiểm tra còn dữ liệu khỏi việc lấy phần tử tiếp theo. `hasNext()` trả lời câu hỏi **lượt duyệt còn phần tử để đọc hay không**; `next()` mới trả phần tử và đưa lượt duyệt tiến lên. Sự tách biệt này cho phép mã khách hàng kiểm tra điều kiện trước khi lấy dữ liệu mà không vô tình bỏ qua phần tử.

Hợp đồng này đặc biệt quan trọng khi tự cài đặt iterator, bọc một iterator khác hoặc đọc dữ liệu theo kiểu trì hoãn. Một lần kiểm tra có thể được gọi nhiều lần trước khi lấy phần tử; các lần kiểm tra đó không được làm thay đổi phần tử mà `next()` kế tiếp sẽ trả về, miễn là nguồn dữ liệu không thay đổi theo cách ảnh hưởng đến lượt duyệt.

Sau bài học này, bạn có thể:

- Giải thích ý nghĩa của `hasNext()` trong hợp đồng `Iterator<E>`.
- Phân biệt kiểm tra khả năng duyệt với thao tác tiêu thụ phần tử.
- Viết iterator có `hasNext()` ổn định khi được gọi lặp lại.
- Nhận diện lỗi bỏ qua phần tử do đọc dữ liệu bên trong `hasNext()` mà không lưu đệm.
- Kiểm thử iterator rỗng, iterator còn phần tử, phần tử `null` và trạng thái đã cạn.

## 1. `hasNext()` trả lời một câu hỏi, không lấy phần tử

Interface `Iterator<E>` định nghĩa hai thao tác cốt lõi:

| Phương thức | Vai trò | Ảnh hưởng đến lượt duyệt |
| --- | --- | --- |
| `hasNext()` | Cho biết còn phần tử để duyệt hay không | Không làm phần tử kế tiếp trở thành phần tử đã được trả cho mã khách hàng |
| `next()` | Trả về phần tử kế tiếp | Tiêu thụ phần tử đó và tiến lượt duyệt |

Theo hợp đồng Java, `hasNext()` trả về `true` nếu lượt duyệt còn phần tử; nói cách khác, khi nguồn không thay đổi, lời gọi `next()` kế tiếp có thể trả về một phần tử thay vì ném `NoSuchElementException`. Nếu không còn phần tử, `hasNext()` trả về `false`.

Ví dụ:

```java
Iterator<String> iterator = ten.iterator();

if (iterator.hasNext()) {
    String tenDauTien = iterator.next();
    xuLy(tenDauTien);
}
```

`hasNext()` chỉ quyết định có nên gọi `next()` hay không. Nếu iterator còn dữ liệu, gọi `hasNext()` một lần hay nhiều lần trước `next()` cũng phải giữ nguyên phần tử tiếp theo mà mã khách hàng sẽ nhận được. Nếu nguồn ổn định và iterator đang ở trước phần tử `A`, chuỗi lời gọi sau phải trả cùng một kết quả kiểm tra và sau đó lấy được `A`:

```java
iterator.hasNext(); // true
iterator.hasNext(); // vẫn true
iterator.hasNext(); // vẫn true
String giaTri = iterator.next(); // vẫn là phần tử A
```

Không nên diễn giải quy tắc này thành yêu cầu rằng phương thức không được thực hiện bất kỳ công việc nội bộ nào. Một iterator đọc tệp, giải mã dữ liệu hoặc bọc một nguồn khác có thể cần đọc trước và lưu một phần tử vào bộ đệm. Điều cần giữ là **vị trí quan sát được của iterator**: phần tử được chuẩn bị phải còn nguyên để `next()` trả về. Phần sau sẽ trình bày cách làm đó.

## 2. Hình dung con trỏ nằm giữa các phần tử

Một mô hình hữu ích là xem con trỏ của iterator nằm giữa hai phần tử. Khi iterator mới được tạo, con trỏ ở trước phần tử đầu tiên. `hasNext()` quan sát xem bên phải con trỏ còn phần tử hay không; `next()` trả phần tử bên phải rồi dịch con trỏ qua phần tử đó.

```text
Danh sách:       [ A ] [ B ] [ C ]
                   ^
Con trỏ mới:     trước A

hasNext()  -> true     (con trỏ vẫn trước A)
hasNext()  -> true     (con trỏ vẫn trước A)
next()     -> A        (con trỏ chuyển tới giữa A và B)
hasNext()  -> true     (con trỏ vẫn trước B)
next()     -> B        (con trỏ chuyển tới giữa B và C)
next()     -> C        (con trỏ ở sau C)
hasNext()  -> false
```

Mô hình này giúp phân biệt rõ hai loại thao tác: kiểm tra trạng thái và chuyển trạng thái. `hasNext()` không làm con trỏ logic vượt qua phần tử kế tiếp. `next()` mới thực hiện bước chuyển đó.

Với `ListIterator<E>`, cách nhìn tương tự cũng hữu ích. `hasNext()` kiểm tra phía trước con trỏ; `hasPrevious()` kiểm tra phía sau. Các phương thức kiểm tra không thay đổi chỉ số vị trí mà `nextIndex()` và `previousIndex()` quan sát được. `next()` và `previous()` mới di chuyển vị trí duyệt.

## 3. Lỗi thường gặp: đọc phần tử trong `hasNext()` rồi bỏ quên nó

Một lỗi dễ mắc khi viết iterator là dùng `next()` của nguồn bên trong `hasNext()` để xem phần tử kế tiếp, nhưng không lưu phần tử đó. Khi mã khách hàng gọi `next()`, nguồn đã tiến qua phần tử cần trả về.

Ví dụ sai:

```java
final class BoDuyetSai<E> implements Iterator<E> {
    private final Iterator<E> nguon;

    BoDuyetSai(Iterator<E> nguon) {
        this.nguon = nguon;
    }

    @Override
    public boolean hasNext() {
        if (!nguon.hasNext()) {
            return false;
        }
        nguon.next(); // Đã tiêu thụ phần tử nhưng không giữ lại
        return nguon.hasNext();
    }

    @Override
    public E next() {
        return nguon.next();
    }
}
```

Nếu nguồn ban đầu là `[A, B, C]`, lần gọi `hasNext()` đầu tiên tiêu thụ `A`. Sau đó `next()` trả về `B`, khiến `A` bị bỏ qua. Nếu gọi `hasNext()` nhiều lần, iterator còn có thể bỏ qua nhiều phần tử hơn. Kết quả là mã khách hàng không còn quan sát được chuỗi dữ liệu mà nguồn cung cấp.

Một biến thể khác của cùng lỗi là tăng chỉ số trong `hasNext()`:

```java
// Sai: mỗi lần kiểm tra lại làm chỉ số tiến lên.
public boolean hasNext() {
    return ++chiSo < phanTu.length;
}
```

Phương thức kiểm tra không được tự dịch chuyển con trỏ logic. Nếu cần đọc trước phần tử để quyết định có dữ liệu hay không, phải lưu phần tử đó và trả lại nó khi `next()` được gọi.

## 4. Đọc trước có lưu đệm: cách cài đặt hợp lệ

Một iterator bọc nguồn khác có thể cần biết trước phần tử kế tiếp. Ví dụ, một bộ lọc phải đọc qua các phần tử không phù hợp để tìm phần tử đầu tiên thỏa điều kiện. Trong trường hợp này, iterator có thể tiêu thụ nguồn bên trong, nhưng cần lưu phần tử tìm được vào bộ đệm. Các lần gọi `hasNext()` tiếp theo sẽ kiểm tra bộ đệm thay vì đọc thêm.

Ví dụ dưới đây bọc một iterator và giữ tối đa một phần tử đã đọc trước:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IteratorDemTruoc<E> implements Iterator<E> {
    private final Iterator<E> nguon;
    private boolean daChuanBi;
    private E phanTuKeTiep;

    public IteratorDemTruoc(Iterator<E> nguon) {
        this.nguon = nguon;
    }

    @Override
    public boolean hasNext() {
        if (!daChuanBi && nguon.hasNext()) {
            phanTuKeTiep = nguon.next();
            daChuanBi = true;
        }
        return daChuanBi;
    }

    @Override
    public E next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }

        E ketQua = phanTuKeTiep;
        phanTuKeTiep = null;
        daChuanBi = false;
        return ketQua;
    }
}
```

Hai trường `daChuanBi` và `phanTuKeTiep` phối hợp để phân biệt hai trạng thái:

- `daChuanBi == false`: bộ đệm chưa có phần tử. `hasNext()` có thể hỏi nguồn và đọc trước một phần tử nếu nguồn còn dữ liệu.
- `daChuanBi == true`: bộ đệm đang giữ phần tử kế tiếp. `hasNext()` chỉ trả về `true`, không đọc thêm từ nguồn; `next()` lấy phần tử trong bộ đệm rồi xóa trạng thái đã chuẩn bị.

Ở đây, iterator nguồn đã tiến lên khi `hasNext()` đọc trước. Tuy nhiên, iterator bọc vẫn chưa trả phần tử đó cho mã khách hàng; phần tử nằm trong bộ đệm cho đến khi `next()` được gọi. Vì vậy, con trỏ logic của iterator bọc vẫn giữ đúng hợp đồng. Biến boolean riêng cũng rất quan trọng: `null` có thể là một phần tử hợp lệ, nên không thể dùng riêng `phanTuKeTiep == null` để biểu thị bộ đệm rỗng.

Ví dụ sử dụng:

```java
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;

List<String> duLieu = Arrays.asList("An", "Binh", "Chi");
Iterator<String> iterator =
    new IteratorDemTruoc<>(duLieu.iterator());

System.out.println(iterator.hasNext()); // true
System.out.println(iterator.hasNext()); // true, không đọc thêm
System.out.println(iterator.next());    // An
System.out.println(iterator.next());    // Binh
```

Lớp ví dụ này không triển khai `remove()`, vì vậy giữ hành vi mặc định không hỗ trợ xóa của `Iterator`. Nếu một iterator bọc muốn hỗ trợ `remove()`, thiết kế phải xác định rõ thao tác xóa tác động đến phần tử nào khi bộ đệm đang chứa một phần tử đã đọc trước. Không nên tùy tiện ủy quyền `remove()` cho nguồn vì phần tử cuối cùng mà nguồn trả về có thể đang nằm trong bộ đệm chứ chưa được iterator bọc trả cho khách hàng.

## 5. `hasNext()` trong vòng lặp và các API Java

Vòng lặp `while` thể hiện đúng vai trò của hai phương thức:

```java
Iterator<Integer> iterator = cacSo.iterator();

while (iterator.hasNext()) {
    Integer so = iterator.next();
    xuLy(so);
}
```

Mỗi lượt lặp kiểm tra còn phần tử trước khi lấy. Khi `hasNext()` trả `false`, vòng lặp kết thúc và không gọi `next()` thêm lần nào. Đây cũng là cơ chế nền tảng mà vòng lặp `for-each` dùng khi duyệt một đối tượng `Iterable`.

Java còn cung cấp `forEachRemaining(Consumer<? super E>)` trên `Iterator`. Phương thức này xử lý các phần tử còn lại của iterator. Cách triển khai mặc định của interface sử dụng các thao tác duyệt của iterator; một triển khai cụ thể cũng có thể ghi đè phương thức này. Dù dùng vòng `while`, `for-each` hay `forEachRemaining`, mã tiêu thụ vẫn cần tôn trọng thứ tự và trạng thái mà iterator cung cấp.

Không cần gọi `hasNext()` hai lần chỉ để chắc chắn hơn. Một lần kiểm tra ngay trước `next()` thường đủ. Tuy nhiên, việc một đoạn mã gọi lặp lại `hasNext()` không được làm mất phần tử; đây là đặc tính cần có của iterator được cài đặt đúng.

## 6. Nguồn thay đổi và giới hạn của lời hứa

Quy tắc gọi lặp lại được hiểu trong điều kiện nguồn dữ liệu không thay đổi theo cách ảnh hưởng đến lượt duyệt. Nếu collection bị sửa trong lúc iterator đang hoạt động, kết quả phụ thuộc vào chính sách của iterator đó:

- Iterator fail-fast của một số collection thông thường có thể ném `ConcurrentModificationException` khi phát hiện thay đổi cấu trúc ngoài iterator.
- Iterator snapshot tiếp tục nhìn thấy ảnh chụp dữ liệu tại thời điểm được tạo; thay đổi về sau không làm thay đổi chuỗi phần tử của lượt duyệt đó.
- Iterator weakly consistent có thể phản ánh một phần thay đổi theo chính sách của collection đồng thời.

Do đó, không nên viết kiểm thử yêu cầu `hasNext()` luôn trả về cùng một kết quả khi một luồng khác đang thay đổi nguồn. Hãy kiểm tra hợp đồng của collection cụ thể và không xem `hasNext()` như một khóa đồng bộ. Bản thân việc kiểm tra còn phần tử không bảo vệ dữ liệu khỏi thay đổi ngay sau khi kiểm tra.

Một tình huống cần chú ý là:

```java
if (iterator.hasNext()) {
    // Nguồn có thể bị thay đổi ở đây nếu có tác nhân khác.
    E phanTu = iterator.next();
}
```

Với một nguồn có thể thay đổi đồng thời, việc `hasNext()` trả `true` không tạo ra một giao dịch nguyên tử bảo đảm `next()` chắc chắn thành công sau đó. Nếu ứng dụng cần bảo đảm đó, phải dùng cơ chế đồng bộ hoặc collection có chính sách truy cập phù hợp.

## 7. Kiểm thử hợp đồng `hasNext()`

Kiểm thử nên tập trung vào điều mà mã khách hàng quan sát được: gọi `hasNext()` lặp lại không làm mất phần tử; `next()` trả đúng phần tử kế tiếp; khi nguồn đã cạn, `hasNext()` trả `false` và `next()` ném `NoSuchElementException`.

Ví dụ với JUnit 5 và iterator đọc trước ở trên:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IteratorDemTruocTest {
    @Test
    void goiHasNextNhieuLanKhongBoQuaPhanTu() {
        List<String> duLieu = Arrays.asList("An", "Binh", "Chi");
        Iterator<String> iterator =
            new IteratorDemTruoc<>(duLieu.iterator());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("An", iterator.next());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("Binh", iterator.next());
        assertEquals("Chi", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void phanTuNullVanDuocDuyet() {
        List<String> duLieu = Arrays.<String>asList(null, "B");
        Iterator<String> iterator =
            new IteratorDemTruoc<>(duLieu.iterator());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void nguonRongVaTrangThaiDaCan() {
        Iterator<String> iterator = new IteratorDemTruoc<>(
            Collections.<String>emptyList().iterator()
        );

        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Khi tự viết bộ kiểm thử cho một iterator khác, hãy bao gồm các trường hợp sau:

- Gọi `hasNext()` một lần và nhiều lần khi còn phần tử.
- Gọi `next()` sau một hoặc nhiều lần `hasNext()` và xác nhận nhận được đúng phần tử kế tiếp.
- Duyệt đến phần tử cuối cùng, sau đó xác nhận `hasNext()` trả `false`.
- Gọi `hasNext()` nhiều lần trên iterator rỗng hoặc đã cạn.
- Gọi `next()` khi đã cạn và xác nhận `NoSuchElementException`.
- Dùng phần tử `null` nếu nguồn cho phép để chắc chắn trạng thái bộ đệm không bị nhầm với giá trị phần tử.
- Nếu iterator có đọc trước, xác nhận mỗi phần tử được trả đúng một lần và theo đúng thứ tự nguồn.

Không kiểm thử chi tiết cài đặt như số lần đọc trước của nguồn, trừ khi số lần đọc đó là một phần của hợp đồng công khai. Điều người dùng iterator cần dựa vào là chuỗi phần tử quan sát được và trạng thái kết thúc, không phải cách nội bộ lưu bộ đệm.

## 8. Danh sách tự rà soát khi cài đặt

Trước khi hoàn tất một `Iterator<E>` tự viết, hãy tự hỏi:

1. Khi còn phần tử, `hasNext()` có trả về `true` không?
2. Khi không còn phần tử, `hasNext()` có trả về `false` không?
3. Gọi `hasNext()` lặp lại có giữ nguyên phần tử mà `next()` kế tiếp sẽ trả không?
4. Nếu cần đọc trước, phần tử có được lưu đệm để không bị mất không?
5. `next()` có ném `NoSuchElementException` khi iterator đã cạn không?
6. Trạng thái bộ đệm có phân biệt được “chưa có phần tử” với một phần tử hợp lệ có giá trị `null` không?
7. Hành vi khi nguồn thay đổi có phù hợp với chính sách iterator mà lớp công bố không?

Điểm cốt lõi của `hasNext()` là cho phép mã sử dụng quan sát khả năng tiếp tục duyệt mà không tiêu thụ phần tử kế tiếp. Khi hợp đồng này được giữ vững, vòng lặp có thể kiểm tra điều kiện một cách rõ ràng, còn chi tiết đọc trước hoặc lưu đệm vẫn được đóng gói bên trong iterator.
