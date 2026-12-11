# Tách dịch vụ nhưng vẫn dùng chung dữ liệu và lịch phát hành

Một hệ thống có thể được chia thành nhiều dịch vụ, mỗi dịch vụ có mã nguồn, tiến trình và nhóm phụ trách riêng, nhưng vẫn khó thay đổi độc lập. Điều này thường xảy ra khi các dịch vụ cùng đọc và ghi trực tiếp một cơ sở dữ liệu, đồng thời phải phát hành theo một lịch chung. Ranh giới triển khai đã được tách ra, còn ranh giới dữ liệu và vận hành vẫn dính chặt với nhau.

Trong **thiết kế thành phần liên kết lỏng**, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai mà vẫn giữ hợp đồng cộng tác rõ ràng. Vì vậy, cần đánh giá mức độ độc lập qua quyền sở hữu dữ liệu, cách các thành phần giao tiếp và khả năng phát hành riêng, thay vì chỉ đếm số dịch vụ hoặc số kho mã nguồn.

## Dấu hiệu của sự tách dịch vụ chưa trọn vẹn

Giả sử một hệ thống bán hàng có `Order Service` xử lý đơn hàng và `Inventory Service` quản lý tồn kho. Hai dịch vụ chạy thành hai ứng dụng riêng, nhưng cùng truy cập các bảng trong một cơ sở dữ liệu:

- `Order Service` đọc trực tiếp bảng `inventory` để kiểm tra số lượng hàng.
- `Inventory Service` cập nhật bảng `orders` để đánh dấu đơn đã giữ hàng.
- Một nhóm thay đổi tên cột hoặc quy tắc dữ liệu phải báo cho nhóm còn lại trước khi triển khai.
- Quy trình phát hành yêu cầu dừng cả hai dịch vụ, chạy chung một đợt migration hoặc kiểm thử toàn hệ thống mới được phép đưa phiên bản lên môi trường thật.

Đây là các dấu hiệu cho thấy mã nguồn đã chia nhỏ nhưng quyền sở hữu dữ liệu và nhịp phát hành vẫn dùng chung. Một thay đổi nội bộ của dịch vụ này có thể làm hỏng dịch vụ kia mà không cần thay đổi hợp đồng giao tiếp được công bố.

## Vì sao cơ sở dữ liệu dùng chung tạo ra phụ thuộc chặt?

Khi nhiều dịch vụ cùng thao tác trên một lược đồ dữ liệu, lược đồ đó trở thành một hợp đồng ngầm. Người viết truy vấn phải biết tên bảng, tên cột, quan hệ, quy tắc null, trạng thái và ý nghĩa nghiệp vụ do dịch vụ khác quản lý. Những chi tiết này thường không được phiên bản hóa hoặc kiểm soát như một API.

| Dạng phụ thuộc | Ví dụ | Hệ quả |
| --- | --- | --- |
| Phụ thuộc lược đồ | `Order Service` giả định cột `inventory.available` luôn tồn tại | Đổi cấu trúc bảng có thể làm dịch vụ khác lỗi khi chạy |
| Phụ thuộc quy tắc nghiệp vụ | Hai dịch vụ tự diễn giải trạng thái `RESERVED` theo cách khác nhau | Dữ liệu hợp lệ với dịch vụ này có thể sai với dịch vụ kia |
| Phụ thuộc giao dịch | Một luồng nghiệp vụ cần cập nhật bảng của cả hai dịch vụ trong cùng transaction | Khó tách quyền sở hữu và khó xử lý khi một dịch vụ gặp sự cố |
| Phụ thuộc phát hành | Migration chỉ an toàn khi tất cả dịch vụ được nâng cấp cùng lúc | Nhóm phải phối hợp lịch, kiểm thử và rollback |

Lịch phát hành chung làm vấn đề nghiêm trọng hơn. Nếu dịch vụ A chỉ hoạt động với phiên bản cơ sở dữ liệu mới, còn dịch vụ B chỉ hoạt động với cấu trúc cũ, đội ngũ phải triển khai chúng theo một thứ tự chính xác hoặc trong cùng một cửa sổ bảo trì. Khi đó, hai dịch vụ vẫn có chung một ràng buộc vòng đời.

## Minh họa: đổi cấu trúc tồn kho

Ban đầu, cả hai dịch vụ cùng truy cập bảng tồn kho. `Order Service` truy vấn trực tiếp số lượng có thể bán; `Inventory Service` chịu trách nhiệm cập nhật số lượng sau khi nhập, giữ hoặc hoàn hàng.

```mermaid
flowchart TD
    O[Order Service] --> DB[(Cơ sở dữ liệu dùng chung)]
    I[Inventory Service] --> DB
    DB --> O
    DB --> I
    O -. "cùng lịch phát hành" .-> R[Lần phát hành phối hợp]
    I -. "cùng lịch phát hành" .-> R
```

Nhóm tồn kho muốn thay cột `available` bằng `available_quantity` để làm rõ ý nghĩa. Nếu `Order Service` vẫn truy vấn cột cũ, việc xóa cột sẽ khiến luồng đặt hàng hỏng. Nhóm tồn kho vì thế phải chờ nhóm đơn hàng cập nhật, hoặc hai nhóm phải phát hành đồng thời. Một thay đổi được xem là nội bộ của `Inventory Service` đã lan sang dịch vụ khác.

## Cách cải thiện ranh giới dữ liệu và phát hành

Không nên bắt đầu bằng việc tách vật lý mọi bảng thành các máy chủ cơ sở dữ liệu khác nhau. Trước hết, hãy làm rõ quyền sở hữu và hợp đồng cộng tác; sau đó chọn cách triển khai phù hợp với tải, độ tin cậy và chi phí vận hành.

### 1. Xác định dịch vụ sở hữu dữ liệu

Mỗi nhóm dữ liệu nghiệp vụ cần có một nơi chịu trách nhiệm chính về ghi và duy trì quy tắc. Trong ví dụ trên, `Inventory Service` sở hữu dữ liệu tồn kho. Dịch vụ khác không tự cập nhật bảng tồn kho, cũng không tự quyết định cách diễn giải các trạng thái nội bộ của bảng.

Quyền sở hữu cần được thể hiện trong thiết kế và trong thực tế: quyền truy cập, module dữ liệu, quy trình migration và người chịu trách nhiệm thay đổi. Chỉ ghi tên một dịch vụ là chủ sở hữu trong tài liệu nhưng vẫn cho mọi dịch vụ ghi trực tiếp thì chưa tạo được ranh giới.

### 2. Cung cấp hợp đồng qua API hoặc sự kiện

Nếu `Order Service` cần biết có thể giữ hàng hay không, nó có thể gọi một thao tác nghiệp vụ được `Inventory Service` cung cấp, chẳng hạn `reserveStock`. Hợp đồng mô tả đầu vào, kết quả và các lỗi nghiệp vụ có thể xảy ra; nó không để lộ tên bảng hay cấu trúc lưu trữ.

```ts
type ReserveStockRequest = {
  orderId: string;
  productId: string;
  quantity: number;
};

type ReserveStockResult =
  | { accepted: true; reservationId: string }
  | { accepted: false; reason: "INSUFFICIENT_STOCK" };

interface InventoryPort {
  reserveStock(request: ReserveStockRequest): Promise<ReserveStockResult>;
}
```

Đối với thông tin cần truyền cho nhiều bên, `Inventory Service` có thể phát sự kiện như `StockReserved` hoặc `StockReleased`. Sự kiện nên mô tả điều đã xảy ra bằng dữ liệu ổn định, có định danh và phiên bản hợp đồng khi cần. Bên nhận cập nhật mô hình đọc của mình để phục vụ truy vấn mà không phải đọc bảng nội bộ của bên phát.

API đồng bộ phù hợp khi cần câu trả lời ngay trong luồng xử lý. Sự kiện và mô hình đọc cục bộ phù hợp khi bên tiêu thụ có thể chấp nhận dữ liệu cập nhật trễ trong một khoảng thời gian. Cả hai cách đều cần xử lý timeout, thử lại, thông điệp trùng lặp và lỗi một phần.

### 3. Tách việc triển khai thay đổi lược đồ

Khi cần đổi cấu trúc dữ liệu, hãy dùng quy trình chuyển đổi tương thích ngược theo từng giai đoạn:

1. **Mở rộng:** thêm cột hoặc cấu trúc mới mà phiên bản hiện tại vẫn hoạt động được; chưa xóa cấu trúc cũ.
2. **Chuyển đổi:** dịch vụ sở hữu dữ liệu ghi và đọc theo cấu trúc mới. Nếu cần di chuyển dữ liệu cũ, thực hiện có kiểm soát và kiểm tra kết quả.
3. **Chuyển bên tiêu thụ:** cập nhật các dịch vụ dùng hợp đồng công khai hoặc mô hình đọc riêng. Theo dõi để xác nhận không còn bên nào phụ thuộc cấu trúc cũ.
4. **Thu hẹp:** chỉ sau khi mọi bên đã chuyển đổi và có bằng chứng sử dụng, mới ngừng cung cấp rồi xóa cấu trúc cũ trong một lần phát hành sau.

Với API, có thể thêm trường mới trước, duy trì trường cũ trong giai đoạn chuyển tiếp và thông báo thời điểm ngừng hỗ trợ. Với sự kiện, cần giữ khả năng tương thích cho các consumer đang xử lý phiên bản cũ hoặc cung cấp lộ trình chuyển đổi rõ ràng.

### 4. Giảm phụ thuộc vào lịch phát hành chung

Một dịch vụ có thể phát hành độc lập khi các hợp đồng của nó tương thích với những phiên bản dịch vụ khác đang chạy. Vì thế, ưu tiên thay đổi mang tính bổ sung, giữ hành vi cũ trong thời gian chuyển tiếp và loại bỏ hợp đồng cũ sau khi người dùng đã di chuyển.

Các nhóm nên thống nhất quy tắc phiên bản API/sự kiện, thời gian hỗ trợ tương thích và cách thông báo thay đổi phá vỡ tương thích. Pipeline của từng dịch vụ cần kiểm thử hợp đồng với các bên cộng tác. Kiểm thử tích hợp toàn hệ thống vẫn hữu ích, nhưng không nên là điều kiện duy nhất để mọi thay đổi nhỏ được phát hành.

```mermaid
flowchart TD
    O[Order Service] -->|API / sự kiện| I[Inventory Service]
    I --> DBI[(Dữ liệu do Inventory sở hữu)]
    O --> DBO[(Dữ liệu do Order sở hữu)]
    I -.-> RI[Phát hành theo hợp đồng tương thích]
    O -.-> RO[Phát hành theo hợp đồng tương thích]
```

Sơ đồ này thể hiện quyền sở hữu logic. Hai dịch vụ vẫn có thể dùng chung một cụm cơ sở dữ liệu hoặc hạ tầng vật lý trong giai đoạn đầu, miễn là quyền ghi, lược đồ và quy tắc dữ liệu được kiểm soát theo ranh giới. Việc tách cơ sở dữ liệu vật lý có thể thực hiện sau nếu cần để đáp ứng yêu cầu mở rộng, bảo mật, độ sẵn sàng hoặc vận hành.

## Những hiểu lầm thường gặp

- **“Có hai tiến trình là đã có hai dịch vụ độc lập.”** Số tiến trình không cho biết ai sở hữu dữ liệu hoặc một bên có thể thay đổi mà không làm bên kia hỏng hay không.
- **“Chỉ cần dùng database riêng là hết coupling.”** Cơ sở dữ liệu riêng không tự tạo ra hợp đồng tốt. Hai dịch vụ vẫn có thể phụ thuộc chặt nếu gọi API không ổn định, chia sẻ quy tắc nghiệp vụ hoặc buộc phát hành cùng lúc.
- **“Mọi truy vấn đều phải gọi API đồng bộ.”** Cách này có thể tạo chuỗi gọi dài và tăng phụ thuộc thời gian chạy. Với nhu cầu đọc phù hợp, sự kiện và mô hình đọc cục bộ có thể giảm phụ thuộc.
- **“Dùng chung máy chủ cơ sở dữ liệu luôn sai.”** Hạ tầng vật lý dùng chung có thể là lựa chọn hợp lý. Điều cần tránh là nhiều dịch vụ cùng sở hữu và tùy ý thay đổi dữ liệu nghiệp vụ của nhau.
- **“Có thể phát hành độc lập mà không cần phối hợp.”** Các nhóm vẫn cần thống nhất hợp đồng và thông báo thay đổi. Mục tiêu là phối hợp ở ranh giới đã công bố, thay vì phải đồng bộ mọi chi tiết triển khai.

## Cách tự kiểm tra thiết kế

Trước khi kết luận đã tách dịch vụ thành công, hãy kiểm tra các câu hỏi sau:

1. Dịch vụ nào chịu trách nhiệm cuối cùng về việc ghi và bảo vệ từng nhóm dữ liệu nghiệp vụ?
2. Một dịch vụ có thể thay đổi bảng hoặc cách lưu trữ nội bộ mà không buộc dịch vụ khác sửa truy vấn không?
3. Các bên cộng tác có dùng API hoặc sự kiện được mô tả rõ ràng, có quy tắc tương thích không?
4. Có thể triển khai phiên bản mới trong khi dịch vụ cộng tác vẫn đang chạy phiên bản trước không?
5. Khi triển khai hoặc rollback một dịch vụ thất bại, các dịch vụ còn lại có tiếp tục hoạt động trong giới hạn nghiệp vụ chấp nhận được không?
6. Kiểm thử có thể xác nhận hợp đồng tại ranh giới mà không cần phụ thuộc vào toàn bộ lược đồ nội bộ của hệ thống không?

Nếu câu trả lời cho nhiều câu hỏi còn là “không”, hệ thống có thể đang mang hình thức nhiều dịch vụ nhưng vận hành như một khối thống nhất. Hãy ưu tiên xác lập quyền sở hữu dữ liệu, làm rõ hợp đồng cộng tác và chuyển đổi tương thích theo từng bước. Khi đó, thay đổi triển khai của một dịch vụ sẽ ít tạo ra tác động dây chuyền hơn, trong khi các dịch vụ vẫn phối hợp được thông qua những cam kết rõ ràng.
