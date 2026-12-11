# Xác định thành phần sở hữu dữ liệu và quyền cập nhật

Khi nhiều module cùng đọc và ghi một bảng, rất khó trả lời ai chịu trách nhiệm nếu dữ liệu trở nên không nhất quán. Một module có thể cập nhật trạng thái đơn hàng mà bỏ qua quy tắc của module khác; một job có thể sửa trực tiếp tồn kho mà không ghi nhận lần giữ hàng; một báo cáo có thể dựa vào cấu trúc bảng nội bộ rồi hỏng khi schema thay đổi. Những vấn đề này thường bắt nguồn từ quyền sở hữu dữ liệu không rõ ràng.

Trong thiết kế liên kết lỏng, **thành phần sở hữu dữ liệu (data owner)** là thành phần có thẩm quyền đối với ý nghĩa, trạng thái có giá trị và các quy tắc cập nhật của một phần dữ liệu. Nó chịu trách nhiệm duy trì bất biến và công bố cách các thành phần khác có thể yêu cầu thay đổi hoặc đọc thông tin. **Quyền cập nhật (write authority)** xác định thành phần nào được phép thực hiện thay đổi có thẩm quyền đối với dữ liệu đó.

Sở hữu dữ liệu không nhất thiết đồng nghĩa sở hữu máy chủ cơ sở dữ liệu, schema vật lý hay hạ tầng lưu trữ. Nhiều module có thể dùng chung một database vật lý, nhưng mỗi vùng dữ liệu nghiệp vụ vẫn cần một chủ sở hữu logic và một đường cập nhật được kiểm soát. Khi quyền sở hữu rõ, consumer cộng tác qua hợp đồng và không phải tự biết cách dữ liệu nội bộ được lưu hoặc duy trì.

## 1. Phân biệt nơi lưu trữ với nơi sở hữu dữ liệu

Cơ sở dữ liệu là nơi lưu trữ vật lý. Thành phần sở hữu dữ liệu là nơi chịu trách nhiệm về ý nghĩa và tính hợp lệ của dữ liệu. Hai khái niệm có liên quan nhưng không giống nhau.

Ví dụ, một ứng dụng bán hàng dùng chung một PostgreSQL database với các bảng orders, inventory và payments. Có thể tổ chức quyền sở hữu logic như sau:

| Vùng dữ liệu | Thành phần sở hữu | Trách nhiệm chính |
|---|---|---|
| Đơn hàng | Order | Trạng thái đơn, dòng hàng, điều kiện xác nhận và hủy |
| Tồn kho | Inventory | Số lượng khả dụng, giữ chỗ, giải phóng và xuất kho |
| Thanh toán | Payment | Giao dịch, hoàn tiền, đối soát và trạng thái thanh toán |
| Khách hàng | Customer | Hồ sơ khách hàng và quy tắc cập nhật hồ sơ |

Các module có thể triển khai trong cùng một tiến trình và cùng kết nối đến một database. Tuy nhiên, Order không nên tự sửa bảng inventory để giữ hàng, và Inventory không nên tự thay đổi trạng thái thanh toán. Mỗi thành phần gọi năng lực được công bố bởi chủ sở hữu tương ứng.

Một sơ đồ đơn giản:

~~~text
Order module -------- yêu cầu giữ hàng --------> Inventory module
     |                                             |
     |                                             +--> sở hữu dữ liệu tồn kho
     |                                             +--> quyết định giữ / giải phóng
     |
     +-------------- yêu cầu thanh toán ----------> Payment module
                                                   |
                                                   +--> sở hữu dữ liệu giao dịch
                                                   +--> quyết định trạng thái thanh toán
~~~

Quyền sở hữu logic vẫn có thể được thực thi bằng package boundary, API nội bộ, repository riêng, database role hoặc quy ước kiến trúc. Điều quan trọng là các module khác không có đường ghi tùy tiện làm vô hiệu quy tắc của chủ sở hữu.

## 2. Xác định thành phần nào thực sự sở hữu một vùng dữ liệu

Tên bảng hoặc nơi khai báo entity không đủ để xác định owner. Hãy tìm thành phần hiểu và thực thi các quy tắc làm cho dữ liệu trở nên hợp lệ.

Có thể dùng các câu hỏi sau:

- **Ý nghĩa nghiệp vụ:** thành phần nào hiểu dữ liệu đại diện cho điều gì và cách diễn giải các trường?
- **Bất biến:** thành phần nào phải bảo đảm các điều kiện luôn đúng sau mỗi thay đổi?
- **Quyết định:** thành phần nào có thẩm quyền chấp nhận, từ chối hoặc chuyển trạng thái?
- **Vòng đời:** thành phần nào tạo, cập nhật, kết thúc hoặc lưu trữ bản ghi?
- **Nguồn sự thật:** nếu có bản sao hoặc cache khác nhau, nơi nào là nguồn có thẩm quyền để giải quyết xung đột?
- **Chính sách truy cập:** ai được đọc, ai được yêu cầu thay đổi và điều kiện quyền nào phải được kiểm tra?
- **Trách nhiệm thay đổi:** khi quy tắc nghiệp vụ thay đổi, nhóm nào cần cập nhật và kiểm thử logic đó?

Ví dụ, Order có thể chứa mã sản phẩm và số lượng đã mua, nhưng Inventory sở hữu số lượng hàng có thể phân bổ. Order sở hữu ý nghĩa của dòng hàng trong đơn; Inventory sở hữu trạng thái tồn kho và quyết định có thể giữ thêm hàng hay không. Cùng tham chiếu một productId không khiến hai module cùng sở hữu một dữ liệu.

### Sở hữu theo khái niệm nghiệp vụ

Một khái niệm có thể xuất hiện ở nhiều vùng dữ liệu với ý nghĩa khác nhau. Giá sản phẩm trong catalog có thể là giá niêm yết hiện tại; giá trong đơn hàng là giá đã chốt tại thời điểm mua. Catalog sở hữu giá niêm yết, còn Order sở hữu bản chụp giá được áp dụng cho đơn. Không nên buộc Order đọc lại giá hiện tại để diễn giải một đơn cũ.

Tương tự, trạng thái giao dịch thanh toán và trạng thái đơn hàng là hai khái niệm khác nhau. Payment có thể báo giao dịch được chấp nhận, đang chờ hoặc bị từ chối; Order quyết định trạng thái nghiệp vụ của đơn dựa trên kết quả đó và các điều kiện khác. Tránh dùng một cột trạng thái chung bị nhiều module diễn giải khác nhau.

## 3. Quyền cập nhật: ai được phép ghi?

Một nguyên tắc hữu ích là mỗi vùng dữ liệu nghiệp vụ có một chủ sở hữu chịu trách nhiệm cho các thay đổi có thẩm quyền. Các thành phần khác có thể yêu cầu thay đổi thông qua API, command hoặc thông điệp được quy định, nhưng không tự ghi trực tiếp vào dữ liệu nguồn của owner.

Ví dụ, thay vì cho Checkout cập nhật cột available_quantity trong bảng tồn kho:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 'P-100';
~~~

Checkout gửi yêu cầu đến hợp đồng của Inventory:

~~~ts
type ReserveItemsCommand = {
  orderId: string;
  items: Array<{
    productId: string;
    quantity: number;
  }>;
};

type ReserveResult =
  | { accepted: true; reservationId: string }
  | { accepted: false; reason: "insufficient-stock" };

interface Inventory {
  reserve(command: ReserveItemsCommand): Promise<ReserveResult>;
}
~~~

Inventory kiểm tra quyền, xác thực đầu vào, duy trì bất biến và ghi nhận giữ chỗ theo cách triển khai của mình. Checkout chỉ sử dụng kết quả đã được công bố.

Quyền cập nhật không chỉ là quyền ghi SQL. Nó còn bao gồm quyền thực hiện quyết định nghiệp vụ. Một module có thể có quyền truy cập database về mặt kỹ thuật nhưng không nên dùng quyền đó để bỏ qua owner. Có thể củng cố ranh giới bằng cách:

- Để repository ghi dữ liệu chỉ nằm trong module sở hữu.
- Hạn chế quyền database theo schema hoặc bảng khi phù hợp.
- Không export entity có thể sửa trực tiếp ra ngoài module.
- Công bố command hoặc phương thức nghiệp vụ thay vì cho consumer gọi hàm cập nhật trường tùy ý.
- Kiểm tra kiến trúc để phát hiện import hoặc truy vấn trái ranh giới.
- Ghi lại owner và đường cập nhật chính thức trong tài liệu module.

## 4. Bảo vệ bất biến tại nơi sở hữu

**Bất biến (invariant)** là điều kiện phải đúng đối với mọi trạng thái hợp lệ. Thành phần sở hữu dữ liệu cần bảo đảm các bất biến được duy trì khi dữ liệu thay đổi.

Ví dụ với Inventory:

- Số lượng giữ chỗ không được âm.
- Tổng số lượng đã giữ không được vượt quá lượng có thể phân bổ.
- Một reservation chỉ được xác nhận hoặc giải phóng theo trạng thái hợp lệ.
- Cùng một yêu cầu lặp lại không được tạo ra các lần giữ trùng ngoài cam kết idempotency.

Nếu Order tự sửa số lượng tồn kho, nó phải biết toàn bộ bất biến của Inventory. Khi Inventory bổ sung quy tắc về hàng đang kiểm định hoặc giới hạn phân bổ theo kho, Order có thể tiếp tục ghi theo cách cũ và tạo trạng thái sai.

Một owner có thể cung cấp các thao tác giàu ngữ nghĩa:

~~~ts
interface Inventory {
  reserve(command: ReserveItemsCommand): Promise<ReserveResult>;
  release(reservationId: string): Promise<void>;
  commit(reservationId: string): Promise<void>;
}
~~~

Các thao tác thể hiện ý định nghiệp vụ. Consumer không yêu cầu “trừ cột số lượng” mà yêu cầu “giữ hàng”, để Inventory tự áp dụng quy tắc hiện hành.

Đóng gói trạng thái và thao tác giúp tránh việc consumer tạo một trạng thái mà owner không thể xác nhận là hợp lệ. Nếu dữ liệu được trả về cho consumer, có thể cung cấp view hoặc DTO chỉ đọc thay vì một đối tượng mutable gắn trực tiếp với trạng thái nội bộ.

## 5. Một nguồn có thẩm quyền và các bản sao phục vụ đọc

Trong hệ thống, cùng một thông tin có thể được lưu ở nhiều nơi vì hiệu năng, khả năng sẵn sàng hoặc nhu cầu truy vấn. Cần phân biệt **nguồn có thẩm quyền (source of truth)** với **bản sao hoặc mô hình đọc (read model)**.

Ví dụ, Inventory sở hữu số lượng hàng. Search index hoặc dashboard có thể lưu bản sao số lượng để tìm kiếm và hiển thị. Những bản sao này phục vụ đọc; chúng không trở thành nơi quyết định cuối cùng xem có thể giữ hàng hay không.

| Dữ liệu | Vai trò | Quyền cập nhật |
|---|---|---|
| Trạng thái tồn kho trong Inventory | Nguồn có thẩm quyền | Inventory |
| Bản sao tồn kho trong search index | Mô hình đọc | Consumer đồng bộ từ sự kiện hoặc luồng dữ liệu |
| Cache số lượng khả dụng | Dữ liệu tạm để tăng tốc | Cơ chế cache; không quyết định cuối cùng |
| Dashboard tồn kho | Dữ liệu tổng hợp phục vụ quan sát | Pipeline báo cáo |

Bản sao có thể trễ so với nguồn. Nếu giao diện hiển thị còn 5 sản phẩm nhưng yêu cầu giữ hàng bị từ chối vì các đơn khác vừa giữ chỗ, đó có thể là độ trễ nhất quán được chấp nhận. Hợp đồng cần nêu dữ liệu nào chỉ để tham khảo và thao tác nào mới đưa ra quyết định có thẩm quyền.

Không nên dùng read model làm nơi ghi nguồn rồi tìm cách đồng bộ ngược vào owner nếu chưa có một thiết kế rõ ràng. Nếu nhiều nơi đều có thể ghi cùng một khái niệm, hệ thống cần quy tắc giải quyết xung đột và quyền quyết định cuối cùng; nếu không, source of truth chỉ tồn tại trên danh nghĩa.

## 6. Đọc dữ liệu của module khác như thế nào?

Không phải mọi truy vấn chéo module đều cần một lời gọi đồng bộ đến owner. Cách đọc nên phụ thuộc vào yêu cầu về độ mới, độ nhất quán, quyền truy cập và khối lượng truy vấn.

### Đọc qua API hoặc query contract

Consumer yêu cầu owner trả về dữ liệu qua một API được công bố. Cách này phù hợp khi cần dữ liệu mới hoặc cần owner áp dụng quyền truy cập, lọc và quy tắc diễn giải.

~~~ts
type InventorySummary = {
  productId: string;
  availableQuantity: number;
  observedAt: string;
};

interface InventoryQueries {
  getAvailability(productId: string): Promise<InventorySummary>;
}
~~~

Hợp đồng cần làm rõ availableQuantity là giá trị tại thời điểm nào, có thể thay đổi ngay sau khi trả về hay không, và consumer có được dùng nó để đưa ra quyết định giữ hàng hay chỉ để hiển thị.

### Đọc từ read model hoặc bản sao

Nếu cần truy vấn nhiều vùng dữ liệu để dựng màn hình hoặc báo cáo, một read model có thể tổng hợp thông tin từ các owner. Nó giảm số lời gọi và cho phép tối ưu truy vấn mà không làm các owner chia sẻ quyền ghi.

Ví dụ, màn hình đơn hàng có thể hiển thị thông tin Order, trạng thái Payment và trạng thái giao hàng từ một view tổng hợp. Read model có thể cập nhật bất đồng bộ, do đó cần nêu rõ thời điểm đồng bộ gần nhất hoặc cách thể hiện trạng thái chưa cập nhật.

### Truy vấn trực tiếp database dùng chung

Trong một modular monolith, đôi khi các module cần truy vấn database vật lý dùng chung. Điều này có thể chấp nhận nếu chỉ đọc qua view hoặc schema được công bố, có kiểm soát quyền và không phụ thuộc vào cấu trúc nội bộ dễ thay đổi. Consumer không nên tự sửa bảng của owner.

Nếu consumer cần truy vấn trực tiếp, hãy xác định rõ:
- Những view hoặc cột nào là hợp đồng đọc được hỗ trợ.
- Quy tắc quyền truy cập và tenant được áp dụng ở đâu.
- Mức nhất quán và độ trễ dữ liệu.
- Cách thay đổi schema được thông báo và duy trì tương thích.
- Liệu truy vấn có thể ảnh hưởng tải hoặc khóa của giao dịch nghiệp vụ không.

Truy vấn trực tiếp vào bảng nội bộ mà không có hợp đồng thường tạo coupling với tên cột, quan hệ và cách chuẩn hóa. Việc owner tái cấu trúc schema có thể làm hỏng consumer dù API nghiệp vụ không đổi.

## 7. Ghi và phối hợp thay đổi qua nhiều owner

Một quy trình nghiệp vụ có thể cần cập nhật dữ liệu thuộc nhiều thành phần. Việc đó không có nghĩa một thành phần nên ghi trực tiếp vào dữ liệu của tất cả các bên.

Ví dụ, đặt hàng có thể cần:
1. Tạo đơn hàng.
2. Giữ hàng trong Inventory.
3. Yêu cầu Payment thực hiện giao dịch.
4. Xác nhận đơn khi điều kiện nghiệp vụ được đáp ứng.

Order có thể điều phối quy trình, nhưng Inventory vẫn quyết định và ghi nhận reservation; Payment vẫn quyết định và ghi nhận giao dịch. Mỗi owner bảo vệ dữ liệu của mình.

Trong một database và transaction duy nhất, một application service có thể điều phối nhiều thao tác trong cùng transaction nếu các module chia sẻ cùng ranh giới nhất quán và thiết kế cho phép. Tuy nhiên, cần tránh để transaction coordinator cập nhật trực tiếp các bảng nội bộ thay cho owner. Các quy tắc vẫn nên được thực thi qua hành vi của thành phần có thẩm quyền.

Trong hệ thống phân tán, không thể giả định một transaction cục bộ bao trùm các dịch vụ từ xa. Quy trình có thể dùng saga hoặc các bước bù trừ. Ví dụ, nếu đã giữ hàng nhưng thanh toán bị từ chối, quy trình yêu cầu Inventory giải phóng reservation. Nếu kết quả thanh toán chưa xác định, hệ thống cần truy vấn hoặc đối soát trước khi quyết định bù trừ.

~~~text
PlaceOrder
   |
   +--> Order: tạo đơn chờ xử lý
   |
   +--> Inventory: reserve
   |       |
   |       +--> từ chối: kết thúc theo quy tắc
   |
   +--> Payment: charge
           |
           +--> từ chối: yêu cầu Inventory release
           |
           +--> chấp nhận: yêu cầu Order xác nhận
~~~

Sơ đồ thể hiện luồng điều phối khái quát. Các trạng thái trung gian, timeout, retry, idempotency và hành động bù cần được quy định trong hợp đồng của từng owner. Không nên giả định rằng gọi một thao tác bù luôn thành công ngay lập tức; quy trình thực tế cần có khả năng tiếp tục, đối soát và xử lý trường hợp bù thất bại.

## 8. Phân quyền cập nhật và bảo vệ ranh giới

Quyền sở hữu dữ liệu còn liên quan đến bảo mật. Một consumer có thể được phép yêu cầu một thao tác nhưng không được phép cập nhật mọi bản ghi hoặc mọi trường.

Ví dụ, một nhân viên hỗ trợ có thể yêu cầu hủy đơn theo quy trình, nhưng không nên được cấp quyền SQL sửa tùy ý trạng thái thanh toán. Payment cần xác thực danh tính và quyền trong ngữ cảnh đáng tin cậy, sau đó áp dụng quy tắc nghiệp vụ của mình.

Một số nguyên tắc:

- Xác thực danh tính và quyền ở ranh giới có thẩm quyền; không tin cậy boolean như isAdmin do client truyền lên.
- Kiểm tra tenant hoặc phạm vi dữ liệu trên mỗi yêu cầu phù hợp.
- Tách quyền đọc và quyền ghi khi nhu cầu khác nhau.
- Dùng tài khoản database tối thiểu quyền cần thiết cho từng module hoặc dịch vụ khi khả thi.
- Ghi audit log cho các thay đổi quan trọng: ai yêu cầu, thay đổi gì, khi nào và qua hợp đồng nào.
- Tránh chia sẻ credential có quyền ghi rộng cho mọi thành phần.
- Kiểm soát job, migration, script vận hành và công cụ quản trị vì chúng cũng có thể ghi vào dữ liệu nguồn.

Migration và thao tác sửa dữ liệu khẩn cấp là trường hợp đặc biệt. Chúng có thể cần quyền cao hơn ứng dụng thông thường, nhưng phải có quy trình kiểm soát, kiểm tra bất biến và ghi nhận trách nhiệm. Không nên dùng quyền quản trị như một đường cập nhật nghiệp vụ thường xuyên.

## 9. Cách tổ chức quyền sở hữu trong các kiểu kiến trúc

### Modular monolith

Các module chạy trong cùng tiến trình và có thể dùng chung database. Ranh giới được thực thi bằng package, interface, API nội bộ và quy tắc truy cập. Mỗi module sở hữu dữ liệu logic của mình; module khác gọi API hoặc đọc view đã công bố.

Ưu điểm là có thể phối hợp trong một tiến trình và đôi khi dùng transaction chung. Rủi ro là việc dùng chung database khiến developer dễ truy cập bảng của module khác. Cần quy định rõ nơi duy nhất được ghi và kiểm tra phụ thuộc bằng công cụ kiến trúc hoặc review.

### Microservices

Mỗi dịch vụ thường sở hữu dữ liệu riêng và công bố API hoặc sự kiện. Consumer không truy cập trực tiếp database của dịch vụ khác. Điều này làm quyền sở hữu rõ hơn nhưng tạo các vấn đề phân tán như độ trễ, lỗi mạng, retry, tính nhất quán cuối cùng và quy trình bù.

Một dịch vụ có thể cung cấp dữ liệu qua API hoặc phát sự kiện để consumer xây dựng read model. Sự kiện phải có schema và ngữ nghĩa rõ; consumer không được coi sự kiện là một bản ghi có thể tự ý sửa ngược về nguồn.

### Hệ thống dùng chung database lâu năm

Một hệ thống cũ có thể có nhiều ứng dụng cùng ghi vào schema chung. Không phải lúc nào cũng có thể tách ngay. Có thể bắt đầu bằng việc lập danh sách bảng và consumer, xác định owner cho từng vùng dữ liệu, tạo API hoặc view được hỗ trợ, rồi chuyển dần các luồng ghi về owner. Trong giai đoạn chuyển đổi, cần đo lường và hạn chế các đường ghi cũ để tránh hai nguồn có thẩm quyền cùng tồn tại.

## 10. Quy trình xác định và thiết lập quyền sở hữu

Khi thiết kế module mới hoặc xử lý hệ thống đang chia sẻ dữ liệu, có thể làm theo các bước sau:

1. **Liệt kê vùng dữ liệu nghiệp vụ:** nhóm dữ liệu theo ý nghĩa và vòng đời, không chỉ theo bảng hoặc entity.
2. **Xác định bất biến:** ghi lại điều kiện nào phải đúng và thao tác nào có thể làm thay đổi chúng.
3. **Chọn owner:** xác định thành phần hiểu quy tắc và có thẩm quyền quyết định trạng thái hợp lệ.
4. **Xác định write authority:** chỉ rõ API, command hoặc luồng nào được phép thực hiện thay đổi có thẩm quyền.
5. **Thiết kế hợp đồng đọc:** chọn API, query contract hoặc read model theo yêu cầu về độ mới và hiệu năng.
6. **Tách bản sao khỏi nguồn:** ghi rõ cache, search index, báo cáo và projection là dữ liệu phục vụ đọc hay nguồn có thẩm quyền.
7. **Thiết lập kiểm soát:** giới hạn quyền database, kiểm tra phụ thuộc, audit và quy trình migration.
8. **Lập kế hoạch phối hợp:** xác định transaction, event, saga, retry và hành động bù nếu quy trình chạm nhiều owner.
9. **Kiểm thử và quan sát:** kiểm tra bất biến, quyền, tính nhất quán, đường ghi và các consumer bị ảnh hưởng khi hợp đồng thay đổi.

Một bản ghi quyền sở hữu tối thiểu có thể gồm:

| Trường | Nội dung |
|---|---|
| Data area | Vùng dữ liệu nghiệp vụ |
| Owner | Thành phần chịu trách nhiệm |
| Source of truth | Nơi có thẩm quyền cuối cùng |
| Write interface | Hợp đồng được phép dùng để cập nhật |
| Read interfaces | API hoặc view được công bố |
| Invariants | Các điều kiện phải duy trì |
| Consumers | Các thành phần đọc hoặc yêu cầu thay đổi |
| Access policy | Quy tắc xác thực và phân quyền |
| Consistency | Cam kết về độ mới và thời điểm hiệu lực |
| Evidence | Tài liệu, mã nguồn hoặc kiểm thử xác nhận |

## 11. Kiểm thử và phát hiện vi phạm quyền sở hữu

Ranh giới sở hữu dữ liệu nên được bảo vệ bằng nhiều loại kiểm thử và kiểm tra kiến trúc.

**Kiểm thử đơn vị của owner** xác nhận các quy tắc nghiệp vụ và bất biến. Ví dụ, Inventory không cho giữ vượt lượng khả dụng; Order không cho chuyển trạng thái trái quy trình.

**Kiểm thử hợp đồng** xác nhận API hoặc command giữ đúng ý nghĩa, kết quả, lỗi và ngữ nghĩa cập nhật mà consumer dựa vào.

**Kiểm thử tích hợp** xác nhận thao tác ghi thực sự được lưu, transaction hoặc optimistic locking hoạt động, và dữ liệu đọc phản ánh đúng mức nhất quán đã công bố.

**Kiểm thử phân quyền** xác nhận consumer không thể cập nhật vùng dữ liệu hoặc bản ghi ngoài phạm vi được phép, kể cả khi gọi API trực tiếp.

**Kiểm tra kiến trúc** có thể tìm import trái ranh giới, repository bị export, câu SQL truy cập bảng nội bộ hoặc dependency vòng giữa module.

Các câu hỏi kiểm tra hữu ích:

- Có hơn một thành phần ghi trực tiếp vào cùng vùng dữ liệu nguồn không?
- Consumer có thể bỏ qua owner bằng SQL, ORM hoặc script không?
- Owner có kiểm tra bất biến trên mọi đường cập nhật, kể cả job và thao tác quản trị không?
- Read model hoặc cache có bị dùng nhầm làm nguồn quyết định không?
- Consumer có dựa vào schema nội bộ hoặc thứ tự cập nhật không được công bố không?
- Khi thay đổi hợp đồng, có thể xác định các consumer và quyền truy cập bị ảnh hưởng không?

Nếu phát hiện đường ghi ngoài owner, hãy xem đó là một phụ thuộc cần xử lý. Có thể chuyển đường ghi sang API, tạo adapter, giới hạn quyền truy cập hoặc lập kế hoạch di chuyển dữ liệu. Không nên chỉ thêm một quy ước trong tài liệu mà không có cách phát hiện vi phạm.

## 12. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho rằng database hoặc nhóm vận hành là owner nghiệp vụ | Không rõ ai chịu trách nhiệm về quy tắc và trạng thái | Ghi owner theo từng vùng dữ liệu và bất biến |
| Nhiều module cùng ghi trực tiếp | Quy tắc bị bỏ qua, trạng thái dễ xung đột | Chỉ định một write authority và công bố API cập nhật |
| Chia sẻ entity mutable giữa module | Consumer có thể sửa trạng thái mà không qua owner | Dùng DTO/read model chỉ đọc và thao tác nghiệp vụ |
| Xem cache hoặc bản sao là nguồn có thẩm quyền | Quyết định dựa trên dữ liệu trễ hoặc sai | Phân biệt source of truth với projection |
| Cho rằng dùng chung database là sai trong mọi trường hợp | Tạo phức tạp hạ tầng không cần thiết | Giữ database vật lý chung nhưng bảo vệ ranh giới logic |
| Chỉ kiểm soát quyền ở giao diện | Client có thể gọi trực tiếp hoặc giả mạo quyền | Xác thực và phân quyền ở phía có thẩm quyền |
| Quên job và script vận hành | Đường ghi ngoài ứng dụng làm hỏng bất biến | Đưa batch, migration và công cụ quản trị vào kiểm soát |
| Gộp toàn bộ dữ liệu liên quan vào một owner duy nhất | Một module trở nên quá rộng và có nhiều lý do thay đổi | Phân chia theo khái niệm, vòng đời và quyết định nghiệp vụ |

## 13. Checklist rà soát quyền sở hữu dữ liệu

Trước khi công bố một module hoặc thay đổi đường cập nhật dữ liệu, hãy kiểm tra:

- [ ] Các vùng dữ liệu nghiệp vụ đã được xác định theo ý nghĩa và vòng đời chưa?
- [ ] Mỗi vùng có owner logic và nguồn có thẩm quyền rõ ràng chưa?
- [ ] Bất biến và các quyết định cập nhật được thực thi tại owner chưa?
- [ ] Consumer có yêu cầu thay đổi qua hợp đồng được công bố không?
- [ ] Có đường SQL, ORM, job hoặc script nào ghi ngoài owner không?
- [ ] Dữ liệu đọc, cache, search index và projection có được phân biệt với nguồn có thẩm quyền không?
- [ ] Mức nhất quán và độ trễ của các bản đọc có được công bố khi cần không?
- [ ] Quyền xác thực, tenant, audit và quyền database đã được kiểm soát chưa?
- [ ] Quy trình cập nhật nhiều owner có xử lý timeout, retry và bù trừ không?
- [ ] Có kiểm thử bảo vệ bất biến, hợp đồng và quyền cập nhật không?

## Kết luận

Xác định thành phần sở hữu dữ liệu là xác định nơi có thẩm quyền về ý nghĩa, trạng thái hợp lệ và quy tắc cập nhật của một vùng dữ liệu. Quyền cập nhật nên được tập trung tại owner thông qua các hợp đồng nghiệp vụ rõ ràng; consumer đọc qua API hoặc read model phù hợp và không tự ghi vào cấu trúc nội bộ. Một database vật lý có thể được dùng chung, nhưng quyền sở hữu logic, nguồn có thẩm quyền, bất biến và đường ghi cần được phân định. Khi kết hợp đóng gói, kiểm soát truy cập, kiểm thử hợp đồng và quan sát các đường cập nhật, hệ thống giảm phụ thuộc dữ liệu ngầm và giới hạn tác động khi thay đổi triển khai.
