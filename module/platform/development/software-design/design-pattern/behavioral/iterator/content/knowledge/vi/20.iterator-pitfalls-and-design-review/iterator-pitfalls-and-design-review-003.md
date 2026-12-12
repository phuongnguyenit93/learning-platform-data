# Di chuyển con trỏ trong hasNext() làm bỏ sót phần tử

Iterator tách việc kiểm tra còn phần tử hay không khỏi việc lấy phần tử kế tiếp. `hasNext()` trả lời câu hỏi liệu lần gọi `next()` tiếp theo có thể trả về một phần tử hay không; `next()` mới là thao tác tiêu thụ phần tử và chuyển vị trí duyệt. Nếu cài đặt `hasNext()` tự tăng con trỏ, mỗi lần kiểm tra có thể làm thay đổi vị trí mà `next()` sẽ đọc. Một lời gọi kiểm tra lặp lại, một vòng lặp `while` hoặc cú pháp `for-each` khi đó có thể bỏ qua phần tử, trả sai thứ tự hoặc báo hết dữ liệu quá sớm.

Trong mẫu Iterator, mã sử dụng chỉ cần dựa vào hợp đồng `Iterator`: có thể gọi `hasNext()` nhiều lần trước `next()`, và `next()` phải trả về phần tử kế tiếp chưa được tiêu thụ. Khi không còn phần tử, `next()` ném `NoSuchElementException`. Bài học này phân tích lỗi dịch chuyển con trỏ trong `hasNext()`, cách thiết kế iterator dựa trên chỉ số và cách xử lý nguồn dữ liệu cần đọc trước bằng bộ đệm.

## 1. Phân chia trách nhiệm giữa hasNext() và next()

Hai phương thức có trách nhiệm khác nhau:

- `hasNext()` kiểm tra trạng thái duyệt và trả về `true` hoặc `false`. Việc gọi phương thức này lặp lại trước lần `next()` tiếp theo không được làm mất phần tử sắp trả về.
- `next()` lấy phần tử kế tiếp, sau đó cập nhật vị trí duyệt để lần gọi tiếp theo chuyển sang phần tử sau nó.

Ví dụ, với danh sách `[A, B, C]`, một iterator đúng phải duy trì hành vi sau:

| Thao tác | Kết quả | Phần tử kế tiếp mà `next()` sẽ trả về |
|---|---|---|
| `hasNext()` | `true` | `A` |
| `hasNext()` lần nữa | `true` | `A` |
| `next()` | `A` | `B` |
| `hasNext()` | `true` | `B` |
| `next()` | `B` | `C` |
| `next()` | `C` | Không còn phần tử |
| `hasNext()` | `false` | Không còn phần tử |

Điểm cốt lõi là lời gọi `hasNext()` không tiêu thụ phần tử theo cách mà người dùng có thể quan sát. Một iterator có thể đọc trước dữ liệu từ nguồn bên dưới để xác định có phần tử hay không, nhưng nếu làm vậy thì phải giữ phần tử đã đọc trong bộ đệm để `next()` vẫn trả về đúng phần tử đó. Trạng thái đọc trước nội bộ không được làm mất phần tử trong hợp đồng công khai.

## 2. Lỗi thường gặp: tăng con trỏ trong hasNext()

Giả sử iterator lưu một danh sách và một chỉ số `cursor`. Cách cài đặt sau bị lỗi vì `hasNext()` vừa kiểm tra vừa tăng chỉ số:

```java
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class BrokenIterator<T> implements Iterator<T> {
    private final List<T> elements;
    private int cursor = -1;

    BrokenIterator(List<T> elements) {
        this.elements = elements;
    }

    @Override
    public boolean hasNext() {
        return ++cursor < elements.size();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException();
        }
        return elements.get(cursor);
    }
}
```

Với danh sách `[A, B, C]`, vòng lặp sau không duyệt đúng:

```java
Iterator<String> iterator = new BrokenIterator<>(List.of("A", "B", "C"));
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Lần gọi `hasNext()` trong điều kiện vòng lặp tăng `cursor` để kiểm tra phần tử đầu tiên. Sau đó `next()` lại gọi `hasNext()` và tăng `cursor` lần nữa trước khi lấy phần tử. Vì vậy, iterator đã dịch chuyển qua một vị trí trước khi trả dữ liệu; trong trường hợp trên, phần tử đầu tiên bị bỏ qua. Với collection chỉ có một phần tử, `hasNext()` ở điều kiện vòng lặp trả về `true`, nhưng lời gọi `next()` tiếp theo có thể ném `NoSuchElementException` vì lần kiểm tra thứ hai đã đẩy con trỏ vượt quá phần tử duy nhất.

Lỗi này thường xuất hiện khi người viết xem `hasNext()` như một thao tác “lấy thử” phần tử kế tiếp. Nhưng `hasNext()` được gọi bởi nhiều kiểu mã sử dụng: vòng lặp `while`, vòng lặp `for-each`, `forEachRemaining()` hoặc chính `next()` để kiểm tra trạng thái. Một phương thức kiểm tra có tác dụng phụ làm thay đổi vị trí duyệt khiến kết quả phụ thuộc vào số lần và cách gọi kiểm tra.

Một biến thể cũng sai là tăng con trỏ ngay cả khi chỉ muốn trả lời câu hỏi còn dữ liệu hay không:

```java
@Override
public boolean hasNext() {
    if (cursor < elements.size()) {
        cursor++;
        return true;
    }
    return false;
}
```

Nếu người gọi thực hiện `hasNext()` hai lần liên tiếp, iterator đã tiến qua hai vị trí dù chưa trả về phần tử nào. Khi `next()` được gọi, phần tử đầu tiên có thể đã bị bỏ qua. Ngay cả khi một vòng lặp đơn giản tình cờ chạy đúng với một cách phối hợp cụ thể giữa hai phương thức, API vẫn sai vì không giữ được hợp đồng khi người dùng gọi `hasNext()` nhiều lần.

## 3. Cài đặt iterator dựa trên chỉ số đúng cách

Với một danh sách có thể truy cập theo chỉ số, cách đơn giản là để `hasNext()` chỉ so sánh chỉ số hiện tại với kích thước danh sách. `next()` kiểm tra còn phần tử, lấy phần tử tại chỉ số hiện tại rồi mới tăng chỉ số:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;

final class IndexIterator<T> implements Iterator<T> {
    private final List<T> elements;
    private int cursor;

    IndexIterator(List<T> source) {
        this.elements = new ArrayList<>(source);
        this.cursor = 0;
    }

    @Override
    public boolean hasNext() {
        return cursor < elements.size();
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more elements");
        }
        return elements.get(cursor++);
    }
}
```

Trong ví dụ, constructor tạo một bản sao nông của danh sách nguồn. Điều đó giúp kích thước và cấu trúc mà iterator dựa vào không bị thay đổi bởi thao tác thêm hoặc xóa trên danh sách gốc sau khi iterator được tạo. Các đối tượng phần tử vẫn là cùng tham chiếu; nếu cần snapshot cả trạng thái từng phần tử, cần dùng đối tượng bất biến hoặc một chiến lược sao chép phù hợp.

Nếu danh sách nguồn được chia sẻ và có thể bị thay đổi đồng thời ngay trong lúc tạo bản sao, thao tác sao chép cũng cần được bảo vệ bằng đồng bộ hóa thích hợp. Việc tạo snapshot không tự làm cho một nguồn đang bị ghi đồng thời trở nên an toàn.

Ở đây, `hasNext()` chỉ đọc `cursor` và `elements.size()`. Nó không tăng, giảm hoặc đặt lại `cursor`. `next()` là nơi duy nhất tiêu thụ một phần tử và tăng chỉ số. `next()` vẫn tự kiểm tra trạng thái bằng `hasNext()`, vì người dùng được phép gọi `next()` mà không gọi `hasNext()` trước.

Hợp đồng cũng yêu cầu ném `NoSuchElementException` khi đã hết phần tử. Không nên trả về `null` để biểu thị hết dữ liệu, vì `null` có thể là một phần tử hợp lệ trong nhiều collection. Dùng exception theo hợp đồng giúp phân biệt rõ phần tử có giá trị `null` với trạng thái iterator đã cạn.

## 4. Khi hasNext() cần đọc trước nguồn dữ liệu

Không phải nguồn nào cũng hỗ trợ truy cập theo chỉ số hoặc kiểm tra sự tồn tại của phần tử mà không đọc nguồn. Ví dụ, iterator bọc một luồng đọc tuần tự có thể phải gọi phương thức đọc của nguồn để biết có dữ liệu tiếp theo hay không. Trong trường hợp đó, `hasNext()` có thể thực hiện thao tác đọc trước nội bộ, nhưng phải lưu kết quả vào một bộ đệm.

Một thiết kế tổng quát dùng hai trạng thái riêng:

- `ready`: bộ đệm hiện đang chứa một phần tử đã đọc trước.
- `finished`: nguồn đã xác nhận hết dữ liệu.

Không dùng riêng `nextItem == null` để xác định bộ đệm có dữ liệu hay không, vì nguồn có thể chứa phần tử `null`. Cờ `ready` tách biệt trạng thái bộ đệm khỏi giá trị phần tử:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class LookAheadIterator<T> implements Iterator<T> {
    private final Iterator<T> source;
    private T nextItem;
    private boolean ready;
    private boolean finished;

    LookAheadIterator(Iterator<T> source) {
        this.source = source;
    }

    @Override
    public boolean hasNext() {
        if (!ready && !finished) {
            if (source.hasNext()) {
                nextItem = source.next();
                ready = true;
            } else {
                finished = true;
            }
        }
        return ready;
    }

    @Override
    public T next() {
        if (!hasNext()) {
            throw new NoSuchElementException("No more elements");
        }

        T result = nextItem;
        nextItem = null;
        ready = false;
        return result;
    }
}
```

Khi `hasNext()` lần đầu được gọi, iterator đọc một phần tử từ `source` và đặt `ready = true`. Những lần gọi `hasNext()` tiếp theo chỉ thấy `ready` đã bật nên trả về `true` mà không đọc thêm nguồn. Khi `next()` lấy phần tử trong bộ đệm, nó xóa giá trị và đặt `ready = false`; lần kiểm tra kế tiếp mới đọc phần tử tiếp theo. Nếu nguồn đã hết, `finished` giữ trạng thái cạn để các lần kiểm tra sau tiếp tục trả `false`.

Điểm cần phân biệt: iterator bọc có thể đã gọi `source.next()` trong `hasNext()`, tức là con trỏ của nguồn bên dưới đã tiến. Nhưng phần tử đó đã được giữ lại trong bộ đệm, nên con trỏ logic mà người dùng nhìn thấy vẫn chưa tiêu thụ phần tử. Đây là cách đọc trước hợp lệ; bỏ phần tử vừa đọc mà không lưu lại mới là lỗi.

Lớp ví dụ trên không hỗ trợ xóa phần tử khỏi nguồn; `Iterator.remove()` mặc định sẽ ném `UnsupportedOperationException`. Nếu API cần hỗ trợ `remove()`, phải thiết kế thêm quy tắc rõ ràng về việc phần tử được xóa là phần tử đã trả về gần nhất, và bảo đảm thao tác xóa không nhầm phần tử đang nằm trong bộ đệm. Không nên thêm `remove()` một cách tùy tiện vào iterator đọc trước.

## 5. Cách lỗi lan sang for-each và forEachRemaining()

Vòng lặp `for-each` trên một đối tượng `Iterable` sử dụng iterator ở bên dưới. Có thể hình dung cấu trúc:

```java
for (String value : values) {
    process(value);
}
```

được thực hiện gần tương đương với:

```java
for (Iterator<String> it = values.iterator(); it.hasNext(); ) {
    String value = it.next();
    process(value);
}
```

Vì vậy, một lỗi trong `hasNext()` ảnh hưởng trực tiếp đến vòng lặp `for-each`. Người dùng có thể không gọi `hasNext()` bằng tay nhưng vẫn gặp hiện tượng bỏ sót phần tử. Phương thức `forEachRemaining()` cũng dựa vào trạng thái iterator và phải tiêu thụ từng phần tử còn lại theo đúng thứ tự. Nếu iterator tăng con trỏ sai trong `hasNext()`, các cách duyệt tiện ích này cũng có thể bỏ sót hoặc kết thúc sớm.

Một `Iterable` nên tạo iterator mới với trạng thái ban đầu độc lập cho mỗi lượt duyệt, trừ khi API công bố rõ rằng nó chỉ cung cấp một lượt duyệt duy nhất. Ví dụ:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

final class NumberRange implements Iterable<Integer> {
    private final List<Integer> values;

    NumberRange(List<Integer> values) {
        this.values = new ArrayList<>(values);
    }

    @Override
    public Iterator<Integer> iterator() {
        return new IndexIterator<>(values);
    }
}
```

Nếu `iterator()` trả về cùng một iterator đã dùng trước đó, lượt `for-each` thứ hai có thể bắt đầu ở cuối và không thấy phần tử nào. Đó là một lỗi thiết kế khác liên quan đến trạng thái iterator bị chia sẻ; cần kiểm thử riêng với yêu cầu tạo iterator mới cho mỗi lượt duyệt.

## 6. Kiểm thử để phát hiện việc hasNext() làm dịch chuyển con trỏ

Kiểm thử cần gọi `hasNext()` nhiều lần liên tiếp trước khi gọi `next()`. Nếu chỉ dùng một vòng `while (hasNext()) next()`, một số lỗi tinh vi có thể bị che khuất bởi cách hai phương thức phối hợp với nhau. Hãy kiểm tra trực tiếp hợp đồng độc lập của từng phương thức.

Ví dụ JUnit 5 dưới đây xác minh rằng kiểm tra lặp không làm bỏ qua phần tử, và `next()` vẫn hoạt động khi không có lời gọi `hasNext()` ngay trước đó:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Iterator;
import java.util.NoSuchElementException;

import org.junit.jupiter.api.Test;

class IndexIteratorTest {
    @Test
    void repeatedHasNextDoesNotSkipElements() {
        Iterator<String> iterator = new IndexIterator<>(List.of("A", "B", "C"));

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("A", iterator.next());

        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertEquals("B", iterator.next());

        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
```

Ngoài ra, nên có các trường hợp kiểm thử sau:

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Danh sách rỗng | `hasNext()` trả `false`; `next()` ném `NoSuchElementException` |
| Danh sách một phần tử | Nhiều lần `hasNext()` đều trả `true` trước lần `next()`; phần tử được trả đúng một lần |
| Nhiều lần `hasNext()` trước mỗi `next()` | Không phần tử nào bị bỏ qua hoặc lặp lại |
| Gọi `next()` không gọi `hasNext()` trước | Vẫn trả đúng phần tử kế tiếp; chỉ ném exception nếu đã hết |
| Gọi `hasNext()` sau khi đã cạn | Mọi lần đều trả `false` |
| Phần tử có giá trị `null` trong iterator đọc trước | `hasNext()` vẫn trả `true` khi bộ đệm chứa `null`; `next()` trả đúng `null` |
| Duyệt bằng `for-each` | Tất cả phần tử xuất hiện đúng một lần và đúng thứ tự |
| Gọi `iterator()` hai lần trên `Iterable` | Hai iterator có trạng thái duyệt độc lập nếu API hứa hỗ trợ nhiều lượt |

Với iterator có bộ đệm, hãy kiểm thử thêm rằng nguồn chỉ được đọc một lần cho mỗi phần tử, dù `hasNext()` được gọi nhiều lần. Có thể dùng một iterator nguồn kiểm đếm số lần `next()` được gọi để xác minh không có thao tác đọc trước dư thừa.

## 7. Những sai lầm thiết kế và cách rà soát

Các dấu hiệu sau thường cho thấy iterator có thể làm mất phần tử:

- `hasNext()` có biểu thức `cursor++`, `++cursor`, `index++` hoặc gọi một hàm tiêu thụ phần tử.
- `hasNext()` gọi `next()` trên iterator nguồn nhưng không lưu phần tử đã đọc.
- `next()` và `hasNext()` cùng cập nhật một con trỏ mà không có quy tắc phân chia trách nhiệm rõ ràng.
- Trạng thái “đã đọc trước” được biểu diễn bằng `null`, khiến phần tử `null` bị nhầm với bộ đệm rỗng.
- Kiểm thử chỉ gọi `hasNext()` một lần trước mỗi `next()` và không kiểm tra gọi lặp.
- `Iterable.iterator()` trả về một iterator dùng chung, làm lượt duyệt mới kế thừa vị trí của lượt trước.

Khi rà soát mã, hãy tìm mọi điểm thay đổi chỉ số hoặc trạng thái nguồn. Hỏi rõ thao tác nào làm một phần tử trở thành “đã tiêu thụ”, thao tác nào chỉ xác định sự tồn tại, và phần tử đọc trước được giữ ở đâu. Với nguồn có thể đọc một lần, cần chỉ ra cờ hoặc cấu trúc bộ đệm bảo đảm dữ liệu không bị mất.

Một iterator đúng phải duy trì các bất biến đơn giản: `hasNext()` không làm thay đổi phần tử kế tiếp có thể quan sát; mỗi lần `next()` thành công trả về đúng một phần tử chưa tiêu thụ; sau khi iterator cạn, `hasNext()` trả `false` và `next()` ném `NoSuchElementException`. Nếu cần đọc trước, bộ đệm phải giữ nguyên phần tử cho đến khi `next()` trả nó cho người gọi.

## 8. Bài tập tự kiểm tra

1. Cho một iterator có `cursor = -1`, `hasNext()` thực hiện `++cursor < size`, còn `next()` gọi `hasNext()` trước khi trả `elements.get(cursor)`. Hãy mô phỏng từng bước với danh sách ba phần tử và xác định phần tử nào bị bỏ qua.
2. Sửa iterator trên sao cho `hasNext()` chỉ kiểm tra trạng thái và `next()` là nơi duy nhất tăng chỉ số sau khi lấy phần tử.
3. Viết một test gọi `hasNext()` bốn lần trước `next()`. Test cần xác minh phần tử đầu tiên vẫn được trả về.
4. Thay danh sách bằng một iterator nguồn chỉ đọc tuần tự. Thiết kế bộ đệm để `hasNext()` có thể đọc trước mà không làm mất phần tử, kể cả khi phần tử đó là `null`.
5. Tạo một `Iterable` có thể duyệt hai lần. Xác minh mỗi lần gọi `iterator()` trả về một iterator mới bắt đầu từ phần tử đầu tiên.

Khi cài đặt mẫu Iterator, hãy giữ ranh giới rõ ràng giữa kiểm tra và tiêu thụ. `hasNext()` trả lời liệu còn phần tử, còn `next()` mới chuyển vị trí duyệt. Với nguồn cần đọc trước, hãy giữ phần tử trong bộ đệm cho đến khi trả nó cho người gọi. Thiết kế này giúp vòng lặp thông thường, `for-each` và các API duyệt tiện ích hoạt động nhất quán mà không bỏ sót dữ liệu.
