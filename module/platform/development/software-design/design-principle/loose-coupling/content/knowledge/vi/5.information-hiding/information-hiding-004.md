# Ngăn bên sử dụng phụ thuộc thuật toán hoặc cấu trúc lưu trữ

Một thành phần nghiệp vụ thường cần một khả năng như tính giá, tìm sản phẩm, giữ chỗ hoặc lưu đơn hàng. Nó không nhất thiết cần biết khả năng đó được thực hiện bằng thuật toán nào hay dữ liệu được lưu bằng cấu trúc nào. Nếu bên sử dụng phải hiểu cách sắp xếp danh sách, cách tra cứu trong `HashMap`, câu lệnh SQL hoặc cách tổ chức bảng để gọi một chức năng, chi tiết nội bộ đã trở thành một phần của hợp đồng cộng tác.

**Information hiding (che giấu thông tin)** là nguyên tắc thiết kế trong đó một module giữ kín các quyết định thiết kế có khả năng thay đổi và chỉ công bố giao diện cần thiết để các phần khác sử dụng. Các quyết định đó có thể là thuật toán, cấu trúc dữ liệu, cách lưu trữ, thư viện, quy tắc tối ưu hoặc cách xử lý lỗi nội bộ. Bên sử dụng dựa vào ý nghĩa của thao tác và cam kết của hợp đồng, nhờ đó những thay đổi bên trong ít gây tác động dây chuyền.

Trong thiết kế liên kết lỏng, che giấu thông tin giúp giữ hợp đồng cộng tác rõ ràng trong khi cho phép thay đổi triển khai. Sau bài học này, bạn có thể:

- Nhận diện khi thuật toán hoặc cấu trúc lưu trữ nội bộ bị lộ cho bên sử dụng.
- Phân biệt information hiding với encapsulation và abstraction.
- Thiết kế hợp đồng thể hiện ý nghĩa nghiệp vụ thay vì chi tiết triển khai.
- Thay thuật toán hoặc cấu trúc lưu trữ mà không buộc bên sử dụng thay đổi.
- Kiểm thử hợp đồng để bảo đảm việc che giấu chi tiết không làm mất hành vi cần thiết.

## 1. Vì sao cần che giấu thuật toán và cấu trúc lưu trữ?

Giả sử một ứng dụng bán vé cần kiểm tra còn chỗ hay không. Bên gọi chỉ cần biết liệu có thể giữ số chỗ yêu cầu hay không. Nhưng nếu API yêu cầu bên gọi tự đọc danh sách ghế, sắp xếp theo khu vực, lọc ghế đã khóa và chọn một ghế phù hợp, thì thuật toán phân bổ đã bị đẩy ra ngoài thành phần sở hữu nó.

Tương tự, nếu bên gọi truy cập trực tiếp một `Map` dùng để lưu trạng thái ghế, cấu trúc lưu trữ nội bộ đã bị công khai. Việc chuyển từ `HashMap` sang cơ sở dữ liệu hoặc từ một thuật toán chọn ghế sang thuật toán khác sẽ ảnh hưởng đến những nơi sử dụng.

```mermaid
flowchart LR
    Caller[Bên sử dụng] -->|biết cách sắp xếp và chọn ghế| Algorithm[Thuật toán phân bổ]
    Caller -->|đọc Map trực tiếp| Store[Cấu trúc lưu trữ]
    Algorithm --> Store
```

Khi chi tiết bị lộ, bên sử dụng phải thay đổi cùng với quyết định nội bộ. Khi chi tiết được che giấu sau một hợp đồng, bên sử dụng chỉ cần biết thao tác có ý nghĩa gì và kết quả được cam kết ra sao.

## 2. Information hiding là gì?

Information hiding là cách tổ chức module để mỗi module che giấu các quyết định thiết kế có thể thay đổi, đồng thời cung cấp một giao diện nhỏ và có ý nghĩa cho các module khác. Nguyên tắc này gắn với ý tưởng thiết kế module của David Parnas: cấu trúc module nên được lựa chọn quanh những quyết định thiết kế cần được bảo vệ khỏi phần còn lại của hệ thống.

Ví dụ, một module lưu trữ có thể quyết định:

- Dùng `HashMap`, cây tìm kiếm, tệp hay cơ sở dữ liệu quan hệ.
- Tổ chức chỉ mục và cách truy vấn dữ liệu.
- Dùng cache hay truy cập nguồn dữ liệu mỗi lần.
- Mã hóa dữ liệu hoặc phân trang kết quả như thế nào.

Một module nghiệp vụ có thể quyết định:

- Dùng thuật toán chọn ghế theo thứ tự ưu tiên nào.
- Cách tính chiết khấu theo nhóm khách hàng.
- Cách phân bổ tồn kho khi nhiều yêu cầu cạnh tranh.
- Cách xác định thứ tự xử lý các tác vụ.

Bên sử dụng nên phụ thuộc vào hợp đồng như `reserveSeats(request)` hoặc `calculatePrice(order)`, thay vì tự thực hiện các quyết định trên. Hợp đồng công bố điều bên ngoài cần biết: dữ liệu đầu vào, kết quả, lỗi, điều kiện và tác dụng phụ quan trọng.

Che giấu thông tin không có nghĩa là giữ bí mật mọi thứ. Các bên cần biết đủ ngữ nghĩa để sử dụng đúng chức năng. Ví dụ, bên gọi `reserveSeats` cần biết kết quả có thể là thành công, hết chỗ hoặc yêu cầu không hợp lệ; nó không cần biết ghế được chọn bằng cách duyệt danh sách hay truy vấn chỉ mục.

## 3. Phân biệt information hiding, encapsulation và abstraction

Ba khái niệm có liên quan nhưng nhấn mạnh những điều khác nhau:

| Khái niệm | Trọng tâm | Ví dụ |
|---|---|---|
| Encapsulation (đóng gói) | Gom dữ liệu và hành vi, kiểm soát quyền truy cập vào trạng thái | Trường `seats` là private; thay đổi trạng thái qua phương thức của đối tượng |
| Information hiding (che giấu thông tin) | Bảo vệ quyết định thiết kế có khả năng thay đổi khỏi các module khác | Bên gọi không biết dữ liệu ghế lưu trong `Map` hay cơ sở dữ liệu |
| Abstraction (trừu tượng hóa) | Công bố mô hình hoặc hợp đồng thể hiện điều bên sử dụng cần | `SeatReservation.reserve(request)` diễn tả khả năng giữ chỗ |

Encapsulation là một cơ chế thường dùng để thực hiện information hiding, nhưng chỉ đặt trường ở chế độ `private` chưa đủ. Nếu một phương thức công khai trả về chính `Map` nội bộ, hoặc API yêu cầu bên gọi hiểu cách mã hóa trạng thái, quyết định bên trong vẫn bị lộ.

Abstraction tạo ra ngôn ngữ chung cho bên sử dụng. Abstraction tốt giúp che giấu thông tin bằng cách biểu diễn hành vi ổn định, thay vì sao chép tên gọi của thuật toán hoặc thư viện cụ thể.

## 4. Ví dụ rò rỉ thuật toán: bên gọi tự chọn ghế

Một API kém che giấu thông tin có thể cung cấp danh sách ghế và yêu cầu bên gọi quyết định ghế nào phù hợp:

```java
class SeatService {
    List<Seat> allSeatsFor(String showId) { ... }
    void markReserved(String showId, String seatId) { ... }
}

class CheckoutService {
    private final SeatService seats;

    void buy(String showId) {
        List<Seat> available = seats.allSeatsFor(showId).stream()
            .filter(Seat::isAvailable)
            .sorted(Comparator.comparing(Seat::row)
                .thenComparing(Seat::number))
            .toList();

        Seat selected = available.get(0);
        seats.markReserved(showId, selected.id());
    }
}
```

`CheckoutService` biết cách tìm ghế trống, thứ tự ưu tiên và cách đánh dấu ghế. Nếu chính sách đổi sang ưu tiên ghế gần lối đi hoặc chọn nhóm ghế liền nhau, lớp checkout cũng phải sửa. Nếu nhiều bên sử dụng cùng một logic, thuật toán có thể bị sao chép và dần cho kết quả không nhất quán.

Có thể chuyển quyết định chọn và giữ ghế vào module sở hữu khả năng đó:

```java
record SeatRequest(String showId, int quantity, SeatPreference preference) {}

record SeatReservationResult(List<String> seatIds) {}

interface SeatReservation {
    SeatReservationResult reserve(SeatRequest request);
}

class CheckoutService {
    private final SeatReservation reservation;

    CheckoutService(SeatReservation reservation) {
        this.reservation = reservation;
    }

    void buy(String showId) {
        SeatRequest request = new SeatRequest(
            showId,
            1,
            SeatPreference.ANY_AVAILABLE
        );
        reservation.reserve(request);
    }
}
```

`CheckoutService` mô tả nhu cầu giữ chỗ. Module triển khai `SeatReservation` chịu trách nhiệm tìm ghế, áp dụng chính sách lựa chọn và giữ chỗ theo cách bảo đảm nhất quán. Khi thuật toán thay đổi, bên checkout không cần biết cách chọn ghế mới, miễn là hợp đồng và ngữ nghĩa kết quả được giữ.

## 5. Ví dụ rò rỉ cấu trúc lưu trữ: bên gọi truy cập Map

Một thiết kế có thể đóng gói dữ liệu chưa đầy đủ:

```java
class SeatInventory {
    private final Map<String, SeatState> seats = new HashMap<>();

    Map<String, SeatState> getSeats() {
        return seats;
    }
}

class SeatReport {
    int availableCount(SeatInventory inventory) {
        return (int) inventory.getSeats().values().stream()
            .filter(state -> state == SeatState.AVAILABLE)
            .count();
    }
}
```

Trường `seats` là private, nhưng phương thức `getSeats()` trả về cấu trúc nội bộ. Bên gọi biết dữ liệu được tổ chức thành `Map`, hiểu enum trạng thái và có thể vô tình sửa map. Nếu chuyển sang cơ sở dữ liệu, cache hoặc cấu trúc phân vùng, các bên gọi phải thay đổi.

Một hợp đồng có ý nghĩa hơn chỉ công bố thao tác cần thiết:

```java
interface SeatInventory {
    int countAvailable(String showId);
    boolean isAvailable(String showId, String seatId);
}

class SeatReport {
    private final SeatInventory inventory;

    SeatReport(SeatInventory inventory) {
        this.inventory = inventory;
    }

    int availableCount(String showId) {
        return inventory.countAvailable(showId);
    }
}
```

Một implementation có thể dùng `HashMap` trong bộ nhớ:

```java
final class InMemorySeatInventory implements SeatInventory {
    private final Map<String, SeatState> seats = new HashMap<>();

    public int countAvailable(String showId) {
        // Tìm và đếm trong cấu trúc nội bộ.
        return ...;
    }

    public boolean isAvailable(String showId, String seatId) {
        return seats.get(key(showId, seatId)) == SeatState.AVAILABLE;
    }
}
```

Implementation khác có thể truy vấn cơ sở dữ liệu:

```java
final class SqlSeatInventory implements SeatInventory {
    private final DataSource dataSource;

    public int countAvailable(String showId) {
        // Thực hiện truy vấn COUNT trong cơ sở dữ liệu.
        return ...;
    }

    public boolean isAvailable(String showId, String seatId) {
        // Truy vấn trạng thái theo showId và seatId.
        return ...;
    }
}
```

`SeatReport` chỉ biết `SeatInventory`. Ở composition root, ứng dụng quyết định dùng `InMemorySeatInventory` hay `SqlSeatInventory` và cung cấp qua dependency injection. Việc thay cấu trúc lưu trữ không làm thay đổi logic báo cáo nếu hợp đồng vẫn đáp ứng cùng ngữ nghĩa.

## 6. Hợp đồng phải mô tả điều bên sử dụng thực sự cần

Che giấu thuật toán và cấu trúc lưu trữ không có nghĩa là tạo một interface chung chung rồi để mọi quyết định mơ hồ. Hợp đồng cần đủ rõ để bên sử dụng biết cách dùng đúng và để implementation có thể được thay thế an toàn.

Với thao tác giữ chỗ, hợp đồng nên làm rõ:

- `quantity` phải lớn hơn 0.
- `preference` biểu diễn các lựa chọn được hỗ trợ, không phải tên thuật toán nội bộ.
- Kết quả chứa đúng số lượng mã ghế đã giữ thành công.
- Nếu không đủ chỗ, thao tác trả về lỗi nghiệp vụ ổn định như `SeatsUnavailableException`.
- Nếu thao tác giữ chỗ là nguyên tử, hợp đồng cần nói rõ hoặc mô tả cách xử lý trường hợp chỉ giữ được một phần.
- Thời hạn giữ chỗ và cách giải phóng có thể cần được công bố nếu bên sử dụng phải phối hợp với bước thanh toán.

Hợp đồng không cần nói “sắp xếp bằng quicksort”, “tra cứu bằng HashMap” hay “lưu trong bảng `seat_inventory`”. Những chi tiết đó thuộc implementation.

| Nên công bố | Nên giữ nội bộ |
|---|---|
| Ý nghĩa thao tác và điều kiện đầu vào | Thuật toán tìm kiếm hoặc sắp xếp cụ thể |
| Kết quả và các lỗi nghiệp vụ có thể xử lý | Cấu trúc map, cây, heap hoặc chỉ mục |
| Cam kết về tính nguyên tử, thứ tự hoặc nhất quán nếu có | Câu lệnh SQL, tên bảng và cách phân vùng |
| Quy tắc thời hạn hoặc tác dụng phụ ảnh hưởng bên sử dụng | Cache, chiến lược retry nội bộ và tối ưu hiệu năng |
| Hạn chế sử dụng có ý nghĩa với caller | Chi tiết thư viện và framework triển khai |

Nếu một chi tiết nội bộ ảnh hưởng đến quyết định của caller, có thể cần công bố một cam kết ở mức khái niệm. Ví dụ, caller cần biết kết quả có thể không theo thứ tự yêu cầu; nhưng không cần biết thứ tự đó được tạo bởi cấu trúc dữ liệu nào.

## 7. Che giấu thuật toán nhưng vẫn giữ ngữ nghĩa

Một lỗi thường gặp là thay thuật toán mà vô tình thay đổi hành vi quan sát được. Ví dụ, thuật toán cũ chọn ghế theo thứ tự hàng và số ghế; thuật toán mới chọn ghế ngẫu nhiên. Nếu hợp đồng đã cam kết ưu tiên ghế gần nhau hoặc theo thứ tự cụ thể, thay thuật toán sẽ vi phạm hợp đồng dù chữ ký không đổi.

Trước khi thay thuật toán, hãy phân loại điều gì là:

- **Cam kết công khai:** caller có quyền dựa vào, ví dụ ưu tiên ghế liền nhau nếu đã được mô tả.
- **Quyết định nội bộ:** implementation được tự do thay đổi, ví dụ dùng heap thay cho sort toàn bộ danh sách.
- **Đặc tính không được cam kết:** có thể thay đổi mà không vi phạm hợp đồng, ví dụ thứ tự kết quả nếu hợp đồng nói rõ kết quả không có thứ tự.

Nếu caller cần một lựa chọn cụ thể, hãy biểu diễn nhu cầu đó bằng khái niệm nghiệp vụ như `SeatPreference.NEAR_AISLE`. Đừng yêu cầu caller tự sắp xếp dữ liệu hoặc truyền tên thuật toán như `BEST_FIT_V2`, vì cách đó kéo quyết định triển khai trở lại phía sử dụng.

## 8. Dấu hiệu thuật toán hoặc lưu trữ đang bị lộ

Khi xem xét một API hoặc module, hãy chú ý:

- Chữ ký công khai chứa kiểu của thư viện lưu trữ như `EntityManager`, `ResultSet`, `DocumentSnapshot` hoặc kiểu phản hồi riêng của SDK.
- Bên sử dụng tự lọc, sắp xếp, phân trang hoặc chọn phần tử từ dữ liệu thô vì module sở hữu dữ liệu không cung cấp thao tác có ý nghĩa.
- API trả về `Map`, `Set`, cây hoặc danh sách mutable vốn là cấu trúc nội bộ.
- Caller phải biết tên bảng, tên cột, khóa cache hoặc định dạng serialization.
- Nhiều caller cùng cài đặt một thuật toán hoặc cùng hiểu cách dữ liệu được lưu.
- Kiểm thử của caller phải dựng cấu trúc nội bộ hoặc mock các lời gọi SQL để sử dụng một thao tác nghiệp vụ đơn giản.
- Việc đổi thuật toán hoặc cơ sở dữ liệu khiến nhiều module không liên quan phải sửa.

Không phải cứ xuất hiện một collection là rò rỉ thông tin. Trả về `List<ProductSummary>` có thể là hợp đồng hợp lý nếu caller cần danh sách sản phẩm theo ý nghĩa nghiệp vụ. Rủi ro nằm ở việc để lộ biểu diễn nội bộ mà caller không cần biết hoặc cho phép caller dựa vào các chi tiết không được cam kết.

## 9. Cách tổ chức ranh giới để che giấu thông tin

Một quy trình thực tế để thiết kế hoặc cải thiện module:

1. **Tìm quyết định dễ thay đổi.** Liệt kê thuật toán, cấu trúc dữ liệu, công nghệ lưu trữ, thư viện và cách tối ưu có thể thay đổi.
2. **Xác định module sở hữu quyết định.** Đặt dữ liệu và hành vi liên quan cùng nơi để module đó chịu trách nhiệm bảo vệ tính nhất quán.
3. **Xác định nhu cầu của caller.** Caller cần thực hiện hành động nào, cần đầu vào và kết quả nào, có cần biết lỗi hoặc tác dụng phụ gì?
4. **Thiết kế hợp đồng theo ngữ nghĩa.** Dùng tên thao tác và kiểu dữ liệu thuộc ngôn ngữ nghiệp vụ; tránh tên gắn với cấu trúc lưu trữ hoặc thuật toán.
5. **Giữ chi tiết trong implementation.** Dùng trường private, adapter, repository hoặc module nội bộ; không trả đối tượng mutable hay kiểu SDK ra ngoài nếu không cần.
6. **Cung cấp implementation từ điểm lắp ghép.** Dùng dependency injection để caller phụ thuộc vào hợp đồng, còn ứng dụng chọn implementation cụ thể.
7. **Kiểm thử hợp đồng.** Xác minh mọi implementation đáp ứng cùng cam kết và caller không dựa vào chi tiết nội bộ.
8. **Thử thay implementation.** Thay cấu trúc lưu trữ hoặc thuật toán trong môi trường kiểm thử; quan sát module nào cần thay đổi và kiểm thử nào phải cập nhật.

## 10. Kiểm thử để bảo vệ thông tin được che giấu

Kiểm thử nên xác minh hành vi quan sát được qua hợp đồng, không xác minh thuật toán hoặc cấu trúc lưu trữ nếu chúng là chi tiết nội bộ.

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
|---|---|---|
| Unit test của thuật toán | Quy tắc lựa chọn đáp ứng yêu cầu nghiệp vụ | Thuật toán giữ chỗ ưu tiên ghế liền nhau khi preference yêu cầu |
| Contract test | Implementation đáp ứng cùng hợp đồng | Cả `InMemorySeatInventory` và `SqlSeatInventory` trả số ghế trống đúng |
| Unit test của caller | Caller sử dụng hợp đồng đúng | `CheckoutService` gửi đúng `SeatRequest` và xử lý kết quả hết chỗ |
| Integration test | Adapter hoặc repository phối hợp đúng với hạ tầng | `SqlSeatInventory` truy vấn và cập nhật trạng thái trong cơ sở dữ liệu thử nghiệm |
| End-to-end test | Luồng người dùng vẫn đúng | Người dùng chọn suất chiếu và giữ được số ghế theo yêu cầu |

Nếu hai implementation cùng tuân thủ hợp đồng, có thể chạy chung một bộ contract test trên cả hai. Cách này giúp phát hiện trường hợp một implementation vô tình phụ thuộc vào hành vi riêng mà hợp đồng không cam kết.

Tránh kiểm thử caller bằng cách xác minh nó gọi `HashMap.get()` hoặc phát ra câu SQL cụ thể. Những kiểm thử đó khóa caller vào implementation. Kiểm thử chi tiết thuật toán hoặc truy vấn có thể tồn tại trong module sở hữu nó; caller nên được kiểm thử qua kết quả và lỗi của hợp đồng.

## 11. Khi nào không nên che giấu thêm?

Che giấu thông tin không đồng nghĩa với thêm nhiều lớp hoặc interface cho mọi thứ. Một abstraction mới có chi phí: thêm cấu hình, kiểu dữ liệu, chuyển đổi, tài liệu và điểm cần kiểm thử. Nếu quyết định ổn định, chỉ có một cách triển khai và không tạo coupling đáng kể, việc thêm lớp gián tiếp có thể không đem lại lợi ích.

Hãy tránh:

- Tạo interface chỉ để có interface dù không có ranh giới thay đổi hay nhu cầu thay thế.
- Che giấu quy tắc nghiệp vụ khiến caller không thể dự đoán kết quả cần thiết.
- Trả về một kết quả quá chung như `Object` hoặc `Map<String, Object>` để “giấu” kiểu, khiến hợp đồng khó hiểu.
- Tạo repository tổng quát đến mức không thể diễn tả các thao tác nghiệp vụ cần thiết.
- Đưa mọi thứ vào một facade duy nhất, khiến nó trở thành điểm phụ thuộc rộng và khó thay đổi.

Mục tiêu là che giấu **quyết định nội bộ**, đồng thời công bố **cam kết cần thiết**. Caller cần hiểu điều gì được bảo đảm, nhưng không cần biết module thực hiện điều đó bằng cách nào.

## 12. Tình huống áp dụng: đổi từ lưu trữ trong bộ nhớ sang cơ sở dữ liệu

Một ứng dụng ban đầu lưu cấu hình giá sản phẩm trong `HashMap`. Sau này, do cần nhiều instance ứng dụng và dữ liệu bền vững, nhóm chuyển sang cơ sở dữ liệu quan hệ.

Nếu các module truy cập map trực tiếp, họ có thể đang dựa vào cách tạo khóa, cách xử lý giá trị thiếu và cách cập nhật dữ liệu. Khi chuyển sang SQL, các module này phải thay đổi cùng với cấu trúc lưu trữ.

Nếu ứng dụng cung cấp hợp đồng `PriceCatalog` với các thao tác như `findPrice(productId)` và `updatePrice(productId, price)`, implementation có thể chuyển từ `InMemoryPriceCatalog` sang `SqlPriceCatalog`. Caller vẫn làm việc với `Money` và `ProductId`, không cần biết tên bảng, câu truy vấn hoặc cache.

Việc chuyển đổi vẫn cần kiểm tra các cam kết quan trọng: giá trị thiếu được xử lý như thế nào, cập nhật có nhất quán không, đơn vị tiền tệ có được giữ không và dữ liệu có được đọc mới nhất theo yêu cầu không. Nếu implementation mới không đáp ứng cùng ngữ nghĩa, hợp đồng hoặc chính sách cần được điều chỉnh có chủ đích.

```mermaid
flowchart LR
    Pricing[PricingService] --> Contract[PriceCatalog]
    Memory[InMemoryPriceCatalog<br/>HashMap] -. triển khai .-> Contract
    SQL[SqlPriceCatalog<br/>Database] -. triển khai .-> Contract
```

Ví dụ này cho thấy cấu trúc lưu trữ có thể thay đổi độc lập khi caller chỉ phụ thuộc vào khả năng tra cứu và cập nhật giá được công bố qua hợp đồng.

## Ghi nhớ

Information hiding bảo vệ các quyết định thiết kế dễ thay đổi, như thuật toán và cấu trúc lưu trữ, khỏi các module không cần biết chúng. Caller nên sử dụng hợp đồng thể hiện ý nghĩa nghiệp vụ; module sở hữu khả năng giữ quyền kiểm soát thuật toán, dữ liệu và cách triển khai. Encapsulation giúp kiểm soát truy cập, abstraction cung cấp ngôn ngữ cộng tác, còn dependency injection cho phép chọn implementation tại điểm lắp ghép. Hợp đồng cần mô tả rõ đầu vào, kết quả, lỗi và cam kết quan trọng. Khi thay thuật toán hoặc lưu trữ, hãy kiểm thử qua ranh giới để xác nhận hành vi được giữ mà caller không phải phụ thuộc vào chi tiết nội bộ.
