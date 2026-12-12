# So sánh chi phí xóa trên mảng với xóa trên cấu trúc liên kết

Trong chương **Độ phức tạp, hiệu năng và chất lượng API**, ta cần hiểu rằng một `Iterator` giúp mã duyệt phần tử mà không phải biết collection lưu dữ liệu bằng cách nào. Tuy nhiên, cùng một lời gọi `Iterator.remove()` có thể có chi phí rất khác nhau tùy cấu trúc bên dưới. Bài này so sánh mảng với danh sách liên kết trong Java, đồng thời chỉ ra cách dùng iterator để xóa an toàn và cách chọn API phù hợp.

Sau bài học, bạn có thể:

- Giải thích vì sao xóa một phần tử ở giữa mảng thường cần dịch chuyển các phần tử còn lại.
- Phân biệt chi phí tìm đến phần tử với chi phí tháo phần tử khỏi danh sách liên kết.
- Dự đoán độ phức tạp khi xóa một phần tử hoặc nhiều phần tử trong lúc duyệt.
- Dùng `Iterator.remove()` đúng quy tắc và chọn API diễn đạt ý định xóa rõ ràng.

## 1. Hai cách tổ chức dữ liệu

### Mảng và danh sách dựa trên mảng

Các phần tử của mảng nằm liên tiếp trong một vùng nhớ. Truy cập phần tử theo chỉ số rất nhanh vì chương trình có thể tính trực tiếp vị trí cần đọc. Đổi lại, mảng Java có kích thước cố định: muốn xóa một phần tử, ta thường phải tạo mảng mới và sao chép các phần tử còn lại.

`ArrayList` dùng một mảng bên trong nhưng tự quản lý dung lượng. Khi xóa phần tử tại chỉ số `i`, các phần tử phía sau phải dịch sang trái để lấp khoảng trống. Nếu xóa phần tử cuối, không có phần tử nào cần dịch chuyển; nếu xóa gần đầu, phần lớn phần tử còn lại phải di chuyển.

### Danh sách liên kết

`LinkedList` trong Java là danh sách liên kết đôi. Mỗi nút lưu phần tử và liên kết đến nút trước, nút sau. Khi đã đứng tại nút cần xóa, việc nối lại hai liên kết xung quanh nút đó chỉ cần một số thao tác cố định. Vì vậy, **tháo một nút đã xác định** có chi phí `O(1)`.

Điểm cần chú ý là danh sách liên kết không cho phép nhảy trực tiếp đến một chỉ số bất kỳ. Muốn tìm nút ở chỉ số `i`, chương trình phải lần theo các liên kết từ đầu hoặc cuối danh sách. Do đó, chi phí tìm vị trí có thể là `O(n)` dù thao tác tháo nút sau đó chỉ là `O(1)`.

## 2. So sánh độ phức tạp của thao tác xóa

Gọi `n` là số phần tử trước khi xóa, `i` là chỉ số cần xóa (đánh số từ `0`) và `k` là số phần tử thỏa điều kiện cần xóa.

| Tình huống | Mảng / `ArrayList` | `LinkedList` |
|---|---|---|
| Xóa ở cuối `ArrayList` | `O(1)` cho thao tác xóa phần tử cuối | `O(1)` nếu đã xác định đầu/cuối cần xóa |
| Xóa tại chỉ số `i` đã biết | `ArrayList` dịch `n - i - 1` phần tử, nên là `O(n - i)` và tối đa `O(n)` | Tìm nút từ đầu hoặc cuối tốn `O(min(i, n - 1 - i))`; tháo nút tốn `O(1)` |
| Xóa theo giá trị | Tìm phần tử `O(n)`, sau đó dịch phần đuôi `O(n)`; tổng thể `O(n)` | Tìm nút `O(n)`, sau đó tháo nút `O(1)`; tổng thể `O(n)` |
| Xóa phần tử hiện tại trong một lượt iterator | Mỗi lần xóa có thể phải dịch phần đuôi, tối đa `O(n)` | Iterator đã đứng tại nút hiện tại nên tháo nút `O(1)` |
| Duyệt một lượt và xóa `k` phần tử phù hợp | Xóa lặp lại có thể tốn `O(nk)`, trường hợp xấu `O(n²)` | Duyệt `O(n)` và mỗi lần tháo nút `O(1)`, tổng thể `O(n)` |

Các độ phức tạp trên mô tả số thao tác theo kích thước dữ liệu, không phải thời gian chạy tuyệt đối. Chẳng hạn, xóa một phần tử cuối `ArrayList` không cần dịch chuyển phần tử nào. Với mảng Java thuần, kích thước không đổi được nên thao tác xóa thường phải cấp phát mảng mới và sao chép `n - 1` phần tử, tức `O(n)`.

Hai trường hợp thường bị nhầm lẫn là **biết chỉ số** và **đã có iterator trỏ đến phần tử**. Với `LinkedList`, `remove(i)` vẫn phải tìm nút theo chỉ số. Ngược lại, khi iterator đã gọi `next()` và trả về phần tử cần xóa, iterator nội bộ đã giữ vị trí nút đó; `remove()` có thể tháo nút trong `O(1)`. API công khai của `LinkedList` không cung cấp trực tiếp đối tượng nút nội bộ cho chương trình.

## 3. Xóa bằng Iterator trong Java

Ví dụ sau xóa các số chẵn khỏi hai danh sách. Cùng một thuật toán hoạt động với `ArrayList` và `LinkedList` vì cả hai đều cung cấp `Iterator`.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;

public class IteratorRemovalExample {
    static void removeEvenNumbers(List<Integer> numbers) {
        Iterator<Integer> iterator = numbers.iterator();

        while (iterator.hasNext()) {
            Integer number = iterator.next();
            if (number % 2 == 0) {
                iterator.remove();
            }
        }
    }

    public static void main(String[] args) {
        List<Integer> arrayList = new ArrayList<>(
            Arrays.asList(1, 2, 3, 4, 5, 6)
        );
        List<Integer> linkedList = new LinkedList<>(
            Arrays.asList(1, 2, 3, 4, 5, 6)
        );

        removeEvenNumbers(arrayList);
        removeEvenNumbers(linkedList);

        System.out.println(arrayList);  // [1, 3, 5]
        System.out.println(linkedList); // [1, 3, 5]
    }
}
```

Kết quả giống nhau vì `Iterator` chuẩn hóa cách duyệt và yêu cầu xóa phần tử vừa được trả về. Chi phí bên dưới vẫn khác nhau:

- Với `ArrayList`, sau khi xóa một số chẵn, các phần tử ở phía sau nó được dịch trái. Nếu có nhiều phần tử cần xóa rải rác, các lần dịch chuyển có thể lặp lại và tổng chi phí đạt `O(n²)`.
- Với `LinkedList`, iterator đi qua danh sách một lần. Mỗi lần gặp số chẵn, nó tháo nút hiện tại bằng cách cập nhật các liên kết lân cận. Tổng chi phí của lượt duyệt và xóa là `O(n)`.

Điều này cho thấy Iterator che giấu cấu trúc lưu trữ ở mức giao diện sử dụng, nhưng không làm cho mọi implementation có cùng hiệu năng.

## 4. Quy tắc sử dụng `Iterator.remove()`

`Iterator.remove()` xóa phần tử được trả về gần nhất bởi `next()`. Cần tuân thủ các quy tắc sau:

1. Phải gọi `next()` trước khi gọi `remove()`.
2. Với mỗi lần gọi `next()`, chỉ được gọi `remove()` tối đa một lần. Gọi `remove()` khi chưa có phần tử hợp lệ để xóa hoặc gọi hai lần liên tiếp sẽ gây `IllegalStateException`.
3. Không tự ý thay đổi cấu trúc collection bằng `list.remove(...)`, `list.add(...)` trong khi iterator đang duyệt. Với các collection fail-fast như `ArrayList` và `LinkedList`, thay đổi cấu trúc bên ngoài iterator có thể khiến lần duyệt tiếp theo ném `ConcurrentModificationException`.
4. `ConcurrentModificationException` là cơ chế phát hiện lỗi theo kiểu best-effort, không phải cơ chế đồng bộ hóa và không làm cho collection an toàn khi nhiều luồng cùng sửa dữ liệu.

Ví dụ không nên dùng:

```java
for (Integer number : numbers) {
    if (number % 2 == 0) {
        numbers.remove(number); // Có thể gây ConcurrentModificationException
    }
}
```

Vòng lặp for-each sử dụng iterator ở bên dưới, nhưng biến `numbers` lại bị sửa trực tiếp. Hãy dùng iterator tường minh như ví dụ trước, hoặc dùng API xóa theo điều kiện nếu cách đó diễn đạt ý định tốt hơn.

## 5. Chọn API phù hợp với ý định

Nếu mục tiêu là xóa mọi phần tử thỏa một điều kiện, `removeIf` thường rõ ràng và ngắn gọn hơn việc tự viết vòng lặp:

```java
numbers.removeIf(number -> number % 2 == 0);
```

Đây là phương thức của `Collection`. Implementation có thể tối ưu cách xóa. Chẳng hạn, `ArrayList` trong các JDK hiện đại có thể gom các phần tử cần giữ rồi dồn chúng theo lô, tránh dịch chuyển đuôi danh sách sau từng lần xóa. Với `LinkedList`, việc duyệt và tháo từng nút vẫn có thể hoàn thành trong `O(n)`. Không nên giả định mọi lớp triển khai `Collection` đều có cùng chiến lược hoặc cùng độ phức tạp nội bộ.

`ListIterator` hữu ích khi cần duyệt hai chiều hoặc vừa duyệt vừa thêm, thay thế, xóa phần tử tại vị trí iterator. Nó mở rộng khả năng thao tác so với `Iterator`, nhưng không thay đổi bản chất chi phí của cấu trúc lưu trữ. Ví dụ, xóa qua `ListIterator` trên `ArrayList` vẫn có thể phải dịch phần tử; trên `LinkedList`, tháo nút hiện tại vẫn là thao tác hằng số.

Khi lựa chọn cấu trúc dữ liệu, hãy cân nhắc cả kiểu truy cập thường xuyên:

- Ưu tiên `ArrayList` khi cần truy cập theo chỉ số, duyệt nhiều, hoặc phần lớn thao tác là đọc và thêm ở cuối. Dữ liệu liên tiếp trong bộ nhớ thường tận dụng cache tốt và có chi phí bộ nhớ thấp hơn.
- Cân nhắc `LinkedList` khi thuật toán thường xuyên duyệt bằng iterator và xóa/chèn ngay tại vị trí iterator đang đứng. Lợi ích của tháo nút `O(1)` chỉ xuất hiện sau khi đã đến đúng nút.
- Nếu thường xuyên tìm một giá trị rồi xóa, cả hai danh sách đều phải tìm tuyến tính `O(n)`. Chỉ nhìn vào chi phí tháo nút sẽ dẫn đến lựa chọn sai.
- Đừng quyết định chỉ từ Big-O. `LinkedList` cần thêm bộ nhớ cho các liên kết và phải đi qua các nút rời rạc; vì vậy, trong nhiều ứng dụng thực tế, `ArrayList` vẫn chạy nhanh hơn dù có thao tác dịch chuyển.

## 6. Cách kiểm tra và đo hiệu năng

Khi đánh giá một lựa chọn, hãy xác định chính xác thao tác mà chương trình thực hiện:

1. Phần tử cần xóa đã biết chỉ số, đã biết giá trị, hay iterator đã đi đến vị trí đó?
2. Chương trình xóa một phần tử hay xóa nhiều phần tử trong cùng một lượt?
3. Dữ liệu có thường xuyên được duyệt, truy cập ngẫu nhiên, thêm ở cuối hay sửa ở giữa?
4. Có thể dùng `removeIf` hoặc xây dựng collection kết quả mới thay cho nhiều lần xóa rời rạc không?

Nếu cần benchmark, hãy tạo dữ liệu đủ lớn, dùng cùng dữ liệu đầu vào và cùng điều kiện chạy cho mỗi cấu trúc. Tách thời gian tìm kiếm khỏi thời gian xóa nếu muốn kiểm tra riêng hai chi phí. Tránh đo một lần duy nhất hoặc dùng danh sách quá nhỏ: chi phí khởi động JVM, JIT compilation, cấp phát bộ nhớ và nhiễu của hệ thống có thể lấn át khác biệt thuật toán. Với benchmark Java nghiêm túc, nên dùng JMH thay vì tự đo bằng một lần gọi `System.nanoTime()`.

## 7. Các trường hợp biên cần kiểm thử

Khi tự cài đặt iterator hoặc viết thuật toán xóa qua iterator, hãy kiểm tra ít nhất các trường hợp sau:

- Danh sách rỗng: `hasNext()` trả về `false`; không gọi `next()` hoặc `remove()` khi chưa có phần tử được trả về.
- Danh sách chỉ có một phần tử: xóa phần tử đó phải để lại danh sách rỗng.
- Xóa phần tử đầu, phần tử cuối và phần tử ở giữa.
- Không có phần tử nào thỏa điều kiện và tất cả phần tử đều thỏa điều kiện.
- Hai phần tử cần xóa nằm cạnh nhau; iterator vẫn phải tiếp tục đúng phần tử kế tiếp sau khi xóa.
- Gọi `remove()` trước `next()` hoặc gọi hai lần sau cùng một `next()` phải được xử lý theo hợp đồng API, thường là `IllegalStateException`.
- Collection không hỗ trợ xóa có thể ném `UnsupportedOperationException` khi gọi `remove()`.
- Có thay đổi cấu trúc từ bên ngoài iterator trong lúc duyệt: kiểm tra hành vi fail-fast theo hợp đồng của implementation, nhưng không dựa vào ngoại lệ này để đồng bộ luồng.

## 8. Kết luận

Xóa khỏi mảng hoặc `ArrayList` thường tốn chi phí dịch chuyển các phần tử phía sau vị trí bị xóa. Xóa khỏi danh sách liên kết có thể chỉ cần tháo nút trong `O(1)`, nhưng chỉ sau khi đã tìm được nút đó. Iterator giúp viết thuật toán duyệt và xóa độc lập với cách lưu trữ; để đánh giá hiệu năng, vẫn phải xét implementation, vị trí xóa, số lần xóa và kiểu truy cập của ứng dụng. Chọn API đúng ý định, tuân thủ hợp đồng `Iterator.remove()` và kiểm thử các trường hợp biên sẽ giúp mã vừa rõ ràng vừa có hiệu năng phù hợp.
