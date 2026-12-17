# Mô hình cloud, tại chỗ hoặc kết hợp theo ràng buộc tổ chức

## 1. Mục tiêu kiến trúc khi triển khai ERP

Lựa chọn mô hình triển khai ERP là quyết định về **nơi hệ thống chạy, ai vận hành, dữ liệu đi qua đâu, ai chịu trách nhiệm bảo vệ và khôi phục hệ thống**, đồng thời ảnh hưởng trực tiếp đến chi phí, tích hợp, khả năng nâng cấp và kế hoạch mở rộng. Ba hướng thường được xem xét là **cloud (đám mây), on-premise (tại chỗ) và hybrid (kết hợp)**. Không có mô hình nào mặc nhiên tốt nhất cho mọi tổ chức.

Trong module **ERP_IMPLEMENTATION**, kiến trúc giải pháp phải hỗ trợ toàn bộ hành trình từ lựa chọn giải pháp, khảo sát fit–gap, thiết kế tích hợp và phân quyền, di chuyển/đối soát dữ liệu, kiểm thử liên phòng ban đến cutover, nghiệm thu và hỗ trợ vận hành. Quyết định kiến trúc cần xuất phát từ ràng buộc thực tế của doanh nghiệp: quy định pháp lý, vị trí nhà máy/kho, chất lượng kết nối, năng lực CNTT, hệ thống cũ, quy mô giao dịch, ngân sách, thời gian và mức độ kiểm soát cần có.

Sau bài học, người học có thể:

1. Phân biệt SaaS, cloud-hosted, private cloud, on-premise và các dạng hybrid.
2. Xác định ràng buộc tổ chức và phân loại workload ERP theo yêu cầu dữ liệu, độ trễ, kết nối, bảo mật và vận hành.
3. Đánh giá ưu/nhược điểm và trách nhiệm vận hành của từng mô hình.
4. Thiết kế sơ đồ kiến trúc mục tiêu, luồng tích hợp, danh tính, mạng, dữ liệu, backup và disaster recovery.
5. So sánh chi phí vòng đời, rủi ro phụ thuộc nhà cung cấp và khả năng nâng cấp/thoát hệ thống.
6. Chuyển quyết định kiến trúc thành yêu cầu, POC, SIT/UAT, tiêu chí nghiệm thu và kế hoạch cutover.

**Đầu ra cần có** là kiến trúc được phê duyệt, ma trận workload placement, sơ đồ luồng dữ liệu và tích hợp, mô hình trách nhiệm, threat/risk assessment, TCO, phương án dự phòng/khôi phục, quyết định về các hệ thống giữ lại và bộ tiêu chí nghiệm thu. Bản vẽ kiến trúc chỉ có giá trị khi phản ánh được **hành vi vận hành và trách nhiệm thực tế**.

## 2. Phân biệt mô hình triển khai và mô hình dịch vụ

Các thuật ngữ cloud/on-premise thường bị dùng thay thế cho nhau, nhưng thực tế mô tả những khía cạnh khác nhau.

| Khái niệm | Ý nghĩa | Ai thường vận hành phần nào? |
|---|---|---|
| **SaaS – Software as a Service** | Nhà cung cấp cung cấp ứng dụng ERP như một dịch vụ; khách hàng cấu hình và sử dụng theo hợp đồng | Nhà cung cấp vận hành ứng dụng, nền tảng và hạ tầng trong phạm vi dịch vụ; khách hàng quản lý người dùng, dữ liệu, cấu hình và quy trình theo trách nhiệm chia sẻ. |
| **Cloud-hosted ERP trên IaaS** | ERP chạy trên máy ảo/hạ tầng cloud do nhà cung cấp cloud cung cấp | Nhà cung cấp cloud vận hành hạ tầng; doanh nghiệp/đối tác thường quản lý OS, middleware, ứng dụng, bản vá và backup theo hợp đồng. |
| **PaaS** | Nền tảng được quản lý để triển khai thành phần ứng dụng/tích hợp | Nhà cung cấp quản lý nền tảng; khách hàng quản lý mã, dữ liệu, cấu hình và quyền ứng dụng. |
| **Private cloud** | Môi trường cloud dành riêng cho một tổ chức hoặc nhóm được kiểm soát | Có thể do doanh nghiệp hoặc nhà cung cấp vận hành; “private” không tự động đồng nghĩa đặt tại cơ sở doanh nghiệp. |
| **On-premise** | Hệ thống chạy trong trung tâm dữ liệu hoặc cơ sở hạ tầng do tổ chức kiểm soát tại chỗ | Doanh nghiệp hoặc đối tác vận hành máy chủ, mạng, lưu trữ, OS, database, ứng dụng và DR theo phân công. |
| **Hybrid** | Kết hợp thành phần cloud và tại chỗ, được nối bằng mạng và cơ chế tích hợp | Trách nhiệm chia theo từng thành phần, cần xác định rõ điểm giao nhau và chủ vận hành. |

**SaaS không đồng nghĩa với public cloud**: SaaS có thể chạy trên hạ tầng public hoặc private, dùng mô hình multi-tenant hoặc single-tenant tùy sản phẩm. Tương tự, cloud-hosted ERP không tự động là SaaS; doanh nghiệp có thể vẫn phải quản lý nhiều lớp phần mềm.

### 2.1. Bốn câu hỏi cần tách biệt

1. **Deployment location:** ứng dụng và dữ liệu nằm ở vùng/địa điểm nào?
2. **Service model:** nhà cung cấp giao phần mềm, nền tảng hay hạ tầng ở mức nào?
3. **Tenancy:** môi trường dùng chung nhiều khách hàng hay dành riêng?
4. **Operating model:** ai trực vận hành, xử lý lỗi, vá bảo mật, sao lưu, khôi phục và quản lý thay đổi?

Ví dụ, một ERP “trên cloud” có thể là máy ảo do doanh nghiệp thuê, nhưng đội CNTT vẫn phải tự vá OS, cập nhật database, cấu hình backup và kiểm tra DR. Một ERP SaaS có thể giảm đáng kể công việc hạ tầng, nhưng doanh nghiệp vẫn phải quản lý quyền truy cập, chất lượng dữ liệu, cấu hình nghiệp vụ, tích hợp và kế hoạch thoát dịch vụ.

## 3. Các mô hình kiến trúc ERP thường gặp

### 3.1. Cloud-first / ERP SaaS làm lõi

ERP lõi chạy trên dịch vụ cloud của nhà cung cấp. Người dùng tại văn phòng, chi nhánh và nhà máy truy cập qua Internet hoặc kết nối riêng; các hệ thống chuyên biệt như POS, WMS, MES, ngân hàng và hóa đơn điện tử tích hợp qua API, message/event hoặc middleware.

**Phù hợp khi:** doanh nghiệp muốn giảm gánh nặng hạ tầng, cần mở rộng nhanh nhiều địa điểm, có kết nối đủ tin cậy, chức năng chuẩn đáp ứng phần lớn quy trình và nhà cung cấp hỗ trợ yêu cầu dữ liệu/pháp lý.

**Cần kiểm tra:** vị trí lưu trữ/backup, khả năng xuất dữ liệu, lịch nâng cấp, giới hạn API, SLA, thời gian gián đoạn, cơ chế offline tại nhà máy và quyền quản trị. SaaS không có nghĩa mọi quy trình đều chạy khi mất Internet.

### 3.2. On-premise ERP làm lõi

ERP chạy trên hạ tầng do doanh nghiệp kiểm soát tại trung tâm dữ liệu hoặc địa điểm được quản lý. Người dùng và các hệ thống nhà máy kết nối về môi trường nội bộ; các ứng dụng ngoài có thể kết nối qua DMZ, VPN hoặc gateway.

**Phù hợp khi:** có yêu cầu đã được xác minh về lưu trữ/xử lý dữ liệu tại cơ sở riêng, hệ thống vận hành phụ thuộc mạng nội bộ/thiết bị cũ, độ trễ tới máy móc cần thấp hoặc tổ chức đã có năng lực vận hành trung tâm dữ liệu và đội ERP chuyên trách.

**Cần kiểm tra:** vốn đầu tư, năng lực dự phòng, vá bảo mật, thay phần cứng, giám sát, DR ngoài địa điểm chính, khả năng mở rộng, hỗ trợ phiên bản và phụ thuộc vào một số ít chuyên gia.

### 3.3. Hybrid – ERP lõi ở cloud, thành phần vận hành tại chỗ

Đây là một dạng kết hợp phổ biến: ERP SaaS hoặc cloud-hosted là hệ thống lõi; tại nhà máy/kho có edge gateway, MES/WMS, bộ đệm giao dịch hoặc thành phần điều khiển thiết bị. Các giao dịch được đồng bộ lên ERP theo thời gian thực hoặc theo lô với quy tắc rõ.

**Phù hợp khi:** doanh nghiệp muốn dùng ERP cloud nhưng nhà máy có hệ thống điều khiển/thiết bị cần hoạt động khi mất Internet, hoặc hệ thống cũ chưa thể thay thế ngay.

**Rủi ro cần quản lý:** dữ liệu hai nơi không đồng bộ, xử lý giao dịch trùng sau khi kết nối lại, xung đột cập nhật, hàng đợi tồn đọng, quản lý chứng thư/tài khoản dịch vụ và trách nhiệm xử lý lỗi giữa hai đội.

### 3.4. Hybrid – một số workload ERP tại chỗ, một số trên cloud

Ví dụ, kế toán/tài chính chạy trên cloud, còn hệ thống sản xuất hoặc kho chuyên biệt chạy tại nhà máy; dữ liệu được tích hợp qua middleware. Một số tổ chức giữ hệ thống cũ cho một pháp nhân hoặc quốc gia trong giai đoạn chuyển tiếp.

Mô hình này có thể đáp ứng ràng buộc khác nhau, nhưng dễ tạo **hai nguồn dữ liệu có thẩm quyền**, quy trình đứt đoạn, đối soát phức tạp và khó xác định nơi xử lý lỗi. Phải chỉ rõ hệ thống nào làm chủ từng đối tượng/thuộc tính, giao dịch nào là nguồn chính và cách xử lý khi hai hệ thống ghi khác nhau.

### 3.5. Không nhầm hybrid với kiến trúc nhiều ERP

Hai ứng dụng ERP khác nhau cùng hoạt động trong một tập đoàn không tự động tạo thành kiến trúc hybrid tốt. Nếu phân hệ bán hàng ở ERP A, kế toán ở ERP B, kho ở ERP C, tổ chức phải quản trị ba bộ dữ liệu chủ, quy tắc trạng thái, mapping và lịch nâng cấp. Chỉ chọn mô hình phân tán khi lợi ích/ràng buộc rõ và có kiến trúc tích hợp, ownership cùng kế hoạch hội tụ dữ liệu.

## 4. Sơ đồ tham chiếu cho ba lựa chọn

### 4.1. Cloud-first

~~~mermaid
flowchart TB
    U["Người dùng: văn phòng / chi nhánh / nhà máy"] --> ID["SSO / Identity Provider / MFA"]
    ID --> EDGE["Internet / kết nối riêng / WAF"]
    EDGE --> ERP["ERP SaaS / cloud core"]
    ERP <--> INT["API gateway / iPaaS / event integration"]
    INT <--> POS["POS / e-commerce"]
    INT <--> WMS["WMS / vận chuyển"]
    INT <--> BANK["Ngân hàng / hóa đơn điện tử"]
    ERP --> BI["Kho dữ liệu / BI"]
    ERP --> DR["Backup / DR do nhà cung cấp và khách hàng phối hợp"]
~~~

Sơ đồ chỉ là khung logic. Cần xác định cụ thể vùng triển khai, tuyến mạng, cơ chế SSO, quyền truy cập quản trị, nơi backup, ai kiểm tra khả năng khôi phục và API nào được phép mở ra bên ngoài.

### 4.2. On-premise

~~~mermaid
flowchart TB
    USERS["Người dùng nội bộ / chi nhánh"] --> NET["LAN / WAN / VPN"]
    NET --> DMZ["Firewall / DMZ / reverse proxy"]
    DMZ --> APP["ERP application tier"]
    APP --> DB["Database / storage"]
    APP <--> INT["Integration services / message broker"]
    INT <--> EXT["POS / WMS / ngân hàng / đối tác"]
    DB --> BACKUP["Backup repository"]
    BACKUP --> DR["Site DR độc lập"]
    ID["Directory / SSO / MFA"] --> APP
~~~

Sơ đồ on-premise vẫn cần phân vùng mạng, bảo vệ database, backup bất biến hoặc tách quyền, DR khác địa điểm và giám sát. “Dữ liệu nằm trong tòa nhà” không tự động bảo vệ khỏi ransomware, mất điện, cháy nổ, lỗi vận hành hoặc tài khoản đặc quyền bị chiếm.

### 4.3. Hybrid cho nhà máy có thành phần cần hoạt động cục bộ

~~~mermaid
flowchart TB
    ERP["ERP cloud core"] <--> HUB["Integration hub / API / event bus"]
    HUB <--> WAN["Kết nối riêng / Internet có bảo vệ"]
    WAN <--> EDGE["Edge gateway / local queue"]
    EDGE <--> MES["MES / máy móc / cân / dây chuyền"]
    EDGE <--> WMS["WMS tại nhà máy"]
    EDGE --> MON["Giám sát hàng đợi / cảnh báo"]
    ERP --> BI["Group reporting / BI"]
    ID["SSO / identity / service identity"] --> ERP
    ID --> EDGE
~~~

Trong hybrid, edge/local queue cần định nghĩa rõ giao dịch nào được phép tiếp tục khi mất WAN, dữ liệu nào được lưu cục bộ, giới hạn thời gian/khối lượng, mã định danh chống trùng và cách đối soát sau khi kết nối trở lại.

## 5. Khảo sát ràng buộc tổ chức trước khi chọn mô hình

Không bắt đầu bằng câu hỏi “doanh nghiệp thích cloud hay on-premise?”. Hãy xác định **điều kiện bắt buộc, tiêu chí có thể đánh đổi và giả định chưa được xác minh**.

### 5.1. Ràng buộc pháp lý, dữ liệu và hợp đồng

- Quy định ngành/quốc gia yêu cầu dữ liệu nào phải lưu hoặc xử lý tại địa điểm/vùng nhất định?
- Dữ liệu cá nhân, dữ liệu tài chính, hồ sơ nhân viên, giao dịch thuế và dữ liệu sản xuất được phân loại thế nào?
- Nhà cung cấp/nhà thầu phụ có thể truy cập dữ liệu ở đâu, trong trường hợp hỗ trợ hoặc backup?
- Hợp đồng quy định quyền kiểm tra, thông báo sự cố, thời hạn lưu, xóa dữ liệu và xuất dữ liệu ra sao?
- Có yêu cầu lưu trữ hồ sơ, chứng từ hoặc audit log trong thời gian cụ thể không?

Phải có bộ phận pháp lý, bảo mật, tuân thủ và chủ dữ liệu xác nhận. Không tự suy ra rằng cloud bị cấm hoặc on-premise được phép chỉ dựa trên cảm nhận về tính nhạy cảm.

### 5.2. Kết nối, độ trễ và tính liên tục tại địa điểm

| Câu hỏi | Tác động kiến trúc |
|---|---|
| Nhà máy/kho có Internet ổn định và tuyến dự phòng không? | Nếu không, cần edge/offline capability hoặc phương án tại chỗ. |
| Máy quét, cân, PLC, dây chuyền cần phản hồi trong mili giây hay vài giây? | Điều khiển thời gian thực có thể cần ở local; ERP không nên làm vòng điều khiển thiết bị. |
| Có thể dừng giao dịch bao lâu khi mất kết nối? | Xác định offline mode, buffer, RTO và quy trình giấy/tạm. |
| Có nhiều chi nhánh ở vùng mạng khác nhau không? | Cần thiết kế WAN, CDN/gateway, VPN/private link và giám sát. |
| Đồng bộ lại sau mất mạng cần theo thứ tự nào? | Cần event ID, version, timestamp và quy tắc xử lý conflict. |

Đo bằng số liệu theo giờ cao điểm, địa điểm và thời gian mất kết nối; không dùng kết quả speed test tại trụ sở để đại diện cho mọi nhà máy.

### 5.3. Năng lực vận hành và nhân sự

- Doanh nghiệp có đội quản trị OS/database/ERP 24x7 không?
- Ai chịu trách nhiệm vá bảo mật, kiểm thử nâng cấp và theo dõi backup?
- Có năng lực xử lý sự cố mạng, chứng thư, tích hợp và khôi phục không?
- Nhà cung cấp có SLA, hỗ trợ theo múi giờ và đội xử lý sự cố đủ năng lực không?
- Có rủi ro phụ thuộc một cá nhân hiểu cấu hình hoặc mã tùy chỉnh không?

On-premise có thể đem lại quyền kiểm soát hạ tầng, nhưng cũng đặt trách nhiệm vận hành lớn hơn lên tổ chức. SaaS giảm một phần việc hạ tầng nhưng không loại bỏ trách nhiệm quản trị dữ liệu, danh tính, cấu hình và tích hợp.

### 5.4. Ràng buộc nghiệp vụ và hệ thống cũ

Khảo sát hệ thống POS, WMS, MES, PLM, CRM, ngân hàng, hóa đơn điện tử, BI và thiết bị sản xuất. Với mỗi thành phần, xác định:

- Có thể thay thế, tích hợp, giữ tạm hay cần vận hành lâu dài?
- Dữ liệu nào do hệ thống đó làm chủ?
- Có API được hỗ trợ, file export/import hay chỉ truy cập database?
- Khối lượng, tần suất, độ trễ, thứ tự và thời gian lưu dữ liệu?
- Khi một bên lỗi, bên còn lại được phép tiếp tục đến mức nào?
- Ai hỗ trợ, ai sở hữu mapping, ai được thay đổi connector?

### 5.5. Ràng buộc tăng trưởng và đa pháp nhân

Đánh giá số người dùng, giao dịch, kho, pháp nhân, quốc gia, mùa cao điểm, acquisitions, yêu cầu hợp nhất, đa tiền tệ và lịch tài chính. Mô hình triển khai phải hỗ trợ mở rộng mà không tạo ra một tích hợp điểm-điểm mới cho mỗi pháp nhân.

## 6. Phân loại workload và quyết định nơi đặt từng thành phần

Không nhất thiết mọi thành phần ERP phải ở cùng một nơi. Hãy phân rã kiến trúc thành workload, sau đó xác định yêu cầu và vị trí phù hợp.

| Workload | Đặc tính cần đánh giá | Vị trí có thể cân nhắc |
|---|---|---|
| ERP core: GL, AP, AR, mua/bán | Tính nhất quán, pháp lý, độ sẵn sàng, chuẩn sản phẩm | SaaS/cloud hoặc on-premise theo ràng buộc |
| MES/điều khiển dây chuyền | Độ trễ rất thấp, an toàn, hoạt động khi mất WAN | Tại chỗ/edge; chỉ đồng bộ kết quả nghiệp vụ lên ERP |
| WMS tại kho | Máy quét, thiết bị, tốc độ xử lý, offline | Cloud hoặc local/hybrid tùy kết nối và thiết bị |
| POS/điểm bán | Giao dịch liên tục, thanh toán, mất mạng | Local edge/offline + đồng bộ ERP hoặc cloud tùy năng lực |
| Integration/API | Kết nối hệ thống, retry, mapping, giám sát | Cloud iPaaS, on-prem integration runtime hoặc kết hợp |
| Data warehouse/BI | Khối lượng đọc, lịch refresh, dữ liệu nhạy cảm | Cloud data platform, private environment hoặc hybrid |
| Document/attachment | Kích thước, lưu trữ, thời hạn, quyền truy cập | Dịch vụ lưu trữ được duyệt, kho nội bộ hoặc hybrid |
| Identity/secrets | Quyền, MFA, tài khoản dịch vụ, khóa mã hóa | IdP tập trung, secret vault, federation giữa cloud và nội bộ |
| Backup/DR | RPO/RTO, độc lập tài khoản/vùng, khả năng phục hồi | Cloud DR, site độc lập hoặc kết hợp |

**Nguyên tắc:** đặt thành phần cần phản hồi thời gian thực và hoạt động độc lập với WAN gần nơi phát sinh; đặt dữ liệu lõi tại nền tảng đáp ứng tốt nhất yêu cầu pháp lý, bảo mật, vận hành và tích hợp; thiết kế ranh giới dữ liệu và đồng bộ rõ ràng. Không đưa toàn bộ database ERP xuống nhà máy chỉ vì một thiết bị cần phản hồi nhanh.

## 7. Thiết kế ranh giới dữ liệu và hệ thống có thẩm quyền

Hybrid dễ phát sinh nhiều bản sao dữ liệu. Trước khi kết nối, cần xác định **system of record** theo đối tượng hoặc thuộc tính.

| Đối tượng/thuộc tính | Nguồn có thẩm quyền minh họa | Hệ thống nhận | Kiểm soát |
|---|---|---|---|
| Mã khách và điều kiện tín dụng | ERP/MDM hoặc CRM theo chính sách | CRM, kênh bán, BI | ID duy nhất, workflow sửa và audit |
| SKU và đơn vị tính chuẩn | ERP/MDM | WMS, MES, POS | Mapping có ngày hiệu lực, không đoán mã |
| Tồn khả dụng bán | ERP hoặc dịch vụ tồn được chỉ định | Kênh bán | Phân biệt on-hand, reserved, available, in-transit |
| Số lượng thực xuất | WMS | ERP, CRM | Phiếu xuất, line ID, chống gửi trùng |
| Bút toán và số dư GL | ERP finance ledger | BI/group reporting | Kỳ, pháp nhân, posting ID và quyền |
| Trạng thái sản xuất chi tiết | MES | ERP planning, BI | Event sequence, thời điểm và trạng thái cuối |

Không dùng thuật ngữ “ERP là nguồn duy nhất” nếu một số sự kiện vật lý do WMS/MES tạo ra. ERP có thể là nguồn có thẩm quyền cho mã hàng và sổ cái, trong khi WMS làm chủ sự kiện thực xuất. Phải định nghĩa ai thắng khi dữ liệu mâu thuẫn.

### 7.1. Quy tắc đồng bộ

Một interface cần nêu:

- Nguồn, đích, đối tượng và các trường.
- External ID, line ID, pháp nhân và version/event ID.
- Chiều truyền và quyền ghi/đọc.
- Tần suất: real-time, event-driven, micro-batch hay batch.
- Xử lý timeout, retry, duplicate, out-of-order và poison message.
- Quy tắc conflict, master-data mapping và ngày hiệu lực.
- Số liệu đối soát, cảnh báo, chủ xử lý và thời hạn.
- Bảo mật truyền dữ liệu, mã hóa, chứng thư và tài khoản dịch vụ.

### 7.2. Offline và đồng bộ lại

Nếu WMS tại kho cần tiếp tục nhận hàng khi WAN mất, phải quy định:

1. Loại giao dịch nào được phép ghi cục bộ và trong thời gian bao lâu.
2. Dữ liệu nào được lưu đệm, mã giao dịch và cách chống trùng.
3. Có cho phép cùng một đơn được sửa ở cả local và cloud khi offline không?
4. Khi kết nối lại, xử lý thứ tự sự kiện và xung đột thế nào?
5. Giao dịch không thể tự hòa giải được đưa vào hàng đợi nào và ai duyệt?
6. Đối soát tồn, đơn mở và chứng từ kế toán tại điểm chốt ra sao?

Không mặc định “offline-first” có nghĩa là cho phép mọi giao dịch. Các thao tác như duyệt tín dụng, đổi tài khoản ngân hàng hoặc post bút toán có thể phải chờ kết nối và xác thực tập trung.

## 8. Bảo mật và mô hình trách nhiệm chia sẻ

### 8.1. Không đánh đồng cloud với an toàn, on-premise với quyền kiểm soát

Cloud có thể cung cấp khả năng bảo vệ vật lý, mã hóa, giám sát và dự phòng ở quy mô lớn; nhưng cấu hình sai quyền, API mở quá mức, tài khoản đặc quyền yếu hoặc dữ liệu xuất ra ngoài vẫn tạo rủi ro. On-premise cho phép tổ chức kiểm soát hạ tầng trực tiếp, nhưng nếu thiếu vá lỗi, giám sát, phân vùng mạng hoặc DR thì rủi ro cũng cao.

Đánh giá theo **mối đe dọa, kiểm soát, bằng chứng và chủ chịu trách nhiệm**, không dựa trên nhãn triển khai.

### 8.2. Ma trận trách nhiệm mẫu

| Lớp kiểm soát | SaaS | Cloud-hosted/IaaS | On-premise |
|---|---|---|---|
| Trung tâm dữ liệu, nguồn điện, phần cứng | Nhà cung cấp | Cloud provider | Doanh nghiệp/đơn vị thuê vận hành |
| Hypervisor và hạ tầng cloud | Nhà cung cấp | Cloud provider | Doanh nghiệp/nhà cung cấp hạ tầng riêng |
| OS/database patching | Theo phạm vi dịch vụ SaaS | Thường khách hàng/đối tác | Doanh nghiệp/đối tác |
| ERP application patch/upgrade | Nhà cung cấp theo lịch dịch vụ | Khách hàng/đối tác hoặc vendor | Khách hàng/đối tác hoặc vendor |
| Cấu hình nghiệp vụ và dữ liệu | Khách hàng, trong giới hạn SaaS | Khách hàng | Khách hàng |
| Danh tính, role và phê duyệt | Chia sẻ; khách hàng quản lý người dùng/role | Khách hàng, tích hợp IdP | Khách hàng |
| Mạng kết nối và endpoint | Chia sẻ | Chia sẻ | Chủ yếu khách hàng/đối tác |
| Backup/DR | Theo hợp đồng; cần xác minh phạm vi | Cần cấu hình và kiểm tra rõ | Khách hàng/đối tác |
| Giám sát sự cố và thông báo | Theo SLA và hợp đồng | Chia sẻ | Khách hàng/đối tác |
| Phân loại, sử dụng và xuất dữ liệu | Khách hàng chịu trách nhiệm về mục đích/quyền; nhà cung cấp bảo vệ theo hợp đồng | Khách hàng | Khách hàng |

Bảng này là khung định hướng. Trách nhiệm thực tế phụ thuộc hợp đồng, kiến trúc, gói dịch vụ và cấu hình. Mỗi control phải có **owner, tần suất, evidence, escalation path và tiêu chí đạt**.

### 8.3. Kiểm soát bảo mật cần xác định

- **Identity and access management:** SSO, MFA, vòng đời tài khoản, quyền theo pháp nhân, role, SoD và tài khoản khẩn cấp.
- **Service identity:** tài khoản tích hợp riêng, quyền tối thiểu, xoay vòng secret/certificate, không dùng tài khoản nhân viên dùng chung.
- **Network segmentation:** tách user, application, database, management, OT/nhà máy và vùng DMZ; chỉ mở luồng cần thiết.
- **Encryption:** mã hóa khi truyền và khi lưu; quản lý khóa, quyền sử dụng và quy trình xoay vòng.
- **Logging/audit:** ghi ai làm gì, lúc nào, trên đối tượng nào; bảo vệ log và đồng bộ thời gian.
- **Data protection:** phân loại, masking dữ liệu thử, DLP nếu phù hợp, retention, export và secure deletion.
- **Vulnerability/patch management:** thời hạn xử lý theo mức độ, kiểm thử tương thích và cửa sổ bảo trì.
- **Incident response:** đầu mối, SLA thông báo, cô lập, khôi phục, bằng chứng và nghĩa vụ báo cáo.

### 8.4. Bảo vệ vùng OT/nhà máy

Không nên cho PLC hoặc thiết bị điều khiển truy cập trực tiếp ERP cloud. Dùng vùng trung gian được quản lý, gateway có xác thực, luồng outbound được giới hạn và dữ liệu đã lọc. Chỉ đưa dữ liệu nghiệp vụ cần thiết (lệnh sản xuất, kết quả, tiêu hao, trạng thái) lên ERP; không mở đường quản trị từ Internet vào mạng điều khiển chỉ để tiện tích hợp.

## 9. Thiết kế mạng, danh tính và tích hợp

### 9.1. Kết nối cloud–site

Tùy yêu cầu, có thể dùng Internet được bảo vệ, VPN site-to-site, private connectivity hoặc kết hợp. Cần đánh giá:

- Băng thông thực tế và độ trễ tới vùng triển khai.
- Hai tuyến kết nối độc lập, nhà mạng và thiết bị dự phòng.
- DNS, certificate, firewall, proxy, NAT và giới hạn IP.
- Mất kết nối, chuyển tuyến, thời gian khôi phục và khả năng hoạt động cục bộ.
- Quyền quản trị mạng và quy trình thay đổi.

Không coi một đường VPN là phương án DR hoàn chỉnh. Nếu cả hai tuyến dùng cùng nhà mạng, cùng ống dẫn cáp hoặc cùng thiết bị biên, một sự cố vật lý vẫn có thể làm mất kết nối.

### 9.2. Identity federation

Nếu ERP cloud dùng IdP tập trung, kiến trúc cần định nghĩa:

1. Quy trình tạo, thay đổi, khóa và thu hồi tài khoản.
2. MFA, conditional access và quyền truy cập từ thiết bị/địa điểm.
3. Mapping nhóm người dùng sang role ERP và phạm vi legal entity.
4. Tài khoản nhà cung cấp/đối tác, thời hạn và giám sát.
5. Break-glass access, phê duyệt, lưu vết và rà soát sau sự cố.
6. Tài khoản dịch vụ và chứng thư cho API, không phụ thuộc mật khẩu cá nhân.

Nếu IdP nội bộ ngừng hoạt động, cần biết người dùng có thể truy cập hệ thống khẩn cấp nào và theo quy trình được duyệt ra sao. Không được tạo tài khoản dùng chung lâu dài như một cách né SSO.

### 9.3. Lựa chọn middleware và kiểu tích hợp

| Kiểu tích hợp | Phù hợp khi | Điểm cần kiểm soát |
|---|---|---|
| API đồng bộ | Cần phản hồi ngay cho một thao tác | Timeout, rate limit, retry, idempotency, SLA |
| Event/message queue | Có nhiều sự kiện, cần tách tải và phục hồi | Ordering, duplicate, dead-letter queue, replay |
| Batch/file transfer | Dữ liệu theo lô, khối lượng lớn hoặc hệ cũ | Cut-off, checksum, mã hóa, file version, dòng lỗi |
| ETL/ELT | Tải dữ liệu phân tích và hợp nhất | Data lineage, freshness, quyền, chất lượng dữ liệu |
| Direct database access | Chỉ khi được vendor hỗ trợ và kiểm soát chặt | Coupling, lock, bảo mật, nâng cấp; thường cần tránh với SaaS |

Nên ưu tiên API/connector được hỗ trợ chính thức. Truy cập trực tiếp database hoặc sửa bảng ERP có thể phá vỡ tính toàn vẹn, audit trail và khả năng nâng cấp; chỉ cân nhắc khi có phê duyệt kiến trúc và hỗ trợ rõ ràng từ nhà cung cấp.

## 10. Khả năng sẵn sàng, backup và disaster recovery

### 10.1. Phân biệt các khái niệm

- **Availability:** tỷ lệ thời gian dịch vụ sẵn sàng theo định nghĩa hợp đồng.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ sau sự cố.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng thời gian.
- **Backup:** bản sao dữ liệu/cấu hình để khôi phục.
- **Replication:** sao chép dữ liệu sang hệ thống/vùng khác; bản sao có thể sao chép cả lỗi hoặc mã hóa độc hại.
- **DR:** phương án khôi phục toàn bộ dịch vụ, dữ liệu, mạng, danh tính, ứng dụng và quy trình vận hành.

Backup không thay thế DR; replication không thay thế backup bất biến hoặc bản sao tách quyền. Có backup nhưng chưa từng thử restore thì chưa chứng minh được khả năng phục hồi.

### 10.2. Xác định RTO/RPO theo quy trình

Không áp một RTO/RPO duy nhất cho toàn ERP nếu mức độ quan trọng khác nhau:

| Quy trình | Tác động khi gián đoạn | Câu hỏi để xác định mục tiêu |
|---|---|---|
| Ghi nhận đơn bán | Mất đơn, giảm doanh thu, trễ giao | Có thể nhận đơn tạm ở kênh khác bao lâu? Có cần offline queue? |
| Xuất/nhận kho | Dừng hàng hóa, sai tồn | Có thể xử lý cục bộ và đồng bộ lại an toàn không? |
| Thanh toán/GL | Rủi ro tiền và báo cáo | Giao dịch có thể tạm dừng hay phải có dịch vụ dự phòng? |
| Sản xuất/thiết bị | Dừng dây chuyền hoặc ảnh hưởng an toàn | Điều khiển có thể hoạt động độc lập với ERP không? |
| Báo cáo BI | Trễ quyết định quản trị | Có thể chấp nhận dữ liệu trễ bao lâu? |

Mục tiêu phải được chủ quy trình, CNTT và ban lãnh đạo duyệt dựa trên business impact analysis. Ví dụ, một báo cáo BI có thể chấp nhận RPO dài hơn hệ thống nhận đơn; không nên áp mục tiêu đắt đỏ giống nhau cho tất cả.

### 10.3. Checklist backup/restore/DR

- Xác định phạm vi backup: database, file đính kèm, cấu hình, integration, secrets và audit log.
- Xác định tần suất, retention, encryption, quyền truy cập và vị trí lưu.
- Có bản sao tách biệt tài khoản/quyền quản trị chính; xem xét immutable backup.
- Kiểm tra tính toàn vẹn và cảnh báo backup thất bại.
- Thử khôi phục vào môi trường cô lập, xác minh dữ liệu và liên kết chứng từ.
- Thử failover/failback, DNS, network, identity và connector.
- Đo thời gian thực tế so với RTO/RPO đã phê duyệt.
- Lưu runbook, người thực hiện, kết quả, defect và ngày diễn tập tiếp theo.

### 10.4. DR cho hybrid

Trong hybrid, ERP cloud có thể sẵn sàng nhưng gateway tại nhà máy hỏng; hoặc local WMS hoạt động nhưng đường truyền lên ERP bị mất. Kế hoạch DR phải xem **end-to-end service**, không chỉ trạng thái máy chủ:

1. Ai phát hiện và xác định thành phần lỗi?
2. Giao dịch nào được tiếp tục ở local, giao dịch nào phải tạm dừng?
3. Hàng đợi offline còn lưu ở đâu, có backup và chống sửa trái phép không?
4. Sau phục hồi, làm thế nào phát lại mà không tạo trùng?
5. Ai đối soát lượng hàng, chứng từ, AR/AP và bút toán bị ảnh hưởng?
6. Khi nào trở lại chế độ bình thường và ai phê duyệt?

## 11. Chi phí vòng đời và mô hình tài chính

So sánh cloud/on-premise chỉ bằng phí thuê bao hoặc giá máy chủ ban đầu thường dẫn đến quyết định sai. Cần đánh giá **Total Cost of Ownership (TCO)** trong một kỳ phân tích thống nhất, chẳng hạn 5 năm, với cùng phạm vi chức năng, số người dùng, địa điểm, khối lượng và SLA.

### 11.1. Các nhóm chi phí cần đưa vào

| Nhóm | Cloud/SaaS | On-premise | Hybrid |
|---|---|---|---|
| License/subscription | Thuê bao theo user/module/usage | License vĩnh viễn hoặc thuê bao | Có thể trả cho cả ERP cloud và hệ thống local |
| Hạ tầng | Thường nằm trong dịch vụ; có thể có phí storage/compute | Máy chủ, storage, network, data center | Cloud + edge/server/gateway tại chỗ |
| Triển khai | Cấu hình, tích hợp, migration, môi trường | Tương tự, cộng xây dựng/cài đặt hạ tầng | Tích hợp và vận hành ranh giới hai môi trường |
| Nhân sự vận hành | Ít việc hạ tầng hơn; vẫn cần ERP, data, security, integration | Đội infra/database/ERP và trực vận hành | Năng lực cả cloud lẫn local và điều phối sự cố |
| Nâng cấp/bảo trì | Theo lịch nhà cung cấp; chi phí extension và kiểm thử | Dự án upgrade, patch, kiểm thử, phần cứng | Cả lịch cloud và vòng đời hệ thống local |
| Kết nối | Internet/private link, API/egress | WAN, site link, thiết bị mạng | WAN dự phòng, gateway và giám sát |
| Backup/DR | Theo gói dịch vụ và cấu hình bổ sung | Site DR, bản quyền, storage, diễn tập | DR end-to-end cho cả cloud/local |
| Exit/chuyển đổi | Export, egress, chuyển dữ liệu, dịch vụ chấm dứt | Thay phần cứng/phần mềm, trích xuất và chuyển | Phụ thuộc nhiều hợp đồng và giao diện |

### 11.2. Công thức khung TCO

\[
\text{TCO kỳ phân tích} =
\text{License/Subscription}
+ \text{Hạ tầng}
+ \text{Triển khai và tích hợp}
+ \text{Vận hành}
+ \text{Nâng cấp}
+ \text{Bảo mật/tuân thủ}
+ \text{Backup/DR}
+ \text{Exit/Transition}
\]

Trong phân tích tài chính chi tiết, cần quy đổi dòng tiền theo năm, xem xét lạm phát, tỷ giá, tăng trưởng người dùng/giao dịch, chiết khấu dòng tiền và chi phí nội bộ. Tránh tính trùng cùng một hạng mục đã nằm trong phí thuê bao hoặc hợp đồng dịch vụ.

### 11.3. Các chi phí thường bị bỏ sót

- Phí API theo số lần gọi, dung lượng, message, môi trường hoặc connector.
- Phí lưu trữ tài liệu, log, backup, data egress và khôi phục.
- Phí sandbox/test, tenant bổ sung, môi trường DR và kiểm thử nâng cấp.
- Phí hỗ trợ ngoài giờ, hỗ trợ nhiều múi giờ và xử lý sự cố nghiêm trọng.
- Chi phí mạng dự phòng cho nhà máy/kho và thiết bị edge.
- Chi phí làm sạch dữ liệu, chuẩn hóa mã, mapping và đối soát sau migration.
- Chi phí duy trì hệ thống cũ trong giai đoạn song song.
- Chi phí đào tạo, thay đổi quy trình, key user và năng lực nội bộ.
- Chi phí xuất dữ liệu, chuyển đổi, hỗ trợ exit và vận hành song song khi đổi nhà cung cấp.

**Chi phí rẻ nhất năm đầu không nhất thiết có TCO thấp nhất.** Một SaaS có phí thuê bao cao hơn nhưng giảm nhu cầu vận hành phần cứng; một on-premise có license ban đầu lớn nhưng phù hợp hệ thống local đã đầu tư. Phải so sánh theo tổng chi phí và giá trị trong cùng kịch bản.

## 12. Tùy chỉnh, nâng cấp và phụ thuộc nhà cung cấp

### 12.1. Mức độ tùy chỉnh ảnh hưởng mô hình triển khai

| Loại thay đổi | Ví dụ | Ảnh hưởng kiến trúc |
|---|---|---|
| Cấu hình chuẩn | Workflow, role, tham số, posting rule | Thường ít phụ thuộc mã hơn, nhưng vẫn cần kiểm thử khi upgrade. |
| Extension/API được hỗ trợ | Module mở rộng, webhook, service riêng | Cần versioning, hợp đồng API và giám sát tương thích. |
| Middleware/custom integration | Mapping, orchestration, event processing | Cần đội sở hữu, log, retry, test và kế hoạch nâng cấp. |
| Sửa mã lõi/đối tượng nội bộ | Thay đổi code hoặc schema không được hỗ trợ | Rủi ro cao về upgrade, support và phụ thuộc vendor. |
| Thành phần local/edge | Adapter cho máy quét, cân, thiết bị sản xuất | Cần quản lý phiên bản, bảo mật, phân phối và DR tại site. |

SaaS thường giới hạn khả năng sửa sâu mã lõi và yêu cầu dùng API/extension được hỗ trợ. On-premise có thể cho phép tùy biến sâu hơn, nhưng quyền làm được không đồng nghĩa nên làm: thay đổi lõi làm tăng chi phí kiểm thử và nâng cấp.

### 12.2. Các câu hỏi về lock-in và khả năng thoát

- Doanh nghiệp có thể xuất đầy đủ dữ liệu chủ, giao dịch, quan hệ dòng, tệp đính kèm và audit trail không?
- Định dạng xuất có mô tả schema, ID, đơn vị, trạng thái và quan hệ hay chỉ là báo cáo?
- API có được hỗ trợ ổn định, có giới hạn và chính sách version/deprecation rõ không?
- Cấu hình, mapping, workflow và tài liệu tích hợp có thể bàn giao cho đội khác không?
- Có thể thay đối tác triển khai mà vẫn giữ ERP và dữ liệu không?
- Điều khoản kết thúc hợp đồng nêu thời gian, phí, hỗ trợ export, thời gian truy cập và xóa dữ liệu thế nào?
- Nếu cần chuyển từ SaaS sang hệ thống khác, thời gian chạy song song và kiểm soát cutover ra sao?

### 12.3. Biện pháp giảm phụ thuộc

1. Dùng API/extension được hỗ trợ, tránh sửa trực tiếp database hoặc mã lõi.
2. Doanh nghiệp sở hữu tài liệu kiến trúc, data dictionary, mapping và runbook.
3. Lưu external ID và quy tắc liên kết chứng từ để dữ liệu không bị khóa vào số ID nội bộ của một hệ thống.
4. Kiểm thử xuất dữ liệu định kỳ với mẫu đủ chi tiết và đối soát.
5. Quy định quyền truy cập quản trị, quyền thuê đối tác khác và bàn giao khi thay nhà cung cấp.
6. Ước lượng chi phí exit và giữ năng lực nội bộ để điều phối chuyển đổi.

Không cần duy trì một bản sao đầy đủ dữ liệu production ở mọi nền tảng chỉ để tránh lock-in; bản sao tạo thêm rủi ro bảo mật và chất lượng dữ liệu. Cần chọn tập dữ liệu, tần suất và mục đích lưu trữ phù hợp.

## 13. Framework lựa chọn: điều kiện bắt buộc trước, điểm số sau

### 13.1. Bước 1 – Xác định điều kiện loại trừ

Trước khi chấm điểm, xác định các điều kiện **không thể đánh đổi**:

- Pháp lý và vị trí dữ liệu được phép.
- Mức bảo mật, quyền truy cập và khả năng kiểm toán.
- RTO/RPO tối thiểu cho quy trình trọng yếu.
- Kết nối/độ trễ và khả năng vận hành tại địa điểm.
- Tích hợp bắt buộc và nguồn dữ liệu có thẩm quyền.
- Khả năng mở rộng, hỗ trợ và thời gian triển khai.

Nếu mô hình không đáp ứng một điều kiện bắt buộc, phải loại hoặc yêu cầu phương án khắc phục có bằng chứng trước khi tiếp tục. Không dùng điểm TCO tốt để bù cho vi phạm pháp lý hoặc kiểm soát thiết yếu.

### 13.2. Bước 2 – Chấm các tiêu chí có thể so sánh

Có thể dùng thang 1–5: 1 = không đáp ứng/chi phí hoặc rủi ro cao; 3 = đáp ứng có điều kiện; 5 = đáp ứng tốt, có bằng chứng. Trọng số cần được phê duyệt trước khi xem kết quả.

| Tiêu chí minh họa | Trọng số | Điều cần xem |
|---|---:|---|
| Phù hợp quy trình và tích hợp | 20% | Quy trình đầu–cuối, API, hệ thống cũ, thiết bị |
| Bảo mật, tuân thủ và quyền dữ liệu | 20% | Data residency, audit, quyền, hợp đồng, nhà thầu phụ |
| Khả năng kết nối và liên tục | 15% | Độ trễ, offline, WAN, RTO/RPO |
| Vận hành và nâng cấp | 15% | Nhân sự, SLA, patch, support, release |
| TCO và khả năng mở rộng | 20% | Tổng chi phí nhiều năm, tải, tăng trưởng, site mới |
| Khả năng thoát và portability | 10% | Export, API, tài liệu, thay đối tác |
| **Tổng** | **100%** | |

Điểm tổng có trọng số:

\[
\text{Score} = \sum_{i=1}^{n}(\text{Rating}_i \times \text{Weight}_i)
\]

Điểm số là công cụ hỗ trợ thảo luận, không thay thế điều kiện loại trừ hoặc đánh giá chuyên môn. Cần kèm **độ tin cậy của bằng chứng** và các giả định chưa được kiểm chứng.

### 13.3. Ví dụ chấm điểm giả định

Giả sử một doanh nghiệp có nhà máy ở nhiều tỉnh, hệ thống MES tại chỗ, kết nối WAN không đồng đều và đội hạ tầng nội bộ nhỏ. Sau khi khảo sát, nhóm chấm ba mô hình:

| Tiêu chí | Trọng số | Cloud-first | On-premise | Hybrid |
|---|---:|---:|---:|---:|
| Phù hợp quy trình/tích hợp | 20% | 4 | 3 | 4 |
| Bảo mật/tuân thủ | 20% | 4 | 4 | 4 |
| Kết nối/liên tục | 15% | 2 | 4 | 4 |
| Vận hành/nâng cấp | 15% | 5 | 2 | 3 |
| TCO/mở rộng | 20% | 4 | 2 | 3 |
| Portability/exit | 10% | 3 | 3 | 3 |
| **Điểm tổng** | **100%** | **3,75** | **3,00** | **3,55** |

Ví dụ tính Cloud-first: 4×0,20 + 4×0,20 + 2×0,15 + 5×0,15 + 4×0,20 + 3×0,10 = **3,75/5**.

Các điểm số chỉ minh họa một cách làm. Nếu cloud-first không đáp ứng điều kiện bắt buộc về hoạt động offline tại một nhà máy, nó có thể không đủ điều kiện dù điểm tổng cao. Hybrid có thể được chọn nếu chứng minh được local MES/WMS hoạt động an toàn khi WAN gián đoạn và đồng bộ lại đúng. On-premise có thể hợp lý nếu doanh nghiệp có năng lực vận hành/DR và yêu cầu local không thể đáp ứng bằng edge. **Không có kết luận chung chỉ từ bảng điểm.**

### 13.4. Bước 3 – Thử độ nhạy

Thay đổi trọng số hoặc giả định quan trọng để xem quyết định có đổi không:

- Nếu chi phí WAN dự phòng tăng, hybrid còn hấp dẫn?
- Nếu nhà cung cấp SaaS bổ sung vùng dữ liệu phù hợp, cloud-first có qua điều kiện bắt buộc?
- Nếu doanh nghiệp không tuyển được DBA/infra, on-premise có còn khả thi?
- Nếu MES được thay thế sau 3 năm, có cần duy trì hybrid lâu dài?

Nếu thay đổi nhỏ làm kết quả đảo chiều, quyết định phụ thuộc nhiều vào giả định. Cần thu thập thêm bằng chứng hoặc phê duyệt rõ mức rủi ro.

## 14. POC và câu hỏi cần kiểm chứng với nhà cung cấp

POC (Proof of Concept) nên kiểm tra **ràng buộc khó nhất và rủi ro lớn nhất**, không chỉ demo quy trình chuẩn. Một buổi trình diễn đẹp có thể bỏ qua tình huống mất mạng, giới hạn API, export dữ liệu, phục hồi và quản trị quyền.

### 14.1. Bộ kịch bản POC theo mô hình

| Chủ đề | Cloud/SaaS | On-premise | Hybrid |
|---|---|---|---|
| Truy cập và độ trễ | Đo từ văn phòng, chi nhánh, nhà máy; kiểm tra MFA/SSO | Đo LAN/WAN, truy cập từ chi nhánh và VPN | Đo cloud–site và local processing |
| Mất kết nối | Xác định hành vi khi Internet mất | Xác định site/cluster nội bộ có tiếp tục không | Mất WAN, local queue, đồng bộ lại |
| Tích hợp | API limit, webhook, retry, event | Connector, DB/API support, batch | Gateway, event ordering, duplicate, conflict |
| Dữ liệu | Export đầy đủ và data residency | Backup, export và quyền truy cập DB | Dữ liệu local/cloud, ownership, reconciliation |
| Bảo mật | SSO, role, audit, subprocessor | Network segmentation, patch, privileged access | Identity federation, service identity, certificate |
| Nâng cấp | Release cadence, sandbox, regression | Patch/upgrade, downtime, compatibility | Tương thích version giữa cloud và local |
| DR | SLA, RTO/RPO, restore evidence | Site DR, restore, failover/failback | Khôi phục end-to-end và backlog |
| Exit | Export, egress, thời hạn lấy dữ liệu | Di chuyển phần cứng/DB/app | Gỡ thành phần, chuyển giao interface và data |

### 14.2. Câu hỏi cụ thể với nhà cung cấp

**Dữ liệu và hợp đồng**

- Dữ liệu production, backup, log và bản sao hỗ trợ được lưu ở đâu?
- Có thể xuất dữ liệu theo định dạng máy đọc được, giữ khóa, quan hệ dòng và tệp đính kèm không?
- Khi chấm dứt hợp đồng, thời gian truy cập và phí export/hỗ trợ chuyển đổi thế nào?
- Nhà thầu phụ nào có quyền xử lý dữ liệu; thay đổi nhà thầu có được thông báo không?

**Dịch vụ và vận hành**

- SLA tính theo thành phần nào, thời gian bảo trì loại trừ ra sao?
- Ai vá nền tảng, ứng dụng, database, connector và gateway?
- Lịch release được thông báo trước bao lâu; có môi trường sandbox và cách hoãn release không?
- Có bằng chứng diễn tập restore/DR và thời gian thực tế đạt RTO/RPO không?

**Tích hợp và hiệu năng**

- Giới hạn API, event, file, dung lượng và số kết nối là bao nhiêu?
- Cơ chế retry, idempotency, dead-letter và truy vấn trạng thái đã xử lý ra sao?
- Có hỗ trợ integration runtime tại chỗ khi cloud không truy cập được không?
- Có thể kiểm thử tải theo số giao dịch và giờ cao điểm của doanh nghiệp không?

**Bảo mật**

- Cơ chế SSO/MFA, role, SoD, audit log và export log thế nào?
- Ai quản lý khóa mã hóa, secret và tài khoản đặc quyền?
- Thông báo sự cố và hỗ trợ điều tra được cam kết ra sao?
- Có báo cáo kiểm soát/chứng nhận độc lập phù hợp phạm vi và thời hạn không?

Không chỉ ghi câu trả lời bằng lời. Yêu cầu demo, tài liệu, điều khoản hợp đồng, cấu hình, log hoặc kết quả POC làm bằng chứng. Nếu chưa xác minh, đưa vào risk/assumption log.

### 14.3. Mẫu POC acceptance

| POC ID | Kịch bản | Điều kiện đạt | Bằng chứng |
|---|---|---|---|
| POC-NET-01 | Mất WAN tại nhà máy trong 30 phút giả định | Giao dịch được phép tiếp tục cục bộ; không phát sinh tác động ngoài chính sách | Log local queue, trạng thái giao dịch |
| POC-INT-02 | ERP đã nhận event nhưng response timeout, nguồn gửi lại | Một kết quả nghiệp vụ; truy được event và ERP ID | Payload, correlation ID, chứng từ, log |
| POC-DATA-03 | Export mẫu dữ liệu chủ, giao dịch và attachment | Giữ ID/quan hệ/định nghĩa, đối soát được với nguồn | Export file, data dictionary, reconciliation |
| POC-DR-04 | Khôi phục dịch vụ theo kịch bản đã chốt | Đạt RTO/RPO được duyệt và dữ liệu kiểm tra được | Biên bản restore/failover |
| POC-SEC-05 | Thử quyền người dùng và tài khoản tích hợp | Chặn hành vi trái quyền, audit đầy đủ | Role matrix, log, test result |

Các thời lượng và tiêu chí trong bảng là ví dụ; phải thay bằng yêu cầu được phê duyệt trước POC. Một POC đạt không thay thế SIT/UAT toàn bộ phạm vi.

## 15. Ghi quyết định kiến trúc và quản lý giả định

Một quyết định kiến trúc quan trọng nên có **Architecture Decision Record (ADR)** để người khác hiểu bối cảnh, phương án đã xem xét, lý do chọn và điều kiện phải xem xét lại.

### 15.1. Mẫu ADR

~~~text
ADR ID                 : ADR-ERP-001
Title                  : Mô hình triển khai ERP cho tập đoàn nhiều nhà máy
Status                 : Proposed / Approved / Superseded
Context                : Số pháp nhân, nhà máy, kết nối, hệ thống cũ, pháp lý
Constraints            : Data residency, offline, latency, RTO/RPO, năng lực IT
Options considered     : SaaS / cloud-hosted / on-premise / hybrid
Decision               : [Mô hình được phê duyệt và phạm vi]
Rationale               : Bằng chứng, trade-off và tiêu chí bắt buộc
Consequences            : Tích hợp, nhân sự, TCO, bảo mật, nâng cấp, exit
Assumptions             : [Giả định chưa xác minh, chủ và ngày hết hạn]
Risks                   : [Rủi ro, xác suất/tác động, biện pháp]
Approvers               : Business owner, CIO/IT, security, finance, steering
Review trigger/date     : [Điều kiện hoặc thời điểm xem xét lại]
Linked artifacts        : Blueprint, network diagram, RTM, POC, TCO, DR plan
~~~

### 15.2. Phân biệt constraint, assumption và preference

- **Constraint:** điều kiện bắt buộc, ví dụ dữ liệu thuộc phạm vi X phải lưu tại vùng được phép.
- **Assumption:** giả định cần xác minh, ví dụ đường WAN dự phòng đủ năng lực trong giờ cao điểm.
- **Preference:** mong muốn có thể cân nhắc, ví dụ muốn giảm máy chủ tại chỗ.

Nếu nhầm preference thành constraint, tổ chức có thể loại phương án tốt mà không có căn cứ. Nếu nhầm constraint thành preference, có thể chọn mô hình không tuân thủ.

### 15.3. Khi nào cần xem xét lại ADR?

- Quy định pháp lý, chính sách dữ liệu hoặc hợp đồng thay đổi.
- Số lượng pháp nhân, quốc gia, nhà máy hoặc giao dịch thay đổi lớn.
- ERP thay đổi phiên bản/mô hình SaaS, API hoặc vùng dữ liệu.
- Kết quả POC/SIT cho thấy giả định về độ trễ, offline, DR không đúng.
- TCO hoặc năng lực vận hành vượt ngưỡng đã duyệt.
- Mua bán/sáp nhập làm thay đổi hệ thống và mô hình tích hợp.

Không thay đổi kiến trúc chỉ vì một lỗi đơn lẻ nếu lỗi có thể khắc phục trong mô hình đã duyệt; cần phân tích nguyên nhân và tác động trước.

## 16. Tổ chức triển khai từ kiến trúc đến cutover

### 16.1. Các giai đoạn và đầu ra

| Giai đoạn | Công việc kiến trúc | Đầu ra/bằng chứng |
|---|---|---|
| Discovery và lựa chọn | Ràng buộc, workload placement, mô hình cloud/on-prem/hybrid, TCO | Architecture options, ADR, fit–gap, POC |
| Blueprint | Luồng to-be, ranh giới hệ thống, master-data ownership | Solution blueprint, context/data-flow diagrams |
| Detailed design | Mạng, identity, API, mapping, security, backup/DR, calendar | HLD/LLD, interface spec, role matrix, DR plan |
| Build/configure | Tenant, network, connector, local runtime, environment | Baseline cấu hình, build/version, access review |
| Data migration | Trích xuất, chuẩn hóa, nạp và đối soát | Mapping, số kiểm soát, migration rehearsal |
| SIT/UAT | Luồng đầu–cuối, lỗi, tải, phân quyền, offline, recovery | Test cases, log, defect/retest, sign-off |
| Cutover | Dừng/đóng hệ cũ, chuyển hướng traffic, delta load, kiểm soát rollback | Cutover runbook, go/no-go pack |
| Hypercare | Theo dõi hiệu năng, hàng đợi, dữ liệu, backup và hỗ trợ | Dashboard, incident log, reconciliation, handover |

### 16.2. Phân biệt kiến trúc logic và kiến trúc triển khai

**Logical architecture** mô tả chức năng, dữ liệu và ranh giới trách nhiệm: ERP core, WMS, MES, integration, identity, analytics. **Deployment architecture** mô tả nơi chạy, vùng mạng, subnet, máy chủ/tenant, database, gateway, endpoint, backup và DR.

Hai sơ đồ phải nhất quán. Nếu logical diagram nói WMS là nguồn thực xuất nhưng deployment diagram đặt gateway chỉ truyền một chiều ERP → WMS, thiết kế có thể không đáp ứng quy trình. Mỗi interface phải có cả **mục đích nghiệp vụ** và **địa chỉ/ranh giới triển khai**.

### 16.3. Môi trường và phân tách

Thông thường cần các môi trường DEV, TEST/SIT, UAT, PRE-PROD và PROD theo quy mô/rủi ro. Không phải mọi môi trường phải là một bản sao đầy đủ production, nhưng cần quy định:

- Dữ liệu nào được dùng, cách masking và quyền truy cập.
- Cấu hình/connector nào được promote giữa các môi trường.
- Ai được thay đổi cấu hình và ai phê duyệt.
- Cách giữ đồng bộ version và tránh dùng secret production trong test.
- Kiểm thử hiệu năng/DR ở đâu, có dữ liệu và tải đại diện không.
- Quy trình refresh/reset dữ liệu và lưu vết.

### 16.4. Cutover và rollback

Kế hoạch cutover cần có:

1. Thời điểm khóa giao dịch và batch ở hệ thống cũ.
2. Snapshot/delta extraction, số kiểm soát và người ký.
3. Chuyển dữ liệu, mapping ID, nạp open transaction và đối soát.
4. Chuyển traffic/API/DNS/endpoint và kiểm tra SSO, chứng thư, quyền.
5. Smoke test quy trình mua, bán, kho, kế toán và báo cáo.
6. Theo dõi queue, latency, lỗi, tồn, AR/AP và GL.
7. Tiêu chí go/no-go và thời điểm quyết định.
8. Điều kiện rollback, cách bảo toàn giao dịch phát sinh sau cutover và phương án đồng bộ ngược nếu có.

Rollback không chỉ là khởi động lại hệ thống cũ. Phải biết dữ liệu nào đã phát sinh ở ERP mới, có thể quay về đâu, cách tránh giao dịch bị mất/trùng và ai phê duyệt. Với SaaS, khả năng restore/rollback có thể phụ thuộc nhà cung cấp; phải kiểm tra trước trong hợp đồng và diễn tập.

## 17. Kiểm thử và tiêu chí nghiệm thu kiến trúc

### 17.1. Bộ SIT/UAT theo mô hình

| Test ID | Tình huống | Bằng chứng cần có |
|---|---|---|
| ARCH-01 | Người dùng tại mọi site đăng nhập SSO/MFA và được cấp đúng role/pháp nhân | Authentication log, role test, audit |
| ARCH-02 | Mất tuyến mạng chính, chuyển sang tuyến dự phòng | Thời gian chuyển, packet/health log, kết quả nghiệp vụ |
| ARCH-03 | Mất WAN tại nhà máy, xử lý giao dịch local theo phạm vi cho phép | Local queue, transaction ID, trạng thái offline |
| ARCH-04 | Kết nối trở lại, replay backlog | Event ID, ordering, duplicate check, reconciliation |
| ARCH-05 | API timeout sau khi ERP commit, retry cùng event | Một chứng từ/tác động nghiệp vụ, log và ERP ID |
| ARCH-06 | Tài khoản tích hợp hết hạn/chứng thư lỗi | Alert, quy trình gia hạn/khôi phục, audit |
| ARCH-07 | Khôi phục database/file/config theo kịch bản | Restore log, tính toàn vẹn, RTO/RPO thực tế |
| ARCH-08 | Failover sang DR và failback | Biên bản, dữ liệu, DNS/identity/integration |
| ARCH-09 | Tải giờ cao điểm tại nhiều pháp nhân | Latency, throughput, queue depth, error rate |
| ARCH-10 | Export dữ liệu và attachment theo kịch bản exit | File, schema, quan hệ, checksum và đối soát |
| ARCH-11 | Release/upgrade có thay đổi API hoặc cấu hình | Regression, compatibility và rollback |
| ARCH-12 | Người dùng trái quyền truy cập dữ liệu pháp nhân khác | Access denied, log và xác nhận SoD |

### 17.2. Tiêu chí nghiệm thu kiến trúc

Các tiêu chí cụ thể phải được dự án duyệt, ví dụ:

- Mọi workload trọng yếu có vị trí triển khai, chủ vận hành, dữ liệu có thẩm quyền và phụ thuộc được xác định.
- Các luồng mạng/API được tài liệu hóa, chỉ mở quyền cần thiết và có giám sát.
- SSO/MFA, role, SoD và service identity đạt ma trận quyền đã duyệt.
- Các ca offline/reconnect/retry không làm mất hoặc nhân đôi giao dịch trong phạm vi test.
- Backup/restore và DR đạt RTO/RPO đã phê duyệt; có bằng chứng diễn tập.
- TCO, SLA, hợp đồng, data residency và exit path được phê duyệt.
- Export dữ liệu mẫu giữ được định danh, quan hệ và khả năng đối soát.
- SIT/UAT trọng yếu đạt, defect còn mở có đánh giá và quyết định theo thẩm quyền.
- Runbook, monitoring, escalation và đội vận hành tiếp nhận được nghiệm thu.

Không tự đưa ra một tỷ lệ uptime, độ trễ, RTO hoặc RPO chung cho mọi doanh nghiệp. Chỉ tiêu phải dựa trên business impact analysis, SLA và năng lực kỹ thuật đã kiểm chứng.

## 18. Tình huống tổng hợp: doanh nghiệp phân phối có nhà máy và nhiều kho

### 18.1. Bối cảnh giả định

**An Phú Distribution** có trụ sở chính, hai nhà máy và tám kho/điểm phân phối. Doanh nghiệp muốn thay ERP cũ, hợp nhất tài chính, mua hàng, bán hàng và tồn kho. Hiện trạng:

- ERP cũ chạy tại trung tâm dữ liệu riêng, có đội vận hành nhỏ.
- WMS tại hai kho lớn và MES tại nhà máy cần kết nối thiết bị.
- Một số kho xa có Internet không ổn định; khi mất WAN, nhân viên vẫn cần quét nhận/xuất hàng theo quy trình được phép.
- Ban lãnh đạo muốn mở thêm pháp nhân và kho mới trong ba năm.
- Dữ liệu khách hàng, nhân viên, hóa đơn và tài chính cần được phân loại; bộ phận pháp lý chưa xác nhận hết yêu cầu vùng lưu trữ.
- Kênh bán online cần cập nhật tồn khả dụng trong khoảng thời gian được nghiệp vụ phê duyệt; chưa có số đo SLA cuối cùng.
- Đội CNTT có năng lực quản trị ứng dụng/tích hợp nhưng thiếu nhân lực trực 24x7 cho hạ tầng và database.

### 18.2. Những điều phải làm rõ trước khi chọn

| Ràng buộc | Bằng chứng cần thu | Tác động kiến trúc |
|---|---|---|
| Data residency và hợp đồng | Phân loại dữ liệu, yêu cầu pháp lý, nơi backup/support | Xác định cloud region/vendor đủ điều kiện hay cần phương án khác |
| Offline tại kho | Log mất mạng, thời lượng, giao dịch cần tiếp tục | Có thể cần local WMS/edge queue và quy tắc replay |
| Điều khiển nhà máy | Phân loại thiết bị OT và yêu cầu phản hồi | Giữ điều khiển tại local; ERP nhận kết quả nghiệp vụ |
| Năng lực vận hành | Ca trực, kỹ năng OS/DB, SLA nhà cung cấp | On-premise có thể tạo gánh nặng; SaaS cần governance và integration skills |
| Tích hợp hệ cũ | API, file, dữ liệu, trạng thái và quyền | Cần integration hub, ownership và kế hoạch thay thế |
| Tăng trưởng pháp nhân | Số lượng, quốc gia, lịch tài chính, báo cáo | Thiết kế legal entity, localization và group reporting từ đầu |
| TCO | Chi phí license, hạ tầng, WAN, nhân sự, DR và exit | So sánh ba mô hình theo kỳ phân tích thống nhất |

### 18.3. Phương án kiến trúc minh họa

Một phương án để **đưa vào POC**, chưa phải quyết định cuối:

- ERP core trên SaaS/cloud nếu kiểm chứng được yêu cầu pháp lý, vùng dữ liệu, hợp đồng và SLA.
- MES và điều khiển thiết bị tiếp tục tại nhà máy vì cần hoạt động cục bộ và phản hồi nhanh.
- WMS giữ local tại các kho có yêu cầu offline hoặc dùng WMS cloud tại các site có kết nối ổn định; phải thống nhất mô hình dữ liệu và quy tắc giao dịch.
- Integration hub kết nối ERP với WMS/MES, kênh bán, ngân hàng và hóa đơn; có event ID, retry, dead-letter queue, giám sát và đối soát.
- Tại site dùng edge gateway để lưu đệm các giao dịch được cho phép khi mất WAN; không cho phép mọi thao tác tài chính/nhạy cảm offline.
- IdP tập trung, MFA, quyền theo pháp nhân và service identity; log gửi về nơi giám sát được quản trị.
- Backup/DR được thiết kế theo trách nhiệm hợp đồng và diễn tập end-to-end, bao gồm gateway và local queue.

### 18.4. Những quyết định chưa thể đưa ra từ thông tin hiện có

1. **Cloud region và nhà cung cấp:** phải chờ pháp lý/bảo mật xác nhận vị trí dữ liệu, backup và hỗ trợ.
2. **WMS cloud hay local:** cần đo mạng từng kho, khả năng offline và chi phí duy trì máy chủ tại chỗ.
3. **Mức tồn đồng bộ:** cần thống nhất định nghĩa on-hand, reserved, available, in-transit và ngưỡng độ trễ.
4. **SLA/RTO/RPO:** cần business impact analysis và báo giá dịch vụ/đường mạng dự phòng.
5. **Phạm vi thay ERP cũ:** cần migration assessment, dữ liệu lịch sử, hệ thống còn phụ thuộc và thời hạn lưu.

Đây là ví dụ của một quyết định kiến trúc tốt: **nêu rõ phần có thể quyết định, phần cần POC, giả định và người chịu trách nhiệm xác minh**. Không vẽ một sơ đồ hybrid rồi coi mọi rủi ro đã được giải quyết.

## 19. Bài tập tự thực hành

**Tình huống giả định:** Công ty Minh Long có một trụ sở, một nhà máy và năm kho. Công ty đang dùng ERP cũ tại chỗ, WMS riêng, MES tại nhà máy và một hệ thống bán hàng online. Ban điều hành muốn triển khai ERP mới cho hai pháp nhân trong vòng 12 tháng. Đội CNTT gồm bốn người, không có ca trực 24x7; một số kho mất kết nối Internet 20–40 phút vài lần mỗi tuần. Nhà máy cần máy móc tiếp tục vận hành khi WAN mất. Bộ phận pháp lý đang xác minh yêu cầu lưu trữ dữ liệu tài chính và dữ liệu nhân viên. Nhà cung cấp A đề xuất SaaS; nhà cung cấp B đề xuất on-premise; đối tác C đề xuất hybrid.

**Yêu cầu:**

1. Phân loại ít nhất tám ràng buộc thành **constraint, assumption hoặc preference**; ghi chủ sở hữu cần xác minh.
2. Lập ma trận workload placement cho ERP core, WMS, MES, integration, BI, identity và backup/DR.
3. Vẽ sơ đồ logic thể hiện ERP, WMS, MES, kênh bán, integration hub và edge/local queue.
4. Đưa ra ít nhất năm câu hỏi POC cho cả ba phương án, trong đó có mất WAN, retry, export dữ liệu và khôi phục.
5. Đề xuất sáu tiêu chí chấm điểm có trọng số; nêu điều kiện loại trừ trước khi tính điểm.
6. Viết một ADR ngắn, phân biệt quyết định đã có bằng chứng với phần còn chờ xác minh.
7. Đề xuất bốn ca SIT/UAT và tiêu chí nghiệm thu kiến trúc trước go-live.
8. Nêu ba rủi ro vận hành sau go-live và người chịu trách nhiệm.

### 19.1. Gợi ý tự đối chiếu

Một câu trả lời tốt sẽ nhận diện:

- **Constraint có thể có:** máy móc cần hoạt động cục bộ khi WAN mất; phải bảo đảm quyền và bảo vệ dữ liệu theo yêu cầu pháp lý sau khi xác minh.
- **Assumption cần đo:** mất mạng 20–40 phút là tần suất/thời lượng đại diện; WMS có thể tiếp tục ghi giao dịch offline; SaaS đáp ứng vùng dữ liệu.
- **Preference:** mong muốn giảm hạ tầng tự vận hành hoặc muốn giữ một số hệ thống hiện có; cần cân nhắc với chi phí/rủi ro.

Workload placement hợp lý có thể giữ điều khiển/MES tại nhà máy; ERP core ở mô hình được chọn sau POC; WMS local/edge tại kho mất mạng nếu nghiệp vụ cần tiếp tục; integration hub và queue có thể phân tán theo độ trễ; BI dùng dữ liệu được lọc; identity tập trung; backup/DR bao phủ cả cloud và site.

POC nên thử: (1) mất WAN 30 phút và giao dịch offline được phép; (2) gửi lại event sau timeout không tạo trùng; (3) đồng bộ backlog theo thứ tự và đối soát; (4) xuất dữ liệu giữ khóa/quan hệ; (5) restore/failover và đo RTO/RPO; (6) SSO/MFA/role theo hai pháp nhân.

Điều kiện loại trừ cần được xác nhận trước chấm điểm, ví dụ không đáp ứng yêu cầu dữ liệu bắt buộc, không có phương án offline an toàn cho quy trình trọng yếu hoặc không đạt mục tiêu DR đã duyệt. Không chọn một phương án chỉ vì tổng điểm cao hơn nếu nó vi phạm constraint.

## 20. Checklist lựa chọn và nghiệm thu mô hình triển khai

### Khảo sát và quyết định

- [ ] Đã phân biệt SaaS, cloud-hosted, private cloud, on-premise và hybrid.
- [ ] Ràng buộc pháp lý, data residency, hợp đồng và phân loại dữ liệu được người có thẩm quyền xác nhận.
- [ ] Có số liệu kết nối/độ trễ/mất mạng theo từng site, không chỉ tại trụ sở.
- [ ] Workload được phân loại theo yêu cầu xử lý local, offline, dữ liệu, tích hợp và vận hành.
- [ ] Có inventory hệ thống cũ, chủ dữ liệu, API, batch, thiết bị và phụ thuộc.
- [ ] Đã đánh giá năng lực đội vận hành, nhà cung cấp, ca trực, nâng cấp và hỗ trợ.
- [ ] TCO so sánh cùng phạm vi và kỳ phân tích, gồm WAN, backup/DR, nhân sự, migration và exit.
- [ ] Điều kiện bắt buộc được tách khỏi tiêu chí ưu tiên; giả định có chủ và hạn xác minh.
- [ ] ADR ghi quyết định, phương án bị loại, lý do, rủi ro và trigger xem xét lại.

### Kiến trúc và kiểm soát

- [ ] Có logical architecture và deployment architecture nhất quán.
- [ ] Ranh giới ERP, WMS, MES, POS, BI, integration và identity rõ ràng.
- [ ] Nguồn có thẩm quyền theo từng đối tượng/thuộc tính được định nghĩa.
- [ ] Interface spec có ID, version, retry, duplicate handling, ordering và đối soát.
- [ ] SSO/MFA, role, SoD, service identity, network segmentation và audit được thiết kế.
- [ ] Backup/DR có RTO/RPO theo quy trình, có trách nhiệm và bằng chứng restore/failover.
- [ ] Có kế hoạch nâng cấp, extension, portability, export và exit.

### Triển khai, kiểm thử và go-live

- [ ] DEV/SIT/UAT/PRE-PROD/PROD có quy tắc dữ liệu, quyền và promote cấu hình.
- [ ] Migration giữ được dữ liệu chủ, giao dịch mở, ID liên kết và số kiểm soát.
- [ ] POC đã thử các ràng buộc khó nhất bằng bằng chứng, không chỉ demo happy path.
- [ ] SIT/UAT bao phủ mất kết nối, retry, đồng bộ lại, phân quyền, tải và phục hồi.
- [ ] TCO, SLA, hợp đồng, data location và trách nhiệm hỗ trợ được phê duyệt.
- [ ] Cutover có snapshot, đối soát, chuyển traffic, go/no-go và rollback được diễn tập.
- [ ] Runbook, monitoring, escalation, backup/DR và hypercare có chủ tiếp nhận.
- [ ] Rủi ro còn mở có người nhận, biện pháp, thời hạn và quyết định đúng thẩm quyền.

**Kết quả cần đạt** là mô hình cloud, tại chỗ hoặc kết hợp được chọn dựa trên ràng buộc đã xác minh; mỗi workload có vị trí và chủ vận hành rõ; dữ liệu, tích hợp, bảo mật, khôi phục và chi phí được kiểm soát; đồng thời kiến trúc có thể mở rộng, nâng cấp và chuyển đổi mà không làm đứt chuỗi nghiệp vụ ERP.
