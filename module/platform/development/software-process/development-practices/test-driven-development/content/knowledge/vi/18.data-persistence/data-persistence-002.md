# Xác định hợp đồng lưu, tìm, cập nhật và xóa từ hành vi nghiệp vụ

Trong phát triển phần mềm, các thao tác lưu trữ thường được gọi ngắn gọn là CRUD: Create, Read, Update và Delete. Nhưng một yêu cầu nghiệp vụ hiếm khi chỉ nói “thêm một dòng”, “đọc một bản ghi” hoặc “xóa dữ liệu”. Người dùng muốn đăng ký một tài khoản, đặt hàng, tìm đơn gần đây, đổi địa chỉ giao hàng, hủy đơn hoặc đóng hồ sơ. Mỗi hành vi mang theo quy tắc về quyền, trạng thái, tính duy nhất, tính toàn vẹn và vòng đời dữ liệu.

Vì vậy, hợp đồng lưu trữ cần được suy ra từ hành vi nghiệp vụ. Ta phải xác định khi nào dữ liệu được tạo, ai được tìm thấy dữ liệu nào, thay đổi nào được phép, điều gì xảy ra khi xóa và hệ thống phản hồi ra sao nếu bản ghi không tồn tại hoặc đã thay đổi đồng thời. Sau đó mới chọn các phương thức repository, câu lệnh SQL, API hoặc cơ chế lưu trữ phù hợp.

Trong Test-Driven Development (TDD), mỗi quy tắc có thể được mô tả bằng ví dụ kiểm thử trước khi triển khai. Test đơn vị xác nhận hành vi của miền và dịch vụ; test repository hoặc integration test xác nhận hợp đồng đó được thực hiện đúng trên hệ thống lưu trữ thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển một hành vi nghiệp vụ thành các yêu cầu lưu trữ có thể kiểm chứng.
- Phân biệt tạo mới, cập nhật, upsert, lưu aggregate và xóa vật lý.
- Xác định hợp đồng tìm kiếm gồm điều kiện lọc, quyền truy cập, sắp xếp, phân trang và cách xử lý không tìm thấy.
- Làm rõ các quy tắc cập nhật, tính toàn vẹn, phiên bản và xung đột đồng thời.
- Chọn chính sách xóa phù hợp với vòng đời dữ liệu và yêu cầu lưu giữ.
- Thiết kế giao diện repository theo ngôn ngữ nghiệp vụ thay vì chỉ sao chép CRUD tổng quát.
- Viết kiểm thử trước cho hành vi lưu, tìm, cập nhật và xóa bằng JUnit.
- Kiểm chứng cả quy tắc nghiệp vụ lẫn cách adapter lưu trữ thực thi hợp đồng.

## 1. Bắt đầu từ hành vi nghiệp vụ, không bắt đầu từ bảng dữ liệu

Hãy xem xét yêu cầu:

> Nhân viên hỗ trợ có thể hủy một đơn hàng chưa được giao. Sau khi hủy, đơn hàng phải mang trạng thái `CANCELLED` và không còn được xử lý giao hàng.

Yêu cầu này chứa nhiều quyết định cần làm rõ:

- Đơn hàng được nhận diện bằng mã nào?
- Nhân viên có thể hủy đơn của mọi khách hàng hay chỉ đơn thuộc phạm vi được phân quyền?
- Đơn hàng không tồn tại được báo lỗi như thế nào?
- Đơn đã giao hoặc đã hủy có thể hủy lần nữa không?
- Khi hủy, hệ thống thay đổi trạng thái hay xóa hẳn dữ liệu?
- Việc cập nhật trạng thái và ghi nhận lịch sử có phải xảy ra nguyên tử không?
- Nếu một tiến trình khác vừa chuyển đơn sang `SHIPPED`, yêu cầu hủy phải được xử lý thế nào?

Những câu hỏi này định hình hợp đồng lưu trữ. Nếu bắt đầu bằng một bảng `orders` rồi tự động tạo các phương thức `insert`, `select`, `update` và `delete`, ta có thể bỏ sót quy tắc nghiệp vụ hoặc để tầng gọi tự xử lý những trường hợp quan trọng.

### Phân tích một hành vi thành các phần

Với mỗi hành vi, xác định:

1. **Tác nhân và quyền:** ai được thực hiện thao tác và trên dữ liệu nào?
2. **Định danh:** bản ghi hoặc aggregate được xác định bằng khóa nào?
3. **Điều kiện trước:** trạng thái và dữ liệu nào phải tồn tại?
4. **Quy tắc nghiệp vụ:** điều gì được phép hoặc bị cấm?
5. **Thay đổi dữ liệu:** tạo mới, thay đổi trạng thái, thêm lịch sử, lưu phiên bản hay xóa?
6. **Kết quả:** trả về dữ liệu, xác nhận thành công, lỗi không tìm thấy hay xung đột?
7. **Tính nhất quán:** các thay đổi nào phải cùng thành công hoặc cùng thất bại?

### Bảng chuyển từ hành vi sang hợp đồng lưu trữ

| Hành vi người dùng | Câu hỏi về dữ liệu | Hợp đồng cần xác định |
|---|---|---|
| Đăng ký tài khoản | Email đã được dùng chưa? Tài khoản mới có trạng thái nào? | Tạo tài khoản với email duy nhất; báo trùng theo hợp đồng |
| Xem đơn hàng | Đơn có tồn tại và người dùng có quyền xem không? | Tìm theo ID trong phạm vi truy cập; phân biệt không tìm thấy và không được phép nếu chính sách yêu cầu |
| Đổi địa chỉ giao hàng | Đơn đang ở trạng thái nào? Địa chỉ có hợp lệ không? | Cập nhật địa chỉ chỉ khi đơn còn cho phép thay đổi |
| Hủy đơn | Đơn đã giao chưa? | Chuyển trạng thái và ghi lịch sử; không xóa dữ liệu đơn |
| Xóa bản nháp | Bản nháp có được dùng bởi dữ liệu khác không? | Xóa theo chính sách; quy định hành vi khi không tồn tại hoặc bị tham chiếu |
| Tìm giao dịch gần đây | “Gần đây” tính theo thời gian nào? Có phân trang không? | Bộ lọc theo chủ sở hữu và khoảng thời gian, thứ tự ổn định, giới hạn trang |

## 2. Xác định đối tượng và ranh giới dữ liệu

Trước khi thiết kế repository, cần xác định dữ liệu nào thuộc cùng một đối tượng nghiệp vụ và thay đổi nào phải được bảo vệ cùng nhau.

### Entity và aggregate

Entity có định danh và vòng đời riêng. Ví dụ `Order` có `OrderId`, trạng thái và các dòng hàng. Một aggregate là nhóm đối tượng miền được quản lý qua một aggregate root để bảo vệ các bất biến nghiệp vụ.

Khi một hành vi cập nhật aggregate, repository thường tải aggregate root, để miền thực hiện quy tắc, rồi lưu trạng thái mới. Tầng gọi không nên sửa trực tiếp nhiều bảng theo cách có thể làm vi phạm bất biến.

Ví dụ, hủy đơn hàng có thể cần:

- Đổi trạng thái đơn hàng.
- Ghi thời điểm hủy và người thực hiện.
- Ghi lý do hủy.
- Giải phóng phần giữ hàng nếu quy tắc yêu cầu.
- Tạo sự kiện nghiệp vụ để các thành phần khác xử lý.

Những thay đổi nào phải nằm trong cùng transaction cần được xác định rõ. Không phải mọi tác động bên ngoài như gửi email đều có thể hoặc nên nằm trong transaction cơ sở dữ liệu.

### Không để schema quyết định ngôn ngữ nghiệp vụ

Một bảng có thể có hàng chục cột, nhưng hành vi nghiệp vụ chỉ cần một số thao tác có ý nghĩa. Ngược lại, một hành vi có thể cập nhật nhiều bảng hoặc ghi nhiều bản ghi lịch sử. Giao diện lưu trữ nên thể hiện mục tiêu của bên sử dụng, không nhất thiết ánh xạ một-một với bảng.

Ví dụ, `cancelOrder(orderId, reason)` có thể diễn đạt rõ nghiệp vụ hơn `updateOrderColumn(orderId, "status", "CANCELLED")`. Cách thứ hai để tầng gọi tự quyết định tên cột, giá trị trạng thái và điều kiện chuyển đổi.

## 3. Xác định hợp đồng tạo mới và lưu

“Lưu” có thể mang nhiều nghĩa. Cần quyết định rõ phương thức thực hiện tạo mới, cập nhật bản ghi hiện có hay cả hai.

### Tạo mới (Create/Insert)

Hợp đồng tạo mới thường cần xác định:

- Định danh do ứng dụng cấp hay do kho dữ liệu sinh?
- Những trường nào bắt buộc?
- Ràng buộc duy nhất nào phải được bảo vệ?
- Nếu ID hoặc email đã tồn tại, hệ thống trả lỗi gì?
- Sau khi tạo, trạng thái ban đầu là gì?
- Có cần trả lại ID, timestamp hoặc phiên bản được kho dữ liệu cấp không?

Ví dụ hợp đồng:

```java
public interface CustomerRepository {
    CustomerId add(NewCustomer customer);
}
```

Tên `add` thể hiện rằng thao tác tạo một khách hàng mới. Nếu email đã được đăng ký, repository hoặc tầng ứng dụng phải trả một kết quả xung đột theo hợp đồng, không âm thầm ghi đè khách hàng cũ.

### Cập nhật bản ghi hiện có

Hợp đồng cập nhật cần làm rõ:

- Bản ghi phải tồn tại hay có thể được tạo nếu chưa có?
- Cập nhật toàn bộ aggregate hay chỉ một số trường?
- Các trường nào không được thay đổi sau khi tạo?
- Có kiểm tra phiên bản để tránh ghi đè thay đổi đồng thời không?
- Kết quả là số dòng bị ảnh hưởng, phiên bản mới hay trạng thái thành công/thất bại?

Nếu cập nhật một đối tượng không tồn tại phải là lỗi, đừng dùng một thao tác upsert mà không nói rõ. Nếu thao tác được phép tạo mới khi chưa có, hãy đặt tên và kiểm thử để người gọi hiểu đúng ngữ nghĩa.

### Upsert

Upsert là thao tác tạo nếu chưa có hoặc cập nhật nếu đã có. Nó hữu ích cho một số trường hợp đồng bộ, cấu hình hoặc nhận dữ liệu lặp lại từ nguồn bên ngoài. Nhưng upsert có thể nguy hiểm nếu được dùng cho nghiệp vụ mà tạo mới và cập nhật có quy tắc khác nhau.

Ví dụ, khi nhận lại một sự kiện tạo tài khoản, upsert có thể vô tình ghi đè tên hoặc trạng thái do người dùng đã cập nhật. Hãy xác định:

- Khóa dùng để xác định bản ghi hiện có.
- Trường nào được cập nhật khi đã tồn tại.
- Sự kiện lặp lại có được xem là idempotent không?
- Có cần phân biệt “đã tạo mới” và “đã tồn tại” trong kết quả không?

### Đặt tên hợp đồng rõ ràng

| Tên phương thức | Ngữ nghĩa nên được quy định |
|---|---|
| `add(customer)` | Tạo mới; thất bại nếu định danh đã tồn tại |
| `save(order)` | Có thể lưu aggregate mới hoặc đã tồn tại; phải ghi rõ quy tắc |
| `updateProfile(id, changes)` | Chỉ cập nhật những trường được phép; không tự tạo hồ sơ mới |
| `upsert(settings)` | Tạo hoặc thay thế/cập nhật theo khóa đã xác định |
| `recordPayment(payment)` | Ghi nhận một giao dịch theo quy tắc duy nhất/idempotency |

Tên không thay thế tài liệu hợp đồng. Cùng một từ `save` có thể được các dự án hiểu khác nhau. Hãy mô tả rõ điều kiện trước, kết quả và lỗi có thể xảy ra.

## 4. Xác định hợp đồng tìm kiếm và đọc dữ liệu

Tìm dữ liệu không chỉ là truy vấn theo ID. Hành vi người dùng quyết định phạm vi, bộ lọc, thứ tự, phân trang và cách phản hồi khi không có kết quả.

### Tìm theo định danh

Một phương thức tìm theo ID thường cần phân biệt:

- Có bản ghi: trả về đối tượng.
- Không có bản ghi: trả `Optional.empty()`, kết quả not-found hoặc ngoại lệ theo hợp đồng.
- Không có quyền xem: trả phản hồi phù hợp với chính sách bảo mật.
- Dữ liệu đã bị lưu trữ hoặc xóa mềm: có được xem như không tồn tại hay có trạng thái riêng?

Ví dụ:

```java
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
}
```

`Optional.empty()` biểu diễn rằng repository không tìm thấy đơn trong phạm vi truy vấn. Dịch vụ ứng dụng có thể chuyển kết quả đó thành `OrderNotFoundException` hoặc phản hồi HTTP 404. Không nên để repository tự quyết định cách hiển thị lỗi cho người dùng.

### Phạm vi truy cập và tenant

Nếu ứng dụng có nhiều tổ chức hoặc người dùng, truy vấn phải giới hạn dữ liệu theo phạm vi được phép. Một phương thức `findById(id)` có thể chưa đủ nếu mọi lời gọi đều phải kiểm tra tenant. Có thể đưa phạm vi vào chữ ký:

```java
Optional<Order> findById(TenantId tenantId, OrderId orderId);
```

Không nên tải dữ liệu của mọi tenant rồi kiểm tra quyền ở giao diện. Ranh giới truy vấn cần bảo vệ dữ liệu ngay tại nơi đọc. Cần xác định phản hồi khi ID tồn tại nhưng thuộc tenant khác; trong một số hệ thống, trả not-found giúp không tiết lộ sự tồn tại của dữ liệu.

### Tìm kiếm theo điều kiện

Một yêu cầu như “hiển thị đơn gần đây của khách hàng” cần làm rõ:

- “Gần đây” được xác định theo `createdAt`, `paidAt` hay `updatedAt`?
- Có bao gồm đơn đã hủy không?
- Thứ tự mới nhất trước hay cũ nhất trước?
- Có giới hạn số kết quả không?
- Nếu nhiều đơn có cùng timestamp, thứ tự phụ có ổn định không?

Ví dụ hợp đồng:

```java
public interface OrderQueryRepository {
    Page<OrderSummary> findRecentOrders(
            CustomerId customerId,
            OrderStatus status,
            PageRequest pageRequest);
}
```

`PageRequest` cần quy định page size, offset hoặc cursor và giới hạn tối đa. Truy vấn phân trang cần thứ tự ổn định, thường có khóa phụ như ID để các trang không bị trùng hoặc bỏ sót khi nhiều bản ghi cùng thời điểm.

### Tìm thấy nhiều kết quả hoặc không có kết quả

Hợp đồng cần xác định collection rỗng có phải kết quả hợp lệ hay là lỗi. Với truy vấn danh sách, trả collection rỗng thường phù hợp hơn ném `NotFoundException` chỉ vì không có phần tử. Với tìm một tài nguyên bắt buộc, `Optional` hoặc lỗi not-found có thể rõ hơn.

Không trả `null` cho collection nếu hợp đồng có thể trả collection rỗng. Điều đó giảm nhánh kiểm tra null ở bên gọi.

### Sắp xếp và phân trang

Nếu người dùng thấy danh sách theo thứ tự, thứ tự đó là một phần của hợp đồng. Không dựa vào thứ tự mặc định của database. Chỉ rõ `ORDER BY`, tiêu chí phụ và cách xử lý giá trị null.

Với dữ liệu thay đổi liên tục, offset pagination có thể làm bản ghi xuất hiện lặp hoặc bị bỏ qua giữa các trang. Cursor/keyset pagination có thể phù hợp hơn cho luồng dữ liệu lớn hoặc thay đổi thường xuyên. Chọn cách dựa trên hành vi và quy mô truy vấn, không chỉ dựa vào API tiện dụng của ORM.

## 5. Xác định hợp đồng cập nhật từ quy tắc miền

Cập nhật là nơi các quy tắc nghiệp vụ thường xuất hiện rõ nhất. Một yêu cầu như “đổi địa chỉ giao hàng” không có nghĩa mọi trường của đơn hàng đều được phép thay đổi.

### Cập nhật theo hành vi

Thay vì cho phép tầng giao diện cập nhật trực tiếp các cột tùy ý, hãy mô tả thao tác nghiệp vụ:

- `changeDeliveryAddress(orderId, address)` — chỉ khi đơn chưa được giao cho đơn vị vận chuyển.
- `cancelOrder(orderId, reason)` — chỉ khi trạng thái cho phép hủy.
- `markPaymentReceived(orderId, paymentReference)` — chỉ khi khoản thanh toán được xác nhận.

Các phương thức này thể hiện điều kiện và ý nghĩa. Repository có thể chỉ cung cấp khả năng tải và lưu aggregate; dịch vụ hoặc aggregate chịu trách nhiệm thực thi quy tắc.

### Cập nhật toàn bộ hay cập nhật từng phần?

Hai hợp đồng phổ biến:

**Thay thế toàn bộ (replace):** bên gọi gửi trạng thái mới đầy đủ. Trường không có trong request có thể bị đặt lại hoặc bị xem là thiếu dữ liệu, tùy hợp đồng.

**Cập nhật từng phần (patch):** chỉ những trường được chỉ định mới thay đổi. Cần phân biệt “không gửi trường” với “gửi trường có giá trị null để xóa giá trị”.

Nếu không định nghĩa rõ, một API cập nhật có thể vô tình xóa dữ liệu khi client chỉ muốn đổi một trường. Hãy viết test cho trường không được gửi, trường được gửi null và trường được gửi giá trị mới nếu API có hỗ trợ cả ba trường hợp.

### Bảo vệ bất biến

Một cập nhật hợp lệ phải giữ các bất biến của miền. Ví dụ:

- Không thể đổi số tiền của giao dịch đã quyết toán.
- Không thể chuyển đơn đã giao trở lại trạng thái đang chờ.
- Email phải duy nhất trong phạm vi hệ thống hoặc tenant.
- Số lượng tồn kho không được âm.
- Ngày kết thúc không được trước ngày bắt đầu.

Các bất biến cần được kiểm tra ở miền hoặc ranh giới nghiệp vụ phù hợp, không chỉ dựa vào validation của giao diện. Constraint trong database tiếp tục là hàng rào cuối cùng cho các quy tắc toàn vẹn dữ liệu có thể biểu diễn ở tầng lưu trữ.

## 6. Xử lý cập nhật đồng thời

Hai người hoặc hai tiến trình có thể cùng đọc một bản ghi rồi cập nhật gần như đồng thời. Nếu không có chính sách, thao tác ghi sau có thể ghi đè thay đổi của thao tác ghi trước (lost update).

### Ví dụ lost update

1. Tiến trình A đọc số lượng tồn kho là 10.
2. Tiến trình B cũng đọc số lượng là 10.
3. A trừ 2 và ghi 8.
4. B trừ 3 dựa trên giá trị cũ 10 và ghi 7.
5. Kết quả cuối là 7, trong khi nếu hai thay đổi được áp dụng tuần tự thì kết quả phải là 5.

### Optimistic locking bằng phiên bản

Một cách phổ biến là lưu cột `version`. Khi đọc, ứng dụng nhận phiên bản hiện tại. Khi cập nhật, database chỉ ghi nếu phiên bản vẫn bằng giá trị đã đọc; nếu không, thao tác thất bại với xung đột đồng thời.

Ví dụ SQL:

```sql
UPDATE inventory
SET quantity = :newQuantity,
    version = version + 1
WHERE product_id = :productId
  AND version = :expectedVersion;
```

Nếu số dòng bị ảnh hưởng bằng 0, bản ghi có thể không tồn tại hoặc đã được thay đổi bởi tiến trình khác. Repository cần phân biệt hai tình huống nếu hợp đồng yêu cầu; nếu không, có thể trả một kết quả conflict chung và tầng ứng dụng truy vấn thêm khi cần.

### Hợp đồng cập nhật có phiên bản

```java
public interface InventoryRepository {
    Optional<InventoryItem> findById(ProductId productId);

    void update(InventoryItem item, long expectedVersion)
            throws ConcurrentUpdateException;
}
```

Test cần xác nhận:

- Cập nhật với phiên bản hiện tại thành công.
- Cập nhật với phiên bản cũ bị từ chối.
- Thay đổi của tiến trình khác không bị ghi đè âm thầm.
- Tầng ứng dụng phản hồi conflict theo quy tắc, ví dụ yêu cầu tải lại và thử lại hoặc thông báo người dùng.

Không tự động retry mọi conflict. Với một số hành vi, có thể đọc lại và áp dụng lại lệnh nếu thao tác có tính giao hoán hoặc có thể tái đánh giá an toàn. Với hành vi khác, cần yêu cầu người dùng xác nhận lại.

## 7. Xác định hợp đồng xóa

“Xóa” có nhiều nghĩa và cần được xác định theo vòng đời dữ liệu. Không phải mọi yêu cầu “xóa” trên giao diện đều tương ứng với `DELETE FROM`.

### Xóa vật lý (hard delete)

Dữ liệu bị loại khỏi kho lưu trữ. Cần xác định:

- Có cho phép xóa nếu bản ghi đang được tham chiếu không?
- Dữ liệu con được cascade, giữ lại hay phải xóa trước?
- Có cần transaction để bảo đảm không còn bản ghi mồ côi không?
- Nếu ID không tồn tại, thao tác trả not-found hay thành công theo kiểu idempotent?
- Có cần lưu audit trước khi xóa không?

Hard delete phù hợp với dữ liệu tạm, bản nháp hoặc dữ liệu mà chính sách cho phép xóa hoàn toàn. Nó có thể không phù hợp với giao dịch tài chính, đơn hàng hoặc dữ liệu cần truy vết.

### Xóa mềm (soft delete)

Thay vì xóa dòng, hệ thống đánh dấu như `deletedAt`, `isDeleted` hoặc trạng thái `ARCHIVED`. Hợp đồng cần quy định:

- Truy vấn thông thường có loại bản ghi đã xóa ra không?
- Ai được xem hoặc khôi phục bản ghi?
- Có cho phép xóa lại không?
- Bản ghi đã xóa có còn chiếm khóa duy nhất không?
- Khi nào dữ liệu được xóa vật lý theo chính sách lưu giữ?

Nếu email vẫn phải duy nhất dù tài khoản đã xóa mềm, constraint hoặc logic đăng ký phải phản ánh điều đó. Nếu muốn cho phép đăng ký lại, cần quy định rõ cách xử lý tài khoản cũ.

### Lưu trữ (archive) và thay đổi trạng thái

Một số nghiệp vụ gọi là “xóa” nhưng thực chất cần giữ dữ liệu để tra cứu hoặc kiểm toán. Ví dụ, hủy đơn hàng nên thường chuyển trạng thái và lưu lý do thay vì xóa đơn. Đóng tài khoản có thể khóa đăng nhập và ẩn hồ sơ khỏi tìm kiếm thông thường, trong khi vẫn giữ lịch sử giao dịch theo chính sách.

### Idempotency của thao tác xóa

Nếu cùng một yêu cầu xóa được gửi hai lần, kết quả có nên giống nhau không? Với một API idempotent, lần thứ hai có thể vẫn trả thành công vì trạng thái mong muốn “đã xóa” đã đạt. Một API khác có thể trả not-found nếu tài nguyên đã biến mất.

Không có lựa chọn đúng cho mọi hệ thống. Hãy quyết định theo cách client xử lý retry và cách nghiệp vụ muốn phân biệt “đã xóa trước đó” với “không tồn tại”. Viết test cho lần gọi đầu, lần gọi lặp và trường hợp ID chưa từng tồn tại.

## 8. Xác định ranh giới transaction và tính nguyên tử

Một hành vi nghiệp vụ có thể cần nhiều thao tác lưu trữ cùng thành công hoặc cùng thất bại. Ví dụ, tạo đơn hàng có thể cần ghi đơn, các dòng hàng và bản ghi giữ hàng. Nếu chỉ một phần được ghi, dữ liệu có thể ở trạng thái không hợp lệ.

### Transaction trong một kho dữ liệu

Khi nhiều thay đổi nằm trong cùng database và phải nguyên tử, dùng transaction để bảo đảm tất cả commit hoặc rollback cùng nhau.

Ví dụ:

```text
BEGIN
  INSERT order
  INSERT order_line rows
  UPDATE inventory reservation
COMMIT
```

Nếu một bước thất bại, transaction rollback. Hợp đồng cần xác định trạng thái sau lỗi và liệu có tác động nào đã xảy ra bên ngoài database hay không.

### Không giữ transaction mở qua lời gọi mạng dài

Gọi cổng thanh toán hoặc gửi email trong khi giữ transaction database có thể làm khóa bị giữ lâu và tạo vấn đề khi mạng chậm. Giao dịch phân tán thường cần cách phối hợp khác, chẳng hạn saga hoặc transactional outbox.

### Transactional outbox

Nếu cần cập nhật dữ liệu và phát sự kiện một cách đáng tin cậy, có thể ghi thay đổi nghiệp vụ và bản ghi outbox trong cùng transaction. Một tiến trình riêng đọc outbox và gửi thông điệp. Cách này tránh tình huống database commit thành công nhưng publish message thất bại, hoặc message được gửi trước khi transaction rollback.

Hợp đồng nên xác định:

- Sự kiện nào được tạo khi hành vi nghiệp vụ thành công.
- Sự kiện và dữ liệu chính được ghi nguyên tử ra sao.
- Consumer xử lý trùng lặp như thế nào.
- Trạng thái gửi và retry được theo dõi ra sao.

## 9. Thiết kế giao diện repository theo ngôn ngữ nghiệp vụ

Repository là ranh giới giữa miền/ứng dụng và cơ chế lưu trữ. Nó nên cung cấp các thao tác cần thiết cho hành vi, đồng thời che giấu chi tiết SQL, ORM hoặc API database.

### Giao diện quá tổng quát

```java
public interface GenericRepository<T, ID> {
    T insert(T entity);
    T update(ID id, T entity);
    Optional<T> find(ID id);
    void delete(ID id);
}
```

Giao diện này có thể hữu ích cho dữ liệu đơn giản, nhưng không thể hiện các khác biệt nghiệp vụ: cập nhật có điều kiện, xóa mềm, uniqueness, version conflict hoặc tìm kiếm theo phạm vi quyền. Nếu mọi dịch vụ phải tự áp dụng các quy tắc đó, logic sẽ bị phân tán.

### Giao diện thể hiện hợp đồng cụ thể

```java
import java.util.Optional;

public interface OrderRepository {
    void add(Order order);

    Optional<Order> findById(OrderId id);

    void save(Order order);

    void archive(OrderId id, ArchiveReason reason);
}
```

Đây là ví dụ minh họa, không phải bộ phương thức bắt buộc cho mọi dự án. `add` tạo mới; `findById` đọc; `save` lưu thay đổi của aggregate đã tồn tại; `archive` thể hiện hành vi lưu trữ thay vì xóa vật lý. Hợp đồng cần ghi rõ `save` có kiểm tra phiên bản hay không, `archive` phản hồi ra sao khi không tìm thấy và dữ liệu đã archive có còn xuất hiện trong truy vấn mặc định không.

### Repository và query service

Thao tác thay đổi aggregate thường cần tải đối tượng miền, thực thi quy tắc rồi lưu. Truy vấn báo cáo hoặc danh sách lớn có thể cần một mô hình đọc riêng để tránh tải toàn bộ aggregate.

Có thể tách:

- `OrderRepository` cho tải và lưu aggregate.
- `OrderQueryService` hoặc `OrderReadRepository` cho truy vấn danh sách, lọc, phân trang và projection.

Tách như vậy khi có lợi ích rõ ràng về trách nhiệm hoặc hiệu năng. Không cần tạo nhiều abstraction nếu ứng dụng nhỏ và một giao diện vẫn dễ hiểu.

## 10. Dùng TDD để xác định hợp đồng lưu trữ

Một cách thực hành là viết test cho hành vi nghiệp vụ trước, rồi mới quyết định repository cần phương thức nào. Test đầu tiên không cần biết database hoặc SQL.

### Ví dụ: hủy đơn chưa giao

Giả sử quy tắc đã thống nhất:

- Không tìm thấy đơn: báo `OrderNotFoundException`.
- Đơn `SHIPPED`: không được hủy; báo `OrderCannotBeCancelledException`.
- Đơn ở trạng thái `PAID`: có thể chuyển sang `CANCELLED` và lưu thay đổi.
- Không xóa bản ghi đơn hàng.

Một mô hình đơn giản:

```java
enum OrderStatus {
    PAID,
    SHIPPED,
    CANCELLED
}

record OrderId(String value) {}

final class Order {
    private final OrderId id;
    private OrderStatus status;

    Order(OrderId id, OrderStatus status) {
        this.id = id;
        this.status = status;
    }

    OrderId id() {
        return id;
    }

    OrderStatus status() {
        return status;
    }

    void cancel() {
        if (status != OrderStatus.PAID) {
            throw new OrderCannotBeCancelledException(id);
        }
        status = OrderStatus.CANCELLED;
    }
}
```

Repository:

```java
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

Dịch vụ:

```java
final class CancelOrderService {
    private final OrderRepository repository;

    CancelOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    void cancel(OrderId id) {
        Order order = repository.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));
        order.cancel();
        repository.save(order);
    }
}
```

Ví dụ này giữ quy tắc chuyển trạng thái trong `Order`, còn dịch vụ điều phối việc tìm và lưu. Trong dự án thực tế, các ngoại lệ và kiểu miền cần được định nghĩa phù hợp với hợp đồng của ứng dụng.

### Test hành vi khi hủy thành công

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CancelOrderServiceTest {
    @Mock
    OrderRepository repository;

    @Test
    void changesPaidOrderToCancelledAndSavesIt() {
        OrderId id = new OrderId("ORD-12");
        Order order = new Order(id, OrderStatus.PAID);
        when(repository.findById(id)).thenReturn(Optional.of(order));
        CancelOrderService service = new CancelOrderService(repository);

        service.cancel(id);

        assertEquals(OrderStatus.CANCELLED, order.status());
        verify(repository).save(order);
    }
}
```

Test này xác nhận dịch vụ tải đơn, thực hiện quy tắc miền và lưu aggregate đã thay đổi. Nó chưa xác nhận SQL hoặc mapping; điều đó sẽ thuộc test tích hợp của repository thật.

### Test khi đơn không tồn tại

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@Test
void reportsNotFoundAndDoesNotSaveWhenOrderIsMissing() {
    OrderId id = new OrderId("ORD-404");
    when(repository.findById(id)).thenReturn(Optional.empty());
    CancelOrderService service = new CancelOrderService(repository);

    assertThrows(OrderNotFoundException.class, () -> service.cancel(id));

    verify(repository, never()).save(org.mockito.ArgumentMatchers.any());
}
```

Test xác nhận không có thao tác lưu nếu không tìm thấy đơn. Có thể dùng `verifyNoMoreInteractions` nếu hợp đồng yêu cầu, nhưng không cần cấm mọi tương tác phụ trợ. Xác nhận đúng tác động quan trọng sẽ giúp test bền vững hơn.

### Test khi trạng thái không cho phép hủy

```java
@Test
void doesNotSaveOrderWhenItHasAlreadyShipped() {
    OrderId id = new OrderId("ORD-13");
    Order order = new Order(id, OrderStatus.SHIPPED);
    when(repository.findById(id)).thenReturn(Optional.of(order));
    CancelOrderService service = new CancelOrderService(repository);

    assertThrows(OrderCannotBeCancelledException.class, () -> service.cancel(id));

    verify(repository, never()).save(org.mockito.ArgumentMatchers.any());
    assertEquals(OrderStatus.SHIPPED, order.status());
}
```

Test này bảo vệ bất biến: đơn đã giao không bị đổi trạng thái hoặc ghi lại như một đơn đã hủy. Nếu nghiệp vụ yêu cầu ghi audit cho lần thử hủy thất bại, hợp đồng và test cần thể hiện tác động audit riêng.

## 11. Kiểm thử hợp đồng repository

Sau khi test dịch vụ xác định hành vi, cần kiểm tra adapter repository thật thực hiện đúng hợp đồng. Có thể xây dựng một nhóm contract test dùng chung cho các triển khai repository.

Ví dụ, một contract test có thể yêu cầu mọi implementation:

- `findById` trả `Optional.empty()` khi không tồn tại.
- `add` tạo bản ghi có thể đọc lại với cùng dữ liệu nghiệp vụ.
- `add` không ghi đè một ID đã tồn tại.
- `save` cập nhật đúng aggregate đã tồn tại.
- `save` xử lý bản ghi không tồn tại theo hợp đồng đã chọn.
- `archive` làm bản ghi biến mất khỏi truy vấn mặc định nhưng vẫn giữ lịch sử nếu chính sách yêu cầu.
- Cập nhật với version cũ trả conflict nếu repository hỗ trợ optimistic locking.

Một contract test cho thao tác tạo và đọc lại:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository createRepository();

    @Test
    void addedOrderCanBeFoundWithTheSameBusinessData() {
        OrderRepository repository = createRepository();
        Order order = new Order(new OrderId("ORD-21"), OrderStatus.PAID);

        repository.add(order);

        Order loaded = repository.findById(order.id()).orElseThrow();
        assertEquals(order.id(), loaded.id());
        assertEquals(order.status(), loaded.status());
    }
}
```

Một lớp test cụ thể có thể kế thừa contract và cung cấp repository thật với database thử nghiệm. Nếu có fake repository cho unit test, có thể chạy cùng contract để phát hiện fake không phản ánh hợp đồng; tuy nhiên, fake đạt không thay thế kiểm thử adapter với database thật.

### Test đơn vị và test tích hợp trả lời câu hỏi khác nhau

| Test | Câu hỏi |
|---|---|
| `CancelOrderServiceTest` với mock | Dịch vụ có tìm đơn, áp dụng quy tắc và yêu cầu lưu đúng lúc không? |
| Test miền của `Order` | Đơn có cho phép chuyển từ `PAID` sang `CANCELLED` và từ chối `SHIPPED` không? |
| Repository contract test với fake | Fake có tuân theo hợp đồng dự kiến của repository không? |
| Repository integration test với database thật | SQL, mapping, constraint, transaction và migration có đúng không? |

## 12. Làm rõ kết quả và lỗi của hợp đồng lưu trữ

Một hợp đồng tốt mô tả cả thành công lẫn thất bại. Không nên để tầng gọi tự suy đoán từ số dòng bị ảnh hưởng hoặc ngoại lệ kỹ thuật của driver.

### Kết quả tạo mới

Có thể trả ID mới, aggregate đã lưu hoặc kiểu kết quả cho biết bản ghi được tạo. Nếu ID do ứng dụng sinh trước, repository có thể chỉ xác nhận lưu thành công. Nếu ID do database sinh, cần trả ID đó để tầng ứng dụng tiếp tục sử dụng.

### Kết quả cập nhật

Có thể cần phân biệt:

- Cập nhật thành công.
- Không tìm thấy bản ghi.
- Phiên bản đã cũ hoặc có xung đột.
- Vi phạm constraint hoặc quy tắc nghiệp vụ.
- Lỗi hạ tầng tạm thời.

Không nên chuyển mọi lỗi thành `false` hoặc `null` nếu bên gọi cần xử lý khác nhau. Ngược lại, không cần tạo quá nhiều kiểu ngoại lệ nếu bên gọi không thể hoặc không cần phân biệt chúng.

### Lỗi kỹ thuật và lỗi nghiệp vụ

Repository hoặc adapter có thể chuyển lỗi kỹ thuật như lỗi kết nối, lỗi constraint hoặc timeout thành kiểu lỗi của ứng dụng. Tầng nghiệp vụ nên nhận một hợp đồng ổn định thay vì phụ thuộc trực tiếp vào mã lỗi của driver database.

Ví dụ, vi phạm email duy nhất có thể được ánh xạ thành `EmailAlreadyRegistered`, còn database không truy cập được có thể thành `PersistenceUnavailable`. Chỉ chuyển đổi khi adapter có đủ thông tin để phân biệt chính xác; không dựa vào việc phân tích chuỗi thông điệp lỗi không ổn định.

## 13. Quy trình TDD để xác định hợp đồng lưu trữ

Có thể thực hiện theo trình tự sau:

1. **Chọn hành vi người dùng:** viết một câu mô tả thao tác và kết quả quan sát được.
2. **Làm rõ quy tắc:** định danh, quyền, trạng thái, điều kiện trước, lỗi và tác động dữ liệu.
3. **Viết ví dụ kiểm thử:** bao gồm thành công, không tìm thấy, dữ liệu trùng, trạng thái không hợp lệ và xung đột nếu có.
4. **Chọn hợp đồng ứng dụng:** quyết định thao tác cần thiết và ngữ nghĩa của từng phương thức.
5. **Viết test miền/dịch vụ:** dùng đối tượng thật và fake/mock để xác nhận quy tắc không phụ thuộc database.
6. **Triển khai tối thiểu:** tạo repository hoặc adapter đáp ứng hợp đồng.
7. **Viết test tích hợp:** chạy adapter với database hoặc hệ thống lưu trữ tương thích để kiểm tra mapping, constraint và transaction.
8. **Refactor:** cải thiện tên, ranh giới và cấu trúc; giữ tất cả test liên quan xanh.
9. **Cập nhật hợp đồng:** khi yêu cầu nghiệp vụ thay đổi, sửa test và tài liệu trước khi thay đổi triển khai.

### Một danh sách test ban đầu cho hành vi hủy đơn

| Mã | Ví dụ | Kết quả mong đợi |
|---|---|---|
| ORD-CANCEL-01 | Đơn `PAID` được hủy | Trạng thái chuyển thành `CANCELLED`, thay đổi được lưu |
| ORD-CANCEL-02 | ID không tồn tại | Trả lỗi not-found, không lưu |
| ORD-CANCEL-03 | Đơn `SHIPPED` | Trả lỗi không thể hủy, trạng thái giữ nguyên |
| ORD-CANCEL-04 | Yêu cầu hủy lặp lại | Hành vi theo chính sách: idempotent hoặc conflict được quy định rõ |
| ORD-CANCEL-05 | Hai tiến trình cùng cập nhật | Không ghi đè thay đổi đồng thời; conflict được xử lý |
| ORD-CANCEL-06 | Lưu thất bại giữa transaction | Không để lại trạng thái dữ liệu một phần |

Không cần triển khai mọi trường hợp trong một phiên. Chọn lát cắt nhỏ có giá trị, giữ danh sách và bổ sung test khi hiểu thêm quy tắc.

## 14. Những sai lầm thường gặp

- **Thiết kế repository theo bảng trước khi hiểu nghiệp vụ:** tạo CRUD chung nhưng bỏ sót điều kiện và quyền. Bắt đầu từ hành vi, trạng thái và kết quả.
- **Dùng một `save` không rõ ngữ nghĩa:** người gọi không biết nó tạo mới, cập nhật hay upsert. Ghi rõ điều kiện trước và kết quả.
- **Coi xóa trên giao diện là hard delete:** làm mất lịch sử hoặc dữ liệu kiểm toán. Xác định archive, soft delete hay xóa vật lý.
- **Trả `null` khi không tìm thấy:** buộc mọi bên gọi xử lý null và dễ gây lỗi. Dùng `Optional`, collection rỗng hoặc kiểu kết quả rõ ràng.
- **Không quy định thứ tự truy vấn:** database có thể trả kết quả theo thứ tự khác nhau. Định nghĩa sort và khóa phụ ổn định.
- **Bỏ qua phạm vi tenant/quyền truy cập:** truy vấn có thể làm lộ dữ liệu. Đưa phạm vi truy cập vào hợp đồng đọc.
- **Cập nhật toàn bộ đối tượng khi chỉ muốn đổi một trường:** dữ liệu không gửi có thể bị ghi đè. Phân biệt replace và patch.
- **Dựa vào kiểm tra trước khi ghi để chống trùng:** hai tiến trình có thể cùng vượt qua kiểm tra. Dùng unique constraint và ánh xạ lỗi phù hợp.
- **Không xử lý lost update:** thay đổi mới bị ghi đè âm thầm. Dùng version, khóa hoặc chính sách đồng thời phù hợp.
- **Gửi message trước khi transaction commit:** consumer có thể nhận sự kiện cho dữ liệu chưa được lưu. Cân nhắc transactional outbox.
- **Chỉ test bằng mock:** không phát hiện lỗi SQL, migration hoặc mapping. Bổ sung repository integration test.
- **Dùng fake không tuân theo hợp đồng:** unit test xanh nhưng adapter thật hoạt động khác. Dùng contract test chung và kiểm thử adapter thật.

## 15. Checklist xác định hợp đồng lưu trữ

Trước khi chốt một hành vi lưu trữ, hãy kiểm tra:

- [ ] Hành vi nghiệp vụ và kết quả người dùng mong đợi đã rõ.
- [ ] Định danh, phạm vi tenant và quyền truy cập đã được xác định.
- [ ] Tạo mới, cập nhật, upsert và lưu aggregate có ngữ nghĩa riêng, không nhập nhằng.
- [ ] Trường bắt buộc, khóa duy nhất và trạng thái ban đầu được quy định.
- [ ] Hợp đồng tìm kiếm xác định cách xử lý không tìm thấy, bộ lọc và quyền xem.
- [ ] Thứ tự, phân trang và giới hạn truy vấn được xác định nếu cần.
- [ ] Cập nhật chỉ cho phép thay đổi các trường và trạng thái hợp lệ.
- [ ] Xung đột đồng thời và cách phát hiện ghi đè được xem xét.
- [ ] Xóa vật lý, xóa mềm, archive và lưu giữ dữ liệu được phân biệt rõ.
- [ ] Tính idempotent của thao tác lặp lại được xác định.
- [ ] Transaction bảo vệ những thay đổi cần nguyên tử.
- [ ] Tác động bên ngoài được phối hợp với transaction theo cách đáng tin cậy.
- [ ] Test đơn vị bảo vệ quy tắc miền và test tích hợp bảo vệ adapter lưu trữ.
- [ ] Lỗi kỹ thuật được ánh xạ sang hợp đồng ổn định mà bên gọi hiểu được.

Hợp đồng lưu trữ tốt bắt đầu từ hành vi nghiệp vụ và mô tả rõ dữ liệu được tạo, tìm, thay đổi hoặc loại bỏ trong những điều kiện nào. Khi xác định được ngữ nghĩa trước khi chọn CRUD hoặc SQL, nhóm có thể đặt quy tắc đúng ở miền và ứng dụng, giữ repository tập trung vào lưu trữ, đồng thời dùng TDD để bảo vệ cả hành vi lẫn tính toàn vẹn dữ liệu qua từng thay đổi.
