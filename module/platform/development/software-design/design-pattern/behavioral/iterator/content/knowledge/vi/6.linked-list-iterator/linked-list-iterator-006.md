# Cập nhật liên kết và bất biến đầu danh sách, cuối danh sách, kích thước

Khi tự cài đặt Iterator cho danh sách liên kết đơn, việc duyệt phần tử chỉ là một phần của thiết kế. Các thao tác thêm hoặc xóa phần tử cũng phải cập nhật đúng các liên kết và ba thông tin mô tả cấu trúc: **head** (đầu danh sách), **tail** (cuối danh sách) và **size** (số phần tử). Nếu một trong các thông tin này không nhất quán, Iterator có thể dừng quá sớm, bỏ sót phần tử, đi vào cấu trúc không còn hợp lệ hoặc làm mất khả năng thêm phần tử ở cuối.

Một danh sách liên kết đơn gồm các nút. Mỗi nút giữ dữ liệu và tham chiếu đến nút kế tiếp. Danh sách giữ tham chiếu đến nút đầu, nút cuối và số nút hiện có. Iterator giữ một tham chiếu riêng đến nút tiếp theo cần trả về, nhờ đó Client duyệt tuần tự mà không cần biết cách các nút được nối với nhau.

## Cấu trúc và các bất biến cần giữ

Một nút của danh sách liên kết đơn có hai thành phần:

- **item**: giá trị được lưu trong nút.
- **next**: tham chiếu đến nút kế tiếp; với nút cuối, next bằng null.

Danh sách giữ ba trường:

- **head**: tham chiếu đến nút đầu tiên.
- **tail**: tham chiếu đến nút cuối cùng.
- **size**: số nút có thể đi tới từ head.

Các trường này phải thỏa mãn những bất biến sau sau mỗi thao tác công khai:

| Điều kiện | Ý nghĩa |
| --- | --- |
| **size == 0** khi và chỉ khi **head == null** và **tail == null** | Danh sách rỗng không có nút đầu hoặc nút cuối. |
| **size > 0** kéo theo **head != null** và **tail != null** | Danh sách không rỗng phải có cả đầu và cuối. |
| **tail.next == null** | Nút cuối không trỏ đến nút nào khác. |
| Đi từ **head** qua các liên kết **next** gặp đúng **size** nút | Bộ đếm size khớp với cấu trúc thực tế. |
| Nút cuối cùng đi tới từ **head** chính là **tail** | Tham chiếu tail luôn trỏ đến cuối chuỗi. |

Có thể hình dung các trạng thái cơ bản:

~~~text
Danh sách rỗng:
head = null
tail = null
size = 0

Danh sách có ba phần tử:
head                         tail
  |                            |
  v                            v
[A | next] -> [B | next] -> [C | null]
size = 3
~~~

Không nên xem head, tail và size là ba giá trị có thể cập nhật độc lập. Chúng cùng mô tả một cấu trúc. Mỗi thao tác thay đổi chuỗi nút phải cập nhật tất cả trường liên quan như một bước nhất quán.

## Thêm phần tử vào đầu danh sách

Khi thêm một nút vào đầu, nút mới phải trỏ đến head cũ, sau đó head chuyển sang nút mới:

~~~text
Trước:
head -> [A] -> [B] -> null
tail ---------> [B]
size = 2

Tạo node X:
[X] -> [A] -> [B] -> null
 ^
 head mới

Sau:
head -> [X] -> [A] -> [B] -> null
tail ----------------------> [B]
size = 3
~~~

Trường hợp danh sách đang rỗng cần xử lý riêng. Khi đó, nút mới vừa là nút đầu vừa là nút cuối. Nếu chỉ cập nhật head mà quên tail, lần thêm tiếp theo vào cuối có thể truy cập tail null hoặc làm mất liên kết.

Thứ tự cập nhật quan trọng: tạo nút mới với next trỏ đến head hiện tại, gán head bằng nút mới, rồi nếu tail đang null thì gán tail bằng head. Cuối cùng tăng size.

## Thêm phần tử vào cuối danh sách

Khi thêm cuối, tail cho phép nối nút mới trong thời gian O(1), không cần duyệt từ head:

~~~text
Trước:
head -> [A] -> [B] -> null
tail ---------> [B]
size = 2

Tạo node C:
[C] -> null

Nối tail.next = C, rồi tail = C:
head -> [A] -> [B] -> [C] -> null
tail ---------------------> [C]
size = 3
~~~

Nếu danh sách rỗng, không thể thực hiện phép gán tail.next vì tail là null. Khi đó, head và tail cùng nhận nút mới. Với danh sách không rỗng, phải nối tail.next trước rồi mới cập nhật tail. Nếu tăng size mà quên nối nút hoặc quên cập nhật tail, size sẽ không còn phản ánh số nút đi được từ head.

## Xóa phần tử đầu và làm rỗng danh sách

Xóa đầu là thao tác đơn giản với danh sách liên kết đơn: lưu dữ liệu ở head, chuyển head sang head.next rồi giảm size.

~~~text
Trước:
head -> [A] -> [B] -> [C] -> null
tail ---------------------> [C]
size = 3

Sau khi bỏ A:
head ------> [B] -> [C] -> null
tail -----------------> [C]
size = 2
~~~

Nếu danh sách chỉ có một nút, sau khi chuyển head sang head.next, head trở thành null. Khi đó phải đặt tail về null nữa. Nếu không, danh sách có size bằng 0 nhưng tail vẫn trỏ đến nút cũ; lần thêm cuối sau đó có thể nối vào một cấu trúc không còn thuộc danh sách.

Thao tác clear cũng cần đặt đồng thời head và tail về null, size về 0. Nếu danh sách vốn đã rỗng, clear có thể không làm thay đổi modCount; nếu có phần tử, đây là một sửa đổi cấu trúc và cần được ghi nhận để Iterator đang tồn tại có thể phát hiện.

## Tự cài đặt LinkedSequence<E>

Ví dụ dưới đây cài đặt danh sách liên kết đơn tổng quát. Danh sách hỗ trợ thêm đầu, thêm cuối, xóa đầu, xóa toàn bộ và duyệt bằng Iterable. Phần cài đặt kiểm tra bất biến bằng Java assertion để hỗ trợ phát hiện lỗi khi chạy với tùy chọn **-ea**.

~~~java
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

final class LinkedSequence<E> implements Iterable<E> {
    private static final class Node<E> {
        final E item;
        Node<E> next;

        Node(E item) {
            this.item = item;
        }
    }

    private Node<E> head;
    private Node<E> tail;
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public boolean isEmpty() {
        return size == 0;
    }

    public void addFirst(E item) {
        Node<E> node = new Node<>(item);
        node.next = head;
        head = node;

        if (tail == null) {
            tail = node;
        }

        size++;
        modCount++;
        assert representationIsValid();
    }

    public void addLast(E item) {
        Node<E> node = new Node<>(item);

        if (tail == null) {
            // Danh sách rỗng: nút mới đồng thời là head và tail.
            head = node;
            tail = node;
        } else {
            tail.next = node;
            tail = node;
        }

        size++;
        modCount++;
        assert representationIsValid();
    }

    public E removeFirst() {
        if (head == null) {
            throw new NoSuchElementException("List is empty");
        }

        E value = head.item;
        head = head.next;
        size--;

        if (head == null) {
            // Nút vừa xóa là nút cuối cùng.
            tail = null;
        }

        modCount++;
        assert representationIsValid();
        return value;
    }

    public void clear() {
        if (size == 0) {
            return;
        }

        head = null;
        tail = null;
        size = 0;
        modCount++;
        assert representationIsValid();
    }

    private boolean representationIsValid() {
        if (size < 0) {
            return false;
        }
        if (size == 0) {
            return head == null && tail == null;
        }
        if (head == null || tail == null || tail.next != null) {
            return false;
        }

        int count = 0;
        Node<E> current = head;
        Node<E> last = null;
        while (current != null) {
            count++;
            if (count > size) {
                return false; // Phát hiện chu trình hoặc size sai.
            }
            last = current;
            current = current.next;
        }
        return count == size && last == tail;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private Node<E> nextNode = head;
            private Node<E> previousToNext;
            private Node<E> lastReturned;
            private Node<E> predecessorOfLastReturned;
            private int expectedModCount = modCount;

            private void checkForComodification() {
                if (expectedModCount != modCount) {
                    throw new ConcurrentModificationException();
                }
            }

            @Override
            public boolean hasNext() {
                checkForComodification();
                return nextNode != null;
            }

            @Override
            public E next() {
                checkForComodification();
                if (nextNode == null) {
                    throw new NoSuchElementException();
                }

                predecessorOfLastReturned = previousToNext;
                lastReturned = nextNode;
                nextNode = nextNode.next;
                previousToNext = lastReturned;
                return lastReturned.item;
            }

            @Override
            public void remove() {
                checkForComodification();
                if (lastReturned == null) {
                    throw new IllegalStateException(
                        "Call next() before remove()");
                }

                if (predecessorOfLastReturned == null) {
                    head = lastReturned.next;
                } else {
                    predecessorOfLastReturned.next = lastReturned.next;
                }

                if (tail == lastReturned) {
                    tail = predecessorOfLastReturned;
                }

                size--;
                previousToNext = predecessorOfLastReturned;
                lastReturned = null;
                predecessorOfLastReturned = null;

                if (head == null) {
                    tail = null;
                }

                modCount++;
                expectedModCount = modCount;
                assert representationIsValid();
            }
        };
    }
}

public final class LinkedSequenceDemo {
    public static void main(String[] args) {
        LinkedSequence<String> tasks = new LinkedSequence<>();
        tasks.addLast("Design");
        tasks.addLast("Implement");
        tasks.addFirst("Plan");

        Iterator<String> iterator = tasks.iterator();
        while (iterator.hasNext()) {
            String task = iterator.next();
            if (task.equals("Implement")) {
                iterator.remove();
            }
        }

        for (String task : tasks) {
            System.out.println(task);
        }
        System.out.println("size = " + tasks.size());
    }
}
~~~

Ví dụ này cho thấy Iterator của danh sách liên kết không cần chỉ số mảng. **nextNode** trỏ trực tiếp đến nút kế tiếp. Mỗi lần next thành công, Iterator lưu nút vừa trả về rồi tiến nextNode sang liên kết next. Hai Iterator được tạo từ cùng một danh sách có các biến nextNode riêng nên có thể duyệt độc lập.

## Vì sao Iterator cần lưu nút đứng trước?

Với danh sách liên kết đơn, một nút chỉ biết nút tiếp theo. Khi Iterator hỗ trợ **remove()**, nó cần nối lại liên kết để bỏ nút vừa trả về. Nếu nút cần xóa là head, chỉ cần chuyển head sang nút kế tiếp. Nếu nó nằm giữa hoặc cuối danh sách, phải cập nhật next của nút đứng trước:

~~~text
Trước khi xóa B:
head -> [A] -> [B] -> [C] -> null
                 ^
            lastReturned
          predecessor = A

Sau khi xóa B:
head -> [A] --------> [C] -> null
tail ----------------> [C]
~~~

Vì vậy Iterator lưu **predecessorOfLastReturned**, tức nút đứng trước phần tử vừa trả về. Nó cũng lưu **previousToNext**, nút đứng trước nextNode hiện tại. Sau khi xóa thành công, previousToNext phải quay về predecessorOfLastReturned vì nextNode vẫn là nút kế tiếp sau nút bị xóa.

Khi nút bị xóa chính là tail, tail phải lùi về nút đứng trước. Nếu nút bị xóa là nút duy nhất, cả head và tail phải trở thành null. Sau khi xóa, lastReturned được đặt null để một lần remove liên tiếp bị từ chối bằng IllegalStateException. Một lần next thành công tiếp theo sẽ thiết lập lại trạng thái cho phép xóa.

Đây là lý do xóa trong danh sách liên kết đơn cần theo dõi nhiều hơn một tham chiếu. Nếu dùng danh sách liên kết đôi, nút có thể trỏ ngược về nút trước, nhưng cấu trúc phải lưu thêm liên kết và duy trì các bất biến prev/next tương ứng.

## Fail-fast khi danh sách bị sửa ngoài Iterator

Trong ví dụ, **modCount** tăng sau mỗi thao tác thêm, xóa hoặc clear làm thay đổi cấu trúc. Iterator lưu **expectedModCount** lúc được tạo. Các thao tác hasNext, next và remove kiểm tra hai giá trị này. Khi Iterator tự xóa nút, nó cập nhật expectedModCount theo modCount mới để tiếp tục duyệt.

Nếu Client gọi **addFirst**, **addLast**, **removeFirst** hoặc **clear** trực tiếp trong khi Iterator đang hoạt động, lần thao tác tiếp theo trên Iterator sẽ ném ConcurrentModificationException. Ví dụ:

~~~java
Iterator<String> iterator = tasks.iterator();
tasks.addLast("Review");

iterator.hasNext(); // ConcurrentModificationException
~~~

Fail-fast là cơ chế phát hiện lỗi sử dụng phổ biến, không phải đồng bộ luồng. modCount không được bảo vệ bằng khóa và không đảm bảo phát hiện mọi sửa đổi đồng thời. Nếu cần chia sẻ danh sách giữa nhiều luồng, phải thiết kế đồng bộ hoặc chọn cấu trúc dữ liệu đồng thời phù hợp.

## Các trường hợp biên cần kiểm tra

| Trường hợp | Trạng thái cần đạt |
| --- | --- |
| Khởi tạo danh sách rỗng | head và tail null, size bằng 0; Iterator không có phần tử. |
| Thêm phần tử đầu tiên bằng addFirst | head và tail cùng trỏ đến nút mới, size bằng 1. |
| Thêm phần tử đầu tiên bằng addLast | head và tail cùng trỏ đến nút mới, size bằng 1. |
| Thêm vào danh sách không rỗng | Liên kết tail.next trỏ đến nút mới; tail cập nhật; size tăng đúng một. |
| Xóa phần tử duy nhất bằng removeFirst | head và tail đều null; size bằng 0. |
| Xóa đầu khi có nhiều phần tử | head chuyển sang nút kế tiếp; tail không đổi; size giảm một. |
| Xóa tail qua Iterator.remove | Nút trước trở thành tail và tail.next bằng null. |
| Xóa head qua Iterator.remove | head chuyển sang nút kế tiếp; nếu danh sách rỗng thì tail cũng null. |
| Xóa hai lần liên tiếp qua cùng Iterator | Lần thứ hai ném IllegalStateException. |
| Duyệt sau khi Iterator tự xóa | Phần tử kế tiếp không bị bỏ qua; size và liên kết vẫn đúng. |
| Sửa danh sách ngoài Iterator | Iterator fail-fast phát hiện ở lần thao tác kế tiếp. |
| Gọi next khi đã hết | Ném NoSuchElementException. |

Một cách kiểm tra hữu ích là sau mỗi chuỗi thao tác, đối chiếu size với số nút đi được từ head, xác nhận nút cuối là tail và tail.next là null. Hãy đặc biệt kiểm tra chuyển tiếp giữa danh sách rỗng và danh sách một phần tử, vì đây là hai trường hợp dễ làm head, tail và size lệch nhau.

## Checklist duy trì bất biến

- Khi thêm vào đầu, nối nút mới với head cũ; nếu danh sách trước đó rỗng, cập nhật tail.
- Khi thêm vào cuối, nối tail.next rồi cập nhật tail; nếu danh sách rỗng, cập nhật cả head và tail.
- Khi xóa đầu, cập nhật head; nếu head mới là null, đặt tail về null.
- Khi clear, đặt head và tail về null, size về 0.
- Sau mỗi thay đổi cấu trúc, cập nhật size đúng một lần và ghi nhận modCount.
- Mỗi Iterator có trạng thái duyệt riêng, bắt đầu từ head tại thời điểm tạo.
- Nếu Iterator hỗ trợ remove, cập nhật liên kết của nút trước, head/tail và size; sau đó vô hiệu hóa lastReturned.

Khi các bất biến được duy trì sau mọi thao tác, Iterator có thể đi theo chuỗi liên kết và trả về đúng các phần tử. Client chỉ cần dùng Iterable hoặc Iterator; chi tiết Node, head, tail và cách nối next vẫn được đóng gói bên trong collection.
