# Đánh giá tổng chi phí khi `hasNext()` có lọc hoặc tiền nạp

Khi tự cài đặt `Iterator`, ta thường kỳ vọng `hasNext()` chỉ kiểm tra xem còn phần tử hay không, còn `next()` mới thực hiện công việc lấy phần tử. Kỳ vọng đó đúng với nhiều iterator đơn giản, nhưng không còn đúng khi iterator phải lọc dữ liệu hoặc tiền nạp phần tử kế tiếp. Một lần gọi `hasNext()` khi ấy có thể phải đọc nhiều phần tử nguồn, chạy predicate tốn thời gian, hoặc chờ dữ liệu từ một nguồn bên ngoài.

Để đánh giá API chính xác, cần tính chi phí của cả lượt duyệt và quan sát độ trễ ở từng thao tác. Bài học này tập trung vào `Iterator` trong Java, cách một iterator lọc dữ liệu giữ trạng thái lookahead, và những hệ quả đối với `Iterable`, `ListIterator`, thay đổi collection và kiểm thử.

## 1. Xác định công việc mà iterator phải thực hiện

Giả sử iterator nguồn có `N` phần tử. Iterator bọc bên ngoài chỉ trả về những phần tử thỏa mãn một điều kiện, vì vậy kết quả có `M` phần tử, với `0 <= M <= N`.

Để tìm một phần tử phù hợp, iterator có thể phải:

1. Gọi `hasNext()` trên iterator nguồn để biết còn dữ liệu hay không.
2. Gọi `next()` trên nguồn để lấy một ứng viên.
3. Chạy predicate để quyết định giữ hay bỏ ứng viên.
4. Lặp lại cho đến khi tìm được ứng viên phù hợp hoặc nguồn cạn.

Nếu predicate có chi phí trung bình `C_p`, thao tác lấy một ứng viên từ nguồn có chi phí `C_s`, thì một lượt duyệt hết nguồn có chi phí xấp xỉ:

\[
T_{duyet} = O\bigl(N(C_s + C_p)\bigr)
\]

Khi `C_s` và `C_p` là hằng số, tổng thời gian là `O(N)`, dù iterator chỉ trả về `M` phần tử. Không thể kết luận lượt duyệt là `O(M)` chỉ vì người dùng nhận được `M` kết quả. Nếu chỉ một trong một nghìn ứng viên được giữ lại, iterator vẫn phải kiểm tra gần như toàn bộ nguồn.

Chi phí còn phụ thuộc vào nơi thực hiện công việc. Nếu iterator lọc trong `hasNext()`, lần gọi này có thể phải quét qua nhiều ứng viên bị loại. `next()` sau đó thường chỉ lấy phần tử đã được tìm thấy và lưu sẵn. Công việc được chuyển từ `next()` sang `hasNext()`, chứ không biến mất.

## 2. Giữ đúng ý nghĩa của `hasNext()` bằng lookahead

Theo cách sử dụng thông thường của Java Iterator, `hasNext()` cho biết liệu còn phần tử để `next()` trả về hay không. Người gọi có thể gọi `hasNext()` nhiều lần trước khi gọi `next()`. Các lần kiểm tra lặp lại không được làm mất hoặc bỏ qua phần tử kế tiếp ở mức quan sát của người dùng iterator.

Iterator lọc dữ liệu thường phải tiến iterator nguồn qua các phần tử không phù hợp. Khi tìm được một phần tử phù hợp, nó cần giữ phần tử đó trong bộ đệm để `next()` trả về sau. Đây là kỹ thuật lookahead, hay tiền nạp một phần tử.

Trạng thái tối thiểu thường gồm:

- `nextReady`: đã tìm thấy và lưu phần tử kế tiếp hay chưa.
- `nextItem`: phần tử đã lưu. Không dùng `null` làm dấu hiệu chưa có phần tử vì `null` vẫn có thể là một giá trị hợp lệ.
- `finished`: nguồn đã cạn và không thể có thêm kết quả hay chưa.

Ví dụ sau minh họa một iterator lọc có bộ đệm một phần tử:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.function.Predicate;

public final class FilteringIterator<T> implements Iterator<T> {
    private final Iterator<? extends T> source;
    private final Predicate<? super T> predicate;

    private boolean nextReady;
    private boolean finished;
    private T nextItem;

    public FilteringIterator(
            Iterator<? extends T> source,
            Predicate<? super T> predicate) {
        this.source = Objects.requireNonNull(source, "source");
        this.predicate = Objects.requireNonNull(predicate, "predicate");
    }

    private void prepareNext() {
        if (nextReady || finished) {
            return;
        }

        while (source.hasNext()) {
            T candidate = source.next();
            if (predicate.test(candidate)) {
                nextItem = candidate;
                nextReady = true;
                return;
            }
        }

        finished = true;
    }

    @Override
    public boolean hasNext() {
        prepareNext();
        return nextReady;
    }

    @Override
    public T next() {
        prepareNext();
        if (!nextReady) {
            throw new NoSuchElementException();
        }

        T result = nextItem;
        nextItem = null;
        nextReady = false;
        return result;
    }

    @Override
    public void remove() {
        throw new UnsupportedOperationException(
                "Removing through a filtering iterator is not supported");
    }
}
```

`prepareNext()` là điểm duy nhất tìm ứng viên. Nếu đã có phần tử trong bộ đệm hoặc đã biết nguồn cạn, phương thức trả về ngay. Vì vậy, gọi `hasNext()` liên tục sau khi nhận `true` không chạy predicate thêm lần nữa và không tiến nguồn thêm lần nữa. Khi `next()` lấy phần tử đã lưu, bộ đệm được giải phóng để lần chuẩn bị tiếp theo có thể tiếp tục.

Việc `next()` tự gọi `prepareNext()` cũng quan trọng: người dùng được phép gọi `next()` mà không gọi `hasNext()` trước. Khi không còn kết quả, `next()` phải ném `NoSuchElementException` theo hợp đồng của `Iterator`.

Trong ví dụ, `remove()` chủ động không hỗ trợ. Iterator nguồn đã có thể tiến qua nhiều phần tử bị loại và cả phần tử được tiền nạp. Nếu chỉ chuyển tiếp `source.remove()`, thao tác đó có thể xóa phần tử nguồn vừa tiền nạp thay vì phần tử mà iterator bọc ngoài vừa trả về. Muốn hỗ trợ xóa, cần thiết kế và theo dõi riêng chính xác phần tử cuối cùng được trả về cùng quan hệ giữa iterator bọc và iterator nguồn.

## 3. Tính chi phí theo từng thao tác và toàn lượt duyệt

Với bộ đệm một phần tử, có thể phân tích chi phí như sau:

| Tình huống | Công việc có thể xảy ra | Chi phí điển hình |
|---|---|---|
| `hasNext()` khi bộ đệm đã có phần tử | Đọc cờ trạng thái | `O(1)` |
| `hasNext()` khi chưa có phần tử | Đọc và kiểm tra các ứng viên cho đến khi tìm được kết quả | `O(k × (C_s + C_p))` với `k` ứng viên đã kiểm tra |
| `next()` khi bộ đệm đã sẵn sàng | Lấy phần tử và xóa trạng thái bộ đệm | `O(1)` |
| `next()` khi chưa chuẩn bị | Thực hiện cùng công việc tìm kiếm như `hasNext()` | Có thể là `O(N)` trong trường hợp xấu nhất |
| `hasNext()` sau khi đã xác nhận nguồn cạn | Đọc cờ `finished` | `O(1)` |

Trong toàn bộ lượt duyệt, mỗi ứng viên nguồn được lấy và kiểm tra nhiều nhất một lần. Do đó, nếu chi phí nguồn và predicate là hằng số, tổng thời gian là `O(N)`, còn bộ nhớ phụ là `O(1)` vì chỉ lưu một phần tử. Nếu predicate tốn `C_p` thời gian, biểu thức chi phí chi tiết hơn là:

\[
T_{duyet} = O(N \cdot C_s + N \cdot C_p + M)
\]

Số hạng `M` biểu diễn việc trả về các kết quả đã tìm thấy; khi lấy kết quả là thao tác hằng số, số hạng này không làm thay đổi bậc độ phức tạp. Nếu `M = 0`, lần tìm kiếm cuối cùng vẫn có thể phải kiểm tra toàn bộ `N` ứng viên mới kết luận được rằng không còn kết quả.

Số lần gọi phương thức cũng ảnh hưởng đến độ trễ. Gọi `hasNext()` thêm nhiều lần khi bộ đệm đã sẵn sàng chỉ tốn `O(1)` mỗi lần. Ngược lại, nếu cài đặt không lưu ứng viên đã tìm thấy, các lần gọi lặp lại có thể chạy lại predicate, đọc tiếp nguồn hoặc làm mất ứng viên. Một cách cài đặt như vậy vừa có nguy cơ sai hợp đồng vừa có thể khiến tổng công việc tăng mạnh theo số lần kiểm tra `H`.

Với nhiều lớp lọc nối tiếp, mỗi ứng viên có thể đi qua một số predicate khác nhau. Nếu có `K` lớp lọc và mọi ứng viên đều đi qua tất cả các lớp, tổng số lần đánh giá predicate có thể lên đến `N × K`. Nếu một lớp loại bỏ ứng viên sớm, các lớp phía sau không phải xử lý ứng viên đó. Khi phân tích pipeline, hãy đếm số ứng viên thực sự đến từng lớp thay vì chỉ đếm số phần tử đầu vào và đầu ra cuối cùng.

## 4. Tiền nạp giúp gì và đánh đổi điều gì?

Tiền nạp một phần tử có ba lợi ích chính:

- Giữ cho các lần gọi `hasNext()` lặp lại ổn định và không làm mất kết quả.
- Giúp `next()` trả về nhanh khi phần tử kế tiếp đã được tìm thấy.
- Giới hạn bộ nhớ phụ ở mức một phần tử, phù hợp với iterator lọc tuần tự.

Đổi lại, công việc tìm kiếm được thực hiện sớm hơn. Lần gọi `hasNext()` đầu tiên sau mỗi `next()` có thể phải quét qua một đoạn dài không có kết quả. Nếu nguồn đọc từ tệp, cơ sở dữ liệu, mạng hoặc một API phân trang, lần gọi đó thậm chí có thể chặn để chờ dữ liệu. Người gọi chỉ nhìn thấy một lời gọi kiểm tra đơn giản nhưng phải trả độ trễ của thao tác đọc và lọc bên dưới.

Không phải mọi loại tiền nạp đều giống nhau:

| Chiến lược | Bộ nhớ phụ | Tác động đến độ trễ | Phù hợp khi |
|---|---:|---|---|
| Không tiền nạp, nguồn đã biết trực tiếp còn phần tử hay không | `O(1)` | `hasNext()` thường nhanh | Iterator nguồn đơn giản, không cần lọc |
| Tiền nạp một phần tử | `O(1)` | `hasNext()` có thể quét đến kết quả kế tiếp | Lọc tuần tự, cần giữ đúng một kết quả kế tiếp |
| Tiền nạp theo lô `B` phần tử | `O(B)` | Có thể giảm số lần gọi nguồn từ xa, nhưng lần nạp lô có thể chậm | Nguồn phân trang hoặc có chi phí khứ hồi lớn |

Tiền nạp theo lô có thể giảm số lần truy cập mạng, nhưng cần cân nhắc lượng dữ liệu không được sử dụng, bộ nhớ và thời gian chờ trước khi trả kết quả đầu tiên. Không nên tăng kích thước lô chỉ dựa trên thông lượng tối đa; hãy đo cả độ trễ và mức sử dụng bộ nhớ trong tình huống thực tế.

Một API tốt nên mô tả rõ nếu `hasNext()` có thể thực hiện lọc tốn thời gian, đọc nguồn hoặc chặn. Nếu người gọi cần kiểm soát rõ thời điểm I/O, một API đọc theo lô, `poll()` hoặc thao tác bất đồng bộ có thể diễn đạt hành vi phù hợp hơn một `hasNext()` tưởng như chỉ kiểm tra trạng thái.

## 5. Các hệ quả đối với chất lượng API và trạng thái iterator

**Tính lặp lại của `hasNext()`.** Khi `hasNext()` trả về `true`, gọi lại phương thức trước khi gọi `next()` phải tiếp tục chỉ ra cùng phần tử kế tiếp. Khi đã xác nhận hết dữ liệu, những lần gọi sau nên trả về `false` nhanh mà không quét nguồn lần nữa. Hai cờ `nextReady` và `finished` trong ví dụ bảo đảm hai trường hợp này.

**Predicate và ngoại lệ.** Predicate nên tránh tác dụng phụ có thể quan sát được, vì việc lọc xảy ra trong `hasNext()` hoặc trong `next()` nếu người dùng gọi trực tiếp. Nếu predicate ném ngoại lệ, ứng viên đã được lấy khỏi iterator nguồn trước khi predicate chạy nên iterator bọc không thể tự động khôi phục ứng viên đó. API cần ghi rõ hành vi này nếu predicate có thể thất bại. Với predicate có tác dụng phụ, việc người dùng gọi `hasNext()` để thăm dò cũng có thể kích hoạt tác dụng phụ ngoài dự kiến.

**`Iterable` và nhiều lượt duyệt.** `Iterable.iterator()` tạo ra iterator cho một lượt duyệt. Nếu triển khai `Iterable` bằng một iterator dùng chung đã bị tiêu thụ, lần duyệt tiếp theo có thể bắt đầu ở vị trí sai hoặc không còn dữ liệu. Hãy xác định rõ mỗi lời gọi `iterator()` tạo iterator mới hay trả về một trạng thái duyệt dùng chung. Với bộ lọc, trạng thái bộ đệm phải thuộc về từng iterator, không đặt trong predicate hoặc đối tượng dùng chung theo cách khiến hai lượt duyệt can thiệp lẫn nhau.

**`ListIterator` và thao tác hai chiều.** `ListIterator` còn hỗ trợ `previous()`, `set()`, `add()` và `remove()`. Lookahead làm cho việc chuyển tiếp các thao tác này phức tạp hơn vì vị trí vật lý của iterator nguồn có thể đi trước vị trí logic mà người dùng iterator bọc ngoài đang quan sát. Không nên bọc một `ListIterator` bằng bộ lọc rồi chuyển tiếp máy móc các thao tác sửa đổi. Cần định nghĩa rõ chỉ số, phần tử cuối cùng được trả về và hành vi khi đi lùi; nếu không thể bảo đảm các quy tắc đó, hãy giới hạn API ở `Iterator` chỉ đọc.

**Thay đổi collection và duyệt đồng thời.** Iterator của nhiều collection Java có cơ chế fail-fast khi phát hiện thay đổi cấu trúc ngoài iterator. Thời điểm phát hiện phụ thuộc vào cách triển khai iterator nguồn; việc phát hiện `ConcurrentModificationException` không phải cơ chế đồng bộ và không bảo đảm an toàn luồng. Bộ đệm lookahead còn có thể giữ một tham chiếu đến phần tử đã được lấy trước khi collection thay đổi. Vì vậy, không chia sẻ một iterator lọc có trạng thái cho nhiều luồng nếu không có thiết kế đồng bộ rõ ràng. Nếu cần duyệt đồng thời, hãy chọn collection và iterator có ngữ nghĩa đồng thời phù hợp, đồng thời mô tả mức nhất quán mà API cung cấp.

## 6. Kiểm thử chi phí và các trường hợp biên

Kiểm thử kết quả cuối cùng là chưa đủ. Một iterator có thể trả đúng danh sách nhưng gọi predicate nhiều lần, đọc nguồn quá mức hoặc có độ trễ bất ngờ. Hãy dùng iterator nguồn và predicate có bộ đếm để quan sát số lần gọi.

| Trường hợp | Điều cần xác minh |
|---|---|
| Nguồn rỗng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |
| Không có ứng viên nào phù hợp | Nguồn chỉ bị quét hết một lần; các lần `hasNext()` sau trả `false` nhanh |
| Mọi ứng viên đều phù hợp | Mỗi ứng viên được trả đúng một lần và đúng thứ tự |
| Kết quả thưa | Một lần tìm kiếm có thể kiểm tra nhiều ứng viên; không bỏ sót kết quả |
| Gọi `hasNext()` nhiều lần liên tiếp | Khi đã có kết quả trong bộ đệm, bộ đếm nguồn và predicate không tăng |
| Gọi `next()` mà không gọi `hasNext()` | Vẫn trả đúng kết quả kế tiếp |
| Gọi `next()` sau khi hết dữ liệu | Ném `NoSuchElementException` |
| Phần tử hợp lệ có giá trị `null` | Cờ trạng thái phân biệt được `null` hợp lệ với bộ đệm rỗng |
| Predicate ném ngoại lệ | Ngoại lệ được truyền ra và hành vi mất ứng viên đã lấy được hiểu rõ |
| Collection bị thay đổi khi đang duyệt | Hành vi theo đúng ngữ nghĩa iterator nguồn; không dựa vào fail-fast để đồng bộ |

Ví dụ, nếu nguồn lần lượt chứa `[2, 3, 4, 5]` và predicate chỉ giữ số lẻ, lần gọi `hasNext()` đầu tiên phải kiểm tra `2` rồi `3`, lưu `3` và trả về `true`. Gọi `hasNext()` lần thứ hai trước khi gọi `next()` vẫn trả `true`, nhưng số lần kiểm tra predicate vẫn là hai. `next()` trả `3`. Lần chuẩn bị tiếp theo kiểm tra `4`, rồi `5`, và lưu `5`.

Khi đo hiệu năng, hãy đo ít nhất hai khía cạnh riêng:

- **Thông lượng toàn lượt duyệt:** thời gian để tiêu thụ hết iterator với tỷ lệ phần tử được giữ lại và chi phí predicate đại diện cho dữ liệu thật.
- **Độ trễ từng thao tác:** thời gian của lần `hasNext()` đầu tiên, các lần `hasNext()` có bộ đệm, lần tìm kiếm không có kết quả và lần nạp dữ liệu từ xa.

Với Java, có thể dùng JMH cho phép đo hiệu năng vi mô có warm-up và nhiều lần chạy. Không nên chỉ đo một lời gọi `next()` sau khi đã gọi `hasNext()`, vì cách đo đó có thể bỏ qua phần lớn chi phí lọc. Hãy đo cả lượt duyệt từ đầu đến cuối và ghi nhận số lần nguồn, predicate được gọi để giải thích kết quả.

## 7. Quy tắc thiết kế thực tế

Khi `hasNext()` cần lọc hoặc tiền nạp, hãy áp dụng các quy tắc sau:

1. Lưu ứng viên đã tìm được để những lần gọi `hasNext()` lặp lại không đọc hoặc kiểm tra lại ứng viên đó.
2. Dùng cờ trạng thái riêng để phân biệt bộ đệm có dữ liệu, nguồn đã cạn và giá trị `null` hợp lệ.
3. Bảo đảm `next()` tự chuẩn bị dữ liệu nếu người dùng không gọi `hasNext()` trước, và ném `NoSuchElementException` khi đã hết.
4. Phân tích tổng chi phí theo số ứng viên nguồn được kiểm tra, chi phí predicate, số lần gọi nguồn và số lần thăm dò; không chỉ dựa vào số kết quả được trả về.
5. Công bố rõ nếu `hasNext()` có thể quét nhiều phần tử, chạy predicate, đọc I/O hoặc chặn.
6. Chỉ tiền nạp theo lô khi lợi ích giảm số lần truy cập nguồn lớn hơn chi phí bộ nhớ, dữ liệu thừa và độ trễ nạp lô.
7. Xác định rõ hỗ trợ hay không hỗ trợ `remove()` và các thao tác của `ListIterator`; không chuyển tiếp thao tác sửa đổi nếu lookahead làm sai phần tử đích.
8. Kiểm thử số lần gọi, thứ tự phần tử, nguồn rỗng, không có kết quả, predicate lỗi, thay đổi collection và hành vi sau khi iterator cạn.

Một iterator lọc có thể giữ chi phí bộ nhớ ở `O(1)` và tổng thời gian ở `O(N)` khi mỗi ứng viên chỉ được kiểm tra một lần. Tuy nhiên, một lần gọi `hasNext()` riêng lẻ vẫn có thể tốn thời gian tỷ lệ với số ứng viên cần bỏ qua. Đánh giá đúng cả chi phí toàn lượt duyệt lẫn độ trễ của từng thao tác giúp API có hành vi dễ dự đoán và phù hợp với nguồn dữ liệu thực tế.
