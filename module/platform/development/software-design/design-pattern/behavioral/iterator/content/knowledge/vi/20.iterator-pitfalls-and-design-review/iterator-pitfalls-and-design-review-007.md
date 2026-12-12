# Hứa hẹn thứ tự hoặc ảnh chụp vượt quá hợp đồng của collection

## Mục tiêu

Một API trả về các phần tử để người gọi duyệt thường khiến người đọc suy ra hai điều: thứ tự phần tử sẽ ổn định và dữ liệu sẽ giữ nguyên trong suốt lượt duyệt. Hai suy luận này chỉ đúng khi hợp đồng của collection và API thực sự bảo đảm chúng.

Ví dụ, một báo cáo lấy dữ liệu từ HashSet rồi trả về List có thể vô tình để lộ thứ tự duyệt hiện tại của bảng băm. Một phương thức trả về Collections.unmodifiableList(source) có vẻ như trả một danh sách cố định, nhưng danh sách đó vẫn phản ánh thay đổi ở source. Một iterator fail-fast có thể ném ConcurrentModificationException, nhưng điều đó không biến nó thành snapshot hay cơ chế đồng bộ.

Bài học này thuộc phạm vi SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR: áp dụng Iterator để duyệt tuần tự mà mã sử dụng không cần biết cấu trúc lưu trữ bên trong. Sau bài học, bạn có thể:

- Phân biệt thứ tự được hợp đồng bảo đảm với thứ tự tình cờ từ implementation.
- Chọn collection phù hợp khi API cần thứ tự chèn, thứ tự truy cập hoặc thứ tự sắp xếp.
- Phân biệt iterator live, iterator snapshot, bản sao cấu trúc và view không cho phép sửa.
- Mô tả chính xác hành vi khi collection thay đổi trong lúc duyệt.
- Viết kiểm thử xác nhận hợp đồng thay vì phụ thuộc vào chi tiết triển khai.

## 1. Thứ tự duyệt là một phần của hợp đồng

Một collection có thể chứa đúng các phần tử mà ứng dụng cần nhưng không nhất thiết cam kết thứ tự trả chúng về. Nếu mã gọi dựa vào thứ tự đó, thứ tự phải được xác định trong hợp đồng API.

Các ví dụ Java phổ biến:

| Kiểu collection | Hành vi về thứ tự |
|---|---|
| ArrayList | Duyệt theo thứ tự phần tử trong danh sách, từ chỉ số 0 trở đi |
| LinkedList | Duyệt theo thứ tự các nút trong danh sách |
| LinkedHashSet | Duyệt theo thứ tự chèn |
| LinkedHashMap | Duyệt theo thứ tự chèn mặc định; có thể cấu hình chế độ access-order |
| TreeSet | Duyệt theo thứ tự tự nhiên hoặc Comparator |
| TreeMap | Duyệt key theo thứ tự tự nhiên hoặc Comparator |
| HashSet | Không bảo đảm thứ tự duyệt |
| HashMap | Không bảo đảm thứ tự duyệt |

Không được suy ra thứ tự của HashSet hoặc HashMap từ một lần chạy thành công. Thứ tự quan sát được có thể thay đổi khi số phần tử, dung lượng bảng, mẫu hash code của các key, cách thêm/xóa hoặc phiên bản JDK thay đổi. Kết quả có vẻ ổn định trong một bộ dữ liệu nhỏ vẫn có thể chỉ là hệ quả của trạng thái nội bộ hiện tại.

Tương tự, thứ tự duyệt không mặc nhiên là thứ tự thêm vào. Nếu nghiệp vụ yêu cầu hiển thị theo thứ tự người dùng đã thêm, hãy chọn cấu trúc có hợp đồng đó như LinkedHashSet hoặc LinkedHashMap ở chế độ insertion-order. Nếu cần thứ tự theo tên, ngày hoặc điểm số, hãy định nghĩa Comparator và dùng collection có thứ tự hoặc sắp xếp kết quả trước khi trả về.

### Ba loại thứ tự thường bị nhầm

**Thứ tự chèn:** phần tử được duyệt theo thứ tự được thêm vào. LinkedHashSet và LinkedHashMap mặc định hỗ trợ kiểu thứ tự này. Nếu dùng LinkedHashMap ở chế độ access-order, thao tác truy cập có thể thay đổi vị trí tương đối của entry; vì vậy phải chọn đúng chế độ.

**Thứ tự sắp xếp:** phần tử được duyệt theo thứ tự tự nhiên hoặc quy tắc Comparator. TreeSet và TreeMap duy trì thứ tự này. Comparator là một phần quan trọng của hợp đồng vì nó quyết định thứ tự mà người gọi quan sát được.

**Thứ tự không được bảo đảm:** collection chỉ cam kết chứa các phần tử theo quy tắc của nó, không cam kết trình tự duyệt. HashSet và HashMap thuộc nhóm này. Nếu người gọi cần một thứ tự cụ thể, họ phải yêu cầu API tạo ra thứ tự đó một cách tường minh.

Thứ tự duyệt được bảo đảm cũng không nhất thiết là thứ tự bất biến mãi mãi. Với danh sách có thể sửa, thêm hoặc xóa phần tử sẽ thay đổi trình tự. Với LinkedHashMap ở chế độ access-order, việc truy cập có thể làm thay đổi thứ tự. Tài liệu API nên nói rõ phạm vi của cam kết.

## 2. Bẫy thứ nhất: biến thứ tự tình cờ thành cam kết API

Xét một phương thức nhận Set và chuyển nó thành List:

~~~java
public List<String> getBookTitles(Set<Book> books) {
    List<String> titles = new ArrayList<>();

    for (Book book : books) {
        titles.add(book.getTitle());
    }

    return titles;
}
~~~

Nếu books là HashSet, danh sách trả về giữ lại trình tự mà iterator của HashSet đã cung cấp trong lần duyệt đó. Việc kết quả có kiểu List không làm thứ tự ấy trở thành thứ tự chèn hay thứ tự sắp xếp. Người gọi có thể bắt đầu dựa vào thứ tự quan sát được, rồi một thay đổi không liên quan trong collection làm thứ tự đổi và gây lỗi hiển thị hoặc kiểm thử.

Một ví dụ khác là tạo danh sách trực tiếp từ HashMap.keySet():

~~~java
List<String> keys = new ArrayList<>(map.keySet());
~~~

Danh sách mới có một thứ tự cụ thể tại thời điểm sao chép, nhưng thứ tự đó chỉ là thứ tự iterator của keySet() tại thời điểm ấy. Nó không tự trở thành một cam kết ổn định của API.

### Cách thiết kế khi cần thứ tự cụ thể

Nếu cần thứ tự chèn, hãy lưu dữ liệu bằng LinkedHashSet hoặc LinkedHashMap và ghi rõ điều đó trong hợp đồng:

~~~java
Set<String> recentlyAdded = new LinkedHashSet<>();
recentlyAdded.add("A");
recentlyAdded.add("B");
recentlyAdded.add("C");

for (String code : recentlyAdded) {
    System.out.println(code); // A, B, C
}
~~~

Nếu cần thứ tự theo tên và ISBN để xử lý trường hợp hai sách trùng tên, hãy sắp xếp bằng Comparator có tiêu chí phụ:

~~~java
List<Book> ordered = new ArrayList<>(books);
ordered.sort(
    Comparator.comparing(Book::getTitle)
              .thenComparing(Book::getIsbn)
);
~~~

Nếu Comparator chỉ so sánh title, hai cuốn cùng tên sẽ được xem là bằng nhau theo thứ tự so sánh. Khi nguồn là collection không có thứ tự, thứ tự tương đối của các cuốn cùng tên có thể vẫn không xác định. Thêm ISBN làm tiêu chí phụ tạo ra thứ tự toàn phần nếu ISBN là duy nhất và ổn định.

Nếu chỉ cần tập hợp không trùng lặp và không cần thứ tự, giữ kiểu Set trong hợp đồng hoặc trả về một collection có tài liệu ghi rõ thứ tự không được bảo đảm. Đừng đổi sang List rồi để người dùng tự suy diễn.

## 3. Bẫy thứ hai: nhầm view không sửa được với snapshot

Từ "read-only" thường bị hiểu thành "dữ liệu cố định". Trong Java, một view không cho phép người gọi sửa qua view vẫn có thể được hỗ trợ bởi collection gốc. Khi collection gốc thay đổi, view cũng thay đổi.

~~~java
List<String> source = new ArrayList<>();
source.add("A");

List<String> readOnlyView =
    Collections.unmodifiableList(source);

source.add("B");

System.out.println(readOnlyView); // [A, B]
~~~

readOnlyView không cho phép gọi add(), remove() hoặc set() thành công qua chính view. Tuy nhiên, source vẫn có thể sửa và thay đổi đó xuất hiện khi đọc view. Đây là unmodifiable view có backing collection, không phải snapshot.

### So sánh các lựa chọn

| Cách tạo | Người gọi có thể sửa qua kết quả? | Thay đổi cấu trúc nguồn có phản ánh vào kết quả? | Ghi chú |
|---|---|---|---|
| Trả trực tiếp source | Có, nếu kiểu và quyền truy cập cho phép | Có | Lộ collection gốc |
| Collections.unmodifiableList(source) | Không | Có | View không sửa được, vẫn gắn với nguồn |
| new ArrayList<>(source) | Có | Không | Bản sao cấu trúc có thể sửa |
| Collections.unmodifiableList(new ArrayList<>(source)) | Không | Không | Bản sao cấu trúc không sửa được qua kết quả |
| List.copyOf(source) | Không | Không | Danh sách không sửa được, có từ Java 10 |

Các bản sao trong bảng đều là bản sao nông (shallow copy): danh sách mới có các tham chiếu đến cùng đối tượng phần tử. Nếu một Book trong nguồn thay đổi tiêu đề, danh sách bản sao vẫn trỏ đến Book đó và người đọc sẽ thấy tiêu đề mới. Snapshot cấu trúc không đồng nghĩa snapshot sâu của toàn bộ đồ thị đối tượng.

### Bản sao cấu trúc không sửa được

Với Java 8, có thể tạo bản sao rồi bọc nó:

~~~java
public List<Book> snapshotBooks(Collection<Book> source) {
    return Collections.unmodifiableList(
        new ArrayList<>(source)
    );
}
~~~

Với Java 10 trở lên, có thể dùng List.copyOf():

~~~java
public List<Book> snapshotBooks(Collection<Book> source) {
    return List.copyOf(source);
}
~~~

List.copyOf() trả về danh sách không sửa được và không phản ánh những thay đổi cấu trúc về sau của collection nguồn. Phương thức này không chấp nhận phần tử null. Cả hai ví dụ đều không sao chép sâu từng Book.

Nếu cần snapshot thực sự bất biến ở cấp nghiệp vụ, hãy dùng phần tử bất biến hoặc sao chép từng giá trị sang kiểu dữ liệu bất biến:

~~~java
public record BookSnapshot(String isbn, String title) {}

public List<BookSnapshot> snapshotBooks(Collection<Book> source) {
    List<BookSnapshot> result = new ArrayList<>();

    for (Book book : source) {
        result.add(
            new BookSnapshot(book.getIsbn(), book.getTitle())
        );
    }

    return List.copyOf(result);
}
~~~

Ví dụ record yêu cầu Java 16 trở lên. Với phiên bản Java cũ hơn, có thể dùng một lớp giá trị final chỉ có trường final và getter. Điểm quan trọng là snapshot giữ các giá trị cần thiết tại thời điểm chụp, thay vì giữ tham chiếu đến đối tượng mutable ban đầu.

## 4. Iterator có thể phản ánh dữ liệu thay đổi theo nhiều cách

Iterator là một giao diện duyệt. Hợp đồng của collection quyết định iterator phản ứng ra sao khi dữ liệu thay đổi. Không có một chính sách chung áp dụng cho mọi collection.

| Chính sách | Ý nghĩa | Ví dụ Java |
|---|---|---|
| Fail-fast | Có thể phát hiện sửa đổi cấu trúc không được phép và ném ConcurrentModificationException | ArrayList, HashMap |
| Snapshot | Duyệt trạng thái được chụp khi tạo iterator | CopyOnWriteArrayList |
| Weakly consistent | Có thể phản ánh một phần thay đổi trong lúc duyệt, không phải snapshot cố định | ConcurrentHashMap |
| View gắn với nguồn | View phản ánh thay đổi của collection hỗ trợ nó; iterator tạo từ view vẫn theo hợp đồng iterator của nguồn | View không sửa được của một List vẫn phản ánh thay đổi từ List gốc |

### Fail-fast không phải snapshot

Iterator của ArrayList và HashMap thường kiểm tra số lần sửa đổi cấu trúc để phát hiện một số thay đổi không được thực hiện qua iterator. Nếu phát hiện, chúng có thể ném ConcurrentModificationException.

Cơ chế fail-fast chỉ mang tính best-effort. Không có bảo đảm rằng mọi sửa đổi đồng thời đều được phát hiện. Không dùng ngoại lệ này làm cơ chế khóa, giao thức đồng bộ hoặc bằng chứng rằng iterator đã đọc một trạng thái nhất quán. Nếu cần kiểm soát truy cập đồng thời, phải dùng đồng bộ phù hợp hoặc collection đồng thời có ngữ nghĩa được xác định rõ.

### Snapshot iterator

CopyOnWriteArrayList tạo iterator dựa trên mảng tại thời điểm iterator được tạo. Những thay đổi cấu trúc xảy ra sau đó không xuất hiện trong lượt duyệt hiện tại. Iterator tiếp tục duyệt snapshot đã nắm giữ và không hỗ trợ remove().

~~~java
CopyOnWriteArrayList<String> names =
    new CopyOnWriteArrayList<>();

names.add("An");
names.add("Bình");

Iterator<String> iterator = names.iterator();
names.add("Chi");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// Iterator hiện tại chỉ thấy An, Bình.

for (String name : names) {
    System.out.println(name);
}
// Lượt duyệt mới thấy An, Bình, Chi.
~~~

Snapshot này là snapshot của mảng tham chiếu. Nếu phần tử là đối tượng mutable, thay đổi trường bên trong một đối tượng vẫn có thể được nhìn thấy qua tham chiếu đó. Các thao tác ghi vào CopyOnWriteArrayList phải tạo bản sao mảng mới, vì vậy cấu trúc này phù hợp với workload đọc nhiều, ghi ít; chi phí ghi có thể đáng kể khi danh sách lớn.

### Weakly consistent iterator

Iterator của ConcurrentHashMap không hoạt động theo kiểu fail-fast thông thường và không đại diện cho một snapshot cố định. Nó có thể phản ánh một số thay đổi xảy ra trong hoặc sau khi iterator được tạo, nhưng người gọi không nên dựa vào việc mọi cập nhật đều xuất hiện trong cùng lượt duyệt.

~~~java
ConcurrentHashMap<String, Integer> scores =
    new ConcurrentHashMap<>();

scores.put("An", 10);
scores.put("Bình", 20);

Iterator<Map.Entry<String, Integer>> iterator =
    scores.entrySet().iterator();

scores.put("Chi", 30);

while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

Ví dụ này không nên được kiểm thử bằng cách bắt buộc iterator phải thấy hoặc phải bỏ qua entry Chi. Hợp đồng weakly consistent cho phép iterator tiếp tục trong lúc có cập nhật, nhưng không hứa một snapshot chính xác tại một thời điểm.

## 5. Sao chép collection đồng thời không tự tạo snapshot nguyên tử

Một lỗi tinh vi là sao chép một collection đang bị nhiều luồng sửa rồi cho rằng kết quả là ảnh chụp nhất quán tại một thời điểm.

~~~java
List<Entry> copy = new ArrayList<>(concurrentSource);
~~~

Lệnh tạo bản sao đọc phần tử qua cơ chế duyệt của source. Nếu source không cung cấp snapshot hoặc khóa đồng bộ, quá trình sao chép có thể quan sát dữ liệu ở những thời điểm khác nhau. Với một collection đồng thời có iterator weakly consistent, bản sao có thể chứa một tập phần tử hợp lệ theo lượt duyệt nhưng không tương ứng chính xác với trạng thái tại một thời điểm duy nhất.

Nếu cần snapshot nguyên tử, phải xác định cơ chế tạo snapshot:

- Giữ cùng một khóa trong suốt thời gian sao chép và trong mọi thao tác ghi liên quan.
- Dùng collection cung cấp snapshot theo hợp đồng, chẳng hạn CopyOnWriteArrayList cho lượt đọc danh sách.
- Tạo phiên bản dữ liệu bất biến mới rồi công bố phiên bản đó theo một cơ chế đồng bộ phù hợp.
- Dùng transaction hoặc API snapshot của hệ thống lưu trữ nếu dữ liệu đến từ database hay dịch vụ bên ngoài.

Không có một cách sao chép tổng quát nào tự biến mọi collection thành snapshot nguyên tử. Tính nguyên tử cần được bảo đảm bởi nguồn dữ liệu hoặc giao thức đồng bộ.

## 6. Thứ tự trong Stream và Spliterator

Khi một collection tạo Stream, thứ tự encounter của stream thường bắt nguồn từ thứ tự duyệt của nguồn. Nếu nguồn không có thứ tự được bảo đảm, không nên tự giả định pipeline có thứ tự nghiệp vụ.

Spliterator có đặc tính ORDERED để biểu thị nguồn có encounter order được xác định. Đặc tính này khác với việc chỉ có thể lặp qua các phần tử. Với stream song song, forEach() không bảo đảm thực hiện hành động theo encounter order. Nếu cần giữ thứ tự quan sát của kết quả, dùng forEachOrdered() hoặc một thao tác terminal phù hợp với yêu cầu.

~~~java
List<String> orderedNames = names.stream()
    .sorted()
    .toList();

orderedNames.forEach(System.out::println);
~~~

toList() trong ví dụ yêu cầu Java 16 trở lên. sorted() tạo encounter order theo thứ tự sắp xếp được chọn, nhưng nếu cần quy tắc cụ thể cho dữ liệu phức tạp, hãy truyền Comparator rõ ràng. Nếu dùng stream từ nguồn unordered, đừng dùng thứ tự đầu ra tình cờ làm hợp đồng.

Khi viết API nhận Stream, hãy mô tả pipeline có phụ thuộc encounter order hay không. Nếu thuật toán chỉ cần xử lý từng phần tử độc lập, không cần áp đặt thứ tự. Nếu thuật toán cần thứ tự, hãy kiểm tra nguồn có ORDERED hoặc chủ động sắp xếp trước khi xử lý.

## 7. Viết hợp đồng API đủ rõ

Một API nên nói rõ ba điều riêng biệt:

1. **Thứ tự:** thứ tự chèn, thứ tự sắp xếp, encounter order của nguồn hay không bảo đảm.
2. **Thời điểm dữ liệu:** kết quả là view trực tiếp, iterator live, snapshot cấu trúc hay snapshot giá trị.
3. **Khả năng sửa:** người gọi có thể thay đổi qua kết quả không; nguồn bên ngoài có thể làm kết quả thay đổi không.

Các câu mô tả sau có ý nghĩa khác nhau:

~~~java
/**
 * Returns books in insertion order.
 * The returned collection is backed by this shelf.
 * Changes to the shelf are visible through the returned view.
 * The caller cannot modify the returned view.
 */
Collection<Book> booksView();

/**
 * Returns an unmodifiable shallow snapshot of the books
 * in their current iteration order.
 * Later structural changes to this shelf are not reflected.
 */
List<Book> booksSnapshot();

/**
 * Returns all books. Iteration order is unspecified.
 */
Set<Book> allBooks();
~~~

Ví dụ đầu mô tả view không sửa được nhưng vẫn gắn với kệ. Ví dụ thứ hai mô tả bản sao cấu trúc không sửa được, giữ thứ tự tại thời điểm sao chép; các Book vẫn là cùng đối tượng nếu chúng mutable. Ví dụ thứ ba nói rõ API không cam kết thứ tự.

Nếu cần thứ tự sắp xếp, tài liệu nên nêu rõ trường và quy tắc xử lý giá trị bằng nhau. Nếu cần snapshot sâu, phải nói rõ những trường nào được sao chép và liệu đối tượng phần tử có bất biến hay không.

## 8. Kiểm thử hợp đồng, không kiểm thử tình cờ

Kiểm thử nên xác nhận chính sách đã công bố. Nếu collection không cam kết thứ tự, đừng viết assertion so sánh với một List có thứ tự cụ thể.

### Collection không có thứ tự

Ví dụ với HashSet, hãy kiểm tra thành viên và kích thước:

~~~java
Set<String> actual = new HashSet<>();
actual.add("An");
actual.add("Bình");
actual.add("Chi");

assertEquals(3, actual.size());
assertEquals(
    Set.of("An", "Bình", "Chi"),
    actual
);
~~~

Set.of() yêu cầu Java 9 trở lên. Với Java 8, có thể tạo expected bằng HashSet rồi so sánh hai Set. Không kiểm thử rằng phần tử đầu tiên luôn là An hoặc phần tử cuối luôn là Chi.

### API cam kết thứ tự

Nếu API cam kết thứ tự chèn, kiểm thử thứ tự cụ thể:

~~~java
LinkedHashSet<String> actual = new LinkedHashSet<>();
actual.add("An");
actual.add("Bình");
actual.add("Chi");

assertEquals(
    List.of("An", "Bình", "Chi"),
    new ArrayList<>(actual)
);
~~~

Nếu API cam kết thứ tự sắp xếp, hãy kiểm thử theo Comparator đã công bố, bao gồm trường hợp hai phần tử có cùng khóa chính.

### Phân biệt view và snapshot

~~~java
List<String> source = new ArrayList<>();
source.add("A");

List<String> view =
    Collections.unmodifiableList(source);
List<String> snapshot =
    Collections.unmodifiableList(new ArrayList<>(source));

source.add("B");

assertEquals(List.of("A", "B"), view);
assertEquals(List.of("A"), snapshot);
assertThrows(
    UnsupportedOperationException.class,
    () -> view.add("C")
);
~~~

Kiểm thử này cho thấy view và snapshot có ngữ nghĩa khác nhau dù cả hai đều không cho phép sửa qua kết quả.

### Kiểm thử snapshot iterator

Với CopyOnWriteArrayList, tạo iterator trước khi thêm phần tử, rồi xác nhận iterator cũ đọc snapshot cũ và iterator mới đọc trạng thái mới. Cũng kiểm tra rằng remove() trên iterator snapshot ném UnsupportedOperationException.

Với ConcurrentHashMap, kiểm thử các cam kết được tài liệu bảo đảm, chẳng hạn iterator tiếp tục hoạt động khi map được cập nhật. Không bắt buộc một cập nhật cụ thể phải xuất hiện trong iterator đang chạy nếu hợp đồng chỉ là weakly consistent.

### Kiểm thử fail-fast

Với ArrayList, có thể kiểm thử tình huống sửa đổi cấu trúc sau khi tạo iterator để xác nhận implementation thường phát hiện bằng ConcurrentModificationException. Tuy nhiên, không viết logic sản phẩm phụ thuộc vào việc ngoại lệ luôn xảy ra. Cơ chế fail-fast là hỗ trợ phát hiện lỗi, không phải bảo đảm đồng bộ.

## 9. Những lỗi thiết kế cần phát hiện khi review

- Trả về List được tạo từ HashSet rồi mô tả nó là danh sách theo thứ tự chèn.
- Tài liệu ghi snapshot nhưng code chỉ gọi Collections.unmodifiableList(source).
- Tài liệu ghi bất biến nhưng chỉ sao chép danh sách, trong khi phần tử bên trong vẫn mutable và API cần snapshot giá trị.
- Dùng ConcurrentModificationException như tín hiệu đồng bộ giữa các luồng.
- Sao chép một collection đồng thời rồi khẳng định kết quả tương ứng với một thời điểm nguyên tử mà không có bảo đảm từ nguồn.
- Dùng LinkedHashMap ở chế độ access-order nhưng mô tả kết quả theo thứ tự chèn.
- Viết unit test phụ thuộc vào thứ tự HashMap hoặc HashSet.
- Dùng parallel stream với forEach() trong khi thứ tự xử lý là yêu cầu nghiệp vụ.
- Dựa vào thứ tự tình cờ trong một phiên bản JDK rồi xem nó là cam kết lâu dài.

## 10. Checklist đánh giá hợp đồng iterator và collection

Trước khi công bố API, hãy tự kiểm tra:

- [ ] Kiểu collection có bảo đảm thứ tự mà tài liệu API hứa không?
- [ ] Thứ tự đó là thứ tự chèn, truy cập, sắp xếp hay encounter order?
- [ ] Nếu hai phần tử bằng nhau theo tiêu chí chính, quy tắc phụ có xác định thứ tự không?
- [ ] Kết quả trả về là collection gốc, view, bản sao cấu trúc hay snapshot giá trị?
- [ ] Thay đổi cấu trúc nguồn sau khi tạo iterator có ảnh hưởng đến lượt duyệt không?
- [ ] Đối tượng phần tử có mutable và được chia sẻ giữa nguồn với snapshot không?
- [ ] Nếu nhiều luồng cùng sửa dữ liệu, cơ chế đồng bộ hoặc snapshot nguyên tử nằm ở đâu?
- [ ] Kiểm thử có xác nhận đúng hợp đồng và tránh phụ thuộc vào thứ tự tình cờ không?
- [ ] Tài liệu có nói rõ iterator là fail-fast, snapshot hay weakly consistent khi cần không?

Một API tốt chỉ hứa những gì collection và iterator thực sự bảo đảm. Khi cần thứ tự hoặc snapshot mạnh hơn, hãy tạo ra chúng bằng một cấu trúc, Comparator, bản sao hoặc giao thức đồng bộ có chủ đích. Việc phân biệt rõ thứ tự, view và snapshot giúp người gọi sử dụng iterator đúng cách và giúp implementation có thể thay đổi mà không làm hỏng những cam kết công khai.

