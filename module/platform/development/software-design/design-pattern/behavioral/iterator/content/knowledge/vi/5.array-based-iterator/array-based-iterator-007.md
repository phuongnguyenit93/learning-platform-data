# Xử lý mảng tăng dung lượng theo chính sách thay đổi đã chọn

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt kích thước logic (`size`) và dung lượng cấp phát (`capacity`) của một mảng động.
- Chọn chính sách tăng dung lượng phù hợp với tần suất thêm phần tử và yêu cầu bộ nhớ.
- Cài đặt việc cấp phát lại mảng mà vẫn giữ nguyên thứ tự phần tử.
- Thiết kế chính sách thu nhỏ để tránh sao chép liên tục khi kích thước dao động.
- Xác định thao tác nào làm thay đổi cấu trúc và ảnh hưởng đến iterator.
- Kiểm thử ranh giới dung lượng, việc cấp phát lại và hành vi iterator khi collection thay đổi.

## Bài toán của một collection dùng mảng

Mảng Java có độ dài cố định sau khi được tạo. Nếu một collection tự quản lý dữ liệu trong mảng, nó cần theo dõi hai đại lượng khác nhau:

- **Kích thước logic (`size`)**: số phần tử thực sự đang có trong collection.
- **Dung lượng (`capacity`)**: số ô mà mảng nền đã cấp phát và có thể chứa mà chưa cần tạo mảng mới.

Ví dụ, một `DynamicArray<String>` có thể có `size = 3` và `capacity = 8`. Ba ô đầu chứa phần tử; năm ô còn lại chưa được sử dụng. Khi thêm phần tử thứ tư, collection có thể dùng ngay ô trống tiếp theo. Khi thêm phần tử thứ chín, collection phải cấp phát mảng lớn hơn và chuyển dữ liệu sang mảng mới.

Nếu luôn tạo mảng có độ dài đúng bằng `size`, mỗi lần thêm phần tử đều có thể phải cấp phát và sao chép toàn bộ dữ liệu. Thêm lần lượt n phần tử khi đó có tổng chi phí sao chép xấp xỉ:

\[
1 + 2 + \cdots + (n-1) = \frac{n(n-1)}{2} = O(n^2)
\]

Mảng động giải quyết vấn đề bằng cách dành trước một phần dung lượng. Khi đầy, nó tăng dung lượng theo một chính sách đã chọn. Chính sách này ảnh hưởng đến số lần sao chép, lượng bộ nhớ dư và độ trễ của từng thao tác thêm.

## Bất biến cần giữ khi thay đổi dung lượng

Trước khi chọn thuật toán tăng dung lượng, hãy xác định các bất biến của collection:

1. `0 <= size <= elements.length` luôn đúng.
2. Các phần tử hợp lệ nằm liên tục trong đoạn chỉ số từ `0` đến `size - 1`.
3. Thứ tự logic của các phần tử không đổi khi chỉ tăng hoặc giảm dung lượng.
4. Các ô từ `size` đến `capacity - 1` không được xem là phần tử; nên xóa tham chiếu ở ô không còn dùng để tránh giữ đối tượng không cần thiết.
5. Mọi thao tác truy cập phải kiểm tra chỉ số theo `size`, không theo `capacity`.

`capacity` là chi tiết quản lý bộ nhớ. Client chỉ nên quan sát `size` và các thao tác collection công bố. Không được để phần tử mặc định của mảng như `null` hoặc `0` bị hiểu nhầm là một phần tử logic.

```mermaid
flowchart TD
    A[Thêm phần tử] --> B{size < capacity?}
    B -->|Có| C[Ghi vào elements[size]]
    B -->|Không| D[Chọn dung lượng mới]
    D --> E[Cấp phát mảng mới]
    E --> F[Sao chép size phần tử]
    F --> G[Thay tham chiếu mảng nền]
    G --> C
    C --> H[Tăng size và cập nhật trạng thái cấu trúc]
```

## Chọn chính sách tăng dung lượng

Không có một hệ số tăng phù hợp cho mọi ứng dụng. Những lựa chọn thường gặp gồm:

| Chính sách | Cách tính dung lượng mới | Ưu điểm | Hạn chế |
|---|---|---|---|
| Tăng đúng nhu cầu | `newCapacity = requiredCapacity` | Ít bộ nhớ dư sau mỗi lần cấp phát. | Nếu thêm từng phần tử, thường xuyên phải sao chép; tổng chi phí có thể thành O(n²). |
| Tăng theo lượng cố định | `newCapacity = oldCapacity + k` | Dễ dự đoán lượng bộ nhớ tăng mỗi lần. | Số lần sao chép tăng tuyến tính theo n; tổng chi phí sao chép có thể là O(n²). |
| Tăng theo cấp số nhân | `newCapacity = oldCapacity * factor`, với factor lớn hơn 1 | Số lần cấp phát lại giảm; thêm cuối có chi phí khấu hao O(1). | Có thể giữ lại nhiều dung lượng chưa dùng sau một đợt tăng lớn. |

Hai hệ số phổ biến là 2 và 1,5:

- **Gấp đôi (2x):** giảm số lần sao chép, thường có nhiều bộ nhớ dư hơn ngay sau khi tăng.
- **Tăng 1,5 lần:** giảm phần bộ nhớ dư, đổi lại có thể cần cấp phát lại thường xuyên hơn so với gấp đôi.

Với tăng theo hệ số cố định lớn hơn 1, tổng số phần tử được sao chép qua nhiều lần tăng là một cấp số nhân bị chặn bởi một hằng số nhân với n. Vì vậy, dù một lần thêm có thể tốn O(n) khi phải cấp phát lại, chi phí trung bình khấu hao của thao tác thêm cuối vẫn là O(1). Đây là bảo đảm khấu hao cho một chuỗi thao tác, không có nghĩa mọi lần `add` đều chạy trong thời gian hằng số.

### Ví dụ so sánh số lần cấp phát

Giả sử bắt đầu với dung lượng 4 và thêm 20 phần tử:

| Chính sách | Dãy dung lượng minh họa | Số lần tăng sau dung lượng ban đầu |
|---|---|---:|
| Tăng đúng nhu cầu | 4, 5, 6, 7, ..., 20 | 16 |
| Tăng cố định 4 | 4, 8, 12, 16, 20 | 4 |
| Gấp đôi | 4, 8, 16, 32 | 3 |

Ví dụ chỉ so sánh số lần cấp phát, không tính chi phí khởi tạo, bộ nhớ tạm thời trong lúc sao chép hoặc đặc tính của bộ cấp phát. Khi tăng dung lượng, trong một khoảng thời gian ngắn cả mảng cũ và mảng mới có thể cùng tồn tại, nên đỉnh bộ nhớ thực tế lớn hơn dung lượng cuối.

## Cấp phát lại mà không làm đổi thứ tự phần tử

Khi mảng đầy, collection cần:

1. Tính dung lượng mới đủ chứa phần tử sắp thêm.
2. Tạo mảng mới.
3. Sao chép đúng `size` phần tử logic từ mảng cũ sang mảng mới.
4. Thay tham chiếu mảng nền bằng mảng mới.
5. Ghi phần tử mới vào vị trí `size` rồi tăng `size`.

Không sao chép toàn bộ `capacity` một cách máy móc nếu những ô sau `size` không chứa dữ liệu logic. Chỉ sao chép `size` phần tử giúp thể hiện rõ ranh giới giữa dữ liệu và vùng dự trữ.

Ví dụ cốt lõi:

```java
private void grow(int minCapacity) {
    int oldCapacity = elements.length;
    int newCapacity = Math.max(minCapacity, oldCapacity * 2);
    elements = Arrays.copyOf(elements, newCapacity);
}
```

Đoạn mã trên minh họa ý tưởng nhưng chưa xử lý tràn số nguyên, mảng rỗng hoặc giới hạn kích thước mảng của JVM. Một triển khai thực tế cần kiểm tra các ranh giới đó. Cũng cần tránh gọi `grow` khi `minCapacity` vẫn nằm trong dung lượng hiện tại.

### Xử lý mảng ban đầu rỗng và giới hạn số nguyên

Nếu mảng ban đầu có dung lượng 0, công thức `oldCapacity * 2` vẫn cho 0 và không giải quyết được yêu cầu thêm phần tử. Có thể dùng dung lượng tối thiểu khi tăng từ mảng rỗng. Đồng thời, phép nhân dung lượng có thể tràn số nguyên có dấu; hãy tính toán trung gian bằng `long` và kiểm tra giới hạn trước khi ép về `int`.

Một chiến lược tổng quát:

```java
private static final int MAX_ARRAY_SIZE = Integer.MAX_VALUE - 8;
private static final int MIN_GROWTH_CAPACITY = 8;

private void ensureCapacityInternal(int minCapacity) {
    if (minCapacity < 0 || minCapacity > MAX_ARRAY_SIZE) {
        throw new OutOfMemoryError("Required array size is too large");
    }
    if (minCapacity <= elements.length) {
        return;
    }

    long oldCapacity = elements.length;
    long geometricCapacity = oldCapacity == 0
            ? MIN_GROWTH_CAPACITY
            : oldCapacity + Math.max(1L, oldCapacity / 2L);
    long candidate = Math.max((long) minCapacity, geometricCapacity);
    int newCapacity = (int) Math.min(candidate, MAX_ARRAY_SIZE);

    if (newCapacity < minCapacity) {
        throw new OutOfMemoryError("Required array size is too large");
    }

    elements = Arrays.copyOf(elements, newCapacity);
}
```

Ví dụ dùng hệ số 1,5. `MAX_ARRAY_SIZE` là giới hạn thực dụng trong ví dụ, không phải cam kết rằng mọi JVM đều có cùng giới hạn mảng tối đa; việc cấp phát vẫn có thể thất bại do thiếu bộ nhớ. `OutOfMemoryError` không nên bị bắt rồi tiếp tục như thể thao tác thêm đã thành công.

## Khi nào nên tăng dung lượng trước?

Nếu client biết trước số phần tử dự kiến, API có thể cung cấp `ensureCapacity(minCapacity)`. Nó giúp tránh nhiều lần cấp phát lại trong một đợt thêm dữ liệu lớn.

```java
DynamicArray<String> names = new DynamicArray<>();
names.ensureCapacity(500);

for (String name : importedNames) {
    names.add(name);
}
```

`ensureCapacity` chỉ thay đổi dung lượng, không thêm phần tử và không thay đổi thứ tự logic. Hợp đồng có thể cho phép iterator đang tồn tại tiếp tục hoạt động nếu iterator luôn truy cập mảng hiện tại qua collection và việc đổi mảng nền không thay đổi dãy phần tử. Nếu iterator giữ trực tiếp tham chiếu đến mảng cũ, chính sách này sẽ khác và cần được thiết kế rõ.

Một lựa chọn khác là constructor nhận dung lượng ban đầu. Hãy dùng nó khi kích thước dự kiến được biết ngay lúc tạo collection. Tránh đặt dung lượng ban đầu quá lớn một cách tùy tiện vì bộ nhớ được cấp phát ngay cả khi collection chỉ chứa ít phần tử.

## Chính sách thu nhỏ sau khi xóa

Tăng dung lượng không phải vấn đề duy nhất. Nếu collection chỉ tăng mà không bao giờ giảm dung lượng, một đợt nhập dữ liệu lớn rồi xóa phần lớn phần tử có thể để lại nhiều bộ nhớ dư.

Có ba lựa chọn phổ biến:

- **Không tự thu nhỏ:** đơn giản và tránh sao chép khi kích thước dao động; có thể giữ dung lượng dư lâu dài.
- **Thu nhỏ ngay theo kích thước:** giải phóng phần lớn bộ nhớ dư nhưng dễ tạo ra nhiều lần sao chép khi thêm/xóa liên tiếp quanh một ranh giới.
- **Thu nhỏ theo ngưỡng:** chỉ giảm khi `size` thấp hơn một phần của `capacity`, chẳng hạn một phần tư; thường giảm dung lượng còn một nửa và giữ một mức tối thiểu.

Ngưỡng khác nhau giữa tăng và giảm tạo ra khoảng đệm (hysteresis). Ví dụ, tăng khi mảng đầy nhưng chỉ giảm khi số phần tử còn không quá một phần tư dung lượng. Sau khi giảm còn một nửa, collection không lập tức tăng lại ở lần thêm tiếp theo. Điều này tránh hiện tượng “thrashing” — liên tục cấp phát và sao chép khi kích thước dao động quanh một ngưỡng.

`trimToSize()` có thể được cung cấp như một thao tác tường minh để client yêu cầu giảm dung lượng gần với `size`. Đây là thao tác tối ưu bộ nhớ có thể tốn O(n); không nên tự gọi sau mỗi lần xóa.

## Tích hợp chính sách dung lượng với iterator

Mảng nền có thể thay đổi tham chiếu khi tăng hoặc giảm dung lượng. Iterator cần được thiết kế theo chính sách thay đổi đã công bố. Có hai câu hỏi khác nhau:

1. **Dãy phần tử logic có thay đổi không?** Thêm hoặc xóa phần tử làm thay đổi dãy; chỉ sao chép mảng để đổi capacity thì không.
2. **Iterator lấy dữ liệu từ đâu?** Iterator đọc qua collection ở mỗi bước có thể dùng mảng nền mới; iterator giữ mảng cũ sẽ tiếp tục đọc bản cũ.

Một thiết kế thường dùng là iterator giữ chỉ số `cursor` và tham chiếu đến collection bên ngoài. Khi `next()` được gọi, nó đọc `elements[cursor]` từ mảng hiện tại của collection. Nếu `add` hoặc `remove` thay đổi dãy logic, `modCount` tăng và iterator fail-fast. Nếu chỉ `ensureCapacity` hoặc `trimToSize` đổi mảng nền mà không đổi dãy logic, `modCount` không tăng và iterator vẫn có thể tiếp tục vì nó đọc qua tham chiếu collection.

Đây là một chính sách thiết kế cụ thể. Một collection khác có thể chọn snapshot iterator, hoặc xem mọi lần thay mảng nền là lý do vô hiệu hóa iterator. Điều cần thiết là hành vi phải nhất quán và được công bố.

### Phân loại thao tác

| Thao tác | Thay đổi dãy phần tử? | Tác động iterator trong ví dụ bên dưới |
|---|---|---|
| `add(value)` | Có, tăng `size`. | Tăng `modCount`; iterator đang hoạt động phát hiện thay đổi. |
| `removeAt(index)` | Có, giảm `size` và dịch phần tử. | Tăng `modCount`; iterator đang hoạt động phát hiện thay đổi. |
| `set(index, value)` | Không đổi số lượng hoặc vị trí. | Không tăng `modCount`; iterator có thể quan sát giá trị mới nếu chưa đọc vị trí đó. |
| `ensureCapacity(n)` | Không. | Không tăng `modCount`; iterator đọc qua collection nên tiếp tục trên mảng mới. |
| `trimToSize()` | Không. | Không tăng `modCount`; iterator đọc qua collection nên tiếp tục trên mảng mới. |

Không được suy rộng bảng này cho mọi collection Java. Đây là hợp đồng của lớp minh họa; một API khác có thể định nghĩa `set` hoặc thao tác đổi capacity theo cách khác.

## Ví dụ hoàn chỉnh: DynamicArray có iterator fail-fast

Ví dụ sau dùng tăng dung lượng theo hệ số 1,5, tự thu nhỏ khi số phần tử không vượt quá một phần tư dung lượng, đồng thời cung cấp `ensureCapacity` và `trimToSize`. Iterator giữ cursor và `expectedModCount`; nó truy cập mảng hiện tại thông qua đối tượng `DynamicArray`.

```java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class DynamicArray<E> implements Iterable<E> {
    private static final int MIN_CAPACITY = 8;
    private static final int MAX_ARRAY_SIZE = Integer.MAX_VALUE - 8;

    private Object[] elements;
    private int size;
    private int modCount;

    public DynamicArray() {
        this.elements = new Object[MIN_CAPACITY];
    }

    public int size() {
        return size;
    }

    public int capacity() {
        return elements.length;
    }

    public E get(int index) {
        checkElementIndex(index);
        return elementAt(index);
    }

    public E set(int index, E value) {
        checkElementIndex(index);
        E previous = elementAt(index);
        elements[index] = value;
        return previous;
    }

    public void add(E value) {
        if (size == MAX_ARRAY_SIZE) {
            throw new OutOfMemoryError("Required array size is too large");
        }
        ensureCapacityInternal(size + 1);
        elements[size++] = value;
        modCount++;
    }

    public E removeAt(int index) {
        checkElementIndex(index);
        E removed = elementAt(index);
        int moved = size - index - 1;
        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }
        elements[--size] = null;
        modCount++;
        shrinkIfSparse();
        return removed;
    }

    public void ensureCapacity(int minCapacity) {
        if (minCapacity < 0) {
            throw new IllegalArgumentException("minCapacity must be non-negative");
        }
        ensureCapacityInternal(minCapacity);
    }

    public void trimToSize() {
        if (elements.length != size) {
            elements = Arrays.copyOf(elements, size);
        }
    }

    private void ensureCapacityInternal(int minCapacity) {
        if (minCapacity < 0 || minCapacity > MAX_ARRAY_SIZE) {
            throw new OutOfMemoryError("Required array size is too large");
        }
        if (minCapacity <= elements.length) {
            return;
        }

        long oldCapacity = elements.length;
        long grown = oldCapacity == 0
                ? MIN_CAPACITY
                : oldCapacity + Math.max(1L, oldCapacity / 2L);
        long candidate = Math.max((long) minCapacity, grown);
        int newCapacity = (int) Math.min(candidate, MAX_ARRAY_SIZE);
        if (newCapacity < minCapacity) {
            throw new OutOfMemoryError("Required array size is too large");
        }

        elements = Arrays.copyOf(elements, newCapacity);
    }

    private void shrinkIfSparse() {
        int oldCapacity = elements.length;
        if (oldCapacity <= MIN_CAPACITY || size > oldCapacity / 4) {
            return;
        }

        int newCapacity = Math.max(MIN_CAPACITY, oldCapacity / 2);
        if (newCapacity < size) {
            newCapacity = size;
        }
        elements = Arrays.copyOf(elements, newCapacity);
    }

    private void checkElementIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index + ", size: " + size);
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
                DynamicArray.this.removeAt(lastReturned);
                cursor = lastReturned;
                lastReturned = -1;
                expectedModCount = modCount;
            }
        };
    }
}
```

Trong lớp trên, `ensureCapacityInternal` thay mảng nền nhưng không tăng `modCount`, vì dãy phần tử logic không đổi. `add` và `removeAt` tăng `modCount` vì chúng thay đổi dãy. `set` không tăng `modCount` theo hợp đồng đã chọn. Iterator đọc bằng `elementAt` trên đối tượng ngoài nên sau khi `trimToSize()` hoặc `ensureCapacity()` nó vẫn truy cập mảng mới.

`remove()` của iterator gọi `removeAt` để dùng chung logic dịch phần tử và thu nhỏ. Sau đó iterator đặt `cursor` về vị trí vừa xóa vì phần tử đứng sau đã dịch sang trái; cập nhật `expectedModCount` để tiếp tục hợp lệ. Nếu client gọi `remove()` trước `next()` hoặc gọi hai lần liên tiếp, iterator ném `IllegalStateException`.

`modCount` chỉ là cơ chế fail-fast best-effort. Nó không làm lớp này an toàn luồng, không thay thế khóa và không bảo đảm phát hiện mọi sửa đổi trong một chương trình đa luồng. Ví dụ cũng không cung cấp thao tác chèn vào giữa; nếu bổ sung, cần dịch phần tử, cập nhật `size` và `modCount`, đồng thời xác định rõ tác động đến iterator.

## Theo dõi trạng thái qua một chuỗi thao tác

Giả sử mảng có dung lượng 4 và chứa `[A, B, C, D]`:

| Thao tác | `size` | `capacity` | Nội dung logic |
|---|---:|---:|---|
| Trạng thái ban đầu | 4 | 4 | A, B, C, D |
| `add(E)` | 5 | 6 theo hệ số 1,5 | A, B, C, D, E |
| `removeAt(1)` | 4 | 6 | A, C, D, E |
| `trimToSize()` | 4 | 4 | A, C, D, E |
| `ensureCapacity(12)` | 4 | ít nhất 12 | A, C, D, E |

Việc tăng hoặc giảm `capacity` không đổi thứ tự logic. Xóa phần tử ở giữa thì có: các phần tử phía sau dịch sang trái một vị trí. Vì thế, iterator cần phản ánh đúng sự khác biệt giữa thay đổi cấu trúc và thay đổi riêng dung lượng.

## Kiểm thử các ranh giới dung lượng và iterator

Nên kiểm tra cả kết quả logic lẫn chính sách cấp phát:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Mảng ban đầu rỗng | Thêm phần tử đầu tiên tạo được dung lượng dương. |
| Thêm đúng đến capacity | Không cần cấp phát lại trước khi thêm phần tử vượt capacity. |
| Thêm vượt capacity một phần tử | Dung lượng mới đủ chứa; tất cả phần tử cũ giữ nguyên thứ tự. |
| `ensureCapacity` lớn hơn capacity | Dung lượng tăng ít nhất đến mức yêu cầu; `size` và nội dung không đổi. |
| `ensureCapacity` nhỏ hơn hoặc bằng capacity | Không làm giảm dung lượng. |
| Xóa phần tử cuối | Ô vừa bỏ trống được đặt về `null`; `size` giảm một. |
| Xóa làm size xuống dưới ngưỡng | Dung lượng giảm theo chính sách, không xuống dưới mức tối thiểu tự động. |
| `trimToSize` | Dung lượng bằng size; nội dung và thứ tự không đổi. |
| Chỉ đổi capacity khi iterator tồn tại | Iterator tiếp tục theo hợp đồng đã chọn. |
| Thêm/xóa ngoài iterator khi iterator tồn tại | Iterator fail-fast best-effort theo `modCount`. |
| Xóa qua `Iterator.remove()` | Không bỏ sót phần tử kế tiếp và không báo sai concurrent modification. |
| `set` khi iterator tồn tại | Hành vi theo hợp đồng: trong ví dụ, iterator có thể đọc giá trị mới nếu chưa đi qua vị trí đó. |
| Chỉ số âm hoặc bằng size | `get`, `set`, `removeAt` ném `IndexOutOfBoundsException`. |

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class DynamicArrayTest {
    @Test
    void growsAndPreservesInsertionOrder() {
        DynamicArray<String> values = new DynamicArray<>();
        for (int i = 0; i < 20; i++) {
            values.add("v" + i);
        }

        assertEquals(20, values.size());
        for (int i = 0; i < 20; i++) {
            assertEquals("v" + i, values.get(i));
        }
    }

    @Test
    void capacityOnlyChangesDoNotInvalidateIterator() {
        DynamicArray<String> values = new DynamicArray<>();
        values.add("A");
        values.add("B");
        Iterator<String> iterator = values.iterator();

        values.ensureCapacity(40);
        assertEquals("A", iterator.next());
        values.trimToSize();
        assertEquals("B", iterator.next());
        assertEquals(false, iterator.hasNext());
    }

    @Test
    void structuralChangeOutsideIteratorIsDetected() {
        DynamicArray<String> values = new DynamicArray<>();
        values.add("A");
        Iterator<String> iterator = values.iterator();
        values.add("B");

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }

    @Test
    void iteratorRemoveKeepsTheNextElement() {
        DynamicArray<String> values = new DynamicArray<>();
        values.add("A");
        values.add("B");
        values.add("C");
        Iterator<String> iterator = values.iterator();

        assertEquals("A", iterator.next());
        iterator.remove();
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertEquals(false, iterator.hasNext());
    }

    @Test
    void nextAfterEndThrows() {
        DynamicArray<String> values = new DynamicArray<>();
        Iterator<String> iterator = values.iterator();

        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void invalidIndexIsRejected() {
        DynamicArray<String> values = new DynamicArray<>();
        values.add("A");

        assertThrows(IndexOutOfBoundsException.class, () -> values.get(-1));
        assertThrows(IndexOutOfBoundsException.class, () -> values.get(1));
        assertThrows(IndexOutOfBoundsException.class, () -> values.removeAt(1));
    }
}
```

Kiểm thử `ConcurrentModificationException` ở đây là kiểm thử hành vi của lớp trong một luồng. Không dùng nó làm bằng chứng rằng lớp có thể được truy cập đồng thời an toàn. Cũng không nên kiểm thử số lần cấp phát bằng cách phụ thuộc vào chi tiết triển khai không công bố; nếu hiệu năng cấp phát là yêu cầu, hãy đo bằng benchmark phù hợp và xác định rõ chính sách dung lượng.

## Lựa chọn chính sách trong ứng dụng thực tế

Hãy cân nhắc các câu hỏi sau trước khi chốt thiết kế:

- Kích thước dữ liệu thường nhỏ và ổn định, hay tăng dần trong thời gian dài?
- Ứng dụng ưu tiên tiết kiệm bộ nhớ hay giảm số lần sao chép?
- Có thường xuyên thêm hàng loạt phần tử với kích thước đã biết không?
- Dữ liệu có thường giảm mạnh sau khi xóa không, hay collection được tái sử dụng với dung lượng cao?
- Iterator cần tiếp tục sau thay đổi capacity-only hay mọi lần cấp phát lại phải vô hiệu hóa iterator?
- Có nhiều luồng cùng đọc/ghi không? Nếu có, cơ chế đồng bộ nằm ở đâu?

Với workload thêm cuối và duyệt thường xuyên, tăng theo hệ số nhân là lựa chọn phổ biến. Nếu thường thêm theo lô, `ensureCapacity` giúp giảm số lần cấp phát. Nếu bộ nhớ dư cần được giải phóng có chủ đích, cung cấp `trimToSize` thay vì thu nhỏ sau mỗi lần xóa. Nếu kích thước lên xuống liên tục, dùng ngưỡng thu nhỏ có khoảng đệm để tránh sao chép lặp lại.

## Kết luận

Một mảng động cần tách `size` khỏi `capacity` và công bố chính sách tăng/giảm dung lượng. Tăng theo hệ số nhân giúp thao tác thêm cuối đạt chi phí O(1) khấu hao; thu nhỏ theo ngưỡng tránh cấp phát lại liên tục khi kích thước dao động. Khi tích hợp Iterator, hãy xác định thao tác nào thay đổi dãy phần tử và thao tác nào chỉ đổi vùng nhớ. Iterator cần đọc từ đúng mảng nền theo hợp đồng, theo dõi sửa đổi cấu trúc và được kiểm thử ở cả ranh giới dung lượng lẫn ranh giới trạng thái duyệt.
