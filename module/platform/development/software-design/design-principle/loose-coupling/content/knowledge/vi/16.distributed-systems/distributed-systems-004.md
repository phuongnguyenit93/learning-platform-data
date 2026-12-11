# Liên kết dữ liệu khi các dịch vụ cùng truy cập một schema

Một hệ thống có thể được chia thành nhiều dịch vụ nhưng vẫn dùng chung một cơ sở dữ liệu hoặc cùng truy cập các bảng của một schema. Cách tổ chức này thường xuất hiện khi một ứng dụng lớn dần, khi nhiều nhóm cùng phát triển các phần chức năng hoặc khi hệ thống được tách dịch vụ từng bước. Các dịch vụ có thể có tiến trình, API và lịch triển khai riêng, nhưng nếu chúng cùng đọc và ghi những bảng dữ liệu giống nhau, chúng vẫn bị liên kết chặt ở tầng dữ liệu.

Một thay đổi cột, kiểu dữ liệu, quan hệ khóa ngoại hoặc ý nghĩa của một trường có thể làm hỏng nhiều dịch vụ cùng lúc. Một dịch vụ có thể ghi dữ liệu mà dịch vụ khác đang giả định có ý nghĩa khác; một migration có thể cần triển khai đồng thời với nhiều phiên bản ứng dụng; một truy vấn trực tiếp có thể bỏ qua quy tắc nghiệp vụ của dịch vụ sở hữu dữ liệu.

**Liên kết dữ liệu (data coupling) xuất hiện khi các thành phần phụ thuộc vào cấu trúc, cách biểu diễn hoặc ngữ nghĩa dữ liệu của nhau.** Khi nhiều dịch vụ cùng truy cập một schema, ranh giới dịch vụ ở tầng triển khai không còn tương ứng với quyền sở hữu dữ liệu. Bài học này giúp nhận diện các dạng liên kết đó, hiểu tác động lên thay đổi và triển khai, xác định quyền sở hữu bảng và quy tắc dữ liệu, rồi chọn cách giảm phụ thuộc phù hợp.

## 1. Dịch vụ độc lập nhưng dữ liệu dùng chung

Một dịch vụ thường được xem là độc lập khi có thể phát triển, triển khai và vận hành tương đối riêng. Tuy nhiên, quyền độc lập này bị hạn chế nếu nhiều dịch vụ cùng phụ thuộc một schema vật lý và cùng thay đổi dữ liệu trong đó.

Ví dụ một hệ thống thương mại điện tử có:

- Order Service quản lý đơn hàng.
- Payment Service quản lý thanh toán.
- Inventory Service quản lý tồn kho.
- Shipping Service quản lý vận chuyển.

Các dịch vụ có thể có API riêng, nhưng cùng dùng một database:

~~~mermaid
flowchart TD
    O["Order Service"]
    P["Payment Service"]
    I["Inventory Service"]
    S["Shipping Service"]
    DB[("Shared Database / Schema")]
    O --> DB
    P --> DB
    I --> DB
    S --> DB
~~~

Nếu Order Service đọc bảng payments để quyết định đơn đã thanh toán, Payment Service ghi trực tiếp cột order_status trong bảng orders, và Shipping Service join orders với payment_transactions, các dịch vụ đang chia sẻ một mô hình lưu trữ. Chúng phụ thuộc vào cấu trúc và cách hiểu dữ liệu của nhau.

### 1.1. Dùng chung máy chủ không nhất thiết là dùng chung quyền sở hữu

Nhiều schema có thể nằm trong cùng một database server mà vẫn có ranh giới sở hữu rõ. Ngược lại, nhiều dịch vụ có thể kết nối qua các connection string khác nhau nhưng vẫn cùng sửa một bảng.

Điều quan trọng không chỉ là số database hoặc số server. Hãy xem:

- dịch vụ nào quyết định cấu trúc và ý nghĩa của bảng;
- dịch vụ nào được phép ghi dữ liệu;
- dịch vụ nào chỉ đọc qua hợp đồng công khai;
- ai chịu trách nhiệm migration;
- ai bảo vệ các bất biến liên quan đến dữ liệu;
- một thay đổi schema cần phối hợp những consumer nào.

Một database vật lý dùng chung có thể là bước chuyển tiếp hợp lý, nhưng quyền sở hữu logic vẫn cần được phân định.

### 1.2. Ranh giới dịch vụ và ranh giới dữ liệu

Ranh giới dịch vụ mô tả trách nhiệm và giao tiếp giữa các thành phần. Ranh giới dữ liệu xác định ai có thẩm quyền tạo, thay đổi và bảo vệ dữ liệu.

Nếu ranh giới dịch vụ được tách nhưng ranh giới dữ liệu không được tách, hệ thống có thể mang hình thức microservices nhưng vẫn vận hành như một monolith ở tầng database. Một nhóm thay đổi schema có thể cần nhiều nhóm khác phối hợp, và việc triển khai độc lập trở nên khó khăn.

## 2. Các dạng liên kết khi cùng truy cập schema

Liên kết dữ liệu có thể xuất hiện ngay cả khi các dịch vụ không import mã nguồn của nhau.

### 2.1. Phụ thuộc cấu trúc bảng

Một dịch vụ truy vấn trực tiếp các cột của bảng do dịch vụ khác tạo:

~~~sql
SELECT o.order_id, o.status, p.captured_at
FROM orders o
JOIN payments p ON p.order_id = o.order_id
WHERE o.customer_id = :customer_id;
~~~

Truy vấn này phụ thuộc vào:

- tên bảng orders và payments;
- tên và kiểu các cột;
- khóa liên kết order_id;
- cách lưu trạng thái thanh toán;
- ý nghĩa của captured_at.

Nếu Payment Service đổi cấu trúc bảng hoặc chuẩn hóa giao dịch, truy vấn của Order hoặc Reporting có thể hỏng.

### 2.2. Phụ thuộc ngữ nghĩa dữ liệu

Hai dịch vụ có thể cùng đọc một cột status nhưng hiểu khác nhau:

- Order Service coi paid là đã nhận xác nhận thanh toán.
- Payment Service coi paid là đã thu tiền và đối soát xong.
- Reporting coi paid là đã được ủy quyền.

Kiểu dữ liệu vẫn là chuỗi và schema vẫn không đổi, nhưng ý nghĩa đã khác. Đây là liên kết ngữ nghĩa; nó thường khó phát hiện hơn lỗi tên cột.

### 2.3. Phụ thuộc ghi chéo

Một dịch vụ ghi vào bảng thuộc trách nhiệm của dịch vụ khác:

~~~sql
UPDATE orders
SET status = 'confirmed'
WHERE order_id = :order_id;
~~~

Nếu câu lệnh này được chạy bởi Payment Service, nó đang tự quyết định trạng thái của Order. Quy tắc xác nhận đơn có thể bị bỏ qua: kiểm tra quyền, tồn kho, điều kiện hủy hoặc transition hợp lệ.

Ghi chéo làm mờ quyền sở hữu và khiến mọi dịch vụ phải hiểu các bất biến của nhau.

### 2.4. Phụ thuộc khóa ngoại và join xuyên miền

Một schema chung có thể tạo khóa ngoại giữa bảng của nhiều dịch vụ. Điều này tạo liên kết ở mức database:

- migration một bảng có thể bị chặn bởi bảng khác;
- xóa hoặc đổi định danh ở một miền ảnh hưởng miền khác;
- transaction có thể bao trùm dữ liệu của nhiều dịch vụ;
- việc tách database sau này trở nên khó hơn.

Khóa ngoại hữu ích để bảo vệ toàn vẹn trong một ranh giới sở hữu. Nhưng khóa ngoại xuyên qua ranh giới dịch vụ cần được cân nhắc vì nó tạo phụ thuộc vật lý và vòng đời chung.

### 2.5. Phụ thuộc vào trigger, view và stored procedure

Một dịch vụ có thể dựa vào trigger hoặc view do nhóm khác tạo. Dù không đọc bảng gốc, nó vẫn phụ thuộc vào cách logic database được triển khai.

Ví dụ:

~~~sql
SELECT available_quantity
FROM inventory_availability_view
WHERE sku = :sku;
~~~

View có thể là một hợp đồng đọc được quản lý, nhưng chỉ khi chủ sở hữu cam kết cấu trúc, ngữ nghĩa và tương thích. Nếu view chỉ là chi tiết nội bộ và có thể đổi bất kỳ lúc nào, consumer vẫn bị liên kết.

### 2.6. Phụ thuộc thời điểm và transaction

Một dịch vụ có thể giả định rằng thay đổi của dịch vụ khác đã được commit ngay khi thấy một bản ghi hoặc một cờ. Các giả định về thứ tự ghi, transaction isolation và thời điểm dữ liệu nhìn thấy cũng là một dạng liên kết.

Nếu một transaction của ứng dụng cập nhật cả bảng Order và Payment, hai miền bị buộc vào cùng một đơn vị lưu trữ và cùng cách quản lý transaction. Khi tách dịch vụ, transaction phân tán không thể được giữ nguyên bằng cách đơn giản chuyển mỗi bảng sang một database khác.

## 3. Vì sao shared schema làm tăng tác động dây chuyền?

Khi nhiều dịch vụ cùng phụ thuộc một schema, thay đổi dữ liệu có phạm vi ảnh hưởng lớn hơn phạm vi code của dịch vụ thực hiện thay đổi.

### 3.1. Một migration có nhiều consumer

Giả sử Payment Service đổi cột amount từ số thực sang kiểu decimal chính xác hoặc đổi tên transaction_id thành provider_reference.

Những thành phần khác có thể bị ảnh hưởng:

- Order Service đọc amount để hiển thị tổng tiền.
- Reporting Service dùng transaction_id để đối soát.
- Reconciliation Job join bảng payment_transactions.
- Data Export Job đọc dữ liệu để gửi cho đối tác.

Nhóm Payment không thể chỉ sửa code của mình rồi triển khai nếu các consumer vẫn dùng schema cũ.

### 3.2. Triển khai cần theo thứ tự

Một thay đổi schema có thể đòi hỏi:

1. database migration;
2. triển khai consumer đọc được cả cấu trúc cũ và mới;
3. triển khai producer ghi cấu trúc mới;
4. backfill dữ liệu cũ;
5. xác nhận mọi consumer đã chuyển;
6. xóa cột hoặc đường tương thích cũ.

Nếu các dịch vụ phải triển khai cùng thời điểm, khả năng deploy độc lập bị giảm.

### 3.3. Thay đổi tưởng nhỏ có thể phá nhiều nhóm

Thay kiểu, thêm ràng buộc NOT NULL, đổi default hoặc thay ý nghĩa một enum có thể gây:

- lỗi truy vấn runtime;
- lỗi parse dữ liệu;
- dữ liệu mới bị consumer cũ từ chối;
- consumer cũ ghi giá trị không còn hợp lệ;
- migration khóa bảng hoặc làm chậm truy cập;
- dữ liệu lịch sử không thể đọc theo schema mới.

### 3.4. Rủi ro phối hợp tăng theo số consumer

Một bảng được nhiều dịch vụ truy cập trực tiếp tạo ra một tập consumer khó quan sát. Một nhóm có thể không biết một batch job hoặc báo cáo ngoài giờ đang đọc cột cũ.

Khi phụ thuộc không được công bố, việc đánh giá impact trở thành công việc dò tìm mã nguồn, log truy vấn và hỏi các nhóm khác. Đó là dấu hiệu hợp đồng dữ liệu chưa được quản lý.

## 4. Xác định quyền sở hữu dữ liệu

Giảm liên kết bắt đầu bằng việc xác định dịch vụ nào sở hữu dữ liệu và quy tắc của dữ liệu đó.

### 4.1. Data ownership

Một dịch vụ sở hữu dữ liệu khi nó chịu trách nhiệm:

- định nghĩa ý nghĩa và schema nội bộ;
- xác thực và bảo vệ bất biến;
- quyết định các thao tác ghi hợp lệ;
- quản lý vòng đời và migration;
- công bố cách truy cập cho consumer;
- quản lý thay đổi và tương thích.

Ví dụ:

| Dữ liệu | Chủ sở hữu đề xuất | Consumer có thể cần |
|---|---|---|
| Order status, line items | Order Service | Shipping, Reporting, Customer |
| Payment authorization, capture, refund | Payment Service | Order, Finance, Reporting |
| On-hand và reserved quantity | Inventory Service | Catalog, Checkout |
| Shipment và delivery status | Shipping Service | Order, Customer Notification |

Tên dịch vụ chỉ là ví dụ. Trong hệ thống thực tế, quyền sở hữu phải phản ánh ranh giới miền và trách nhiệm vận hành.

### 4.2. Một chủ sở hữu ghi, nhiều consumer đọc qua hợp đồng

Nguyên tắc hữu ích là mỗi tập dữ liệu có một chủ sở hữu có thẩm quyền ghi. Các dịch vụ khác không cập nhật trực tiếp bảng của chủ sở hữu.

Consumer có thể:

- gọi API hoặc port công khai để yêu cầu thay đổi;
- nhận integration event để biết sự thật đã xảy ra;
- duy trì read model riêng cho truy vấn;
- dùng view hoặc projection được công bố và quản lý như hợp đồng nếu có lý do.

Quyền đọc không tự động trao quyền ghi. Consumer cũng không nên tự suy ra rằng nó có thể thay đổi cột vì đã có quyền SELECT hoặc vì database credential cho phép.

### 4.3. Tách quyền database

Một bước thực tế là dùng database role riêng:

- role của Order Service chỉ có quyền ghi vào bảng Order sở hữu;
- role của Payment Service chỉ có quyền ghi vào bảng Payment sở hữu;
- consumer có thể có quyền đọc qua view hoặc API phù hợp;
- migration role được quản lý riêng và chỉ dùng trong quy trình triển khai.

Quyền database giúp ngăn một số thao tác ghi chéo ngoài ý muốn. Nhưng quyền truy cập không thay thế hợp đồng nghiệp vụ: một consumer có quyền đọc vẫn có thể phụ thuộc quá sâu vào schema.

### 4.4. Quyền sở hữu schema và quyền sở hữu database vật lý

Có thể bắt đầu bằng cách phân vùng schema hoặc bảng theo owner trong cùng database server. Mục tiêu là làm rõ ai có quyền thay đổi và ai chịu trách nhiệm.

Về lâu dài, nếu dịch vụ cần triển khai và mở rộng độc lập, có thể chuyển dữ liệu sang database riêng. Quyền sở hữu logic nên được xác định trước để việc tách vật lý không đòi hỏi viết lại mọi quy tắc.

## 5. Đọc dữ liệu của dịch vụ khác: khi nào chấp nhận được?

Không phải mọi truy cập đọc xuyên dịch vụ đều lập tức sai. Có những nhu cầu báo cáo, tìm kiếm hoặc phân tích cần kết hợp dữ liệu. Cần phân biệt đọc có hợp đồng với đọc trực tiếp cấu trúc nội bộ.

### 5.1. Đọc trực tiếp bảng nội bộ

Rủi ro cao khi consumer:

- query các bảng hoặc cột không được công bố;
- join nhiều bảng nội bộ của owner;
- phụ thuộc vào quy tắc chuẩn hóa và khóa ngoại;
- dùng trạng thái nội bộ để đưa ra quyết định ghi;
- tự tái tạo logic nghiệp vụ từ dữ liệu thô.

Các truy vấn này tạo ra consumer ẩn. Owner khó biết ai đang phụ thuộc và khó thay schema an toàn.

### 5.2. API truy vấn

Owner có thể cung cấp query API theo nhu cầu:

~~~http
GET /payments/PAY-42/status
~~~

Response:

~~~json
{
  "payment_id": "PAY-42",
  "status": "captured",
  "captured_amount": {
    "amount": "125.50",
    "currency": "USD"
  },
  "version": 4
}
~~~

API công bố một biểu diễn ổn định. Owner có thể thay bảng, index hoặc ORM mà không buộc caller sửa nếu hợp đồng vẫn giữ nguyên.

API truy vấn có chi phí mạng, độ trễ và khả năng không sẵn sàng. Nó phù hợp khi caller cần thông tin có thẩm quyền tại thời điểm quyết định. Không nên gọi API đồng bộ liên tục trong một màn hình hoặc báo cáo lớn mà không đánh giá cache, batching và khả năng truy vấn phù hợp.

### 5.3. Integration event và read model riêng

Nếu consumer cần dữ liệu để đọc nhanh hoặc tổng hợp, owner có thể phát sự kiện. Consumer duy trì projection riêng:

~~~mermaid
flowchart LR
    P["Payment Service"]
    E[("PaymentCaptured / PaymentRefunded")]
    B["Message Broker"]
    R["Reporting Service"]
    DB[("Reporting Read Model")]
    P --> E --> B --> R --> DB
~~~

Reporting đọc database của chính nó. Nó không join trực tiếp các bảng Payment. Schema của read model thuộc Reporting, còn event là hợp đồng đầu vào do Payment sở hữu.

Read model thường có eventual consistency. Consumer cần chấp nhận độ trễ hoặc dùng API có thẩm quyền khi cần quyết định tức thời.

### 5.4. View hoặc data product được quản lý

Một view có thể là hợp đồng đọc nếu:

- owner công bố schema và ngữ nghĩa;
- có chính sách version và tương thích;
- consumer chỉ có quyền đọc;
- có người chịu trách nhiệm khi thay đổi;
- view không phơi mọi bảng nội bộ.

Tương tự, một data product cho phân tích có thể được xuất qua warehouse hoặc lakehouse với schema và SLA rõ ràng. Nó phù hợp cho báo cáo, nhưng không nên tự động trở thành nguồn quyết định giao dịch nếu độ mới dữ liệu không được bảo đảm.

## 6. Ghi dữ liệu vào dịch vụ khác: vì sao nguy hiểm hơn?

Ghi trực tiếp thường nguy hiểm hơn đọc vì nó có thể bỏ qua các bất biến, phân quyền và quy trình của owner.

### 6.1. Bỏ qua quy tắc nghiệp vụ

Ví dụ, Shipping Service cập nhật:

~~~sql
UPDATE orders
SET status = 'shipped'
WHERE order_id = :order_id;
~~~

Order Service có thể cần kiểm tra:

- đơn đã được xác nhận;
- fulfillment đã được chuẩn bị;
- shipment thuộc đúng đơn;
- đơn chưa bị hủy;
- quyền và bằng chứng bàn giao hợp lệ.

Nếu Shipping ghi trực tiếp, các quy tắc này có thể bị bỏ qua.

### 6.2. Cập nhật qua command/API của owner

Shipping có thể gửi:

~~~json
{
  "command_type": "RecordShipmentDispatched",
  "order_id": "ORD-42",
  "shipment_id": "SHIP-19",
  "dispatched_at": "2026-12-11T10:15:00Z"
}
~~~

Order Service xác thực command, kiểm tra trạng thái và quyền, sau đó cập nhật dữ liệu của chính nó và phát OrderShipmentDispatched nếu transition thành công.

Tên command và event nên thuộc hợp đồng ứng dụng. Không để caller truyền tên bảng, cột hoặc SQL.

### 6.3. Không chia sẻ quyền ghi chỉ vì cần hiệu năng

Nếu API đồng bộ tạo độ trễ, hãy xem xét:

- batch command;
- bulk endpoint có hợp đồng;
- event hoặc command bất đồng bộ;
- projection/read model;
- cache có chính sách invalidation rõ;
- thiết kế lại ranh giới sở hữu.

Trao quyền ghi trực tiếp cho consumer có thể giảm một lần gọi trong ngắn hạn nhưng làm tăng chi phí thay đổi và rủi ro nhất quán về lâu dài.

## 7. Khóa ngoại và transaction xuyên dịch vụ

Khóa ngoại và transaction database là công cụ mạnh trong một ranh giới dữ liệu. Khi chúng nối nhiều dịch vụ, chúng có thể tạo liên kết vật lý khó tháo gỡ.

### 7.1. Khóa ngoại xuyên dịch vụ

Ví dụ:

~~~sql
CREATE TABLE payments (
    payment_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    CONSTRAINT fk_payment_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
~~~

Nếu Payment Service và Order Service có quyền sở hữu riêng nhưng database buộc bảng payments tham chiếu trực tiếp bảng orders, migration và vòng đời dữ liệu của hai dịch vụ bị gắn với nhau.

Một lựa chọn là lưu OrderId như một tham chiếu có kiểu trong dữ liệu Payment, kiểm tra sự tồn tại qua hợp đồng hoặc quy trình nghiệp vụ tại thời điểm tạo. Điều này chuyển bảo đảm từ khóa ngoại xuyên database sang logic của owner và giao thức giữa các dịch vụ.

Không nên loại bỏ mọi khóa ngoại trong một ứng dụng dùng chung database chỉ vì muốn theo kiến trúc microservices. Trong một module hoặc bounded context có cùng owner, khóa ngoại vẫn có thể bảo vệ toàn vẹn rất hữu ích. Hãy tránh ràng buộc vật lý xuyên qua ranh giới cần triển khai độc lập.

### 7.2. Transaction bao trùm nhiều dịch vụ

Nếu một transaction cập nhật Order, Payment và Inventory cùng lúc, ba dịch vụ thực chất đang phụ thuộc vào một transaction database chung.

Khi tách database:

- không thể giữ nguyên một transaction ACID cục bộ trên nhiều database độc lập;
- lỗi giữa chừng có thể để lại trạng thái từng phần;
- cần thiết kế quy trình bất đồng bộ và hành động bù trừ;
- trạng thái pending và kết quả chưa xác định cần được quản lý.

Một giao dịch nhiều dịch vụ thường cần saga hoặc process manager thay vì giả định có thể commit/rollback tất cả như một transaction duy nhất.

### 7.3. Ranh giới transaction thuộc owner

Owner nên kiểm soát transaction bảo vệ các bất biến dữ liệu của mình. Consumer yêu cầu hành động qua API/command; owner tự quyết định cách đọc, khóa, cập nhật và commit.

Không để caller mở transaction trên connection của owner hoặc tự quản lý ORM session của dịch vụ khác. Điều đó làm lộ chi tiết lưu trữ và gắn vòng đời hai dịch vụ.

## 8. Schema evolution khi có nhiều consumer

Ngay cả khi có owner rõ ràng, schema vẫn cần tiến hóa. Nếu nhiều consumer phụ thuộc vào dữ liệu công bố, thay đổi phải được quản lý như thay đổi API.

### 8.1. Thay đổi tương thích

Một số thay đổi có thể ít rủi ro nếu consumer cũ không bị ảnh hưởng:

- thêm cột nullable;
- thêm bảng nội bộ mới;
- thêm index;
- thêm trường tùy chọn vào view hoặc event;
- thêm enum mới nếu consumer có cách xử lý giá trị chưa biết.

Nhưng tính tương thích phụ thuộc cách consumer truy vấn và parse. Một câu SELECT * hoặc một ORM model ánh xạ toàn bộ bảng có thể bị ảnh hưởng ngay cả khi chỉ thêm cột.

### 8.2. Thay đổi phá vỡ

Những thay đổi thường phá consumer:

- xóa hoặc đổi tên cột;
- đổi kiểu hoặc độ chính xác;
- đổi ý nghĩa trường;
- thêm NOT NULL không có default hoặc backfill;
- thay enum và cách biểu diễn trạng thái;
- thay khóa chính hoặc quan hệ;
- thay đổi thời điểm dữ liệu được ghi;
- đổi cách tính trường tổng hợp.

Đổi ngữ nghĩa mà giữ nguyên tên và kiểu vẫn có thể phá hợp đồng.

### 8.3. Expand-contract migration

Một kỹ thuật thường dùng để triển khai thay đổi schema tương thích qua nhiều phiên bản:

1. **Expand:** thêm cột hoặc cấu trúc mới, giữ cấu trúc cũ.
2. **Dual compatibility:** ứng dụng mới có thể đọc cấu trúc cũ và mới; ghi theo quy tắc chuyển tiếp được xác định.
3. **Backfill:** chuyển dữ liệu lịch sử sang cấu trúc mới.
4. **Switch:** chuyển consumer và producer sang cấu trúc mới.
5. **Observe:** xác nhận không còn consumer hợp lệ dùng cấu trúc cũ.
6. **Contract:** xóa cột hoặc đường tương thích cũ trong một lần triển khai sau.

~~~mermaid
flowchart LR
    A["Expand schema"]
    B["Deploy compatible code"]
    C["Backfill old data"]
    D["Switch consumers/writers"]
    E["Verify no old usage"]
    F["Contract old schema"]
    A --> B --> C --> D --> E --> F
~~~

Trong hệ thống có nhiều dịch vụ, owner phải biết consumer nào còn sử dụng cấu trúc cũ. Nếu không có danh sách consumer hoặc telemetry truy cập, không thể xác nhận an toàn để xóa.

### 8.4. Thay đổi nhiều bước cần hợp đồng chuyển tiếp

Nếu consumer cũ chỉ hiểu cột cũ còn producer mới chỉ ghi cột mới, triển khai theo thứ tự sai có thể làm mất dữ liệu hoặc gây lỗi. Hãy xác định rõ:

- phiên bản ứng dụng nào đọc được cấu trúc nào;
- phiên bản nào ghi trường nào;
- dual-write có được dùng không và cách tránh lệch dữ liệu;
- backfill có thể chạy lặp an toàn không;
- khi nào ngừng ghi cột cũ;
- điều kiện nào cho phép xóa cột.

Dual-write có rủi ro hai bản sao không đồng bộ. Nếu phải dùng, cần nguồn có thẩm quyền, cơ chế reconciliation và thời hạn kết thúc.

## 9. Phương án giảm liên kết dữ liệu

Không có một phương án phù hợp cho mọi hệ thống. Hãy chọn theo loại truy cập, độ mới dữ liệu, khối lượng và mức độc lập triển khai cần đạt.

### 9.1. Database riêng theo dịch vụ

Mỗi dịch vụ sở hữu database hoặc schema riêng, không cho dịch vụ khác đọc/ghi bảng nội bộ.

Ưu điểm:

- quyền sở hữu dữ liệu rõ;
- migration có phạm vi hẹp;
- công nghệ lưu trữ có thể khác nhau;
- giảm truy vấn và transaction xuyên dịch vụ.

Đánh đổi:

- cần API hoặc event để chia sẻ dữ liệu;
- truy vấn kết hợp trở nên phức tạp hơn;
- eventual consistency xuất hiện trong một số luồng;
- vận hành backup, monitoring và migration nhiều database tốn công hơn.

Database riêng không nhất thiết là một máy chủ vật lý riêng. Điều quan trọng là ranh giới truy cập và quyền sở hữu được thực thi.

### 9.2. API của owner

Consumer gọi API để đọc hoặc yêu cầu thay đổi. Đây là lựa chọn phù hợp khi cần dữ liệu có thẩm quyền hoặc kết quả nghiệp vụ tức thời.

Ưu điểm:

- owner kiểm soát validation và bất biến;
- schema lưu trữ được che giấu;
- lỗi và quyền truy cập có hợp đồng;
- có thể thay đổi database nội bộ.

Đánh đổi:

- độ trễ mạng và khả năng không sẵn sàng;
- cần quản lý version API;
- truy vấn nhiều bản ghi có thể cần batching hoặc query API chuyên dụng.

### 9.3. Integration event và projection

Owner phát sự kiện khi dữ liệu thay đổi; consumer xây read model riêng.

Ưu điểm:

- giảm truy vấn đồng bộ giữa các dịch vụ;
- consumer tối ưu dữ liệu theo nhu cầu;
- owner không phải công bố bảng nội bộ;
- consumer có thể tiếp tục đọc khi owner tạm thời không sẵn sàng, nếu projection đã được cập nhật.

Đánh đổi:

- dữ liệu có độ trễ;
- cần idempotency và xử lý sự kiện sai thứ tự;
- schema event phải được quản lý;
- cần cơ chế rebuild hoặc reconcile projection.

### 9.4. Read replica hoặc data warehouse

Một bản sao đọc hoặc kho dữ liệu có thể phục vụ báo cáo, phân tích và truy vấn tổng hợp.

Điều kiện:

- mục đích chỉ đọc và độ mới được công bố;
- consumer không dùng bản sao làm nơi ghi;
- schema phân tích có owner và version;
- dữ liệu nhạy cảm được kiểm soát;
- không nhầm số liệu trễ với trạng thái giao dịch có thẩm quyền.

Read replica giảm tải database chính nhưng không tự giải quyết coupling nếu consumer vẫn phụ thuộc trực tiếp schema nội bộ. Cần có hợp đồng dữ liệu và quyền sở hữu cho bản sao.

### 9.5. Shared schema có kiểm soát như bước chuyển tiếp

Nếu chưa thể tách database ngay, có thể giảm rủi ro bằng cách:

- chỉ định owner cho từng bảng;
- cấm dịch vụ khác ghi vào bảng không sở hữu;
- công bố view hoặc API đọc có schema ổn định;
- quản lý migration qua owner;
- theo dõi consumer và truy vấn trực tiếp;
- cấm SELECT * trong consumer;
- version hóa hợp đồng đọc;
- tách role database và quyền migration;
- có kế hoạch loại bỏ truy cập trực tiếp theo từng consumer.

Đây là cách cải thiện dần. Nó không tự tạo ra độc lập triển khai hoàn toàn nếu consumer vẫn phụ thuộc schema chung.

## 10. Tránh những cách chia sẻ dữ liệu gây liên kết ngầm

Một số cách làm có vẻ tiện lợi nhưng thường làm ranh giới khó bảo vệ.

### 10.1. Shared ORM model

Nhiều dịch vụ import cùng một package chứa ORM entity. Khi một nhóm đổi field, relationship hoặc annotation, mọi dịch vụ phải cập nhật package và có thể phải triển khai đồng bộ.

Thay vì chia sẻ ORM model, hãy:

- giữ model lưu trữ nội bộ trong owner;
- công bố DTO hoặc schema hợp đồng riêng;
- chuyển đổi ORM model sang kiểu công khai tại adapter;
- để consumer định nghĩa read model của riêng nó.

### 10.2. Shared database utility có quyền ghi mọi bảng

Một thư viện DatabaseHelper dùng chung có thể cho mọi dịch vụ truy cập bất kỳ bảng nào. Nó che giấu quyền sở hữu và khiến việc audit phụ thuộc khó khăn.

Hãy giới hạn credential, repository và API theo owner. Thư viện kết nối chung chỉ nên cung cấp cơ chế kỹ thuật, không trao quyền nghiệp vụ rộng.

### 10.3. Consumer dùng tên cột như API

Nếu một nhóm nói rằng orders.payment_status là hợp đồng vì nhiều dịch vụ đang đọc nó, hãy xác định ai đã công bố và cam kết duy trì trường đó. Một cột nội bộ không tự trở thành API chỉ vì được dùng rộng.

Hợp đồng cần có chủ sở hữu, schema, ngữ nghĩa, version và cách deprecate.

### 10.4. Dùng join xuyên schema để tránh API

Join có thể rất tiện cho báo cáo nhưng khiến consumer phụ thuộc cấu trúc nhiều miền. Nếu nhu cầu là báo cáo, hãy cân nhắc data product hoặc projection được quản lý. Nếu nhu cầu là quyết định giao dịch, hãy gọi owner có thẩm quyền.

### 10.5. Dùng trigger để cập nhật dữ liệu dịch vụ khác

Trigger có thể thực hiện tác dụng phụ âm thầm khi bảng thay đổi. Người viết application code khó thấy toàn bộ chuỗi tác động và khó kiểm thử quy tắc liên dịch vụ.

Nếu cần thông báo thay đổi, hãy dùng outbox hoặc cơ chế sự kiện có hợp đồng và quan sát được. Trigger vẫn có thể hữu ích cho bất biến cục bộ trong phạm vi owner.

## 11. Ví dụ tổng hợp: tách quyền sở hữu Order và Payment

Giả sử ban đầu cả hai dịch vụ dùng chung bảng:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    total DECIMAL(18, 2) NOT NULL,
    payment_status VARCHAR(30) NOT NULL,
    payment_reference VARCHAR(100)
);

CREATE TABLE payments (
    payment_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    provider_status VARCHAR(40) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL
);
~~~

Order Service cập nhật payment_status; Payment Service cập nhật order.status; Reporting join cả hai bảng; một job đối soát đọc provider_status. Cả hai dịch vụ đều biết schema và trạng thái của nhau.

### 11.1. Xác định owner

- Order Service sở hữu orders.status, total và quy tắc vòng đời đơn.
- Payment Service sở hữu payment lifecycle, provider reference và trạng thái thu/hoàn tiền.
- Reporting sở hữu read model báo cáo.

Order Service không nên ghi bảng payments; Payment Service không nên ghi orders.status.

### 11.2. Chuyển giao qua hợp đồng

Payment Service phát integration event:

~~~json
{
  "event_type": "PaymentCaptured",
  "schema_version": 1,
  "event_id": "evt-pay-42",
  "payment_id": "PAY-42",
  "order_id": "ORD-42",
  "amount": {
    "amount": "125.50",
    "currency": "USD"
  },
  "captured_at": "2026-12-11T10:15:00Z"
}
~~~

Order Service nhận event, kiểm tra payment có khớp đơn và transition hiện tại cho phép xác nhận hay không. Nếu hợp lệ, Order cập nhật trạng thái của chính nó và phát OrderConfirmed.

Reporting nhận cả hai event và cập nhật projection riêng. Nó không cần join trực tiếp bảng giao dịch nội bộ.

### 11.3. Luồng dữ liệu sau khi tách

~~~mermaid
flowchart TD
    P["Payment Service"]
    PD[("Payment Database")]
    E1[("PaymentCaptured")]
    B["Broker"]
    O["Order Service"]
    OD[("Order Database")]
    E2[("OrderConfirmed")]
    R["Reporting Service"]
    RD[("Reporting Read Model")]
    P --> PD
    P --> E1
    E1 --> B
    B --> O
    O --> OD
    O --> E2
    E2 --> B
    B --> R
    E1 --> R
    R --> RD
~~~

Mỗi dịch vụ ghi dữ liệu do mình sở hữu. Giao tiếp qua event có hợp đồng. Reporting kết hợp dữ liệu trong read model riêng.

### 11.4. Những gì thay đổi về tính nhất quán

Trước đây, một transaction database có thể cập nhật hai bảng cùng lúc. Sau khi tách, PaymentCaptured có thể đến trễ hoặc được giao lại. Order cần:

- trạng thái chờ thanh toán;
- idempotent event handler;
- kiểm tra amount và order_id;
- transition guard;
- version để tránh ghi đè;
- quy trình xử lý event không hợp lệ hoặc đến muộn.

Đổi lại, Payment và Order có thể triển khai schema nội bộ độc lập hơn. Hệ thống chấp nhận độ trễ giao tiếp và cần xử lý nhất quán cuối cùng.

## 12. Kế hoạch chuyển từ shared schema

Tách schema đang được nhiều dịch vụ sử dụng cần tiến hành theo từng bước. Không nên xóa quyền truy cập trực tiếp trước khi biết consumer nào còn phụ thuộc.

### 12.1. Khảo sát phụ thuộc

Lập danh sách:

- dịch vụ và batch job truy cập từng bảng;
- truy vấn SELECT, INSERT, UPDATE và DELETE;
- view, trigger, stored procedure và foreign key;
- ORM model hoặc package schema được chia sẻ;
- transaction bao trùm nhiều miền;
- báo cáo, export và công cụ vận hành;
- các trường được dùng như hợp đồng ngầm.

Có thể dùng log truy vấn, tracing, tìm kiếm code và trao đổi với owner. Đừng chỉ dựa vào danh sách service đã biết; job định kỳ hoặc script thủ công có thể là consumer ẩn.

### 12.2. Chỉ định owner và chính sách truy cập

Với mỗi bảng hoặc tập dữ liệu, xác định:

- owner;
- quyền ghi;
- quyền đọc;
- hợp đồng đọc công khai;
- migration owner;
- consumer và mức độ quan trọng;
- thời hạn hoặc lộ trình loại bỏ truy cập trực tiếp.

### 12.3. Tạo hợp đồng thay thế

Chọn API, integration event, read model hoặc data product theo nhu cầu. Định nghĩa schema, ngữ nghĩa, version, SLA và lỗi.

Không tạo một API generic trả nguyên row chỉ để thay truy vấn SQL. Hợp đồng cần phản ánh nhu cầu của consumer.

### 12.4. Chuyển consumer từng bước

Một lộ trình:

1. Tạo API hoặc event mới.
2. Consumer bắt đầu đọc hợp đồng mới.
3. So sánh kết quả mới và cũ trong giai đoạn chuyển tiếp nếu cần.
4. Chuyển quyết định nghiệp vụ sang owner.
5. Thu hồi quyền truy cập trực tiếp của consumer.
6. Theo dõi truy vấn còn lại và xử lý consumer bị bỏ sót.
7. Xóa view, cột hoặc đường truy cập cũ khi an toàn.

### 12.5. Chuyển dữ liệu và duy trì tính nhất quán

Nếu chuyển dữ liệu sang database mới:

- xác định nguồn có thẩm quyền trong từng giai đoạn;
- dùng snapshot và change data capture (CDC) nếu phù hợp;
- có thể cần dual-write trong thời gian ngắn, nhưng phải kiểm soát lệch dữ liệu;
- chạy reconciliation để phát hiện sai khác;
- xác định thời điểm cutover và khả năng rollback;
- kiểm tra backup, restore và quyền truy cập.

CDC có thể hỗ trợ di chuyển hoặc xây projection, nhưng không tự tạo ra hợp đồng nghiệp vụ. Consumer không nên phụ thuộc trực tiếp vào log thay đổi database như thể nó là domain event nếu schema và ngữ nghĩa không được quản lý.

### 12.6. Xóa đường truy cập cũ

Chỉ xóa quyền đọc/ghi trực tiếp khi:

- mọi consumer đã được xác định;
- consumer quan trọng đã chuyển;
- telemetry không còn truy cập cũ trong khoảng thời gian phù hợp;
- job định kỳ và tác vụ vận hành đã được kiểm tra;
- owner có thể hỗ trợ hợp đồng mới;
- quy trình phục hồi và đối soát đã được xác nhận.

## 13. Đánh đổi và giới hạn

Giảm liên kết dữ liệu không có nghĩa mọi truy vấn đều phải qua HTTP hoặc mọi bảng phải nằm trên một server riêng.

### 13.1. Chi phí API

API thêm độ trễ, retry, xác thực, versioning và khả năng không sẵn sàng. Nếu một trang cần hàng trăm truy vấn nhỏ, thiết kế API từng bản ghi có thể không phù hợp. Có thể cần query API, batch hoặc projection.

### 13.2. Eventual consistency

Event và read model giúp giảm phụ thuộc đồng bộ nhưng dữ liệu consumer có thể trễ. Không dùng projection trễ để quyết định thao tác cần dữ liệu có thẩm quyền ngay lúc ghi.

### 13.3. Chi phí vận hành

Nhiều database, broker, consumer và projection tăng yêu cầu monitoring, backup, schema management và xử lý lỗi. Tách dịch vụ cần lợi ích tương xứng với chi phí.

### 13.4. Shared database có thể phù hợp trong một số giai đoạn

Một ứng dụng modular monolith hoặc hệ thống đang chuyển đổi có thể dùng chung database vật lý. Điều quan trọng là:

- module có quyền sở hữu bảng rõ;
- không ghi chéo;
- truy cập xuyên module qua API nội bộ hoặc query contract;
- migration được quản lý;
- có thể kiểm tra dependency;
- không giả định việc dùng chung database đồng nghĩa với quyền truy cập tự do.

Một database server chung với schema và quyền sở hữu được quản lý có thể là bước trung gian. Nó vẫn có giới hạn về độc lập triển khai nếu các module phụ thuộc cùng transaction hoặc schema vật lý.

## 14. Kiểm thử và quan sát liên kết dữ liệu

Ranh giới dữ liệu cần được bảo vệ bằng kiểm thử và telemetry, không chỉ bằng tài liệu.

### 14.1. Architecture test

Kiểm tra module không import ORM model hoặc repository nội bộ của module khác. Với service riêng, kiểm tra package hoặc API client không truy cập schema nội bộ.

### 14.2. Database permission test

Xác nhận role của từng dịch vụ chỉ có quyền ghi vào bảng thuộc owner. Có thể kiểm tra bằng integration test hoặc kiểm tra cấu hình triển khai.

### 14.3. Contract test

Kiểm tra API hoặc event:

- trường bắt buộc và kiểu;
- đơn vị và ý nghĩa;
- lỗi và trạng thái;
- version và khả năng tương thích;
- dữ liệu nhạy cảm không bị công bố.

### 14.4. Migration test

Kiểm tra:

- migration có thể chạy trên dữ liệu thực tế với kích thước gần production;
- phiên bản ứng dụng cũ và mới có tương thích trong giai đoạn chuyển tiếp;
- backfill có thể chạy lại;
- rollback hoặc kế hoạch phục hồi được xác định;
- lock và thời gian migration không gây gián đoạn vượt giới hạn.

### 14.5. Theo dõi consumer ẩn

Có thể quan sát:

- truy vấn theo database role;
- bảng và cột được truy cập;
- endpoint hoặc event consumer đang dùng;
- lỗi schema và lỗi parse;
- version của consumer;
- truy cập trực tiếp còn lại sau khi công bố hợp đồng mới.

Telemetry giúp xác nhận việc loại bỏ phụ thuộc thực tế, thay vì dựa vào giả định rằng không ai còn dùng cột cũ.

## 15. Những sai lầm thường gặp

### 15.1. Coi nhiều service là đã tách dữ liệu

Tách tiến trình và repository không có nghĩa quyền sở hữu dữ liệu đã tách. Nếu mọi service cùng sửa bảng, coupling vẫn còn.

### 15.2. Chia sẻ ORM entity giữa các service

Shared entity làm schema nội bộ trở thành hợp đồng ngầm và buộc nhiều nhóm nâng cấp cùng nhau. Hãy công bố DTO/schema theo nhu cầu và giữ ORM model trong owner.

### 15.3. Cho phép consumer ghi bảng owner

Ghi chéo bỏ qua bất biến và làm mờ trách nhiệm. Dùng command/API hoặc event workflow để owner kiểm soát transition.

### 15.4. Dùng read replica như giải pháp coupling hoàn chỉnh

Replica giảm tải nhưng không che giấu schema nếu consumer vẫn query trực tiếp các bảng nội bộ. Cần hợp đồng đọc và quyền sở hữu.

### 15.5. Dùng CDC thay cho event nghiệp vụ mà không ánh xạ

CDC phản ánh thay đổi dữ liệu lưu trữ. Nó có thể chứa update kỹ thuật, thứ tự và cấu trúc phụ thuộc database. Nếu consumer cần sự thật nghiệp vụ, hãy ánh xạ và công bố integration event có ngữ nghĩa.

### 15.6. Xóa khóa ngoại mà không thay thế bảo đảm

Loại bỏ FK xuyên dịch vụ có thể giảm liên kết vật lý nhưng cần xác định cách kiểm tra tham chiếu, xử lý dữ liệu mồ côi và xóa theo vòng đời. Không được bỏ bảo đảm toàn vẹn mà không có cơ chế thay thế.

### 15.7. Tách database trước khi xác định owner

Nếu chưa rõ ai sở hữu dữ liệu, việc tách vật lý có thể chỉ chuyển vấn đề thành nhiều API chồng chéo. Hãy xác định quyền sở hữu và hợp đồng trước.

### 15.8. Dual-write kéo dài

Ghi hai nơi trong thời gian dài tạo rủi ro dữ liệu lệch và khó biết nguồn có thẩm quyền. Dual-write cần thời hạn, reconciliation và kế hoạch kết thúc.

### 15.9. Dùng event cho mọi truy vấn

Event phù hợp để thông báo thay đổi, không phải lúc nào cũng thay thế query có thẩm quyền. Chọn API, projection hoặc event theo yêu cầu độ mới và quyết định của consumer.

## 16. Quy trình review shared schema

Khi đánh giá một hệ thống có nhiều dịch vụ cùng truy cập schema, hãy:

1. **Lập bản đồ truy cập:** xác định service, job và công cụ đọc/ghi từng bảng.
2. **Xác định owner:** gán trách nhiệm schema, bất biến, migration và hỗ trợ cho từng tập dữ liệu.
3. **Phân loại truy cập:** đọc, ghi, join, FK, trigger, view, stored procedure và transaction xuyên miền.
4. **Tìm hợp đồng ngầm:** cột, enum, default, đơn vị và trạng thái được consumer sử dụng.
5. **Đánh giá tác động:** xác định consumer nào phải thay đổi khi schema tiến hóa.
6. **Chọn hợp đồng thay thế:** API, event, projection, view được quản lý hoặc data product.
7. **Chặn ghi chéo:** dùng quyền database và quy tắc kiến trúc để thực thi owner.
8. **Lập lộ trình migration:** expand-contract, backfill, cutover, reconciliation và deprecation.
9. **Kiểm thử:** contract, permission, migration, architecture và integration.
10. **Theo dõi:** xác nhận consumer cũ đã ngừng truy cập trước khi xóa cấu trúc.

## 17. Checklist review

Trước khi chấp nhận một thiết kế dữ liệu dùng chung, hãy hỏi:

- [ ] Mỗi bảng hoặc tập dữ liệu có owner rõ ràng?
- [ ] Chỉ owner có quyền ghi và thay đổi schema?
- [ ] Consumer có đọc qua hợp đồng được công bố?
- [ ] Có truy vấn trực tiếp vào bảng hoặc cột nội bộ không?
- [ ] Có join, foreign key hoặc transaction xuyên qua ranh giới dịch vụ không?
- [ ] Ý nghĩa trường, đơn vị và trạng thái có được định nghĩa?
- [ ] Migration có thể triển khai khi các service đang ở nhiều phiên bản?
- [ ] Có danh sách consumer và quy trình deprecation?
- [ ] Read model có owner riêng và mức eventual consistency rõ?
- [ ] API hoặc event có version và contract test?
- [ ] Quyền database có ngăn ghi chéo?
- [ ] Có kiểm tra job, báo cáo và consumer ẩn?
- [ ] Có kế hoạch backfill, reconciliation và cutover nếu tách dữ liệu?
- [ ] Đã cân nhắc chi phí vận hành so với lợi ích độc lập?

## 18. Ghi nhớ

- Nhiều dịch vụ cùng truy cập một schema có thể tạo coupling dù chúng triển khai ở các tiến trình riêng.
- Phụ thuộc có thể nằm ở cấu trúc bảng, ý nghĩa trường, ghi chéo, khóa ngoại, view, trigger và transaction.
- Một chủ sở hữu có thẩm quyền nên quản lý schema, bất biến, migration và quyền ghi của dữ liệu.
- Consumer đọc qua API, integration event, projection hoặc data product có hợp đồng; không dựa vào bảng nội bộ như một API ngầm.
- Ghi trực tiếp vào bảng của dịch vụ khác làm mờ quyền sở hữu và có thể bỏ qua quy tắc nghiệp vụ.
- Schema evolution cần version, expand-contract, backfill, consumer inventory và lộ trình loại bỏ cấu trúc cũ.
- Database riêng, API, event và read model có các đánh đổi về độ trễ, tính nhất quán và vận hành.
- Shared schema có thể là bước chuyển tiếp nếu owner, quyền truy cập và hợp đồng được quản lý rõ.

Khi quyền sở hữu dữ liệu và hợp đồng truy cập được xác định tường minh, các dịch vụ có thể thay đổi cấu trúc lưu trữ nội bộ với ít tác động dây chuyền hơn. Việc tách dịch vụ khi đó phản ánh cả trách nhiệm nghiệp vụ lẫn quyền kiểm soát dữ liệu, thay vì chỉ tách tiến trình nhưng vẫn chia sẻ cùng một mô hình lưu trữ.
