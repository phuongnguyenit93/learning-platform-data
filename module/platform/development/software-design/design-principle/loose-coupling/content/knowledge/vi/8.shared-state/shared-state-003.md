# Giới hạn quyền ghi và xác định chủ sở hữu trạng thái

Trạng thái dùng chung xuất hiện khi nhiều thành phần cần đọc hoặc thay đổi cùng một dữ liệu để phối hợp. Chia sẻ dữ liệu có thể cần thiết, nhưng nếu nhiều thành phần cùng có quyền ghi và tự áp dụng quy tắc riêng, trạng thái dễ trở nên không nhất quán. Một thay đổi ở một nơi có thể làm hỏng giả định của nơi khác, còn việc tìm nguyên nhân thường khó vì không rõ thành phần nào chịu trách nhiệm cuối cùng.

Thiết kế liên kết lỏng cần xác định **chủ sở hữu trạng thái** và giới hạn những thành phần được phép thay đổi trạng thái đó. Các consumer khác có thể đọc qua hợp đồng phù hợp hoặc gửi yêu cầu thay đổi cho chủ sở hữu. Nhờ vậy, quy tắc nghiệp vụ và bất biến được kiểm soát tại một ranh giới rõ ràng, còn các thành phần cộng tác không phải biết cách dữ liệu được lưu hoặc cập nhật bên trong.

Sau bài học, người học có thể nhận diện rủi ro của shared mutable state, xác định chủ sở hữu dữ liệu, phân biệt quyền đọc và quyền ghi, thiết kế luồng cập nhật qua command/API, và kiểm thử quyền sở hữu cùng tính nhất quán tại ranh giới.

## 1. Trạng thái dùng chung và rủi ro của nhiều writer

**Trạng thái dùng chung** (*shared state*) là dữ liệu được nhiều thành phần truy cập để phối hợp. Ví dụ có thể là số lượng tồn kho, số dư tài khoản, trạng thái đơn hàng, thông tin khách hàng hoặc cấu hình dùng chung.

Điểm cần chú ý là sự khác biệt giữa quyền đọc và quyền ghi:

- Nhiều thành phần đọc cùng một trạng thái có thể là lựa chọn hợp lý nếu dữ liệu được công bố qua hợp đồng ổn định và có quy tắc nhất quán rõ ràng.
- Nhiều thành phần cùng ghi một trạng thái mà không có chủ sở hữu và quy tắc phối hợp rõ ràng tạo ra *shared mutable state* khó kiểm soát.

Ví dụ, `CheckoutService`, `ReturnsService` và `WarehouseJob` đều có quyền cập nhật trực tiếp số lượng trong bảng tồn kho. Mỗi thành phần có thể trừ hoặc cộng số lượng theo cách riêng. Nếu một thành phần quên kiểm tra số lượng khả dụng hoặc không ghi lịch sử điều chỉnh, trạng thái tồn kho có thể sai dù các thành phần còn lại hoạt động đúng.

Vấn đề không chỉ là truy cập đồng thời. Ngay cả khi các cập nhật không xảy ra cùng lúc, nhiều writer vẫn có thể áp dụng quy tắc khác nhau, ghi đè kết quả hoặc tạo dữ liệu không phản ánh đúng nghiệp vụ.

## 2. Xác định chủ sở hữu trạng thái

Chủ sở hữu trạng thái là thành phần chịu trách nhiệm cuối cùng về:

- Ý nghĩa nghiệp vụ của dữ liệu và các bất biến phải được duy trì.
- Những thao tác hợp lệ có thể làm thay đổi trạng thái.
- Quy tắc xác thực, phân quyền và xử lý xung đột cập nhật.
- Cách lưu trữ, ghi nhận lịch sử và khôi phục dữ liệu.
- Hợp đồng mà các consumer dùng để đọc hoặc yêu cầu thay đổi dữ liệu.

Chủ sở hữu thường là module hoặc service đại diện cho một năng lực nghiệp vụ. Ví dụ, `InventoryService` sở hữu số lượng tồn kho và quy tắc giữ hàng; `CheckoutService` sở hữu quy trình thanh toán; `ReturnsService` điều phối quy trình trả hàng nhưng không tự sửa bảng tồn kho.

Một thành phần sở hữu dữ liệu không nhất thiết phải là một microservice riêng. Trong ứng dụng đơn khối, một module hoặc aggregate có thể làm chủ trạng thái. Ranh giới sở hữu cần rõ trong mã nguồn, quyền truy cập và hợp đồng; việc tách tiến trình chỉ là một quyết định triển khai.

## 3. Phân biệt quyền đọc và quyền ghi

Không phải consumer nào cũng cần quyền thay đổi dữ liệu. Hãy cấp quyền theo mục đích:

| Vai trò | Quyền phù hợp | Ví dụ |
|---|---|---|
| Thành phần sở hữu | Đọc và ghi theo quy tắc nghiệp vụ | `InventoryService` giữ và giải phóng hàng |
| Consumer nghiệp vụ | Gửi yêu cầu thay đổi qua command/API | `CheckoutService` yêu cầu giữ hàng |
| Consumer truy vấn | Đọc dữ liệu được công bố | Màn hình kho đọc số lượng khả dụng |
| Báo cáo hoặc phân tích | Đọc bản chiếu hoặc dữ liệu đã xuất bản | Dashboard đọc sự kiện tồn kho hoặc read model |
| Tiến trình vận hành | Thao tác có kiểm soát qua công cụ và quy trình được ủy quyền | Job kiểm kê gửi yêu cầu điều chỉnh có lý do |

Một consumer có thể cần biết số lượng hiện tại nhưng không cần có quyền cập nhật nó. Một tiến trình kiểm kê có thể cần thay đổi tồn kho, nhưng thay đổi đó nên đi qua thao tác `adjustStock` có kiểm tra quyền, lý do và ghi nhận kiểm toán thay vì cho phép ghi trực tiếp một trường.

Quyền đọc cũng cần cân nhắc tính nhất quán và độ mới của dữ liệu. Một read model có thể trễ hơn dữ liệu gốc; hợp đồng phải nói rõ nếu consumer cần biết thời điểm cập nhật hoặc mức nhất quán được bảo đảm.

## 4. Ví dụ: nhiều thành phần cùng ghi tồn kho

Một cách triển khai dễ gây lỗi là cho phép mọi service sửa số lượng trực tiếp:

```java
class CheckoutService {
    private final StockRepository stock;

    CheckoutService(StockRepository stock) {
        this.stock = stock;
    }

    void checkout(String sku, int quantity) {
        int available = stock.getQuantity(sku);
        if (available < quantity) {
            throw new IllegalStateException("Không đủ hàng");
        }
        stock.setQuantity(sku, available - quantity);
    }
}

class ReturnsService {
    private final StockRepository stock;

    ReturnsService(StockRepository stock) {
        this.stock = stock;
    }

    void returnItem(String sku, int quantity) {
        int available = stock.getQuantity(sku);
        stock.setQuantity(sku, available + quantity);
    }
}
```

Hai service cùng sở hữu một cách cập nhật dữ liệu. `CheckoutService` kiểm tra số lượng trước khi ghi, trong khi `ReturnsService` không kiểm tra số lượng trả về có hợp lệ hay không. Cả hai đều phải biết cách đọc và ghi tồn kho. Khi thêm quy tắc như hàng trả về phải qua kiểm định chất lượng, mọi writer cần được tìm và sửa.

Ngoài ra, cặp thao tác đọc rồi ghi có thể mất cập nhật khi hai yêu cầu chạy đồng thời. Hai checkout cùng đọc số lượng 5, mỗi yêu cầu giữ 4, rồi cùng ghi số lượng 1. Hệ thống đã xác nhận tổng cộng 8 sản phẩm dù chỉ có 5 sản phẩm ban đầu.

## 5. Chuyển quyền ghi về thành phần sở hữu

Consumer nên gửi một yêu cầu có ý nghĩa nghiệp vụ. Chủ sở hữu chịu trách nhiệm xác thực, bảo vệ bất biến và thực hiện cập nhật nguyên tử:

```java
record ReservationRequest(String sku, int quantity) {}
record ReservationResult(boolean accepted, int remaining) {}

interface InventoryPort {
    ReservationResult reserve(ReservationRequest request);
    void release(String reservationId);
}

class CheckoutService {
    private final InventoryPort inventory;

    CheckoutService(InventoryPort inventory) {
        this.inventory = inventory;
    }

    ReservationResult reserveForCheckout(String sku, int quantity) {
        return inventory.reserve(new ReservationRequest(sku, quantity));
    }
}
```

`CheckoutService` không cần đọc số lượng rồi tự ghi giá trị mới. Nó yêu cầu giữ hàng và xử lý kết quả theo hợp đồng. `InventoryPort` là cổng cộng tác; implementation phía sau cổng sở hữu cách lưu và quy tắc cập nhật.

Chủ sở hữu có thể triển khai cập nhật nguyên tử trong database bằng câu lệnh có điều kiện, transaction hoặc khóa phù hợp. Ví dụ SQL minh họa:

```sql
UPDATE stock
SET available_quantity = available_quantity - :quantity
WHERE sku = :sku
  AND :quantity > 0
  AND available_quantity >= :quantity;
```

Nếu số dòng được cập nhật là 1, yêu cầu giữ hàng thành công; nếu là 0, mã hàng không tồn tại hoặc số lượng không đủ theo điều kiện. Trong triển khai thật, cần xác định riêng cách phân biệt hai trường hợp này nếu hợp đồng nghiệp vụ yêu cầu. Điều quan trọng là kiểm tra và cập nhật được thực hiện như một thao tác nguyên tử tại nơi sở hữu dữ liệu.

## 6. Giới hạn quyền ghi ở cấp cơ sở dữ liệu

Hợp đồng ứng dụng giúp định hướng cách các module cộng tác, nhưng quyền truy cập ở tầng dữ liệu cũng cần phản ánh quyền sở hữu.

Một số biện pháp có thể áp dụng:

- Chỉ cấp quyền `INSERT`, `UPDATE` hoặc `DELETE` cho tài khoản database của thành phần sở hữu bảng.
- Consumer chỉ có quyền đọc trên view hoặc read replica được công bố.
- Dùng schema riêng hoặc database riêng khi cần ranh giới quyền sở hữu mạnh hơn.
- Thực hiện cập nhật qua stored procedure hoặc API dữ liệu có kiểm tra khi mô hình vận hành phù hợp.
- Tách tài khoản database theo service thay vì dùng một tài khoản có quyền ghi rộng cho mọi tiến trình.

Không phải hệ thống nào cũng cần database riêng cho từng service. Nếu nhiều module vẫn dùng chung một database, hãy xác định bảng hoặc schema thuộc trách nhiệm của module nào, giới hạn quyền ghi, và quản lý truy vấn chéo qua hợp đồng rõ ràng. Một tài khoản chung có quyền ghi mọi bảng sẽ làm suy yếu ranh giới dù mã nguồn đã tách module.

## 7. Dependency Inversion và Dependency Injection quanh quyền sở hữu

**Dependency Inversion** giúp consumer phụ thuộc vào abstraction mô tả năng lực mà nó cần. `CheckoutService` phụ thuộc vào `InventoryPort`, không phụ thuộc vào `StockRepository`, ORM entity hoặc database cụ thể. Abstraction thể hiện thao tác nghiệp vụ như `reserve` và `release`.

**Dependency Injection** cung cấp implementation của cổng cho consumer, thường qua constructor. Trong production, ứng dụng truyền adapter dùng database hoặc gọi service kho từ xa; trong unit test, có thể truyền fake để kiểm tra luồng checkout.

Các kỹ thuật này làm rõ quan hệ cộng tác nhưng không tự bảo vệ quyền ghi. Implementation của `InventoryPort` vẫn cần kiểm soát quyền, transaction, bất biến và tính nguyên tử. Không nên đưa `StockRepository` vào hợp đồng công khai rồi yêu cầu consumer tự quản lý cập nhật.

## 8. Nhiều writer có thể được phép trong trường hợp nào?

Nguyên tắc một chủ sở hữu ghi không có nghĩa mọi hệ thống phải chỉ có một tiến trình vật lý ghi dữ liệu. Một thành phần có thể chạy nhiều instance để mở rộng tải; các instance đó vẫn cùng thực thi một hợp đồng sở hữu và dùng cơ chế đồng bộ hoặc transaction để bảo vệ dữ liệu.

Một số trường hợp cần nhiều nguồn yêu cầu thay đổi:

- Nhiều kênh bán hàng cùng yêu cầu giữ hàng.
- Hệ thống thanh toán gửi kết quả xác nhận hoặc hoàn tiền.
- Tiến trình kiểm kê yêu cầu điều chỉnh tồn kho.
- Consumer xử lý event cần cập nhật read model riêng của nó.

Các nguồn này có thể gửi command tới cùng chủ sở hữu. Nếu dữ liệu được chia theo partition hoặc nhiều service thực sự sở hữu các phần độc lập, hãy xác định rõ phạm vi sở hữu và quy tắc phối hợp. Tránh để nhiều thành phần cùng ghi một bất biến mà không có một cơ chế quyết định xung đột.

Với dữ liệu phân tán, không phải lúc nào cũng có thể dùng một transaction ACID xuyên nhiều dịch vụ. Có thể cần saga, event-driven workflow, idempotency và cơ chế bù trừ. Khi đó, hợp đồng cần mô tả trạng thái trung gian, kết quả bất đồng bộ và cách xử lý yêu cầu lặp.

## 9. Đọc dữ liệu qua query và read model

Một thành phần sở hữu dữ liệu có thể công bố API truy vấn hoặc xuất bản sự kiện để các consumer xây dựng read model riêng. Cách này giúp consumer đọc theo nhu cầu mà không cần truy vấn trực tiếp bảng nội bộ.

Ví dụ, `InventoryService` phát sự kiện `StockLevelChanged` với mã hàng, số lượng khả dụng và thời điểm thay đổi. Dashboard có thể cập nhật một projection phục vụ đọc. Projection này là bản sao phục vụ truy vấn, không phải nơi quyết định số lượng có thể giữ.

Nếu read model cập nhật bất đồng bộ, consumer cần biết dữ liệu có thể trễ. Các luồng cần quyết định giữ hàng phải gửi command tới chủ sở hữu để xác nhận trạng thái hiện tại, không nên dựa vào một bản chiếu có thể cũ để tự ghi giảm số lượng.

## 10. Kiểm soát cạnh tranh và cập nhật lặp

Giới hạn writer giúp tập trung quy tắc nhưng vẫn cần xử lý cạnh tranh giữa các yêu cầu hợp lệ. Chủ sở hữu nên xác định:

- **Tính nguyên tử:** kiểm tra điều kiện và cập nhật trạng thái có được thực hiện như một đơn vị không?
- **Concurrency control:** dùng optimistic locking, pessimistic locking, atomic update hoặc cơ chế partition nào?
- **Idempotency:** nếu consumer gửi lại command do timeout, thao tác có bị thực hiện hai lần không?
- **Thứ tự:** có cần xử lý command theo thứ tự cho một aggregate hoặc khóa dữ liệu không?
- **Xung đột:** consumer nhận lỗi, kết quả từ chối hay trạng thái cần thử lại như thế nào?

Ví dụ, một yêu cầu giữ hàng nên có `reservationId` hoặc idempotency key. Nếu consumer gửi lại cùng yêu cầu, chủ sở hữu có thể trả kết quả trước đó thay vì trừ tồn kho lần thứ hai. Cơ chế này đặc biệt quan trọng khi giao tiếp qua mạng có thể mất phản hồi dù thao tác đã được thực hiện.

## 11. Quy trình xác định và thực thi quyền sở hữu

Khi phát hiện nhiều thành phần cùng ghi một trạng thái, hãy thực hiện theo trình tự:

1. **Xác định trạng thái và bất biến.** Ghi rõ dữ liệu nào cần bảo vệ, điều kiện nào phải luôn đúng và những thao tác nào làm thay đổi nó.
2. **Liệt kê tất cả writer.** Tìm service, module, job, script, endpoint và tài khoản database đang có quyền ghi.
3. **Chọn chủ sở hữu nghiệp vụ.** Xác định thành phần chịu trách nhiệm duy trì bất biến và xử lý xung đột.
4. **Thiết kế command/API.** Công bố thao tác nghiệp vụ với đầu vào, kết quả, lỗi và ngữ nghĩa retry rõ ràng.
5. **Chuyển consumer sang hợp đồng.** Thay việc sửa trực tiếp bằng gửi command; cung cấp query hoặc read model cho nhu cầu đọc.
6. **Giới hạn quyền ghi kỹ thuật.** Điều chỉnh database grants, schema, credentials và đường triển khai để chỉ chủ sở hữu có quyền ghi cần thiết.
7. **Bảo vệ tính nhất quán.** Dùng transaction, atomic update, optimistic locking, idempotency hoặc quy trình phân tán phù hợp.
8. **Theo dõi và loại bỏ đường ghi cũ.** Quan sát log/audit, xác nhận không còn writer ngoài dự kiến rồi thu hồi quyền cũ.

Việc chuyển đổi cần theo giai đoạn nếu nhiều consumer đang phụ thuộc vào cách ghi cũ. Trong thời gian chuyển tiếp, có thể ghi nhận và cảnh báo các đường ghi cũ, sau đó chuyển từng consumer trước khi thu hồi quyền. Không nên thu hồi quyền mà chưa xác minh các luồng vận hành hợp lệ.

## 12. Kiểm thử ranh giới sở hữu trạng thái

Kiểm thử cần xác minh ai có quyền thay đổi, bất biến có được giữ và consumer có sử dụng hợp đồng đúng cách.

1. **Unit test cho chủ sở hữu:** kiểm tra các command hợp lệ, không hợp lệ và các bất biến sau cập nhật.
2. **Kiểm thử consumer bằng fake port:** xác minh `CheckoutService` gửi yêu cầu giữ hàng đúng và phản ứng đúng với thành công, từ chối hoặc lỗi tạm thời.
3. **Kiểm thử tích hợp cạnh tranh:** chạy nhiều yêu cầu đồng thời để xác nhận không giữ vượt số lượng hoặc ghi đè mất cập nhật.
4. **Kiểm thử idempotency:** gửi lặp cùng command và xác nhận trạng thái không bị thay đổi hai lần.
5. **Kiểm thử quyền database:** xác minh tài khoản consumer không thể ghi vào bảng thuộc sở hữu của module khác.
6. **Kiểm thử event/read model:** xác nhận event được phát sau cập nhật hợp lệ và read model xử lý event lặp hoặc đến trễ theo hợp đồng.

Kiểm thử unit không thể chứng minh database grant hoặc transaction thực tế được cấu hình đúng. Những bảo đảm đó cần integration test hoặc kiểm tra môi trường triển khai tương ứng.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| Nhiều service cập nhật trực tiếp cùng bảng | Quy tắc bị phân tán, khó xác định trách nhiệm | Chọn chủ sở hữu và chuyển ghi qua command/API |
| Dùng một database account có quyền ghi mọi schema | Ranh giới mã nguồn không được bảo vệ ở tầng dữ liệu | Tách credentials và giới hạn grants |
| Consumer đọc read replica rồi tự quyết định ghi | Dữ liệu có thể cũ và gây quyết định sai | Gửi command tới chủ sở hữu để xác nhận trạng thái |
| Dùng event như một lệnh ghi tùy ý | Consumer có thể tự thay đổi trạng thái cốt lõi | Công bố command rõ ràng và để owner xử lý |
| Chỉ kiểm tra trước khi ghi ở consumer | Kiểm tra có thể bị bỏ qua hoặc lỗi khi cạnh tranh | Thực hiện kiểm tra và cập nhật nguyên tử tại owner |
| Tiêm repository trực tiếp vào mọi service | Nhiều module cùng có quyền và hiểu biết về persistence | Tiêm port nghiệp vụ do owner cung cấp |

## 14. Checklist tự đánh giá

- Trạng thái dùng chung có chủ sở hữu nghiệp vụ rõ ràng không?
- Đã xác định tất cả thành phần và tài khoản có quyền ghi chưa?
- Consumer chỉ có quyền đọc nếu không cần thay đổi dữ liệu không?
- Mọi thay đổi có đi qua command/API do chủ sở hữu kiểm soát không?
- Hợp đồng có mô tả lỗi, retry, idempotency và tính nhất quán cần thiết không?
- Cập nhật có nguyên tử và an toàn khi nhiều yêu cầu đồng thời không?
- Quyền database có phản ánh ranh giới sở hữu không?
- Read model có được xem là bản sao phục vụ đọc thay vì nguồn quyết định ghi không?
- Có kiểm thử quyền ghi, bất biến, cạnh tranh và event không?

Nếu một thành phần có thể thay đổi trạng thái mà không qua chủ sở hữu, hãy xem lại hợp đồng và quyền truy cập. Nếu nhiều writer thực sự cần tồn tại, hãy xác định rõ cơ chế phối hợp và nơi quyết định cuối cùng về bất biến.

## Kết luận

Giới hạn quyền ghi và xác định chủ sở hữu trạng thái giúp tập trung quy tắc nghiệp vụ, bảo vệ bất biến và giảm tác động dây chuyền. Nhiều thành phần có thể đọc hoặc gửi yêu cầu thay đổi, nhưng chủ sở hữu cần kiểm soát cách cập nhật, xử lý cạnh tranh và công bố hợp đồng. Kết hợp command/API, read model, Dependency Inversion, Dependency Injection, quyền database phù hợp và kiểm thử ranh giới giúp hệ thống chia sẻ dữ liệu mà vẫn giữ được trách nhiệm rõ ràng và khả năng bảo trì.
