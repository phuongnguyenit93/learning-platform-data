# Kiến trúc tích hợp cùng lớp trung gian khi cần

## 1. Vai trò của kiến trúc tích hợp trong triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. ERP hiếm khi đứng độc lập: dữ liệu và sự kiện phải trao đổi với CRM, WMS, MES, POS, cổng hóa đơn, ngân hàng, thương mại điện tử, hệ thống nhân sự, báo cáo và các dịch vụ bên ngoài.

Kiến trúc tích hợp xác định **hệ thống nào sở hữu dữ liệu, hệ thống nào gửi/nhận sự kiện, giao diện nào được dùng, dữ liệu được biến đổi ra sao, lỗi được xử lý thế nào và ai chịu trách nhiệm vận hành end-to-end**. Một kết nối có thể chạy thành công ở mức kỹ thuật nhưng vẫn làm sai nghiệp vụ: nhận cùng một phiếu nhập hai lần, gửi lệnh thanh toán trùng, chuyển nhầm pháp nhân, ghi nhận hóa đơn trước khi có hàng hoặc làm mất dấu thời điểm giao dịch.

**Lớp trung gian (middleware)** là nhóm thành phần nằm giữa các ứng dụng để tiếp nhận, định tuyến, biến đổi, điều phối, xếp hàng, bảo mật, giám sát và xử lý giao tiếp. Lớp này có thể là API gateway, integration platform/iPaaS, message broker, ESB, nền tảng sự kiện, công cụ truyền file được quản trị hoặc tổ hợp phù hợp. Không phải dự án ERP nào cũng cần một nền tảng trung gian lớn; quyết định phụ thuộc vào số hệ thống, độ phức tạp, yêu cầu tin cậy, tốc độ thay đổi, quản trị và năng lực vận hành.

Sau bài này, người học có thể:

1. Phân biệt tích hợp point-to-point, hub-and-spoke, ESB, iPaaS, API-led và event-driven.
2. Xác định khi nào cần lớp trung gian và khi nào kết nối trực tiếp là đủ.
3. Chọn kiểu giao tiếp đồng bộ, bất đồng bộ, sự kiện, file/EDI hoặc batch theo đặc tính nghiệp vụ.
4. Thiết kế ownership dữ liệu, canonical model, mapping, idempotency, retry, dead-letter queue và reconciliation.
5. Đánh giá bảo mật, hiệu năng, khả năng mở rộng, tính sẵn sàng, giám sát và chi phí vòng đời.
6. Chuyển kiến trúc thành tài liệu, hợp đồng giao diện, ADR, SIT/UAT, cutover và runbook vận hành.

## 2. Nguyên tắc nền tảng của kiến trúc tích hợp

### 2.1. Tích hợp phải phục vụ quy trình đầu cuối

Không bắt đầu bằng câu hỏi “dùng API nào?” mà bắt đầu bằng **sự kiện nghiệp vụ và kết quả cần đạt**. Ví dụ, khi kho nhận hàng từ nhà cung cấp, quy trình có thể cần:

- WMS xác nhận số lượng thực nhận, lô/serial, kho và thời điểm.
- ERP kiểm tra PO, pháp nhân, đơn vị tính và quyền ghi nhận.
- ERP tạo goods receipt hoặc đưa giao dịch vào hàng đợi xử lý nếu thiếu điều kiện.
- Kết quả và mã chứng từ được phản hồi về WMS.
- Dữ liệu nhận được dùng cho matching hóa đơn, tồn kho và GR/IR theo chính sách.
- Hai bên có thể đối chiếu số sự kiện, số lượng và trạng thái.

Một API trả mã HTTP thành công chưa chứng minh cả quy trình hoàn tất. Phải xác định rõ **thành công ở tầng truyền thông**, **thành công ở tầng xử lý nghiệp vụ** và **thành công ở tầng tài chính/đối soát**.

### 2.2. Hệ thống sở hữu dữ liệu phải rõ

Mỗi miền dữ liệu cần có nguồn chủ hoặc quy tắc phân quyền sở hữu:

- ERP có thể là nguồn chính thức của pháp nhân, tài khoản kế toán, công nợ, đơn mua và bút toán.
- WMS có thể là nguồn của vị trí lưu trữ, tác vụ lấy hàng và sự kiện quét vật lý.
- CRM có thể là nguồn quản lý quan hệ, cơ hội và hoạt động bán hàng.
- Hệ thống nhân sự có thể là nguồn thông tin nhân viên và quan hệ tổ chức.
- Cổng hóa đơn hoặc ngân hàng là nguồn phản hồi chính thức về trạng thái xử lý ở phía dịch vụ đó.

Đây là ví dụ; doanh nghiệp phải xác nhận thực tế. **Không để hai hệ thống cùng tự ý sửa một trường dữ liệu mà không có quy tắc chủ sở hữu, phân xử xung đột và lịch sử thay đổi.**

### 2.3. Tách trách nhiệm và giảm phụ thuộc

Mỗi hệ thống nên giao tiếp qua hợp đồng giao diện được quản lý, không phụ thuộc vào cấu trúc bảng nội bộ hoặc cách đặt tên màn hình của bên kia. Một thay đổi schema phải có version, đánh giá consumer bị ảnh hưởng, kế hoạch tương thích và thời điểm chuyển đổi. Tránh để từng ứng dụng gọi trực tiếp hàng loạt ứng dụng khác với logic mapping riêng lẻ khó quản trị.

### 2.4. Bảo toàn sự thật và dấu vết

Giữ được nguồn gốc dữ liệu, mã giao dịch, thời điểm phát sinh, thời điểm gửi/nhận, kết quả xử lý và liên kết chứng từ. Khi cần sửa, hủy hoặc đảo, phát sinh hành động có tham chiếu và audit trail; không xóa hoặc ghi đè lịch sử để làm cho hai hệ thống trông giống nhau.

## 3. Khi nào nên dùng lớp trung gian?

Middleware hữu ích khi nó giải quyết một vấn đề kiến trúc cụ thể. Việc thêm một tầng cũng làm tăng chi phí, độ trễ, kỹ năng vận hành và thêm một điểm có thể lỗi.

### 3.1. Dấu hiệu cho thấy lớp trung gian có giá trị

- Có **nhiều hệ thống** cần trao đổi cùng dữ liệu hoặc sự kiện, với nhiều kết nối và định dạng khác nhau.
- Có nhu cầu dùng chung xác thực, throttling, routing, schema validation, logging, monitoring hoặc quản trị API.
- Có giao dịch cần **bất đồng bộ**, hàng đợi bền vững, xử lý lại, chống trùng và điều tiết tải.
- Một hệ thống nguồn không thể phụ thuộc vào việc ERP luôn sẵn sàng; cần tách thời điểm gửi và thời điểm xử lý.
- Cần điều phối một quy trình qua nhiều hệ thống, có trạng thái trung gian, timeout và bước bù trừ.
- Cần chuyển đổi dữ liệu, chuẩn hóa mã, enrich, kiểm tra schema hoặc quản lý nhiều giao thức.
- Có nhiều quốc gia/pháp nhân, nhiều đối tác hoặc nhiều môi trường cần quản trị tập trung.
- Cần tách vòng đời nâng cấp ERP khỏi vòng đời ứng dụng ngoài, giảm thay đổi trực tiếp giữa các hệ thống.
- Có yêu cầu bảo mật, audit, phân vùng mạng hoặc kiểm soát dữ liệu tập trung.

### 3.2. Khi kết nối trực tiếp có thể phù hợp

- Chỉ có một vài giao diện đơn giản, ít thay đổi, cùng một nhóm chịu trách nhiệm.
- ERP và ứng dụng ngoài đã có connector chuẩn được hỗ trợ, đáp ứng được bảo mật, retry và giám sát.
- Giao dịch có tần suất thấp, không cần orchestration hay hàng đợi riêng, và hai bên có thể xử lý lỗi/đối soát rõ ràng.
- Đội vận hành chưa có năng lực quản trị middleware và chi phí đưa thêm nền tảng lớn hơn lợi ích.
- Sản phẩm ERP cung cấp cơ chế tích hợp gốc đủ tin cậy cho phạm vi cụ thể.

**Kết nối trực tiếp không đồng nghĩa gọi thẳng database.** Direct API hoặc connector được hỗ trợ có thể là kiến trúc hợp lý; truy cập bảng nội bộ của ERP để đọc/ghi thường tạo phụ thuộc vào schema, khóa nghiệp vụ, logic validation và nâng cấp. Chỉ dùng khi nhà cung cấp cho phép rõ ràng và có thiết kế được kiểm soát.

### 3.3. Câu hỏi quyết định

| Câu hỏi | Nếu câu trả lời là “có” | Hệ quả kiến trúc cần xem xét |
|---|---|---|
| Nhiều consumer cần cùng một sự kiện? | Một nguồn, nhiều bên nhận. | Event broker/pub-sub hoặc cơ chế phân phối tương đương. |
| Hệ thống nhận có thể ngừng hoạt động tạm thời? | Không thể bắt nguồn chờ đồng bộ. | Queue bền vững, retry và DLQ. |
| Cần chuẩn hóa nhiều schema/giao thức? | Mỗi hệ thống có định dạng khác nhau. | Integration runtime, mapping và schema registry. |
| Cần quản trị API tập trung? | Có nhiều API/consumer/đối tác. | API gateway và API lifecycle governance. |
| Cần quy trình nhiều bước xuyên ứng dụng? | Một bước phụ thuộc kết quả bước trước. | Orchestration hoặc saga, trạng thái và compensation. |
| Cần trao đổi file lớn/EDI theo lịch? | Giao thức batch/đối tác là ràng buộc. | Managed File Transfer/EDI gateway và đối soát file. |
| Chỉ một kết nối chuẩn, ít rủi ro? | Ít logic trung gian. | Connector trực tiếp có kiểm soát có thể đủ. |

Không cộng số câu trả lời “có” để tự động quyết định. Hãy đánh giá mức độ trọng yếu, tần suất, yêu cầu thời gian, năng lực đội vận hành và tổng chi phí sở hữu.

## 4. Các mô hình topology tích hợp

### 4.1. Point-to-point

Mỗi cặp hệ thống kết nối trực tiếp với nhau.

~~~mermaid
flowchart LR
    ERP[ERP] <--> WMS[WMS]
    ERP <--> CRM[CRM]
    ERP <--> BANK[Ngân hàng]
    ERP <--> EINV[Cổng hóa đơn]
    WMS <--> TMS[TMS]
    CRM <--> ECOM[Thương mại điện tử]
~~~

**Ưu điểm:** đơn giản khi ít hệ thống, ít tầng, độ trễ thấp và dễ bắt đầu. **Nhược điểm:** số lượng giao diện tăng nhanh; logic mapping, xác thực, retry và log bị phân tán; một thay đổi có thể phải sửa nhiều consumer.

Nếu có n hệ thống và mỗi hệ thống cần trao đổi trực tiếp với nhiều hệ thống còn lại, số kết nối tiềm năng tăng theo n(n−1)/2 cho kết nối hai chiều giữa mọi cặp. Con số thực tế tùy hướng dữ liệu và nhu cầu, nhưng cho thấy chi phí phối hợp có thể tăng nhanh khi số ứng dụng tăng.

### 4.2. Hub-and-spoke

Các ứng dụng kết nối tới một trung tâm tích hợp; trung tâm định tuyến và biến đổi thông điệp.

~~~mermaid
flowchart TB
    WMS[WMS] <--> HUB["Integration Hub"]
    CRM[CRM] <--> HUB
    BANK[Ngân hàng] <--> HUB
    EINV[Cổng hóa đơn] <--> HUB
    MES[MES] <--> HUB
    HUB <--> ERP[ERP]
~~~

**Ưu điểm:** tập trung mapping, giám sát, routing và quản trị giao diện. **Rủi ro:** hub trở thành điểm nghẽn hoặc điểm lỗi lớn nếu thiết kế không có khả năng mở rộng, dự phòng và phân vùng. Cần tránh đưa mọi logic nghiệp vụ vào một hub nguyên khối.

### 4.3. ESB (Enterprise Service Bus)

ESB thường cung cấp năng lực tích hợp tập trung như routing, transformation, protocol mediation, service orchestration và quản lý thông điệp. Có thể phù hợp với môi trường doanh nghiệp có nhiều hệ thống lõi, giao thức và quy trình tích hợp phức tạp.

**Ưu điểm:** tập trung quản trị và tái sử dụng dịch vụ; có thể chuẩn hóa giao tiếp giữa các ứng dụng cũ/mới. **Hạn chế:** dễ tạo một bus quá tập trung, logic phức tạp khó thay đổi, đội vận hành cần kỹ năng chuyên sâu và nền tảng có thể trở thành phụ thuộc lớn. Không phải cứ có ESB là kiến trúc tự động tốt.

### 4.4. iPaaS / Integration Platform as a Service

iPaaS là nền tảng tích hợp được cung cấp như dịch vụ, thường hỗ trợ connector, workflow, mapping, API, quản lý kết nối và monitoring. Phù hợp khi doanh nghiệp cần kết nối cloud và hệ thống tại chỗ, triển khai nhanh nhiều adapter hoặc quản trị tích hợp qua dịch vụ nền tảng.

**Cần kiểm tra:** vị trí xử lý dữ liệu, vùng lưu trữ, kết nối private/on-premises, giới hạn throughput, chi phí theo connector/message/volume, khả năng export cấu hình, SLA, khóa nhà cung cấp và phương án khi dịch vụ không sẵn sàng. Không mặc định iPaaS hỗ trợ mọi giao thức hoặc mọi yêu cầu residency.

### 4.5. Event-driven architecture

Hệ thống phát ra **sự kiện** khi một điều đã xảy ra; một hoặc nhiều consumer đăng ký nhận sự kiện để xử lý độc lập.

~~~mermaid
flowchart LR
    WMS[WMS] -->|GoodsReceived| B["Event Broker"]
    B --> ERP[ERP]
    B --> BI[Data Platform]
    B --> Q[Quality System]
    ERP -->|ReceiptPosted| B
    B --> AP[Accounts Payable]
~~~

**Ưu điểm:** giảm phụ thuộc đồng bộ, hỗ trợ nhiều consumer và điều tiết tải. **Rủi ro:** eventual consistency, xử lý sai thứ tự, consumer trễ, duplicate và khó theo dõi một quy trình xuyên hệ thống nếu thiếu correlation ID và reconciliation.

### 4.6. Kiến trúc lai

Một chương trình ERP có thể dùng API gateway cho lệnh truy vấn/command, message broker cho sự kiện, MFT/EDI cho file đối tác và connector trực tiếp cho một vài ứng dụng chuẩn. Đây thường là lựa chọn thực tế hơn việc ép mọi luồng vào một giao thức.

| Mô hình | Phù hợp khi | Rủi ro cần quản trị |
|---|---|---|
| Point-to-point | Ít hệ thống, kết nối đơn giản. | Tăng số interface và logic trùng lặp. |
| Hub-and-spoke | Cần tập trung routing/mapping. | Hub quá tải hoặc thành điểm lỗi tập trung. |
| ESB | Nhiều hệ thống lõi, giao thức và mediation phức tạp. | Tập trung logic, chi phí và phụ thuộc nền tảng. |
| iPaaS | Nhiều cloud/on-prem, cần connector và quản trị dịch vụ. | Chi phí theo mức dùng, residency, vendor lock-in. |
| Event-driven | Nhiều consumer, xử lý bất đồng bộ, sự kiện có giá trị tái sử dụng. | Eventual consistency, ordering, duplicate và vận hành broker. |
| Hybrid | Nhiều loại giao tiếp và yêu cầu khác nhau. | Cần tiêu chuẩn chung để tránh kiến trúc chắp vá. |

## 5. Kiến trúc tham chiếu cho hệ sinh thái ERP

Một kiến trúc tham chiếu thường có các lớp sau. Không nhất thiết phải mua một sản phẩm cho từng lớp; một nền tảng có thể cung cấp nhiều năng lực, miễn là ranh giới trách nhiệm rõ.

~~~mermaid
flowchart TB
    subgraph Apps["Ứng dụng nghiệp vụ"]
      ERP[ERP]
      CRM[CRM]
      WMS[WMS]
      MES[MES]
      POS[POS / E-commerce]
      EXT[Ngân hàng / Hóa đơn / Đối tác]
    end
    subgraph Edge["Lớp truy cập và bảo vệ"]
      GW[API Gateway]
      MFT[Managed File Transfer / EDI]
    end
    subgraph Integration["Lớp tích hợp"]
      API[API Runtime / Connector]
      BROKER[Message Broker / Event Bus]
      FLOW[Orchestration / Workflow]
      MAP[Mapping / Validation / Enrichment]
    end
    subgraph Ops["Quản trị và vận hành"]
      SEC[Identity / Secrets / Policy]
      OBS[Logs / Metrics / Tracing / Alerts]
      REG[Schema / API / Interface Registry]
      RECON[Reconciliation / Exception Management]
    end
    Apps <--> GW
    Apps <--> MFT
    GW <--> API
    MFT <--> MAP
    API <--> MAP
    MAP <--> BROKER
    MAP <--> FLOW
    SEC --- GW
    SEC --- API
    SEC --- BROKER
    OBS --- API
    OBS --- BROKER
    OBS --- FLOW
    REG --- API
    REG --- MAP
    BROKER --> RECON
    FLOW --> RECON
~~~

### 5.1. Trách nhiệm từng lớp

| Lớp | Trách nhiệm | Không nên gánh |
|---|---|---|
| Ứng dụng nghiệp vụ | Quy tắc và dữ liệu thuộc miền của ứng dụng. | Logic tích hợp riêng lặp lại cho mọi consumer. |
| API gateway/edge | Xác thực, policy, routing, rate limit, bảo vệ API. | Logic kế toán hoặc quy trình nghiệp vụ sâu. |
| API runtime/connector | Gọi dịch vụ, chuyển đổi giao thức, kết nối adapter. | Quyết định quyền sở hữu dữ liệu không được phê duyệt. |
| Broker/event bus | Lưu đệm, phân phối, giữ thông điệp, quản lý consumer. | Tự quyết định giao dịch đã post hay chưa. |
| Mapping/validation | Chuẩn hóa schema, kiểm dữ liệu, enrich theo nguồn được phép. | Âm thầm sửa sai dữ liệu nguồn hoặc tạo giá trị kinh doanh tùy tiện. |
| Orchestration | Quản lý tiến trình nhiều bước, timeout, trạng thái và compensation. | Thay thế toàn bộ logic domain của ERP. |
| MFT/EDI | Truyền file có kiểm soát, mã hóa, xác nhận và lưu trữ. | Coi file đã gửi là nghiệp vụ đã hoàn tất. |
| Security/identity | Danh tính dịch vụ, secrets, policy, chứng thư và quyền. | Tài khoản dùng chung không có owner. |
| Observability | Theo dõi log, metric, trace, cảnh báo và correlation. | Chỉ ghi log kỹ thuật mà không liên kết mã chứng từ. |
| Reconciliation | So sánh sự kiện, số lượng, giá trị, trạng thái giữa hệ thống. | Tự sửa chênh lệch mà không có người phê duyệt. |

## 6. Chọn kiểu giao tiếp: đồng bộ, bất đồng bộ, event, batch hay EDI

### 6.1. API đồng bộ (synchronous request/response)

Ứng dụng gửi yêu cầu và chờ phản hồi trong cùng một phiên giao tiếp. Thích hợp cho truy vấn hoặc hành động cần phản hồi nhanh, chẳng hạn kiểm tra một mã khách hàng có tồn tại hoặc yêu cầu tính toán được hỗ trợ bởi dịch vụ.

**Ưu điểm:** phản hồi trực tiếp, luồng điều khiển dễ hiểu. **Rủi ro:** phụ thuộc độ sẵn sàng của bên nhận, timeout, chuỗi gọi dài và áp lực tải đồng thời. Nếu một yêu cầu đồng bộ đi qua nhiều hệ thống, độ trễ và điểm lỗi có thể cộng dồn.

### 6.2. Bất đồng bộ qua queue

Nguồn gửi thông điệp vào hàng đợi bền vững và không phải chờ consumer xử lý xong. Consumer xử lý sau, trả trạng thái qua callback, event hoặc truy vấn trạng thái.

Phù hợp với đơn hàng, nhận hàng, hóa đơn, đồng bộ master hoặc giao dịch có thể chờ trong thời gian ngắn. Phải thiết kế trạng thái **accepted/queued/processing/succeeded/failed** và cơ chế thông báo kết quả. Trạng thái “đã đưa vào queue” không đồng nghĩa nghiệp vụ đã được ERP chấp nhận.

### 6.3. Event/pub-sub

Sự kiện mô tả điều đã xảy ra, ví dụ **GoodsReceived**, **InvoicePosted**, **CustomerCreditBlocked**. Nhiều consumer có thể nhận cùng sự kiện để phục vụ quy trình riêng. Sự kiện cần có tên và ngữ nghĩa ổn định; tránh phát event quá chung chung như “RecordChanged” khiến consumer phải truy vấn lại mọi thứ và phụ thuộc cấu trúc nguồn.

### 6.4. Batch/file transfer

File phù hợp với khối lượng lớn, lịch định kỳ, đối tác chỉ hỗ trợ file hoặc trường hợp cần xử lý theo lô. Cần quy định:

- Quy ước tên file, schema/version, encoding, timezone và định dạng số/ngày.
- Mã batch/file ID, tổng số dòng, số lượng/giá trị kiểm soát, checksum nếu cần.
- Cách mã hóa, ký/xác thực, kênh truyền và quyền truy cập.
- File đến một phần, file trùng, file rỗng, sai schema, lỗi giữa chừng và retry.
- Xác nhận nhận file, xác nhận xử lý, báo cáo lỗi từng dòng và reconciliation.

**Không dùng tên file làm khóa duy nhất** nếu file có thể được gửi lại hoặc đổi tên. Cần batch ID và quy tắc nhận diện bản gửi lại.

### 6.5. EDI và giao thức đối tác

EDI có thể dùng cho đơn mua, xác nhận đơn, ASN, hóa đơn hoặc chứng từ logistics. Cần quản trị mapping giữa mã đối tác và mã nội bộ, version message, acknowledgement, lỗi từng segment/line và thời hạn phản hồi. Một đối tác gửi ASN không có nghĩa kho đã xác nhận nhận hàng; ASN là thông tin dự kiến/đã gửi theo ngữ nghĩa hợp đồng, GR là sự kiện nhận thực tế theo quy trình kho.

### 6.6. Ma trận chọn giao tiếp

| Nhu cầu | Kiểu phù hợp để đánh giá | Câu hỏi thiết kế |
|---|---|---|
| Tra cứu giá/điều kiện cần phản hồi tức thời | API đồng bộ | Timeout bao lâu, cache có được phép, dữ liệu stale xử lý ra sao? |
| Ghi nhận giao dịch cần xử lý tin cậy dù bên nhận tạm ngừng | Queue bất đồng bộ | Ai theo dõi trạng thái và khi nào được báo thành công? |
| Một sự kiện cần nhiều consumer | Pub/sub event | Version, ordering, retention và consumer lag ra sao? |
| Trao đổi lượng lớn theo giờ/ngày | Batch/file | Có control total, file manifest và báo cáo lỗi không? |
| Kết nối nhà cung cấp/khách hàng theo chuẩn trao đổi | EDI | Mapping partner, acknowledgement và version nào áp dụng? |

Không có một giao thức tốt nhất cho tất cả. Cùng một quy trình có thể dùng API để tạo yêu cầu, event để thông báo trạng thái và batch để đối soát cuối ngày.

## 7. Thiết kế quyền sở hữu dữ liệu và luồng thông tin

### 7.1. Xác định System of Record (SoR)

Với mỗi miền dữ liệu, ghi:

| Miền dữ liệu | SoR cần được chỉ định | Consumer điển hình |
|---|---|---|
| Pháp nhân, ledger, tài khoản kế toán | ERP hoặc hệ thống master được doanh nghiệp chỉ định. | WMS, BI, ngân hàng interface. |
| Nhà cung cấp và điều khoản thanh toán | Supplier master/MDM hoặc ERP theo mô hình quản trị. | Procurement, AP, cổng hóa đơn. |
| Vị trí kho, tác vụ lấy hàng | WMS nếu WMS là hệ thống điều hành kho. | ERP, TMS, BI. |
| Đơn mua và công nợ | ERP theo phạm vi kế toán đã duyệt. | WMS, cổng hóa đơn, ngân hàng, BI. |
| Cơ hội và hoạt động khách hàng | CRM theo mô hình dữ liệu doanh nghiệp. | ERP, e-commerce, BI. |
| Trạng thái lệnh chuyển tiền | Ngân hàng là nguồn phản hồi về xử lý phía ngân hàng; ERP giữ liên kết thanh toán và công nợ. | Treasury, AP, GL. |

Một miền có thể có **master data owner**, **transaction owner** và **system of record** khác nhau; phải ghi rõ từng loại. Ví dụ MDM quản trị mã nhà cung cấp, ERP giữ bản sao theo pháp nhân và cổng ngân hàng trả trạng thái thanh toán. Không mặc định một hệ thống là SoR cho mọi trường.

### 7.2. Mô hình phân phối dữ liệu

- **Publish:** nguồn phát sự kiện/đẩy bản thay đổi đến consumer.
- **Subscribe:** consumer đăng ký nhận sự kiện theo miền.
- **Request:** ứng dụng chủ cung cấp API để consumer hỏi thông tin.
- **Replicate:** dữ liệu được sao chép cho mục đích đọc/báo cáo, có SLA freshness.
- **Synchronize:** hai chiều, chỉ khi có quy tắc phân xử xung đột và owner rõ.

Nếu dùng đồng bộ hai chiều, cần nêu **trường nào có thể cập nhật từ mỗi bên, độ ưu tiên khi xung đột, version/ETag, người phê duyệt, xử lý offline và cách giải quyết dữ liệu không hợp lệ**. Không gọi mọi luồng hai chiều là “sync” mà không định nghĩa hướng sở hữu.

## 8. Canonical data model, mapping và chất lượng dữ liệu

Khi nhiều hệ thống dùng schema khác nhau, có thể xây **canonical model** (mô hình dữ liệu trung gian chuẩn) để giảm số mapping cặp đôi. Ví dụ ERP dùng mã đơn vị chiếc, WMS dùng mã nội bộ khác, đối tác dùng UOM code khác; mapping chuyển chúng về đơn vị và mã chuẩn theo danh mục được duyệt.

### 8.1. Các bước mapping

1. **Identify:** nhận diện loại message và version.
2. **Validate structure:** kiểm trường bắt buộc, kiểu dữ liệu, schema, encoding và kích thước.
3. **Resolve identity:** mapping pháp nhân, đối tác, vật tư, kho, đơn vị tính, tiền tệ và mã thuế.
4. **Normalize:** chuẩn hóa format ngày, decimal, timezone, code set và đơn vị.
5. **Enrich:** bổ sung dữ liệu từ nguồn có thẩm quyền khi được phép; ghi rõ nguồn và thời điểm.
6. **Business validation:** kiểm điều kiện như PO tồn tại, pháp nhân phù hợp, số lượng dương, trạng thái hợp lệ.
7. **Transform:** chuyển sang schema đích và giữ quan hệ tham chiếu.
8. **Route:** gửi đúng API/queue/file và đúng môi trường/pháp nhân.
9. **Persist evidence:** lưu source ID, correlation ID, mapping version, kết quả và lỗi.

### 8.2. Không làm mất độ chính xác

- Số tiền nên có tiền tệ rõ; không dùng chuỗi đã format theo locale làm giá trị tính toán.
- Ngày giờ phải có timezone/offset hoặc quy tắc rõ nếu chỉ có date.
- Số lượng phải có UOM và hệ số quy đổi phiên bản phù hợp.
- Mã pháp nhân, kho, đối tác và tài khoản không được suy từ tên hiển thị.
- Trường optional phải phân biệt null, rỗng, không biết và không áp dụng nếu nghiệp vụ yêu cầu.
- Không làm tròn giá trị giữa chừng nếu chính sách chỉ cho phép làm tròn ở bước xác định.

### 8.3. Ví dụ payload sự kiện

~~~json
{
  "eventId": "WMS-GR-2028-00081",
  "eventType": "GoodsReceived",
  "schemaVersion": "1.0",
  "sourceSystem": "WMS-K01",
  "legalEntity": "LE-VN01",
  "warehouse": "K01",
  "purchaseOrder": "PO-0081",
  "eventTime": "2028-06-30T22:40:00+07:00",
  "sourceRecordedAt": "2028-06-30T22:41:00+07:00",
  "items": [
    {
      "lineId": "10",
      "itemCode": "HH-08",
      "quantity": "60",
      "unitOfMeasure": "EA",
      "lot": "L8"
    }
  ],
  "correlationId": "PROC-PO-0081",
  "traceContext": "trace-context-value"
}
~~~

Payload trên chỉ minh họa hợp đồng dữ liệu; không phải API chuẩn của ERP/WMS cụ thể. Trong triển khai thật, cần quyết định kiểu số, schema, quy tắc null, chữ ký, event ID, version và trường dữ liệu nhạy cảm. Không gửi thông tin cá nhân hoặc dữ liệu tài chính nhạy cảm nếu consumer không cần.

## 9. API contract và quản lý phiên bản

API là hợp đồng giữa producer và consumer. Tối thiểu phải định nghĩa:

- Resource/operation hoặc event name và ý nghĩa nghiệp vụ.
- Request/response schema, trường bắt buộc, định dạng, đơn vị, timezone và mã lỗi.
- Authentication/authorization, scope, service identity và rate limit.
- Idempotency key cho lệnh có thể gửi lại; correlation ID cho truy vết.
- Timeout, retry, backoff, pagination, batch size và giới hạn payload.
- Quy tắc versioning, backward compatibility, deprecation và thời gian hỗ trợ phiên bản cũ.
- SLA/SLO, lịch bảo trì, thông báo sự cố và kênh hỗ trợ.
- Quy tắc xử lý dữ liệu sai, duplicate, conflict và reconciliation.

### 9.1. Versioning không chỉ là đổi số

Thay đổi có thể **compatible** hoặc **breaking**. Thêm một trường optional thường ít ảnh hưởng hơn việc đổi nghĩa trường, đổi kiểu dữ liệu, đổi timezone, đổi mã trạng thái hoặc biến trường optional thành bắt buộc. Phải kiểm consumer thật trước khi phát hành.

Với breaking change:

1. Tạo version mới hoặc lộ trình chuyển đổi có kiểm soát.
2. Thông báo consumer và owner.
3. Chạy contract test trên cả phiên bản cũ/mới.
4. Cho phép giai đoạn song song nếu phù hợp.
5. Theo dõi usage và lỗi của phiên bản cũ.
6. Chỉ ngừng phiên bản cũ sau phê duyệt và xác nhận không còn consumer.

Không tự động phát hành thay đổi schema chỉ vì đội ERP đã deploy bản nâng cấp.

## 10. Độ tin cậy: idempotency, retry, timeout và dead-letter queue

Một hệ thống tích hợp phải giả định rằng **message có thể gửi lại, phản hồi có thể mất, consumer có thể dừng giữa chừng và trạng thái có thể không rõ**. Cần thiết kế từ đầu thay vì xử lý thủ công khi sự cố xảy ra.

### 10.1. Idempotency

Một thao tác idempotent khi gửi lại cùng yêu cầu trong điều kiện khóa nhận diện giống nhau không tạo thêm tác động kinh tế ngoài ý muốn. Ví dụ WMS gửi GR event ID **WMS-GR-2028-00081** nhận 60 chiếc; ERP đã tạo chứng từ nhưng phản hồi timeout. WMS gửi lại cùng event ID và cùng payload; ERP phải nhận ra sự kiện đã xử lý và trả lại kết quả cũ hoặc trạng thái hiện tại, không tạo thêm 60 chiếc.

Khóa idempotency phải có phạm vi duy nhất và thời hạn lưu phù hợp. **Không dùng mỗi timestamp hoặc số dòng** nếu chúng có thể trùng. Nếu cùng event ID nhưng payload khác, đưa vào conflict; không coi đó là retry bình thường.

### 10.2. Retry có kiểm soát

Retry phù hợp với lỗi tạm thời như timeout hoặc dịch vụ chưa sẵn sàng. Không retry vô hạn với lỗi nghiệp vụ như sai mã pháp nhân, PO không tồn tại hoặc dữ liệu thiếu. Có thể dùng exponential backoff và jitter; số lần/thời gian retry phải dựa vào SLA, tải và năng lực hệ thống.

| Loại lỗi | Cách xử lý thường cần đánh giá |
|---|---|
| Timeout/connection reset | Tra cứu trạng thái trước khi gửi lại; dùng idempotency key. |
| HTTP 429 / throttling | Tôn trọng retry-after hoặc chính sách backoff, điều tiết tải. |
| HTTP 5xx/service unavailable | Retry có giới hạn, circuit breaker và alert nếu kéo dài. |
| Schema/validation error | Không retry tự động liên tục; đưa vào exception với nguyên nhân và owner. |
| Business rejection | Trả lỗi nghiệp vụ rõ; sửa dữ liệu hoặc trạng thái theo quy trình rồi gửi yêu cầu mới có tham chiếu. |
| Authentication/authorization error | Chặn và cảnh báo Security/Operations; không lặp vô hạn credential sai. |

### 10.3. Dead-letter queue (DLQ)

DLQ lưu thông điệp không thể xử lý sau số lần thử hoặc do lỗi cần con người xem xét. Mỗi record cần có **message ID, source, thời gian, lỗi, số lần retry, correlation ID, payload reference được bảo vệ và owner**. Runbook phải định nghĩa ai được xem dữ liệu, ai sửa nguyên nhân, ai được phép replay và cách tránh replay tạo giao dịch trùng.

Không xóa message trong DLQ để làm sạch dashboard. Phải có disposition: sửa và replay, từ chối có lý do, chuyển xử lý thủ công được phê duyệt hoặc xác nhận không áp dụng; lưu dấu vết.

### 10.4. Timeout và circuit breaker

Timeout ngăn một request chờ vô hạn. Circuit breaker có thể tạm ngừng gọi một dịch vụ đang lỗi để tránh khuếch đại sự cố; cần định nghĩa ngưỡng mở, thời gian chờ, thử phục hồi và cảnh báo. Khi breaker mở, message có được đưa vào queue hay bị từ chối cần theo thiết kế; không làm mất giao dịch.

## 11. Thứ tự sự kiện, giao dịch nhiều bước và eventual consistency

### 11.1. Ordering

Một PO có thể nhận nhiều lần, một đơn hàng có nhiều cập nhật. Nếu event GR lần hai đến trước lần một, consumer cần biết cách xử lý. Có thể yêu cầu ordering theo **aggregate/business key** như PO line hoặc inventory item, nhưng không nhất thiết phải khóa thứ tự toàn bộ hệ thống vì sẽ giảm throughput.

Phải phân biệt:

- Event time: lúc nghiệp vụ xảy ra.
- Received time: lúc consumer nhận.
- Processing time: lúc xử lý.
- Sequence/version: thứ tự logic của đối tượng nếu nguồn cung cấp.

Nếu event cũ đến sau event mới, consumer phải so version hoặc kiểm trạng thái hiện tại; không tự đảo trạng thái chỉ vì message đến muộn.

### 11.2. Eventual consistency

Trong xử lý bất đồng bộ, hai hệ thống có thể không đồng nhất tức thời. Điều này chấp nhận được nếu nghiệp vụ biết rõ **khoảng thời gian trễ cho phép, trạng thái trung gian, cách tra cứu và cơ chế sửa sai**.

Ví dụ WMS xác nhận nhận hàng lúc 10:00, ERP ghi nhận lúc 10:02. Trong hai phút đó, báo cáo ERP có thể chưa phản ánh số lượng mới. Nếu AP bắt đầu đối chiếu ngay, cần trạng thái “đang chờ đồng bộ” thay vì kết luận không có GR.

### 11.3. Saga và compensation

Một quy trình xuyên nhiều hệ thống hiếm khi có một giao dịch ACID duy nhất. Ví dụ tạo đơn bán ở ERP, giữ tồn ở WMS, tạo vận đơn ở TMS và gửi xác nhận cho khách. Nếu TMS từ chối sau khi ERP đã tạo đơn và WMS đã giữ hàng, cần hành động bù trừ: hủy reservation, cập nhật trạng thái đơn, thông báo người xử lý.

**Saga** là mẫu điều phối chuỗi bước có trạng thái và hành động bù trừ khi một bước thất bại. Compensation không phải lúc nào cũng là rollback kỹ thuật: nếu hàng đã rời kho hoặc tiền đã chuyển, có thể cần giao dịch nghiệp vụ mới như trả hàng, credit note hoặc hoàn tiền, có phê duyệt và dấu vết.

## 12. Bảo mật và bảo vệ dữ liệu trong lớp tích hợp

Lớp trung gian thường nhìn thấy dữ liệu từ nhiều ứng dụng, nên có thể trở thành vùng tập trung rủi ro. Cần thiết kế security end-to-end:

1. **Identity:** dùng service principal/service account riêng theo ứng dụng hoặc miền; không dùng tài khoản người dùng cá nhân cho tích hợp chạy nền.
2. **Least privilege:** chỉ cấp quyền API, pháp nhân, đối tượng và thao tác cần thiết; phân biệt đọc, tạo, duyệt và ghi sổ.
3. **Authentication:** dùng cơ chế được nền tảng hỗ trợ như OAuth 2.0/client credentials, mTLS, certificate hoặc cơ chế đối tác được phê duyệt.
4. **Authorization:** kiểm scope/role ở gateway và ứng dụng đích; không tin rằng thông điệp đến từ middleware thì mặc nhiên hợp lệ.
5. **Encryption:** mã hóa khi truyền và khi lưu theo chính sách; quản lý certificate/key và thời hạn xoay vòng.
6. **Secrets management:** lưu secret trong vault/secret manager; không hard-code trong script, file cấu hình hoặc log.
7. **Data minimization:** chỉ truyền trường consumer cần; masking/tokenization dữ liệu nhạy cảm trong log và môi trường thử.
8. **Network segmentation:** phân vùng mạng, private connectivity, allowlist và kiểm soát outbound/inbound phù hợp.
9. **Audit:** ghi actor/service identity, correlation ID, thời gian, hành động và kết quả; bảo vệ log khỏi sửa trái phép.
10. **Data residency/retention:** xác định nơi xử lý, sao lưu, lưu log và xóa dữ liệu theo yêu cầu đã được chuyên gia xác nhận.

### 12.1. Tránh rò rỉ dữ liệu qua log và lỗi

Không ghi nguyên payload chứa thông tin ngân hàng, định danh cá nhân, token, mật khẩu hoặc bí mật thương mại vào log chung. Dùng trường tham chiếu, masking và phân quyền truy cập. Khi cần chẩn đoán, cung cấp bản dữ liệu tối thiểu, đã được phép và có thời hạn lưu.

### 12.2. Trust boundary

~~~mermaid
flowchart LR
    subgraph External["Vùng đối tác / Internet"]
      PARTNER[Đối tác / Ngân hàng]
    end
    subgraph Edge["Vùng biên được bảo vệ"]
      WAF[WAF / API Gateway]
    end
    subgraph Integration["Vùng tích hợp"]
      INT[Runtime / Broker]
      VAULT[Secrets / Identity]
    end
    subgraph Internal["Vùng ứng dụng nội bộ"]
      ERP[ERP]
      WMS[WMS]
    end
    PARTNER <-->|TLS / mTLS| WAF
    WAF <--> INT
    VAULT --- WAF
    VAULT --- INT
    INT <-->|Private network| ERP
    INT <-->|Private network| WMS
~~~

Sơ đồ chỉ minh họa ranh giới tin cậy; vùng mạng, thiết bị bảo vệ và luồng thực tế phải theo kiến trúc an ninh của doanh nghiệp. Mọi đường kết nối phải có owner, mục đích, port/protocol, dữ liệu truyền và quy trình cấp/thu hồi quyền.

## 13. Quan sát và vận hành tích hợp

Một tích hợp không có monitoring và runbook là một tích hợp chưa sẵn sàng vận hành. Phải có thể trả lời: **giao dịch nào đang ở đâu, bị lỗi vì sao, ai xử lý, tác động đến quy trình và đã đối soát chưa?**

### 13.1. Log, metric và trace

| Thành phần | Ví dụ | Mục đích |
|---|---|---|
| **Correlation ID** | PROC-PO-0081 | Theo dõi một quy trình qua nhiều message/hệ thống. |
| **Message/Event ID** | WMS-GR-2028-00081 | Nhận diện một sự kiện duy nhất và retry. |
| **Trace ID/Span ID** | Trace context theo chuẩn được chọn | Theo dõi thời gian và lỗi qua các service. |
| **Business key** | PO-0081 / invoice ID | Liên kết log với chứng từ nghiệp vụ. |
| **Metric** | Throughput, latency, error rate, queue lag, retry count, DLQ depth | Phát hiện suy giảm và xu hướng. |
| **Audit record** | Actor, action, timestamp, reason, result | Điều tra, kiểm toán và trách nhiệm. |

Không dùng số PO hoặc mã khách hàng làm correlation ID duy nhất cho toàn bộ message vì một chứng từ có thể phát sinh nhiều sự kiện. Có thể dùng correlation ID cấp quy trình và event ID riêng cho từng sự kiện.

### 13.2. Dashboard vận hành tối thiểu

- Tỷ lệ message thành công/thất bại theo interface, consumer và pháp nhân.
- Độ trễ từ event time đến received/processed/posted.
- Queue depth, oldest message age, consumer lag và số retry.
- Số message trong DLQ và tuổi tồn đọng.
- API availability, latency percentile, rate limit và authentication errors.
- Số giao dịch chưa đối soát, tổng giá trị/số lượng chênh lệch.
- Lịch sử deploy/schema change và các cảnh báo liên quan.

### 13.3. Runbook xử lý sự cố

Runbook cần mô tả:

1. Dấu hiệu, mức độ ảnh hưởng và cách xác định interface đang lỗi.
2. Cách tra correlation ID, event ID và business document.
3. Quyết định dừng consumer, bật circuit breaker hoặc đưa luồng vào chế độ chờ.
4. Cách phân loại lỗi tạm thời, lỗi dữ liệu, lỗi nghiệp vụ, quyền và lỗi nguồn.
5. Người được phép sửa dữ liệu hoặc replay; các bước xác minh chống trùng trước replay.
6. Cách đối soát sau phục hồi và thông báo người dùng/đối tác.
7. Cách ghi incident, nguyên nhân gốc, hành động phòng ngừa và thời hạn.

Không cho phép replay toàn bộ queue chỉ để giảm backlog khi chưa xác định message nào đã tạo giao dịch ở ERP. Phải tra trạng thái nghiệp vụ trước, dùng idempotency và chọn đúng nhóm message.

## 14. Yêu cầu phi chức năng: hiệu năng, khả dụng và phục hồi

### 14.1. Định lượng tải

Đừng ghi chung “tích hợp phải nhanh”. Mỗi luồng cần có:

- Số giao dịch trung bình và cao điểm theo giờ/ngày.
- Kích thước payload, số dòng/chi tiết, file size và tỷ lệ tăng dự kiến.
- Độ trễ mục tiêu từ nguồn đến đích và thời gian xử lý cuối.
- Thời gian phản hồi API, timeout, batch window và thời gian backlog được phép.
- Thời gian cao điểm, ngày khóa sổ, chiến dịch bán hàng và lịch bảo trì.

Ví dụ giả định: một WMS phát **12.000 sự kiện nhận/xuất mỗi giờ** trong cao điểm. Trung bình theo giờ là **12.000 / 3.600 ≈ 3,33 sự kiện/giây**. Tuy nhiên, tải thực có thể dồn vào các đợt cuối ca; vì vậy không thiết kế chỉ dựa vào mức trung bình. Cần đo peak rate, burst, payload và năng lực consumer bằng load test.

### 14.2. Availability và dependency

Xác định mục tiêu availability theo mức độ quan trọng của luồng. Không nhất thiết tất cả interface cần cùng SLA. Ví dụ tra cứu giá có thể cần phản hồi nhanh; đồng bộ báo cáo đêm có thể chấp nhận trễ hơn; lệnh thanh toán cần kiểm soát chặt và xác nhận trạng thái.

Nếu ERP dừng, middleware có thể lưu message nhưng phải xác định:

- Queue có dung lượng và retention đủ cho thời gian dự kiến không?
- Producer có tiếp tục gửi, bị backpressure hay phải dừng?
- Có giới hạn tuổi dữ liệu để tránh post giao dịch quá cũ?
- Khi ERP phục hồi, tốc độ drain backlog có ảnh hưởng tải người dùng không?
- Ai xác nhận dữ liệu tồn đọng đã được xử lý và đối soát?

### 14.3. RPO/RTO và disaster recovery

RPO (mức mất dữ liệu tối đa chấp nhận) và RTO (thời gian phục hồi mục tiêu) phải được chủ nghiệp vụ/IT phê duyệt theo từng dịch vụ. Kiến trúc cần kiểm:

- Queue/event log có được replicate và backup không?
- Sau failover có thể phát lại message mà không tạo trùng không?
- Secrets, certificates, schema registry, routing và configuration có được phục hồi đồng bộ?
- Có runbook chuyển vùng và diễn tập DR không?
- Có đối soát sau phục hồi để phát hiện message thiếu hoặc xử lý hai lần không?

Không chỉ backup máy chủ runtime; phải backup/phiên bản hóa **cấu hình, mapping, schema, certificate metadata, policy và runbook**.

## 15. Quản trị kiến trúc và vòng đời interface

### 15.1. Interface inventory

Mỗi interface cần một mã và thông tin:

| Trường | Nội dung |
|---|---|
| Interface ID / Name | Mã duy nhất và tên nghiệp vụ dễ hiểu. |
| Producer / Consumer | Hệ thống nguồn, hệ thống nhận, owner hai bên. |
| Business purpose | Quy trình và sự kiện cần đạt. |
| Data domain / SoR | Miền dữ liệu và hệ thống chủ. |
| Direction / Pattern | Inbound/outbound, API/event/file/EDI/batch. |
| Contract / Schema version | Schema, API spec, mapping và version hiện hành. |
| Security | Identity, authentication, authorization, encryption, data classification. |
| NFR | Volume, peak, latency, availability, RPO/RTO, retention. |
| Reliability | Timeout, retry, idempotency, DLQ, ordering, replay. |
| Reconciliation | Control totals, business key, owner, frequency, tolerance. |
| Environments | DEV/SIT/UAT/PRE-PROD/PROD, endpoint và cấu hình. |
| Operations | Monitoring, alert, runbook, support owner, SLA và escalation. |
| Lifecycle | Status, release, deprecation date, change history, dependencies. |

### 15.2. Quy trình thay đổi interface

1. Yêu cầu thay đổi có lý do, phạm vi và owner.
2. Đánh giá consumer/provider, data contract, bảo mật, NFR và compatibility.
3. Phê duyệt kiến trúc/thiết kế và cập nhật ADR/interface inventory.
4. Thay đổi schema, mapping, API hoặc cấu hình theo version.
5. Chạy unit/contract/SIT/security/performance test theo tác động.
6. Phát hành theo kế hoạch, giám sát, rollback/forward-fix và thông báo.
7. Xác nhận reconciliation, đóng thay đổi và cập nhật tài liệu/runbook.

Không chỉnh mapping production thủ công mà không có change record, review và phương án khôi phục. Một sửa đổi nhỏ về decimal, timezone hoặc mã pháp nhân cũng có thể gây sai hàng loạt giao dịch.

### 15.3. Architecture Decision Record (ADR)

ADR ghi lại:

- Bối cảnh và vấn đề cần quyết định.
- Các lựa chọn đã xem xét, kể cả kết nối trực tiếp và middleware.
- Tiêu chí, ràng buộc, giả định và bằng chứng.
- Quyết định được chọn và lý do.
- Hệ quả tích cực/tiêu cực, rủi ro và phương án giảm thiểu.
- Người phê duyệt, ngày quyết định, trạng thái và điều kiện xem xét lại.

ADR ngăn nhóm dự án lặp lại tranh luận hoặc thay nền tảng tích hợp chỉ vì một người mới tham gia chưa biết lý do ban đầu.

## 16. Ví dụ thiết kế: tích hợp ERP với WMS, cổng hóa đơn và ngân hàng

### 16.1. Bối cảnh giả định

Doanh nghiệp **Minh Phát** dùng ERP làm nguồn chính thức cho PO, AP và sổ kế toán; WMS điều hành vị trí và tác vụ kho; cổng hóa đơn nhận/gửi dữ liệu hóa đơn; ngân hàng phản hồi trạng thái lệnh thanh toán. Có ba luồng:

1. PO được phát hành từ ERP tới WMS để kho chuẩn bị nhận hàng.
2. WMS gửi sự kiện GR về ERP khi kho xác nhận nhận hàng.
3. AP gửi hóa đơn qua cổng hóa đơn để xác thực; payment instruction từ ERP/treasury gửi ngân hàng và nhận trạng thái.

Đây là ví dụ thiết kế giả định, không mô tả sản phẩm hoặc giao thức cụ thể. Lớp tích hợp được đề xuất để điều phối message, mapping, bảo mật, retry, giám sát và đối soát vì có nhiều hệ thống và luồng bất đồng bộ.

### 16.2. Sơ đồ luồng

~~~mermaid
flowchart TD
    ERP[ERP: PO / AP / GL] -->|PO Released| INT["Integration Layer"]
    INT --> WMS[WMS: receiving]
    WMS -->|GoodsReceived event| INT
    INT -->|Validate / map / deduplicate| ERP
    ERP -->|Invoice data| INT
    INT --> EINV[Cổng hóa đơn]
    EINV -->|Validation result| INT
    INT --> ERP
    ERP -->|Payment instruction| INT
    INT --> BANK[Ngân hàng]
    BANK -->|ACK / status / statement| INT
    INT --> ERP
    INT --> MON[Monitoring / DLQ / Reconciliation]
~~~

### 16.3. Hợp đồng dữ liệu và ownership

| Luồng | Nguồn chủ | Consumer | Dữ liệu chính | Trạng thái kết thúc cần phân biệt |
|---|---|---|---|---|
| PO to WMS | ERP | WMS | PO ID/line, item, quantity, UOM, warehouse, delivery schedule, entity. | WMS nhận lệnh; chưa phải hàng đã nhận. |
| GR to ERP | WMS cho sự kiện nhận vật lý; ERP cho chứng từ ghi nhận kế toán | ERP | Event ID, PO line, quantity, UOM, lot/serial, warehouse, event time. | ERP accepted/posted hoặc rejected/held; trả reference. |
| Invoice validation | Cổng hóa đơn cho kết quả xác thực ngoài; ERP/AP cho công nợ | AP/ERP | Supplier, invoice ID, date, amount, tax data, document reference. | Validated ngoài không đồng nghĩa matching và posted trong ERP. |
| Payment instruction | ERP/treasury cho yêu cầu chi; ngân hàng cho trạng thái xử lý | Bank/ERP | Payment ID, beneficiary, amount, currency, execution date. | ACK, accepted, rejected, settled, returned và reconciled là các trạng thái khác nhau. |

### 16.4. Xử lý sự cố cụ thể

**Tình huống A – WMS gửi GR, ERP timeout:** WMS gửi event ID duy nhất; middleware lưu message và gửi ERP. Nếu ERP đã post nhưng response bị mất, retry cùng event ID phải nhận kết quả đã xử lý hoặc tra cứu theo business key; không tạo GR lần hai.

**Tình huống B – Cổng hóa đơn xác thực thành công nhưng PO/GR không khớp:** trạng thái cổng chỉ chứng minh phần kiểm tra của cổng. AP phải đưa invoice vào exception/hold theo rule; không tự ghi sổ hoặc trả tiền. Người xử lý đối chiếu PO, GR, thuế và chứng từ điều chỉnh.

**Tình huống C – Ngân hàng ACK rồi timeout:** lưu payment ID, truy vấn trạng thái qua kênh được phép và đối chiếu sao kê. Không tạo payment ID mới để gửi lại cho tới khi xác định lệnh cũ đã bị từ chối/hủy hoặc có quyết định xử lý an toàn.

### 16.5. Đối soát cuối ngày

Một gói đối soát có thể gồm:

- Số PO phát hành từ ERP và số PO được WMS nhận theo trạng thái.
- Số event GR duy nhất, tổng lượng theo pháp nhân/kho/mã hàng và số GR ERP đã post.
- Số hóa đơn cổng xác thực, số hóa đơn ERP ghi nhận, số ngoại lệ và số duplicate.
- Số payment instruction gửi, ACK, rejected, settled/returned và số dòng sao kê đã đối soát.
- Danh sách chênh lệch, tuổi tồn, owner, thời hạn và trạng thái giải quyết.

Không chỉ so số lượng message; phải so **business key, quantity/value và trạng thái cuối**. Một message bị retry ba lần vẫn chỉ là một sự kiện nghiệp vụ nếu cùng event ID.

## 17. Chuyển kiến trúc thành deliverable triển khai

Một bộ kiến trúc tích hợp có thể gồm:

1. **Context diagram:** hệ thống, đối tác, ranh giới tin cậy và miền dữ liệu.
2. **Application/interface landscape:** producer, consumer, SoR, owner, giao thức và hướng dữ liệu.
3. **Integration topology:** point-to-point, hub, iPaaS, broker, API gateway, MFT/EDI và lý do chọn.
4. **Interface inventory:** danh sách mã interface và trạng thái vòng đời.
5. **Interface Control Document (ICD):** schema, mapping, protocol, error, security, NFR và acknowledgement.
6. **Data ownership/canonical model:** miền dữ liệu, master, mapping, code list và rule chuyển đổi.
7. **Security design:** identity, access, secret, certificate, encryption, network và audit.
8. **Reliability design:** idempotency, retry, ordering, DLQ, timeout, circuit breaker, replay và compensation.
9. **Observability/Operations:** dashboard, alert, trace, reconciliation, runbook, SLA và escalation.
10. **NFR and capacity model:** volume, peak, latency, availability, retention, RPO/RTO và DR.
11. **ADR/decision log:** lý do chọn kiến trúc, giả định, rủi ro và quyết định phê duyệt.
12. **Test/cutover pack:** contract test, SIT/UAT, performance/security test, migration, cutover, rollback và hypercare.

### 17.1. Mẫu ICD rút gọn

| Trường | Giá trị minh họa |
|---|---|
| Interface ID | **INT-WMS-ERP-GR-001** |
| Business purpose | Chuyển sự kiện nhận hàng từ WMS tới ERP. |
| Producer / Consumer | WMS-K01 → Integration Layer → ERP. |
| Pattern | Event bất đồng bộ qua broker. |
| Trigger | WMS xác nhận nhận hàng. |
| Business key | Event ID + PO line + legal entity. |
| Schema | GoodsReceived v1.0 (mẫu cần được phê duyệt). |
| Validation | PO tồn tại, đúng pháp nhân/kho, item/UOM hợp lệ, quantity dương. |
| Idempotency | Cùng event ID và cùng payload chỉ tạo một tác động. |
| Error | Validation error vào exception; transient error retry có giới hạn. |
| Reconciliation | Đối chiếu event duy nhất, GR ERP và tổng quantity/value mỗi ngày. |
| Security | Service identity, quyền tối thiểu, TLS, secrets vault, log masking. |
| NFR | Độ trễ/tải/SLA sẽ được xác định từ khảo sát và load test. |
| Owner | WMS Product Owner, ERP Functional Owner và Integration Operations. |

### 17.2. Mẫu Architecture Decision Record

~~~text
ADR-ID: ADR-INT-004
TITLE: Chọn mô hình tích hợp WMS - ERP
STATUS: Proposed / Accepted / Superseded
CONTEXT:
  - Nhiều sự kiện nhận hàng, có thể gửi lại sau timeout
  - ERP và WMS có lịch bảo trì khác nhau
OPTIONS:
  - Direct API
  - Middleware API runtime + durable queue
  - Batch file
DECISION:
  - Chỉ chốt sau PoC, NFR, security và TCO review
RATIONALE:
  - Nêu bằng chứng, độ trễ, khả năng chịu lỗi và vận hành
CONSEQUENCES:
  - Thêm broker/runtime, monitoring và support ownership
  - Cần idempotency, DLQ, reconciliation và runbook
APPROVER:
  - Design Authority theo điều lệ chương trình
REVIEW_TRIGGER:
  - Thay đổi volume, SLA, nền tảng hoặc phạm vi hệ thống
~~~

Đây là mẫu hồ sơ, chưa phải quyết định kiến trúc đã được phê duyệt. Trong dự án thật, phải điền bằng chứng PoC, chi phí, phiên bản và người ký.

## 18. Kiểm thử tích hợp, nghiệm thu và cutover

### 18.1. Các lớp kiểm thử

| Loại test | Mục tiêu | Ví dụ |
|---|---|---|
| **Unit/Mapping test** | Kiểm transform, validation, code mapping và decimal/timezone. | Đổi UOM, thiếu legal entity, ngày có offset. |
| **Contract test** | Producer và consumer tuân thủ schema/version. | Consumer cũ nhận payload mới có trường optional. |
| **SIT** | Luồng end-to-end qua ERP, middleware và ứng dụng ngoài. | PO → WMS → GR → ERP → AP. |
| **Negative/error test** | Xử lý lỗi, duplicate, timeout, unauthorized và dữ liệu sai. | Retry cùng event ID; event đổi payload; API 401/429/500. |
| **Performance/load test** | Tải trung bình, peak, burst, backlog drain. | Tải cuối ca, ngày khóa sổ, chiến dịch bán hàng. |
| **Security test** | Quyền, secrets, TLS, injection, log masking và network boundary. | Service account không được post sai pháp nhân. |
| **DR/recovery test** | Phục hồi broker/runtime và xử lý message sau failover. | Khôi phục queue, không mất/nhân đôi event. |
| **UAT** | Người dùng xác nhận kết quả nghiệp vụ và exception handling. | Kho nhận từng phần, AP xử lý mismatch, treasury xác minh payment. |
| **Reconciliation test** | Chứng minh tổng số lượng/giá trị và trạng thái giữa nguồn/đích. | WMS GR events so ERP receipts và GL/subledger. |

### 18.2. Kịch bản tối thiểu

1. Luồng chuẩn thành công cho từng interface.
2. Dữ liệu thiếu hoặc sai mapping bị từ chối có lý do.
3. Retry cùng message/event ID không tạo giao dịch trùng.
4. Cùng ID nhưng payload thay đổi bị phát hiện conflict.
5. Consumer dừng, queue tích lũy và xử lý lại sau phục hồi.
6. Message đến sai thứ tự hoặc đến sau khi chứng từ đã đóng.
7. API throttling, timeout, certificate hết hạn hoặc credential bị thu hồi.
8. File gửi lại, thiếu dòng, sai control total hoặc schema version không hỗ trợ.
9. DLQ được phân loại, sửa và replay có phê duyệt.
10. SoD và quyền theo pháp nhân/kho được kiểm thử âm tính.
11. Tải cao điểm và ngày khóa sổ không vượt ngưỡng được duyệt.
12. Đối soát cuối ngày, rollback/compensation và báo cáo ngoại lệ.

### 18.3. Điều kiện nghiệm thu

Một interface chỉ sẵn sàng khi:

- Business owner xác nhận mục đích và kết quả.
- Contract/schema, mapping và version đã được phê duyệt.
- Security và quyền truy cập đã được xác minh.
- Kịch bản chuẩn, negative, retry, duplicate, performance và recovery phù hợp đã đạt.
- Monitoring, alert, runbook, owner và SLA đã sẵn sàng.
- Reconciliation chứng minh không mất/nhân đôi giao dịch trong phạm vi test.
- Lỗi tồn đọng và rủi ro được phân loại, chấp nhận đúng cấp hoặc khắc phục trước go-live.

### 18.4. Cutover và rollback

Trước cutover phải chốt:

- Thời điểm ngừng gửi từ hệ cũ, thời điểm bắt đầu nhận ở ERP mới và timezone.
- Cách xử lý message đang nằm trong queue, file đang truyền, request đang chờ phản hồi và giao dịch đã post nhưng chưa reconcile.
- Snapshot/backup cấu hình, mapping, schema, secrets metadata và trạng thái queue phù hợp.
- System of record trong từng khoảng thời gian; ngăn cả hệ cũ và mới cùng ghi một giao dịch.
- Điều kiện rollback và người có quyền quyết định.
- Cách phát lại an toàn, đối soát và xác nhận mọi giao dịch sau chuyển đổi.

Rollback không chỉ là chuyển endpoint về hệ cũ. Phải giải quyết các giao dịch đã được xử lý ở hệ mới trong thời gian chuyển tiếp để tránh mất hoặc ghi trùng.

## 19. Chi phí, năng lực đội ngũ và lựa chọn nền tảng middleware

Không lựa chọn middleware chỉ theo số lượng connector hoặc giao diện kéo-thả. Cần đánh giá toàn bộ vòng đời:

| Nhóm chi phí/năng lực | Nội dung |
|---|---|
| License/subscription | Phí theo môi trường, connector, message, API call, throughput hoặc user. |
| Runtime/infrastructure | Compute, storage, broker, network, backup, monitoring và DR. |
| Build/migration | Adapter, mapping, schema, security, test, chuyển interface và tài liệu. |
| Operations | On-call, incident, capacity, certificate rotation, patch, release và support. |
| Skills/vendor | Năng lực kỹ sư, đào tạo, nhà cung cấp, SLA và phụ thuộc nhân sự. |
| Compliance/security | Data residency, audit, retention, access review và kiểm thử. |
| Exit/portability | Export mapping/schema, chuyển queue, thay provider và chi phí thoát. |

### 19.1. Tiêu chí đánh giá nền tảng

- Hỗ trợ giao thức và connector cần thiết, có tài liệu và hỗ trợ phiên bản rõ.
- Tích hợp với mô hình cloud/on-premises, mạng riêng và hệ thống legacy.
- Có queue bền vững, DLQ, retry, idempotency hoặc cơ chế để triển khai các năng lực đó.
- Quản trị API/schema/version, secrets, identity, audit và phân quyền.
- Monitoring, trace, alert, replay và reconciliation có thể tích hợp vào vận hành.
- Mở rộng theo peak, có HA/DR và có giới hạn tải minh bạch.
- TCO dự báo được, không bị bất ngờ bởi chi phí theo message, connector hoặc môi trường.
- Có năng lực nội bộ vận hành; tài liệu và cấu hình có thể chuyển giao.

### 19.2. Ma trận lựa chọn tham khảo

| Bối cảnh | Phương án cần xem xét đầu tiên | Điều kiện để chọn |
|---|---|---|
| 2–3 hệ thống, connector chuẩn, ít ngoại lệ | Direct connector/API | Có retry, security, logging và owner rõ; TCO thấp hơn middleware. |
| Nhiều ứng dụng SaaS và tại chỗ, cần adapter nhanh | iPaaS | Đạt residency, throughput, private connectivity, SLA và chi phí. |
| Nhiều dịch vụ nội bộ, yêu cầu routing và mediation phức tạp | ESB/integration runtime | Có kiến trúc phân vùng, governance, năng lực vận hành và lộ trình hiện đại hóa. |
| Nhiều consumer cùng nhận sự kiện, cần decoupling | Message broker/event platform | Có event contract, ordering strategy, idempotency, retention và monitoring. |
| Đối tác trao đổi file/EDI theo lô | MFT/EDI gateway | Có control totals, acknowledgement, mã hóa, duplicate detection và reconciliation. |
| Kết hợp nhiều kiểu luồng | Hybrid | Có tiêu chuẩn chung, interface inventory và ranh giới trách nhiệm. |

Đây là hướng đánh giá, không phải quy tắc mua sắm tự động. Cần PoC bằng **kịch bản đại diện**, không chỉ demo connector thành công. Hãy thử cả lỗi, retry, tải cao, bảo mật, replay và đối soát.

## 20. Bài thực hành: chọn kiến trúc tích hợp cho doanh nghiệp phân phối

### 20.1. Đề bài

Doanh nghiệp giả định **Đại Phát** triển khai ERP cho một pháp nhân với:

- **WMS:** quản lý kho, quét nhận/xuất hàng, lô và vị trí; hoạt động có lúc mất mạng.
- **CRM:** quản lý khách hàng và đơn hàng tiềm năng; đồng bộ dữ liệu khách hàng đã được phê duyệt sang ERP.
- **Cổng hóa đơn:** tiếp nhận dữ liệu hóa đơn và trả trạng thái xác thực.
- **Ngân hàng:** nhận lệnh thanh toán và cung cấp trạng thái/sao kê.
- **BI:** nhận dữ liệu đơn hàng, tồn kho, doanh thu và công nợ để báo cáo.

Các yêu cầu:

1. WMS gửi khoảng **8.000 sự kiện nhận/xuất mỗi giờ** ở cao điểm; hệ thống cần lưu được giao dịch khi ERP tạm ngừng và xử lý lại sau phục hồi.
2. CRM cần tra cứu hạn mức tín dụng khách hàng trong ERP khi người bán chuẩn bị đơn; mục tiêu phản hồi được chủ quy trình xác nhận là **không quá 2 giây ở percentile 95** trong tải dự kiến.
3. Cổng hóa đơn gửi kết quả bất đồng bộ; một hóa đơn được xác thực bên ngoài vẫn phải qua matching và phê duyệt trong ERP.
4. Payment timeout không được dẫn đến lệnh chi trùng.
5. BI có thể chậm tối đa **15 phút** với dữ liệu vận hành; không dùng BI làm nguồn ghi sổ.

Hãy:

- Vẽ topology có hoặc không có middleware; nêu lý do.
- Chọn kiểu giao tiếp cho từng luồng và định nghĩa SoR.
- Xác định event ID, correlation ID, retry, DLQ và reconciliation.
- Nêu ba trust boundary và các kiểm soát bảo mật.
- Đưa ra ít nhất sáu test case, trong đó có retry, mất mạng, timeout ngân hàng và dữ liệu sai.
- Viết điều kiện để chốt quyết định kiến trúc và owner vận hành.

### 20.2. Gợi ý tự đối chiếu

Một phương án có thể dùng **hybrid integration**: middleware runtime/queue cho sự kiện WMS và cổng hóa đơn; API gateway hoặc API runtime cho truy vấn hạn mức CRM–ERP; connector/file/API được ngân hàng hỗ trợ cho payment và statement; event hoặc replication có kiểm soát sang BI. Đây chỉ là hướng đề xuất cho dữ kiện giả định; phải kiểm PoC, license và năng lực nền tảng.

**SoR:** ERP sở hữu hạn mức tín dụng kế toán, PO/AP/GL và payment instruction; WMS sở hữu sự kiện quét vật lý và vị trí kho; cổng hóa đơn sở hữu phản hồi xác thực của chính cổng; ngân hàng sở hữu trạng thái xử lý phía ngân hàng; BI là consumer đọc. CRM có thể là nguồn master của thông tin quan hệ khách hàng, còn ERP giữ dữ liệu tài chính cần thiết; phải xác nhận owner từng trường.

Với **8.000 event/giờ**, trung bình khoảng **8.000 / 3.600 ≈ 2,22 event/giây**; không được dùng mức trung bình làm sizing cuối cùng vì tải có thể dồn theo ca. Cần đo peak burst, payload, thời gian ERP ngừng, backlog retention và drain rate. CRM credit check là truy vấn đồng bộ có timeout/circuit breaker; nếu ERP không sẵn sàng, phải có chính sách bán hàng khi không kiểm được hạn mức (chặn, chờ hoặc ngoại lệ được duyệt), không tự dùng dữ liệu cache cũ mà không cảnh báo. Cổng hóa đơn là luồng bất đồng bộ; trạng thái xác thực không tự chuyển invoice thành Posted. Payment dùng ID duy nhất, tra trạng thái gốc và reconciliation trước replay.

Các test có thể gồm: WMS gửi lại cùng event ID; WMS offline rồi đồng bộ nhiều message; ERP unavailable và queue phục hồi; CRM credit API quá 2 giây; cổng hóa đơn xác thực nhưng invoice mismatch; ngân hàng ACK rồi timeout; BI nhận event trễ; service account thử truy cập sai pháp nhân. Chỉ chốt khi đạt security, NFR, idempotency, reconciliation, runbook và owner.

## 21. Checklist rà soát kiến trúc tích hợp trước khi ký duyệt

- [ ] Có context diagram, system landscape, producer/consumer và ranh giới tin cậy.
- [ ] Mỗi miền dữ liệu có SoR, owner và quy tắc cập nhật/xung đột.
- [ ] Lựa chọn point-to-point, hub, ESB, iPaaS, event-driven hoặc hybrid có ADR và bằng chứng.
- [ ] Lý do cần middleware (hoặc không cần) được mô tả bằng nhu cầu, rủi ro và TCO.
- [ ] Mỗi interface có ID, business purpose, direction, pattern, schema/version, owner và SLA.
- [ ] Kiểu giao tiếp đồng bộ/bất đồng bộ/event/file/EDI phù hợp với nghiệp vụ và độ trễ.
- [ ] Mapping giữ đúng pháp nhân, đơn vị tính, tiền tệ, timezone, số lượng và business key.
- [ ] Có idempotency, retry/backoff, timeout, circuit breaker, ordering và DLQ.
- [ ] Có xử lý compensation cho quy trình nhiều bước; không giả định mọi lỗi đều rollback kỹ thuật.
- [ ] Identity, least privilege, encryption, secrets, network boundary và log masking được xác minh.
- [ ] Có correlation ID, event ID, tracing, metric, dashboard, alert và runbook.
- [ ] NFR có volume/peak, latency, availability, retention, RPO/RTO và DR test.
- [ ] Có interface inventory, schema/API registry, change process và deprecation policy.
- [ ] Reconciliation kiểm được business key, số lượng, giá trị, trạng thái và giao dịch trùng/thiếu.
- [ ] SIT/UAT bao gồm luồng chuẩn, negative, duplicate, timeout, recovery, security và performance.
- [ ] Cutover có system of record theo thời gian, xử lý queue/file đang chạy, replay và rollback.
- [ ] Có support owner, SLA, escalation, năng lực vận hành và chi phí vòng đời.
- [ ] Rủi ro còn lại, điều kiện chấp nhận và người phê duyệt được lưu trong ADR/decision log.

**Kết luận:** kiến trúc tích hợp ERP tốt phải làm rõ **dữ liệu thuộc về ai, sự kiện đi qua đâu, hệ thống nhận xác nhận điều gì, lỗi được xử lý và đối soát ra sao**. Lớp trung gian có giá trị khi nó giảm phụ thuộc, chuẩn hóa giao tiếp và nâng độ tin cậy cho nhiều luồng; nếu phạm vi nhỏ và connector chuẩn đã đủ, kết nối trực tiếp có kiểm soát có thể hợp lý hơn. Dù chọn mô hình nào, hợp đồng dữ liệu, bảo mật, idempotency, giám sát, owner và kiểm thử đầu cuối phải được thiết kế ngay từ đầu để ERP vận hành ổn định sau go-live.
