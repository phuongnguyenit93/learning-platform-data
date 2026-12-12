# NoSuchElementException khi next() được gọi sau phần tử cuối

Một iterator biểu diễn một lượt duyệt có trạng thái. Mỗi lần gọi **next()** thành công, iterator trả về phần tử kế tiếp và tiến trạng thái. Khi không còn phần tử nào, hợp đồng của Java yêu cầu **next()** ném **NoSuchElementException**.

Quy tắc này xác định rõ ranh giới của lượt duyệt: phần tử cuối cùng vẫn được trả về bình thường; lời gọi **next()** tiếp theo mới là thao tác vượt quá cuối lượt duyệt và phải báo lỗi. Người cài đặt iterator cần giữ đúng hợp đồng đó, còn người sử dụng cần kiểm tra **hasNext()** trước khi lấy phần tử nếu không muốn xử lý ngoại lệ kết thúc.

## Hợp đồng của hasNext() và next()

Hai phương thức cốt lõi của **Iterator<E>** có trách nhiệm khác nhau:

- **hasNext()** trả về **true** nếu lượt duyệt còn phần tử tiếp theo. Phương thức này chỉ kiểm tra trạng thái, không tiêu thụ phần tử và không di chuyển vị trí duyệt.
- **next()** trả về phần tử kế tiếp và tiến trạng thái của iterator. Nếu lượt duyệt không còn phần tử, phương thức phải ném **java.util.NoSuchElementException**.

Ví dụ một iterator duyệt hai phần tử **A** và **B**:

| Thời điểm | hasNext() | Gọi next() | Trạng thái sau lời gọi |
|---|---:|---|---|
| Trước khi duyệt | true | Trả về A | Đang ở trước B |
| Sau phần tử thứ nhất | true | Trả về B | Đã đến cuối |
| Sau phần tử cuối | false | Ném NoSuchElementException | Vẫn ở trạng thái hết phần tử |
| Gọi tiếp sau ngoại lệ | false | Tiếp tục ném NoSuchElementException | Vẫn hết phần tử |

Ngoại lệ xảy ra ở lời gọi sau phần tử cuối, không phải khi lấy phần tử cuối. Nếu iterator có đúng một phần tử, lời gọi **next()** đầu tiên phải trả về phần tử đó. Chỉ lời gọi thứ hai mới ném **NoSuchElementException**.

**NoSuchElementException** là ngoại lệ không kiểm tra (unchecked), thuộc gói **java.util**. Phương thức **Iterator.next()** không yêu cầu khai báo ngoại lệ này trong chữ ký. Đây là cách API thông báo rằng yêu cầu lấy phần tử tiếp theo không còn hợp lệ theo trạng thái hiện tại của lượt duyệt.

## Vì sao không trả về null khi đã hết phần tử?

**null** có thể là một giá trị hợp lệ được lưu trong collection. Nếu iterator dùng **null** làm dấu hiệu kết thúc, phía gọi sẽ không thể phân biệt hai trường hợp: phần tử tiếp theo thực sự là **null**, hay lượt duyệt đã kết thúc.

Ví dụ, một danh sách có ba phần tử **("Lan", null, "Minh")** vẫn có ba phần tử cần được duyệt. Iterator phải trả về **null** ở vị trí thứ hai như một giá trị dữ liệu bình thường. Khi đã trả về **"Minh"**, lời gọi tiếp theo phải ném **NoSuchElementException**, không trả về **null**.

Quy ước ngoại lệ giúp hai tình huống có ý nghĩa riêng:

- Giá trị **null** được trả về: iterator đã lấy được một phần tử, và giá trị của phần tử đó là **null**.
- **NoSuchElementException** được ném: iterator không còn phần tử để trả về.

Do đó, không nên dùng **null**, một giá trị mặc định như **-1**, hoặc một chuỗi đặc biệt làm dấu kết thúc nếu các giá trị đó cũng có thể xuất hiện trong dữ liệu.

## Sử dụng iterator đúng cách

Mẫu duyệt thông thường kiểm tra **hasNext()** trước mỗi lần gọi **next()**:

~~~java
Iterator<String> iterator = danhSach.iterator();

while (iterator.hasNext()) {
    String phanTu = iterator.next();
    xuLy(phanTu);
}
~~~

Khi **hasNext()** trả về **false**, vòng lặp kết thúc và không gọi **next()** thêm lần nữa. Đây cũng là lý do vòng lặp **for-each** của Java thuận tiện cho các collection triển khai **Iterable**: cơ chế duyệt tự kiểm tra còn phần tử trước khi lấy phần tử tiếp theo.

Nếu gọi trực tiếp **next()** mà không kiểm tra **hasNext()**, phía gọi phải chấp nhận rằng lời gọi có thể ném **NoSuchElementException**:

~~~java
Iterator<Integer> iterator = List.of(10).iterator();

int phanTuCuoi = iterator.next(); // Hợp lệ, nhận 10
int khongTonTai = iterator.next(); // Ném NoSuchElementException
~~~

Trong mã nghiệp vụ thông thường, không nên dùng **try/catch** để thay thế việc kiểm tra **hasNext()** cho từng phần tử. Ngoại lệ ở đây là hợp đồng bảo vệ iterator trước một lời gọi vượt quá giới hạn; **hasNext()** mới là cách thông thường để hỏi liệu có thể tiếp tục duyệt hay không.

## Cài đặt next() trong iterator tự viết

Khi tự cài đặt **Iterator<E>**, hãy kiểm tra điều kiện còn phần tử trước khi đọc và tăng vị trí. Nếu đã hết, ném **NoSuchElementException** ngay tại đầu phương thức. Không tăng chỉ số trước rồi mới kiểm tra, vì cách đó có thể làm trạng thái iterator vượt khỏi giới hạn và gây ra một ngoại lệ sai loại như **ArrayIndexOutOfBoundsException**.

Ví dụ sau tạo một đối tượng **Iterable** lưu phần tử trong mảng. Mỗi lần gọi **iterator()** tạo một iterator mới với vị trí riêng:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

public class ViDuIterator {
    static final class DaySo<T> implements Iterable<T> {
        private final T[] phanTu;

        @SafeVarargs
        DaySo(T... phanTu) {
            this.phanTu = phanTu.clone();
        }

        @Override
        public Iterator<T> iterator() {
            return new Iterator<T>() {
                private int viTri;

                @Override
                public boolean hasNext() {
                    return viTri < phanTu.length;
                }

                @Override
                public T next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException(
                            "Khong con phan tu de duyet"
                        );
                    }

                    T ketQua = phanTu[viTri];
                    viTri++;
                    return ketQua;
                }
            };
        }
    }

    public static void main(String[] args) {
        DaySo<Integer> daySo = new DaySo<>(10, 20);
        Iterator<Integer> iterator = daySo.iterator();

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
    }
}
~~~

Điều kiện **if (!hasNext())** bảo vệ lời gọi **next()** khi mảng rỗng hoặc vị trí đã đến cuối. Chỉ sau khi xác nhận còn phần tử, iterator mới đọc giá trị và tăng **viTri**. Nếu phần tử cuối vừa được trả về, **viTri** bằng độ dài mảng; từ thời điểm đó **hasNext()** luôn trả **false** và mọi lời gọi **next()** tiếp theo đều ném đúng **NoSuchElementException**.

Việc kiểm tra giới hạn trước khi truy cập mảng cũng giữ cho chi tiết lưu trữ không rò rỉ ra ngoài hợp đồng. Người gọi nhận một ngoại lệ có ý nghĩa theo giao thức Iterator thay vì phải biết iterator dùng mảng, danh sách liên kết hay cấu trúc khác.

## Kiểm thử trường hợp hết phần tử

Kiểm thử cần xác nhận cả thời điểm ngoại lệ xuất hiện lẫn trạng thái iterator sau ngoại lệ. Với JUnit 5, có thể viết:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ViDuIteratorTest {
    @Test
    void nextTrenIteratorRongNemNoSuchElementException() {
        Iterator<Integer> iterator =
            new ViDuIterator.DaySo<Integer>().iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nextChiNemSauKhiDaTraVePhanTuCuoi() {
        Iterator<Integer> iterator =
            new ViDuIterator.DaySo<>(7).iterator();

        assertTrue(iterator.hasNext());
        assertEquals(7, iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void goiNextNhieuLanSauCuoiVanNemDungNgoaiLe() {
        Iterator<Integer> iterator =
            new ViDuIterator.DaySo<>(1).iterator();

        assertEquals(1, iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nullLaPhanTuHopLeKhongPhaiDauKetThuc() {
        Iterator<String> iterator =
            new ViDuIterator.DaySo<String>((String) null).iterator();

        assertTrue(iterator.hasNext());
        assertNull(iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
~~~

Bốn kiểm thử trên bao phủ các ranh giới quan trọng:

1. Iterator rỗng phải ném ngoại lệ ngay ở lần gọi **next()** đầu tiên.
2. Phần tử cuối vẫn phải được trả về; ngoại lệ chỉ xuất hiện ở lời gọi kế tiếp.
3. Iterator đã hết phải tiếp tục báo hết, kể cả khi người gọi gọi **next()** nhiều lần.
4. Giá trị **null** vẫn được trả về nếu nó là phần tử thật trong dữ liệu.

Ngoài các trường hợp này, có thể kiểm tra rằng gọi **hasNext()** nhiều lần liên tiếp không tiêu thụ phần tử. Nếu **hasNext()** vô tình tăng vị trí, iterator có thể bỏ qua phần tử hoặc báo hết quá sớm.

## Phân biệt với các ngoại lệ khác

Không phải mọi lỗi khi duyệt đều là **NoSuchElementException**. Chọn đúng loại ngoại lệ giúp người gọi hiểu nguyên nhân:

| Ngoại lệ | Tình huống điển hình |
|---|---|
| **NoSuchElementException** | Gọi **Iterator.next()** khi lượt duyệt không còn phần tử |
| **ConcurrentModificationException** | Một iterator fail-fast phát hiện collection bị sửa đổi cấu trúc ngoài cơ chế được hỗ trợ trong lúc duyệt |
| **UnsupportedOperationException** | Gọi thao tác tùy chọn như **Iterator.remove()** trên iterator không hỗ trợ thao tác đó |
| **IllegalStateException** | Gọi **remove()** khi chưa có lời gọi **next()** hợp lệ tương ứng hoặc đã xóa phần tử đó rồi |
| **IndexOutOfBoundsException** | Truy cập chỉ số không hợp lệ qua API dựa trên chỉ số như **List.get(index)** |

Đặc biệt, **ConcurrentModificationException** không phải cách thay thế cho **NoSuchElementException**. Ngoại lệ thứ nhất liên quan đến chính sách phát hiện sửa đổi collection; ngoại lệ thứ hai liên quan đến việc iterator đã hết phần tử. Một iterator có thể hết bình thường mà không có bất kỳ sửa đổi đồng thời nào.

## Danh sách kiểm tra khi triển khai

Trước khi xem iterator tự viết là hoàn chỉnh, hãy xác nhận:

- **hasNext()** trả **false** khi vị trí đã đến cuối và không làm thay đổi vị trí.
- **next()** trả đúng phần tử hiện tại rồi tiến vị trí đúng một lần.
- **next()** kiểm tra hết phần tử trước khi truy cập dữ liệu.
- Khi hết phần tử, **next()** ném **java.util.NoSuchElementException**.
- Lời gọi **next()** lặp lại sau khi hết vẫn ném cùng loại ngoại lệ; trạng thái không tự quay lại đầu.
- **null** được trả về như một giá trị nếu nó là phần tử hợp lệ.
- Kiểm thử bao gồm iterator rỗng, một phần tử, sau phần tử cuối và lời gọi lặp lại sau khi hết.

Hợp đồng này làm cho mọi iterator trong Java có cùng cách báo kết thúc lượt duyệt. Người gọi có thể dựa vào **hasNext()** để duyệt bình thường, còn **NoSuchElementException** bảo vệ ranh giới khi **next()** được gọi sau phần tử cuối.
