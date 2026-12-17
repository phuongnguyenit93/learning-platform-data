# Kịch bản mất kết nối, gián đoạn dịch vụ và khôi phục vận hành

## 1. Vì sao ERP phải kiểm thử mất kết nối và khôi phục?

ERP là nền tảng điều phối nhiều hoạt động liên tục: bán hàng, mua hàng, kho, sản xuất, tài chính, nhân sự, ngân hàng và báo cáo. Khi một thành phần bị gián đoạn, tác động có thể lan sang các quy trình phụ thuộc. Nhân viên kho có thể không xác nhận được hàng nhận; WMS vẫn ghi nhận giao dịch nhưng ERP chưa nhận message; kế toán không thể phát hành thanh toán; hệ thống đăng nhập tập trung ngừng hoạt động khiến người dùng không vào được ERP; hoặc cơ sở dữ liệu đã phục hồi nhưng hàng đợi tích hợp còn tồn đọng và báo cáo vẫn sử dụng dữ liệu cũ.

Một màn hình mở lại được sau sự cố chưa chứng minh dịch vụ đã khôi phục. Cần xác nhận người dùng đúng vai trò có thể thực hiện giao dịch, dữ liệu đã commit không bị mất hoặc ghi trùng, các hệ thống phụ thuộc đã đồng bộ, báo cáo phản ánh trạng thái mới và đội vận hành có thể tiếp tục xử lý công việc.

Trong dịch vụ **ERP_IMPLEMENTATION**, kiểm thử mất kết nối, gián đoạn dịch vụ và khôi phục vận hành là phần kiểm thử phi chức năng nhằm xác nhận tính sẵn sàng, khả năng phục hồi và tính liên tục của quy trình. Phải kiểm tra cả hạ tầng, ứng dụng, dữ liệu, tích hợp, con người và quy trình ứng phó. Kịch bản cần dựa trên kiến trúc thực tế, phân loại mức độ trọng yếu và các mục tiêu RTO/RPO đã được doanh nghiệp phê duyệt.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân loại sự cố mất kết nối và gián đoạn theo thành phần, phạm vi và tác động nghiệp vụ.
2. Xây dựng dependency map và xác định điểm lỗi đơn lẻ.
3. Phân biệt High Availability, failover, backup/restore và Disaster Recovery.
4. Xác định và kiểm thử RTO, RPO cùng tiêu chí phục hồi dịch vụ nghiệp vụ.
5. Kiểm tra tính nhất quán dữ liệu, giao dịch đang xử lý và message tích hợp sau sự cố.
6. Thiết kế degraded mode, quy trình thủ công tạm thời và kiểm soát nhập bù.
7. Tổ chức incident command, truyền thông, khôi phục theo thứ tự và failback.
8. Thu thập bằng chứng, đánh giá kết quả và đưa ra Go/No-Go.

## 2. Phạm vi kiểm thử tính liên tục

Kiểm thử phải bao phủ các thành phần có thể làm gián đoạn quy trình ERP, không chỉ máy chủ ứng dụng.

### 2.1. Các lớp thành phần

| Lớp | Ví dụ thành phần | Tác động khi gián đoạn |
| --- | --- | --- |
| User access | LAN/WAN, VPN, Wi-Fi, endpoint | Người dùng không truy cập được |
| Identity | SSO, identity provider, MFA, directory | Không xác thực hoặc không lấy được quyền |
| Network | DNS, routing, firewall, load balancer | Mất kết nối giữa các tầng |
| Application | ERP web/app server, API gateway | Không thực hiện được giao dịch |
| Database | Database cluster, transaction log, storage | Không đọc/ghi được dữ liệu |
| Integration | Middleware, message broker, API, EDI | Giao dịch liên hệ thống bị chậm hoặc mất kết nối |
| Batch/scheduler | Job định kỳ, file transfer, queue consumer | Giao dịch tồn đọng hoặc xử lý muộn |
| External services | Ngân hàng, hóa đơn điện tử, WMS, CRM, HR | Quy trình liên hệ thống bị gián đoạn |
| Reporting | Data warehouse, semantic model, BI refresh | Báo cáo trễ hoặc dữ liệu cũ |
| Infrastructure | Compute, storage, power, site/region | Nhiều dịch vụ cùng ngừng hoạt động |
| Operations | Monitoring, alert, backup, service desk | Không phát hiện hoặc không điều phối được sự cố |

### 2.2. Phạm vi quy trình

Đánh giá tác động theo quy trình:

- Order-to-Cash: nhận đơn, kiểm tra tín dụng, giao hàng, xuất hóa đơn và thu tiền.
- Procure-to-Pay: tạo PO, nhận hàng, nhập hóa đơn và thanh toán.
- Inventory/Warehouse: nhập, xuất, chuyển kho, kiểm kê và trạng thái QC.
- Manufacturing: cấp phát nguyên liệu, xác nhận sản xuất và ghi nhận thành phẩm.
- Finance: journal, posting, thanh toán, đối soát và đóng kỳ.
- HR/Payroll: chốt lương, phân bổ chi phí và tạo khoản phải trả.
- Reporting: dashboard vận hành, báo cáo quản trị và báo cáo tài chính.

### 2.3. Ngoài phạm vi cần ghi rõ

Mỗi kế hoạch kiểm thử phải nêu rõ thành phần, pháp nhân, site, interface hoặc quy trình không được kiểm thử. Không suy diễn rằng một ứng dụng có DR thì tất cả hệ thống ngoài và quy trình nghiệp vụ cũng được phục hồi cùng mức.

## 3. Phân loại sự cố và mức độ ảnh hưởng

### 3.1. Phân loại theo nguyên nhân

| Nhóm sự cố | Ví dụ |
| --- | --- |
| Mất kết nối người dùng | WAN/VPN hoặc mạng tại kho bị gián đoạn |
| Mất kết nối hệ thống | ERP không kết nối được WMS, ngân hàng hoặc identity provider |
| Ứng dụng ngừng hoạt động | ERP app server hoặc API gateway không phục vụ request |
| Database/storage | Database unavailable, storage lỗi hoặc transaction log đầy |
| Message/batch | Broker dừng, consumer lỗi hoặc file transfer bị gián đoạn |
| Hạ tầng/site | Mất điện, máy chủ hoặc trung tâm dữ liệu không khả dụng |
| Cấu hình/chứng thư | DNS, certificate, routing hoặc cấu hình sai |
| Capacity | CPU, memory, connection pool hoặc queue backlog vượt khả năng |
| Dữ liệu | Corruption, xóa nhầm hoặc dữ liệu phục hồi không nhất quán |
| Nhà cung cấp ngoài | Cloud, SaaS, ngân hàng hoặc dịch vụ định danh gặp sự cố |

### 3.2. Phân loại theo tác động

| Mức | Đặc điểm | Ví dụ |
| --- | --- | --- |
| Critical | Quy trình trọng yếu dừng diện rộng, nguy cơ mất dữ liệu hoặc ảnh hưởng tài chính lớn | ERP và database chính không khả dụng trong giờ vận hành |
| High | Một quy trình/site quan trọng bị gián đoạn, không có phương án thay thế an toàn | Kho không thể ghi nhận xuất/nhập |
| Medium | Một chức năng hoặc nhóm người dùng bị ảnh hưởng, có workaround được duyệt | Dashboard chậm nhưng giao dịch ERP vẫn chạy |
| Low | Ảnh hưởng hạn chế, không làm dừng quy trình chính | Một báo cáo phụ refresh trễ |

Mức độ phải xét cả số người dùng, giá trị giao dịch, thời điểm, nghĩa vụ pháp lý, an toàn vận hành và khả năng workaround. Một sự cố tại kho duy nhất vẫn có thể là Critical nếu kho đó là nguồn cung duy nhất cho hoạt động giao hàng.

### 3.3. Incident severity và business impact

Không đồng nhất severity kỹ thuật với tác động nghiệp vụ. Database có thể vẫn hoạt động nhưng identity provider bị lỗi khiến toàn bộ người dùng không đăng nhập được. Ngược lại, một dashboard lỗi có thể có severity kỹ thuật cao nhưng tác động nghiệp vụ thấp nếu các giao dịch vẫn xử lý bình thường.

## 4. Dependency map và điểm lỗi đơn lẻ

Trước khi viết test case, cần biết quy trình phụ thuộc vào những thành phần nào và thứ tự phục hồi.

### 4.1. Dependency map mẫu

~~~mermaid
flowchart TD
    U["Users / Sites"] --> N["Network / DNS / Load Balancer"]
    N --> I["Identity / SSO / MFA"]
    N --> A["ERP Application / API"]
    I --> A
    A --> D["Database / Storage"]
    A --> Q["Integration / Message Broker"]
    Q --> W["WMS / CRM / HR / Bank / E-Invoice"]
    A --> R["Reporting / Data Warehouse"]
    M["Monitoring / Backup / Operations"] -. "observes and recovers" .-> A
    M -. "observes and recovers" .-> D
    M -. "observes and recovers" .-> Q
~~~

Sơ đồ phải được thay bằng kiến trúc thực tế của dự án. Một số hệ thống có thể dùng chung identity, DNS hoặc network; khi đó một điểm lỗi có thể ảnh hưởng nhiều ứng dụng.

### 4.2. Câu hỏi khi lập dependency map

- ERP cần identity provider nào để đăng nhập?
- Ứng dụng cần database, storage, cache hoặc license service nào?
- API có phụ thuộc DNS, certificate hoặc gateway nào?
- WMS/CRM/HR gửi dữ liệu qua middleware hay kết nối trực tiếp?
- Batch có phụ thuộc file server, scheduler hoặc tài khoản dịch vụ không?
- Báo cáo đọc replica, data warehouse hay trực tiếp ERP?
- Monitoring có độc lập với hạ tầng đang được giám sát không?
- Backup có nằm cùng site/credential domain với hệ thống chính không?

### 4.3. Single point of failure

Điểm lỗi đơn lẻ (SPOF) là thành phần mà khi hỏng có thể làm mất dịch vụ do không có đường dự phòng đủ hiệu lực. Ví dụ một DNS resolver, một gateway tích hợp, một tài khoản dịch vụ hết hạn hoặc một đường WAN duy nhất. Kiểm thử cần chứng minh cơ chế dự phòng hoạt động, không chỉ thấy có hai máy chủ trong sơ đồ.

### 4.4. Ma trận phụ thuộc và owner

| Thành phần | Dịch vụ phụ thuộc | Owner | Cách phát hiện | Cách khôi phục |
| --- | --- | --- | --- | --- |
| Identity provider | Đăng nhập ERP | IAM owner | Authentication health | Failover/restore theo IAM plan |
| Database | ERP transaction | DBA/Platform | DB health and replication | Failover hoặc restore |
| Broker | ERP–WMS/CRM | Integration owner | Queue health/lag | Khôi phục broker, replay có kiểm soát |
| DNS/network | Tất cả kết nối | Network owner | Synthetic probe | Chuyển tuyến/khôi phục cấu hình |
| BI warehouse | Báo cáo | Data platform owner | Refresh watermark | Rerun/rebuild theo lineage |

## 5. High Availability, Failover, Backup và Disaster Recovery

Các khái niệm liên quan nhưng không thay thế nhau.

| Khái niệm | Mục tiêu | Ví dụ |
| --- | --- | --- |
| High Availability (HA) | Giảm thời gian gián đoạn nhờ dự phòng thành phần | Cluster hoặc nhiều application nodes |
| Failover | Chuyển dịch vụ sang thành phần dự phòng | Chuyển database primary sang standby |
| Backup/Restore | Khôi phục dữ liệu/hệ thống từ bản sao | Restore database từ backup hợp lệ |
| Disaster Recovery (DR) | Khôi phục dịch vụ sau sự cố lớn tại site/region | Kích hoạt môi trường DR ở site khác |
| Business Continuity (BC) | Duy trì công việc thiết yếu trong khi hệ thống chưa phục hồi | Quy trình thủ công có kiểm soát |
| Failback | Chuyển hoạt động về môi trường chính sau DR | Đồng bộ dữ liệu và chuyển về primary |

HA giúp giảm gián đoạn nhưng không bảo vệ khỏi mọi lỗi logic, xóa nhầm hoặc dữ liệu hỏng được nhân bản sang standby. Backup hỗ trợ phục hồi dữ liệu nhưng không tự bảo đảm thời gian khôi phục. DR cần bao gồm ứng dụng, dữ liệu, network, identity, tích hợp, người vận hành và quyết định nghiệp vụ.

## 6. RTO, RPO và các mục tiêu phục hồi

### 6.1. Recovery Time Objective (RTO)

RTO là khoảng thời gian gián đoạn tối đa mục tiêu mà doanh nghiệp chấp nhận cho một dịch vụ hoặc quy trình.

\[
\text{Actual Recovery Time} =
\text{Time service is verified usable} -
\text{Time disruption is declared}
\]

Không dừng đồng hồ RTO khi máy chủ vừa khởi động. Dịch vụ chỉ được coi là phục hồi khi người dùng có thể thực hiện giao dịch trọng yếu và các kiểm soát cần thiết đã được xác nhận.

### 6.2. Recovery Point Objective (RPO)

RPO là mức mất dữ liệu tối đa tính theo thời gian mà doanh nghiệp chấp nhận trong kịch bản phục hồi.

\[
\text{Actual Data Loss Window} =
\text{Disruption time} -
\text{Latest recoverable committed data time}
\]

Phải phân biệt dữ liệu đã commit, dữ liệu đang nằm trong queue, dữ liệu ở hệ thống nguồn và dữ liệu chỉ mới được nhận nhưng chưa ghi vào ERP.

### 6.3. Các mục tiêu liên quan

- Maximum Tolerable Downtime (MTD): thời gian tối đa doanh nghiệp có thể chịu gián đoạn trước khi tác động trở nên không chấp nhận được.
- Recovery Time Objective (RTO): mục tiêu thời gian khôi phục.
- Recovery Point Objective (RPO): mục tiêu điểm dữ liệu phục hồi.
- Service Level Objective (SLO): mục tiêu chất lượng dịch vụ trong vận hành.
- Work Recovery Time: thời gian cần để người dùng xử lý backlog sau khi dịch vụ được mở lại.

RTO cần nằm trong giới hạn MTD. Sau khi hệ thống phục hồi, backlog có thể khiến công việc vẫn chưa trở lại bình thường; cần đo cả thời gian xử lý tồn đọng.

### 6.4. Mục tiêu phải được phân theo dịch vụ

Không nên gán một RTO/RPO chung cho toàn bộ ERP nếu các quy trình có mức trọng yếu khác nhau.

| Dịch vụ/quy trình | RTO/RPO cần xác định với owner | Lý do |
| --- | --- | --- |
| Ghi nhận giao dịch tài chính | Theo policy Finance và kỳ đóng | Ảnh hưởng sổ sách và báo cáo |
| Kho và giao nhận | Theo nhu cầu vận hành/site | Ảnh hưởng tồn và giao hàng |
| Thanh toán ngân hàng | Theo lịch thanh toán và kiểm soát duplicate | Rủi ro tiền ra |
| Identity/SSO | Theo phạm vi người dùng và đường truy cập | Có thể chặn toàn bộ ERP |
| Reporting/BI | Có thể khác ERP transaction | Báo cáo trễ không đồng nghĩa giao dịch dừng |
| Archive/history | Theo nghĩa vụ truy xuất | Có thể có yêu cầu lưu trữ dài hạn |

Giá trị chính thức phải do business owner và IT/service owner phê duyệt. Ví dụ số trong bài chỉ để minh họa cách tính, không phải ngưỡng khuyến nghị cho mọi dự án.

## 7. Các trạng thái dịch vụ khi xảy ra gián đoạn

Một quy trình ứng phó cần phân biệt trạng thái kỹ thuật và trạng thái nghiệp vụ.

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Normal | Dịch vụ hoạt động bình thường | Theo dõi baseline |
| Degraded | Một phần chức năng chậm hoặc không khả dụng | Bật workaround đã duyệt, cảnh báo owner |
| Unavailable | Quy trình/dịch vụ không thể tiếp tục | Kích hoạt incident/BC plan |
| Recovery in progress | Đang khôi phục thành phần và dữ liệu | Hạn chế giao dịch mới, xác minh trạng thái |
| Technical restored | Hạ tầng/ứng dụng đã lên | Chạy smoke test và reconciliation |
| Business validated | Owner xác nhận quy trình và dữ liệu đúng | Mở lại giao dịch theo phạm vi |
| Backlog recovery | Đang xử lý giao dịch tồn đọng | Theo dõi queue và tuổi backlog |
| Normalized | Dịch vụ và backlog trở lại mức chấp nhận | Đóng incident theo phê duyệt |

Không thông báo “đã hoạt động bình thường” chỉ vì trang đăng nhập mở được. Cần xác định rõ dịch vụ nào đã phục hồi và dịch vụ nào còn bị hạn chế.

## 8. Kịch bản mất kết nối người dùng và site

### 8.1. Mất WAN/VPN tại một kho

Kiểm tra:

- Người dùng kho không truy cập ERP/WMS trung tâm.
- Các site khác vẫn hoạt động nếu kiến trúc cho phép.
- Cảnh báo xác định đúng site và dịch vụ bị ảnh hưởng.
- Giao dịch offline hoặc giấy chỉ được dùng nếu có quy trình được duyệt.
- Khi kết nối lại, dữ liệu được nhập bù/đồng bộ không trùng.
- Số phiếu offline được đối chiếu với chứng từ ERP.

### 8.2. Mất kết nối toàn doanh nghiệp

Kiểm tra ảnh hưởng tới VPN, DNS, identity, ERP, file transfer và các hệ thống phụ thuộc. Kế hoạch truyền thông phải cung cấp kênh thay thế đã được phê duyệt, tránh dùng tài khoản cá nhân hoặc kênh không bảo mật để trao đổi dữ liệu nhạy cảm.

### 8.3. Mất điện hoặc site không khả dụng

Kiểm tra quy trình an toàn con người trước; sau đó mới đánh giá hạ tầng và chuyển site. Việc chuyển sang site dự phòng phải dựa trên DR plan, người có thẩm quyền và trạng thái dữ liệu. Không tự bật hai môi trường ghi đồng thời nếu kiến trúc không hỗ trợ multi-writer.

## 9. Kịch bản ứng dụng và database gián đoạn

### 9.1. ERP application node lỗi

Expected result:

- Health monitoring phát hiện node lỗi.
- Load balancer ngừng chuyển request tới node không khỏe.
- Node dự phòng tiếp tục phục vụ trong giới hạn kiến trúc.
- Session và giao dịch đang mở được xử lý theo thiết kế.
- Không tạo chứng từ trùng do client retry.
- Audit và monitoring ghi nhận thời gian chuyển đổi.

### 9.2. Database primary lỗi

Kiểm thử failover database trong môi trường được phép:

- Phát hiện primary không khả dụng.
- Standby/replica được xác định đủ điều kiện promote theo quy trình.
- Ứng dụng kết nối lại endpoint hợp lệ.
- Transaction đã commit vẫn tồn tại.
- Transaction chưa commit được xác định trạng thái.
- Không có split-brain hoặc hai primary ghi đồng thời.
- Reconciliation xác nhận số dư và chứng từ sau failover.

### 9.3. Database corruption hoặc xóa nhầm

Failover sang replica có thể không giúp ích nếu lỗi logic đã được nhân bản. Cần kiểm thử restore từ bản backup/point-in-time phù hợp, xác nhận điểm khôi phục, kiểm tra dữ liệu và đánh giá giao dịch phát sinh sau mốc backup.

### 9.4. Storage đầy hoặc lỗi

Kiểm tra cảnh báo capacity, khả năng ghi transaction log, hành vi ứng dụng khi không thể commit và cách khôi phục dung lượng. Không xóa log hoặc file dữ liệu thủ công khi chưa có hướng dẫn DBA/nhà cung cấp.

## 10. Kịch bản middleware, queue và batch bị gián đoạn

### 10.1. Broker hoặc middleware không khả dụng

ERP và hệ thống nguồn có thể tiếp tục tạo giao dịch trong khi message chưa được chuyển. Cần xác định:

- Nguồn có lưu bền vững event/outbox không?
- Queue có giữ message sau khi broker phục hồi không?
- Có dead-letter hoặc retry policy không?
- Consumer có thể resume từ offset/checkpoint không?
- Correlation ID và event ID có được giữ nguyên?
- Có cảnh báo oldest message age và backlog không?

### 10.2. Consumer dừng giữa batch

Một batch có thể đã xử lý một phần. Khi khởi động lại:

- Xác định message/document đã commit.
- Không nạp lại mù toàn bộ batch.
- Dùng idempotency key hoặc processing ledger.
- Retry phần chưa hoàn tất theo policy.
- Đối soát source count với target count.
- Giữ lại exception và dead-letter để xử lý riêng.

### 10.3. Batch file đến muộn hoặc không đến

Kiểm tra manifest, file ID, checksum, thời gian dự kiến, số dòng và control total. Không đánh dấu batch hoàn tất khi chỉ có ACK nhận file. Khi file được gửi lại, xác định file/version và tránh import hai lần.

### 10.4. Khôi phục queue backlog

Theo dõi tốc độ xử lý sau phục hồi, consumer lag, oldest message age và lỗi tăng trở lại. Có thể cần giới hạn concurrency để bảo vệ ERP/database. Không tăng tốc xử lý vượt capacity chỉ để xóa backlog nhanh.

## 11. Kịch bản dịch vụ bên ngoài không khả dụng

### 11.1. Ngân hàng

- Không gửi lại payment khi trạng thái lệnh chưa rõ.
- Tra cứu theo payment reference trước khi retry.
- Phân biệt ACK nhận file, accepted, rejected và executed.
- Khi sao kê đến, chống ghi nhận duplicate notification.
- Chỉ đóng công nợ khi có bằng chứng theo payment design.

### 11.2. Hóa đơn điện tử/thuế

- Lưu trạng thái request và mã tra cứu.
- Không tạo hóa đơn mới nếu request trước chưa rõ kết quả.
- Có hàng đợi gửi lại và đối chiếu số hóa đơn đã cấp.
- Đảm bảo số hóa đơn, ngày và trạng thái không bị trùng.
- Xác nhận phản hồi cơ quan/dịch vụ ngoài sau khi kết nối lại.

### 11.3. WMS/CRM/HR

- Xác định hệ thống nào là system of record.
- Giữ source event ID và sequence.
- Không ghi đè dữ liệu mới hơn bằng bản tin cũ.
- Đồng bộ lại theo watermark hoặc checkpoint.
- Đối chiếu missing, duplicate và late event.

### 11.4. Identity provider

Kiểm tra ảnh hưởng của SSO/MFA tới user và service identity. Nếu có phương thức dự phòng, nó phải được định nghĩa và phê duyệt trước, có scope, thời hạn và audit; không tạo tài khoản bypass tùy tiện trong sự cố.

## 12. Giao dịch đang xử lý và tính nhất quán dữ liệu

Đây là phần quan trọng nhất của kiểm thử phục hồi ERP. Sau outage, phải biết giao dịch đã commit, chưa commit hay ở trạng thái chưa rõ.

### 12.1. Ba trạng thái giao dịch

| Trạng thái | Ý nghĩa | Xử lý |
| --- | --- | --- |
| Committed | Transaction đã được ghi nhận bền vững | Giữ nguyên, không tạo lại |
| Not committed | Transaction chưa được ghi nhận | Có thể retry sau khi xác nhận điều kiện |
| Unknown outcome | Mất phản hồi nên chưa xác định kết quả | Tra cứu target/reference trước khi retry |

### 12.2. Rủi ro retry

Người dùng có thể bấm Submit nhiều lần khi màn hình treo; client có thể tự retry; middleware có thể gửi lại message sau timeout. Nếu không có idempotency, một yêu cầu có thể tạo hai GR, hai invoice hoặc hai payment instruction.

### 12.3. Kiểm soát chống trùng

- Dùng business key hoặc idempotency key ổn định.
- Ghi processing ledger/inbox/outbox theo kiến trúc.
- Duy trì source event ID và correlation ID.
- Trả kết quả đã xử lý nếu nhận lại cùng event.
- Kiểm tra unique constraint và duplicate business document.
- Reconcile sau recovery trước khi mở lại quy trình trọng yếu.

### 12.4. Đối soát sau phục hồi

Tùy quy trình, so sánh:

- Số chứng từ nguồn và đích.
- Số message đã publish, nhận, commit và còn pending.
- Tổng số lượng và giá trị.
- Số dư AR/AP và GL control accounts.
- Tồn kho theo SKU/kho/lô/trạng thái.
- Bank statement và payment reference.
- Số journal và trạng thái posting.

Tổng Nợ bằng tổng Có không đủ để chứng minh không có duplicate hoặc missing. Cần đối chiếu theo khóa nghiệp vụ và các chiều trọng yếu.

## 13. Degraded mode và quy trình thủ công tạm thời

Không phải mọi dịch vụ đều có thể phục hồi ngay. Doanh nghiệp cần quyết định công việc nào có thể tiếp tục ở chế độ suy giảm và công việc nào phải dừng.

### 13.1. Degraded mode

Ví dụ:

- Người dùng có thể xem snapshot báo cáo gần nhất nhưng không được coi đó là số liệu realtime.
- Kho có thể ghi nhận phiếu giấy đã đánh số trước nếu quy trình BC được phê duyệt.
- Đơn bán có thể được ghi vào backlog có kiểm soát nhưng chưa cam kết tồn kho cho đến khi ERP xác nhận.
- Thanh toán ngân hàng có thể tạm dừng nếu không tra cứu được trạng thái lệnh.

### 13.2. Điều kiện cho quy trình thủ công

Phải có:

- Quy trình và owner được phê duyệt.
- Mẫu biểu có số tham chiếu duy nhất.
- Người lập và người kiểm tra độc lập khi cần.
- Quy tắc xác định thời gian và thứ tự.
- Kiểm soát hạn mức, dữ liệu nhạy cảm và phê duyệt.
- Sổ theo dõi giao dịch thủ công.
- Quy trình nhập bù và đối chiếu sau khi hệ thống phục hồi.

### 13.3. Nhập bù sau outage

1. Chốt danh sách giao dịch offline và số tham chiếu.
2. Xác định giao dịch nào đã được ERP ghi nhận trước khi outage.
3. Tra cứu duplicate theo business key.
4. Nhập bù theo thứ tự và quyền được duyệt.
5. Lưu original reference của chứng từ thủ công.
6. Đối chiếu số lượng, giá trị và trạng thái.
7. Người kiểm tra độc lập xác nhận danh sách đã nhập đủ.

Không nhập bù toàn bộ phiếu giấy nếu một phần giao dịch đã được đồng bộ tự động trong thời gian kết nối chập chờn.

## 14. Backup, restore và Disaster Recovery

### 14.1. Backup strategy

Backup plan cần xác định:

- Phạm vi database, file, configuration, integration state và audit log.
- Loại backup và lịch thực hiện.
- Điểm phục hồi có thể chọn.
- Mã hóa, quyền truy cập và vị trí lưu.
- Retention và legal hold.
- Cách kiểm tra backup hoàn tất và tính toàn vẹn.
- Người chịu trách nhiệm và escalation khi backup lỗi.

### 14.2. Restore test

Một backup job báo Success chưa chứng minh có thể phục hồi. Restore test cần:

1. Chọn bản backup và recovery point được duyệt.
2. Khôi phục vào môi trường được phép.
3. Kiểm tra database consistency và application startup.
4. Xác nhận user/role, configuration và encryption.
5. Kiểm tra chứng từ và dữ liệu đại diện.
6. Chạy reconciliation và smoke test.
7. Đo thời gian thực tế và data loss window.
8. Lưu evidence và kết luận.

### 14.3. DR site/region

Kế hoạch DR cần xác định:

- Điều kiện kích hoạt và người có thẩm quyền.
- Môi trường đích, network, DNS và identity.
- Trạng thái replication và recovery point.
- Thứ tự khởi động dependency.
- Cách xác nhận ứng dụng và dữ liệu.
- Cách mở lại kết nối tới hệ thống ngoài.
- Truyền thông và hướng dẫn người dùng.
- Điều kiện failback về site chính.

### 14.4. Failback

Failback không chỉ là đổi DNS về site cũ. Phải:

- Xác nhận site chính đã an toàn và đủ năng lực.
- Đồng bộ các giao dịch phát sinh tại DR.
- Chọn thời điểm cutover và giới hạn giao dịch.
- Chuyển endpoint và kết nối theo kế hoạch.
- Kiểm tra transaction consistency, queue và batch.
- Xác nhận người dùng và owner nghiệp vụ.
- Giữ khả năng quay lại nếu failback không đạt.

Không cho hai site cùng ghi độc lập nếu kiến trúc không có cơ chế đồng bộ multi-writer được thiết kế và kiểm thử.

## 15. Thứ tự khôi phục dịch vụ

Thứ tự phải dựa trên dependency map và kiến trúc. Một thứ tự tham khảo:

1. Xác nhận an toàn con người, phạm vi sự cố và quyền điều phối.
2. Khôi phục hạ tầng nền, network, DNS và storage.
3. Khôi phục identity, certificate và các dịch vụ xác thực.
4. Khôi phục database và xác nhận recovery point.
5. Khởi động ERP application/API.
6. Khôi phục middleware, broker và kết nối tích hợp.
7. Khôi phục scheduler/batch theo thứ tự phụ thuộc.
8. Chạy smoke test và đối soát giao dịch.
9. Khôi phục reporting/BI và xác nhận watermark.
10. Business owner xác nhận quy trình và cho phép mở giao dịch.
11. Xử lý backlog và theo dõi ổn định.

Không áp dụng máy móc thứ tự này nếu kiến trúc có phụ thuộc khác. Ví dụ identity có thể cần hạ tầng riêng; database và application có thể được phục hồi qua một managed service.

### 15.1. Recovery gate

| Gate | Điều kiện để đi tiếp |
| --- | --- |
| Infrastructure ready | Network, compute, storage và DNS đạt health check |
| Identity ready | Đăng nhập và service identity hoạt động |
| Data ready | Database consistency và recovery point được xác nhận |
| Application ready | ERP/API khởi động và smoke test đạt |
| Integration ready | Queue, endpoint và message flow hoạt động |
| Business ready | Giao dịch mẫu, đối soát và owner sign-off đạt |
| Normalized | Backlog trong giới hạn và monitoring ổn định |

## 16. Quy trình ứng phó sự cố và truyền thông

### 16.1. Incident command

Một sự cố lớn cần một người điều phối có quyền ưu tiên công việc, huy động nhóm và cập nhật tình hình. Vai trò tham khảo:

- Incident Commander: điều phối, quyết định escalation và cập nhật trạng thái.
- Technical Lead: điều phối xử lý hạ tầng/ứng dụng/dữ liệu.
- Business Lead: đánh giá tác động và ưu tiên quy trình.
- Communications Lead: phát thông báo đã được xác nhận.
- Scribe: ghi timeline, quyết định và hành động.

### 16.2. Timeline sự cố

Ghi tối thiểu:

- Thời điểm phát hiện.
- Thời điểm xác nhận sự cố.
- Dịch vụ và quy trình bị ảnh hưởng.
- Mức độ và owner.
- Quyết định kích hoạt DR/BC.
- Các mốc khôi phục.
- Kết quả kiểm tra dữ liệu.
- Thời điểm business validation.
- Thời điểm mở lại giao dịch.
- Thời điểm đóng incident.

### 16.3. Nội dung thông báo

Thông báo cần nêu:

- Dịch vụ nào bị ảnh hưởng.
- Người dùng/địa điểm/quy trình nào bị ảnh hưởng.
- Thời điểm bắt đầu và trạng thái hiện tại.
- Việc người dùng nên làm hoặc tạm dừng.
- Kênh liên hệ và thời điểm cập nhật tiếp theo.
- Trạng thái phục hồi và phạm vi đã mở lại.

Không suy đoán thời gian phục hồi nếu chưa có dữ liệu. Phải phân biệt “đang điều tra”, “đang khôi phục kỹ thuật”, “đã phục hồi kỹ thuật” và “đã được nghiệp vụ xác nhận”.

### 16.4. Kênh dự phòng

Kênh liên lạc khi hệ thống chính không hoạt động phải được xác định và kiểm tra trước. Không gửi dữ liệu tài chính, thông tin nhân sự hoặc credential qua kênh cá nhân chưa được phê duyệt.

## 17. Thiết kế test case outage và recovery

### 17.1. Cấu trúc test case

| Trường | Nội dung |
| --- | --- |
| Test ID | Mã duy nhất |
| Scenario | Thành phần và kiểu outage |
| Objective | Mục tiêu phục hồi cần chứng minh |
| Environment | Môi trường và kiến trúc test |
| Preconditions | Baseline, backup, replication và người trực |
| Injection/trigger | Sự kiện gián đoạn được phê duyệt |
| Expected behavior | Failover, degrade hoặc stop đúng policy |
| Recovery steps | Quy trình phục hồi |
| Data validation | Đối soát transaction và control total |
| RTO/RPO | Mục tiêu và kết quả thực tế |
| Evidence | Log, timeline, snapshot, report |
| Owner/approver | Người thực hiện và người xác nhận |

### 17.2. Nguyên tắc chạy test

- Ưu tiên môi trường test/staging có kiến trúc tương đương production.
- Có change record, phạm vi và cửa sổ kiểm thử được duyệt.
- Có rollback/recovery plan trước khi tạo outage.
- Thông báo các nhóm và bên liên quan.
- Không gây gián đoạn production ngoài diễn tập được phê duyệt.
- Không dùng giao dịch thanh toán thật hoặc gửi thông điệp tới đối tác thật.
- Dừng test nếu tác động vượt phạm vi hoặc xuất hiện rủi ro không kiểm soát.

### 17.3. Đo kết quả

Ghi thời điểm outage bắt đầu, phát hiện, khai báo, bắt đầu recovery, kỹ thuật sẵn sàng, business validation và normalized. Tính RTO theo định nghĩa đã duyệt. Xác định recovery point và dữ liệu đã commit để tính RPO; không lấy timestamp backup gần nhất làm RPO nếu còn log/replication được phục hồi.

## 18. Bộ kịch bản kiểm thử mẫu

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| REC-01 | Một ERP application node dừng | Node lỗi bị loại khỏi traffic; node còn lại phục vụ |
| REC-02 | Mất WAN tại một kho | Phạm vi ảnh hưởng được phát hiện; offline process theo policy |
| REC-03 | DNS nội bộ không khả dụng | Alert đúng; đường phục hồi được thực hiện và endpoint xác minh |
| REC-04 | Identity provider gián đoạn | Đăng nhập xử lý theo plan; không tạo bypass tùy tiện |
| REC-05 | Database primary lỗi | Failover đúng; transaction consistency được xác nhận |
| REC-06 | Database cần point-in-time restore | Restore tới recovery point được duyệt; đối soát dữ liệu đạt |
| REC-07 | Message broker dừng | Event được giữ bền vững hoặc exception được tạo theo design |
| REC-08 | Consumer dừng giữa batch | Resume không mất và không xử lý trùng |
| REC-09 | File ngân hàng đến muộn | Không gửi thanh toán trùng; batch chờ và đối soát |
| REC-10 | WMS mất kết nối rồi gửi lại event | Event được xử lý idempotent; tồn kho không nhân đôi |
| REC-11 | API ngoài trả timeout/unknown | Tra cứu trạng thái trước retry |
| REC-12 | Scheduler/batch không chạy | Alert, rerun có kiểm soát và đối chiếu control totals |
| REC-13 | Storage gần đầy | Cảnh báo trước ngưỡng; không mất commit âm thầm |
| REC-14 | Site chính không khả dụng | Kích hoạt DR theo quyền và thứ tự phụ thuộc |
| REC-15 | Failback từ DR về primary | Đồng bộ dữ liệu, cutover và business validation đạt |
| REC-16 | Backup restore định kỳ | Bản backup phục hồi được, dữ liệu và quyền hợp lệ |
| REC-17 | Audit/monitoring pipeline dừng | Kênh cảnh báo độc lập phát hiện và event được bảo toàn |
| REC-18 | Mất kết nối khi người dùng Submit chứng từ | Trạng thái commit được tra cứu trước khi tạo lại |
| REC-19 | Dashboard refresh trong outage nguồn | Hiển thị watermark/last refresh và trạng thái stale |
| REC-20 | Nhập bù giao dịch offline | Không trùng với giao dịch đã đồng bộ; tổng đối soát khớp |

## 19. Ví dụ thực hành: gián đoạn tích hợp kho và ERP

### 19.1. Bối cảnh

Một kho sử dụng WMS để ghi nhận hàng nhận. WMS gửi goods receipt event sang ERP qua middleware. Trong thời gian gián đoạn, WMS vẫn lưu giao dịch tại nguồn nhưng ERP không nhận được một phần message. Sau khi middleware hoạt động lại, một số event được gửi lại vì lần trước không nhận được acknowledgement.

Giả định dữ liệu test:

- Batch WH-REC-042 có 120 receipt events.
- WMS ghi nhận 120 event đã phát.
- Trước outage, ERP đã commit 80 event.
- Trong 40 event còn lại, 25 event đang ở queue và 15 event có trạng thái chưa rõ do timeout.
- Khi khôi phục, middleware gửi lại một phần event đã commit nhưng ACK bị mất.
- Mỗi event có source event ID duy nhất và quantity theo PO line.

### 19.2. Yêu cầu kiểm thử

1. Xác nhận ERP và middleware phát hiện outage.
2. Giữ queue/message bền vững theo thiết kế.
3. Tra cứu 15 event Unknown theo source event ID và target document.
4. Không tạo lại 80 event đã commit.
5. Xử lý 25 event pending sau khi dependency sẵn sàng.
6. Replay event có ACK bị mất bằng cùng idempotency key.
7. Đối chiếu 120 source events với target GR và exception.
8. Xác nhận tổng quantity theo PO line, kho, lô và trạng thái.
9. Chỉ mở lại quy trình kho sau business validation.

### 19.3. Bảng trạng thái sau recovery

| Nhóm | Số event | Hành động |
| --- | ---: | --- |
| Đã commit trước outage | 80 | Giữ nguyên, không tạo lại |
| Pending trong queue | 25 | Tiếp tục xử lý sau khi service sẵn sàng |
| Unknown outcome | 15 | Tra cứu target trước retry |
| Tổng source events | 120 | Đối chiếu đủ 120 event |

Không được cộng 80 + 25 + 15 thành 120 target documents ngay lập tức; 15 event Unknown có thể đã commit hoặc chưa commit. Phải xác minh từng event. Sau khi xử lý, mỗi source event chỉ có một kết quả nghiệp vụ hợp lệ hoặc một exception có owner.

### 19.4. Acceptance criteria

- Không mất source event trong 120 event thuộc phạm vi.
- Không có goods receipt trùng theo source event ID.
- Số lượng theo PO line, warehouse, lot và status khớp WMS.
- Queue backlog được xử lý trong mục tiêu đã duyệt.
- Event Unknown được giải quyết bằng bằng chứng target hoặc retry.
- ERP và WMS cùng thể hiện trạng thái cuối nhất quán.
- Owner kho và integration ký xác nhận trước khi mở lại luồng.

## 20. Ví dụ tính RTO và RPO

Giả sử trong một bài diễn tập được phê duyệt:

- Sự cố được khai báo lúc 10:00.
- ERP kỹ thuật khởi động lại lúc 10:42.
- Smoke test kỹ thuật đạt lúc 10:48.
- Business owner xác nhận giao dịch mẫu và đối soát đạt lúc 11:05.
- Hệ thống trở lại trạng thái vận hành ổn định lúc 11:20.
- Recovery point cuối cùng có dữ liệu đã commit hợp lệ là 09:56.

RTO theo tiêu chí business validated:

\[
11{:}05 - 10{:}00 = 65\ \text{phút}
\]

Nếu tiêu chí normalized yêu cầu backlog và monitoring ổn định:

\[
11{:}20 - 10{:}00 = 80\ \text{phút}
\]

Data loss window theo recovery point:

\[
10{:}00 - 09{:}56 = 4\ \text{phút}
\]

Doanh nghiệp cần xác định RTO được đo tới business validated hay normalized. Không dùng mốc kỹ thuật 10:42 để báo cáo RTO nếu người dùng vẫn chưa thể thực hiện giao dịch.

## 21. Kiểm thử backlog và trở lại vận hành bình thường

Dịch vụ có thể đã mở nhưng backlog lớn vẫn làm chậm quy trình hoặc gây timeout mới.

### 21.1. Chỉ số cần theo dõi

- Queue depth và oldest message age.
- Số transaction pending/unknown.
- Processing throughput và error rate.
- API latency và database utilization.
- Số batch chưa chạy và batch chạy lại.
- Tỷ lệ duplicate/rejected.
- Thời gian xử lý backlog.
- Freshness của báo cáo và watermark.

### 21.2. Backlog recovery criteria

- Không còn backlog quá tuổi SLA nếu không có exception được chấp nhận.
- Throughput ổn định trong giới hạn capacity.
- Error/retry rate trở về baseline.
- Không có duplicate posting.
- Các hệ thống nguồn/đích đối soát được.
- Báo cáo hiển thị watermark mới.
- Process owner xác nhận quy trình hoạt động.

### 21.3. Không tạo overload sau recovery

Khi nhiều queue được mở lại cùng lúc, ERP/database có thể bị quá tải. Cần điều tiết batch, concurrency và lịch chạy theo kế hoạch. Theo dõi capacity trong suốt quá trình drain backlog; nếu error tăng hoặc latency vượt ngưỡng, giảm tải và xử lý theo recovery plan.

## 22. Kế hoạch diễn tập và tần suất

Tần suất diễn tập dựa trên mức trọng yếu, thay đổi kiến trúc, nghĩa vụ hợp đồng và policy của doanh nghiệp.

### 22.1. Các loại diễn tập

- Tabletop exercise: thảo luận quyết định, vai trò và truyền thông.
- Component failover: kiểm tra một thành phần dự phòng.
- Application recovery: khởi động lại dịch vụ và kiểm tra nghiệp vụ.
- Database restore: phục hồi backup/point-in-time.
- Site/region DR: chuyển sang môi trường dự phòng.
- Integration replay: khôi phục queue và đối soát event.
- Business continuity drill: thực hiện quy trình thủ công và nhập bù.
- Full recovery rehearsal: diễn tập tổng thể theo kịch bản được duyệt.

### 22.2. Khi cần diễn tập lại

- Sau thay đổi kiến trúc, network hoặc database.
- Sau thay đổi identity, certificate hoặc integration.
- Sau nâng cấp ERP hoặc thay đổi quy trình trọng yếu.
- Khi RTO/RPO hoặc phạm vi kinh doanh thay đổi.
- Sau sự cố thật có bài học liên quan.
- Khi restore test hoặc replication health không đạt.

### 22.3. Quy tắc an toàn

Diễn tập phải có phạm vi, người chỉ huy, thời gian, thông báo, rollback plan và tiêu chí dừng. Không gây outage thật cho production khi chưa có phê duyệt, kế hoạch tác động và người có quyền quyết định.

## 23. Runbook phục hồi dịch vụ

Một runbook cần đủ rõ để người trực có thể thực hiện và biết khi nào phải escalation.

### 23.1. Trình tự

1. Nhận alert hoặc báo cáo người dùng; mở incident ID.
2. Xác nhận phạm vi, thời điểm bắt đầu và dịch vụ bị ảnh hưởng.
3. Phân loại severity và chỉ định Incident Commander.
4. Kiểm tra dependency map, health và log.
5. Quyết định degraded mode, failover, restore hoặc DR theo thẩm quyền.
6. Khôi phục network/identity/data/application theo thứ tự.
7. Xác minh recovery point và tính nhất quán transaction.
8. Khôi phục integration, scheduler và reporting.
9. Chạy smoke test, end-to-end test và reconciliation.
10. Business owner xác nhận trước khi mở giao dịch.
11. Theo dõi backlog và ổn định dịch vụ.
12. Truyền thông kết thúc, ghi post-incident review và action item.

### 23.2. Recovery checklist

- [ ] Incident ID và Incident Commander đã được xác định.
- [ ] Phạm vi ảnh hưởng và các site/quy trình đã được thông báo.
- [ ] Recovery method được phê duyệt.
- [ ] Recovery point và backup/replication status được xác minh.
- [ ] Network, DNS, identity và certificate hoạt động.
- [ ] Database consistency và application health đạt.
- [ ] Integration queue, batch và scheduler được kiểm tra.
- [ ] Transaction Unknown được tra cứu trước retry.
- [ ] Duplicate/missing được đối soát.
- [ ] Báo cáo có watermark và refresh status đúng.
- [ ] Business owner đã xác nhận giao dịch mẫu.
- [ ] Backlog có owner, tốc độ xử lý và ETA dựa trên số liệu.
- [ ] Người dùng nhận thông báo phạm vi được mở lại.
- [ ] Evidence, timeline và bài học được lưu.

## 24. RACI và trách nhiệm

| Hoạt động | Business/Process Owner | Incident Commander | IT/Platform | DBA/Data | Integration Owner | Service Desk |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Xác định mức độ tác động | A/R | R | C | C | C | C |
| Khai báo/kích hoạt incident | C | A/R | R | C | C | R |
| Quyết định BC/DR | A theo thẩm quyền | R | C | C | C | I |
| Khôi phục hạ tầng/network | I | C | A/R | C | C | I |
| Khôi phục database | I | C | C | A/R | I | I |
| Khôi phục middleware/queue | C | C | C | I | A/R | I |
| Xác nhận dữ liệu nghiệp vụ | A/R | C | C | R | R | I |
| Mở lại giao dịch | A/R | C | R | C | C | I |
| Truyền thông người dùng | C | A | R | I | I | R |
| Đóng incident và review | C | A/R | R | R | R | C |

RACI cần được cụ thể hóa theo tổ chức. Incident Commander điều phối nhưng business owner quyết định mức chấp nhận rủi ro và thời điểm mở lại quy trình theo thẩm quyền.

## 25. Bằng chứng nghiệm thu và báo cáo diễn tập

### 25.1. Bằng chứng cần lưu

- Approved test plan và change/incident record.
- Architecture/dependency map và baseline version.
- Timeline phát hiện, khai báo, failover, restore và business validation.
- Monitoring, alert và application/database/network logs.
- Backup ID, recovery point và restore result.
- Replication lag và transaction status.
- Queue offset, message ID, retry và dead-letter report.
- Source-to-target reconciliation.
- RTO/RPO actual và cách tính.
- Kết quả smoke test, E2E và business sign-off.
- Danh sách backlog/exception và owner.
- Quyết định failback và kết quả sau failback.

### 25.2. Báo cáo diễn tập

Báo cáo nên nêu:

- Mục tiêu và phạm vi.
- Kịch bản, môi trường và giả định.
- Kết quả so với RTO/RPO.
- Dữ liệu mất/không mất và phương pháp xác minh.
- Thành phần không đạt và nguyên nhân.
- Tác động nghiệp vụ.
- Workaround đã dùng.
- Defect/risk, owner và due date.
- Quyết định chấp nhận hoặc kế hoạch diễn tập lại.

### 25.3. Bài học sau sự cố

Post-incident review cần tập trung vào nguyên nhân hệ thống, điểm phát hiện chậm, dependency chưa rõ, thiếu quyền/owner, runbook khó thực hiện và kiểm soát dữ liệu chưa đủ. Action item phải có người chịu trách nhiệm và thời hạn; không chỉ kết luận chung rằng “cần cải thiện giám sát”.

## 26. Exit criteria và Go/No-Go

### 26.1. Exit criteria

- Các dịch vụ trọng yếu có dependency map và recovery owner.
- RTO/RPO được business và IT phê duyệt.
- Kịch bản outage trọng yếu đã thực hiện trong môi trường được phép.
- Failover/restore/DR đạt tiêu chí kỹ thuật.
- Giao dịch committed, pending và unknown được xử lý đúng.
- Không có duplicate posting hoặc missing transaction chưa giải thích.
- Tích hợp, batch và reporting phục hồi, backlog có kế hoạch.
- Business owner xác nhận quy trình mẫu.
- Runbook, contact tree và kênh truyền thông đã được diễn tập.
- Rủi ro còn lại có owner và phê duyệt.

### 26.2. Go

Có thể đề xuất Go khi khả năng phục hồi đã được chứng minh theo phạm vi và mục tiêu được duyệt; dữ liệu có thể đối soát; người vận hành hiểu vai trò; business owner chấp nhận phương án liên tục; và không còn lỗi Critical chưa xử lý.

### 26.3. No-Go

Không đề xuất Go nếu:

- Không có recovery path cho dịch vụ trọng yếu.
- RTO/RPO thực tế vượt giới hạn được duyệt mà chưa có quyết định chấp nhận.
- Không thể xác định trạng thái transaction sau outage.
- Có mất dữ liệu hoặc duplicate tài chính/kho chưa giải thích.
- Backup không restore được hoặc recovery point không xác định.
- Không có owner hoặc quyền kích hoạt DR.
- Business continuity workaround không an toàn hoặc chưa được duyệt.

### 26.4. Conditional Go

Chỉ áp dụng cho sai lệch không làm mất kiểm soát trọng yếu, có biện pháp bù, owner, thời hạn, giám sát và phê duyệt rủi ro. Không dùng Conditional Go để bỏ qua khả năng mất dữ liệu, giao dịch trùng hoặc không thể phục hồi quy trình cốt lõi.

## 27. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Coi máy chủ lên là dịch vụ phục hồi | Người dùng vẫn không làm được nghiệp vụ | Business validation và end-to-end test |
| Có backup nhưng chưa restore thử | Không biết backup có dùng được | Restore rehearsal định kỳ |
| Dùng RTO/RPO chung cho toàn ERP | Không phản ánh mức trọng yếu | Phân loại theo service/process |
| Chỉ test failover, không test failback | Chuyển về site chính gây mất dữ liệu | Kiểm thử cả hai chiều |
| Retry mọi request sau timeout | Tạo chứng từ hoặc payment trùng | Unknown state, lookup và idempotency |
| Không đối soát queue | Mất/thiếu event hoặc backlog không rõ | Source-to-target reconciliation |
| Bật hai site cùng ghi | Split-brain và xung đột dữ liệu | Single-writer/fencing theo kiến trúc |
| Nhập bù tất cả phiếu offline | Ghi trùng giao dịch đã đồng bộ | Đối chiếu source reference trước nhập |
| Không có kênh liên lạc dự phòng | Điều phối chậm khi hệ thống chính lỗi | Contact tree và kênh đã thử nghiệm |
| Khôi phục báo cáo trước nguồn | Hiển thị số liệu stale như dữ liệu mới | Watermark và trạng thái freshness |
| Không theo dõi backlog | Dịch vụ tiếp tục quá tải sau recovery | Drain plan và capacity monitoring |
| Diễn tập production không có rollback | Gây outage ngoài phạm vi | Approval, test window và stop criteria |

## 28. Checklist nghiệm thu kiểm thử mất kết nối và khôi phục

- [ ] Dependency map bao gồm ERP, identity, network, database, integration và external services.
- [ ] Dịch vụ/quy trình được phân loại theo business impact.
- [ ] RTO, RPO, MTD và tiêu chí normalized được phê duyệt.
- [ ] HA, failover, backup/restore, DR và BC được phân biệt.
- [ ] Kịch bản mất kết nối người dùng/site đã được kiểm thử.
- [ ] Kịch bản application/database/storage outage đã được kiểm thử.
- [ ] Kịch bản middleware, queue, batch và external service đã được kiểm thử.
- [ ] Transaction committed, pending và unknown được phân biệt.
- [ ] Retry/replay có idempotency và không tạo duplicate.
- [ ] Degraded mode và manual workaround có owner, approval và nhập bù.
- [ ] Backup restore và recovery point có bằng chứng.
- [ ] DR failover và failback được diễn tập theo kiến trúc.
- [ ] Thứ tự phục hồi có recovery gate và business validation.
- [ ] Backlog, freshness và queue age được theo dõi sau recovery.
- [ ] Incident command, contact tree và truyền thông được kiểm tra.
- [ ] RTO/RPO actual được tính từ timestamp và recovery point có bằng chứng.
- [ ] Smoke test, E2E, reconciliation và sign-off đạt.
- [ ] Defect/risk còn lại có owner, due date và phê duyệt.
- [ ] Báo cáo diễn tập và action item được bàn giao cho vận hành.

**Nguyên tắc cần nhớ:** khôi phục ERP không kết thúc khi máy chủ hoặc màn hình hoạt động trở lại. Dịch vụ chỉ thực sự phục hồi khi dependency sẵn sàng, dữ liệu và giao dịch được xác minh, tích hợp không mất/trùng, backlog được kiểm soát và chủ quy trình xác nhận có thể tiếp tục công việc. RTO/RPO phải được đo bằng bằng chứng; workaround, failover, restore và failback phải được diễn tập trước khi sự cố thật xảy ra.
