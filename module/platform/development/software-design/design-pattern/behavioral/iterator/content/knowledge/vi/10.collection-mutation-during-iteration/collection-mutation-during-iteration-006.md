# Lựa chọn removeIf() hoặc thu thập phần tử rồi cập nhật sau

Khi cần loại bỏ phần tử khỏi một collection, cách thực hiện ảnh hưởng trực tiếp đến tính đúng đắn của lượt duyệt. Nếu gọi remove() trên collection trong khi một iterator của chính collection đó vẫn đang hoạt động, iterator có thể mất hiệu lực và ném ConcurrentModificationException. Java cung cấp hai cách xử lý phổ biến: dùng removeIf() để lọc và xóa theo một điều kiện, hoặc duyệt trước để thu thập những phần tử cần thay đổi rồi cập nhật collection sau khi lượt duyệt kết thúc.

Với điều kiện xóa đơn giản và collection hỗ trợ sửa đổi, removeIf() thường là cách ngắn gọn, dễ đọc. Cách thu thập rồi cập nhật phù hợp khi cần dùng thông tin từ toàn bộ lượt duyệt, thực hiện nhiều bước quyết định, ghi nhận báo cáo trước khi xóa hoặc cập nhật một cấu trúc khác sau khi đã duyệt xong.

## Vì sao không nên sửa cấu trúc trực tiếp trong vòng lặp?

Một iterator thường giữ trạng thái về vị trí duyệt và có thể ghi nhận phiên bản cấu trúc của collection tại thời điểm tạo. Với các collection fail-fast như ArrayList, HashSet và HashMap, việc thêm hoặc xóa phần tử trực tiếp qua collection trong lúc iterator đang hoạt động có thể khiến lần thao tác tiếp theo của iterator ném ConcurrentModificationException.

Ví dụ sau có lỗi thiết kế:

~~~java
List<String> files = new ArrayList<>(Arrays.asList(
    "report.tmp", "summary.txt", "cache.tmp"
));

for (String file : files) {
    if (file.endsWith(".tmp")) {
        files.remove(file); // Thay đổi cấu trúc ngoài iterator
    }
}
~~~

Vòng lặp for-each sử dụng iterator ở bên dưới. Khi files.remove(file) thay đổi cấu trúc danh sách, iterator vẫn giữ trạng thái cũ. Lần gọi hasNext() hoặc next() tiếp theo có thể phát hiện thay đổi và ném ConcurrentModificationException.

Không nên dựa vào việc một lần chạy cụ thể có ném ngoại lệ hay không. Cơ chế fail-fast chỉ là phát hiện lỗi theo kiểu best-effort, không phải bảo đảm đồng bộ. Mục tiêu là dùng một cách cập nhật phù hợp với hợp đồng của collection và iterator.

## Cách 1: dùng removeIf() cho điều kiện lọc trực tiếp

removeIf(Predicate<? super E> filter) là phương thức của Collection từ Java 8. Phương thức duyệt collection, kiểm tra từng phần tử bằng predicate và xóa các phần tử mà predicate trả về true. Kết quả là boolean cho biết collection có bị thay đổi hay không.

~~~java
List<String> files = new ArrayList<>(Arrays.asList(
    "report.tmp", "summary.txt", "cache.tmp", "readme.md"
));

boolean changed = files.removeIf(file -> file.endsWith(".tmp"));

System.out.println(changed); // true
System.out.println(files);   // [summary.txt, readme.md]
~~~

Mã thể hiện trực tiếp ý định: giữ lại các file không có phần mở rộng .tmp. Người gọi không phải tự quản lý iterator, chỉ số hay thao tác xóa từng phần tử.

removeIf() phù hợp khi:

- Điều kiện xóa có thể biểu diễn rõ ràng bằng một Predicate.
- Collection được phép sửa đổi.
- Không cần xử lý thêm từng phần tử bị xóa trước hoặc sau khi xóa.
- Không cần giữ vị trí cụ thể của từng phần tử bị loại.

Predicate nên tập trung vào việc đánh giá phần tử và tránh tự sửa cấu trúc collection đang được lọc. Ví dụ, không gọi files.remove(...) hoặc files.add(...) bên trong predicate của files.removeIf(...). Việc đó tạo ra một thay đổi lồng nhau trong cùng collection và có thể làm hỏng lượt duyệt hoặc gây ngoại lệ.

### Lọc đối tượng theo thuộc tính

Giả sử ứng dụng quản lý các phiên làm việc và cần xóa những phiên đã hết hạn:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

final class Session {
    private final String id;
    private final Instant expiresAt;

    Session(String id, Instant expiresAt) {
        this.id = id;
        this.expiresAt = expiresAt;
    }

    String id() {
        return id;
    }

    Instant expiresAt() {
        return expiresAt;
    }
}

Instant now = Instant.now();
List<Session> sessions = new ArrayList<>(loadSessions());

boolean removed = sessions.removeIf(
    session -> !session.expiresAt().isAfter(now)
);
~~~

Mốc now được lấy một lần trước khi lọc để mọi phần tử được so sánh với cùng một thời điểm. Nếu gọi Instant.now() riêng cho từng phần tử, ranh giới thời gian có thể thay đổi giữa các lần đánh giá và khiến kết quả khó lặp lại trong kiểm thử.

removeIf() trả false nếu không có phần tử nào bị xóa, true nếu collection thay đổi. Predicate null sẽ gây NullPointerException. Nếu collection không hỗ trợ xóa, thao tác có thể ném UnsupportedOperationException.

## Dùng removeIf() với Map qua entrySet()

Map không triển khai Collection, nhưng entrySet() cung cấp một Set<Map.Entry<K, V>> gắn với map. Vì vậy, có thể dùng removeIf() để xóa ánh xạ dựa trên cả khóa và giá trị:

~~~java
Map<String, Integer> stock = new HashMap<>();
stock.put("SP-01", 12);
stock.put("SP-02", 0);
stock.put("SP-03", 5);

boolean changed = stock.entrySet().removeIf(
    entry -> Integer.valueOf(0).equals(entry.getValue())
);

System.out.println(changed); // true
System.out.println(stock);   // SP-02 đã bị loại bỏ
~~~

entrySet() thích hợp khi điều kiện phụ thuộc vào cả khóa và giá trị. Nếu chỉ cần xóa theo khóa, có thể dùng keySet().removeIf(...). Nếu chỉ cần kiểm tra giá trị, values().removeIf(...) cũng có thể xóa ánh xạ chứa lần xuất hiện giá trị được chọn.

Các view keySet(), values() và entrySet() liên kết với map gốc. Xóa phần tử khỏi view sẽ xóa ánh xạ tương ứng khỏi map. Hãy chọn view diễn đạt đúng dữ liệu cần kiểm tra để tránh phải tra cứu lại khóa hoặc làm mất thông tin quan hệ giữa khóa và giá trị.

## Cách 2: thu thập trước, cập nhật sau

Đôi khi không nên xóa ngay khi phát hiện phần tử cần loại bỏ. Ứng dụng có thể cần:

- Ghi lại danh sách phần tử bị loại để tạo báo cáo hoặc audit.
- Tính toán dựa trên toàn bộ collection trước khi quyết định cập nhật.
- Thu thập khóa hoặc định danh để cập nhật một map hay một nguồn dữ liệu khác.
- Chạy nhiều bước kiểm tra mà trong đó việc xóa sớm sẽ làm thay đổi dữ liệu cần dùng ở các bước sau.

Khi đó, hãy tách thành hai pha:

1. Duyệt collection và thu thập thông tin cần thiết vào một collection phụ.
2. Kết thúc lượt duyệt, sau đó mới thực hiện các thao tác cập nhật.

Ví dụ với Map, cần xóa các phiên hết hạn nhưng đồng thời ghi lại ID để gửi vào báo cáo:

~~~java
Map<String, Instant> sessions = loadSessionExpiry();
Instant cutoff = Instant.now();
List<String> expiredIds = new ArrayList<>();

// Pha 1: chỉ đọc map và thu thập khóa cần xóa.
for (Map.Entry<String, Instant> entry : sessions.entrySet()) {
    if (!entry.getValue().isAfter(cutoff)) {
        expiredIds.add(entry.getKey());
    }
}

// Pha 2: lượt duyệt đã kết thúc, lúc này mới cập nhật map.
for (String id : expiredIds) {
    sessions.remove(id);
}

writeExpirationReport(expiredIds);
~~~

Trong pha đầu, iterator của entrySet() không bị vô hiệu vì map không bị thay đổi cấu trúc. Pha hai bắt đầu sau khi vòng lặp kết thúc, nên không còn iterator đó đang duyệt. Danh sách expiredIds cũng có thể được dùng cho báo cáo hoặc bước xử lý tiếp theo.

Nếu ứng dụng chỉ cần xóa theo một predicate đơn giản và không cần lưu thông tin phụ, removeIf() thường ít mã hơn. Nếu cần dữ liệu đã thu thập cho nhiều mục đích, cách hai pha làm rõ thứ tự xử lý.

## Thu thập phần tử của List: lưu giá trị hay lưu chỉ số?

Với List, có hai cách thu thập thường gặp. Lựa chọn phụ thuộc vào việc phần tử có định nghĩa equals() theo giá trị hay không và ứng dụng muốn xóa mọi phần tử bằng nhau hay chỉ xóa những vị trí cụ thể.

### Thu thập giá trị rồi dùng removeAll()

~~~java
List<String> names = new ArrayList<>(Arrays.asList(
    "An", "Binh", "An", "Chi"
));
List<String> rejected = new ArrayList<>();

for (String name : names) {
    if (name.equals("An")) {
        rejected.add(name);
    }
}

names.removeAll(rejected);

System.out.println(names); // [Binh, Chi]
~~~

removeAll() xóa mọi phần tử trong danh sách đích mà equals() bằng một phần tử trong collection truyền vào. Trong ví dụ, cả hai lần xuất hiện của "An" đều bị xóa. Điều này phù hợp nếu điều kiện nghiệp vụ muốn loại tất cả phần tử có giá trị bằng nhau.

Tuy nhiên, removeAll() không biểu diễn việc xóa đúng một lần xuất hiện theo định danh. Nếu hai đối tượng khác nhau nhưng equals() trả true, cả hai có thể bị loại. Nếu cần xóa đúng các vị trí đã đánh dấu, hãy thu thập chỉ số.

### Thu thập chỉ số rồi xóa từ cuối về đầu

Với ArrayList, xóa một phần tử làm các phần tử phía sau dịch sang trái. Nếu lưu các chỉ số cần xóa rồi xóa theo thứ tự tăng dần, các chỉ số phía sau sẽ thay đổi và có thể trỏ nhầm phần tử.

Giải pháp là thu thập chỉ số theo thứ tự duyệt, sau đó xóa từ chỉ số lớn nhất về nhỏ nhất:

~~~java
List<String> values = new ArrayList<>(Arrays.asList(
    "keep-1", "drop-A", "keep-2", "drop-B", "keep-3"
));
List<Integer> indexesToRemove = new ArrayList<>();

// Pha 1: xác định vị trí cần xóa.
for (int i = 0; i < values.size(); i++) {
    if (values.get(i).startsWith("drop-")) {
        indexesToRemove.add(i);
    }
}

// Pha 2: xóa từ cuối về đầu để các chỉ số còn lại không đổi.
for (int i = indexesToRemove.size() - 1; i >= 0; i--) {
    values.remove((int) indexesToRemove.get(i));
}

System.out.println(values); // [keep-1, keep-2, keep-3]
~~~

Khi xóa phần tử ở chỉ số lớn, các phần tử có chỉ số nhỏ hơn vẫn giữ nguyên vị trí. Vì thế, danh sách chỉ số được thu thập ở pha đầu vẫn chính xác trong pha hai. Cách này hữu ích khi vị trí là điều quan trọng hoặc cần lưu audit theo chỉ số ban đầu.

Đổi lại, mỗi lần ArrayList.remove(index) ở giữa danh sách có thể phải dịch chuyển nhiều phần tử. Xóa nhiều chỉ số có thể tốn O(n²) trong trường hợp xấu nhất. Nếu chỉ lọc theo điều kiện, removeIf() thường là lựa chọn tốt hơn và cho phép implementation tối ưu việc nén mảng.

## So sánh hai cách

| Tiêu chí | removeIf() | Thu thập rồi cập nhật |
|---|---|---|
| Số pha | Một thao tác lọc | Hai pha rõ ràng |
| Mã nguồn | Ngắn, tập trung vào predicate | Dài hơn, có collection phụ |
| Phù hợp nhất | Điều kiện xóa trực tiếp | Cần audit, nhiều bước hoặc nhiều loại cập nhật |
| Giữ thông tin phần tử bị xóa | Predicate không tự lưu kết quả | Có thể giữ giá trị, khóa, chỉ số hoặc bản ghi |
| Xóa theo vị trí cụ thể | Không trực tiếp | Có thể thu thập chỉ số |
| Rủi ro equals() | Không cần collection phụ để đối chiếu | removeAll() dựa vào equals() |
| Bộ nhớ phụ | Thường ít | Cần lưu thông tin cần cập nhật |
| Collection không hỗ trợ xóa | Có thể ném UnsupportedOperationException | Pha cập nhật vẫn không thể xóa nếu collection không hỗ trợ |

Quyết định thực tế:

- Chọn **removeIf()** khi predicate đơn giản, thao tác xóa là mục tiêu chính và collection có thể sửa đổi.
- Chọn **thu thập rồi cập nhật** khi cần ghi nhận phần tử, xử lý nhiều bước, xóa theo chỉ số hoặc cập nhật nhiều cấu trúc sau khi duyệt.
- Chọn **Iterator.remove()** hoặc **ListIterator.remove()** khi thuật toán cần xóa ngay phần tử vừa trả về và tiếp tục duyệt từ trạng thái iterator hiện tại.
- Chọn tạo collection mới khi cần giữ nguyên collection nguồn hoặc muốn tạo kết quả lọc độc lập.

## Collection không cho phép sửa đổi

Không phải collection nào cũng hỗ trợ xóa. Một số ví dụ:

- List.of(...) trả về danh sách không thể sửa đổi.
- Collections.unmodifiableList(...) trả về view không cho phép thay đổi qua view đó.
- Arrays.asList(...) có kích thước cố định: có thể thay thế phần tử bằng set(), nhưng không thể thêm hoặc xóa phần tử.

Gọi removeIf(), removeAll() hoặc iterator.remove() trên collection không hỗ trợ xóa có thể ném UnsupportedOperationException. Nếu cần kết quả có thể chỉnh sửa, hãy tạo bản sao:

~~~java
List<String> source = List.of(
    "report.tmp", "summary.txt", "cache.tmp"
);

List<String> editable = new ArrayList<>(source);
editable.removeIf(name -> name.endsWith(".tmp"));

System.out.println(source);   // Nguồn không đổi
System.out.println(editable); // [summary.txt]
~~~

Thu thập phần tử rồi cập nhật sau không tự làm collection trở nên có thể sửa đổi. Pha cập nhật vẫn cần một collection hỗ trợ thao tác xóa, hoặc cần tạo một collection kết quả mới.

## Lỗi predicate và tính nguyên tử

removeIf() không phải một transaction có rollback. Hợp đồng Collection không đảm bảo rằng toàn bộ thao tác sẽ được hoàn tác nếu predicate ném ngoại lệ. Cách một implementation thực hiện lọc có thể khác nhau; không nên dựa vào việc collection chắc chắn giữ nguyên hoặc chắc chắn đã xóa một phần khi có lỗi.

Nếu predicate có thể thất bại, hãy giữ nó thuần và dễ dự đoán. Tránh gọi dịch vụ bên ngoài, ghi dữ liệu hoặc thay đổi trạng thái nghiệp vụ trong predicate. Nếu cần hoàn tất mọi bước trước khi xóa, hãy thu thập các quyết định trước, kiểm tra kết quả, rồi mới cập nhật.

Ví dụ:

~~~java
List<Order> orders = loadOrders();
List<Order> toArchive = new ArrayList<>();

// Đánh giá và thu thập trước.
for (Order order : orders) {
    if (archivePolicy.shouldArchive(order)) {
        toArchive.add(order);
    }
}

// Có thể kiểm tra, ghi log hoặc xác nhận số lượng trước khi cập nhật.
validateArchiveBatch(toArchive);

// Chỉ cập nhật sau khi pha quyết định hoàn tất.
orders.removeAll(toArchive);
~~~

Nếu validateArchiveBatch() thất bại, danh sách orders chưa bị thay đổi. Tuy nhiên, nếu removeAll() thất bại trong lúc cập nhật, Collection cũng không cung cấp bảo đảm rollback chung cho mọi implementation. Khi yêu cầu nghiệp vụ cần tính nguyên tử, hãy dùng transaction hoặc tạo bản sao rồi thay thế dữ liệu bằng một thao tác commit phù hợp.

## Thay đổi đồng thời từ nhiều luồng

Tách thành hai pha giúp tránh việc chính iterator của ta bị vô hiệu bởi thay đổi do cùng vòng lặp tạo ra. Nó không đảm bảo an toàn nếu một luồng khác thay đổi collection giữa lúc thu thập và lúc cập nhật.

Ví dụ, khi duyệt map để thu thập ID phiên hết hạn, một luồng khác có thể gia hạn phiên trước khi pha xóa bắt đầu. Nếu chỉ lưu ID rồi gọi map.remove(id), ứng dụng có thể xóa phiên mới vừa được cập nhật.

Với ConcurrentMap, có thể thu thập cả khóa và giá trị đã quan sát, rồi dùng remove(key, expectedValue) để chỉ xóa nếu ánh xạ vẫn có giá trị như lúc quan sát:

~~~java
ConcurrentMap<String, Instant> sessions = loadConcurrentSessions();
Instant cutoff = Instant.now();
List<Map.Entry<String, Instant>> expired = new ArrayList<>();

for (Map.Entry<String, Instant> entry : sessions.entrySet()) {
    if (!entry.getValue().isAfter(cutoff)) {
        expired.add(new AbstractMap.SimpleImmutableEntry<>(
            entry.getKey(), entry.getValue()
        ));
    }
}

for (Map.Entry<String, Instant> candidate : expired) {
    sessions.remove(candidate.getKey(), candidate.getValue());
}
~~~

remove(key, value) chỉ xóa nếu khóa hiện vẫn ánh xạ đến giá trị mong đợi. Nếu phiên đã được gia hạn và giá trị thay đổi, thao tác trả false và giữ lại ánh xạ mới. Đây là cập nhật có điều kiện hữu ích cho ConcurrentMap; nó không biến toàn bộ quy trình nhiều bước thành một transaction.

Iterator của một số collection đồng thời có tính weakly consistent, nghĩa là có thể quan sát một phần thay đổi trong lúc duyệt mà không ném ConcurrentModificationException. Điều đó không đồng nghĩa iterator là snapshot hoặc toàn bộ quyết định xóa dựa trên một thời điểm nhất quán. Khi cần nhất quán mạnh, hãy dùng khóa, transaction hoặc snapshot được tạo theo cơ chế phù hợp.

## Kiểm thử hai cách cập nhật

Kiểm thử cần xác nhận kết quả cuối, trường hợp không có phần tử phù hợp, collection không sửa được và cách thu thập theo chỉ số:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class CollectionMutationTest {
    @Test
    void removeIfLoaiBoTatCaPhanTuThoaDieuKien() {
        List<String> values = new ArrayList<>(Arrays.asList(
            "keep", "drop-A", "drop-B", "keep-too"
        ));

        boolean changed = values.removeIf(value -> value.startsWith("drop-"));

        assertTrue(changed);
        assertEquals(Arrays.asList("keep", "keep-too"), values);
    }

    @Test
    void removeIfTraFalseNeuKhongCoPhanTuCanXoa() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));

        boolean changed = values.removeIf(value -> value.startsWith("drop-"));

        assertFalse(changed);
        assertEquals(Arrays.asList("A", "B"), values);
    }

    @Test
    void thuThapChiSoVaXoaTuCuoiVeDau() {
        List<String> values = new ArrayList<>(Arrays.asList(
            "drop-1", "keep-1", "drop-2", "keep-2"
        ));
        List<Integer> indexes = new ArrayList<>();

        for (int i = 0; i < values.size(); i++) {
            if (values.get(i).startsWith("drop-")) {
                indexes.add(i);
            }
        }

        for (int i = indexes.size() - 1; i >= 0; i--) {
            values.remove((int) indexes.get(i));
        }

        assertEquals(Arrays.asList("keep-1", "keep-2"), values);
    }

    @Test
    void removeIfKhongDuocHoTroTrenDanhSachBatBien() {
        List<String> values = List.of("A", "B");

        assertThrows(
            UnsupportedOperationException.class,
            () -> values.removeIf(value -> value.equals("A"))
        );
    }
}
~~~

Kiểm thử removeIf() nên bao gồm cả trường hợp có phần tử bị xóa và trường hợp predicate không khớp phần tử nào. Với cách thu thập chỉ số, cần kiểm tra rằng xóa từ cuối về đầu giữ đúng các phần tử còn lại. Nếu nghiệp vụ dùng removeAll(), bổ sung kiểm thử cho các đối tượng có equals() giống nhau để xác nhận có muốn xóa mọi lần xuất hiện hay không.

## Nguyên tắc áp dụng

- Dùng removeIf() khi điều kiện xóa rõ ràng và collection hỗ trợ sửa đổi.
- Không sửa cấu trúc collection bên trong predicate của removeIf().
- Thu thập trước rồi cập nhật sau khi cần audit, nhiều bước quyết định, khóa/định danh hoặc chỉ số cụ thể.
- Nhớ rằng removeAll() dựa trên equals(); xóa theo chỉ số cần xử lý dịch chuyển vị trí, thường theo thứ tự giảm dần.
- Collection không thể sửa đổi cần được sao chép sang collection có thể sửa hoặc tạo kết quả mới.
- Hai pha không tạo ra transaction và không tự bảo vệ trước thay đổi đồng thời; dùng đồng bộ hoặc thao tác có điều kiện khi cần.
- Nếu chỉ cần xóa phần tử vừa được iterator trả về, dùng iterator.remove() hoặc ListIterator.remove() theo đúng hợp đồng.

removeIf() và cách thu thập rồi cập nhật đều giúp tránh sửa cấu trúc collection qua một đường đi không phù hợp trong lúc duyệt. Chọn cách nào dựa trên thông tin cần giữ lại và số bước nghiệp vụ: lọc trực tiếp thì dùng removeIf(); cần quyết định hoặc phối hợp nhiều cập nhật thì tách thành hai pha.
