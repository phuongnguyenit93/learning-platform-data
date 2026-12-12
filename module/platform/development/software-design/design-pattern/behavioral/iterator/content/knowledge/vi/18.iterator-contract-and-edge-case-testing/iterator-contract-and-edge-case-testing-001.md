# Lập ma trận kiểm thử cho iterator chỉ đọc và iterator có sửa đổi

Một iterator có thể chỉ cho phép đọc hoặc cho phép xóa phần tử trong khi duyệt. Cả hai loại đều phải tuân theo hợp đồng cơ bản của Iterator: hasNext() cho biết còn phần tử hay không, next() trả về phần tử kế tiếp và ném NoSuchElementException khi đã hết. Khác biệt chính nằm ở những thao tác sửa đổi mà iterator hỗ trợ và trạng thái hợp lệ để thực hiện chúng.

Khi thiết kế collection theo mẫu Iterator, không nên chỉ kiểm thử một vòng lặp chạy qua vài phần tử. Cần lập ma trận bao phủ trạng thái rỗng, phần tử cuối, giá trị null nếu được phép, phần tử trùng, nhiều iterator, thao tác remove() và thay đổi cấu trúc ngoài iterator. Ma trận giúp biến hợp đồng thành các trường hợp kiểm thử có kết quả mong đợi rõ ràng.

## Xác định hai hợp đồng cần kiểm thử

**Iterator chỉ đọc** cho phép gọi hasNext() và next() để quan sát dữ liệu. Nếu API công bố không hỗ trợ remove(), lời gọi remove() phải ném UnsupportedOperationException và không làm thay đổi collection. Một view chỉ đọc như Collections.unmodifiableList(...) cung cấp iterator có hành vi này.

**Iterator có sửa đổi** hỗ trợ remove() theo hợp đồng Iterator. Chỉ sau một lần next() thành công, iterator mới có quyền xóa phần tử vừa trả về. Sau khi xóa, quyền này bị tiêu thụ; gọi remove() lần nữa mà chưa gọi next() mới phải ném IllegalStateException. Iterator cũng phải tiếp tục từ phần tử kế tiếp mà không bỏ sót hoặc lặp phần tử.

Khả năng sửa đổi là một phần của hợp đồng collection. Không nên giả định mọi Iterator đều hỗ trợ remove(): đây là thao tác tùy chọn. Tương tự, nếu API cung cấp ListIterator, cần lập thêm kiểm thử riêng cho add(), set(), previous() và chỉ số con trỏ.

## Ma trận kiểm thử cơ bản

Bảng dưới đây giả định iterator chỉ đọc đã công bố remove() là thao tác không được hỗ trợ, còn iterator có sửa đổi là iterator hỗ trợ remove() như ArrayList:

| Trường hợp | Iterator chỉ đọc | Iterator có sửa đổi |
|---|---|---|
| Collection rỗng | hasNext() là false; next() ném NoSuchElementException | Cùng kết quả |
| Collection có một phần tử | Trả phần tử một lần rồi hết | Trả phần tử một lần rồi hết |
| Gọi hasNext() nhiều lần | Không dịch chuyển con trỏ | Không dịch chuyển con trỏ |
| Phần tử trùng lặp | Trả từng lần xuất hiện theo thứ tự duyệt | Cùng kết quả |
| Giá trị null, nếu collection cho phép | Trả null như một phần tử bình thường | Cùng kết quả |
| remove() trước next() | Ném UnsupportedOperationException theo hợp đồng chỉ đọc | Ném IllegalStateException |
| remove() sau next() | Ném UnsupportedOperationException; dữ liệu không đổi | Xóa phần tử vừa trả về |
| Gọi remove() hai lần liên tiếp | Vẫn không hỗ trợ; ném UnsupportedOperationException | Lần thứ hai ném IllegalStateException |
| remove() rồi next() | Không áp dụng vì remove() không được hỗ trợ | Tiếp tục với phần tử kế tiếp, không bỏ sót |
| Hai iterator trên cùng collection | Mỗi iterator có trạng thái duyệt riêng | Mỗi iterator có trạng thái riêng; thay đổi qua một iterator có thể làm iterator kia fail-fast |
| Collection bị sửa cấu trúc từ bên ngoài | View chỉ đọc không tự tạo snapshot; iterator nền có thể fail-fast | Iterator fail-fast có thể ném ConcurrentModificationException |

Ma trận cần phản ánh chính sách thật của collection đang kiểm thử. Nếu collection chỉ đọc là một snapshot bất biến, kết quả khi nguồn thay đổi sẽ khác một view chỉ đọc đang phản ánh collection nền. Nếu iterator có sửa đổi nhưng chỉ hỗ trợ một số thao tác, ghi rõ thao tác nào được hỗ trợ và kiểm thử theo hợp đồng đó.

## Thiết lập dữ liệu kiểm thử

Có thể dùng ArrayList làm collection có sửa đổi và Collections.unmodifiableList() làm view chỉ đọc. View này ngăn sửa đổi qua chính view, nhưng vẫn liên kết với danh sách nguồn:

~~~java
List<String> source = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);

List<String> readOnlyView =
    Collections.unmodifiableList(source);

Iterator<String> readOnlyIterator = readOnlyView.iterator();
Iterator<String> mutableIterator = source.iterator();
~~~

Hai iterator trong ví dụ trên dùng chung một danh sách nền. Trong từng kiểm thử độc lập, hãy tạo dữ liệu mới để thao tác xóa của kiểm thử này không ảnh hưởng đến kiểm thử khác. Nếu muốn kiểm tra nhiều iterator cùng lúc, việc chia sẻ cùng một collection là có chủ đích và cần mô tả rõ trong tên kiểm thử.

Một view không cho phép sửa đổi không đồng nghĩa với snapshot. Nếu mã khác thay đổi source, readOnlyView phản ánh thay đổi đó. Iterator được tạo trước thay đổi cấu trúc vẫn có thể phát hiện sửa đổi theo chính sách của iterator nền, chẳng hạn ArrayList.

## Kiểm thử trạng thái rỗng và hết phần tử

Collection rỗng phải tạo ra iterator hợp lệ. hasNext() trả false ngay từ đầu; next() ném NoSuchElementException. Không trả null để biểu thị hết vì null có thể là giá trị phần tử hợp lệ.

~~~java
List<String> empty = new ArrayList<>();
Iterator<String> iterator = empty.iterator();

assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

Với collection có một phần tử, next() đầu tiên phải trả phần tử đó. Chỉ lần gọi tiếp theo mới ném NoSuchElementException:

~~~java
List<String> one = new ArrayList<>(Arrays.asList("only"));
Iterator<String> iterator = one.iterator();

assertTrue(iterator.hasNext());
assertEquals("only", iterator.next());
assertFalse(iterator.hasNext());
assertThrows(NoSuchElementException.class, iterator::next);
~~~

Các kiểm thử này nên chạy trên cả iterator chỉ đọc và iterator có sửa đổi. Việc iterator có hỗ trợ remove() không làm thay đổi hợp đồng hết phần tử.

## Kiểm thử hasNext() không làm dịch chuyển con trỏ

hasNext() chỉ trả lời còn phần tử hay không. Gọi phương thức nhiều lần không được tiêu thụ phần tử:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B")
);
Iterator<String> iterator = values.iterator();

assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext());
assertTrue(iterator.hasNext());
assertEquals("A", iterator.next());
~~~

Nếu hasNext() vô tình tăng cursor, lời gọi next() sẽ bỏ qua phần tử đầu hoặc trả sai phần tử. Hãy đưa trường hợp này vào ma trận cho cả hai loại iterator.

## Kiểm thử remove() trên iterator chỉ đọc

Với iterator được công bố là chỉ đọc, kiểm thử phải xác nhận thao tác remove() bị từ chối và collection không thay đổi. Nên gọi next() trước để xác định phần tử hiện tại, sau đó thử remove():

~~~java
List<String> source = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);
List<String> readOnly =
    Collections.unmodifiableList(source);
Iterator<String> iterator = readOnly.iterator();

assertEquals("A", iterator.next());
assertThrows(
    UnsupportedOperationException.class,
    iterator::remove
);
assertEquals(Arrays.asList("A", "B", "C"), source);
~~~

UnsupportedOperationException thể hiện rằng thao tác không nằm trong hợp đồng được hỗ trợ. Với iterator chỉ đọc tự cài đặt, cần bảo đảm remove() không vô tình thay đổi dữ liệu trước khi ném ngoại lệ.

Một số implementation chỉ đọc ném UnsupportedOperationException ngay khi gọi remove(), bất kể iterator đã gọi next() hay chưa. Không nên dựa vào thứ tự kiểm tra nội bộ nếu API chỉ cam kết rằng remove() không được hỗ trợ.

## Kiểm thử remove() trên iterator có sửa đổi

Iterator có sửa đổi phải xóa phần tử được trả về gần nhất bởi next(). Sau khi xóa, iterator tiếp tục ở phần tử kế tiếp:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);
Iterator<String> iterator = values.iterator();

assertEquals("A", iterator.next());
iterator.remove();

assertEquals(Arrays.asList("B", "C"), values);
assertEquals("B", iterator.next());
~~~

Ngoài kết quả collection, hãy kiểm tra trạng thái iterator:

- remove() trước next() ném IllegalStateException.
- remove() sau next() thành công xóa đúng phần tử vừa trả về.
- remove() lần thứ hai mà chưa next() mới ném IllegalStateException.
- Sau remove(), next() tiếp tục với phần tử kế tiếp.
- Nếu next() tiếp theo trả về phần tử mới, remove() có thể xóa phần tử đó.

Không chỉ kiểm tra kích thước collection. Một lỗi dịch chuyển cursor có thể giữ đúng size nhưng làm iterator bỏ qua một phần tử hoặc trả lại phần tử cũ. Hãy khẳng định rõ thứ tự phần tử còn lại và giá trị trả về của lần next() tiếp theo.

## Phân biệt giá trị trùng và null

Iterator duyệt từng lần xuất hiện, không tự loại bỏ phần tử trùng lặp. Nếu danh sách chứa [A, A, B], hai lời gọi next() đầu tiên phải đều trả A. Một iterator có sửa đổi khi remove() sau lần next() đầu chỉ xóa một phần tử A vừa trả về; phần tử A còn lại vẫn phải được duyệt.

Nếu collection cho phép null, iterator phải trả null như dữ liệu bình thường:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", null, "B")
);
Iterator<String> iterator = values.iterator();

assertEquals("A", iterator.next());
assertTrue(iterator.hasNext());
assertNull(iterator.next());
assertEquals("B", iterator.next());
assertFalse(iterator.hasNext());
~~~

Không dùng giá trị trả về null để quyết định iterator đã hết hay chưa. Hãy dựa vào hasNext() và hợp đồng next().

## Kiểm thử nhiều iterator và sửa đổi bên ngoài

Mỗi lần gọi iterator() thông thường tạo một trạng thái duyệt độc lập. Hai iterator có thể bắt đầu từ đầu collection và tiến triển riêng:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B")
);
Iterator<String> first = values.iterator();
Iterator<String> second = values.iterator();

assertEquals("A", first.next());
assertEquals("A", second.next());
assertEquals("B", first.next());
assertEquals("B", second.next());
~~~

Nếu một iterator có sửa đổi xóa phần tử, iterator còn lại có thể trở nên lỗi thời. Với ArrayList, thay đổi cấu trúc bên ngoài iterator có thể làm iterator cũ ném ConcurrentModificationException ở thao tác tiếp theo có kiểm tra phiên bản:

~~~java
List<String> values = new ArrayList<>(
    Arrays.asList("A", "B")
);
Iterator<String> iterator = values.iterator();

values.add("C"); // Sửa collection ngoài iterator

assertThrows(
    ConcurrentModificationException.class,
    iterator::next
);
~~~

Đây là kiểm thử dành cho implementation fail-fast như ArrayList, không phải yêu cầu chung rằng mọi Iterator trong Java đều phải ném ConcurrentModificationException. Fail-fast được mô tả là best-effort; không dùng ngoại lệ này làm cơ chế đồng bộ giữa nhiều luồng.

## Bộ kiểm thử JUnit 5 cho ma trận

Các kiểm thử sau gom các trường hợp chính thành một lớp. Mỗi test tạo collection mới để trạng thái của test không phụ thuộc thứ tự chạy:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IteratorContractMatrixTest {
    private List<String> sample() {
        return new ArrayList<>(Arrays.asList("A", "B", "C"));
    }

    @Test
    void readOnlyIteratorDuyetDuVaKhongChoXoa() {
        List<String> source = sample();
        List<String> view = Collections.unmodifiableList(source);
        Iterator<String> iterator = view.iterator();

        assertEquals("A", iterator.next());
        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
        assertEquals(Arrays.asList("A", "B", "C"), source);
        assertEquals("B", iterator.next());
    }

    @Test
    void mutableIteratorXoaPhanTuVuaTraVeVaTiepTuc() {
        List<String> values = sample();
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void mutableRemoveTruocNextNemIllegalStateException() {
        List<String> values = sample();
        Iterator<String> iterator = values.iterator();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(3, values.size());
    }

    @Test
    void mutableRemoveHaiLanChoCungMotPhanTuNemIllegalStateException() {
        List<String> values = sample();
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(Arrays.asList("B", "C"), values);
    }

    @Test
    void iteratorRongVaHetPhanTuDungHopDong() {
        Iterator<String> empty = new ArrayList<String>().iterator();

        assertFalse(empty.hasNext());
        assertThrows(NoSuchElementException.class, empty::next);

        Iterator<String> one =
            new ArrayList<>(Arrays.asList("only")).iterator();
        assertEquals("only", one.next());
        assertFalse(one.hasNext());
        assertThrows(NoSuchElementException.class, one::next);
    }

    @Test
    void hasNextLapLaiKhongTieuThuPhanTu() {
        Iterator<String> iterator = sample().iterator();

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());
    }

    @Test
    void iteratorDuyetDuGiaTriTrungVaNull() {
        List<String> values = new ArrayList<>(
            Arrays.asList("A", "A", null, "B")
        );
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("A", iterator.next());
        assertNull(iterator.next());
        assertEquals("B", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void haiIteratorCoTrangThaiDocLap() {
        List<String> values = sample();
        Iterator<String> first = values.iterator();
        Iterator<String> second = values.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());
        assertEquals("B", first.next());
        assertEquals("B", second.next());
    }

    @Test
    void arrayListIteratorPhatHienThayDoiCauTrucBenNgoai() {
        List<String> values = sample();
        Iterator<String> iterator = values.iterator();

        values.add("D");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }
}
~~~

Lớp kiểm thử bao phủ iterator chỉ đọc, iterator có sửa đổi, trạng thái rỗng, hết phần tử, hasNext() lặp lại, giá trị trùng, null, nhiều iterator và sửa đổi ngoài iterator. Nếu collection tự cài đặt có chính sách khác ArrayList, hãy điều chỉnh các trường hợp fail-fast theo đúng hợp đồng đã công bố thay vì sao chép kỳ vọng của ArrayList.

## Mở rộng ma trận cho ListIterator

ListIterator có thêm previous(), hasPrevious(), nextIndex(), previousIndex(), add() và set(). Nếu collection cung cấp giao diện này, bổ sung các nhóm kiểm thử:

| Nhóm | Trường hợp cần kiểm tra |
|---|---|
| Duyệt ngược | Danh sách rỗng, vị trí đầu, vị trí cuối, previous() sau next() |
| Chỉ số | nextIndex()/previousIndex() ở đầu, giữa, cuối và sau xóa |
| add() | Chèn tại cursor, cursor dịch chuyển đúng, remove()/set() cũ không còn hợp lệ |
| set() | Chỉ thay phần tử vừa được next()/previous() trả về |
| remove() | Xóa phần tử vừa trả về theo cả hai hướng; không xóa hai lần |

Không gộp các kiểm thử ListIterator vào kết quả của Iterator cơ bản nếu API chỉ cung cấp Iterator. Ma trận cần theo đúng giao diện mà collection cam kết hỗ trợ.

## Cách đọc kết quả kiểm thử

Khi một kiểm thử thất bại, xác định nhóm hợp đồng trước khi sửa mã:

- Sai phần tử hoặc bỏ sót phần tử: kiểm tra cursor, thứ tự duyệt và việc dịch chuyển phần tử sau remove().
- Sai ngoại lệ: kiểm tra thao tác có được hỗ trợ không, trạng thái lastReturned và điều kiện hết phần tử.
- Collection thay đổi dù iterator chỉ đọc: kiểm tra view có thật sự chặn thao tác sửa đổi hay chỉ là một tham chiếu khác đến collection nền.
- Iterator thứ hai tiếp tục trong khi hợp đồng yêu cầu fail-fast: kiểm tra modCount/expectedModCount và nơi thực hiện kiểm tra; nhớ rằng fail-fast chỉ best-effort.
- Test phụ thuộc thứ tự ngẫu nhiên: kiểm tra implementation có bảo đảm thứ tự hay không trước khi viết assertion theo vị trí.

Một ma trận tốt ghi rõ tiền điều kiện, thao tác, kết quả trả về, trạng thái collection sau thao tác và ngoại lệ mong đợi. Nhờ vậy, kiểm thử không chỉ xác nhận một vòng lặp chạy được mà còn kiểm tra được hợp đồng của iterator trong từng trạng thái.

## Nguyên tắc áp dụng

- Xác định rõ iterator chỉ đọc hay có hỗ trợ remove(); không giả định mọi iterator đều sửa được.
- Kiểm thử cả collection rỗng, một phần tử, nhiều phần tử, null và giá trị trùng nếu collection cho phép.
- Với iterator có sửa đổi, kiểm tra remove() trước next(), sau next(), hai lần liên tiếp và khả năng tiếp tục duyệt.
- Với iterator chỉ đọc, xác nhận remove() ném UnsupportedOperationException và dữ liệu không đổi.
- Kiểm thử nhiều iterator độc lập và thay đổi cấu trúc bên ngoài theo chính sách fail-fast đã công bố.
- Nếu có ListIterator, bổ sung ma trận riêng cho duyệt ngược, chỉ số, add() và set().
- Không xem fail-fast là bảo đảm an toàn luồng hoặc cơ chế đồng bộ.

Lập ma trận trước khi viết test giúp nhóm phát triển nhìn thấy đầy đủ trạng thái cần xác minh cho cả iterator chỉ đọc và iterator có sửa đổi. Các assertion khi đó bám sát hợp đồng, dễ chẩn đoán lỗi và có thể dùng lại khi thay đổi cấu trúc lưu trữ bên trong collection.
