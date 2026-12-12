# Khởi tạo cursor và giới hạn phần tử có thể duyệt

Khi tự cài đặt Iterator cho một tập hợp lưu bằng mảng, hai giá trị quyết định lượt duyệt là **cursor** và **giới hạn phần tử được phép duyệt**. Cursor cho biết vị trí của phần tử tiếp theo cần trả về. Giới hạn cho biết điểm kết thúc của lượt duyệt. Nếu khởi tạo cursor sai hoặc dùng sức chứa của mảng làm giới hạn, Iterator có thể bỏ qua phần tử đầu, đọc vùng chưa sử dụng hoặc truy cập vượt phạm vi.

Với một mảng lưu collection, cần phân biệt:

- **Capacity** (**elements.length**): số ô mà mảng có thể chứa.
- **Size** (**size**): số phần tử hợp lệ hiện đang có trong collection.
- **Cursor** (**cursor**): chỉ số của phần tử tiếp theo Iterator sẽ trả về.
- **Fence** (**fence**): giới hạn trên loại trừ của một lượt duyệt. Các chỉ số được duyệt nằm trong khoảng từ 0 đến **fence - 1**.

Một Iterator duyệt toàn bộ collection thường bắt đầu với **cursor = 0** và **fence = size**. Điều kiện còn phần tử là **cursor < fence**. Khi cursor bằng fence, lượt duyệt đã kết thúc.

## Vì sao cần hai giá trị cursor và fence?

Giả sử collection có mảng nội bộ với sức chứa 6 ô nhưng mới thêm 3 phần tử:

~~~text
Chỉ số:       0       1       2       3       4       5
Mảng:       [ "A" ] [ "B" ] [ "C" ] [ trống ] [ trống ] [ trống ]
              ^                       vùng chưa sử dụng
size = 3
capacity = 6
~~~

Iterator chỉ được trả về "A", "B" và "C". Các ô còn lại chỉ là bộ nhớ dự phòng để collection có thể thêm phần tử mà chưa cần cấp phát lại mảng. Nếu dùng **elements.length** làm giới hạn, Iterator sẽ đi qua cả vùng chưa sử dụng. Với mảng tham chiếu, những ô đó thường chứa **null**; với một cấu trúc khác, chúng có thể chứa giá trị cũ hoặc dữ liệu không thuộc collection.

Do đó, **giới hạn duyệt phải phản ánh số phần tử hợp lệ, không phải số ô đã cấp phát**. Trong một lượt duyệt toàn bộ collection, giới hạn đó thường là **size** tại thời điểm Iterator được tạo.

## Xác định invariant của lượt duyệt

Một invariant đơn giản giúp kiểm tra thiết kế:

~~~text
0 <= cursor <= fence <= size <= elements.length
~~~

Ở đây, **fence** được chụp từ **size** khi tạo Iterator. Khi collection không bị thay đổi cấu trúc trong lượt duyệt, các giá trị này giữ quan hệ trên:

- Lúc bắt đầu, **cursor = 0**.
- Mỗi lần **next()** thành công, Iterator đọc phần tử tại cursor rồi tăng cursor lên 1.
- Cursor không bao giờ vượt fence trong một lần **next()** hợp lệ.
- Khi **cursor == fence**, không còn phần tử nào trong phạm vi của lượt duyệt.

Điều kiện kết thúc sử dụng phép so sánh **nhỏ hơn** (**<**), vì fence là giới hạn loại trừ. Nếu dùng **cursor <= fence**, tại thời điểm cursor bằng fence Iterator vẫn nghĩ còn phần tử và có thể truy cập một chỉ số ngoài phạm vi hợp lệ. Nếu dùng **cursor < elements.length**, Iterator lại đi vào vùng capacity chưa được sử dụng.

## Khởi tạo cursor ở vị trí đầu tiên

Trong Java, chỉ số mảng bắt đầu từ 0. Vì vậy, nếu Iterator duyệt từ phần tử đầu tiên, cursor phải bắt đầu bằng 0:

~~~java
private int cursor = 0;
~~~

Phương thức **next()** cần đọc phần tử tại vị trí hiện tại trước, sau đó mới tăng cursor:

~~~java
E value = (E) elements[cursor];
cursor++;
return value;
~~~

Có thể viết ngắn gọn bằng toán tử hậu tăng:

~~~java
return (E) elements[cursor++];
~~~

Biểu thức **cursor++** trả về giá trị cursor cũ để truy cập mảng, rồi mới tăng biến. Nếu dùng tiền tăng **++cursor**, Iterator sẽ tăng trước khi đọc và bỏ qua phần tử ở chỉ số 0. Cursor không nên được tăng trong **hasNext()**, bởi thao tác kiểm tra còn phần tử phải không tiêu thụ phần tử và không làm thay đổi vị trí đọc.

## Giới hạn trên loại trừ

Khi tạo Iterator, có thể lưu **size** hiện tại vào một biến **fence**:

~~~java
final int fence = size;
~~~

Biến này xác định số phần tử thuộc lượt duyệt. Với collection có 3 phần tử, fence bằng 3 và các chỉ số hợp lệ là 0, 1, 2. Sau khi đọc phần tử thứ ba, cursor trở thành 3; điều kiện **cursor < fence** không còn đúng.

| Cursor | Fence | **cursor < fence** | Ý nghĩa |
| ---: | ---: | --- | --- |
| 0 | 3 | true | Có thể đọc phần tử ở chỉ số 0. |
| 1 | 3 | true | Có thể đọc phần tử ở chỉ số 1. |
| 2 | 3 | true | Có thể đọc phần tử ở chỉ số 2. |
| 3 | 3 | false | Đã duyệt hết phạm vi. |

Fence cố định tạo ra một ranh giới rõ ràng cho từng Iterator. Nếu collection thay đổi cấu trúc sau khi Iterator được tạo, thiết kế cần quy định hành vi. Ví dụ dưới đây chọn chính sách fail-fast: lưu **modCount** khi tạo Iterator và ném **ConcurrentModificationException** khi phát hiện collection bị thay đổi. Nhờ vậy, Iterator không âm thầm duyệt một giới hạn cũ trên dữ liệu đã thay đổi.

Một thiết kế khác có thể đọc **size** động trong **hasNext()** để nhìn thấy phần tử được thêm sau khi Iterator được tạo. Cách đó có ngữ nghĩa khác và cần được công bố rõ; nếu nhiều thao tác sửa đổi xảy ra trong khi duyệt, ranh giới và thứ tự quan sát có thể khó dự đoán hơn. Không có một chính sách duy nhất phù hợp cho mọi collection, nhưng chính sách phải nhất quán với hợp đồng của Iterator.

## Tự cài đặt ArraySequence và Iterator

Ví dụ dưới đây triển khai một collection tổng quát dùng **Object[]** để lưu phần tử. Collection cung cấp **add()** và triển khai **Iterable<E>**. Mỗi lần gọi **iterator()**, nó tạo một Iterator mới với cursor riêng và fence được chụp từ size hiện tại.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class ArraySequence<E> implements Iterable<E> {
    private Object[] elements;
    private int size;
    private int modCount;

    ArraySequence(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException(
                "Capacity cannot be negative");
        }
        // Giữ ít nhất một ô để thao tác tăng sức chứa đơn giản.
        elements = new Object[Math.max(1, initialCapacity)];
    }

    public void add(E element) {
        if (size == elements.length) {
            elements = Arrays.copyOf(elements, elements.length * 2);
        }
        elements[size++] = element;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        final int fence = size;
        final int expectedModCount = modCount;

        return new Iterator<E>() {
            private int cursor = 0;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException(
                        "Collection changed during iteration");
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return cursor < fence;
            }

            @Override
            @SuppressWarnings("unchecked")
            public E next() {
                checkForComodification();
                if (cursor >= fence) {
                    throw new NoSuchElementException();
                }

                E value = (E) elements[cursor];
                cursor++;
                return value;
            }
        };
    }
}

public final class ArrayIteratorDemo {
    public static void main(String[] args) {
        ArraySequence<String> words = new ArraySequence<>(5);
        words.add("mango");
        words.add("plum");

        Iterator<String> iterator = words.iterator();
        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }

        Iterator<String> empty =
            new ArraySequence<String>(0).iterator();
        System.out.println(empty.hasNext()); // false
    }
}
~~~

Trong ví dụ, mảng có thể có capacity bằng 5 trong khi size chỉ bằng 2. Khi gọi **iterator()**, fence nhận giá trị 2 và cursor bắt đầu từ 0. Iterator chỉ đọc **elements[0]** và **elements[1]**, không truy cập ba ô dự phòng. Khi cursor tăng đến 2, **hasNext()** trả về false.

Collection dùng **Object[]** vì Java không cho phép tạo trực tiếp mảng có kiểu tham số chưa biết như **new E[capacity]**. Khi lấy phần tử, Iterator ép kiểu từ **Object** về **E**. Mảng là trường private và chỉ nhận giá trị thông qua **add(E)**, nên kiểu phần tử được kiểm soát ở ranh giới collection.

Ví dụ không ghi đè **Iterator.remove()**, do đó Iterator sử dụng hành vi mặc định không hỗ trợ xóa. Nếu muốn hỗ trợ xóa, cần bổ sung trạng thái phần tử cuối được trả về, kiểm tra quyền xóa và điều chỉnh cursor sau khi dồn các phần tử trong mảng. Đó là một phần mở rộng riêng của hợp đồng, không ảnh hưởng đến nguyên tắc khởi tạo cursor và fence.

## Vì sao Iterator cần cursor riêng?

Cursor thuộc về từng lượt duyệt, không nên là một trường dùng chung của collection. Nếu collection giữ một biến cursor duy nhất, hai Client duyệt cùng lúc sẽ làm thay đổi vị trí của nhau:

~~~text
Iterator thứ nhất: cursor = 0 -> đọc "mango" -> cursor = 1
Iterator thứ hai:  cursor = 0 -> đọc "mango" -> cursor = 1
~~~

Mỗi lần gọi **iterator()** trong ví dụ tạo một đối tượng ẩn danh mới, nên mỗi đối tượng có cursor độc lập. Một Iterator có thể đang ở phần tử thứ hai trong khi Iterator khác vẫn ở phần tử đầu tiên.

Ví dụ:

~~~java
Iterator<String> first = words.iterator();
Iterator<String> second = words.iterator();

System.out.println(first.next());  // mango
System.out.println(second.next()); // mango
System.out.println(first.next());  // plum
~~~

Hai Iterator bắt đầu từ đầu vì mỗi lượt duyệt có trạng thái riêng. Cách tổ chức này giúp collection cung cấp nhiều lượt duyệt độc lập mà không để Client truy cập mảng nội bộ.

## Khi collection thay đổi trong lúc duyệt

Trong **ArraySequence**, phương thức **add()** làm tăng **modCount**. Iterator lưu **expectedModCount** tại thời điểm được tạo và kiểm tra nó trong **hasNext()** lẫn **next()**. Nếu thêm phần tử sau khi Iterator được tạo, lần thao tác duyệt kế tiếp sẽ phát hiện thay đổi:

~~~java
Iterator<String> iterator = words.iterator();
words.add("peach");

iterator.hasNext(); // ConcurrentModificationException
~~~

Đây là chính sách fail-fast của ví dụ. Fence vẫn là size tại thời điểm Iterator được tạo, nhưng Iterator từ chối tiếp tục khi cấu trúc đã đổi. Cách làm này giúp phát hiện lỗi sử dụng trong chương trình đơn luồng; nó không phải cơ chế đồng bộ và không bảo đảm an toàn khi nhiều luồng cùng truy cập. Bộ đếm sửa đổi của ví dụ cũng không được bảo vệ bằng khóa.

Nếu muốn Iterator duyệt một snapshot thực sự, collection có thể sao chép các phần tử hợp lệ vào một mảng riêng khi tạo Iterator và duyệt trên bản sao đó. Cách này tốn thêm bộ nhớ và thời gian nhưng không bị ảnh hưởng bởi những thay đổi tiếp theo của mảng gốc. Nếu muốn Iterator nhìn thấy dữ liệu mới, phải định nghĩa rõ cách cập nhật fence và cách bảo vệ dữ liệu; không nên vô tình trộn lẫn hai chính sách.

## Các lỗi biên thường gặp

| Tình huống | Lỗi thường gặp | Cách xử lý đúng |
| --- | --- | --- |
| Collection rỗng | Khởi tạo fence bằng capacity nên Iterator tưởng có phần tử. | Fence bằng size, tức 0; **hasNext()** trả về false. |
| Capacity lớn hơn size | Duyệt cả các ô chưa sử dụng. | Dùng **cursor < fence**, với fence được lấy từ size. |
| Collection có một phần tử | Điều kiện **cursor <= fence** cho phép đọc thêm một vị trí. | Dùng giới hạn trên loại trừ: **cursor < fence**. |
| Lần đọc đầu tiên | Tăng cursor trước khi truy cập mảng và bỏ qua chỉ số 0. | Đọc **elements[cursor]** rồi tăng cursor. |
| Gọi **next()** sau phần tử cuối | Truy cập mảng ngoài phạm vi hoặc trả về giá trị không hợp lệ. | Kiểm tra **cursor >= fence** và ném **NoSuchElementException**. |
| Gọi **hasNext()** nhiều lần | Cursor bị tăng trong lúc kiểm tra. | **hasNext()** chỉ so sánh, không thay đổi trạng thái. |
| Tạo hai Iterator | Hai lượt duyệt dùng chung một cursor và ảnh hưởng lẫn nhau. | Mỗi Iterator sở hữu cursor riêng. |
| Thêm phần tử khi đang duyệt | Iterator vô tình đọc dữ liệu mới hoặc dùng fence cũ không nhất quán. | Chọn và công bố chính sách như fail-fast, snapshot hoặc duyệt động. |

## Kiểm tra nhanh bằng trace

Với capacity bằng 4 và collection có hai phần tử "A" và "B", một lượt duyệt bắt đầu như sau:

| Bước | Cursor trước thao tác | Thao tác | Kết quả | Cursor sau thao tác |
| --- | ---: | --- | --- | ---: |
| Tạo Iterator | — | **iterator()** | **fence = 2** | 0 |
| 1 | 0 | **hasNext()** | true | 0 |
| 2 | 0 | **next()** | "A" | 1 |
| 3 | 1 | **hasNext()** | true | 1 |
| 4 | 1 | **next()** | "B" | 2 |
| 5 | 2 | **hasNext()** | false | 2 |
| 6 | 2 | **next()** | **NoSuchElementException** | 2 |

Trace này cho thấy **hasNext()** không tiêu thụ phần tử, mỗi **next()** chỉ tăng cursor một lần và fence không bao gồm vị trí 2. Hai ô còn lại trong mảng có thể vẫn được cấp phát nhưng không thuộc lượt duyệt.

## Checklist khi tự cài đặt Iterator cho mảng

- Khởi tạo cursor ở 0 nếu lượt duyệt bắt đầu từ phần tử đầu tiên.
- Lấy fence từ số phần tử hợp lệ (**size**), không lấy từ sức chứa (**elements.length**).
- Dùng điều kiện **cursor < fence** để kiểm tra còn phần tử.
- Trong **next()**, kiểm tra hết phần tử trước khi đọc mảng; nếu đã hết, ném **NoSuchElementException**.
- Đọc phần tử ở cursor hiện tại rồi mới tăng cursor.
- Giữ cursor và fence trong từng Iterator để các lượt duyệt độc lập.
- Xác định chính sách khi collection bị sửa trong lúc duyệt và kiểm thử chính sách đó.

Khi các điều kiện trên được giữ nhất quán, Iterator có thể duyệt tuần tự một tập hợp dựa trên mảng mà Client chỉ cần dùng **Iterable<E>** hoặc **Iterator<E>**. Client không cần biết capacity, cách cấp phát lại mảng hay chỉ số nội bộ; nó chỉ quan sát các phần tử hợp lệ theo thứ tự mà collection công bố.
