# Tình huống phù hợp: cùng một giao thức cho nhiều cấu trúc dữ liệu

Hãy tưởng tượng một ứng dụng quản lý sản phẩm. Hôm nay danh mục được lưu trong mảng; phiên bản sau chuyển sang danh sách liên kết để thêm và xóa phần tử thường xuyên; một nhóm dữ liệu khác lại được lưu trong tập hợp hoặc cây. Ứng dụng vẫn cần in danh mục, tính tổng, xuất báo cáo và kiểm tra từng phần tử.

Nếu mỗi thuật toán phải biết dữ liệu đang nằm trong mảng, nút liên kết hay cây, mã sử dụng sẽ phụ thuộc vào cách lưu trữ. Khi cấu trúc dữ liệu thay đổi, nhiều đoạn mã phía trên cũng phải sửa theo. Mẫu Iterator giải quyết tình huống này bằng cách cung cấp một giao thức duyệt chung: mã sử dụng lần lượt yêu cầu phần tử tiếp theo mà không cần biết bộ sưu tập tổ chức dữ liệu bên trong ra sao.

## Vấn đề: thuật toán bị gắn với cách lưu trữ

Một đoạn mã duyệt trực tiếp mảng thường cần chỉ số:

~~~java
for (int i = 0; i < mang.length; i++) {
    xuLy(mang[i]);
}
~~~

Với danh sách liên kết, cách duyệt lại phải lần theo từng nút:

~~~java
for (Node node = dau; node != null; node = node.next) {
    xuLy(node.value);
}
~~~

Hai vòng lặp cùng thực hiện một việc ở mức nghiệp vụ: xử lý lần lượt các phần tử. Tuy nhiên, mỗi vòng lặp hiểu cấu trúc lưu trữ riêng. Nếu thuật toán xuất báo cáo cần hỗ trợ nhiều nguồn dữ liệu, ta dễ tạo ra nhiều phiên bản gần như giống nhau hoặc thêm các nhánh kiểm tra kiểu dữ liệu.

Iterator chuyển phần việc di chuyển qua các phần tử sang một đối tượng chuyên trách. Bộ sưu tập cung cấp iterator phù hợp với cấu trúc của nó; phía gọi chỉ làm việc với giao thức chung:

~~~text
Bộ sưu tập mảng ─────────┐
Danh sách liên kết ─────┼── iterator() ──> Iterator ──> mã xử lý
Tập hợp hoặc cây ───────┘
~~~

Nhờ vậy, thuật toán có thể nhận nhiều nguồn dữ liệu có cách lưu trữ khác nhau, miễn là chúng cung cấp cùng giao thức và có ý nghĩa duyệt phù hợp.

## Giao thức Iterator trong Java

Java tách khả năng cung cấp một lượt duyệt khỏi đối tượng giữ trạng thái của lượt duyệt:

- **Iterable<T>** biểu thị một đối tượng có thể cung cấp iterator thông qua phương thức `iterator()`.
- **Iterator<T>** biểu thị một con trỏ duyệt cụ thể. `hasNext()` cho biết còn phần tử hay không; `next()` trả về phần tử kế tiếp và tiến con trỏ.

Mỗi lần gọi `iterator()` trên một collection thông thường sẽ tạo một lượt duyệt mới bắt đầu từ đầu. Hai iterator có trạng thái riêng, nên hai đoạn mã có thể duyệt cùng một collection độc lập.

Vòng lặp `for-each` trong Java sử dụng giao thức này khi đối tượng là `Iterable`:

~~~java
for (SanPham sanPham : danhMuc) {
    xuLy(sanPham);
}
~~~

Về ý tưởng, vòng lặp trên tương đương với việc lấy iterator, kiểm tra `hasNext()` rồi gọi `next()` cho đến khi hết phần tử. Người gọi không cần biết collection dùng mảng hay danh sách liên kết.

Các kiểu dữ liệu phổ biến trong Java đã hỗ trợ giao thức này:

| Cấu trúc | Kiểu duyệt thường gặp | Điều cần hiểu về dữ liệu |
|---|---|---|
| `ArrayList` | Từ phần tử đầu đến cuối | Giữ thứ tự theo vị trí; có thể có phần tử trùng |
| `LinkedList` | Lần theo các nút | Giữ thứ tự danh sách; có thể có phần tử trùng |
| `LinkedHashSet` | Theo thứ tự thêm vào | Không chứa phần tử trùng |
| `TreeSet` | Theo thứ tự sắp xếp | Không chứa phần tử trùng; thứ tự phụ thuộc comparator |
| Cây tự cài đặt | Ví dụ: tiền thứ tự, trung thứ tự hoặc hậu thứ tự | Phải xác định rõ chiến lược duyệt mà iterator đại diện |

`Map` không triển khai `Iterable` trực tiếp. Khi cần duyệt map, hãy chọn góc nhìn dữ liệu muốn xử lý: `entrySet()` để lấy cặp khóa-giá trị, `keySet()` để lấy khóa hoặc `values()` để lấy giá trị. Các view này có thể được duyệt bằng `for-each`.

`Iterator.remove()` là thao tác tùy chọn; iterator không hỗ trợ xóa có thể ném `UnsupportedOperationException`. Khi cần duyệt danh sách theo cả hai chiều hoặc chèn, thay thế phần tử tại vị trí con trỏ, Java cung cấp `ListIterator`, với các thao tác như `hasPrevious()`, `previous()`, `add()` và `set()`. Hãy chọn giao thức theo nhu cầu thực tế thay vì giả định mọi iterator đều có cùng khả năng.

## Ví dụ: một thuật toán nhận nhiều cấu trúc dữ liệu

Ví dụ dưới đây định nghĩa một bộ sưu tập nhỏ lưu phần tử trong mảng. Lớp chỉ công khai `Iterable<T>`; mảng bên trong vẫn được giữ riêng. Iterator nắm chỉ số hiện tại và chịu trách nhiệm kiểm tra giới hạn.

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.NoSuchElementException;
import java.util.Set;

public class MinhHoaIterator {
    static final class BoSuuTapMang<T> implements Iterable<T> {
        private final T[] phanTu;

        @SafeVarargs
        BoSuuTapMang(T... phanTu) {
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
                    return phanTu[viTri++];
                }
            };
        }
    }

    private static <T> void inTatCa(String nhan, Iterable<T> duLieu) {
        System.out.print(nhan + ": ");
        Iterator<T> iterator = duLieu.iterator();

        while (iterator.hasNext()) {
            System.out.print(iterator.next() + " ");
        }
        System.out.println();
    }

    public static void main(String[] args) {
        java.util.List<String> danhSach =
            Arrays.asList("An", "Binh", "Chi");
        Set<String> tapHop =
            new LinkedHashSet<>(Arrays.asList("An", "Binh", "Chi"));
        BoSuuTapMang<String> boSuuTap =
            new BoSuuTapMang<>("An", "Binh", "Chi");

        inTatCa("Danh sach", danhSach);
        inTatCa("Tap hop", tapHop);
        inTatCa("Bo suu tap mang", boSuuTap);
    }
}
~~~

Điểm quan trọng nằm ở kiểu tham số của `inTatCa`: phương thức chỉ yêu cầu `Iterable<T>`. Nó không ép kiểu sang `List`, không truy cập chỉ số và không đọc trường nội bộ. Vì thế, cùng một phương thức có thể nhận `List`, `Set` hoặc bộ sưu tập tự cài đặt.

Nếu thay `BoSuuTapMang` bằng một cây có iterator duyệt trung thứ tự, `inTatCa` vẫn không cần thay đổi. Cây chịu trách nhiệm xác định phần tử nào đến trước; phương thức in chỉ nhận từng phần tử theo thứ tự mà iterator cung cấp.

Ví dụ dùng `LinkedHashSet` để thứ tự đầu ra ổn định theo thứ tự thêm vào. Giao thức `Iterable` chỉ thống nhất cách lấy phần tử tiếp theo; nó không làm cho mọi cấu trúc có cùng thứ tự, cho phép trùng lặp hay cùng quy tắc so sánh. Những đặc tính đó vẫn thuộc về hợp đồng của từng collection và phải được người gọi hiểu rõ.

## Khi nào nên dùng cùng giao thức duyệt?

Iterator đặc biệt phù hợp trong các tình huống sau:

1. **Một thuật toán cần xử lý nhiều kiểu collection.** Các thao tác như in, tuần tự hóa, tính tổng, kiểm tra điều kiện hoặc xuất báo cáo chỉ cần đọc từng phần tử. Nhận `Iterable<T>` giúp thuật toán không phụ thuộc vào lớp cài đặt cụ thể.
2. **Cấu trúc lưu trữ có thể thay đổi.** Một module có thể chuyển từ mảng sang danh sách liên kết hoặc cây mà các thành phần chỉ cần duyệt dữ liệu vẫn giữ nguyên.
3. **Cách duyệt thuộc về cấu trúc dữ liệu.** Với cây, iterator có thể thực hiện duyệt trung thứ tự; với đồ thị, một iterator chuyên biệt có thể lần lượt trả về các đỉnh theo BFS hoặc DFS. Người gọi chỉ cần biết thứ tự được cam kết.
4. **Nguồn dữ liệu muốn cung cấp phần tử theo nhu cầu.** Một iterator có thể tính hoặc nạp phần tử kế tiếp khi được yêu cầu, thay vì buộc mã gọi phải biết cách tạo ra toàn bộ dãy dữ liệu.

Iterator không tự động làm cho mọi cấu trúc dữ liệu thay thế được cho nhau. Nếu nghiệp vụ cần truy cập phần tử theo chỉ số, tìm nút cha, lấy các lá của cây hoặc xét cạnh kề trong đồ thị, giao thức duyệt tuần tự có thể che mất thao tác quan trọng. Khi đó, hãy dùng API chuyên biệt của cấu trúc dữ liệu hoặc một giao thức phong phú hơn.

Một quy tắc thực tế là: nếu mã gọi chỉ cần “lấy phần tử tiếp theo và xử lý”, hãy cân nhắc nhận `Iterable`; nếu mã gọi cần vị trí, hướng duyệt, cập nhật hoặc quan hệ cấu trúc, hãy chọn abstraction thể hiện rõ các nhu cầu đó.

## Thay đổi collection trong lúc duyệt

Khi iterator được tạo, trạng thái của collection có thể thay đổi trước khi lượt duyệt kết thúc. Cách xử lý phụ thuộc vào hợp đồng của collection:

- Với `ArrayList`, thay đổi cấu trúc trực tiếp bên ngoài iterator trong lúc duyệt thường làm iterator ném `ConcurrentModificationException`. Có thể dùng `iterator.remove()` để xóa phần tử vừa trả về nếu iterator hỗ trợ thao tác đó.
- Cơ chế fail-fast của các collection như `ArrayList` chỉ nhằm phát hiện lỗi sử dụng và được Java mô tả là best-effort. Không được xem ngoại lệ này là cơ chế đồng bộ luồng hoặc bảo đảm an toàn khi nhiều luồng cùng sửa dữ liệu.
- Một số collection đồng thời chọn chính sách khác. Chẳng hạn, iterator của `CopyOnWriteArrayList` duyệt trên ảnh chụp trạng thái tại thời điểm tạo iterator; nó không phản ánh các thay đổi về sau và không hỗ trợ xóa qua iterator.
- Với collection tự cài đặt, cần quyết định và ghi rõ chính sách: không cho sửa khi đang duyệt, phát hiện sửa đổi cấu trúc để báo lỗi, duyệt trên bản chụp, hay cho phép một dạng thay đổi nhất quán được xác định trước.

Nếu tự triển khai fail-fast, iterator thường ghi nhận bộ đếm sửa đổi cấu trúc khi được tạo và so sánh với bộ đếm hiện tại trước khi trả phần tử. Cách này giúp phát hiện một số sửa đổi ngoài iterator; nó không thay thế khóa, đồng bộ hoặc thiết kế an toàn luồng. Nếu iterator tự hỗ trợ xóa, cần cập nhật trạng thái kỳ vọng sau thao tác xóa hợp lệ để lượt duyệt không tự báo lỗi vì chính thao tác của nó.

## Các trường hợp biên cần kiểm thử

Một iterator đúng phải xử lý cả trường hợp dữ liệu rỗng và việc người gọi sử dụng giao thức đến giới hạn:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Collection rỗng | `hasNext()` trả `false` ngay từ đầu |
| Gọi `next()` khi không còn phần tử | Ném `NoSuchElementException` |
| Collection có một phần tử | Trả đúng phần tử đó một lần, sau đó hết |
| Gọi `hasNext()` nhiều lần liên tiếp | Không làm dịch chuyển con trỏ |
| Tạo hai iterator trên cùng collection | Mỗi iterator có con trỏ độc lập |
| Duyệt lồng nhau trên collection có thể duyệt lại | Lượt trong không làm thay đổi vị trí của lượt ngoài |
| Collection bị sửa trong khi duyệt | Hành vi đúng với chính sách đã công bố |
| Gọi `remove()` | Chỉ hợp lệ nếu được hỗ trợ và đúng trạng thái theo hợp đồng của `Iterator` |

Có thể dùng JUnit 5 để kiểm tra ít nhất các trường hợp rỗng, hết phần tử và hai iterator độc lập. Giả sử lớp ví dụ ở trên nằm trong cùng package với bài kiểm thử:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BoSuuTapMangTest {
    @Test
    void collectionRongKhongCoPhanTu() {
        MinhHoaIterator.BoSuuTapMang<String> duLieu =
            new MinhHoaIterator.BoSuuTapMang<>();
        Iterator<String> iterator = duLieu.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void moiIteratorCoConTroDocLap() {
        MinhHoaIterator.BoSuuTapMang<Integer> duLieu =
            new MinhHoaIterator.BoSuuTapMang<>(1, 2);
        Iterator<Integer> thuNhat = duLieu.iterator();
        Iterator<Integer> thuHai = duLieu.iterator();

        assertEquals(1, thuNhat.next());
        assertEquals(1, thuHai.next());
        assertEquals(2, thuNhat.next());
        assertEquals(2, thuHai.next());
    }
}
~~~

Khi viết iterator, hãy kiểm tra kỹ hai phương thức cốt lõi: `hasNext()` chỉ trả lời còn phần tử hay không, còn `next()` mới tiêu thụ một phần tử và tiến trạng thái. Đặc biệt, `next()` phải báo `NoSuchElementException` khi đã hết dữ liệu; không nên trả về `null` để biểu thị kết thúc vì `null` có thể là một giá trị hợp lệ trong collection.

## Kết luận áp dụng

Hãy dùng Iterator khi nhiều cấu trúc dữ liệu cần cung cấp một cách duyệt tuần tự thống nhất cho cùng nhóm thuật toán. Collection chịu trách nhiệm về cách lưu trữ và thứ tự duyệt; iterator giữ trạng thái của một lượt duyệt; mã sử dụng chỉ làm việc với giao thức. Trước khi chọn abstraction này, hãy xác nhận rằng thứ tự, phần tử trùng lặp, khả năng sửa đổi và yêu cầu truy cập của collection đã được mô tả đủ rõ để người gọi sử dụng an toàn.
