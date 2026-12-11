# Đánh giá phụ thuộc do dùng chung bảng, schema và truy vấn

**Chương:** Phụ thuộc dữ liệu  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Nhiều module có thể được tách thành các package hoặc service riêng nhưng vẫn liên kết chặt với nhau qua cơ sở dữ liệu. Một module đọc trực tiếp bảng do module khác sở hữu, một truy vấn join nhiều bảng thuộc các miền nghiệp vụ khác nhau, hoặc nhiều nhóm cùng sửa một schema có thể khiến thay đổi dữ liệu lan rộng. Khi tên cột, ý nghĩa trạng thái, khóa ngoại hay cách tổ chức bảng thay đổi, các bên tiêu thụ phải cập nhật theo.

Dùng chung cơ sở dữ liệu không tự động là thiết kế xấu. Một ứng dụng đơn khối có thể dùng chung database và vẫn có ranh giới module rõ ràng nếu quyền sở hữu dữ liệu, API truy cập và quy tắc thay đổi được quản lý tốt. Ngược lại, các service triển khai độc lập vẫn có thể phụ thuộc chặt nếu tất cả cùng truy vấn và ghi vào những bảng nội bộ của nhau.

Điều cần đánh giá là mức độ phụ thuộc mà việc chia sẻ tạo ra: ai sở hữu dữ liệu, ai được đọc hoặc ghi, những giả định nào đang nằm trong truy vấn và một thay đổi schema ảnh hưởng đến bao nhiêu consumer. Bài học này giúp nhận diện các dạng phụ thuộc đó, đánh giá rủi ro của truy vấn xuyên module và chọn ranh giới dữ liệu phù hợp để giảm tác động dây chuyền.

## 1. Các dạng phụ thuộc khi dùng chung dữ liệu

### 1.1. Phụ thuộc cấu trúc bảng và schema

Consumer biết trực tiếp cách dữ liệu được tổ chức. Ví dụ, module Billing đọc `orders.customer_id`, `orders.total_amount` và `orders.status`; module Shipping đọc `orders.delivery_address` và `orders.fulfillment_status`. Khi bảng `orders` được chuẩn hóa thành nhiều bảng hoặc một cột được đổi tên, tất cả consumer có thể phải sửa.

Các dấu hiệu thường gặp:

- truy vấn phụ thuộc vào tên cột, kiểu dữ liệu, nullability hoặc giá trị mặc định của bảng nội bộ;
- consumer dùng `SELECT *` và ánh xạ toàn bộ hàng thành object riêng;
- code nghiệp vụ truy cập trực tiếp ORM entity hoặc quan hệ được quản lý bởi module khác;
- nhiều module cùng tạo migration hoặc thay đổi index, constraint và trigger trên một bảng;
- consumer giả định một cột luôn có mặt hoặc luôn được điền ngay khi một bản ghi được tạo.

Phụ thuộc cấu trúc làm cho một quyết định lưu trữ trở thành cam kết ngầm với mọi nơi đọc dữ liệu.

### 1.2. Phụ thuộc ngữ nghĩa dữ liệu

Hai module có thể dùng cùng một cột nhưng hiểu khác nhau về ý nghĩa của nó. Chẳng hạn `orders.status = 'completed'` có thể được Billing hiểu là đã thanh toán, trong khi Shipping hiểu là đã giao hàng. Một giá trị chung nhưng nhiều cách diễn giải tạo ra lỗi nghiệp vụ khó phát hiện.

Phụ thuộc ngữ nghĩa còn xuất hiện khi:

- `amount` không ghi rõ đơn vị tiền tệ hoặc quy tắc làm tròn;
- `created_at` được hiểu là giờ địa phương ở một module và UTC ở module khác;
- `is_active` có nghĩa là tài khoản chưa bị khóa ở một nơi nhưng có nghĩa là hợp đồng còn hiệu lực ở nơi khác;
- trạng thái `cancelled` được dùng chung dù quy tắc hủy đơn, hủy thanh toán và hủy giao hàng khác nhau;
- một cột nullable được các consumer diễn giải khác nhau thành “chưa biết”, “không áp dụng” hoặc “chưa xử lý”.

Schema có thể giữ nguyên mà hành vi vẫn bị phá vỡ nếu ý nghĩa dữ liệu thay đổi. Vì vậy, hợp đồng dữ liệu cần mô tả ngữ nghĩa, miền giá trị, đơn vị và quy tắc chuyển trạng thái chứ không chỉ tên cột.

### 1.3. Phụ thuộc truy vấn và cách truy cập

Consumer có thể phụ thuộc vào cấu trúc truy vấn, join, thứ tự kết quả, hàm SQL, view hoặc stored procedure. Nếu một module join trực tiếp bảng nội bộ của module khác, nó đang tự xây dựng cách đọc dữ liệu mà module sở hữu chưa chắc muốn duy trì.

Ví dụ, báo cáo doanh thu có thể join `orders`, `payments`, `refunds` và `delivery_events`, rồi tự suy ra đơn nào được xem là đã hoàn tất. Khi quy tắc ghi nhận doanh thu thay đổi, truy vấn báo cáo có thể không được cập nhật cùng lúc với logic nghiệp vụ.

Truy vấn là một phần của hợp đồng dữ liệu khi consumer dựa vào:

- cột và phép join cụ thể;
- cách lọc trạng thái và xử lý bản ghi bị xóa;
- thứ tự, phân trang và tính ổn định của kết quả;
- hành vi transaction và mức cô lập;
- cú pháp hoặc tính năng riêng của một hệ quản trị cơ sở dữ liệu.

### 1.4. Phụ thuộc ghi và điều phối giao dịch

Rủi ro cao hơn khi nhiều module cùng ghi vào một bảng. Một module có thể cập nhật trạng thái, module khác thay đổi số dư hoặc một trigger tự động sửa dữ liệu. Mỗi bên có thể vô tình ghi đè thông tin hoặc phá vỡ invariant mà bên kia chịu trách nhiệm duy trì.

Ví dụ, Billing cập nhật `orders.status` thành `paid`, còn Shipping cập nhật cùng cột thành `shipped`. Nếu hai trạng thái thuộc hai quy trình khác nhau nhưng được lưu trong cùng một trường, thao tác sau có thể xóa mất thông tin của thao tác trước. Nếu cả hai module cùng sửa hàng tồn kho, quy tắc chống bán vượt số lượng có thể bị phân tán.

Nhiều writer còn tạo phụ thuộc vào thứ tự transaction, khóa, isolation level và cách retry. Một schema chung không giải quyết được việc ai có quyền quyết định chuyển trạng thái và ai chịu trách nhiệm bảo vệ dữ liệu.

### 1.5. Phụ thuộc vận hành và phát hành

Các module cùng database có thể phụ thuộc vào lịch migration, quyền truy cập, backup, dung lượng, index và cửa sổ bảo trì. Một migration khóa bảng lớn có thể ảnh hưởng mọi consumer dù chỉ một module yêu cầu thay đổi. Nếu nhiều service phải phát hành đồng thời để schema mới hoạt động, khả năng triển khai độc lập đã bị hạn chế.

Do đó, khi đánh giá mức độ liên kết dữ liệu, hãy xem cả thời gian chạy và vòng đời thay đổi. Quyền sở hữu schema, quy trình migration và khả năng tương thích giữa phiên bản ứng dụng cũ/mới đều là một phần của ranh giới.

## 2. Ví dụ: các module cùng truy vấn bảng Orders

Giả sử hệ thống bán hàng có ba module:

- **Ordering** sở hữu vòng đời đơn hàng và thông tin khách mua.
- **Billing** tính số tiền phải thu, ghi nhận thanh toán và hoàn tiền.
- **Shipping** tổ chức giao hàng, địa chỉ nhận và trạng thái vận chuyển.

Một thiết kế ban đầu có thể tạo một bảng lớn:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    status VARCHAR(30) NOT NULL,
    delivery_address TEXT,
    payment_reference VARCHAR(100),
    shipped_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL
);
```

Billing truy vấn trực tiếp:

```sql
SELECT id, customer_id, total_amount, currency, status
FROM orders
WHERE status = 'confirmed';
```

Shipping cũng truy vấn trực tiếp:

```sql
SELECT id, delivery_address, status
FROM orders
WHERE status = 'paid';
```

Các truy vấn nhìn có vẻ đơn giản, nhưng chúng tạo ra một số giả định:

1. `status` chứa cả trạng thái đơn hàng, thanh toán và giao hàng.
2. Billing tự hiểu `confirmed` có nghĩa là đơn đủ điều kiện tính tiền.
3. Shipping tự hiểu `paid` là thời điểm có thể tạo lô giao hàng.
4. Các module đều biết `delivery_address` nằm trong bảng `orders`.
5. Một migration đổi tên hoặc tách bảng có thể buộc cả Billing và Shipping sửa cùng lúc.

Nếu Ordering thay đổi mô hình thành `orders`, `order_lines`, `order_addresses` và `order_status_history`, những consumer đọc bảng cũ sẽ bị ảnh hưởng. Nếu ý nghĩa `status` được tách thành `order_status` và `payment_status`, các điều kiện lọc cũ có thể vẫn chạy nhưng cho kết quả sai.

Đây là ví dụ về phụ thuộc dữ liệu vượt khỏi ranh giới sở hữu. Vấn đề không chỉ là số lượng bảng được dùng chung mà còn là consumer đang tự quyết định quy tắc nghiệp vụ dựa trên cấu trúc lưu trữ.

## 3. Đánh giá mức độ phụ thuộc trước khi thay đổi

Không phải mọi truy vấn xuyên module đều có cùng mức rủi ro. Hãy lập bản đồ quyền sở hữu và cách sử dụng dữ liệu.

### 3.1. Lập ma trận đọc, ghi và sở hữu

| Thành phần | Dữ liệu sở hữu | Đọc dữ liệu module khác | Ghi dữ liệu module khác |
|---|---|---|---|
| Ordering | Đơn hàng, dòng hàng, địa chỉ đơn | Hồ sơ khách hàng qua hợp đồng | Không |
| Billing | Khoản phải thu, thanh toán, hoàn tiền | Thông tin đơn hàng đã xác nhận | Không |
| Shipping | Lô giao hàng, vận đơn, trạng thái giao | Địa chỉ và dòng hàng cần giao | Không |

Ma trận là ví dụ về cách phân định trách nhiệm. Trong hệ thống thực tế, hãy ghi rõ bảng, schema, API hoặc event nào là nguồn dữ liệu chính thức, module nào có quyền ghi và các consumer nào chỉ được đọc.

Một bảng có nhiều reader vẫn có thể quản lý được nếu có hợp đồng ổn định và chủ sở hữu rõ ràng. Một bảng có nhiều writer thường cần xem xét kỹ hơn vì quyền quyết định và invariant có thể bị phân tán.

### 3.2. Đánh giá theo các chiều

Có thể dùng các câu hỏi sau để ước lượng mức độ phụ thuộc:

| Chiều đánh giá | Câu hỏi | Dấu hiệu rủi ro cao |
|---|---|---|
| Cấu trúc | Bao nhiêu consumer biết cột và quan hệ nội bộ? | Nhiều consumer join bảng nội bộ hoặc dùng `SELECT *` |
| Ngữ nghĩa | Ai định nghĩa ý nghĩa của trạng thái và giá trị? | Cùng một trường được diễn giải khác nhau |
| Ghi dữ liệu | Ai được phép thay đổi bản ghi? | Nhiều module cùng cập nhật một trạng thái hoặc invariant |
| Truy vấn | Ai sở hữu logic lọc, join và tổng hợp? | Consumer tự tái tạo quy tắc nghiệp vụ từ nhiều bảng |
| Thời gian | Consumer cần schema thay đổi cùng thời điểm nào? | Các module buộc phải phát hành đồng bộ |
| Vận hành | Ai chịu trách nhiệm migration và hiệu năng? | Migration của một nhóm gây gián đoạn các nhóm khác |

Không cần chấm điểm phức tạp nếu hệ thống nhỏ. Mục tiêu là tìm được các phụ thuộc có thể làm một thay đổi nội bộ lan ra nhiều nơi và xác định ai có quyền quyết định hợp đồng dữ liệu.

### 3.3. Phân biệt chia sẻ dữ liệu với chia sẻ quyền sở hữu

Nhiều thành phần cần đọc cùng một thông tin là nhu cầu bình thường. Rủi ro tăng khi mọi consumer đều có quyền thay đổi cấu trúc và ý nghĩa của thông tin đó.

Một quy tắc hữu ích là xác định một chủ sở hữu chịu trách nhiệm ghi và duy trì invariant cho mỗi nhóm dữ liệu nghiệp vụ. Consumer khác có thể nhận dữ liệu qua API, event, view được công bố hoặc read model. Cách truy cập được chọn tùy yêu cầu độ trễ, tính nhất quán, khối lượng và khả năng vận hành.

## 4. Những lựa chọn thiết kế để giảm phụ thuộc dữ liệu

Không có một cách chia sẻ dữ liệu phù hợp cho mọi hệ thống. Cần cân bằng độ trễ, tính nhất quán, quyền sở hữu, hiệu năng và chi phí vận hành.

| Cách tiếp cận | Khi phù hợp | Phụ thuộc còn lại và đánh đổi |
|---|---|---|
| Cùng truy cập bảng nội bộ | Ứng dụng đơn giản, các module cùng vòng đời và có quyền sở hữu rõ | Consumer phụ thuộc schema, query và migration |
| View hoặc schema được công bố | Cần truy vấn đọc hiệu quả và muốn ổn định một projection | Consumer vẫn phụ thuộc vào cấu trúc và ngữ nghĩa của view |
| API do module sở hữu dữ liệu cung cấp | Cần bảo vệ quy tắc nghiệp vụ, xác thực và quyền ghi | Thêm lời gọi, độ trễ, timeout và quản lý phiên bản API |
| Domain event hoặc message | Consumer cần phản ứng với thay đổi và có thể xử lý bất đồng bộ | Cần quản lý thứ tự, giao nhận lặp, schema event và eventual consistency |
| Read model hoặc bản sao dữ liệu | Cần truy vấn cục bộ, báo cáo hoặc tối ưu theo nhu cầu consumer | Có độ trễ đồng bộ, quy trình cập nhật và đối soát dữ liệu |

### 4.1. API của chủ sở hữu dữ liệu

Nếu Billing cần biết một đơn hàng có thể thanh toán hay không, Ordering có thể công bố một thao tác theo ngữ nghĩa nghiệp vụ:

```python
from typing import Protocol


class OrderQueryPort(Protocol):
    def get_payment_request(self, order_id: str) -> PaymentRequest:
        """Trả dữ liệu tối thiểu để Billing tạo yêu cầu thanh toán."""
        ...
```

Billing sử dụng hợp đồng đó thay vì tự join `orders`, `order_lines` và `order_addresses`. Ordering có thể thay đổi cách lưu trữ hoặc tách bảng mà vẫn trả cùng `PaymentRequest`.

API nên cung cấp dữ liệu tối thiểu phục vụ mục đích của consumer. Nếu trả toàn bộ ORM entity hoặc mọi cột trong bảng, nó có thể tái tạo phụ thuộc schema dưới một hình thức khác.

Với giao tiếp qua mạng, hợp đồng cần quy định timeout, lỗi nghiệp vụ, lỗi tạm thời, xác thực và tính lặp an toàn. Nếu Billing cần dữ liệu ngay trong transaction của Ordering, API từ xa có thể không phù hợp; cần xem lại ranh giới giao dịch và yêu cầu nhất quán.

### 4.2. View hoặc schema đọc được công bố

Trong một số hệ thống, truy vấn đọc trực tiếp là cần thiết vì khối lượng lớn hoặc nhu cầu báo cáo. Chủ sở hữu dữ liệu có thể cung cấp một view ổn định:

Giả sử sau khi chuẩn hóa mô hình nội bộ, Ordering đã tách trạng thái đơn hàng thành `order_status` và lưu thời điểm xác nhận trong `confirmed_at`. Hai trường này là chi tiết của schema mới do Ordering sở hữu.

```sql
CREATE VIEW published_order_payment_data AS
SELECT
    o.id AS order_id,
    o.customer_id,
    o.total_amount,
    o.currency,
    o.confirmed_at
FROM orders o
WHERE o.order_status = 'confirmed';
```

Billing chỉ đọc view được công bố thay vì phụ thuộc vào tất cả bảng nội bộ. Ordering có thể thay đổi cách lưu trữ phía dưới và cập nhật view để giữ hợp đồng.

View vẫn là một hợp đồng dữ liệu. Cần quy định rõ tên và kiểu cột, ngữ nghĩa, nullability, quyền truy cập và cách thay đổi tương thích. Nếu consumer join ngược từ view sang các bảng nội bộ, lợi ích cô lập đã bị suy giảm.

### 4.3. Domain event và read model

Ordering có thể phát sự kiện `OrderConfirmed` khi đơn hàng được xác nhận. Billing tiêu thụ sự kiện và cập nhật read model hoặc khởi tạo quy trình thu tiền theo hợp đồng event.

```json
{
  "event_type": "OrderConfirmed",
  "event_version": 1,
  "order_id": "ORD-1042",
  "customer_id": "CUS-203",
  "currency": "VND",
  "total_amount": "1250000.00",
  "occurred_at": "2026-12-11T09:00:00Z"
}
```

Event công bố một sự kiện nghiệp vụ đã xảy ra. Nó không nên đơn giản là bản sao toàn bộ một hàng database, vì điều đó khiến consumer phụ thuộc vào cấu trúc lưu trữ. Chỉ đưa các trường cần cho ý nghĩa sự kiện và định nghĩa phiên bản, đơn vị, thời điểm cùng quy tắc tương thích.

Consumer có thể lưu bản sao dữ liệu cần cho truy vấn của mình. Read model giúp Billing không phải join bảng Ordering mỗi lần tính báo cáo, nhưng dữ liệu có thể cập nhật trễ. Consumer cần xử lý message lặp, thứ tự sự kiện, replay và đối soát khi mất đồng bộ.

Nếu phát event cần nhất quán với việc ghi đơn hàng, có thể dùng transactional outbox để lưu sự kiện trong cùng transaction rồi chuyển tiếp sau. Cơ chế này giải quyết một dạng lỗi giữa commit dữ liệu và gửi message; nó không loại bỏ nhu cầu thiết kế schema event và xử lý giao nhận lặp.

## 5. Truy vấn xuyên module và những giả định khó thấy

Một truy vấn SQL có thể mang nhiều quy tắc nghiệp vụ hơn vẻ ngoài của nó. Hãy xem xét ví dụ:

```sql
SELECT
    o.id,
    SUM(p.amount) AS paid_amount
FROM ordering.orders o
JOIN billing.payments p ON p.order_id = o.id
WHERE o.status = 'completed'
  AND p.status = 'settled'
GROUP BY o.id;
```

Truy vấn này giả định:

- `ordering.orders.status = 'completed'` là điều kiện phù hợp để tính báo cáo;
- `billing.payments.status = 'settled'` có ý nghĩa giống nhau với mọi loại thanh toán;
- một đơn hàng có thể có nhiều payment và phép `SUM` không đếm trùng;
- dữ liệu hai schema được cập nhật đủ đồng bộ cho báo cáo;
- khóa `order_id` và kiểu số tiền tương thích.

Nếu quy tắc hoàn tiền thay đổi, truy vấn có thể tiếp tục chạy nhưng báo cáo sai. Nếu Billing đổi cấu trúc payment, query của bên báo cáo bị hỏng. Đây là phụ thuộc ngữ nghĩa và cấu trúc cùng lúc.

### 5.1. Dấu hiệu truy vấn tạo liên kết chặt

- Join nhiều bảng nội bộ của các module khác nhau để tự tái tạo quy tắc nghiệp vụ.
- Dùng trạng thái hoặc mã nội bộ mà không có định nghĩa công khai.
- Dựa vào cột được thêm tạm thời cho một migration.
- Dùng trigger hoặc stored procedure mà nhiều module cùng sửa.
- Dựa vào thứ tự vật lý, `SELECT *`, implicit cast hoặc hành vi riêng của database mà không ghi nhận.
- Một báo cáo quan trọng không có chủ sở hữu chịu trách nhiệm xác nhận ngữ nghĩa kết quả.

Truy vấn liên module không nhất thiết phải bị loại bỏ. Báo cáo phân tích có thể cần kết hợp dữ liệu từ nhiều miền. Khi đó, nên tạo data warehouse, data mart hoặc read model được quản lý cho mục đích phân tích thay vì để truy vấn tùy ý trong luồng giao dịch trở thành một hợp đồng ngầm.

### 5.2. Giảm phụ thuộc khi truy vấn đọc

Một số thực hành giúp giảm rủi ro:

1. Chọn cột tường minh thay cho `SELECT *` để giới hạn bề mặt phụ thuộc.
2. Truy vấn qua view hoặc read model được chủ sở hữu công bố.
3. Đặt logic diễn giải trạng thái và quy tắc nghiệp vụ ở nơi sở hữu chúng.
4. Ghi rõ đơn vị, múi giờ, nullability, thứ tự và quy tắc phân trang.
5. Tách truy vấn phân tích nặng khỏi workload giao dịch khi có yêu cầu tải khác nhau.
6. Kiểm thử query với dữ liệu đại diện và xác nhận ý nghĩa kết quả cùng chủ sở hữu nghiệp vụ.

Việc liệt kê cột tường minh làm query dễ đọc và giảm ảnh hưởng khi bảng có thêm cột, nhưng nó không tự loại bỏ phụ thuộc vào tên cột và ngữ nghĩa. Muốn giảm phụ thuộc thật sự, cần một hợp đồng ổn định ở ranh giới truy cập.

## 6. Thay đổi schema mà không buộc mọi consumer phát hành cùng lúc

Khi nhiều consumer cùng dùng một schema, migration cần tương thích với các phiên bản ứng dụng đang chạy. Một quy trình phổ biến là **expand-and-contract**: mở rộng schema, chuyển consumer và writer, rồi mới loại bỏ phần cũ.

Giả sử Ordering cần đổi `customer_name` thành `recipient_name`.

### Giai đoạn 1: Expand

Thêm cột mới mà chưa xóa cột cũ:

```sql
ALTER TABLE orders ADD COLUMN recipient_name VARCHAR(200) NULL;
```

Ứng dụng cũ vẫn dùng `customer_name`. Ứng dụng mới có thể bắt đầu đọc `recipient_name` sau khi dữ liệu được backfill. Nếu cần ghi trong giai đoạn chuyển tiếp, phải xác định một writer có thẩm quyền và chiến lược đồng bộ nhất quán.

### Giai đoạn 2: Migrate consumers

- Backfill dữ liệu cũ sang cột mới theo lô có thể theo dõi và chạy lại an toàn.
- Triển khai consumer có thể đọc định dạng mới, đồng thời vẫn xử lý dữ liệu cũ trong giai đoạn chuyển tiếp nếu cần.
- Chuyển writer chính sang cột mới và xác nhận mọi consumer đã chuyển.
- Theo dõi số lượng bản ghi thiếu dữ liệu mới và sai lệch giữa hai trường nếu có cơ chế đồng bộ tạm thời.

Dual-write không nên được thêm một cách tùy tiện. Hai lần ghi có thể thất bại một phần hoặc lệch nhau nếu không nằm trong cùng một transaction và không có cơ chế đối soát. Hãy giới hạn thời gian chuyển tiếp và chỉ định rõ nguồn dữ liệu có thẩm quyền.

### Giai đoạn 3: Contract

Khi không còn consumer đọc cột cũ và writer đã chuyển hoàn toàn, có thể bỏ cột cũ trong một migration riêng:

```sql
ALTER TABLE orders DROP COLUMN customer_name;
```

Chỉ thực hiện bước này sau khi đã xác minh các phiên bản ứng dụng, báo cáo, job nền và công cụ vận hành không còn sử dụng cột cũ. Tách migration phá vỡ tương thích thành một bước riêng giúp dễ theo dõi; rollback sau khi xóa cột có thể cần khôi phục từ backup hoặc chạy migration ngược và không tự khôi phục được dữ liệu đã mất.

Quy trình tương tự áp dụng cho đổi kiểu dữ liệu, tách bảng, thay khóa hoặc thay cấu trúc event. Tuy nhiên, expand-and-contract chỉ quản lý quá trình chuyển đổi; nó không thay thế việc xác định chủ sở hữu và hợp đồng dữ liệu.

## 7. Quyền sở hữu, quyền truy cập và trách nhiệm thay đổi

Ranh giới dữ liệu rõ ràng cần có chủ sở hữu. Một số nguyên tắc tổ chức thường hữu ích:

- Mỗi nhóm dữ liệu nghiệp vụ có một module chịu trách nhiệm duy trì invariant và migration.
- Consumer chỉ nhận quyền đọc đúng dữ liệu hoặc view được công bố; không mặc nhiên có quyền ghi vào bảng nội bộ.
- Quyền database có thể củng cố ranh giới: tài khoản Billing không cần quyền `UPDATE` bảng Ordering nếu nó chỉ cần đọc thông tin thanh toán.
- Migration của schema thuộc quyền sở hữu cần được review bởi nhóm sở hữu dữ liệu và thông báo cho consumer bị ảnh hưởng.
- Tên bảng và cột nội bộ không nên được xem là API công khai nếu chưa có chủ đích hỗ trợ consumer.
- Dữ liệu nhạy cảm cần có quy tắc truy cập, lưu giữ, audit và chia sẻ phù hợp với mục đích sử dụng.

Phân quyền ở database là một lớp bảo vệ hữu ích, nhưng không thay thế hợp đồng. Một consumer chỉ có quyền đọc vẫn có thể phụ thuộc chặt vào cấu trúc và ý nghĩa của bảng. Ngược lại, API có xác thực vẫn cần kiểm tra quyền và invariant ở nơi sở hữu dữ liệu.

## 8. Kiểm thử phụ thuộc schema và truy vấn

Khi thay đổi schema hoặc query, nên có các loại kiểm thử phù hợp với rủi ro:

1. **Schema migration test:** áp dụng migration từ phiên bản dữ liệu được hỗ trợ, kiểm tra constraint, index, dữ liệu backfill và khả năng rollback theo chính sách.
2. **Query integration test:** chạy truy vấn trên hệ quản trị cơ sở dữ liệu tương thích để phát hiện lỗi cú pháp, kiểu dữ liệu, join và transaction mà mock không thể tìm ra.
3. **Contract test cho view hoặc API dữ liệu:** xác nhận cột, kiểu, ngữ nghĩa và lỗi công khai giữ đúng cam kết.
4. **Consumer test:** xác nhận module tiêu thụ vẫn đọc dữ liệu và xử lý trạng thái đúng qua ranh giới được công bố.
5. **Permission test:** xác nhận mỗi module chỉ có quyền đọc/ghi cần thiết và không thể sửa dữ liệu thuộc trách nhiệm module khác.
6. **Performance test:** kiểm tra query plan, index, thời gian phản hồi và tải khi những thuộc tính này quan trọng với consumer.

Mock repository có ích để kiểm thử logic nghiệp vụ của caller, nhưng không chứng minh SQL thật đúng. Một test dùng SQLite trong khi production dùng PostgreSQL cũng có thể bỏ sót khác biệt về kiểu, transaction, hàm và locking. Với truy vấn quan trọng, nên kiểm thử trên cùng hệ quản trị hoặc một môi trường tương thích đủ sát.

## 9. Checklist đánh giá một phụ thuộc dữ liệu

Trước khi cho phép một module đọc hoặc ghi schema của module khác, hãy xem xét:

- Ai là chủ sở hữu nghiệp vụ và kỹ thuật của bảng hoặc dữ liệu?
- Consumer cần dữ liệu nào và vì sao? Có thể cung cấp projection nhỏ hơn không?
- Consumer có đang tự diễn giải trạng thái hoặc quy tắc nghiệp vụ không?
- Có nhiều writer không? Nếu có, ai chịu trách nhiệm bảo vệ invariant và điều phối transaction?
- Thay đổi tên cột, kiểu, constraint hoặc cách lưu trữ ảnh hưởng consumer nào?
- Có thể dùng API, event, view hoặc read model để công bố một hợp đồng ổn định hơn không?
- Dữ liệu có thể cập nhật trễ không? Consumer cần nhất quán tức thời hay chấp nhận eventual consistency?
- Migration có tương thích với các phiên bản đang chạy và job nền không?
- Có test cho schema, query, consumer, quyền truy cập và hiệu năng phù hợp không?

Nếu nhiều câu trả lời chưa rõ, đó là tín hiệu phụ thuộc dữ liệu đang thiếu chủ sở hữu hoặc hợp đồng. Hãy ưu tiên xử lý các điểm có thể gây sai lệch nghiệp vụ, ghi đè dữ liệu hoặc buộc nhiều nhóm phát hành đồng thời.

## 10. Kết luận

Dùng chung bảng, schema và truy vấn có thể tạo phụ thuộc cấu trúc, ngữ nghĩa, ghi dữ liệu, thời gian và vận hành. Mức độ rủi ro không chỉ phụ thuộc vào số module truy cập database mà còn vào việc ai sở hữu dữ liệu, consumer dựa vào những chi tiết nào và các thay đổi được phối hợp ra sao.

Hãy xác định chủ sở hữu cho dữ liệu nghiệp vụ, giới hạn quyền ghi, công bố hợp đồng đọc phù hợp và tránh để consumer tự tái tạo quy tắc của module khác qua các truy vấn xuyên bảng. Khi cần chia sẻ, chọn API, view, event hoặc read model dựa trên yêu cầu thực tế về tính nhất quán, độ trễ và hiệu năng. Kết hợp migration tương thích với kiểm thử schema và consumer để thay đổi nội bộ có thể diễn ra mà không gây tác động dây chuyền không cần thiết.
