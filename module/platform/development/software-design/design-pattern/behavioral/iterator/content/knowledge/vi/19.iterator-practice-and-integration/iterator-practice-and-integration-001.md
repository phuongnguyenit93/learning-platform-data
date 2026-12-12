# Xây dựng kệ sách Iterable<Book> có iterator chỉ đọc

Một ứng dụng quản lý thư viện thường cần duyệt danh sách sách để in danh mục, tìm sách hoặc tính số lượng. Mã sử dụng chỉ cần biết rằng kệ sách có thể cung cấp từng quyển theo thứ tự; nó không cần biết bên trong kệ đang lưu dữ liệu bằng ArrayList, LinkedList hay một cấu trúc khác.

Trong bài thực hành này, ta xây dựng Book và BookShelf trong Java. BookShelf triển khai Iterable<Book>, cho phép dùng vòng lặp for-each và trả về iterator chỉ đọc. Kệ sách vẫn có thể thêm hoặc xóa sách thông qua các phương thức do chính nó quản lý. Mỗi iterator duyệt một bản chụp dữ liệu tại thời điểm iterator được tạo, nhờ đó thay đổi sau đó không làm thay đổi lượt duyệt đang diễn ra.

## 1. Phân biệt Iterable và Iterator

Hai giao diện có vai trò khác nhau:

- **Iterable<T>** biểu thị một đối tượng có thể cung cấp iterator. Giao diện này khai báo iterator() và cho phép đối tượng được dùng trong vòng lặp for-each.
- **Iterator<T>** đại diện cho một lượt duyệt cụ thể. Nó giữ trạng thái vị trí và cung cấp hasNext() cùng next(). Phương thức remove() là tùy chọn.

Một collection thường triển khai Iterable, còn iterator() tạo ra một đối tượng Iterator mới mỗi khi được gọi:

~~~java
for (Book book : shelf) {
    System.out.println(book.getTitle());
}
~~~

Vòng lặp for-each ở trên tương đương với việc lấy iterator rồi gọi hasNext() và next() tuần tự. Người sử dụng không phải thao tác trực tiếp với chỉ số hoặc cấu trúc lưu trữ.

Iterator chỉ đọc vẫn cho phép đọc phần tử qua hasNext() và next(). Khi người gọi thử remove(), iterator ném UnsupportedOperationException. Đây là một hợp đồng hữu ích khi ứng dụng cho phép xem danh mục nhưng yêu cầu mọi thay đổi phải đi qua API của BookShelf.

## 2. Xác định hợp đồng của kệ sách

Trước khi viết mã, hãy xác định hành vi mà BookShelf cam kết:

1. Kệ sách lưu các đối tượng Book theo thứ tự được thêm vào.
2. Mã bên ngoài có thể thêm sách và xóa sách theo ISBN bằng các phương thức công khai.
3. Không có phương thức nào trả về danh sách nội bộ để bên ngoài sửa trực tiếp.
4. iterator() trả về iterator chỉ đọc trên bản chụp danh sách tại thời điểm gọi.
5. Mỗi lần gọi iterator() tạo một lượt duyệt độc lập.
6. Book là đối tượng bất biến để nội dung của bản chụp không bị thay đổi thông qua một tham chiếu Book.

Quyết định dùng bản chụp là một phần quan trọng của hợp đồng. Nếu một iterator đã được tạo rồi kệ sách được thêm hoặc xóa sách, iterator cũ vẫn duyệt dữ liệu mà nó đã nhận. Một iterator mới sẽ nhìn thấy trạng thái mới của kệ sách.

## 3. Tạo lớp Book bất biến

Book có ISBN, tên sách và tác giả. Các trường được khai báo final, không cung cấp setter và kiểm tra dữ liệu đầu vào:

~~~java
import java.util.Objects;

public final class Book {
    private final String isbn;
    private final String title;
    private final String author;

    public Book(String isbn, String title, String author) {
        this.isbn = requireText(isbn, "isbn");
        this.title = requireText(title, "title");
        this.author = requireText(author, "author");
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    field + " must not be blank");
        }
        return value;
    }

    public String getIsbn() {
        return isbn;
    }

    public String getTitle() {
        return title;
    }

    public String getAuthor() {
        return author;
    }

    @Override
    public String toString() {
        return title + " — " + author + " [" + isbn + "]";
    }
}
~~~

Lớp Book không cho phép thay đổi các trường sau khi khởi tạo. Điều này giúp bản chụp trong iterator giữ nguyên dữ liệu của từng quyển sách. Nếu Book có chứa một đối tượng mutable khác, chẳng hạn danh sách thể loại, chỉ khai báo tham chiếu final là chưa đủ; cần sao chép hoặc cung cấp view chỉ đọc cho dữ liệu lồng bên trong.

## 4. Cài đặt BookShelf implements Iterable<Book>

Kệ sách sử dụng ArrayList làm cấu trúc lưu trữ nội bộ. Danh sách này là chi tiết triển khai và không được trả trực tiếp cho mã bên ngoài.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class BookShelf implements Iterable<Book> {
    private final List<Book> books = new ArrayList<>();

    public synchronized void addBook(Book book) {
        Objects.requireNonNull(book, "book");

        for (Book existing : books) {
            if (existing.getIsbn().equals(book.getIsbn())) {
                throw new IllegalArgumentException(
                        "A book with this ISBN already exists");
            }
        }

        books.add(book);
    }

    public synchronized boolean removeBookByIsbn(String isbn) {
        Objects.requireNonNull(isbn, "isbn");

        Iterator<Book> iterator = books.iterator();
        while (iterator.hasNext()) {
            Book current = iterator.next();
            if (current.getIsbn().equals(isbn)) {
                iterator.remove();
                return true;
            }
        }
        return false;
    }

    public synchronized int size() {
        return books.size();
    }

    @Override
    public synchronized Iterator<Book> iterator() {
        List<Book> snapshot = new ArrayList<>(books);
        List<Book> readOnlySnapshot =
                Collections.unmodifiableList(snapshot);
        return readOnlySnapshot.iterator();
    }
}
~~~

Phương thức iterator() thực hiện hai bước:

1. Tạo ArrayList mới từ dữ liệu nội bộ. Bản sao này tách lượt duyệt khỏi các thao tác thêm hoặc xóa tiếp theo trên BookShelf.
2. Bọc bản sao bằng Collections.unmodifiableList() rồi lấy iterator của view chỉ đọc. Lời gọi iterator.remove() sẽ ném UnsupportedOperationException.

Không trả về books.iterator() vì iterator đó cho phép xóa phần tử bằng remove(). Cũng không chỉ trả về Collections.unmodifiableList(books).iterator() nếu muốn có ngữ nghĩa bản chụp: wrapper đó chỉ chặn thao tác sửa qua wrapper, còn vẫn nhìn thấy danh sách gốc thay đổi và iterator nền có thể fail-fast.

### Vì sao BookShelf vẫn dùng iterator có sửa đổi bên trong?

Phương thức removeBookByIsbn() dùng iterator của danh sách nội bộ và gọi iterator.remove() khi tìm thấy ISBN phù hợp. Iterator này chỉ tồn tại bên trong BookShelf, nơi lớp có quyền thay đổi dữ liệu.

Điều này tạo ra ranh giới rõ ràng:

- Mã bên ngoài chỉ nhận iterator đọc.
- BookShelf quản lý mọi thao tác ghi qua addBook() và removeBookByIsbn().
- Iterator nội bộ được phép xóa phần tử để tránh sửa cấu trúc danh sách trực tiếp trong vòng lặp.

Hai iterator có quyền khác nhau vì chúng phục vụ hai vai trò khác nhau. Không nên dùng chung iterator nội bộ cho người gọi bên ngoài.

Các phương thức truy cập và thay đổi đều được đồng bộ hóa. Khi iterator() chạy, bản chụp được tạo trong cùng khóa với addBook() và removeBookByIsbn(), vì vậy bản chụp không bị xen ngang bởi các thay đổi đi qua API của BookShelf. Sau khi bản chụp được tạo, vòng lặp không giữ khóa của kệ sách.

## 5. Sử dụng kệ sách bằng for-each

Mã ứng dụng có thể duyệt sách mà không biết BookShelf đang dùng ArrayList:

~~~java
public class BookShelfDemo {
    public static void main(String[] args) {
        BookShelf shelf = new BookShelf();
        shelf.addBook(new Book(
                "9780134685991",
                "Effective Java",
                "Joshua Bloch"));
        shelf.addBook(new Book(
                "9780201633610",
                "Design Patterns",
                "Erich Gamma và cộng sự"));

        for (Book book : shelf) {
            System.out.println(book);
        }

        System.out.println("Số sách: " + shelf.size());
    }
}
~~~

Vòng lặp for-each gọi shelf.iterator() để lấy iterator. Với thiết kế hiện tại, iterator nhận một bản chụp khi vòng lặp bắt đầu. Thứ tự duyệt giữ nguyên thứ tự thêm sách.

Nếu cần điều khiển rõ quá trình duyệt, có thể dùng Iterator trực tiếp:

~~~java
Iterator<Book> iterator = shelf.iterator();
while (iterator.hasNext()) {
    Book book = iterator.next();
    System.out.println(book.getTitle());
}
~~~

Không cần ép kiểu BookShelf sang List hoặc truy cập trường books. Nhờ Iterable<Book>, lớp gọi chỉ phụ thuộc vào hợp đồng duyệt.

## 6. Xác minh iterator thực sự chỉ đọc

Iterator trả về từ BookShelf không hỗ trợ remove(). Thử xóa phần tử sẽ nhận UnsupportedOperationException:

~~~java
Iterator<Book> iterator = shelf.iterator();
Book first = iterator.next();

try {
    iterator.remove();
} catch (UnsupportedOperationException expected) {
    System.out.println("Không thể xóa sách qua iterator");
}

System.out.println("Số sách vẫn là: " + shelf.size());
~~~

Ngoại lệ phải xảy ra trước khi trạng thái của BookShelf bị thay đổi. Người gọi muốn xóa sách phải dùng API có chủ đích:

~~~java
boolean removed = shelf.removeBookByIsbn("9780134685991");
System.out.println("Đã xóa: " + removed);
~~~

Việc này giúp BookShelf kiểm tra đầu vào, giữ các bất biến như ISBN không trùng và đồng bộ hóa thao tác thay đổi. Nếu cho phép iterator công khai xóa tùy ý, các quy tắc nghiệp vụ có thể bị bỏ qua.

## 7. Hiểu ngữ nghĩa bản chụp khi dữ liệu thay đổi

Hãy tạo iterator trước, sau đó thêm sách:

~~~java
BookShelf shelf = new BookShelf();
shelf.addBook(new Book("ISBN-1", "Clean Code", "Robert C. Martin"));

Iterator<Book> earlierView = shelf.iterator();
shelf.addBook(new Book("ISBN-2", "Refactoring", "Martin Fowler"));

while (earlierView.hasNext()) {
    System.out.println(earlierView.next().getTitle());
}

// Iterator mới nhìn thấy cả hai quyển.
for (Book book : shelf) {
    System.out.println(book.getTitle());
}
~~~

earlierView chỉ nhìn thấy Clean Code vì nó giữ bản chụp được tạo trước khi Refactoring được thêm vào. Vòng lặp for-each tạo iterator mới nên nhìn thấy cả hai quyển.

Điều tương tự xảy ra khi xóa sách. Iterator đã tạo trước thao tác xóa vẫn giữ quyển sách trong bản chụp của nó; iterator mới không còn nhìn thấy quyển đó. Đây là ngữ nghĩa snapshot, thường hữu ích khi muốn một lượt duyệt ổn định.

| Cách tạo iterator | Hành vi khi collection gốc thay đổi |
|---|---|
| Iterator trực tiếp từ ArrayList nội bộ | Có thể ném ConcurrentModificationException khi phát hiện sửa đổi cấu trúc |
| Iterator từ unmodifiable view của danh sách gốc | Không cho remove qua iterator, nhưng vẫn nhìn thấy nguồn thay đổi; iterator nền vẫn có thể fail-fast |
| Iterator từ bản sao được bọc unmodifiable | Tiếp tục duyệt bản chụp cũ; không bị ảnh hưởng bởi thêm hoặc xóa sau đó |

Read-only và snapshot là hai thuộc tính riêng:

- **Read-only** nói rằng người nhận iterator không thể sửa collection qua iterator.
- **Snapshot** nói rằng tập phần tử của lượt duyệt không thay đổi khi nguồn gốc thay đổi sau lúc tạo iterator.

Một iterator có thể chỉ đọc nhưng vẫn duyệt trên collection đang thay đổi. Bài thực hành chọn cả hai thuộc tính để hợp đồng của BookShelf dễ dự đoán.

## 8. Kiểm thử hợp đồng bằng JUnit 5

Các kiểm thử nên xác minh kết quả duyệt, quyền sửa đổi và tác động của thay đổi collection. Mỗi test tạo kệ sách riêng để không phụ thuộc thứ tự chạy.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class BookShelfTest {

    private Book book(String isbn, String title) {
        return new Book(isbn, title, "Author");
    }

    @Test
    void keSachRongCoIteratorHopLe() {
        BookShelf shelf = new BookShelf();
        Iterator<Book> iterator = shelf.iterator();

        assertFalse(iterator.hasNext());
        assertEquals(0, shelf.size());
    }

    @Test
    void forEachDuyetTheoThuTuThem() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        shelf.addBook(book("ISBN-2", "B"));

        String[] titles = new String[2];
        int index = 0;
        for (Book current : shelf) {
            titles[index++] = current.getTitle();
        }

        assertEquals(Arrays.asList("A", "B"),
                Arrays.asList(titles));
    }

    @Test
    void iteratorKhongChoPhepXoa() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        Iterator<Book> iterator = shelf.iterator();

        assertEquals("A", iterator.next().getTitle());
        assertThrows(
                UnsupportedOperationException.class,
                iterator::remove);
        assertEquals(1, shelf.size());
        assertEquals("A", shelf.iterator().next().getTitle());
    }

    @Test
    void moiIteratorCoViTriDuyetDocLap() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        shelf.addBook(book("ISBN-2", "B"));

        Iterator<Book> first = shelf.iterator();
        Iterator<Book> second = shelf.iterator();

        assertEquals("A", first.next().getTitle());
        assertEquals("A", second.next().getTitle());
        assertEquals("B", first.next().getTitle());
        assertEquals("B", second.next().getTitle());
    }

    @Test
    void iteratorCuGiuBanChupKhiKeSachDuocThem() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        Iterator<Book> snapshot = shelf.iterator();

        shelf.addBook(book("ISBN-2", "B"));

        assertEquals("A", snapshot.next().getTitle());
        assertFalse(snapshot.hasNext());
        assertEquals(2, shelf.size());
        Iterator<Book> current = shelf.iterator();
        assertEquals("A", current.next().getTitle());
        assertEquals("B", current.next().getTitle());
    }

    @Test
    void iteratorCuVanDocDuocSachDaBiXoaKhoiKe() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        Iterator<Book> snapshot = shelf.iterator();

        assertTrue(shelf.removeBookByIsbn("ISBN-1"));

        assertEquals("A", snapshot.next().getTitle());
        assertEquals(0, shelf.size());
        assertFalse(shelf.iterator().hasNext());
    }

    @Test
    void xoaTheoIsbnChiXoaSachDuocYeuCau() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        shelf.addBook(book("ISBN-2", "B"));

        assertTrue(shelf.removeBookByIsbn("ISBN-1"));
        assertFalse(shelf.removeBookByIsbn("ISBN-404"));
        assertEquals(1, shelf.size());
        assertEquals("B", shelf.iterator().next().getTitle());
    }

    @Test
    void khongChapNhanHaiSachTrungIsbn() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));

        assertThrows(
                IllegalArgumentException.class,
                () -> shelf.addBook(book("ISBN-1", "Another title")));
        assertEquals(1, shelf.size());
    }
}
~~~

### Ma trận kiểm thử cần có

| Trường hợp | Kết quả mong đợi |
|---|---|
| Kệ sách rỗng | hasNext() trả false |
| Một hoặc nhiều sách | Duyệt đủ và đúng thứ tự thêm |
| Gọi iterator() hai lần | Hai cursor độc lập |
| Gọi remove() trên iterator công khai | UnsupportedOperationException; kệ không đổi |
| Thêm sách sau khi tạo iterator | Iterator cũ không thấy sách mới |
| Xóa sách sau khi tạo iterator | Iterator cũ vẫn thấy bản chụp cũ |
| Xóa ISBN tồn tại | Trả true và iterator mới không thấy sách |
| Xóa ISBN không tồn tại | Trả false và kệ không đổi |
| Thêm ISBN trùng | IllegalArgumentException và kệ không đổi |

Nếu mở rộng BookShelf để nhận danh sách ban đầu qua constructor, hãy kiểm thử việc sao chép đầu vào. Thay đổi danh sách mà bên gọi giữ sau khi tạo kệ không được làm thay đổi dữ liệu nội bộ.

## 9. Những lỗi thường gặp

| Lỗi | Vì sao có vấn đề | Cách sửa |
|---|---|---|
| Trả về books.iterator() | Người gọi có thể gọi remove() để sửa danh sách | Trả iterator của bản chụp unmodifiable |
| Trả trực tiếp trường books | Người gọi có thể thêm, xóa hoặc xóa sạch dữ liệu | Giữ trường private và chỉ công khai Iterable |
| Chỉ dùng unmodifiable view trên danh sách gốc | View chặn ghi qua view nhưng vẫn phản ánh thay đổi từ nguồn | Sao chép trước rồi mới bọc unmodifiable |
| Dùng cùng một iterator cho mọi lần gọi | Các vòng lặp dùng chung cursor và ảnh hưởng lẫn nhau | Tạo iterator mới trong mỗi lần iterator() |
| Cho Book thay đổi sau khi được thêm | Snapshot chỉ sao chép tham chiếu, không sao chép trạng thái đối tượng | Dùng Book bất biến hoặc tạo bản sao sâu phù hợp |
| Xóa phần tử trong for-each trên danh sách gốc | Có thể gây ConcurrentModificationException | Dùng iterator nội bộ có remove() hoặc API xóa riêng |
| Nghĩ iterator chỉ đọc đồng nghĩa collection bất biến | Kệ sách vẫn có thể thay đổi qua addBook() và removeBookByIsbn() | Mô tả rõ quyền sửa collection và ngữ nghĩa snapshot |

Không nên bắt UnsupportedOperationException rồi bỏ qua như cách xử lý thông thường. Ngoại lệ này là tín hiệu rằng mã gọi đang vi phạm hợp đồng chỉ đọc. Nếu nghiệp vụ cần xóa, hãy gọi phương thức xóa được BookShelf cung cấp.

## 10. Mở rộng bài thực hành

Sau khi hoàn thành phiên bản cơ bản, có thể tự mở rộng theo các yêu cầu sau:

1. Thêm phương thức tìm sách theo tác giả nhưng chỉ trả về kết quả có thể duyệt, không để lộ danh sách nội bộ.
2. Thêm constructor nhận Collection<Book> và bảo đảm sao chép dữ liệu đầu vào.
3. Tạo một lớp ReadOnlyBookShelf chỉ triển khai Iterable<Book> và không công khai phương thức thêm hoặc xóa.
4. So sánh snapshot iterator với live read-only iterator trên một ArrayList; ghi nhận cách mỗi loại phản ứng khi nguồn bị thay đổi.
5. Viết kiểm thử cho hai luồng cùng gọi addBook() và iterator(), xác minh mỗi iterator nhận được một bản chụp nhất quán.
6. Thử thay ArrayList bằng một cấu trúc lưu trữ khác mà không sửa mã gọi for-each.

Khi thực hiện yêu cầu thứ năm, giữ các thao tác đọc và ghi đi qua những phương thức đã đồng bộ hóa của BookShelf. Iterator được trả về vẫn có cursor riêng; không dùng chung một iterator cho hai luồng cùng gọi next().

## 11. Checklist hoàn thành

- [ ] Book là bất biến và kiểm tra dữ liệu đầu vào.
- [ ] BookShelf triển khai Iterable<Book>.
- [ ] Danh sách lưu trữ được giữ private.
- [ ] iterator() trả về iterator trên bản chụp chỉ đọc.
- [ ] Hai lần gọi iterator() tạo hai cursor độc lập.
- [ ] Vòng lặp for-each duyệt đúng thứ tự.
- [ ] remove() của iterator công khai ném UnsupportedOperationException.
- [ ] Thay đổi BookShelf không làm thay đổi bản chụp đã tạo.
- [ ] Thêm và xóa sách qua API của BookShelf hoạt động đúng.
- [ ] Các trường hợp biên trong ma trận kiểm thử đều được xác minh.

Kệ sách hoàn thành bài thực hành khi người gọi có thể duyệt sách qua Iterable<Book> mà không phụ thuộc cấu trúc lưu trữ, không thể sửa dữ liệu qua iterator và nhận được hành vi nhất quán khi kệ sách thay đổi trong lúc một lượt duyệt đang diễn ra.
