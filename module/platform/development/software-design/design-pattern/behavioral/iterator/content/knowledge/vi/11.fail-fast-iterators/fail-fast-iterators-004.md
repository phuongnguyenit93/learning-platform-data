# Thiết kế modCount cho các thay đổi cấu trúc của tập hợp tùy chỉnh

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `modCount` dùng để phát hiện thay đổi cấu trúc trong một collection.
- Phân biệt structural modification với thay đổi giá trị không làm đổi cấu trúc.
- Quyết định thao tác nào cần tăng `modCount` và thao tác nào không.
- Thiết kế iterator lưu `expectedModCount` và kiểm tra tính hợp lệ của lượt duyệt.
- Cho phép iterator tự xóa phần tử mà vẫn đồng bộ lại phiên bản thay đổi.
- Hiểu fail-fast chỉ là cơ chế phát hiện lỗi best-effort, không phải đồng bộ luồng.
- Kiểm thử các thay đổi bên ngoài iterator, thao tác no-op và các trường hợp biên.

## Vì sao collection cần theo dõi thay đổi cấu trúc?

Một iterator thường lưu trạng thái duyệt như chỉ số phần tử tiếp theo, tham chiếu đến nút hiện tại hoặc ngăn xếp các nút cần thăm. Trạng thái đó được xây dựng dựa trên cấu trúc collection tại một thời điểm.

Giả sử iterator của một danh sách đang ở chỉ số 2. Nếu mã khác xóa phần tử ở chỉ số 0, các phần tử phía sau dịch trái một vị trí. Chỉ số 2 có thể trỏ đến phần tử khác so với dự định. Nếu mã khác chèn phần tử hoặc thay đổi cấu trúc cây, trạng thái duyệt cũng có thể trở nên không còn phù hợp.

Một collection tùy chỉnh có thể phát hiện một số tình huống như vậy bằng bộ đếm phiên bản thay đổi cấu trúc, thường đặt tên là `modCount` (modification count). Mỗi iterator ghi lại giá trị bộ đếm khi được tạo. Trước khi thực hiện một bước duyệt quan trọng, iterator so sánh phiên bản hiện tại với phiên bản đã ghi nhận. Nếu khác nhau, iterator ném `ConcurrentModificationException`.

```mermaid
sequenceDiagram
    participant C as Collection
    participant I as Iterator
    participant X as Client khác
    I->>C: đọc modCount = 4 khi tạo
    X->>C: add(element)
    C->>C: cập nhật cấu trúc và modCount = 5
    I->>C: next()
    I->>I: so sánh expectedModCount=4 với modCount=5
    I-->>X: ConcurrentModificationException
```

`modCount` không ngăn collection bị thay đổi. Nó chỉ giúp iterator nhận ra rằng giả định về cấu trúc ban đầu có thể không còn đúng.

## Structural modification là gì?

Structural modification là thao tác thay đổi cấu trúc logic mà iterator dựa vào để duyệt. Với một danh sách mảng động, các thao tác thường được xem là thay đổi cấu trúc gồm:

- Thêm phần tử, làm thay đổi số lượng hoặc vị trí các phần tử.
- Xóa phần tử, làm thay đổi số lượng hoặc dịch chuyển phần tử.
- Xóa toàn bộ danh sách khi danh sách đang có phần tử.
- Chèn một đoạn phần tử hoặc xóa một đoạn phần tử.
- Sắp xếp hoặc đảo thứ tự nếu thiết kế collection xem thứ tự duyệt là một phần của cấu trúc iterator đang theo dõi.

Ngược lại, thay thế giá trị tại một vị trí thường không làm thay đổi cấu trúc:

```java
list.set(index, newValue);
```

Nếu số lượng và vị trí logic vẫn giữ nguyên, iterator có thể tiếp tục. Tùy hợp đồng, iterator có thể nhìn thấy giá trị mới nếu nó chưa đọc vị trí đó.

Phân loại chính xác phụ thuộc vào collection. Với danh sách, `set` thường không structural. Với cây tìm kiếm, thay đổi khóa của một nút có thể phá vỡ thứ tự cây, vì vậy phải được xem là thay đổi cấu trúc hoặc phải thực hiện bằng thao tác xóa rồi chèn lại. Với heap, thay đổi độ ưu tiên của phần tử có thể làm sai invariant heap dù số phần tử không đổi.

### Bảng quyết định cho một danh sách tùy chỉnh

| Thao tác | Thay đổi cấu trúc? | Có tăng `modCount`? | Lý do |
|---|---:|---:|---|
| `add(element)` | Có | Có | Số phần tử tăng và phần tử mới xuất hiện trong thứ tự duyệt. |
| `add(index, element)` | Có | Có | Phần tử được chèn và các phần tử sau dịch vị trí. |
| `remove(index)` | Có | Có | Phần tử biến mất và các phần tử sau dịch vị trí. |
| `clear()` trên danh sách không rỗng | Có | Có | Toàn bộ phần tử bị loại bỏ. |
| `clear()` trên danh sách rỗng | Không | Không | Trạng thái logic không đổi. |
| `set(index, value)` | Thường không | Không | Chỉ thay giá trị tại vị trí hiện có. |
| `ensureCapacity(n)` | Không | Không | Chỉ đổi mảng nền, không đổi dãy phần tử logic. |
| `trimToSize()` | Không | Không | Chỉ giảm vùng dự trữ, không đổi nội dung hoặc thứ tự. |
| `remove(value)` khi không tìm thấy | Không | Không | Collection không thay đổi. |
| `sort()` hoặc `reverse()` | Theo hợp đồng | Thường có nếu thứ tự là cấu trúc duyệt | Thứ tự phần tử thay đổi, iterator theo vị trí cũ có thể không còn đúng. |

Đừng tăng `modCount` cho mọi lời gọi setter một cách máy móc. Nếu tăng cả khi không có thay đổi cấu trúc, iterator có thể bị vô hiệu hóa không cần thiết. Ngược lại, nếu quên tăng khi cấu trúc thực sự thay đổi, iterator có thể tiếp tục với trạng thái sai.

## Quy tắc cập nhật modCount

Một thiết kế dễ hiểu thường tuân theo các nguyên tắc sau:

1. `modCount` thuộc về collection, không thuộc về iterator.
2. Mỗi thao tác làm thay đổi cấu trúc logic phải cập nhật `modCount`.
3. Thao tác không làm thay đổi cấu trúc không tăng bộ đếm.
4. Thao tác không thành công hoặc no-op không nên tăng bộ đếm nếu trạng thái collection không đổi.
5. Mọi đường sửa đổi phải đi qua các phương thức quản lý trạng thái của collection, tránh thay đổi mảng hoặc nút nội bộ mà quên cập nhật bộ đếm.
6. Iterator ghi nhận một bản sao giá trị bộ đếm khi được tạo, rồi so sánh với bộ đếm hiện tại.

Thông thường, `modCount` là một trường `int`. Đây là quy ước quen thuộc trong các collection của Java, nhưng không phải một bộ đếm duy nhất tuyệt đối: nó có thể tràn sau số lượng thay đổi rất lớn. Fail-fast vốn chỉ best-effort nên không được dùng như cơ chế bảo đảm tính đúng đắn. Nếu thiết kế cần phiên bản dài hơn, có thể chọn `long`, nhưng điều đó cũng không biến bộ đếm thành cơ chế đồng bộ luồng.

### Tăng một lần cho một thao tác logic

Với thao tác thêm một phần tử, tăng bộ đếm một lần sau khi thay đổi thành công. Với thao tác batch như `addAll`, có thể tăng một lần nếu cả thao tác làm thay đổi cấu trúc. Điều quan trọng là iterator chỉ cần biết phiên bản đã đổi, không cần biết chính xác có bao nhiêu phần tử được thêm.

Nếu thao tác batch có thể thất bại giữa chừng, hãy xác định rõ tính nguyên tử của API. Nếu collection đã thay đổi một phần rồi ném ngoại lệ, bộ đếm phải phản ánh việc cấu trúc đã thay đổi. Một cách thiết kế dễ kiểm soát là chuẩn bị dữ liệu và cấp phát cần thiết trước, sau đó áp dụng thay đổi thành một bước commit rồi tăng `modCount`.

## expectedModCount trong iterator

Iterator cần lưu phiên bản mà nó đã quan sát lúc được tạo. Tên thường dùng là `expectedModCount`:

```java
private int expectedModCount = modCount;

private void checkForComodification() {
    if (expectedModCount != modCount) {
        throw new ConcurrentModificationException();
    }
}
```

Khi `next()` được gọi, iterator kiểm tra phiên bản trước khi đọc phần tử. Nếu phiên bản đã thay đổi, nó dừng ngay thay vì tiếp tục dựa vào cursor cũ.

Có thể kiểm tra trong `hasNext()` nữa để phát hiện sớm hơn. Tuy nhiên, hợp đồng fail-fast không yêu cầu mọi implementation phải ném ngoại lệ tại đúng cùng một phương thức hoặc đúng cùng thời điểm. Một số iterator chuẩn chỉ kiểm tra trong các thao tác làm tiến trạng thái hoặc thao tác sửa đổi. Vì vậy, kiểm thử nên dựa trên hợp đồng của collection tự viết, không suy rộng vị trí ném ngoại lệ sang mọi implementation Java.

### Vì sao cần kiểm tra trước khi đọc?

Giả sử danh sách có `[A, B, C]`, iterator đã trả `A` và cursor là 1. Một thao tác bên ngoài xóa `A`, làm danh sách thành `[B, C]`. Nếu iterator không kiểm tra phiên bản, `next()` có thể trả `C` và bỏ sót `B`. Với danh sách liên kết, tham chiếu nút cũ có thể không còn thuộc danh sách. Với cây, ngăn xếp đường đi có thể không phản ánh cấu trúc hiện tại.

Fail-fast không sửa trạng thái iterator để thích nghi với thay đổi. Nó báo rằng client nên dừng và tạo một iterator mới nếu muốn duyệt cấu trúc hiện tại.

## Ví dụ: danh sách tùy chỉnh có modCount

Ví dụ sau cài đặt một danh sách đơn giản dùng mảng. Nó hỗ trợ thêm, xóa theo chỉ số, thay giá trị và xóa toàn bộ. Iterator fail-fast giữ cursor, `lastReturned` và `expectedModCount`.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class VersionedList<E> implements Iterable<E> {
    private Object[] elements = new Object[8];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public E get(int index) {
        checkElementIndex(index);
        return elementAt(index);
    }

    public void add(E value) {
        ensureCapacity(size + 1);
        elements[size++] = value;
        modCount++;
    }

    public E set(int index, E value) {
        checkElementIndex(index);
        E oldValue = elementAt(index);
        elements[index] = value;
        return oldValue;
    }

    public E removeAt(int index) {
        checkElementIndex(index);
        E oldValue = elementAt(index);
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }
        elements[--size] = null;
        modCount++;
        return oldValue;
    }

    public void clear() {
        if (size == 0) {
            return;
        }
        Arrays.fill(elements, 0, size, null);
        size = 0;
        modCount++;
    }

    private void ensureCapacity(int minCapacity) {
        if (minCapacity > elements.length) {
            int newCapacity = Math.max(minCapacity, elements.length * 2);
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException(
                    "index=" + index + ", size=" + size
            );
        }
    }

    @SuppressWarnings("unchecked")
    private E elementAt(int index) {
        return (E) elements[index];
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private int cursor;
            private int lastReturned = -1;
            private int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < size;
            }

            @Override
            public E next() {
                checkForComodification();
                if (cursor >= size) {
                    throw new NoSuchElementException();
                }
                lastReturned = cursor;
                return elementAt(cursor++);
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned < 0) {
                    throw new IllegalStateException();
                }

                VersionedList.this.removeAt(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;
                expectedModCount = modCount;
            }
        };
    }
}
```

### Phân tích các điểm quan trọng

- `add`, `removeAt` và `clear` khi danh sách không rỗng làm thay đổi cấu trúc nên tăng `modCount`.
- `set` chỉ thay giá trị tại vị trí hiện có nên không tăng `modCount` theo hợp đồng của ví dụ.
- `ensureCapacity` có thể thay mảng nền nhưng không thay dãy phần tử logic, vì vậy không tăng `modCount`.
- Mỗi iterator chụp `expectedModCount` riêng khi được tạo. Hai iterator trên cùng danh sách có thể có cùng phiên bản ban đầu nhưng cursor độc lập.
- `hasNext()` và `next()` kiểm tra phiên bản trước khi tiếp tục. Nếu client khác thêm hoặc xóa phần tử, iterator phát hiện phiên bản khác nhau.
- `Iterator.remove()` dùng phương thức xóa của collection, sau đó đồng bộ `expectedModCount` với phiên bản mới. Cursor lùi về vị trí vừa xóa vì phần tử kế tiếp đã dịch sang trái.

Ví dụ là một collection học tập, chưa xử lý giới hạn tối đa của mảng và tràn số nguyên trong phép nhân dung lượng. Nó cũng không đồng bộ hóa các thao tác. Không dùng lớp này cho truy cập đồng thời nếu chưa bổ sung chính sách thread-safety.

## Vì sao iterator được phép tự sửa đổi?

Fail-fast nhằm phát hiện sửa đổi cấu trúc ngoài iterator. Nếu iterator tự xóa phần tử thông qua `remove()`, nó biết chính xác thay đổi nào đã xảy ra và có thể điều chỉnh cursor cùng phiên bản kỳ vọng.

Trình tự khi `Iterator.remove()` được gọi:

1. Kiểm tra `expectedModCount == modCount` để bảo đảm chưa có thay đổi ngoài iterator.
2. Kiểm tra `lastReturned` hợp lệ; nếu chưa có lần `next()` tương ứng hoặc đã xóa rồi, ném `IllegalStateException`.
3. Gọi phương thức xóa của collection tại vị trí `lastReturned`.
4. Điều chỉnh cursor để không bỏ qua phần tử đứng sau phần tử vừa xóa.
5. Đặt lại `lastReturned` để không cho xóa hai lần liên tiếp.
6. Cập nhật `expectedModCount` bằng `modCount` mới.

Ví dụ:

```java
VersionedList<String> values = new VersionedList<>();
values.add("A");
values.add("B");
values.add("C");

Iterator<String> iterator = values.iterator();
while (iterator.hasNext()) {
    if (iterator.next().equals("B")) {
        iterator.remove();
    }
}
```

Kết quả còn `[A, C]`; iterator không bỏ qua `C` và không tự ném `ConcurrentModificationException` vì đã cập nhật phiên bản kỳ vọng sau khi tự xóa.

Nếu collection không hỗ trợ xóa qua iterator, `remove()` phải ném `UnsupportedOperationException`. Không được âm thầm xóa bằng một cách khiến iterator không cập nhật được trạng thái.

## Những thao tác nào cần tăng modCount trong collection phức tạp?

Khi collection có nhiều API, cần tập trung việc tăng bộ đếm ở những điểm thay đổi cấu trúc thực sự.

### Danh sách có thêm, chèn và xóa hàng loạt

Một danh sách có thể có `addAll`, `removeIf`, `retainAll` hoặc `clear`. Cần xác định chính xác khi nào thao tác thực sự làm thay đổi dãy:

- `addAll` với tập đầu vào rỗng không thay đổi cấu trúc, không tăng bộ đếm.
- `removeIf` không tìm thấy phần tử phù hợp không tăng bộ đếm.
- `retainAll` giữ nguyên mọi phần tử thì không tăng bộ đếm.
- `clear` trên danh sách rỗng không tăng bộ đếm.
- Một batch làm thay đổi nhiều phần tử có thể tăng bộ đếm một lần sau khi thay đổi thành công.

Nếu API cập nhật từng phần tử qua các phương thức công khai khác nhau, tránh tăng bộ đếm hai lần cho cùng một thao tác logic chỉ vì phương thức gọi lồng nhau. Có thể dùng phương thức nội bộ không tự tăng bộ đếm, rồi để phương thức công khai quyết định một lần tăng phiên bản.

### Cây tìm kiếm, heap và cấu trúc có liên kết

Với cây tìm kiếm, thêm/xóa nút thay đổi liên kết và có thể làm thay đổi đường đi của iterator. Với heap, thêm/xóa làm thay đổi quan hệ cha-con. Với danh sách liên kết, thêm/xóa nút làm thay đổi chuỗi liên kết. Các thao tác đó đều cần cập nhật phiên bản.

Nếu iterator giữ một ngăn xếp các nút của cây, chỉ thay một giá trị mà không thay khóa hoặc liên kết có thể không cần tăng bộ đếm. Nhưng nếu khóa quyết định vị trí trong cây thay đổi, collection cần tái cấu trúc và tăng phiên bản.

Không nên dùng một định nghĩa structural modification chung cho mọi kiểu dữ liệu. Hãy xác định những giả định cụ thể mà iterator sử dụng, rồi tăng phiên bản khi một thao tác làm mất hiệu lực các giả định đó.

## Giới hạn của fail-fast: best-effort, không phải thread-safety

Một hiểu nhầm phổ biến là `modCount` bảo đảm phát hiện mọi sửa đổi từ luồng khác. Điều đó không đúng.

Trong một collection không đồng bộ hóa, `modCount` thường là trường `int` bình thường. Nếu nhiều luồng đọc và ghi mà không có quan hệ happens-before, chương trình có data race. Luồng đang duyệt có thể không quan sát được thay đổi đúng thời điểm; kiểm tra phiên bản cũng không khóa cấu trúc trong khi `next()` đọc dữ liệu.

Tài liệu Java mô tả fail-fast là best-effort. Không được viết logic nghiệp vụ dựa trên việc `ConcurrentModificationException` chắc chắn xuất hiện. Ngoại lệ này giúp phát hiện lỗi lập trình sớm trong các tình huống thông thường, không thay thế:

- `synchronized` hoặc `Lock` để bảo vệ vùng dữ liệu dùng chung.
- Collection đồng thời như `ConcurrentHashMap` hoặc `CopyOnWriteArrayList` khi semantics của chúng phù hợp.
- Snapshot hoặc bản sao khi cần duyệt một trạng thái ổn định.
- Thiết kế bất biến để tránh chia sẻ dữ liệu có thể thay đổi.

### Không đồng bộ chỉ bằng cách đổi modCount thành volatile

Khai báo `volatile int modCount` có thể cải thiện khả năng nhìn thấy giá trị phiên bản, nhưng không làm cho chuỗi cập nhật `elements`, `size` và `modCount` trở thành một thao tác nguyên tử. Một luồng vẫn có thể đọc mảng trong khi luồng khác đang dịch phần tử. `volatile` không thay thế khóa hoặc một thuật toán đồng thời đầy đủ.

Nếu collection cần an toàn luồng, hãy thiết kế cơ chế đồng bộ cho toàn bộ invariant của collection. Bộ đếm phiên bản chỉ là một phần của thiết kế fail-fast, không phải giải pháp đồng thời độc lập.

## Những lỗi thiết kế modCount thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tăng `modCount` trong mọi setter | Iterator bị vô hiệu hóa dù cấu trúc không đổi. | Chỉ tăng khi thay đổi làm mất hiệu lực giả định duyệt. |
| Quên tăng khi xóa/chèn | Iterator có thể tiếp tục với cursor sai. | Tập trung đường sửa đổi cấu trúc và cập nhật bộ đếm tại đó. |
| Tăng khi thao tác no-op | Iterator bị fail-fast không cần thiết. | Chỉ tăng nếu collection thực sự thay đổi. |
| Iterator không lưu `expectedModCount` | Không thể so sánh phiên bản lúc tạo với hiện tại. | Chụp giá trị khi tạo iterator. |
| Chỉ kiểm tra một lần lúc tạo | Thay đổi sau đó không được phát hiện. | Kiểm tra trước các bước duyệt hoặc sửa đổi theo hợp đồng. |
| Iterator tự xóa nhưng không cập nhật expected version | Lần duyệt tiếp theo tự phát hiện chính thay đổi của nó và ném ngoại lệ. | Cập nhật `expectedModCount` sau thao tác xóa hợp lệ. |
| Không điều chỉnh cursor sau xóa | Có thể bỏ qua phần tử tiếp theo hoặc lặp phần tử. | Tính lại cursor theo cách các phần tử dịch chuyển. |
| Dùng `modCount` như khóa luồng | Vẫn có data race và trạng thái collection không nhất quán. | Dùng đồng bộ hóa hoặc collection đồng thời phù hợp. |
| Dựa vào ngoại lệ để bảo đảm nghiệp vụ | Hành vi phụ thuộc best-effort và timing. | Dùng hợp đồng đồng bộ hoặc snapshot có bảo đảm rõ ràng. |

## Kiểm thử modCount và fail-fast

Kiểm thử cần xác nhận cả trường hợp iterator bị vô hiệu hóa lẫn trường hợp iterator tự thay đổi collection hợp lệ.

| Trường hợp | Kết quả mong đợi trong `VersionedList` |
|---|---|
| Tạo iterator rồi thêm phần tử bên ngoài | `hasNext()` hoặc `next()` phát hiện thay đổi và ném `ConcurrentModificationException`. |
| Tạo iterator rồi xóa phần tử bên ngoài | Iterator cũ bị fail-fast. |
| Tạo iterator rồi gọi `set` | Iterator vẫn hợp lệ vì `set` không tăng `modCount`. |
| Tạo iterator rồi gọi `ensureCapacity` | Iterator vẫn hợp lệ vì chỉ đổi mảng nền. |
| Xóa phần tử bằng `iterator.remove()` | Iterator cập nhật expected version và tiếp tục đúng. |
| Gọi `remove()` trước `next()` | Ném `IllegalStateException`. |
| Gọi `remove()` hai lần liên tiếp | Lần thứ hai ném `IllegalStateException`. |
| `clear()` trên danh sách không rỗng | Iterator cũ bị fail-fast. |
| `clear()` trên danh sách rỗng | Không đổi phiên bản. |
| Hai iterator được tạo độc lập | Cursor riêng; sửa đổi cấu trúc qua iterator thứ nhất làm iterator thứ hai phát hiện phiên bản khác. |
| `next()` sau khi hết | Ném `NoSuchElementException` nếu không có sửa đổi cấu trúc trước đó. |

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class VersionedListTest {
    @Test
    void externalAddInvalidatesIterator() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        Iterator<String> iterator = values.iterator();

        values.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void setDoesNotInvalidateIterator() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");
        Iterator<String> iterator = values.iterator();

        values.set(1, "B2");

        assertEquals("A", iterator.next());
        assertEquals("B2", iterator.next());
    }

    @Test
    void iteratorRemoveUpdatesExpectedModCount() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        values.add("B");
        values.add("C");
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals("C", iterator.next());
        assertEquals(2, values.size());
    }

    @Test
    void removeCannotBeCalledTwiceWithoutNext() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        Iterator<String> iterator = values.iterator();

        iterator.next();
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void emptyClearDoesNotInvalidateIterator() {
        VersionedList<String> values = new VersionedList<>();
        Iterator<String> iterator = values.iterator();

        values.clear();

        assertEquals(false, iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void nonEmptyClearInvalidatesIterator() {
        VersionedList<String> values = new VersionedList<>();
        values.add("A");
        Iterator<String> iterator = values.iterator();

        values.clear();

        assertThrows(ConcurrentModificationException.class, iterator::hasNext);
    }
}
```

Các kiểm thử trên xác nhận hợp đồng của lớp minh họa trong một luồng. Không dùng một bài kiểm thử đa luồng yêu cầu `ConcurrentModificationException` phải luôn xảy ra; đó không phải bảo đảm của fail-fast. Nếu cần xác minh an toàn luồng, hãy kiểm thử cơ chế đồng bộ hoặc collection đồng thời riêng biệt.

## Checklist thiết kế trước khi công bố custom collection

Trước khi công bố một collection có iterator fail-fast, hãy trả lời:

1. Những thao tác nào làm thay đổi cấu trúc mà iterator phụ thuộc?
2. Thay đổi giá trị tại chỗ có được xem là structural hay không?
3. Thao tác no-op có giữ nguyên `modCount` không?
4. Mọi đường thêm/xóa/bulk update có cập nhật bộ đếm nhất quán không?
5. Iterator chụp `expectedModCount` lúc nào và kiểm tra ở những thao tác nào?
6. Iterator tự sửa đổi collection cập nhật lại expected version và cursor ra sao?
7. Hợp đồng có nói rõ fail-fast là best-effort và collection có thread-safe hay không?
8. Các trường hợp rỗng, phần tử cuối, xóa liên tiếp và nhiều iterator có được kiểm thử không?

## Kết luận

`modCount` là phiên bản thay đổi cấu trúc của collection. Collection tăng bộ đếm khi thao tác làm thay đổi dãy phần tử hoặc cấu trúc mà iterator dựa vào; iterator chụp `expectedModCount` khi được tạo và kiểm tra trước khi tiếp tục. Thay đổi qua chính iterator có thể được chấp nhận bằng cách điều chỉnh cursor và cập nhật expected version. Cần phân biệt rõ thay đổi cấu trúc với thay đổi giá trị, tránh tăng bộ đếm cho thao tác no-op và không xem fail-fast là cơ chế đồng bộ. `ConcurrentModificationException` giúp phát hiện lỗi lập trình theo best-effort; thread-safety phải được giải quyết bằng thiết kế đồng bộ hoặc collection phù hợp.
