# Quy định xử lý null, phần tử trùng lặp và tập hợp rỗng

Khi tự thiết kế một collection có hỗ trợ Iterator, cần xác định rõ ba tình huống thường gây lỗi cho mã sử dụng: phần tử có giá trị **null**, phần tử trùng lặp và collection không có phần tử nào. Đây là những phần của hợp đồng dữ liệu. Nếu không quy định từ đầu, các phương thức thêm, tìm kiếm, xóa và duyệt có thể hiểu cùng một trạng thái theo những cách khác nhau.

Mẫu Iterator chỉ chuẩn hóa cách lấy phần tử kế tiếp. Nó không tự quyết định collection có nhận null hay không, có cho phép hai phần tử bằng nhau cùng tồn tại hay không, hoặc collection rỗng phải được biểu diễn thế nào. Những quyết định đó thuộc về thiết kế của collection và phải nhất quán với mục đích nghiệp vụ.

## Bắt đầu từ ngữ nghĩa của collection

Trước khi viết mã, hãy trả lời ba câu hỏi:

1. **null có phải là một giá trị dữ liệu hợp lệ không?** Nếu không, collection phải từ chối ngay khi thêm. Nếu có, iterator phải trả null như một phần tử bình thường.
2. **Hai phần tử được xem là trùng khi nào?** Có thể so sánh theo equals/hashCode, theo một khóa nghiệp vụ, theo định danh đối tượng hoặc không kiểm tra trùng lặp.
3. **Không có phần tử có phải là trạng thái hợp lệ không?** Với hầu hết collection, câu trả lời là có. Đối tượng collection vẫn tồn tại, chỉ có size bằng 0 và iterator không có phần tử tiếp theo.

Các lựa chọn thường gặp:

| Loại collection | Chính sách null thường dùng | Chính sách phần tử trùng lặp | Ý nghĩa của trạng thái rỗng |
|---|---|---|---|
| Danh sách | Có thể cho phép hoặc từ chối theo hợp đồng | Cho phép; thứ tự và số lần xuất hiện được giữ | Danh sách có kích thước 0 |
| Tập hợp | Tùy triển khai và miền nghiệp vụ | Không chứa hai phần tử được xem là bằng nhau | Tập hợp hợp lệ nhưng không có thành viên |
| Bag hoặc multiset | Tùy hợp đồng | Cho phép nhiều lần xuất hiện và theo dõi số lần | Không có phần tử, mọi số lần xuất hiện đều bằng 0 |
| Collection chuyên biệt | Theo quy tắc nghiệp vụ | Theo khóa hoặc quy tắc so sánh đã chọn | Là trạng thái bình thường nếu nghiệp vụ cho phép |

Không có một chính sách duy nhất đúng cho mọi collection. Ví dụ, danh sách các dòng sự kiện thường phải giữ cả hai sự kiện giống nhau vì chúng xảy ra ở hai thời điểm khác nhau. Tập hợp mã sản phẩm lại thường chỉ cần lưu mỗi mã một lần. Giỏ hàng có thể gom các dòng cùng sản phẩm thành một dòng với số lượng, thay vì lưu nhiều bản sao độc lập.

## Quy định null rõ ràng

null thường bị dùng lẫn lộn cho nhiều ý nghĩa: chưa biết giá trị, chưa được gán, không có đối tượng hoặc một phần tử thật trong dữ liệu. Khi một collection không định nghĩa rõ ý nghĩa này, phía gọi dễ phải thêm các nhánh kiểm tra null ở nhiều nơi.

Có hai chính sách phổ biến:

- **Từ chối null:** phù hợp khi mọi phần tử phải là một đối tượng hợp lệ, chẳng hạn mã sản phẩm hoặc tài khoản. Phương thức thêm kiểm tra đầu vào và ném NullPointerException ngay tại ranh giới API.
- **Cho phép null:** phù hợp nếu null thực sự mang ý nghĩa nghiệp vụ và người dùng cần phân biệt nó với trạng thái không có phần tử. Khi đó, iterator trả null như dữ liệu bình thường; trạng thái hết phần tử vẫn được báo bằng NoSuchElementException từ next().

Không được dùng null làm dấu kết thúc iterator nếu collection cho phép null. Nếu một collection chứa ba phần tử A, null và B, lượt duyệt phải trả về đủ ba giá trị theo thứ tự. Chỉ sau khi trả về B, lần gọi next() tiếp theo mới ném NoSuchElementException.

Trong ví dụ của bài này, collection chọn chính sách từ chối null:

- add(null) ném NullPointerException và không thay đổi collection.
- contains(null) trả về false vì null không thể là phần tử thành viên.
- remove(null) trả về false vì không có phần tử null để xóa.

Điều quan trọng là các phương thức phải nhất quán. Nếu add từ chối null nhưng contains(null) ném một ngoại lệ khác hoặc trả về true theo một quy tắc ngầm, API sẽ khó đoán. Hãy ghi chính sách này trong tài liệu của lớp và kiểm thử nó.

## Quy định phần tử trùng lặp

Việc một phần tử có được xem là trùng hay không phụ thuộc vào ngữ nghĩa collection:

- Với danh sách, hai giá trị bằng nhau có thể xuất hiện ở hai vị trí. Thứ tự và số lần xuất hiện đều có ý nghĩa.
- Với tập hợp, mỗi giá trị chỉ xuất hiện một lần theo quy tắc bằng nhau của tập hợp.
- Với bag hoặc multiset, phần tử được phép lặp lại nhưng collection có thể cung cấp số lần xuất hiện của mỗi giá trị.

Nếu dùng equals/hashCode để xác định trùng lặp, hai đối tượng khác tham chiếu vẫn có thể được xem là cùng một phần tử. Chẳng hạn, hai chuỗi được tạo bằng hai lệnh new String("SP-01") có thể bằng nhau theo String.equals(). Một tập hợp dựa trên hash code sẽ chỉ giữ một trong hai giá trị đó.

Với tập hợp có thứ tự thêm vào, LinkedHashSet là cấu trúc phù hợp vì nó vừa loại trùng theo equals/hashCode, vừa giữ thứ tự thêm của các phần tử được chấp nhận. Khi add nhận một giá trị đã tồn tại, phương thức trả false và collection không tăng kích thước.

Nếu phần tử tự định nghĩa equals() và hashCode(), hai phương thức này phải nhất quán. Các trường tham gia tính bằng nhau và hash code nên giữ ổn định trong thời gian đối tượng nằm trong tập hợp. Nếu sửa những trường đó sau khi thêm, thao tác tìm kiếm hoặc xóa có thể không còn tìm thấy phần tử ở vị trí băm ban đầu.

Không nên dùng định danh tham chiếu hay một trường tùy ý để loại trùng nếu nghiệp vụ chưa xác định điều đó. Hãy quyết định rõ hai sản phẩm có cùng mã nhưng khác mô tả có phải là một phần tử hay không; hai người dùng cùng tên có phải là một người hay không. Quy tắc so sánh là một phần của hợp đồng collection.

## Collection rỗng là trạng thái hợp lệ

Collection rỗng là một đối tượng có tồn tại nhưng chưa chứa phần tử nào. Đây là trạng thái khác với biến collection có giá trị null:

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Collection rỗng | Có đối tượng collection, size bằng 0 | Có thể gọi size(), isEmpty() và iterator() |
| Tham chiếu collection bằng null | Không có đối tượng để gọi phương thức | Cần xử lý null ở nơi nhận tham chiếu |
| Iterator rỗng | Có iterator hợp lệ nhưng không có phần tử kế tiếp | hasNext() trả false; next() ném NoSuchElementException |

Không nên trả về null từ iterator() khi collection rỗng. Một đối tượng triển khai Iterable phải cung cấp một iterator hợp lệ; iterator rỗng vẫn là một iterator. Nhờ vậy, mã sử dụng có thể viết cùng một vòng lặp cho collection rỗng và collection có dữ liệu:

~~~java
for (String ma : tapHop) {
    xuLy(ma);
}
~~~

Nếu collection rỗng, thân vòng lặp không chạy lần nào. Người gọi không cần kiểm tra null cho iterator hoặc tạo một nhánh đặc biệt chỉ để xử lý trạng thái không có dữ liệu.

Iterator rỗng tuân theo hợp đồng Java:

- hasNext() trả false ngay từ đầu.
- next() ném NoSuchElementException.
- Gọi hasNext() nhiều lần không làm thay đổi trạng thái.
- Gọi next() sau khi đã hết tiếp tục ném NoSuchElementException; iterator không tự quay lại đầu.

Hãy phân biệt “không có phần tử” với “không có kết quả phù hợp”. Cả hai có thể được biểu diễn bằng collection rỗng, miễn là hợp đồng của phương thức nói rõ collection đó chứa kết quả đã lọc. Không cần tạo một phần tử giả hoặc trả null để biểu diễn danh sách kết quả không có dữ liệu.

## Ví dụ: tập hợp có thứ tự, từ chối null và loại phần tử trùng

Ví dụ sau xây dựng một kiểu collection tối giản có tên TapHopCoThuTu. Nó chỉ công khai các thao tác cần cho bài học và triển khai Iterable<E> để phía gọi duyệt mà không phụ thuộc vào LinkedHashSet bên trong.

Chính sách được chọn:

1. Không nhận null khi thêm; add(null) ném NullPointerException.
2. Không giữ hai phần tử bằng nhau theo equals/hashCode; add trả true nếu thêm được và false nếu giá trị đã tồn tại.
3. Giữ thứ tự thêm của các phần tử được chấp nhận.
4. Cho phép collection rỗng; iterator() luôn trả về iterator hợp lệ.
5. Iterator chỉ cho phép đọc; remove() trên iterator ném UnsupportedOperationException. Việc thay đổi collection diễn ra qua các phương thức của chính collection.

~~~java
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.Objects;
import java.util.Set;

public final class TapHopCoThuTu<E> implements Iterable<E> {
    private final Set<E> elements = new LinkedHashSet<>();

    public boolean add(E element) {
        Objects.requireNonNull(element, "element");
        return elements.add(element);
    }

    public boolean contains(Object element) {
        return element != null && elements.contains(element);
    }

    public boolean remove(Object element) {
        return element != null && elements.remove(element);
    }

    public int size() {
        return elements.size();
    }

    public boolean isEmpty() {
        return elements.isEmpty();
    }

    public void clear() {
        elements.clear();
    }

    @Override
    public Iterator<E> iterator() {
        return Collections.unmodifiableSet(elements).iterator();
    }
}
~~~

Lớp này sử dụng LinkedHashSet để quản lý thứ tự và tính duy nhất. Các phương thức công khai không để lộ đối tượng Set nội bộ. Phía gọi chỉ biết kiểu TapHopCoThuTu và giao thức Iterable<E>; cách lưu trữ có thể được thay đổi về sau nếu vẫn giữ đúng hợp đồng.

Phương thức add kiểm tra null trước khi chuyển cho cấu trúc lưu trữ. Việc kiểm tra ở ranh giới API giúp lỗi đầu vào xuất hiện ngay tại nơi thêm dữ liệu, thay vì để lỗi phát sinh muộn trong một thuật toán duyệt.

add trả về kết quả từ Set.add: true khi phần tử mới được thêm, false khi một phần tử bằng nó đã tồn tại. contains và remove trả false với null, nhất quán với chính sách không lưu null. size và isEmpty phản ánh trực tiếp số phần tử hiện có.

iterator() tạo iterator trên một view không cho phép sửa đổi. View này vẫn phản ánh dữ liệu của collection; nó không phải bản sao bất biến tại thời điểm tạo. Nếu collection bị thay đổi cấu trúc trong khi iterator đang hoạt động, iterator nền của LinkedHashSet có thể phát hiện thay đổi và ném ConcurrentModificationException theo cơ chế fail-fast best-effort. Cơ chế này không làm collection an toàn cho nhiều luồng.

## Cách sử dụng và kết quả mong đợi

~~~java
public class ViDuSuDungTapHop {
    public static void main(String[] args) {
        TapHopCoThuTu<String> maSanPham = new TapHopCoThuTu<>();

        System.out.println(maSanPham.isEmpty()); // true

        System.out.println(maSanPham.add("SP-01")); // true
        System.out.println(maSanPham.add("SP-02")); // true
        System.out.println(maSanPham.add(new String("SP-01"))); // false

        System.out.println(maSanPham.size()); // 2

        for (String ma : maSanPham) {
            System.out.println(ma);
        }
        // SP-01
        // SP-02
    }
}
~~~

Phần tử trùng được phát hiện theo giá trị chuỗi, không phải theo việc hai biến có cùng tham chiếu hay không. Phần tử SP-01 thứ hai không được thêm, vì vậy kích thước vẫn bằng 2 và iterator chỉ trả về hai phần tử theo thứ tự thêm đầu tiên.

Nếu collection mới tạo chưa có dữ liệu, vòng lặp for-each không chạy lần nào. Đây là hành vi bình thường; người gọi vẫn sử dụng cùng API như khi collection có phần tử.

## Kiểm thử hợp đồng bằng JUnit 5

Các kiểm thử nên tập trung vào kết quả quan sát được qua API công khai. Không cần kiểm tra collection có dùng LinkedHashSet hay không, vì đó là chi tiết cài đặt có thể thay đổi.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class TapHopCoThuTuTest {
    @Test
    void collectionRongVanCoIteratorHopLe() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();
        Iterator<String> iterator = tapHop.iterator();

        assertTrue(tapHop.isEmpty());
        assertEquals(0, tapHop.size());
        assertNotNull(iterator);
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void tuChoiNullVaKhongThayDoiCollection() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();

        assertThrows(NullPointerException.class, () -> tapHop.add(null));
        assertFalse(tapHop.contains(null));
        assertFalse(tapHop.remove(null));
        assertTrue(tapHop.isEmpty());
    }

    @Test
    void phanTuTrungTheoEqualsChiDuocThemMotLan() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();

        assertTrue(tapHop.add(new String("SP-01")));
        assertFalse(tapHop.add(new String("SP-01")));
        assertEquals(1, tapHop.size());
    }

    @Test
    void giuThuTuCuaCacPhanTuDuocChapNhan() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();
        tapHop.add("A");
        tapHop.add("B");
        tapHop.add("C");

        Iterator<String> iterator = tapHop.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorKhongChoPhepXoaPhanTu() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();
        tapHop.add("A");

        Iterator<String> iterator = tapHop.iterator();
        assertEquals("A", iterator.next());
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(1, tapHop.size());
    }
}
~~~

Năm kiểm thử xác nhận các phần quan trọng của hợp đồng:

- Collection rỗng vẫn cung cấp iterator hợp lệ và tuân theo quy tắc hết phần tử.
- null bị từ chối khi thêm, còn truy vấn và xóa null trả về false.
- Hai giá trị bằng nhau theo equals không tạo thành hai thành viên.
- Các phần tử được chấp nhận giữ đúng thứ tự duyệt.
- Iterator chỉ đọc không cho phép xóa phần tử thông qua remove().

Trong dự án thực tế, có thể bổ sung kiểm thử cho lớp phần tử tùy chỉnh để xác nhận equals/hashCode phản ánh đúng khóa nghiệp vụ. Nếu dùng bag hoặc danh sách thay cho tập hợp, hãy thay kiểm thử trùng lặp bằng kiểm thử số lần xuất hiện và thứ tự tương ứng.

## Khi thay đổi chính sách, cần thay đổi hợp đồng đồng bộ

Giả sử nghiệp vụ mới yêu cầu lưu các lần quét mã sản phẩm, kể cả khi cùng một mã được quét nhiều lần. Khi đó, collection không còn phù hợp với ngữ nghĩa tập hợp duy nhất. Có thể chuyển sang danh sách hoặc bag để giữ các lần xuất hiện. Phương thức add sẽ không trả false chỉ vì giá trị đã xuất hiện trước đó; size phản ánh tổng số lần thêm thành công.

Nếu nghiệp vụ yêu cầu null mang ý nghĩa “chưa xác định mã”, có thể cho phép null. Khi đó phải bỏ bước từ chối null và xác định rõ contains(null), remove(null), thứ tự duyệt và cách xử lý null ở các thuật toán phía trên. Iterator phải trả null nếu nó là phần tử tiếp theo, còn trạng thái hết vẫn do hasNext() và NoSuchElementException thể hiện.

Nếu thay đổi từ tập hợp có thứ tự sang tập hợp sắp xếp, cần quy định comparator hoặc thứ tự tự nhiên. Việc loại trùng có thể phụ thuộc vào comparator, và phần tử có thể được coi là tương đương theo comparator ngay cả khi equals() không trả true. Đây là một thay đổi về ngữ nghĩa, không chỉ là thay lớp lưu trữ.

Mọi thay đổi chính sách cần được phản ánh đồng thời trong tài liệu API, kết quả trả về của add, hành vi contains/remove, iterator và bộ kiểm thử. Nếu chỉ thay cấu trúc lưu trữ mà không cập nhật hợp đồng, mã gọi có thể vẫn chạy nhưng cho kết quả khác điều mà nghiệp vụ mong đợi.

## Nguyên tắc thiết kế cần ghi nhớ

- Chọn chính sách null dựa trên ý nghĩa dữ liệu; kiểm tra ngay tại ranh giới API nếu null không hợp lệ.
- Chọn cho phép trùng hay không dựa trên ngữ nghĩa danh sách, tập hợp hoặc bag; công bố rõ cách xác định hai phần tử bằng nhau.
- Xem collection rỗng là trạng thái hợp lệ khi nghiệp vụ không có phần tử; iterator() vẫn phải trả một iterator hợp lệ.
- Không dùng null làm dấu kết thúc lượt duyệt. next() báo hết bằng NoSuchElementException.
- Không để lộ cấu trúc lưu trữ nội bộ nếu người gọi chỉ cần thao tác theo hợp đồng collection.
- Viết kiểm thử cho null, phần tử trùng, thứ tự duyệt và collection rỗng thông qua API công khai.

Một custom collection dễ sử dụng khi người gọi có thể dự đoán chính xác điều gì xảy ra với null, giá trị trùng và dữ liệu rỗng. Iterator khi đó trở thành giao thức duyệt ổn định trên một hợp đồng collection đã được xác định rõ.
