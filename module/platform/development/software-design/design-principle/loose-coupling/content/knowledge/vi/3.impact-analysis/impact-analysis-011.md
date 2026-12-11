# Ghi giả định và phần phụ thuộc chưa quan sát được

Phân tích tác động chỉ đáng tin khi nhóm hiểu cả những gì đã xác minh lẫn những gì mới đang giả định. Một sơ đồ có thể cho thấy các lời gọi hàm và interface rõ ràng, nhưng vẫn bỏ sót phụ thuộc được tạo lúc chạy, dữ liệu dùng chung, cấu hình môi trường, lịch tác vụ hoặc hành vi của hệ thống bên ngoài. Nếu xem phần chưa biết là không tồn tại, nhóm dễ đánh giá thấp phạm vi thay đổi.

Trong thiết kế thành phần liên kết lỏng, việc ghi nhận giả định và phần phụ thuộc chưa quan sát được giúp làm rõ giới hạn của hiểu biết hiện tại. Nhóm có thể xác định điều gì cần kiểm chứng trước khi sửa mã, chọn đúng kiểm thử và tránh để một thay đổi nhỏ gây lỗi ở nơi không được dự đoán.

Bài học này tập trung vào bốn việc:

1. Phân biệt sự thật đã xác minh, giả định và phần phụ thuộc chưa quan sát được.
2. Tìm các phụ thuộc ẩn trong mã nguồn, dữ liệu, cấu hình, thời gian chạy và vận hành.
3. Ghi lại bằng chứng, mức độ tin cậy, tác động nếu giả định sai và cách kiểm chứng.
4. Dùng sổ đăng ký giả định để cập nhật bản đồ phụ thuộc và lập kế hoạch kiểm thử.

## 1. Phân biệt điều đã biết và điều đang giả định

### 1.1. Sự thật đã xác minh

Một thông tin được xem là đã xác minh khi có bằng chứng phù hợp với loại quan hệ đang mô tả. Ví dụ:

- Mã nguồn cho thấy **OrderService** gọi interface **Inventory**.
- Cấu hình triển khai chỉ rõ **InventoryAdapter** được đăng ký làm implementation của interface đó.
- Truy vấn SQL hoặc quyền truy cập cho thấy một service đọc bảng **inventory_reservations**.
- Kiểm thử tích hợp chứng minh adapter ghi được dữ liệu vào cơ sở dữ liệu kiểm thử.
- Trace lúc chạy cho thấy một yêu cầu đi qua API đặt hàng rồi gọi dịch vụ kho.

Mỗi loại bằng chứng có giới hạn. Mã nguồn tĩnh có thể cho thấy một lời gọi tiềm năng nhưng không chứng minh nhánh đó luôn chạy. Một trace chỉ phản ánh những request đã được quan sát. Kiểm thử thành công xác nhận các trường hợp được kiểm thử, không tự chứng minh mọi tình huống vận hành.

### 1.2. Giả định

**Giả định** là điều nhóm đang tạm xem là đúng để tiếp tục phân tích hoặc thiết kế, nhưng chưa có bằng chứng đủ mạnh để xác nhận.

Ví dụ:

- Thao tác **reserveStock** là idempotent khi cùng một yêu cầu được gửi lại.
- Chỉ dịch vụ Kho được phép ghi vào bảng tồn kho.
- Event **OrderCreated** luôn được phát sau khi đơn hàng đã được lưu thành công.
- Cache được làm mới trong một khoảng thời gian đủ ngắn sau khi tồn kho thay đổi.
- Nhà cung cấp thanh toán duy trì tương thích với phiên bản API mà hệ thống đang dùng.

Giả định không nhất thiết sai. Vấn đề nằm ở việc không ghi nhận chúng, khiến người đọc bản đồ kiến trúc nhầm một điều chưa kiểm chứng thành sự thật.

### 1.3. Phần phụ thuộc chưa quan sát được

Một **phần phụ thuộc chưa quan sát được** là quan hệ có khả năng tồn tại nhưng chưa được tìm thấy, chưa thể xác nhận hoặc chưa được mô tả trong mô hình hiện tại.

Ví dụ, mã nguồn **PlaceOrder** chỉ tham chiếu interface **Inventory**, nhưng implementation được chọn từ cấu hình khi ứng dụng khởi động. Nếu chưa kiểm tra composition root hoặc cấu hình môi trường, ta chưa biết adapter nào thực sự được sử dụng.

Các trường hợp khác gồm:

- Một tác vụ định kỳ đọc cùng tệp CSV mà dịch vụ đang thay đổi.
- Một báo cáo chạy trực tiếp trên bảng dữ liệu mà service sở hữu.
- Một module tải plugin theo tên lớp từ cấu hình.
- Một worker tiêu thụ message từ topic nhưng topic và schema không được ghi trong sơ đồ.
- Một tiến trình khác sử dụng cùng cache key hoặc biến môi trường.
- Một thao tác vận hành thủ công được yêu cầu sau mỗi lần migration.

Không tìm thấy quan hệ trong mã nguồn không chứng minh rằng quan hệ đó không tồn tại. Có thể phụ thuộc nằm ở cấu hình, hạ tầng, dữ liệu hoặc một hệ thống nằm ngoài phạm vi repository đang xem.

### 1.4. Bảng phân biệt

| Trạng thái | Ý nghĩa | Cách ghi nhận |
|---|---|---|
| Đã xác minh | Có bằng chứng trực tiếp và phù hợp | Ghi nguồn, thời điểm và phạm vi bằng chứng |
| Giả định | Đang tạm tin là đúng nhưng chưa kiểm chứng đủ | Ghi điều kiện, lý do, tác động nếu sai |
| Chưa quan sát được | Có khả năng có quan hệ nhưng chưa tìm thấy hoặc chưa thể xác nhận | Ghi vùng cần điều tra và cách tìm bằng chứng |
| Đã bác bỏ | Đã kiểm tra trong phạm vi xác định và có bằng chứng cho thấy quan hệ không tồn tại ở đó | Ghi phạm vi kiểm tra; tránh khẳng định rộng hơn bằng chứng |

Hãy dùng trạng thái **chưa biết** khi chưa đủ thông tin. Không tự chuyển nó thành **không có phụ thuộc** chỉ vì chưa tìm thấy bằng chứng.

## 2. Vì sao các phụ thuộc ẩn dễ bị bỏ sót?

### 2.1. Phụ thuộc được tạo lúc chạy

Một module có thể không import trực tiếp implementation mà nhận nó từ dependency injection container, service locator, reflection hoặc plugin loader.

Ví dụ:

~~~ts
const adapterName = config.get("INVENTORY_ADAPTER");
const inventory = pluginRegistry.resolve<Inventory>(adapterName);

const placeOrder = new PlaceOrder(inventory, orderRepository);
~~~

Khi đọc riêng **PlaceOrder**, ta chỉ thấy hợp đồng **Inventory**. Muốn biết implementation thực tế, phải kiểm tra cấu hình và registry. Nếu một môi trường dùng **SqlInventory** còn môi trường khác dùng **RemoteInventory**, phạm vi ảnh hưởng của thay đổi có thể khác nhau.

### 2.2. Phụ thuộc qua dữ liệu dùng chung

Hai thành phần có thể không gọi nhau nhưng vẫn phụ thuộc vào cùng một cấu trúc dữ liệu:

- Nhiều service cùng đọc hoặc ghi một bảng.
- Một job báo cáo truy vấn trực tiếp database của dịch vụ nghiệp vụ.
- Một tiến trình khác đọc tệp mà ứng dụng tạo ra.
- Nhiều thành phần cùng sử dụng cache key hoặc quy ước đặt tên.
- Một dashboard hoặc script vận hành dựa vào trường dữ liệu nội bộ.

Đây là những quan hệ khó phát hiện nếu chỉ dựng đồ thị từ câu lệnh import và lời gọi hàm.

### 2.3. Phụ thuộc qua cấu hình và môi trường

Các biến môi trường, file cấu hình, secret reference, địa chỉ dịch vụ, feature flag và quyền truy cập có thể quyết định thành phần nào được kết nối hoặc hành vi nào được bật.

Ví dụ, **PAYMENT_ENDPOINT** quyết định adapter gọi nhà cung cấp nào; **ENABLE_ASYNC_ORDER_EVENTS** quyết định sự kiện được phát qua broker hay xử lý đồng bộ. Khi thay đổi tên biến, giá trị mặc định hoặc cách đọc cấu hình, các môi trường triển khai có thể có hành vi khác nhau.

Khi ghi nhận cấu hình, chỉ ghi tên khóa và mục đích sử dụng. Không đưa giá trị bí mật, token hoặc thông tin xác thực vào sổ đăng ký.

### 2.4. Phụ thuộc qua sự kiện và giao thức

Producer và consumer thường không có lời gọi trực tiếp đến nhau. Chúng vẫn phụ thuộc vào:

- Tên topic, queue hoặc event type.
- Schema và quy tắc tương thích của message.
- Khóa phân vùng, thứ tự thông điệp và quy tắc retry.
- Dead-letter queue và quy trình xử lý message lỗi.
- Quy tắc versioning và thời gian lưu message.

Một thay đổi schema có thể làm consumer cũ không đọc được message mới, ngay cả khi mã nguồn producer không tham chiếu đến consumer.

### 2.5. Phụ thuộc về thời gian và vận hành

Một số phụ thuộc chỉ xuất hiện khi xét thời điểm và quy trình:

- Worker chỉ chạy sau khi database migration hoàn tất.
- Cache cần được nạp trước khi API nhận request.
- Một cron job phải chạy sau khi tệp đầu vào được tạo.
- Hai dịch vụ cần cùng nâng cấp vì một schema không tương thích ngược.
- Người vận hành phải cấp quyền hoặc chạy một bước đồng bộ sau triển khai.
- Một hệ thống bên ngoài có giới hạn tốc độ hoặc cửa sổ bảo trì ảnh hưởng đến luồng nghiệp vụ.

Nếu chỉ ghi quan hệ thành phần mà bỏ qua thứ tự, thời gian và điều kiện vận hành, bản đồ phụ thuộc vẫn chưa phản ánh đầy đủ rủi ro.

## 3. Tìm phụ thuộc chưa quan sát được

Không có một kỹ thuật đơn lẻ nào tìm được mọi quan hệ. Hãy kết hợp kiểm tra mã nguồn, cấu hình, dữ liệu, môi trường chạy và bằng chứng vận hành.

### 3.1. Kiểm tra cấu trúc và điểm lắp ghép

Tìm các điểm tạo và kết nối thành phần:

- Composition root và dependency injection container.
- Đăng ký interface với implementation.
- Service locator và singleton.
- Reflection, dynamic import, plugin registry hoặc tên lớp lấy từ cấu hình.
- Factory, callback và event handler được đăng ký gián tiếp.
- Các nhánh chọn implementation theo môi trường hoặc feature flag.

Cần trả lời: implementation nào được chọn, ở môi trường nào, ai tạo nó và vòng đời của nó ra sao?

### 3.2. Kiểm tra cấu hình và tài nguyên

Đối chiếu các file cấu hình, manifest triển khai và tài liệu vận hành để tìm:

- Tên biến môi trường và feature flag.
- Database, schema, table, view và quyền truy cập.
- Cache namespace và key convention.
- Topic, queue, subscription và message schema.
- Đường dẫn tệp, bucket và lịch đồng bộ.
- Endpoint và phiên bản API bên ngoài.
- Job định kỳ, worker và thứ tự khởi động.

Tên khóa hoặc tên tài nguyên là manh mối để tìm nơi sử dụng. Hãy xác minh cả nơi khai báo lẫn nơi đọc hoặc ghi.

### 3.3. Theo dõi dữ liệu và luồng lúc chạy

Dùng log, distributed trace, metrics và audit record để kiểm tra quan hệ thực tế:

- Request đi qua service nào?
- Thành phần nào đọc hoặc ghi dữ liệu?
- Message được phát từ đâu và consumer nào nhận?
- Một thao tác có gọi dịch vụ ngoài hoặc job nền nào?
- Khi lỗi, hệ thống retry, fallback hay chuyển sang hàng đợi khác?

Quan sát lúc chạy giúp phát hiện những đường đi không rõ trong mã nguồn. Tuy nhiên, không có trace trong một khoảng thời gian không có nghĩa là đường đi không thể xảy ra. Có thể luồng hiếm, chỉ chạy theo lịch hoặc chỉ xuất hiện trong một môi trường khác.

### 3.4. Đối chiếu với người sở hữu và quy trình vận hành

Một số quan hệ không được thể hiện đầy đủ trong repository. Người duy trì service, database hoặc pipeline triển khai có thể xác nhận:

- Có consumer hoặc job nào khác sử dụng tài nguyên này không?
- Có tích hợp thủ công hoặc quy trình xử lý ngoại lệ nào không?
- Có môi trường nào dùng implementation khác không?
- Có hợp đồng tương thích ngược hoặc thời gian chuyển đổi nào cần giữ không?

Ghi rõ người xác nhận, ngày xác nhận và phạm vi họ có thể biết. Một câu trả lời từ chủ sở hữu giúp giảm bất định, nhưng vẫn nên giữ bằng chứng có thể kiểm tra khi rủi ro cao.

### 3.5. Bảng kỹ thuật điều tra

| Vùng kiểm tra | Manh mối cần tìm | Phụ thuộc có thể phát hiện |
|---|---|---|
| Mã nguồn | Import, interface, factory, reflection, registry | Phụ thuộc mã nguồn và runtime |
| Composition root | Binding, provider, lifecycle | Implementation được chọn và vòng đời |
| Cấu hình | Environment key, feature flag, endpoint | Phụ thuộc môi trường |
| Database | SQL, migration, quyền, view, trigger | Phụ thuộc dữ liệu và schema |
| Broker | Topic, consumer group, schema, retry | Phụ thuộc sự kiện |
| Tệp và storage | Path, bucket, format, lịch đồng bộ | Phụ thuộc tài nguyên dùng chung |
| Triển khai | Manifest, job, health check, startup order | Phụ thuộc vận hành |
| Observability | Trace, log, metric, audit | Quan hệ xảy ra lúc chạy |
| Chủ sở hữu | Runbook, xác nhận vận hành, quyết định kiến trúc | Quy trình và quan hệ ngoài mã nguồn |

## 4. Lập sổ đăng ký giả định và phần chưa biết

### 4.1. Các trường nên có

Không nên ghi giả định rải rác trong ghi chú hoặc chỉ nhớ trong cuộc họp. Hãy tạo một sổ đăng ký có cấu trúc và liên kết nó với thành phần hoặc quan hệ trong bản đồ phụ thuộc.

| Trường | Nội dung |
|---|---|
| ID | Mã duy nhất, ví dụ A-01 hoặc U-03 |
| Nội dung | Phát biểu cụ thể về điều đang giả định hoặc chưa biết |
| Thành phần liên quan | Thành phần, hợp đồng, dữ liệu hoặc môi trường liên quan |
| Loại | Giả định nghiệp vụ, dữ liệu, runtime, cấu hình, vận hành hoặc tích hợp |
| Trạng thái | Chưa kiểm chứng, đang xác minh, đã xác nhận, đã bác bỏ hoặc chấp nhận có điều kiện |
| Bằng chứng hiện có | File, dòng mã, cấu hình, trace, kiểm thử hoặc xác nhận của chủ sở hữu |
| Mức tin cậy | Thấp, trung bình hoặc cao, kèm lý do |
| Tác động nếu sai | Hành vi, dữ liệu, bảo mật, vận hành hoặc phạm vi triển khai bị ảnh hưởng |
| Cách kiểm chứng | Hành động cụ thể để tìm bằng chứng |
| Người phụ trách và hạn | Ai xác minh và khi nào cần có kết quả |
| Ngày cập nhật | Thời điểm trạng thái được đánh giá lại |

Mức tin cậy là nhận định có căn cứ, không phải xác suất chính xác. Nếu dùng thang điểm, hãy định nghĩa thang đó nhất quán trong nhóm và không biến một con số thiếu bằng chứng thành kết luận khoa học.

### 4.2. Viết giả định có thể kiểm chứng

Một câu như "dịch vụ kho hoạt động bình thường" quá chung chung. Hãy viết thành phát biểu cụ thể, có điều kiện và có cách kiểm tra.

Ví dụ:

- **Chưa rõ:** Hệ thống giữ hàng an toàn.
- **Có thể kiểm chứng:** Khi cùng một yêu cầu giữ hàng được gửi lại với cùng idempotency key, hệ thống chỉ tạo một reservation.
- **Bằng chứng cần tìm:** Hợp đồng API, mã xử lý idempotency và kiểm thử gửi lặp.
- **Tác động nếu sai:** Có thể giữ trùng số lượng và làm tồn kho khả dụng thấp hơn thực tế.

Một giả định tốt có thể được xác nhận hoặc bác bỏ. Nó chỉ ra chính xác điều nhóm đang dựa vào.

### 4.3. Ví dụ sổ đăng ký

Giả sử nhóm đang thay đổi cách lưu tồn kho và phát sự kiện sau khi tạo đơn:

| ID | Giả định hoặc điều chưa biết | Trạng thái | Tác động nếu sai | Cách kiểm chứng |
|---|---|---|---|---|
| A-01 | Chỉ Inventory Adapter ghi vào bảng reservation | Chưa kiểm chứng | Thay đổi schema làm hỏng job hoặc service khác | Tìm toàn bộ SQL, quyền ghi và xác nhận chủ sở hữu DB |
| A-02 | reserve xử lý idempotency key | Đang xác minh | Retry tạo nhiều reservation | Đọc implementation và kiểm thử gửi lặp |
| U-01 | Có consumer khác đọc trực tiếp topic OrderCreated | Chưa quan sát được | Đổi schema làm consumer ẩn lỗi | Kiểm tra broker registry, cấu hình và consumer deployment |
| A-03 | Cache tồn kho được vô hiệu hóa sau commit | Đã xác nhận trong phạm vi integration test | Đọc dữ liệu cũ sau khi giữ hàng | Ghi link test và giới hạn môi trường đã kiểm tra |

Trạng thái **đã xác nhận** phải đi cùng phạm vi bằng chứng. Ví dụ, kiểm thử tích hợp trên môi trường thử nghiệm không tự chứng minh mọi môi trường production có cùng cấu hình.

### 4.4. Đưa điều chưa biết vào bản đồ

Có thể dùng ký hiệu khác nhau để người đọc không nhầm quan hệ đã xác minh với giả định. Ví dụ:

~~~mermaid
flowchart LR
    ORDER[PlaceOrder] -->|Hợp đồng đã xác minh| INVENTORY[Inventory Adapter]
    INVENTORY --> DB[(Inventory Database)]
    REPORT[Reporting Job] -.->|Nghi vấn: đọc cùng bảng| DB
    BROKER[(Message Broker)] -.->|Chưa xác minh consumer khác| OTHER[Unknown Consumer]
~~~

Trong sơ đồ:

- Mũi tên liền biểu thị quan hệ đã được xác minh trong phạm vi ghi chú.
- Mũi tên nét đứt biểu thị quan hệ giả định hoặc chưa quan sát được.
- Nhãn nên nêu nguồn bằng chứng hoặc việc cần xác minh.

Không nên dùng sơ đồ để che giấu mức độ bất định. Nếu một quan hệ chưa rõ, hãy đánh dấu nó và liên kết với ID trong sổ đăng ký.

## 5. Đánh giá rủi ro của giả định

Không phải giả định nào cũng cần kiểm chứng ngay. Hãy ưu tiên theo tác động nếu sai và khả năng sai dựa trên bằng chứng hiện có.

### 5.1. Tác động nếu giả định sai

Xem xét hậu quả trên các khía cạnh:

- **Nghiệp vụ:** đơn hàng, thanh toán, quyền truy cập hoặc quy tắc tồn kho sai.
- **Dữ liệu:** mất dữ liệu, ghi đè, trùng lặp hoặc không nhất quán.
- **Bảo mật:** truy cập vượt quyền, lộ dữ liệu hoặc dùng nhầm thông tin xác thực.
- **Vận hành:** dịch vụ không khởi động, job không chạy hoặc triển khai thất bại.
- **Tích hợp:** API, message hoặc tệp không tương thích với bên tiêu thụ.
- **Phạm vi thay đổi:** thành phần khác phải sửa, kiểm thử hoặc triển khai cùng lúc.

### 5.2. Ưu tiên kiểm chứng

Có thể phân nhóm định tính:

| Mức ưu tiên | Đặc điểm | Hành động |
|---|---|---|
| Cao | Tác động lớn, chưa có bằng chứng đáng tin, khó khôi phục | Kiểm chứng trước khi chốt thiết kế hoặc triển khai |
| Trung bình | Tác động vừa phải hoặc có bằng chứng một phần | Lập kế hoạch kiểm chứng trong quá trình thực hiện |
| Thấp | Tác động nhỏ, dễ khôi phục và có cách kiểm soát | Ghi nhận, theo dõi và kiểm tra khi có thay đổi liên quan |

Một giả định có tác động lớn vẫn cần ưu tiên dù nhóm tin rằng nó có khả năng đúng. Ngược lại, một giả định chưa rõ nhưng hậu quả nhỏ và dễ khôi phục có thể được chấp nhận tạm thời nếu có người sở hữu và điều kiện xem xét lại.

### 5.3. Không đánh đồng thiếu bằng chứng với rủi ro thấp

Khi không có log, không có tài liệu hoặc không có người xác nhận, mức tin cậy nên giảm. Đừng kết luận một quan hệ ít rủi ro chỉ vì không tìm thấy dấu vết.

Đối với phụ thuộc chưa quan sát được, hãy ghi rõ vùng đã tìm và giới hạn của việc tìm kiếm. Ví dụ: "Đã kiểm tra mã nguồn của service A, chưa kiểm tra job trong repository B và cấu hình triển khai production". Mô tả như vậy giúp người tiếp nhận biết chính xác phần nào còn bỏ ngỏ.

## 6. Dùng sổ đăng ký trong một thay đổi thực tế

Giả sử nhóm muốn chuyển tồn kho từ một bảng SQL sang dịch vụ Kho riêng. Trước khi sửa, nhóm có thể ghi:

1. **Đã xác minh:** PlaceOrder gọi hợp đồng Inventory; implementation hiện tại dùng SQL adapter.
2. **Giả định:** chỉ adapter hiện tại ghi vào bảng tồn kho.
3. **Chưa quan sát được:** dashboard báo cáo và một job đồng bộ cũ có thể truy vấn trực tiếp bảng đó.
4. **Giả định:** thao tác giữ hàng có thể được retry an toàn.
5. **Chưa quan sát được:** môi trường staging và production có cùng binding cho interface Inventory hay không.

Từ các mục này, nhóm xác định các việc cần làm:

- Tìm toàn bộ truy vấn đọc/ghi bảng tồn kho và kiểm tra quyền DB.
- Tìm consumer, job, dashboard và script có sử dụng dữ liệu đó.
- Kiểm tra implementation được lắp ghép trong từng môi trường.
- Kiểm tra idempotency, xử lý timeout và hành vi retry.
- Xác định cách chuyển dữ liệu, thời điểm chuyển đổi và kế hoạch rollback.
- Bổ sung contract test cho interface Inventory và integration test cho adapter mới.

Nếu phát hiện một báo cáo đang đọc trực tiếp bảng cũ, báo cáo đó trở thành một phụ thuộc đã xác minh và cần được đánh giá. Nếu sau khi kiểm tra quyền, truy vấn, cấu hình và xác nhận chủ sở hữu mà không có consumer nào trong phạm vi đã xác định, nhóm có thể ghi kết luận giới hạn theo phạm vi đó. Không nên khẳng định rằng không có consumer nào ở toàn tổ chức nếu chưa kiểm tra các hệ thống liên quan.

## 7. Kiểm chứng và đóng giả định

### 7.1. Chọn cách kiểm chứng phù hợp

Tùy nội dung, có thể dùng:

- **Đọc mã nguồn và cấu hình:** xác minh import, binding, truy vấn, biến môi trường và đường đi dữ liệu.
- **Static analysis hoặc tìm kiếm repository:** tìm tham chiếu đến tên bảng, topic, cache key, API hoặc biến cấu hình.
- **Contract test:** xác nhận các adapter và consumer tuân thủ hợp đồng đã công bố.
- **Integration test:** kiểm tra kết nối, transaction, schema, quyền và hành vi với tài nguyên thật trong môi trường kiểm thử.
- **Trace hoặc log:** xác nhận luồng xảy ra trong một môi trường và khoảng thời gian cụ thể.
- **Kiểm thử lỗi và retry:** xác minh timeout, message trùng, mất kết nối và phục hồi.
- **Xác nhận từ chủ sở hữu:** làm rõ các quy trình hoặc tích hợp không nằm trong repository.

Hãy chọn bằng chứng có khả năng kiểm tra lại. Một nhận định miệng có thể hữu ích để định hướng điều tra, nhưng với giả định có tác động cao, cần bổ sung cấu hình, mã nguồn, kiểm thử hoặc hồ sơ vận hành.

### 7.2. Cập nhật trạng thái

Khi có bằng chứng mới, cập nhật sổ đăng ký:

- **UNVERIFIED:** chưa có bằng chứng đủ dùng.
- **INVESTIGATING:** đã xác định người phụ trách và đang kiểm chứng.
- **CONFIRMED:** bằng chứng hỗ trợ phát biểu trong phạm vi đã ghi.
- **REJECTED:** bằng chứng bác bỏ phát biểu.
- **ACCEPTED_WITH_GUARD:** chấp nhận tạm thời cùng biện pháp kiểm soát và điều kiện xem xét lại.

Tên trạng thái có thể điều chỉnh theo quy ước nhóm. Điều quan trọng là mọi người hiểu cùng một ý nghĩa và lịch sử thay đổi có thể truy vết.

### 7.3. Điều kiện để đóng một mục

Không đóng mục chỉ vì đã thực hiện một cuộc tìm kiếm. Hãy xác định trước tiêu chí hoàn thành:

- Phát biểu đã được xác nhận hoặc bác bỏ.
- Bằng chứng và phạm vi của bằng chứng đã được lưu.
- Bản đồ phụ thuộc đã được cập nhật nếu tìm thấy quan hệ mới.
- Kiểm thử hoặc biện pháp kiểm soát đã được bổ sung khi cần.
- Chủ sở hữu và người phân tích hiểu giới hạn còn lại.
- Nếu chấp nhận tạm thời, đã ghi điều kiện và thời điểm xem xét lại.

Một giả định bị bác bỏ cũng là kết quả có giá trị: nó ngăn nhóm tiếp tục dựa vào một hiểu biết sai.

## 8. Duy trì sổ đăng ký khi hệ thống thay đổi

Sổ đăng ký dễ lỗi thời nếu chỉ được lập trong một lần phân tích. Hãy cập nhật nó khi:

- Thêm hoặc thay implementation cho một interface.
- Đổi schema database, API, event hoặc message.
- Thêm job, worker, cron hoặc tích hợp mới.
- Thay đổi biến môi trường, feature flag hoặc cách triển khai.
- Thay đổi quyền đọc/ghi hoặc chủ sở hữu dữ liệu.
- Có sự cố cho thấy một phụ thuộc trước đây chưa được biết.
- Thêm hoặc bỏ một bước vận hành thủ công.

Trong review thay đổi, có thể hỏi: "Thay đổi này dựa trên giả định nào?", "Có phụ thuộc nào chưa được đưa vào bản đồ không?" và "Bằng chứng nào cho thấy các consumer hiện tại vẫn tương thích?". Những câu hỏi ngắn này giúp duy trì hiểu biết kiến trúc ngay trong quy trình phát triển.

## 9. Mẫu ghi nhận có thể dùng trong dự án

Mỗi mục có thể dùng mẫu sau:

~~~text
ID:
Loại: ASSUMPTION | UNOBSERVED_DEPENDENCY
Phát biểu:
Thành phần và hợp đồng liên quan:
Phạm vi môi trường:
Bằng chứng hiện có:
Giới hạn của bằng chứng:
Mức tin cậy: LOW | MEDIUM | HIGH
Tác động nếu sai:
Cách kiểm chứng:
Người phụ trách:
Hạn kiểm chứng:
Trạng thái:
Ngày cập nhật:
~~~

Ví dụ điền:

~~~text
ID: A-12
Loại: ASSUMPTION
Phát biểu: Retry cùng requestId không tạo thêm reservation.
Thành phần và hợp đồng liên quan: PlaceOrder -> Inventory.reserve
Phạm vi môi trường: API và worker xử lý đơn
Bằng chứng hiện có: Interface có requestId; chưa đọc implementation của mọi adapter.
Giới hạn của bằng chứng: Chưa xác minh adapter production và đường retry của worker.
Mức tin cậy: LOW
Tác động nếu sai: Giữ hàng trùng, làm giảm tồn kho khả dụng.
Cách kiểm chứng: Kiểm tra adapter production và chạy integration test gửi lặp.
Người phụ trách: Nhóm sở hữu Inventory
Hạn kiểm chứng: Trước khi phát hành thay đổi retry.
Trạng thái: UNVERIFIED
Ngày cập nhật: 2026-12-11
~~~

Không đưa mật khẩu, token, khóa bí mật hoặc dữ liệu cá nhân vào mẫu. Có thể ghi tên secret reference hoặc vị trí quản lý secret nếu cần truy vết cấu hình.

## 10. Tự kiểm tra chất lượng phân tích

Trước khi dùng kết quả để quyết định phạm vi thay đổi, hãy kiểm tra:

- [ ] Đã phân biệt sự thật đã xác minh, giả định và phụ thuộc chưa quan sát được chưa?
- [ ] Các phụ thuộc runtime, cấu hình, dữ liệu dùng chung, event và vận hành đã được xem xét chưa?
- [ ] Mỗi giả định có phát biểu cụ thể và có thể kiểm chứng không?
- [ ] Bằng chứng có nguồn, thời điểm và giới hạn rõ ràng không?
- [ ] Mức tin cậy có phản ánh chất lượng bằng chứng không?
- [ ] Tác động nếu giả định sai đã được đánh giá chưa?
- [ ] Các mục ưu tiên cao có người phụ trách và cách kiểm chứng không?
- [ ] Quan hệ mới phát hiện đã được đưa vào bản đồ phụ thuộc chưa?
- [ ] Các mục chấp nhận tạm thời có biện pháp kiểm soát và điều kiện xem xét lại không?
- [ ] Không có bí mật hoặc thông tin xác thực trong sổ đăng ký không?

**Kết luận:** Phân tích tác động luôn có giới hạn về những gì nhóm quan sát được. Ghi rõ giả định và phụ thuộc chưa quan sát được giúp biến phần không chắc chắn thành công việc có thể theo dõi: có phát biểu, bằng chứng, mức tin cậy, tác động nếu sai và cách kiểm chứng. Khi sổ đăng ký được duy trì cùng bản đồ phụ thuộc, nhóm có cơ sở tốt hơn để giới hạn phạm vi thay đổi, thiết kế kiểm thử ranh giới và giảm nguy cơ bị bất ngờ bởi những quan hệ ẩn.

