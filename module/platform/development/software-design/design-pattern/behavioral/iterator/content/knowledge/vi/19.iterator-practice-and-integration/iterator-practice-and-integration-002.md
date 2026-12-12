# Thay cấu trúc lưu trữ kệ sách mà giữ nguyên mã sử dụng iterator

## Bối cảnh và mục tiêu

Một ứng dụng quản lý kệ sách ban đầu lưu các cuốn sách trong ArrayList. Sau khi số lượng sách tăng, nhóm phát triển muốn thử cấu trúc danh sách liên kết để việc thêm sách vào cuối kệ có chi phí ổn định và không phụ thuộc vào việc mở rộng mảng nền. Yêu cầu là phần mã đang đọc và hiển thị sách phải tiếp tục hoạt động như trước.

Đây là tình huống phù hợp để áp dụng mẫu Iterator. Iterator cung cấp một cách duyệt tuần tự thống nhất, còn collection quyết định dữ liệu được lưu ở đâu và được tổ chức như thế nào. Mã sử dụng chỉ cần biết hợp đồng duyệt, không cần biết collection dùng mảng hay các nút liên kết.

Bài học thuộc phạm vi SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR: thiết kế iterator để duyệt tuần tự mà mã sử dụng không phụ thuộc cấu trúc lưu trữ bên trong. Sau bài học, bạn có thể:

- Xác định hợp đồng ổn định giữa kệ sách và mã tiêu thụ dữ liệu.
- Thay ArrayList bằng danh sách liên kết mà giữ nguyên cách duyệt.
- Tự cài đặt iterator có trạng thái độc lập và phát hiện một số thay đổi cấu trúc.
- So sánh chi phí thêm, xóa, tạo iterator và duyệt toàn bộ.
- Dùng cùng một bộ kiểm thử hợp đồng cho nhiều cách lưu trữ.

## 1. Xác định hợp đồng trước khi thay cấu trúc

Giả sử mã ban đầu đọc sách như sau:

~~~java
for (Book book : shelf) {
    System.out.println(book.getTitle());
}
~~~

Vòng lặp for-each của Java hoạt động với một đối tượng triển khai Iterable. Trình biên dịch chuyển nó thành thao tác lấy iterator, kiểm tra hasNext() và gọi next(). Vì vậy, nếu kệ sách tiếp tục triển khai Iterable<Book> và iterator trả sách theo đúng thứ tự đã cam kết, mã tiêu thụ không cần biết cấu trúc lưu trữ bên trong.

Ta xác định hợp đồng công khai của kệ sách:

- add(book): thêm một cuốn vào cuối kệ; không chấp nhận null.
- removeByIsbn(isbn): xóa cuốn đầu tiên có ISBN trùng khớp; trả về true nếu xóa được.
- size(): trả về số cuốn hiện có.
- iterator(): trả về iterator mới, bắt đầu từ cuốn đầu tiên.
- Thứ tự duyệt là thứ tự thêm vào của các cuốn còn lại.
- Iterator không hỗ trợ xóa trực tiếp bằng Iterator.remove(); thay đổi dữ liệu thông qua các phương thức của kệ sách.
- Thay đổi cấu trúc kệ trong lúc duyệt có thể làm iterator hiện tại ném ConcurrentModificationException. Đây là cơ chế phát hiện lỗi best-effort, không phải cơ chế đồng bộ luồng.

Hợp đồng này mô tả hành vi mà người dùng API có thể dựa vào. Nó không tiết lộ kệ sách dùng mảng, nút liên kết hay một cấu trúc khác.

Ta có thể biểu diễn ranh giới phụ thuộc như sau:

~~~mermaid
flowchart LR
    Client["Mã sử dụng kệ sách"] --> Contract["BookShelf / Iterable<Book>"]
    Contract --> Array["ArrayBookShelf"]
    Contract --> Linked["LinkedBookShelf"]
    Array --> ArrayList["ArrayList<Book>"]
    Linked --> Nodes["Các nút liên kết"]
~~~

Mã tiêu thụ phụ thuộc vào hợp đồng BookShelf hoặc Iterable<Book>. Các lớp lưu trữ thực hiện hợp đồng đó theo cách riêng.

## 2. Phiên bản thứ nhất: lưu sách bằng ArrayList

Với ArrayList, dữ liệu được lưu trong một mảng có thể mở rộng. Iterator của ArrayList giữ vị trí hiện tại và tham chiếu đến collection. Việc tạo iterator có chi phí hằng số; mỗi lần lấy phần tử kế tiếp truy cập phần tử theo chỉ số.

Ưu điểm của cách lưu này là dữ liệu nằm liên tiếp trong mảng, thường tận dụng cache CPU tốt khi duyệt. Thêm vào cuối thường có chi phí khấu hao O(1), nhưng một lần thêm có thể cần cấp phát mảng mới và sao chép dữ liệu. Xóa một phần tử ở giữa cần dịch chuyển các phần tử phía sau.

## 3. Phiên bản thứ hai: lưu sách bằng danh sách liên kết

Với danh sách liên kết đơn, mỗi nút chứa một cuốn sách và tham chiếu đến nút tiếp theo. Kệ sách giữ hai tham chiếu: head đến nút đầu và tail đến nút cuối.

Iterator chỉ cần giữ tham chiếu đến nút kế tiếp sẽ trả về. Mỗi lần next() lấy sách ở nút hiện tại rồi chuyển tham chiếu sang nút kế tiếp. Iterator không cần tạo bản sao danh sách.

Khi thêm vào cuối, kệ nối nút mới sau tail và cập nhật tail. Khi xóa theo ISBN, kệ phải tìm nút phù hợp, sau đó nối nút trước với nút sau. Việc tìm kiếm vẫn cần duyệt tuần tự.

## 4. Cài đặt hai cấu trúc với cùng API

Ví dụ dưới đây đặt các lớp trong một file để làm rõ mối quan hệ giữa hợp đồng, hai cách lưu trữ và mã sử dụng. Mã tương thích với Java 8 trở lên.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class IteratorShelfDemo {

    public static final class Book {
        private final String isbn;
        private final String title;

        public Book(String isbn, String title) {
            this.isbn = Objects.requireNonNull(isbn, "isbn");
            this.title = Objects.requireNonNull(title, "title");
        }

        public String getIsbn() {
            return isbn;
        }

        public String getTitle() {
            return title;
        }
    }

    public interface BookShelf extends Iterable<Book> {
        void add(Book book);

        boolean removeByIsbn(String isbn);

        int size();
    }

    public static final class ArrayBookShelf implements BookShelf {
        private final List<Book> books = new ArrayList<>();

        @Override
        public void add(Book book) {
            books.add(Objects.requireNonNull(book, "book"));
        }

        @Override
        public boolean removeByIsbn(String isbn) {
            Objects.requireNonNull(isbn, "isbn");

            for (int i = 0; i < books.size(); i++) {
                if (books.get(i).getIsbn().equals(isbn)) {
                    books.remove(i);
                    return true;
                }
            }
            return false;
        }

        @Override
        public int size() {
            return books.size();
        }

        @Override
        public Iterator<Book> iterator() {
            Iterator<Book> delegate = books.iterator();

            return new Iterator<Book>() {
                @Override
                public boolean hasNext() {
                    return delegate.hasNext();
                }

                @Override
                public Book next() {
                    return delegate.next();
                }

                @Override
                public void remove() {
                    throw new UnsupportedOperationException(
                        "Use BookShelf.removeByIsbn()"
                    );
                }
            };
        }
    }

    public static final class LinkedBookShelf implements BookShelf {
        private static final class Node {
            private final Book book;
            private Node next;

            private Node(Book book) {
                this.book = book;
            }
        }

        private Node head;
        private Node tail;
        private int size;
        private int modCount;

        @Override
        public void add(Book book) {
            Node node = new Node(Objects.requireNonNull(book, "book"));

            if (tail == null) {
                head = node;
                tail = node;
            } else {
                tail.next = node;
                tail = node;
            }

            size++;
            modCount++;
        }

        @Override
        public boolean removeByIsbn(String isbn) {
            Objects.requireNonNull(isbn, "isbn");

            Node previous = null;
            Node current = head;

            while (current != null) {
                if (current.book.getIsbn().equals(isbn)) {
                    if (previous == null) {
                        head = current.next;
                    } else {
                        previous.next = current.next;
                    }

                    if (current == tail) {
                        tail = previous;
                    }

                    size--;
                    modCount++;
                    return true;
                }

                previous = current;
                current = current.next;
            }

            return false;
        }

        @Override
        public int size() {
            return size;
        }

        @Override
        public Iterator<Book> iterator() {
            return new Iterator<Book>() {
                private Node cursor = head;
                private final int expectedModCount = modCount;

                private void checkForComodification() {
                    if (expectedModCount != modCount) {
                        throw new ConcurrentModificationException();
                    }
                }

                @Override
                public boolean hasNext() {
                    checkForComodification();
                    return cursor != null;
                }

                @Override
                public Book next() {
                    checkForComodification();

                    if (cursor == null) {
                        throw new NoSuchElementException();
                    }

                    Book result = cursor.book;
                    cursor = cursor.next;
                    return result;
                }

                @Override
                public void remove() {
                    throw new UnsupportedOperationException(
                        "Use BookShelf.removeByIsbn()"
                    );
                }
            };
        }
    }

    public static void printTitles(Iterable<Book> books) {
        for (Book book : books) {
            System.out.println(book.getTitle());
        }
    }

    private static void populateAndPrint(BookShelf shelf) {
        shelf.add(new Book("978-0134685991", "Effective Java"));
        shelf.add(new Book("978-0201633610", "Design Patterns"));
        shelf.add(new Book("978-0132350884", "Clean Code"));

        printTitles(shelf);
    }

    public static void main(String[] args) {
        BookShelf shelf = new ArrayBookShelf();
        populateAndPrint(shelf);

        // Chọn cấu trúc lưu trữ mới tại nơi khởi tạo.
        shelf = new LinkedBookShelf();
        populateAndPrint(shelf);
    }
}
~~~

Hai lớp cùng triển khai BookShelf. Phương thức printTitles() chỉ nhận Iterable<Book>, vì nó chỉ cần khả năng duyệt. Phương thức populateAndPrint() nhận BookShelf vì nó cần thêm dữ liệu và sau đó hiển thị.

Để chuyển sang danh sách liên kết, nơi khởi tạo đổi từ new ArrayBookShelf() sang new LinkedBookShelf(). Phần thân của printTitles(), vòng lặp for-each và các thao tác thông qua BookShelf vẫn giữ nguyên.

### Iterator của danh sách liên kết hoạt động thế nào?

Khi gọi iterator(), LinkedBookShelf tạo một đối tượng iterator mới với:

- cursor trỏ đến head tại thời điểm tạo iterator.
- expectedModCount ghi nhận số lần thay đổi cấu trúc tại thời điểm đó.

hasNext() kiểm tra cursor còn trỏ đến nút hay không. next() trả về sách ở nút hiện tại rồi chuyển cursor đến nút tiếp theo. Nếu không còn nút, next() ném NoSuchElementException.

Mỗi iterator có cursor riêng. Hai vòng lặp trên cùng một kệ không dùng chung vị trí duyệt. Iterator cũng không sao chép toàn bộ sách: nó chỉ giữ một tham chiếu đến nút kế tiếp và một số nguyên ghi nhận phiên bản cấu trúc.

Khi add() hoặc removeByIsbn() làm thay đổi cấu trúc, modCount tăng lên. Iterator đã được tạo trước thay đổi sẽ phát hiện expectedModCount không còn khớp và ném ConcurrentModificationException ở lần kiểm tra tiếp theo. Việc phát hiện này hỗ trợ tìm lỗi sửa collection trong lúc duyệt; nó không làm cho collection an toàn khi nhiều luồng cùng truy cập.

ArrayBookShelf ủy quyền thao tác duyệt cho iterator của ArrayList và bọc nó để giữ cùng hợp đồng không hỗ trợ Iterator.remove(). Cả hai cách lưu trữ vì vậy đều công bố cùng hành vi xóa qua removeByIsbn().

## 5. So sánh chi phí và đặc điểm vận hành

Gọi n là số sách trong kệ. Bảng sau mô tả độ phức tạp điển hình của hai cài đặt trong ví dụ.

| Thao tác | ArrayBookShelf | LinkedBookShelf |
|---|---:|---:|
| Tạo iterator | O(1) | O(1) |
| hasNext() | O(1) | O(1) |
| next() | O(1) | O(1) |
| Duyệt toàn bộ | O(n) | O(n) |
| Thêm vào cuối | O(1) khấu hao | O(1) |
| Tìm và xóa theo ISBN | O(n) tìm kiếm và dịch chuyển | O(n) tìm kiếm, O(1) nối lại liên kết |
| Bộ nhớ phụ trên mỗi phần tử | Tham chiếu trong mảng | Nút và tham chiếu next |

Cùng có độ phức tạp O(n) khi duyệt toàn bộ không có nghĩa hai cách lưu trữ chạy nhanh như nhau. ArrayList thường có lợi thế về tính liên tục của bộ nhớ và ít đối tượng phụ. Danh sách liên kết cần đi theo các tham chiếu next; các nút có thể nằm rải rác trong bộ nhớ và mỗi nút cần thêm vùng nhớ cho liên kết.

Danh sách liên kết trong ví dụ giữ tail, nên thêm vào cuối là O(1). Nếu không giữ tail, mỗi lần thêm phải đi từ head đến nút cuối và có thể tốn O(n). Một chi tiết trạng thái nhỏ như tail có thể thay đổi đáng kể chi phí của API.

Ngược lại, xóa theo ISBN vẫn phải tìm phần tử. Danh sách liên kết chỉ làm thao tác nối lại liên kết sau khi tìm thấy nút trở nên O(1). ArrayList phải dịch chuyển các phần tử phía sau. Lựa chọn cấu trúc lưu trữ nên dựa trên tỷ lệ thêm, xóa, tìm kiếm và duyệt thực tế của ứng dụng.

## 6. Kiểm thử hợp đồng trên cả hai cách lưu trữ

Một lỗi thường gặp khi thay cấu trúc là chỉ kiểm thử lớp mới. Thay vào đó, hãy mô tả hành vi công khai một lần rồi chạy cùng bộ kiểm thử trên mọi implementation. Nhờ đó, thay đổi cách lưu trữ không âm thầm làm thay đổi thứ tự, hành vi iterator hoặc quy tắc xóa.

Ví dụ dùng JUnit 5 parameterized test. Mỗi factory tạo một implementation, còn các kiểm thử kiểm tra cùng một hợp đồng:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class BookShelfContractTest {

    static Stream<Supplier<IteratorShelfDemo.BookShelf>> implementations() {
        return Stream.of(
            IteratorShelfDemo.ArrayBookShelf::new,
            IteratorShelfDemo.LinkedBookShelf::new
        );
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void preservesOrderAndHandlesEmptyShelf(
            Supplier<IteratorShelfDemo.BookShelf> factory) {

        IteratorShelfDemo.BookShelf shelf = factory.get();

        Iterator<IteratorShelfDemo.Book> empty = shelf.iterator();
        assertFalse(empty.hasNext());
        assertThrows(NoSuchElementException.class, empty::next);

        IteratorShelfDemo.Book first =
            new IteratorShelfDemo.Book("ISBN-1", "Book One");
        IteratorShelfDemo.Book second =
            new IteratorShelfDemo.Book("ISBN-2", "Book Two");

        shelf.add(first);
        shelf.add(second);

        Iterator<IteratorShelfDemo.Book> iterator = shelf.iterator();
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertSame(first, iterator.next());
        assertSame(second, iterator.next());
        assertFalse(iterator.hasNext());
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void eachIteratorHasAnIndependentCursor(
            Supplier<IteratorShelfDemo.BookShelf> factory) {

        IteratorShelfDemo.BookShelf shelf = factory.get();
        IteratorShelfDemo.Book first =
            new IteratorShelfDemo.Book("ISBN-1", "Book One");
        IteratorShelfDemo.Book second =
            new IteratorShelfDemo.Book("ISBN-2", "Book Two");

        shelf.add(first);
        shelf.add(second);

        Iterator<IteratorShelfDemo.Book> left = shelf.iterator();
        Iterator<IteratorShelfDemo.Book> right = shelf.iterator();

        assertSame(first, left.next());
        assertSame(first, right.next());
        assertSame(second, left.next());
        assertSame(second, right.next());
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void removesFirstAndLastElementsThroughShelfApi(
            Supplier<IteratorShelfDemo.BookShelf> factory) {

        IteratorShelfDemo.BookShelf shelf = factory.get();
        IteratorShelfDemo.Book first =
            new IteratorShelfDemo.Book("ISBN-1", "Book One");
        IteratorShelfDemo.Book middle =
            new IteratorShelfDemo.Book("ISBN-2", "Book Two");
        IteratorShelfDemo.Book last =
            new IteratorShelfDemo.Book("ISBN-3", "Book Three");

        shelf.add(first);
        shelf.add(middle);
        shelf.add(last);

        assertTrue(shelf.removeByIsbn("ISBN-1"));
        assertTrue(shelf.removeByIsbn("ISBN-3"));
        assertFalse(shelf.removeByIsbn("missing"));
        assertEquals(1, shelf.size());
        assertSame(middle, shelf.iterator().next());
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void detectsStructuralChangeDuringIteration(
            Supplier<IteratorShelfDemo.BookShelf> factory) {

        IteratorShelfDemo.BookShelf shelf = factory.get();
        shelf.add(new IteratorShelfDemo.Book("ISBN-1", "Book One"));

        Iterator<IteratorShelfDemo.Book> iterator = shelf.iterator();
        shelf.add(new IteratorShelfDemo.Book("ISBN-2", "Book Two"));

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }
}
~~~

Bộ kiểm thử trên tập trung vào các cam kết quan trọng:

- Kệ rỗng phải trả iterator không có phần tử; gọi next() phải ném NoSuchElementException.
- Thứ tự duyệt phải trùng với thứ tự thêm.
- Gọi hasNext() nhiều lần không làm tiêu thụ phần tử.
- Mỗi lần iterator() phải tạo vị trí duyệt độc lập.
- Xóa phần tử đầu, cuối và phần tử không tồn tại phải cho kết quả nhất quán.
- Thay đổi cấu trúc sau khi tạo iterator phải được phát hiện theo chính sách fail-fast của hai implementation.

Kiểm thử fail-fast chỉ xác nhận hành vi của các implementation trong điều kiện kiểm thử tuần tự. Không dùng kết quả này để kết luận collection hỗ trợ truy cập đồng thời an toàn. Cũng không dựa vào thời điểm chính xác mà ConcurrentModificationException xuất hiện trong các tình huống tranh chấp giữa nhiều luồng.

## 7. Những điểm cần giữ ổn định khi tích hợp

Khi thay đổi cấu trúc lưu trữ trong một ứng dụng đang chạy, hãy kiểm tra các khía cạnh sau:

**Thứ tự duyệt:** Nếu người dùng mong đợi sách xuất hiện theo thứ tự thêm, cả hai implementation phải giữ thứ tự đó. Chuyển sang HashSet hoặc một cấu trúc không bảo đảm thứ tự có thể làm thay đổi hành vi quan sát được dù vòng lặp vẫn biên dịch.

**Ngữ nghĩa phần tử trùng lặp:** Ví dụ cho phép nhiều sách có cùng ISBN và removeByIsbn() xóa bản ghi đầu tiên tìm thấy. Nếu nghiệp vụ yêu cầu ISBN duy nhất, quy tắc đó phải được đưa vào hợp đồng và kiểm thử ở cả hai implementation.

**Thời điểm tạo iterator:** Iterator của LinkedBookShelf giữ nút head hiện tại làm điểm bắt đầu. Iterator không chụp bản sao các sách. Việc thay đổi cấu trúc sau khi tạo iterator sẽ bị chính sách fail-fast phát hiện ở các lần kiểm tra tiếp theo.

**Thay đổi nội dung sách:** Book trong ví dụ là đối tượng bất biến, nên không có thay đổi tiêu đề hoặc ISBN sau khi thêm. Nếu Book có thể thay đổi, cần xác định liệu người duyệt có nhìn thấy giá trị mới hay cần snapshot của từng bản ghi.

**Khả năng mở rộng API:** Nếu sau này cần duyệt ngược, lấy chỉ số hoặc chèn tại vị trí hiện tại, Iterable có thể không đủ. Khi đó hãy cân nhắc một API chuyên biệt hoặc ListIterator cho cấu trúc hỗ trợ hợp lý. Không thêm phương thức chỉ vì một cấu trúc lưu trữ có thể cài đặt chúng; hãy dựa trên nhu cầu của người dùng API.

**Đồng thời:** Iterator fail-fast không phải khóa. Nếu nhiều luồng cùng thêm, xóa và duyệt, cần thiết kế đồng bộ hoặc chọn collection đồng thời với ngữ nghĩa duyệt phù hợp. Chụp snapshot có thể giúp ổn định một lượt đọc nhưng có chi phí sao chép và độ trễ dữ liệu riêng.

## 8. Quy trình thay cấu trúc lưu trữ an toàn

Khi áp dụng mẫu Iterator trong một lần tái cấu trúc, có thể thực hiện theo trình tự:

1. Ghi lại cách mã hiện tại tạo, thêm, xóa và duyệt phần tử.
2. Xác định hợp đồng công khai: thứ tự, phần tử trùng lặp, hành vi khi rỗng, xóa và thay đổi trong lúc duyệt.
3. Để mã tiêu thụ phụ thuộc vào Iterable hoặc interface của collection.
4. Tạo implementation mới và cài đặt iterator với cursor riêng cho từng lượt duyệt.
5. Chạy cùng bộ kiểm thử hợp đồng trên implementation cũ và mới.
6. So sánh chi phí theo workload thực tế trước khi chọn implementation mặc định.
7. Thay lựa chọn ở nơi khởi tạo hoặc cấu hình, sau đó kiểm tra các luồng tích hợp đang sử dụng API.

Không nên kết luận danh sách liên kết tốt hơn chỉ vì thêm cuối là O(1). Nếu ứng dụng chủ yếu duyệt hoặc truy cập theo vị trí, ArrayList có thể phù hợp hơn. Nếu thao tác thêm cuối chiếm ưu thế và cần giữ thứ tự, danh sách liên kết có tail có thể là lựa chọn đáng thử. Benchmark trên dữ liệu đại diện sẽ giúp xác nhận quyết định.

## 9. Bài tập thực hành

Hãy mở rộng ví dụ kệ sách theo các yêu cầu sau:

1. Thêm phương thức tìm sách theo ISBN nhưng không làm lộ Node hoặc List ra bên ngoài.
2. Viết một implementation thứ ba lưu sách trong một mảng tự quản lý. Khi mảng đầy, tăng dung lượng theo một hệ số cố định.
3. Chạy cùng bộ kiểm thử hợp đồng trên cả ba implementation.
4. Bổ sung kiểm thử ISBN trùng lặp để xác nhận removeByIsbn() luôn xóa phần tử đầu tiên phù hợp.
5. Viết benchmark so sánh thời gian tạo iterator và duyệt toàn bộ với các kích thước kệ khác nhau.
6. Đo thêm số lần thêm và xóa để đánh giá workload, không chỉ thời gian duyệt.
7. Thử thay đổi collection sau khi tạo iterator và ghi lại hành vi của từng implementation.

Khi hoàn thành, hãy trả lời:

- Những phần nào của mã tiêu thụ không cần sửa khi đổi implementation?
- Hợp đồng nào đã giúp hai implementation có thể thay thế cho nhau?
- Chi phí nào giảm hoặc tăng khi chuyển từ mảng sang danh sách liên kết?
- Nếu cần snapshot hoặc duyệt đồng thời, thiết kế hiện tại cần thay đổi ra sao?

## 10. Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- Hai implementation cùng triển khai BookShelf và Iterable<Book>.
- Mã tiêu thụ chỉ dùng hợp đồng công khai, không truy cập cấu trúc lưu trữ.
- Iterator của danh sách liên kết duyệt đúng thứ tự, không sao chép toàn bộ collection và có cursor độc lập.
- Iterator hết phần tử ném NoSuchElementException.
- Chính sách sửa đổi trong lúc duyệt được mô tả và kiểm thử.
- Cùng bộ kiểm thử hợp đồng chạy được trên cả hai implementation.
- Quyết định chọn cấu trúc lưu trữ được giải thích bằng workload và chi phí, không chỉ bằng một phép so sánh Big-O.

Mẫu Iterator cho phép thay đổi cách tổ chức dữ liệu mà vẫn giữ cách tiêu thụ dữ liệu ổn định. Giá trị của thiết kế nằm ở hợp đồng duyệt rõ ràng, iterator quản lý trạng thái đúng và các implementation có thể được thay thế mà không làm thay đổi hành vi mà mã gọi dựa vào.

