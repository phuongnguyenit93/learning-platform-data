# So sánh tập hợp khi thứ tự có hoặc không mang ý nghĩa

Khi viết kiểm thử, cần xác định trước điều gì làm cho hai kết quả được xem là bằng nhau. Với một tập hợp phần tử, có trường hợp thứ tự là một phần của kết quả; có trường hợp chỉ cần có cùng phần tử, bất kể thứ tự; và có trường hợp thứ tự không quan trọng nhưng số lần xuất hiện của từng phần tử vẫn phải khớp. Chọn sai kiểu so sánh có thể khiến kiểm thử thất bại dù hành vi đúng hoặc đạt dù kết quả sai.

Trong JUnit Jupiter, `assertEquals` và `assertIterableEquals` thường phù hợp khi thứ tự có ý nghĩa. Khi thứ tự không quan trọng, cần chọn cách so sánh phù hợp với ngữ nghĩa dữ liệu: tập hợp không trùng lặp (set) hay tập hợp có thể chứa phần tử lặp (multiset). Bài này hướng dẫn cách phân biệt các trường hợp đó, viết assertion bằng JUnit và tránh những kiểm tra quá lỏng.

Các ví dụ dùng `List.of` (Java 9 trở lên) và một số cú pháp `var` (Java 10 trở lên). Với dự án Java cũ hơn, thay `List.of` bằng cách tạo danh sách tương thích như `Arrays.asList` và khai báo kiểu biến tường minh.

## 1. Xác định ngữ nghĩa trước khi chọn assertion

Một `Collection` trong Java không tự nói cho người viết kiểm thử biết thứ tự có quan trọng hay không. Điều đó phụ thuộc vào hợp đồng của hành vi đang kiểm tra.

Ví dụ:

- Kết quả tìm kiếm được sắp xếp theo điểm liên quan: thứ tự là quan trọng.
- Các vai trò người dùng được trả về dưới dạng danh sách nhưng hợp đồng chỉ yêu cầu đúng các vai trò: thứ tự có thể không quan trọng.
- Hóa đơn có các dòng sản phẩm: thứ tự có thể không quan trọng, nhưng hai dòng cùng mã hàng vẫn có thể là hai dòng riêng.
- Danh sách bước xử lý hoặc lịch sử sự kiện: thứ tự thường là một phần của ý nghĩa.

Trước khi viết assertion, hãy trả lời:

1. Kết quả có phải là một chuỗi có thứ tự không?
2. Phần tử trùng lặp có hợp lệ không?
3. Nếu có phần tử trùng lặp, số lần xuất hiện có quan trọng không?
4. Hai phần tử được xem là giống nhau theo `equals`, theo một khóa nghiệp vụ hay theo một tiêu chí khác?

Ba ngữ nghĩa phổ biến được phân biệt như sau:

| Ngữ nghĩa | Thứ tự | Phần tử lặp | Ví dụ |
|---|---|---|---|
| Chuỗi (sequence) | Có ý nghĩa | Có thể có | Các bước trong quy trình, kết quả đã sắp xếp. |
| Tập hợp (set) | Không có ý nghĩa | Không tính số lần lặp; mỗi phần tử chỉ có một lần | Tập quyền, tập mã tính năng đang bật. |
| Đa tập (multiset/bag) | Không có ý nghĩa | Có ý nghĩa | Danh sách mặt hàng, kết quả truy vấn có thể lặp. |

Đừng chọn assertion chỉ dựa vào kiểu khai báo `List`, `Set` hay `Collection`. Hãy dựa vào hợp đồng của phương thức và ý nghĩa nghiệp vụ.

## 2. Khi thứ tự có ý nghĩa: so sánh theo vị trí

Nếu kết quả phải xuất hiện theo đúng thứ tự, kiểm thử cần xác nhận cả phần tử và vị trí của chúng. Ví dụ, một phương thức trả về ba bước tiếp theo của quy trình phải giữ đúng trình tự xử lý.

### Dùng `assertEquals` với List

`List.equals` so sánh hai danh sách theo thứ tự: chúng phải có cùng kích thước và các phần tử ở từng vị trí phải bằng nhau. Vì vậy, JUnit `assertEquals` phù hợp khi expected và actual đều là `List`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class WorkflowTest {
    @Test
    void returnsStepsInExecutionOrder() {
        var expected = List.of("validate", "reserve", "charge", "dispatch");
        var actual = workflow.nextSteps();

        assertEquals(expected, actual);
    }
}
```

Nếu actual trả về `validate`, `charge`, `reserve`, `dispatch`, kiểm thử thất bại dù có đủ bốn phần tử. Đây là kết quả đúng khi thứ tự phản ánh luồng nghiệp vụ.

### Dùng `assertIterableEquals`

`assertIterableEquals(expected, actual)` so sánh các phần tử của hai `Iterable` theo thứ tự lặp. Nó hữu ích khi hai kết quả không cùng kiểu collection, chẳng hạn expected là `List` còn actual là một `Iterable` được tạo lười:

```java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class RecentEventsTest {
    @Test
    void returnsEventsFromOldestToNewest() {
        var expected = List.of("created", "paid", "shipped");
        Iterable<String> actual = eventLog.eventsFor("ORDER-42");

        assertIterableEquals(expected, actual);
    }
}
```

`assertIterableEquals` vẫn có tính thứ tự. Nó không phải cách so sánh bỏ qua thứ tự chỉ vì kiểu tham số là `Iterable`.

### Mảng cũng có thứ tự

Với mảng, dùng `assertArrayEquals(expected, actual)`. Assertion này so sánh phần tử theo vị trí:

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import org.junit.jupiter.api.Test;

class PriorityTest {
    @Test
    void returnsPrioritiesInDescendingOrder() {
        int[] expected = {100, 80, 50};
        int[] actual = priorityService.topPriorities();

        assertArrayEquals(expected, actual);
    }
}
```

Không chuyển kết quả thành `Set` hoặc sắp xếp lại trước khi so sánh nếu thứ tự chính là điều cần kiểm tra.

## 3. Khi thứ tự không có ý nghĩa và phần tử không lặp: so sánh Set

Nếu hợp đồng chỉ yêu cầu mỗi phần tử xuất hiện hoặc không xuất hiện, hãy so sánh theo ngữ nghĩa tập hợp. Ví dụ, một người dùng có các quyền `READ`, `WRITE` và `EXPORT`; thứ tự trả về không ảnh hưởng quyền nào được cấp.

JUnit không có assertion tích hợp chuyên biệt mang tên “equals ignoring order” cho mọi collection. Với ngữ nghĩa set, có thể chuyển hai phía thành `Set` rồi dùng `assertEquals`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class UserPermissionsTest {
    @Test
    void returnsTheGrantedPermissionsRegardlessOfOrder() {
        Set<String> expected = Set.of("READ", "WRITE", "EXPORT");
        List<String> actual = permissionService.permissionsFor("user-17");

        assertEquals(expected, new HashSet<>(actual));
    }
}
```

`Set.equals` không phụ thuộc thứ tự. `HashSet` cũng loại bỏ phần tử trùng lặp. Điều này đúng nếu hợp đồng nói mỗi quyền chỉ cần có hoặc không có, và số lần xuất hiện không có ý nghĩa.

### Cẩn thận khi dùng Set để kiểm tra List

Chuyển `List` thành `Set` làm mất thông tin về số lần xuất hiện. Ví dụ:

```java
var expected = List.of("READ", "WRITE");
var actual = List.of("READ", "READ", "WRITE");
```

Hai phía tạo ra cùng một tập hợp `{READ, WRITE}`. Nếu kết quả thực tế không được phép chứa quyền trùng lặp, phép so sánh Set có thể che giấu lỗi. Trong trường hợp đó, cần kiểm tra cả điều kiện không trùng lặp, hoặc dùng cách so sánh đa tập để số lần xuất hiện được bảo toàn.

Nếu đầu ra bắt buộc là một `Set` theo hợp đồng, hãy so sánh trực tiếp hai Set. Nếu đầu ra là List nhưng muốn kiểm tra tập giá trị duy nhất, hãy cân nhắc thêm assertion riêng xác nhận không có phần tử lặp để kiểm thử thể hiện đầy đủ yêu cầu.

Ví dụ, nếu API vẫn trả về `List` nhưng hợp đồng yêu cầu mỗi quyền chỉ xuất hiện một lần, có thể kiểm tra cả tính duy nhất và thành viên:

```java
Set<String> actualUnique = new HashSet<>(actual);
assertEquals(actual.size(), actualUnique.size());
assertEquals(expected, actualUnique);
```

Assertion đầu tiên phát hiện bản sao; assertion thứ hai xác nhận tập quyền.

## 4. Khi thứ tự không quan trọng nhưng số lần lặp quan trọng: so sánh Multiset

Nhiều kết quả là một tập hợp không có thứ tự nhưng cho phép cùng một giá trị xuất hiện nhiều lần. Ví dụ, hóa đơn có thể có hai dòng hàng cùng mã sản phẩm nhưng khác giá hoặc thuộc tính; kết quả truy vấn cũng có thể chứa các bản ghi có cùng giá trị khóa hiển thị.

Với ngữ nghĩa này, so sánh `Set` là sai vì nó loại bỏ số lần lặp. Cần so sánh cả phần tử lẫn tần suất xuất hiện.

### Dùng AssertJ `containsExactlyInAnyOrder`

Nếu dự án đã sử dụng AssertJ, `containsExactlyInAnyOrder` là một lựa chọn dễ đọc. Nó bỏ qua thứ tự nhưng vẫn yêu cầu đúng các phần tử và đúng số lần xuất hiện:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class InvoiceLinesTest {
    @Test
    void returnsAllInvoiceLinesRegardlessOfOrder() {
        List<String> expected = List.of("SKU-A", "SKU-A", "SKU-B");
        List<String> actual = invoice.lines().stream()
            .map(InvoiceLine::sku)
            .collect(Collectors.toList());

        assertThat(actual).containsExactlyInAnyOrderElementsOf(expected);
    }
}
```

Tên API trong AssertJ có thể được dùng theo hai dạng: `containsExactlyInAnyOrder(...)` với các phần tử truyền trực tiếp, hoặc `containsExactlyInAnyOrderElementsOf(expected)` với một iterable có sẵn. Cả hai đều kiểm tra số lượng phần tử và số lần lặp, đồng thời không yêu cầu thứ tự.

JUnit Jupiter và AssertJ là hai thư viện khác nhau. `@Test` đến từ Jupiter; `assertThat` đến từ AssertJ. Dự án cần có dependency AssertJ trong test scope để dùng ví dụ này.

### Dùng Hamcrest `containsInAnyOrder`

Nếu dự án dùng Hamcrest, matcher `containsInAnyOrder` cũng kiểm tra phần tử không theo thứ tự nhưng vẫn xét số lần xuất hiện:

```java
import static org.hamcrest.MatcherAssert.assertThat;
import static org.hamcrest.Matchers.containsInAnyOrder;

import java.util.List;
import org.junit.jupiter.api.Test;

class SearchTagsTest {
    @Test
    void returnsTheExpectedTagsRegardlessOfOrder() {
        List<String> expected = List.of("java", "testing", "java");
        List<String> actual = search.tagsFor("TDD");

        assertThat(actual, containsInAnyOrder("java", "testing", "java"));
    }
}
```

Matcher sẽ thất bại nếu actual chỉ có một phần tử `java` hoặc có thêm phần tử khác. Như với AssertJ, cần dependency Hamcrest phù hợp trong test scope.

### Dùng JUnit thuần bằng bản đồ tần suất

Nếu không muốn thêm thư viện assertion, có thể đếm số lần mỗi phần tử xuất hiện rồi so sánh hai bản đồ. Cách này thể hiện rõ ngữ nghĩa multiset:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class CollectionAssertionsTest {
    private static <T> Map<T, Long> frequencies(Iterable<T> values) {
        Map<T, Long> counts = new HashMap<>();
        for (T value : values) {
            counts.merge(value, 1L, Long::sum);
        }
        return counts;
    }

    @Test
    void comparesElementsAndTheirCountsWithoutConsideringOrder() {
        var expected = List.of("SKU-A", "SKU-A", "SKU-B");
        var actual = List.of("SKU-B", "SKU-A", "SKU-A");

        assertEquals(frequencies(expected), frequencies(actual));
    }
}
```

`Map.equals` không phụ thuộc thứ tự các entry, nên hai bản đồ tần suất bằng nhau khi mỗi phần tử có cùng số lần xuất hiện. Ví dụ này dùng `equals` và `hashCode` của phần tử làm tiêu chí nhận diện. Các phần tử nên có equality ổn định trong suốt thời gian đếm; value object bất biến thường phù hợp.

## 5. Các assertion dễ dùng sai

### `containsAll` không kiểm tra số lần xuất hiện

`containsAll` chỉ kiểm tra mọi phần tử được yêu cầu có nằm trong collection hay không. Nó không bảo đảm actual không có phần tử thừa và không kiểm tra số lần lặp:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

var expected = List.of("A", "A", "B");
var actual = List.of("A", "B", "B");

// Cả hai phép kiểm tra đều true dù tần suất A và B khác nhau.
assertTrue(actual.containsAll(expected));
assertTrue(expected.containsAll(actual));
```

Ngay cả khi thêm `assertEquals(expected.size(), actual.size())`, ví dụ trên vẫn đạt vì cả hai danh sách có ba phần tử. Hãy dùng so sánh multiset nếu số lần xuất hiện có ý nghĩa.

### So sánh Set có thể che giấu phần tử lặp

Chuyển actual sang `HashSet` sẽ loại bỏ bản sao. Chỉ làm điều này khi hợp đồng thật sự mang ngữ nghĩa set hoặc khi kiểm tra riêng rằng không có phần tử trùng lặp.

### Sắp xếp để so sánh có thể thay đổi dữ liệu và ngữ nghĩa

Một cách khác là sao chép hai collection, sắp xếp rồi dùng `assertEquals`. Cách này giữ lại số lần xuất hiện nhưng cần một comparator có thứ tự toàn phần và phù hợp với tiêu chí bằng nhau của bài toán.

Giả sử `expected` và `actual` là hai collection có phần tử cùng kiểu và kiểu phần tử hỗ trợ thứ tự tự nhiên:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Comparator;

var expectedSorted = new ArrayList<>(expected);
var actualSorted = new ArrayList<>(actual);

expectedSorted.sort(Comparator.naturalOrder());
actualSorted.sort(Comparator.naturalOrder());

assertEquals(expectedSorted, actualSorted);
```

Chỉ dùng cách này khi phần tử có thứ tự so sánh phù hợp. Không sắp xếp trực tiếp collection do hệ thống trả về vì có thể làm thay đổi trạng thái được chia sẻ hoặc gây lỗi với collection bất biến. Nếu comparator xem hai phần tử là tương đương dù `equals` phân biệt chúng, kết quả so sánh sau sắp xếp có thể không phản ánh đúng hợp đồng mong đợi. Với multiset tổng quát, bản đồ tần suất hoặc assertion chuyên dụng thường diễn đạt ý định rõ hơn.

### `Set` và `Map` có quy tắc equals riêng

Theo hợp đồng Java, `Set.equals` so sánh thành viên mà không quan tâm thứ tự. `Map.equals` so sánh các ánh xạ khóa–giá trị, cũng không phụ thuộc thứ tự lặp entry. Ngay cả `LinkedHashSet` và `LinkedHashMap`, dù duy trì thứ tự lặp, phương thức `equals` kế thừa vẫn theo ngữ nghĩa của Set hoặc Map và không xác nhận thứ tự lặp.

Nếu thứ tự lặp của `LinkedHashSet` hoặc `LinkedHashMap` là một phần của hợp đồng, hãy chuyển các phần tử hoặc entry thành List rồi so sánh theo thứ tự:

```java
var expectedKeys = List.of("first", "second", "third");
var actualKeys = new ArrayList<>(orderedMap.keySet());

assertEquals(expectedKeys, actualKeys);
```

## 6. So sánh theo khóa nghiệp vụ hoặc quy tắc tùy chỉnh

Đôi khi hai đối tượng được xem là giống nhau theo một khóa nghiệp vụ, không phải toàn bộ thuộc tính. Ví dụ, kết quả API trả về các đối tượng `ProductView` nhưng kiểm thử chỉ cần xác nhận tập mã SKU.

Có thể chiếu đối tượng thành khóa rồi so sánh theo ngữ nghĩa thích hợp:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashSet;
import java.util.Set;
import java.util.stream.Collectors;

Set<String> expectedSkus = Set.of("SKU-1", "SKU-2");
Set<String> actualSkus = actualProducts.stream()
    .map(ProductView::sku)
    .collect(Collectors.toCollection(HashSet::new));

assertEquals(expectedSkus, actualSkus);
```

Ví dụ này cố ý kiểm tra tập SKU duy nhất. Nếu số sản phẩm có cùng SKU quan trọng, hãy giữ kết quả chiếu dưới dạng List và dùng so sánh multiset. Nếu yêu cầu là so sánh cả tên, giá và trạng thái, đừng chỉ chiếu SKU vì assertion khi đó bỏ sót các thuộc tính quan trọng.

Với quy tắc so sánh tùy chỉnh như không phân biệt chữ hoa/chữ thường, hãy mã hóa quy tắc đó một cách rõ ràng. Ví dụ, nếu hợp đồng coi `"Admin"` và `"admin"` là cùng một vai trò, có thể chuẩn hóa bằng `toLowerCase(Locale.ROOT)` trước khi đếm. Chỉ chuẩn hóa khi nghiệp vụ quy định như vậy; không tự bỏ dấu, khoảng trắng hoặc phân biệt hoa thường theo giả định cá nhân.

Khi dùng `Locale.ROOT`, thêm `import java.util.Locale;` vào lớp kiểm thử hoặc lớp trợ giúp.

## 7. Bảng chọn assertion

| Yêu cầu | Cách kiểm tra phù hợp | Điều cần lưu ý |
|---|---|---|
| Đúng phần tử, đúng thứ tự | JUnit `assertEquals` với List hoặc `assertIterableEquals` | Thứ tự lặp phải là một phần của hợp đồng. |
| Mảng đúng thứ tự | JUnit `assertArrayEquals` | So sánh theo vị trí. |
| Cùng thành viên, không xét thứ tự, không tính phần tử lặp | So sánh `Set` bằng `assertEquals` | Việc chuyển sang Set loại bỏ bản sao. |
| Cùng phần tử và cùng số lần lặp, không xét thứ tự | AssertJ `containsExactlyInAnyOrderElementsOf`, Hamcrest `containsInAnyOrder` hoặc so sánh bản đồ tần suất | Bảo toàn multiplicity. |
| Cùng thứ tự lặp của Map/Set có duy trì thứ tự | Chuyển `entrySet()` hoặc `keySet()` thành List rồi so sánh | `Map.equals` và `Set.equals` không xét thứ tự lặp. |
| Cùng khóa nghiệp vụ | Chiếu đối tượng thành khóa rồi so sánh theo set hoặc multiset phù hợp | Đảm bảo không bỏ sót thuộc tính mà yêu cầu cần kiểm tra. |

## 8. Nguyên tắc viết assertion rõ ràng

- Đặt tên kiểm thử thể hiện ý nghĩa của thứ tự, ví dụ `returnsEventsChronologically` hoặc `returnsPermissionsRegardlessOfOrder`.
- Viết expected từ yêu cầu hoặc dữ liệu chuẩn đã xác nhận, không lấy actual làm expected.
- Kiểm tra phần tử lặp khi nghiệp vụ có thể tạo bản sao hợp lệ.
- Tránh assertion rộng như `containsAll` nếu cần xác nhận tập kết quả chính xác.
- Không thay đổi collection actual trong quá trình assertion; nếu cần sắp xếp, tạo bản sao trước.
- Khi dùng thư viện assertion bên ngoài, thống nhất quy ước trong dự án và tránh trộn nhiều phong cách không cần thiết.
- Nếu collection lớn, cân nhắc chi phí tạo bản sao, sắp xếp hoặc đếm tần suất; nhưng không đánh đổi tính đúng của kiểm thử để lấy tốc độ không đáng kể.
- Với phần tử là đối tượng miền, xác định rõ equality theo `equals`, ID hay khóa nghiệp vụ và bảo đảm tiêu chí đó ổn định.

## 9. Bài tập thực hành

Một dịch vụ trả về các dòng sản phẩm trong đơn hàng. Hợp đồng quy định thứ tự các dòng không quan trọng, nhưng mỗi dòng hàng phải xuất hiện đúng số lần; hai dòng cùng SKU vẫn có thể là hai dòng riêng.

Hãy thực hiện:

1. Viết một kiểm thử JUnit cho expected `[A, A, B]` và actual `[B, A, A]`; kiểm thử phải đạt.
2. Thay actual thành `[A, B, B]`; kiểm thử phải thất bại dù kích thước và tập SKU đều giống nhau.
3. Thử chuyển cả hai phía thành `Set` và giải thích vì sao phép kiểm tra này bỏ sót lỗi tần suất.
4. Viết lại bằng AssertJ `containsExactlyInAnyOrderElementsOf` hoặc hàm đếm tần suất với JUnit thuần.
5. Thêm một tình huống khác: danh sách bước giao hàng phải theo đúng thứ tự. Dùng `assertEquals` hoặc `assertIterableEquals` và xác nhận việc đảo hai bước làm kiểm thử thất bại.

Sau khi hoàn thành, hãy ghi rõ mỗi kiểm thử đang xác nhận sequence, set hay multiset. Câu trả lời cần giải thích vì sao số lần xuất hiện có hoặc không có ý nghĩa trong từng hợp đồng.

## Kết luận

Chọn assertion theo ngữ nghĩa của kết quả: sequence cần so sánh theo thứ tự, set cần so sánh thành viên không trùng lặp, còn multiset cần so sánh cả số lần xuất hiện nhưng bỏ qua thứ tự. Trong JUnit Jupiter, `assertEquals` với List và `assertIterableEquals` phù hợp cho chuỗi có thứ tự; Set equality phù hợp khi bản sao không có ý nghĩa; với multiset, dùng AssertJ, Hamcrest hoặc bản đồ tần suất. Xác định rõ quy tắc bằng nhau trước khi viết kiểm thử sẽ giúp assertion phát hiện đúng lỗi và bảo vệ hợp đồng nghiệp vụ.
