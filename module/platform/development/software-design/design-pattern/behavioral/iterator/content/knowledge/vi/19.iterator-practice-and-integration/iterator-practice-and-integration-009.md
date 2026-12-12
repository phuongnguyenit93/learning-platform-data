# Tích hợp tập hợp miền nghiệp vụ, mã sử dụng và kiểm thử hồi quy

Một iterator chỉ có giá trị khi được tích hợp vào mã ứng dụng thực tế. Collection phải bảo vệ quy tắc của miền nghiệp vụ, cung cấp cách duyệt rõ ràng; mã sử dụng phải làm việc qua hợp đồng đó; kiểm thử phải xác nhận các hành vi vẫn đúng khi cấu trúc lưu trữ hoặc cách triển khai thay đổi.

Bài này xây dựng một kệ sách (BookShelf) chứa các đối tượng Book. Kệ sách áp dụng một số quy tắc nghiệp vụ: mỗi sách phải có ISBN hợp lệ, ISBN không được trùng và thứ tự thêm sách được giữ lại. Kệ sách triển khai Iterable<Book> để dịch vụ báo cáo có thể duyệt sách mà không cần biết dữ liệu đang được lưu bằng ArrayList hay LinkedList.

Mục tiêu tích hợp gồm ba phần:

1. **Tập hợp miền nghiệp vụ:** đóng gói dữ liệu và bảo vệ bất biến của kệ sách.
2. **Mã sử dụng:** nhận Iterable<Book> và xử lý từng sách bằng for-each.
3. **Kiểm thử tích hợp và hồi quy:** kiểm tra hợp đồng công khai, rồi chứng minh có thể thay cấu trúc lưu trữ mà không làm hỏng mã sử dụng.

## Ranh giới giữa collection và mã sử dụng

Kệ sách sở hữu dữ liệu và quy tắc thêm sách. Dịch vụ báo cáo chỉ cần nhận một nguồn có thể duyệt:

~~~text
BookShelf
  ├─ bảo vệ quy tắc ISBN
  ├─ giữ thứ tự sách
  └─ cung cấp Iterable<Book>
           |
           v
    for-each / Iterator<Book>
           |
           v
    BookReportService
           |
           v
    báo cáo tiêu đề sách
~~~

BookShelf triển khai Iterable<Book> vì nó đại diện cho một tập hợp sách. Phương thức iterator() cung cấp lượt duyệt. BookReportService phụ thuộc vào Iterable<Book> thay vì BookShelf, vì tác vụ tạo báo cáo chỉ cần đọc các phần tử theo thứ tự.

Ranh giới này cho phép thay đổi cấu trúc lưu trữ mà không lan truyền thay đổi sang dịch vụ. Nó cũng cho phép dịch vụ nhận dữ liệu từ một nguồn khác, miễn nguồn đó cung cấp cùng giao thức.

## Xác định bất biến của miền nghiệp vụ

Trước khi triển khai iterator, hãy xác định những gì collection phải bảo vệ. Với kệ sách trong ví dụ:

| Quy tắc | Hành vi được công bố |
|---|---|
| Sách không được null | add(null) ném NullPointerException |
| ISBN không được null hoặc rỗng | Constructor của Book từ chối dữ liệu không hợp lệ |
| ISBN là duy nhất trong một kệ | Thêm sách có ISBN đã tồn tại ném IllegalArgumentException |
| Thứ tự thêm được giữ lại | Iterator trả sách theo thứ tự thêm thành công |
| Mã sử dụng không được sửa collection qua iterator | iterator.remove() ném UnsupportedOperationException |
| Collection có thể rỗng | Iterator vẫn hợp lệ; hasNext() trả false |

Các quy tắc này thuộc về collection, không thuộc về iterator. Iterator chỉ cung cấp cách duyệt qua các sách đã được chấp nhận. Nếu mã sử dụng có thể truy cập trực tiếp danh sách nội bộ, nó có thể bỏ qua kiểm tra ISBN hoặc làm sai thứ tự; vì vậy, dữ liệu lưu trữ phải được đóng gói.

## Xây dựng đối tượng Book

Book biểu diễn một sách với ISBN, tiêu đề, tác giả và số trang. Constructor kiểm tra các trường bắt buộc để collection không phải xử lý những đối tượng thiếu dữ liệu:

~~~java
import java.util.Objects;

public record Book(
    String isbn,
    String title,
    String author,
    int pages
) {
    public Book {
        isbn = Objects.requireNonNull(isbn, "isbn").trim();
        title = Objects.requireNonNull(title, "title").trim();
        author = Objects.requireNonNull(author, "author").trim();

        if (isbn.isEmpty()) {
            throw new IllegalArgumentException("ISBN must not be empty");
        }
        if (title.isEmpty()) {
            throw new IllegalArgumentException("Title must not be empty");
        }
        if (author.isEmpty()) {
            throw new IllegalArgumentException("Author must not be empty");
        }
        if (pages <= 0) {
            throw new IllegalArgumentException("Pages must be positive");
        }
    }
}
~~~

Ở đây dùng Java record để giữ mã ngắn gọn. Nếu dự án dùng phiên bản Java chưa hỗ trợ record, có thể thay bằng lớp thông thường với các trường private final, constructor và getter. Hợp đồng dữ liệu không phụ thuộc vào record.

## Xây dựng BookShelf triển khai Iterable<Book>

Kệ sách giữ danh sách nội bộ bằng List<Book>. Ban đầu, ta dùng ArrayList để giữ thứ tự thêm và truy cập tuần tự hiệu quả. Collection chỉ công khai thao tác thêm, số lượng và iterator; nó không trả danh sách nội bộ ra ngoài.

Iterator được cung cấp qua một view không cho phép sửa đổi. View này gắn với danh sách nền: người gọi không thể xóa qua iterator, còn thay đổi do BookShelf.add() thực hiện vẫn tác động đến cùng dữ liệu. Vì vậy, iterator không phải snapshot; nếu cấu trúc bị thay đổi trong lúc duyệt, iterator nền có thể áp dụng chính sách fail-fast của nó.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class BookShelf implements Iterable<Book> {
    private final List<Book> books = new ArrayList<>();

    public void add(Book book) {
        Objects.requireNonNull(book, "book");

        boolean duplicateIsbn = books.stream()
            .anyMatch(existing -> existing.isbn().equals(book.isbn()));

        if (duplicateIsbn) {
            throw new IllegalArgumentException(
                "A book with this ISBN already exists: " + book.isbn()
            );
        }

        books.add(book);
    }

    public int size() {
        return books.size();
    }

    public boolean isEmpty() {
        return books.isEmpty();
    }

    @Override
    public Iterator<Book> iterator() {
        return Collections.unmodifiableList(books).iterator();
    }
}
~~~

add() kiểm tra null và ISBN trùng trước khi thêm. Khi một thao tác thêm bị từ chối, danh sách không thay đổi. iterator() trả iterator của view không sửa được để mã tiêu thụ có thể đọc sách nhưng không thể bỏ qua API miền nghiệp vụ để xóa sách.

View không sửa được và snapshot là hai khái niệm khác nhau. Collections.unmodifiableList(books) ngăn sửa đổi qua view nhưng vẫn phản ánh dữ liệu của books. Nếu yêu cầu nghiệp vụ là mỗi iterator phải nhìn thấy một ảnh chụp độc lập tại thời điểm tạo, có thể dùng List.copyOf(books).iterator(); đổi lại, mỗi lần tạo iterator phải sao chép các phần tử. Ví dụ này chọn view gắn với collection để tránh sao chép và công bố rõ hành vi đó.

## Viết mã sử dụng chỉ phụ thuộc Iterable

Dịch vụ báo cáo không cần thêm sách, kiểm tra ISBN hay truy cập chỉ số. Nó chỉ duyệt các phần tử và tạo danh sách tiêu đề:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class BookReportService {
    public List<String> titles(Iterable<Book> books) {
        Objects.requireNonNull(books, "books");

        List<String> result = new ArrayList<>();
        for (Book book : books) {
            result.add(book.title());
        }

        return List.copyOf(result);
    }
}
~~~

Vòng lặp for-each sử dụng giao thức iterator ở bên dưới. Mỗi vòng lặp lấy một iterator mới từ Iterable, kiểm tra còn phần tử và lấy phần tử kế tiếp. Dịch vụ không biết nguồn là BookShelf, ArrayList, LinkedList hay một collection tùy chỉnh khác.

Việc trả List.copyOf(result) giúp bên gọi nhận một kết quả không thể sửa đổi. Đây là lựa chọn của API báo cáo; nó không làm thay đổi chính sách của collection nguồn.

## Tích hợp từ đầu đến cuối

Ứng dụng tạo kệ sách, thêm dữ liệu qua API miền nghiệp vụ rồi chuyển kệ sách cho dịch vụ:

~~~java
import java.util.List;

public class BookShelfApplication {
    public static void main(String[] args) {
        BookShelf shelf = new BookShelf();
        shelf.add(new Book(
            "978-0134685991",
            "Effective Java",
            "Joshua Bloch",
            416
        ));
        shelf.add(new Book(
            "978-0201633610",
            "Design Patterns",
            "Erich Gamma",
            395
        ));

        BookReportService reportService = new BookReportService();
        List<String> titles = reportService.titles(shelf);

        titles.forEach(System.out::println);
    }
}
~~~

Luồng xử lý có ba ranh giới rõ ràng:

1. Ứng dụng tạo đối tượng miền nghiệp vụ và yêu cầu BookShelf thêm sách.
2. BookShelf kiểm tra quy tắc ISBN, lưu sách và cung cấp iterator.
3. BookReportService nhận Iterable<Book> và xử lý từng sách.

Nếu ISBN trùng, lỗi xuất hiện tại thao tác thêm và dữ liệu không được đưa vào kệ. Dịch vụ báo cáo không cần lặp lại kiểm tra đó vì nó chỉ nhận các sách đã được collection chấp nhận.

## Kiểm thử tích hợp qua API công khai

Kiểm thử tích hợp cần xác nhận collection, iterator và mã sử dụng hoạt động cùng nhau. Nên kiểm tra hành vi quan sát được qua API thay vì kiểm tra trường books hoặc yêu cầu collection phải dùng ArrayList.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;
import org.junit.jupiter.api.Test;

class BookShelfIntegrationTest {
    private Book book(String isbn, String title) {
        return new Book(isbn, title, "Author", 200);
    }

    @Test
    void collectionRongTaoBaoCaoRong() {
        BookShelf shelf = new BookShelf();
        BookReportService service = new BookReportService();

        assertTrue(shelf.isEmpty());
        assertEquals(List.of(), service.titles(shelf));
    }

    @Test
    void iteratorVaConsumerGiuThuTuThemSach() {
        BookShelf shelf = new BookShelf();
        shelf.add(book("ISBN-1", "First"));
        shelf.add(book("ISBN-2", "Second"));
        shelf.add(book("ISBN-3", "Third"));

        BookReportService service = new BookReportService();

        assertEquals(
            List.of("First", "Second", "Third"),
            service.titles(shelf)
        );
    }

    @Test
    void tuChoiSachNullVaIsbnTrung() {
        BookShelf shelf = new BookShelf();
        Book first = book("ISBN-1", "First");
        shelf.add(first);

        assertThrows(
            NullPointerException.class,
            () -> shelf.add(null)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> shelf.add(book("ISBN-1", "Duplicate"))
        );

        assertEquals(1, shelf.size());
    }

    @Test
    void bookTuChoiIsbnRong() {
        assertThrows(
            IllegalArgumentException.class,
            () -> book("   ", "Invalid ISBN")
        );
    }

    @Test
    void iteratorChiDocKhongChoXoaSach() {
        BookShelf shelf = new BookShelf();
        shelf.add(book("ISBN-1", "First"));
        shelf.add(book("ISBN-2", "Second"));

        Iterator<Book> iterator = shelf.iterator();
        assertEquals("First", iterator.next().title());

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
        assertEquals(2, shelf.size());
    }

    @Test
    void moiIteratorCoTrangThaiDuyetDocLap() {
        BookShelf shelf = new BookShelf();
        shelf.add(book("ISBN-1", "First"));
        shelf.add(book("ISBN-2", "Second"));

        Iterator<Book> first = shelf.iterator();
        Iterator<Book> second = shelf.iterator();

        assertEquals("First", first.next().title());
        assertEquals("First", second.next().title());
        assertEquals("Second", first.next().title());
        assertEquals("Second", second.next().title());
    }

    @Test
    void consumerCoTheNhanMotIterableKhacBookShelf() {
        List<Book> linkedBooks = new LinkedList<>(Arrays.asList(
            book("ISBN-1", "Linked First"),
            book("ISBN-2", "Linked Second")
        ));

        BookReportService service = new BookReportService();

        assertEquals(
            List.of("Linked First", "Linked Second"),
            service.titles(linkedBooks)
        );
    }
}
~~~

Các kiểm thử trên xác nhận:

- Kệ rỗng vẫn cung cấp nguồn duyệt hợp lệ.
- Thứ tự sách được giữ từ lúc thêm đến lúc báo cáo.
- Quy tắc miền nghiệp vụ được bảo vệ tại BookShelf.add().
- Iterator không cho mã sử dụng xóa sách trực tiếp.
- Mỗi lần gọi iterator() tạo trạng thái duyệt độc lập.
- Dịch vụ báo cáo có thể nhận một Iterable<Book> khác BookShelf.

Kiểm thử cuối rất quan trọng đối với tính thay thế. Nó cho thấy dịch vụ phụ thuộc vào hợp đồng Iterable<Book>, không phụ thuộc vào lớp collection cụ thể.

## Kiểm thử hồi quy khi thay cấu trúc lưu trữ

Giả sử hiệu năng thêm/xóa ở hai đầu danh sách trở nên quan trọng và nhóm quyết định thay ArrayList bằng LinkedList. Thay đổi bên trong BookShelf chỉ cần đổi dòng khởi tạo:

~~~java
// Trước:
private final List<Book> books = new ArrayList<>();

// Sau:
private final List<Book> books = new LinkedList<>();
~~~

Các phương thức add(), size(), isEmpty() và iterator() vẫn dùng giao diện List. Mã ứng dụng, BookReportService và các kiểm thử hợp đồng không cần biết loại danh sách đã thay đổi.

Sau khi thay đổi, chạy lại toàn bộ BookShelfIntegrationTest. Nếu các kiểm thử vẫn đạt, ta có bằng chứng rằng hành vi công khai cần giữ đã được bảo toàn:

| Hành vi công khai | Điều cần giữ sau khi đổi ArrayList sang LinkedList |
|---|---|
| Từ chối null | add(null) vẫn ném NullPointerException |
| ISBN duy nhất | Không thêm sách có ISBN đã tồn tại |
| Thứ tự thêm | Iterator vẫn trả sách theo thứ tự thêm |
| Iterator chỉ đọc | remove() vẫn ném UnsupportedOperationException |
| Duyệt độc lập | Hai iterator mới có trạng thái riêng |
| Mã tiêu thụ | Báo cáo vẫn nhận Iterable và trả đúng tiêu đề |

Không nên viết assertion rằng trường nội bộ phải là ArrayList hoặc LinkedList. Đó là chi tiết triển khai. Kiểm thử hồi quy tốt tập trung vào hợp đồng mà người sử dụng quan sát được.

Việc đổi cấu trúc lưu trữ có thể làm thay đổi đặc tính hiệu năng và một số hành vi khi sửa đổi đồng thời. Nếu API công bố rõ chính sách fail-fast hoặc snapshot, hãy kiểm thử chính sách đó riêng. Không nên vô tình biến một đặc điểm phụ thuộc implementation thành cam kết API nếu nghiệp vụ không cần.

## Phân biệt kiểm thử đơn vị, tích hợp và hồi quy

Ba nhóm kiểm thử có mục đích khác nhau:

| Loại kiểm thử | Phạm vi | Ví dụ trong bài |
|---|---|---|
| Đơn vị | Một thành phần và quy tắc của nó | Book từ chối ISBN rỗng; BookShelf từ chối ISBN trùng |
| Tích hợp | Nhiều thành phần hoạt động cùng nhau | BookShelf cung cấp Iterable để BookReportService tạo báo cáo |
| Hồi quy | Hành vi cũ vẫn đúng sau thay đổi | Đổi ArrayList thành LinkedList nhưng giữ nguyên kết quả báo cáo và hợp đồng iterator |

Một kiểm thử có thể đồng thời là kiểm thử tích hợp và hồi quy nếu nó chạy qua nhiều thành phần và được giữ lại để bảo vệ hành vi khi refactor. Điều quan trọng là tên kiểm thử và dữ liệu kiểm thử cho thấy hành vi nào đang được bảo vệ.

## Những thay đổi không nên làm lan sang mã sử dụng

Khi tích hợp Iterator, hãy kiểm tra các dấu hiệu phụ thuộc quá chặt:

- Dịch vụ gọi get(index) hoặc ép kiểu BookShelf sang một lớp danh sách cụ thể.
- Dịch vụ truy cập trực tiếp mảng hoặc node nội bộ.
- Dịch vụ tự kiểm tra ISBN trùng thay cho collection.
- Mã ứng dụng tự quản lý cursor hoặc chỉ số duyệt trong khi chỉ cần xử lý tuần tự.
- Kiểm thử kiểm tra loại lớp lưu trữ thay vì thứ tự, dữ liệu và ngoại lệ được công bố.

Nếu xuất hiện những phụ thuộc này, hãy cân nhắc chuyển tham số sang Iterable<Book> và giữ quy tắc miền nghiệp vụ bên trong collection. Với thao tác cần truy cập theo chỉ số hoặc cập nhật phức tạp, chọn một abstraction phù hợp hơn thay vì ép mọi nhu cầu vào iterator tuần tự.

## Checklist hoàn tất tích hợp

- [ ] Đối tượng miền nghiệp vụ kiểm tra dữ liệu bắt buộc.
- [ ] Collection giữ các bất biến như ISBN duy nhất và thứ tự thêm.
- [ ] Dữ liệu lưu trữ được đóng gói; không trả danh sách nội bộ có thể sửa trực tiếp.
- [ ] Collection triển khai Iterable<Book> và công bố rõ iterator chỉ đọc hay có sửa đổi.
- [ ] Mã tiêu thụ nhận Iterable<Book> nếu chỉ cần duyệt tuần tự.
- [ ] Kiểm thử collection rỗng, thứ tự, null, dữ liệu trùng và quyền sửa đổi.
- [ ] Kiểm thử tích hợp xác nhận collection và consumer phối hợp đúng.
- [ ] Kiểm thử hồi quy không phụ thuộc loại cấu trúc lưu trữ nội bộ.
- [ ] Khi thay cấu trúc lưu trữ, chạy lại cùng bộ kiểm thử hợp đồng và tích hợp.

Tích hợp thành công khi collection giữ được quy tắc miền nghiệp vụ, consumer chỉ cần giao thức duyệt và bộ kiểm thử bảo vệ hành vi công khai. Nhờ vậy, nhóm có thể thay đổi cách lưu trữ bên trong mà không phải viết lại mã sử dụng hoặc làm mất các bảo đảm mà ứng dụng đang dựa vào.
