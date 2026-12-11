# Lập danh sách thành phần, trách nhiệm và quan hệ phụ thuộc

Phân tích tác động của một thay đổi bắt đầu bằng việc hiểu hệ thống gồm những thành phần nào, mỗi thành phần chịu trách nhiệm về điều gì và chúng cộng tác với nhau ra sao. Nếu chỉ nhìn vào tên thư mục hoặc sơ đồ kiến trúc tổng quát, ta dễ bỏ sót những phụ thuộc ẩn trong mã nguồn, dữ liệu dùng chung, cấu hình, sự kiện hoặc thứ tự khởi tạo.

Trong thiết kế liên kết lỏng, danh sách thành phần và bản đồ phụ thuộc giúp trả lời ba câu hỏi:

1. **Thành phần nào tồn tại trong phạm vi đang xét?**
2. **Thành phần nào sở hữu trách nhiệm, dữ liệu và hợp đồng nào?**
3. **Khi một thành phần thay đổi, những thành phần nào có thể bị ảnh hưởng trực tiếp hoặc gián tiếp?**

Mục tiêu là tạo được một mô hình đủ chính xác để dự đoán phạm vi thay đổi, tìm đúng nơi cần kiểm thử và phát hiện các phụ thuộc chặt cần được cải thiện. Tài liệu này trình bày cách lập danh sách, mô tả trách nhiệm, ghi nhận quan hệ phụ thuộc và dùng chúng để phân tích tác động.

## 1. Xác định phạm vi trước khi lập danh sách

Một hệ thống lớn có thể có hàng trăm module, dịch vụ, thư viện, cơ sở dữ liệu và hệ thống bên ngoài. Liệt kê tất cả ngay từ đầu thường tạo ra một danh sách dài nhưng ít giá trị. Trước tiên, hãy xác định thay đổi hoặc khu vực nghiệp vụ cần phân tích.

Ví dụ, nếu thay đổi quy tắc giữ hàng khi tạo đơn, phạm vi cần xem xét có thể gồm:

- Giao diện hoặc API tiếp nhận yêu cầu đặt hàng.
- Luồng ứng dụng điều phối việc tạo đơn.
- Thành phần quản lý tồn kho.
- Thành phần lưu đơn hàng.
- Cổng thanh toán nếu quy trình có thu tiền.
- Hàng đợi và thành phần gửi thông báo.
- Cơ sở dữ liệu, cache hoặc dịch vụ ngoài mà các thành phần trên sử dụng.

Phạm vi nên bao gồm các thành phần có khả năng tham gia vào luồng nghiệp vụ, lưu giữ dữ liệu liên quan hoặc cung cấp hợp đồng mà luồng đó sử dụng. Một thành phần bên ngoài cũng cần được ghi nhận nếu thay đổi có thể ảnh hưởng đến giao thức, định dạng dữ liệu, quyền truy cập hoặc hành vi tích hợp.

Có thể dùng ba mức phạm vi:

| Mức | Nội dung | Khi sử dụng |
|---|---|---|
| Bối cảnh hệ thống | Người dùng, hệ thống đang xét và hệ thống bên ngoài | Xác định ranh giới và các tích hợp |
| Thành phần triển khai | Ứng dụng, dịch vụ, tiến trình, cơ sở dữ liệu, broker | Phân tích luồng chạy và triển khai |
| Thành phần bên trong | Module, lớp, use case, adapter, repository | Truy vết thay đổi ở mức mã nguồn |

Không cần phân rã mọi thành phần đến cấp lớp. Chọn mức chi tiết sao cho mỗi mục có trách nhiệm có thể giải thích được và có thể xác định người hoặc nhóm sở hữu.

## 2. Lập danh sách thành phần

### 2.1. Thành phần là gì?

Trong phân tích tác động, **thành phần** là một đơn vị có ranh giới nhận diện được, thực hiện một phần trách nhiệm và cộng tác với các đơn vị khác qua một hình thức giao tiếp. Tùy kiến trúc, thành phần có thể là:

- Một module hoặc package trong ứng dụng.
- Một lớp hoặc nhóm lớp có trách nhiệm nghiệp vụ rõ ràng.
- Một dịch vụ hoặc tiến trình độc lập.
- Một adapter kết nối cơ sở dữ liệu, API bên ngoài, tệp hoặc message broker.
- Một cơ sở dữ liệu, schema, cache hoặc hàng đợi.
- Một hệ thống bên ngoài cung cấp dịch vụ hoặc dữ liệu.

Tên gọi không quyết định chất lượng của ranh giới. Một package lớn chứa nhiều trách nhiệm không liên quan có thể cần được phân tích thành các phần nhỏ hơn. Ngược lại, các lớp rất nhỏ nhưng luôn thay đổi cùng nhau có thể được xem xét như một thành phần khi lập bản đồ ở mức kiến trúc.

### 2.2. Các nguồn để tìm thành phần

Khi lập danh sách, kết hợp nhiều góc nhìn:

- **Cấu trúc mã nguồn:** module, package, namespace, lớp, interface, repository và adapter.
- **Luồng nghiệp vụ:** các bước xử lý từ lúc nhận yêu cầu đến khi hoàn tất.
- **Luồng dữ liệu:** nơi tạo, đọc, cập nhật, lưu trữ và phát tán dữ liệu.
- **Luồng triển khai:** ứng dụng, worker, job nền, database, cache và dịch vụ được triển khai riêng.
- **Tích hợp:** API, event, message, tệp trao đổi và giao thức với hệ thống ngoài.
- **Vận hành:** cấu hình, secret, connection pool, lịch chạy và các phụ thuộc cần có khi khởi động.

Không nên chỉ dựa vào sơ đồ kiến trúc cũ. Sơ đồ có thể chưa phản ánh một adapter mới, một tác vụ nền hoặc một kết nối trực tiếp đến cơ sở dữ liệu được bổ sung sau này. Hãy đối chiếu danh sách với mã nguồn, cấu hình và luồng chạy hiện tại.

### 2.3. Ghi nhận thông tin tối thiểu

Một bản danh mục có ích nên mô tả từng thành phần bằng các trường thống nhất:

| Trường | Câu hỏi cần trả lời |
|---|---|
| ID và tên | Thành phần được nhận diện bằng tên nào? |
| Loại và vị trí | Module, service, adapter hay tài nguyên? Nằm ở đâu? |
| Trách nhiệm chính | Thành phần chịu trách nhiệm về kết quả nào? |
| Dữ liệu sở hữu | Dữ liệu nào do thành phần tạo và bảo vệ? |
| Hợp đồng cung cấp | Thành phần cho bên khác sử dụng những thao tác hoặc dữ liệu nào? |
| Phụ thuộc | Thành phần cần những thành phần hoặc tài nguyên nào? |
| Chủ sở hữu kỹ thuật | Nhóm hoặc người chịu trách nhiệm duy trì? |
| Mức độ quan trọng | Thành phần có ảnh hưởng đến luồng nghiệp vụ trọng yếu không? |

Không phải dự án nào cũng cần đủ mọi cột ngay từ đầu. Tuy nhiên, tên, trách nhiệm, hợp đồng và phụ thuộc là những thông tin cốt lõi để phân tích tác động.

## 3. Mô tả trách nhiệm và quyền sở hữu

### 3.1. Viết trách nhiệm bằng kết quả cụ thể

Trách nhiệm nên mô tả điều thành phần chịu trách nhiệm hoàn thành, thay vì liệt kê mọi thao tác kỹ thuật mà nó thực hiện.

Ví dụ:

| Thành phần | Mô tả trách nhiệm chưa rõ | Mô tả trách nhiệm rõ hơn |
|---|---|---|
| OrderService | Xử lý đơn hàng | Điều phối quy trình tạo đơn và bảo đảm các bước nghiệp vụ được thực hiện theo trạng thái hợp lệ |
| Inventory | Làm việc với tồn kho | Xác nhận và giữ số lượng hàng có thể bán theo mã sản phẩm |
| OrderRepository | Làm việc với database | Lưu và truy xuất đơn hàng theo hợp đồng của tầng nghiệp vụ |
| NotificationWorker | Gửi thông báo | Tiêu thụ sự kiện đơn hàng và gửi thông báo theo kênh đã cấu hình |

Mô tả rõ giúp nhận ra hai thành phần đang làm cùng một việc, hoặc một thành phần đang gánh quá nhiều trách nhiệm. Nếu không thể mô tả trách nhiệm bằng một câu cụ thể, có thể ranh giới của thành phần chưa rõ.

### 3.2. Xác định chủ sở hữu dữ liệu và bất biến

Một thành phần nên có quyền quyết định rõ ràng đối với dữ liệu và quy tắc nghiệp vụ mà nó bảo vệ. Cần ghi nhận:

- Dữ liệu được tạo ở đâu và ai có quyền cập nhật?
- Quy tắc nào phải luôn đúng đối với dữ liệu đó?
- Thành phần khác được đọc dữ liệu qua giao diện nào?
- Có cho phép thành phần khác ghi trực tiếp vào cùng bảng hoặc vùng trạng thái không?
- Khi dữ liệu thay đổi, bên nào phát thông báo hoặc cập nhật bản sao liên quan?

Ví dụ, thành phần Kho sở hữu quy tắc không giữ hàng vượt quá số lượng khả dụng. Thành phần Đơn hàng có thể yêu cầu giữ hàng qua hợp đồng Inventory, nhưng không tự sửa trường số lượng tồn kho trong bảng của Kho.

Quyền sở hữu không nhất thiết có nghĩa là chỉ một tiến trình được đọc dữ liệu. Nhiều thành phần có thể đọc cùng dữ liệu theo quyền được cấp. Điều quan trọng là ai chịu trách nhiệm bảo vệ quy tắc khi dữ liệu được thay đổi.

### 3.3. Tránh hai cực đoan về trách nhiệm

Một thành phần quá lớn có thể chứa nhiều quy tắc không liên quan. Khi thay đổi một quy tắc, nhiều phần khác bị kiểm thử hoặc triển khai lại. Một thành phần quá nhỏ lại có thể tạo ra nhiều lời gọi qua lại, khiến một thao tác đơn giản cần điều phối phức tạp.

Khi quyết định có nên tách thành phần, hãy xem xét:

- Các phần có thay đổi vì cùng một lý do không?
- Chúng có cùng một nhóm quy tắc và dữ liệu sở hữu không?
- Chúng có cần triển khai độc lập không?
- Giao tiếp giữa chúng có đơn giản và ổn định không?
- Việc tách có tạo thêm nhiều phụ thuộc thời gian chạy hoặc giao dịch phân tán không?

Một ranh giới tốt giúp gom các quy tắc liên quan và giới hạn những gì bên ngoài cần biết.

## 4. Ghi nhận quan hệ phụ thuộc

### 4.1. Quy ước hướng phụ thuộc

Một quan hệ phụ thuộc có nghĩa là thành phần A cần thành phần B để hoàn thành trách nhiệm của mình. Trong bản đồ phụ thuộc, nên thống nhất mũi tên:

**A → B nghĩa là A phụ thuộc vào B.**

Ví dụ, PlaceOrder → Inventory có nghĩa là luồng tạo đơn cần khả năng giữ hàng từ hợp đồng Inventory.

Cần phân biệt hướng phụ thuộc trong thiết kế với hướng gọi lúc chạy. Khi áp dụng Dependency Inversion, mã nghiệp vụ có thể phụ thuộc vào interface do lõi nghiệp vụ định nghĩa, trong khi adapter bên ngoài triển khai interface đó. Lúc chạy, lời gọi đi từ use case đến adapter; quan hệ mã nguồn giữa các lớp có thể hướng về abstraction nằm trong lõi.

### 4.2. Các loại phụ thuộc cần tìm

Không chỉ ghi nhận câu lệnh import hoặc lời gọi hàm. Một thành phần có thể phụ thuộc vào thành phần khác theo nhiều cách:

| Loại phụ thuộc | Dấu hiệu | Ví dụ |
|---|---|---|
| Mã nguồn hoặc biên dịch | Import, kế thừa, tham chiếu kiểu, liên kết thư viện | Module A import class của module B |
| Gọi lúc chạy | Gọi hàm, API, RPC hoặc callback | Use case gọi cổng thanh toán |
| Dữ liệu | Đọc, ghi hoặc giả định về cấu trúc dữ liệu chung | Hai dịch vụ cùng truy vấn bảng products |
| Sự kiện và thông điệp | Phụ thuộc vào tên sự kiện, schema, topic hoặc quy tắc xử lý | Consumer đọc OrderCreated |
| Điều khiển | Một thành phần quyết định nhánh xử lý nội bộ của thành phần khác | Truyền mode để yêu cầu service chọn thuật toán |
| Cấu hình và khởi tạo | Phụ thuộc vào biến môi trường, thứ tự khởi động hoặc cấu hình kết nối | Worker chỉ chạy sau khi cache được nạp |
| Triển khai và vận hành | Phụ thuộc vào phiên bản, địa chỉ, quyền, tài nguyên hoặc lịch chạy | Hai dịch vụ phải triển khai đồng bộ vì dùng chung schema |

Một quan hệ có thể thuộc nhiều loại. Ví dụ, một consumer vừa phụ thuộc lúc chạy vào broker, vừa phụ thuộc dữ liệu vào schema của message. Hãy ghi loại phụ thuộc quan trọng nhất và bổ sung ghi chú khi cần.

### 4.3. Ghi rõ cách sử dụng quan hệ

Chỉ ghi A phụ thuộc B đôi khi chưa đủ để dự đoán tác động. Hãy mô tả thêm:

- Phụ thuộc là bắt buộc hay tùy chọn?
- A chỉ đọc, ghi hay vừa đọc vừa ghi dữ liệu của B?
- Giao tiếp đồng bộ hay bất đồng bộ?
- Có phụ thuộc vào cấu trúc nội bộ hay chỉ dùng hợp đồng công khai?
- Khi B lỗi, A dừng, thử lại, dùng dữ liệu cũ hay chuyển sang chế độ dự phòng?
- Hai thành phần có cần cùng triển khai hoặc cùng phiên bản không?

Các thông tin này giúp phân biệt một phụ thuộc nhẹ, ổn định với một phụ thuộc có thể gây tác động dây chuyền.

## 5. Ví dụ: danh mục và bản đồ phụ thuộc của hệ thống đặt hàng

Giả sử hệ thống thương mại điện tử có các thành phần sau:

| ID | Thành phần | Trách nhiệm | Hợp đồng hoặc tài nguyên chính |
|---|---|---|---|
| C1 | Order API | Nhận và kiểm tra định dạng yêu cầu đặt hàng | HTTP API |
| C2 | PlaceOrder | Điều phối quy trình tạo đơn | Use case PlaceOrder |
| C3 | Inventory Adapter | Giữ và giải phóng tồn kho | Interface Inventory |
| C4 | Order Repository Adapter | Lưu và truy xuất đơn hàng | Implements OrderRepository; database access |
| C5 | Payment Adapter | Gửi yêu cầu thanh toán và nhận kết quả | Interface PaymentGateway |
| C6 | Event Publisher Adapter | Phát sự kiện nghiệp vụ | Implements EventPublisher; broker API |
| C7 | Notification Worker | Tiêu thụ sự kiện và gửi thông báo | Message consumer |
| C8 | Inventory Database | Lưu số lượng và trạng thái giữ hàng | Database schema |
| C9 | Orders Database | Lưu đơn hàng | Database schema |
| C10 | Payment Provider | Cung cấp dịch vụ thanh toán | External API |
| C11 | Message Broker | Chuyển tiếp sự kiện | Topic và message schema |

Danh mục này tách rõ thành phần nghiệp vụ, adapter, tài nguyên dữ liệu và hệ thống bên ngoài. Nhờ đó, khi một schema thay đổi, ta có thể tìm các adapter hoặc consumer sử dụng schema đó mà không mặc định mọi module đều bị ảnh hưởng.

### 5.1. Ma trận phụ thuộc

Ma trận sau mô tả tương tác lúc chạy: thành phần ở hàng gọi hoặc sử dụng thành phần ở cột. Với PlaceOrder, lời gọi được thực hiện qua các interface nghiệp vụ; ma trận ghi adapter nhận lời gọi lúc chạy. Dấu X cho biết có tương tác trực tiếp.

| Thành phần sử dụng | C2 | C3 | C4 | C5 | C6 | C7 | C8 | C9 | C10 | C11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 Order API | X | | | | | | | | | |
| C2 PlaceOrder | | X | X | X | X | | | | | |
| C3 Inventory Adapter | | | | | | | X | | | |
| C4 Order Repository | | | | | | | | X | | |
| C5 Payment Adapter | | | | | | | | | X | |
| C6 Event Publisher | | | | | | | | | | X |
| C7 Notification Worker | | | | | | | | | | X |

Ma trận là cách xem nhanh các quan hệ trực tiếp. Nó chưa biểu diễn đầy đủ chiều dữ liệu, thứ tự gọi, mức độ quan trọng hoặc phụ thuộc gián tiếp. Những thông tin đó cần được ghi trong danh mục quan hệ hoặc sơ đồ có chú giải.

### 5.2. Sơ đồ phụ thuộc

Theo quy ước mũi tên A → B là A phụ thuộc B, sơ đồ ở mức thành phần có thể biểu diễn như sau:

```mermaid
flowchart TD
    API[Order API] --> USECASE[PlaceOrder]
    USECASE --> INV[Inventory contract]
    USECASE --> REPO[OrderRepository contract]
    USECASE --> PAY[PaymentGateway contract]
    USECASE --> PUB[EventPublisher contract]
    INVADAPTER[Inventory Adapter] --> INV
    ORDERADAPTER[Order Repository] --> REPO
    PAYADAPTER[Payment Adapter] --> PAY
    EVENTADAPTER[Broker Publisher] --> PUB
    INVADAPTER --> INVDB[(Inventory Database)]
    ORDERADAPTER --> ORDERDB[(Orders Database)]
    PAYADAPTER --> PROVIDER[Payment Provider]
    EVENTADAPTER --> BROKER[(Message Broker)]
    WORKER[Notification Worker] --> BROKER
```

Sơ đồ thể hiện hướng phụ thuộc thiết kế: adapter triển khai và phụ thuộc vào abstraction, còn use case cũng phụ thuộc vào abstraction đó. Với consumer, Notification Worker phụ thuộc vào broker để nhận thông điệp; chiều dữ liệu của sự kiện lúc chạy đi từ broker đến worker, ngược với mũi tên phụ thuộc. Khi kiểm tra dependency graph, hãy ghi rõ đang vẽ quan hệ tham chiếu mã nguồn, quan hệ phụ thuộc lúc chạy hay chiều dữ liệu để tránh hiểu nhầm.

## 6. Từ danh sách đến phân tích tác động

Sau khi có danh mục và bản đồ phụ thuộc, hãy dùng chúng để lần theo phạm vi ảnh hưởng của một thay đổi cụ thể.

### 6.1. Truy vết từ thành phần thay đổi

Giả sử cần đổi cách lưu số lượng tồn kho trong Inventory Database:

1. Xác định thành phần trực tiếp truy cập schema: Inventory Adapter.
2. Tìm các hợp đồng mà adapter triển khai: Inventory.
3. Xác định các bên sử dụng hợp đồng: PlaceOrder và các luồng khác có yêu cầu giữ hoặc giải phóng hàng.
4. Kiểm tra hợp đồng có thay đổi ngữ nghĩa hay chỉ thay đổi cách lưu trữ.
5. Xác định kiểm thử cần chạy: unit test của use case, contract test của adapter và integration test với Inventory Database.
6. Kiểm tra cấu hình, migration, quyền truy cập và thứ tự triển khai nếu schema thay đổi.

Nếu hợp đồng Inventory giữ nguyên hành vi và adapter che giấu schema, phần lớn thay đổi có thể nằm trong adapter cùng kiểm thử tích hợp. Nếu thay đổi làm đổi ý nghĩa của thao tác giữ hàng, các bên sử dụng hợp đồng cũng cần được đánh giá.

### 6.2. Phân biệt ảnh hưởng trực tiếp và gián tiếp

- **Ảnh hưởng trực tiếp:** thành phần tham chiếu trực tiếp vào mã, dữ liệu, API hoặc hợp đồng vừa thay đổi.
- **Ảnh hưởng gián tiếp:** thành phần phụ thuộc vào một thành phần trực tiếp bị thay đổi, hoặc tham gia vào luồng dữ liệu và quy trình nghiệp vụ có liên quan.
- **Ảnh hưởng vận hành:** cấu hình, quyền, triển khai, giám sát, lịch chạy hoặc quy trình khôi phục cần điều chỉnh.
- **Ảnh hưởng kiểm thử:** bộ kiểm thử hoặc dữ liệu kiểm thử dựa trên hành vi cũ cần cập nhật.

Không nên kết luận rằng mọi nút có thể đi tới trên sơ đồ đều phải sửa. Đó là danh sách ứng viên cần đánh giá. Một hợp đồng ổn định có thể cô lập thay đổi và giữ cho bên sử dụng không cần biết chi tiết triển khai mới.

### 6.3. Xem xét độ mạnh của phụ thuộc

Có thể dùng các tiêu chí sau để đánh giá mức độ rủi ro:

| Tiêu chí | Rủi ro thấp hơn | Rủi ro cao hơn |
|---|---|---|
| Hợp đồng | API nhỏ, rõ, có phiên bản khi cần | Bên sử dụng dựa vào cấu trúc nội bộ |
| Quyền sở hữu dữ liệu | Một thành phần bảo vệ quy tắc ghi | Nhiều thành phần cùng ghi tùy ý |
| Hướng phụ thuộc | Phụ thuộc vào abstraction ổn định | Phụ thuộc ngược vào chi tiết triển khai |
| Thời điểm | Giao tiếp có vòng đời rõ ràng | Ngầm phụ thuộc thứ tự khởi động hoặc gọi |
| Triển khai | Có thể thay đổi và triển khai độc lập | Nhiều thành phần buộc phải phát hành cùng lúc |
| Kiểm thử | Có thể thay phụ thuộc bằng fake và kiểm thử hợp đồng | Phải khởi động nhiều hệ thống mới kiểm thử được |

Đánh giá không nên chỉ dựa vào số lượng phụ thuộc. Một thành phần có nhiều phụ thuộc nhỏ, ổn định và được kiểm soát có thể ít rủi ro hơn một thành phần chỉ có một phụ thuộc nhưng truy cập trực tiếp vào trạng thái toàn cục hoặc dữ liệu quan trọng của hệ thống khác.

## 7. Cách xây dựng danh mục trong một dự án thực tế

Có thể áp dụng quy trình sau cho một thay đổi hoặc một luồng nghiệp vụ:

1. **Mô tả thay đổi cần phân tích:** nêu dữ liệu, hành vi hoặc hợp đồng dự kiến thay đổi và lý do.
2. **Vẽ ranh giới:** xác định hệ thống, luồng nghiệp vụ và tài nguyên ngoài phạm vi mã nguồn.
3. **Thu thập thành phần:** đối chiếu mã nguồn, cấu hình, luồng dữ liệu, API và các tác vụ nền.
4. **Gán trách nhiệm:** mô tả kết quả mỗi thành phần chịu trách nhiệm và dữ liệu mà nó sở hữu.
5. **Ghi hợp đồng:** xác định API, interface, event, schema hoặc giao thức mà thành phần cung cấp và tiêu thụ.
6. **Ghi quan hệ:** xác định bên sử dụng, bên được sử dụng, loại giao tiếp, quyền đọc/ghi và phụ thuộc về vòng đời.
7. **Lập ma trận hoặc sơ đồ:** dùng một quy ước mũi tên nhất quán và đánh dấu phụ thuộc trực tiếp.
8. **Truy vết tác động:** đi từ thành phần thay đổi đến các bên liên quan, sau đó xác minh từng quan hệ bằng mã nguồn hoặc kiểm thử.
9. **Xác định kiểm thử và người sở hữu:** ghi nơi cần kiểm thử, người cần phối hợp và các điều kiện triển khai.
10. **Cập nhật bản đồ:** sửa danh mục khi kiến trúc hoặc hợp đồng thay đổi để lần phân tích sau không dựa trên thông tin cũ.

Một danh mục không cần hoàn hảo ngay ở lần đầu. Hãy đánh dấu quan hệ chưa xác minh, nguồn thông tin và người có thể xác nhận. Điều này giúp phân biệt sự thật đã kiểm tra với giả định trong quá trình phân tích.

## 8. Những dấu hiệu cần điều tra sâu hơn

Khi lập danh sách, một số dấu hiệu thường cho thấy ranh giới chưa tốt:

- Nhiều thành phần cùng sửa trực tiếp một bảng hoặc một biến trạng thái.
- Module nghiệp vụ import lớp cụ thể của hạ tầng hoặc tự khởi tạo kết nối.
- Một thành phần biết quá nhiều trường nội bộ của thành phần khác.
- Một thay đổi nhỏ buộc nhiều nhóm phải sửa mã cùng lúc.
- Các dịch vụ chỉ có thể triển khai khi tất cả đã nâng cấp đồng thời.
- Một sự kiện thay đổi schema nhưng không có danh sách consumer hoặc quy tắc tương thích.
- Kiểm thử của một module phải khởi động nhiều dịch vụ không liên quan.
- Thứ tự khởi động hoặc cập nhật dữ liệu chỉ được ghi nhớ bởi người vận hành.

Khi phát hiện dấu hiệu, hãy ghi rõ phụ thuộc nào gây ra rủi ro và hợp đồng nào cần được làm rõ. Có thể giảm liên kết bằng cách đóng gói trạng thái, đưa phụ thuộc qua interface, dùng dependency injection tại nơi lắp ghép, hoặc thiết lập kiểm thử hợp đồng ở ranh giới. Chỉ tách thành phần khi việc tách tạo ra quyền sở hữu và hợp đồng dễ hiểu hơn.

## 9. Kiểm tra chất lượng danh mục và bản đồ phụ thuộc

Trước khi dùng bản đồ để quyết định phạm vi thay đổi, hãy tự kiểm tra:

- [ ] Phạm vi hệ thống và thay đổi cần phân tích đã được mô tả rõ chưa?
- [ ] Các thành phần quan trọng trong luồng nghiệp vụ, dữ liệu và triển khai đã được ghi nhận chưa?
- [ ] Mỗi thành phần có trách nhiệm và chủ sở hữu dữ liệu đủ rõ không?
- [ ] Các hợp đồng cung cấp và tiêu thụ đã được nhận diện chưa?
- [ ] Mũi tên có tuân theo một quy ước thống nhất không?
- [ ] Phụ thuộc mã nguồn, lúc chạy, dữ liệu, sự kiện và vận hành đã được phân biệt chưa?
- [ ] Các quan hệ trực tiếp đã được xác minh bằng mã nguồn, cấu hình hoặc kiểm thử chưa?
- [ ] Tác động gián tiếp và điều kiện triển khai đã được xem xét chưa?
- [ ] Những giả định hoặc quan hệ chưa xác minh đã được đánh dấu chưa?
- [ ] Có thể chỉ ra kiểm thử ranh giới cần chạy khi từng hợp đồng thay đổi không?

**Kết luận:** Danh mục thành phần cho biết hệ thống có những đơn vị nào và ai chịu trách nhiệm về chúng. Bản đồ phụ thuộc cho biết các đơn vị cộng tác qua hợp đồng, dữ liệu và tài nguyên nào. Khi trách nhiệm, quyền sở hữu và hướng phụ thuộc được ghi nhận rõ, nhóm phát triển có thể truy vết tác động của thay đổi, chọn đúng ranh giới cần kiểm thử và nhận diện nơi cần áp dụng encapsulation, Dependency Inversion hoặc dependency injection để hạn chế thay đổi lan rộng.

