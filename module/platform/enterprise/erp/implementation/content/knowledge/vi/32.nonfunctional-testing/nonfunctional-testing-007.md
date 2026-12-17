# Thời gian phục hồi cùng mức dữ liệu chấp nhận mất theo yêu cầu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích Recovery Time Objective (RTO) và Recovery Point Objective (RPO) theo góc nhìn tác động nghiệp vụ của ERP.
2. Phân biệt RTO, RPO, Maximum Tolerable Downtime (MTD/MAO), Work Recovery Time (WRT), Mean Time to Recover (MTTR) và thời gian khôi phục kỹ thuật.
3. Xác định mốc bắt đầu, mốc kết thúc và cách đo RTO/RPO nhất quán trong kế hoạch và diễn tập phục hồi.
4. Chuyển kết quả Business Impact Analysis (BIA) thành mục tiêu phục hồi theo quy trình, dịch vụ, dữ liệu và pháp nhân.
5. Phân tích phụ thuộc giữa ứng dụng ERP, cơ sở dữ liệu, identity, mạng, middleware, kho dữ liệu, ngân hàng và đối tác.
6. Đánh giá các phương án backup, snapshot, replication, warm standby, hot standby và phục hồi tại chỗ/địa điểm dự phòng.
7. Xác định điểm phục hồi nhất quán của giao dịch, kể cả queue, message, file, chứng từ và sổ cái.
8. Thiết kế trình tự disaster recovery, failover, failback và xác minh dữ liệu sau phục hồi.
9. Lập kịch bản kiểm thử restore, failover, mất dữ liệu, mất kết nối và ransomware recovery theo phạm vi được phê duyệt.
10. Thu thập bằng chứng, tính thời gian thực tế, đánh giá sai lệch và lập kế hoạch cải tiến để chứng minh RTO/RPO đạt yêu cầu.

Bài thuộc chương **Kiểm thử phi chức năng** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Với ERP, gián đoạn không chỉ ảnh hưởng một máy chủ. Nó có thể dừng mua hàng, nhận/xuất kho, bán hàng, lập hóa đơn, thanh toán, ghi sổ và báo cáo. Mục tiêu phục hồi phải phản ánh thời gian doanh nghiệp có thể chấp nhận ngừng từng dịch vụ và mức dữ liệu có thể chấp nhận khôi phục lùi. Một hệ thống bật lại nhưng giao dịch chưa nhất quán, chưa đối soát hoặc chưa có người dùng vận hành thì chưa phải là quy trình đã phục hồi.

## 1. RTO và RPO là hai mục tiêu khác nhau

### 1.1. Recovery Time Objective (RTO)

RTO là khoảng thời gian mục tiêu tối đa từ khi dịch vụ bị gián đoạn theo định nghĩa đã thống nhất đến khi dịch vụ được phục hồi ở mức hoạt động được chấp nhận.

RTO trả lời câu hỏi: **Doanh nghiệp có thể chờ bao lâu trước khi dịch vụ phải hoạt động lại?**

Ví dụ:
- Dịch vụ nhập và xử lý đơn bán cần hoạt động lại trong vòng 2 giờ.
- Chức năng xem báo cáo quản trị có thể phục hồi trong vòng 8 giờ.
- Dịch vụ chốt sổ cuối tháng có thể có mục tiêu riêng tùy lịch và tác động.

RTO không chỉ là thời gian máy chủ khởi động hoặc database mở được. Phải xác định mức dịch vụ được xem là đã phục hồi, chẳng hạn người dùng đăng nhập được, tạo/đọc giao dịch trọng yếu được, tích hợp thiết yếu hoạt động và kiểm soát dữ liệu đã qua xác minh tối thiểu.

### 1.2. Recovery Point Objective (RPO)

RPO là khoảng thời gian tối đa của dữ liệu có thể bị mất mà doanh nghiệp chấp nhận khi phục hồi sau sự cố.

RPO trả lời câu hỏi: **Dữ liệu có thể phải khôi phục lùi tối đa bao lâu so với thời điểm gián đoạn?**

Ví dụ:
- Sự cố xảy ra lúc 10:00.
- Điểm dữ liệu nhất quán gần nhất có thể phục hồi là 09:50.
- Khoảng dữ liệu có nguy cơ mất là 10 phút.
- Nếu RPO mục tiêu là 15 phút thì kết quả này đạt mục tiêu về thời điểm phục hồi dữ liệu.

RPO được đo theo thời gian giữa thời điểm gián đoạn và điểm dữ liệu gần nhất có thể phục hồi nhất quán. Nó không chỉ là tần suất chạy backup. Một bản backup hoàn tất gần đây nhưng không chứa transaction log, queue hoặc dữ liệu liên quan có thể không tạo ra điểm phục hồi hợp lệ cho quy trình ERP.

### 1.3. So sánh nhanh

| Tiêu chí | RTO | RPO |
|---|---|---|
| Câu hỏi | Dịch vụ phải hoạt động lại trong bao lâu? | Dữ liệu có thể mất tối đa bao lâu? |
| Đơn vị thường dùng | Phút/giờ/ngày | Phút/giờ/ngày |
| Đối tượng đo | Khả năng cung cấp dịch vụ | Điểm dữ liệu nhất quán có thể khôi phục |
| Thất bại điển hình | Phục hồi quá thời hạn | Mất nhiều dữ liệu hơn mức cho phép |
| Bằng chứng | Timeline phục hồi và kiểm tra dịch vụ | Recovery point, transaction log và reconciliation |
| Chủ sở hữu nghiệp vụ | Process/service owner | Data owner/process owner |

Một phương án có thể đạt RTO nhưng không đạt RPO, hoặc ngược lại. Ví dụ hệ thống phục hồi trong 1 giờ nhưng mất 45 phút dữ liệu trong khi RPO chỉ cho phép 15 phút. Khi đó RTO đạt, RPO không đạt.

## 2. Các khái niệm liên quan cần phân biệt

### 2.1. Maximum Tolerable Downtime (MTD) và Maximum Acceptable Outage (MAO)

MTD/MAO là khoảng thời gian tối đa doanh nghiệp có thể chịu được việc gián đoạn một hoạt động hoặc dịch vụ trước khi tác động trở nên không thể chấp nhận. Thuật ngữ và cách định nghĩa có thể khác nhau theo khung quản trị. Dự án cần thống nhất cách dùng.

RTO phải nhỏ hơn MTD/MAO và chừa đủ thời gian cho hoạt động nghiệp vụ phục hồi sau khi hệ thống được khôi phục.

Ví dụ:
- Một quy trình có MTD 8 giờ.
- RTO kỹ thuật và ứng dụng được đặt 4 giờ.
- Còn 4 giờ dự phòng cho xác minh, xử lý backlog và khôi phục hoạt động nghiệp vụ.
- Nếu doanh nghiệp cần 2 giờ để xử lý backlog sau khi hệ thống lên, cần đưa khoảng này vào kế hoạch chứ không giả định người dùng làm được ngay.

### 2.2. Work Recovery Time (WRT)

WRT là thời gian cần thiết để khôi phục công việc sau khi công nghệ đã được phục hồi. Có thể gồm:
- Xác minh số dư và giao dịch.
- Xử lý backlog trong thời gian gián đoạn.
- Nhập lại giao dịch đã ghi nhận thủ công.
- Đối chiếu dữ liệu với ngân hàng, kho hoặc đối tác.
- Khôi phục lịch làm việc và phê duyệt.
- Xác nhận nhân sự và bộ phận liên quan sẵn sàng.

Một số tổ chức định nghĩa RTO đã bao gồm cả bước nghiệp vụ; tổ chức khác theo dõi RTO kỹ thuật và WRT riêng. Phải ghi rõ định nghĩa để không cộng thiếu hoặc cộng trùng thời gian.

### 2.3. Mean Time to Recover (MTTR)

MTTR là chỉ số thời gian phục hồi trung bình thực tế trong một tập hợp sự cố hoặc lần diễn tập, tùy định nghĩa tổ chức. MTTR là số liệu quan sát; RTO là mục tiêu cần đạt.

Một hệ thống có MTTR trung bình 2 giờ nhưng có một lần phục hồi 10 giờ vẫn có thể vi phạm RTO 4 giờ. Không dùng trung bình để che các trường hợp vượt mục tiêu. Cần báo percentile, trường hợp xấu nhất và nguyên nhân.

### 2.4. Recovery time kỹ thuật và phục hồi nghiệp vụ

Có thể chia timeline thành:
1. Phát hiện sự cố.
2. Đánh giá và tuyên bố DR.
3. Kích hoạt đội và địa điểm dự phòng.
4. Khôi phục hạ tầng, network, identity và storage.
5. Khôi phục database và ứng dụng.
6. Khôi phục middleware, queue và kết nối đối tác.
7. Xác minh dữ liệu, đối soát và kiểm tra kiểm soát.
8. Mở dịch vụ cho nhóm người dùng ưu tiên.
9. Khôi phục xử lý nghiệp vụ và backlog.

Nếu định nghĩa RTO kết thúc ở bước 5 nhưng người dùng chỉ có thể tạo giao dịch từ bước 8, mục tiêu đang đo không phản ánh khả năng phục hồi thực tế. Nên định nghĩa service restored theo mức dịch vụ nghiệp vụ cần thiết.

## 3. Xác định mốc đo RTO và RPO

### 3.1. Mốc bắt đầu RTO

Dự án cần quy định sự kiện nào bắt đầu đồng hồ:
- Thời điểm dịch vụ thực sự mất khả năng cung cấp.
- Thời điểm monitoring phát hiện.
- Thời điểm incident được xác nhận.
- Thời điểm DR được tuyên bố.

Để đo nhất quán, nên lưu tất cả các mốc trên. Nếu mục tiêu doanh nghiệp đo từ lúc dịch vụ ngừng hoạt động, không được dùng thời điểm đội kỹ thuật tuyên bố DR muộn hơn để làm ngắn RTO.

### 3.2. Mốc kết thúc RTO

Phải xác định mức dịch vụ nào được coi là phục hồi:
- Hạ tầng và database sẵn sàng.
- Ứng dụng đăng nhập được.
- Người dùng thực hiện được giao dịch trọng yếu.
- Tích hợp thiết yếu hoạt động.
- Dữ liệu đã được xác minh và đối soát tối thiểu.
- Process owner cho phép mở dịch vụ.

Có thể đo riêng:
- Infrastructure recovery time.
- Database recovery time.
- Application recovery time.
- Technical service recovery time.
- Business service recovery time.

RTO được dùng để nghiệm thu nên gắn với mốc kết thúc đã được business owner phê duyệt.

### 3.3. Mốc đo RPO

Để đo RPO, cần:
- Thời điểm gián đoạn hoặc thời điểm mất dữ liệu.
- Timestamp của điểm phục hồi nhất quán gần nhất.
- Múi giờ và độ chính xác timestamp.
- Phạm vi dữ liệu và hệ thống liên quan.
- Các giao dịch đã commit, đang xử lý và chưa được xác nhận.
- Kết quả đối soát sau restore.

Không lấy thời gian file backup hoàn tất làm RPO nếu không chứng minh được transaction đã commit trước điểm đó có trong recovery set.

### 3.4. Ví dụ đo

Sự cố được xác định bắt đầu lúc 10:00. Dịch vụ nghiệp vụ được process owner xác nhận sẵn sàng lúc 12:30.

\[
RTO_{actual}=12{:}30-10{:}00=2{,}5\text{ giờ}
\]

Điểm phục hồi dữ liệu nhất quán gần nhất là 09:50.

\[
RPO_{actual}=10{:}00-09{:}50=10\text{ phút}
\]

Nếu mục tiêu là RTO không quá 3 giờ và RPO không quá 15 phút thì cả hai mục tiêu đạt trong lần diễn tập này. Kết luận chỉ áp dụng cho phạm vi, môi trường, dữ liệu và điều kiện đã thử.

## 4. Chuyển BIA thành mục tiêu RTO/RPO

Business Impact Analysis (BIA) xác định hoạt động nào quan trọng, tác động của gián đoạn theo thời gian và nguồn lực cần thiết để khôi phục. RTO/RPO phải bắt nguồn từ yêu cầu nghiệp vụ, không chọn theo khả năng sẵn có của công nghệ rồi mặc định đó là mức doanh nghiệp chấp nhận.

### 4.1. Câu hỏi BIA

Với mỗi quy trình:
- Quy trình phục vụ khách hàng, tiền, hàng hóa hay nghĩa vụ nào?
- Gián đoạn 15 phút, 1 giờ, 4 giờ, 1 ngày ảnh hưởng ra sao?
- Có thời điểm cao điểm, kỳ chốt sổ hoặc hạn thanh toán không?
- Có thể dùng quy trình thủ công tạm thời không?
- Dữ liệu thủ công có thể ghi lại và đối chiếu không?
- Mức giao dịch mất tối đa có thể chấp nhận là gì?
- Có phụ thuộc nhà cung cấp, ngân hàng hoặc hệ thống bên ngoài không?
- Có yêu cầu pháp lý, hợp đồng hoặc SLA không?
- Mức phục hồi tối thiểu nào cho phép hoạt động an toàn?

### 4.2. Phân tầng dịch vụ ERP

Ví dụ dưới đây chỉ là khung workshop, không phải mục tiêu mặc định:

| Dịch vụ | Tác động nếu gián đoạn | RTO mục tiêu minh họa | RPO mục tiêu minh họa |
|---|---|---:|---:|
| Nhận và xử lý đơn bán | Ảnh hưởng cam kết khách hàng và doanh thu | 2 giờ | 15 phút |
| Nhận hàng/xuất hàng kho | Ảnh hưởng luồng hàng và tồn | 2 giờ | 15 phút |
| AP/AR và thanh toán | Ảnh hưởng tiền và nghĩa vụ | 4 giờ | 15 phút |
| Ghi sổ GL và close | Ảnh hưởng báo cáo và chốt kỳ | 8 giờ | 1 giờ |
| Báo cáo quản trị | Có thể dùng dữ liệu gần nhất tạm thời | 8 giờ | 4 giờ |
| Analytics lịch sử | Ít ảnh hưởng giao dịch tức thời | 24 giờ | 24 giờ |

Mục tiêu cuối cùng phải được owner phê duyệt dựa trên BIA, hợp đồng, quy định và khả năng chi trả. Không dùng cùng một RTO/RPO cho mọi module nếu tác động và dependency khác nhau.

### 4.3. Mục tiêu theo dịch vụ nghiệp vụ, không chỉ theo máy chủ

Một ERP có thể có nhiều module nhưng cùng database hoặc middleware. Nếu database dùng chung, không thể tuyên bố chỉ module tài chính phục hồi mà không đánh giá tác động đến các module khác.

Nên lập service catalogue:
- Service ID.
- Process owner.
- Ứng dụng và module.
- Data store.
- Interface/dependency.
- RTO/RPO.
- MTD/MAO.
- Minimum service level.
- Recovery sequence.
- Business validation.
- Workaround.
- Support owner.

### 4.4. Mục tiêu theo mùa vụ và thời điểm

Một quy trình có thể có mức độ trọng yếu khác nhau:
- Cuối tháng/quý/năm.
- Đợt nhập hàng lớn.
- Mùa bán hàng cao điểm.
- Ngày chạy payroll.
- Ngày thanh toán nhà cung cấp.
- Hạn nộp báo cáo.

BIA có thể xác định mục tiêu khác theo cửa sổ nghiệp vụ hoặc yêu cầu chế độ dự phòng tăng cường. Mọi biến thể phải được ghi rõ và phê duyệt; không tùy tiện đổi RTO/RPO sau khi xảy ra sự cố.

## 5. Phụ thuộc phục hồi trong kiến trúc ERP

ERP là hệ thống nhiều lớp. Phục hồi database mà quên identity, middleware hoặc DNS có thể khiến người dùng vẫn không giao dịch được.

### 5.1. Các thành phần cần lập inventory

- Compute/virtual machines/container platform.
- Storage và volume.
- Database, transaction log và archive log.
- ERP application server và job scheduler.
- Identity provider, SSO, directory và MFA.
- Network, firewall, DNS, load balancer và VPN.
- Middleware, API gateway, message broker và queue.
- File transfer, shared storage và document repository.
- Reporting/analytics platform.
- Integration endpoint của WMS, CRM, e-commerce, ngân hàng, hóa đơn điện tử.
- Certificate, key management, secret vault và license.
- Monitoring, alerting, backup catalog và recovery orchestration.
- Endpoint, thiết bị kho và máy in nếu quy trình phụ thuộc.

### 5.2. Dependency map

Một dependency map phải thể hiện:
- Thành phần nào cần phục hồi trước.
- Thành phần nào có thể phục hồi song song.
- Thành phần nào cần dữ liệu của thành phần khác.
- Dịch vụ ngoài nào có thể thay thế tạm.
- Ai có quyền kích hoạt và xác minh.
- Thời gian phụ thuộc có thể ảnh hưởng RTO ra sao.

Ví dụ trình tự khái quát:

~~~mermaid
flowchart TD
    A["Declare incident and DR"] --> B["Network, DNS, identity and security"]
    B --> C["Storage and database recovery"]
    C --> D["ERP application and job services"]
    D --> E["Middleware, queues and file interfaces"]
    E --> F["External partner connectivity"]
    F --> G["Data integrity and business reconciliation"]
    G --> H["Process owner validation"]
    H --> I["Resume priority business services"]
~~~

Trình tự cụ thể tùy kiến trúc. Một số thành phần có thể khôi phục song song, nhưng các dependency phải được kiểm tra trước khi cho phép giao dịch.

### 5.3. Third-party dependency

Các đối tác có thể có RTO/RPO riêng và không nằm trong quyền kiểm soát của doanh nghiệp:
- Ngân hàng.
- Nhà cung cấp dịch vụ hóa đơn điện tử.
- WMS/3PL.
- Cổng thương mại điện tử.
- Nhà cung cấp cloud/hosting.
- Nhà cung cấp identity hoặc network.

Kế hoạch cần xác định contact, escalation, SLA, phương án tạm và cách đối soát khi kết nối trở lại. Không giả định hệ thống ngoài phục hồi cùng thời điểm với ERP.

## 6. Các phương án bảo vệ và phục hồi dữ liệu

### 6.1. Backup

Backup tạo bản sao dữ liệu hoặc cấu hình để phục hồi sau mất mát, hỏng hoặc xóa nhầm.

Cần xác định:
- Full, incremental, differential hoặc log backup.
- Lịch và retention.
- Mã hóa khi truyền/lưu.
- Phân quyền và tách biệt credential.
- Immutable/offline copy khi phù hợp.
- Vị trí bản sao và khoảng cách rủi ro.
- Kiểm tra tính toàn vẹn.
- Restore test.
- Backup catalog và runbook.

Backup thành công không đồng nghĩa restore thành công. Cần định kỳ khôi phục thử để chứng minh bản backup đọc được và ứng dụng sử dụng được.

### 6.2. Snapshot

Snapshot ghi nhận trạng thái tại một thời điểm của volume, VM hoặc dữ liệu theo công nghệ lưu trữ. Snapshot có thể giúp phục hồi nhanh nhưng không mặc nhiên thay thế backup độc lập. Snapshot cùng storage/domain failure có thể bị mất cùng hệ thống gốc.

Cần xác định snapshot có application-consistent hay chỉ crash-consistent, có bao gồm transaction log và cách khôi phục ứng dụng.

### 6.3. Replication

Replication sao chép dữ liệu sang hệ thống/địa điểm khác:
- Synchronous replication: thường yêu cầu xác nhận ghi ở cả hai phía trước khi hoàn tất, có thể giảm mất dữ liệu nhưng phụ thuộc latency và kiến trúc.
- Asynchronous replication: ghi tại nguồn rồi truyền sang đích sau; có thể có replication lag và dữ liệu gần nhất ở đích có thể cũ hơn.
- Storage/database replication: bảo vệ lớp dữ liệu, nhưng cần phục hồi các thành phần ứng dụng và dependency.
- Application/message replication: cần kiểm soát thứ tự, duplicate và tính nhất quán nghiệp vụ.

Replication không thay thế backup. Xóa nhầm, mã hóa độc hại hoặc hỏng logic có thể được replicate sang bản dự phòng. Cần có bản backup độc lập và điểm khôi phục sạch.

### 6.4. Warm standby và hot standby

| Phương án | Đặc điểm | Tác động thường gặp |
|---|---|---|
| Backup/restore | Dựng lại từ bản sao lưu | RTO có thể dài hơn; RPO phụ thuộc backup/log |
| Cold standby | Hạ tầng dự phòng chưa chạy đầy đủ | Cần thời gian kích hoạt và nạp dữ liệu |
| Warm standby | Hệ thống dự phòng đã chuẩn bị một phần, dữ liệu được cập nhật định kỳ/liên tục | RTO thường ngắn hơn cold; cần kiểm tra lag |
| Hot standby | Môi trường dự phòng gần như sẵn sàng, có đồng bộ dữ liệu thường xuyên | Có thể đạt RTO/RPO thấp hơn nhưng chi phí và độ phức tạp cao |
| Active-active | Nhiều site cùng phục vụ | Cần thiết kế consistency, split-brain, routing và failover phức tạp |

Không có phương án nào tự động bảo đảm một con số RTO/RPO. Phải đo bằng diễn tập trên kiến trúc và tải đại diện.

### 6.5. Phục hồi theo thời điểm (Point-in-Time Recovery)

PITR cho phép khôi phục database về một thời điểm trong phạm vi backup và transaction log có sẵn. Cần xác định:
- Điểm restore được chọn.
- Transaction nào đã commit trước/sau điểm đó.
- Có transaction đang chạy bị rollback không.
- Các hệ thống tích hợp đã gửi hoặc nhận message nào.
- Có cần replay/reconcile message sau restore không.
- Có nguy cơ xử lý một nghiệp vụ hai lần không.

PITR database không tự khôi phục trạng thái của ngân hàng, đối tác hoặc thiết bị kho. Các hệ thống bên ngoài phải được đối chiếu và xử lý riêng.

## 7. Tính nhất quán dữ liệu và điểm phục hồi hợp lệ

### 7.1. Database consistency và business consistency

- **Database consistency:** cấu trúc và ràng buộc dữ liệu của database hợp lệ.
- **Application consistency:** ứng dụng và transaction log phục hồi theo cách được hỗ trợ.
- **Business consistency:** quan hệ nghiệp vụ giữa chứng từ, số dư, queue, đối tác và sổ phụ khớp theo quy tắc.

Database có thể mở được nhưng business consistency chưa đạt. Ví dụ PO tồn tại, receipt tồn tại nhưng invoice matching hoặc AP posting bị mất do khôi phục các thành phần ở các mốc khác nhau.

### 7.2. Các điểm cần kiểm tra

- Transaction đã commit trước sự cố có tồn tại không?
- Transaction đang chạy có được rollback an toàn không?
- Transaction đã gửi sang hệ thống ngoài nhưng chưa có response được xử lý thế nào?
- Message trong queue có bị mất hoặc phát lại không?
- Có message duplicate sau failover không?
- File import/export có bị xử lý một phần không?
- Document number và source key có bị tạo lại không?
- Số dư subledger có khớp GL không?
- Tồn theo item/location/lot có khớp stock ledger không?
- AR/AP open item có khớp theo đối tác không?
- Audit log và workflow history có đầy đủ không?

### 7.3. Giao dịch đang ở trạng thái không xác định

Nếu hệ thống gửi yêu cầu thanh toán, đối tác đã nhận nhưng response mất trước khi ERP ghi kết quả, sau DR không được gửi lại ngay. Cần:
1. Tra cứu theo business key/reference ở phía đối tác.
2. Xác minh giao dịch đã thực hiện hay chưa.
3. Đối chiếu statement/target status.
4. Gắn kết quả với request gốc.
5. Chỉ retry khi có bằng chứng chưa thực hiện và policy cho phép.
6. Ghi audit và xử lý các trạng thái không xác định.

Mục tiêu là ngăn giao dịch trùng sau phục hồi. Không coi message nằm trong queue là bằng chứng nghiệp vụ đã hoặc chưa được ghi sổ.

### 7.4. RPO phải áp dụng cho tập dữ liệu nhất quán

Nếu ERP database phục hồi đến 09:50 nhưng middleware queue phục hồi đến 09:40 và file bank response mới nhất là 09:55, hệ thống có thể không có một điểm dữ liệu nhất quán duy nhất. Cần reconciliation và quyết định replay/ignore theo từng transaction. Không chọn riêng timestamp mới nhất của mỗi thành phần rồi tuyên bố RPO đạt.

## 8. Xây dựng kế hoạch phục hồi và trình tự ưu tiên

### 8.1. Nội dung kế hoạch DR

Một kế hoạch cần:
- Mục tiêu RTO/RPO và MTD/MAO theo dịch vụ.
- Phạm vi hệ thống, dữ liệu và địa điểm.
- Điều kiện tuyên bố disaster.
- Người có thẩm quyền kích hoạt.
- Contact tree và escalation.
- Recovery architecture và dependency.
- Thứ tự phục hồi.
- Runbook kỹ thuật.
- Runbook nghiệp vụ.
- Backup/replication location và credentials theo cơ chế an toàn.
- Quy tắc xử lý transaction đang chạy.
- Validation và reconciliation.
- Điều kiện mở lại dịch vụ.
- Kế hoạch failback.
- Giao tiếp với nhân viên, khách hàng và đối tác.
- Tiêu chí kết thúc DR và quay lại hoạt động bình thường.

Runbook phải có owner, version, ngày review và được diễn tập. Một tài liệu chưa từng thử không chứng minh đội có thể thực hiện trong thời gian mục tiêu.

### 8.2. Phục hồi theo mức dịch vụ

Có thể phục hồi theo thứ tự:
1. Identity, network, DNS và security.
2. Database và dữ liệu nền.
3. ERP core và chức năng giao dịch trọng yếu.
4. Middleware và interface thiết yếu.
5. Kho, vận tải, thanh toán và kết nối đối tác.
6. Báo cáo vận hành và đối soát.
7. Analytics, báo cáo lịch sử và chức năng ít ưu tiên.

Đây là thứ tự minh họa. BIA và dependency map quyết định thứ tự thực tế. Nếu kho cần ERP để nhận hàng nhưng ERP cần WMS để xác nhận receipt, phải có quy trình tạm hoặc cách khôi phục song song.

### 8.3. Minimum viable service

Trong sự cố lớn, doanh nghiệp có thể cần khôi phục dịch vụ tối thiểu trước:
- Đăng nhập và tra cứu dữ liệu.
- Tạo đơn ưu tiên.
- Xác nhận nhận/xuất hàng.
- Xử lý hóa đơn và thanh toán thiết yếu.
- Ghi nhận giao dịch vào hàng đợi an toàn nếu chưa thể post ngay.

Phải định nghĩa chức năng nào được phép hoạt động ở chế độ hạn chế, người phê duyệt và cách đồng bộ về sau. Không mở giao dịch ghi dữ liệu khi chưa xác định cách ngăn duplicate hoặc mất dữ liệu.

## 9. Failover và failback

### 9.1. Failover

Failover chuyển dịch vụ sang môi trường hoặc địa điểm dự phòng.

Trước khi failover:
- Xác nhận sự cố và phạm vi ảnh hưởng.
- Kiểm tra replication lag và recovery point.
- Chọn recovery point được phê duyệt.
- Ngăn hai site cùng ghi nếu kiến trúc không hỗ trợ active-active.
- Xác định transaction/message chưa rõ trạng thái.
- Kiểm tra identity, certificate, DNS, endpoint và network.
- Thông báo người dùng và đối tác theo kế hoạch.

Sau failover:
- Xác minh database/application.
- Kiểm tra business transaction.
- Đối soát dữ liệu và queue.
- Kiểm tra quyền và audit.
- Mở dịch vụ theo từng nhóm ưu tiên.
- Theo dõi error rate, queue depth và replication state.

### 9.2. Failback

Failback chuyển dịch vụ từ môi trường DR về môi trường chính hoặc trạng thái vận hành bình thường.

Cần:
- Xác định nguồn dữ liệu có thẩm quyền sau failover.
- Đồng bộ thay đổi phát sinh tại site DR về site chính.
- Kiểm tra replication và consistency.
- Chọn cửa sổ chuyển đổi.
- Tạm dừng hoặc điều phối giao dịch để tránh split-brain.
- Đối chiếu số dư và message.
- Chuyển routing/DNS theo runbook.
- Xác minh người dùng tiếp tục làm việc.
- Lưu log và phê duyệt kết thúc DR.

Không failback chỉ vì site chính đã bật lại. Phải chắc chắn dữ liệu phát sinh trong DR đã được đồng bộ hoặc xử lý đúng, nếu không có thể mất giao dịch sau failover.

### 9.3. Split-brain và fencing

Trong kiến trúc có nhiều node/site, split-brain xảy ra khi hai phía cùng nghĩ mình là nguồn ghi hợp lệ. Điều này có thể tạo xung đột hoặc mất dữ liệu.

Thiết kế cần:
- Cơ chế fencing/quorum hoặc kiểm soát độc quyền ghi.
- Quy tắc xác định primary.
- Ngăn client ghi vào site cũ sau failover.
- Kiểm tra session, queue và scheduler.
- Bằng chứng chỉ một writer hợp lệ khi kiến trúc yêu cầu single-writer.

## 10. Kiểm thử RTO/RPO

### 10.1. Các loại kiểm thử

| Loại test | Mục đích | Rủi ro cần lưu ý |
|---|---|---|
| Backup restore test | Chứng minh backup có thể khôi phục | Có thể chỉ khôi phục một thành phần |
| Database PITR test | Chứng minh restore tới thời điểm chọn | Phải xử lý transaction log và consistency |
| Infrastructure recovery | Khôi phục compute/network/storage | Chưa chứng minh ứng dụng và nghiệp vụ |
| Application DR test | Khôi phục ERP và dependency | Có thể cần phối hợp vendor/identity |
| Site failover test | Chuyển sang DR site | Cần kiểm soát routing và split-brain |
| End-to-end business recovery | Người dùng thực hiện giao dịch sau phục hồi | Cần data set và owner xác nhận |
| Failback test | Trở lại site chính an toàn | Nguy cơ mất dữ liệu phát sinh tại DR |
| Cyber recovery test | Khôi phục từ bản sao sạch | Cần cách ly và xác minh tính sạch |

### 10.2. Mức độ diễn tập

- **Tabletop:** nhóm cùng đọc kịch bản và quyết định; kiểm tra vai trò, liên lạc và logic kế hoạch. Không chứng minh thời gian restore thực tế.
- **Component restore:** khôi phục thử database, file hoặc ứng dụng riêng.
- **Technical failover:** chuyển sang môi trường dự phòng và đo timeline.
- **Business recovery exercise:** người dùng chạy giao dịch đại diện, đối soát và xác nhận dịch vụ.
- **Full DR exercise:** thử phối hợp nhiều thành phần, địa điểm, đối tác và failback theo phạm vi được phê duyệt.

Báo cáo phải ghi rõ mức diễn tập. Không gọi tabletop là bằng chứng RTO thực tế.

### 10.3. Kịch bản test mẫu

**DR-ERP-01 – Mất site chính trong giờ làm việc**

Preconditions:
- UAT/DR environment đã chuẩn bị.
- Backup và replication status được ghi.
- User, role và test data sẵn sàng.
- Test lead có quyền dừng diễn tập.
- Không có kết nối gây giao dịch thật ngoài scope.

Steps:
1. Ghi baseline trạng thái và số dư.
2. Mô phỏng mất site chính theo phương án được duyệt.
3. Ghi thời điểm gián đoạn.
4. Tuyên bố DR và ghi thời điểm.
5. Kích hoạt site dự phòng.
6. Khôi phục database và ERP.
7. Khôi phục middleware/queue và endpoint.
8. Ghi recovery point.
9. Kiểm tra đăng nhập và quyền.
10. Thực hiện giao dịch test đầu-cuối.
11. Đối chiếu PO/GR/invoice/AP/GL và message.
12. Process owner xác nhận mức dịch vụ tối thiểu.
13. Ghi thời điểm dịch vụ được tuyên bố phục hồi.
14. Tính RTO/RPO thực tế và so với mục tiêu.

### 10.4. Expected result của DR test

- Dịch vụ trọng yếu phục hồi trong RTO được duyệt.
- Điểm dữ liệu nhất quán không cũ hơn RPO cho phép.
- Không có duplicate hoặc mất transaction ngoài ngưỡng chấp nhận.
- User và service account có quyền đúng.
- Queue/message được xử lý có kiểm soát.
- Số dư theo chứng từ/đối tác/kho/tài khoản khớp.
- Audit và monitoring hoạt động.
- Process owner xác nhận giao dịch ưu tiên có thể tiếp tục.
- Failback hoàn tất theo kế hoạch nếu nằm trong phạm vi diễn tập.

## 11. Đo RTO/RPO trong diễn tập

### 11.1. Timeline cần ghi

| Mốc | Timestamp | Bằng chứng |
|---|---|---|
| Dịch vụ gián đoạn | T0 | Monitoring/incident event |
| Phát hiện | T1 | Alert/ticket |
| Tuyên bố DR | T2 | Incident command log |
| Bắt đầu recovery | T3 | DR runbook log |
| Database available | T4 | Database health |
| ERP available | T5 | Application health |
| Interface available | T6 | Integration health |
| Reconciliation complete | T7 | Variance report |
| Business service restored | T8 | Process owner acceptance |
| Failback complete | T9 | Change/DR closure |

RTO có thể được báo cáo theo nhiều lớp:
- Technical RTO = mốc kỹ thuật được định nghĩa − T0.
- Business RTO = T8 − T0.
- Failback duration = T9 − thời điểm bắt đầu failback.

RTO dùng cho cam kết nghiệp vụ phải dựa trên mốc kết thúc đã phê duyệt, thường là khi dịch vụ tối thiểu có thể vận hành an toàn.

### 11.2. Xác định recovery point

Ghi:
- T0: thời điểm sự cố.
- Tlast: thời điểm dữ liệu nhất quán gần nhất có thể khôi phục.
- Phạm vi dữ liệu và transaction ID cuối.
- Replication lag.
- Queue/message state.
- Transaction đang xử lý.
- Kết quả đối soát.

\[
RPO_{actual}=T0-Tlast
\]

Nếu có nhiều data store, tính riêng và xác định điểm phục hồi nghiệp vụ chung. Một hệ thống chỉ được kết luận đạt khi các dữ liệu phụ thuộc cần thiết cũng được khôi phục hoặc reconcile theo policy.

### 11.3. Ví dụ

Mục tiêu được duyệt:
- RTO ≤ 3 giờ.
- RPO ≤ 15 phút.

Lần diễn tập:
- T0 = 10:00.
- ERP technical available = 11:20.
- Integration available = 11:45.
- Reconciliation complete = 12:10.
- Process owner xác nhận giao dịch ưu tiên = 12:30.
- Last consistent recovery point = 09:50.

Kết quả:
- Technical recovery time = 1 giờ 20 phút.
- Business RTO = 2 giờ 30 phút.
- RPO actual = 10 phút.
- Business RTO đạt 3 giờ.
- RPO đạt 15 phút.

Nếu chỉ dùng thời điểm ERP technical available, có thể báo 1 giờ 20 phút và bỏ qua 1 giờ 10 phút để khôi phục tích hợp, đối soát và xác nhận nghiệp vụ. Báo cáo cần trình bày cả hai mốc.

## 12. Phân tích RTO/RPO theo quy trình ERP

### 12.1. Procure-to-Pay

Các dữ liệu trọng yếu:
- Supplier master và bank detail.
- PR/PO và approval history.
- Goods receipt và stock ledger.
- AP invoice/open item.
- Payment proposal và bank status.
- AP–GL reconciliation.

Sau phục hồi cần kiểm tra:
- PO/receipt không duplicate.
- Invoice không mất hoặc ghi hai lần.
- Payment có trạng thái xác định.
- Supplier bank detail đúng phiên bản đã xác minh.
- AP open balance khớp theo supplier và invoice.
- Queue payment không tự phát hành lại lệnh đã thực hiện.

### 12.2. Order-to-Cash

Dữ liệu:
- Customer master, credit limit.
- Sales order, reservation.
- Picking/delivery/POD.
- Billing/AR.
- Receipt/cash application.
- Credit memo/return.

Sau phục hồi cần kiểm tra:
- Order không bị mất hoặc tạo trùng.
- Reservation và available stock đúng.
- Delivery và invoice liên kết đúng.
- Credit hold và release history đầy đủ.
- Cash receipt không phân bổ hai lần.
- AR aging khớp theo customer/open item.

### 12.3. Inventory/Warehouse

Dữ liệu:
- Item/UOM.
- Warehouse/location/bin.
- Lot/serial/expiry.
- Stock status.
- Goods movement.
- Pick/pack/ship task.
- Cycle count và adjustment.

Cần đối soát theo item × warehouse × location × lot × status. Tổng kho khớp nhưng sai lot hoặc vị trí vẫn có thể làm giao dịch sau phục hồi sai.

### 12.4. Record-to-Report

Dữ liệu:
- Journal entry và posting status.
- Chart of accounts và mapping.
- Period status.
- Subledger.
- Reconciliation.
- Fixed asset và depreciation.
- Financial report.

Cần xác minh không mất hoặc duplicate journal, kỳ kế toán đúng, subledger khớp GL và audit trail còn nguyên.

### 12.5. Reporting/Analytics

Có thể chấp nhận RPO/RTO khác giao dịch lõi nếu BIA cho phép. Cần:
- Ghi rõ data-as-of.
- Xác định nguồn nào cần reload.
- Kiểm tra không trộn dữ liệu trước và sau sự cố.
- Xác nhận KPI và tổng hợp khớp source.
- Kiểm tra quyền row/field sau phục hồi.
- Không cho người dùng hiểu dữ liệu cũ là dữ liệu real-time.

## 13. Backup và cyber recovery

### 13.1. Bản sao lưu độc lập

Cần cân nhắc:
- Tách quyền backup khỏi quyền quản trị production.
- Immutable hoặc offline copy theo policy.
- Mã hóa và quản lý khóa.
- Bảo vệ backup catalog.
- Giám sát xóa/sửa backup.
- Kiểm tra restore định kỳ.
- Giữ bản sao ngoài failure domain của hệ thống chính.

### 13.2. Khôi phục sau mã độc hoặc phá hoại

Không restore ngay vào môi trường kết nối production nếu chưa xác minh nguồn sạch. Quy trình cần:
- Cô lập môi trường bị ảnh hưởng.
- Điều tra phạm vi và thời điểm xâm nhập theo đội chuyên trách.
- Chọn recovery point sạch đã được đánh giá.
- Khôi phục identity, secrets và certificates theo quy trình an toàn.
- Quét/xác minh môi trường phục hồi.
- Kiểm tra persistence và quyền đặc quyền.
- Đối soát dữ liệu và giao dịch.
- Mở kết nối theo từng giai đoạn.
- Theo dõi bất thường sau khi mở.

Bản backup gần nhất có thể chứa dữ liệu đã bị xâm phạm. RPO kỹ thuật không đồng nghĩa recovery point sạch về an ninh.

### 13.3. Kiểm tra tính toàn vẹn backup

- Job backup hoàn tất và có log.
- Checksum/manifest phù hợp.
- Restore test thành công.
- Database recovery và application startup đạt.
- Dữ liệu được đối soát.
- Quyền và khóa có thể phục hồi an toàn.
- Thời gian restore được đo.
- Người review độc lập xác nhận.

## 14. Rủi ro và lỗi thường gặp khi đặt mục tiêu

### 14.1. Chọn RTO/RPO theo ngân sách công nghệ

Nếu nhà cung cấp chỉ cung cấp backup mỗi ngày, không có nghĩa doanh nghiệp chấp nhận mất một ngày dữ liệu. Cần đưa yêu cầu nghiệp vụ ra trước, sau đó đánh giá chi phí và phương án.

### 14.2. Dùng cùng RTO/RPO cho mọi module

Một dashboard lịch sử và giao dịch thanh toán có tác động khác nhau. Mục tiêu cần theo dịch vụ và dependency.

### 14.3. Đo RTO tới lúc server bật

Server up không đồng nghĩa giao dịch được phép. Cần xác minh identity, integration, data, security và process owner.

### 14.4. Dùng backup frequency làm RPO

Backup mỗi 15 phút không bảo đảm RPO 15 phút nếu job trễ, log thiếu hoặc bản sao không nhất quán. Cần đo recovery point thực tế.

### 14.5. Bỏ qua queue và hệ thống ngoài

ERP có thể phục hồi nhưng queue chứa message cũ, ngân hàng đã thực hiện payment hoặc WMS đã xuất hàng. Cần reconciliation và idempotency.

### 14.6. Không diễn tập failback

Một site DR chạy được chưa chứng minh quay về site chính an toàn. Cần test đồng bộ ngược và ngăn split-brain.

### 14.7. Không tính thời gian xác minh nghiệp vụ

Nếu process owner cần 45 phút để đối soát nhưng kế hoạch không tính, RTO thực tế có thể vượt mục tiêu.

### 14.8. Không cập nhật sau thay đổi

Thay đổi kiến trúc, database, interface, volume, retention, nhà cung cấp hoặc quy trình có thể làm RTO/RPO cũ không còn đúng. Cần change impact và diễn tập lại.

## 15. Quản trị, vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Business/service owner | Xác định mức dịch vụ tối thiểu, MTD/MAO, RTO/RPO |
| Process owner | Xác nhận khả năng tiếp tục giao dịch và reconciliation |
| Data owner | Xác nhận điểm dữ liệu phục hồi và tính đầy đủ |
| IT/Infrastructure owner | Backup, storage, network và compute recovery |
| Database owner | Backup/log/PITR, database consistency |
| Application owner | ERP application recovery và health checks |
| Integration owner | Queue, API, mapping, partner reconciliation |
| Security/IAM owner | Identity, key, privileged access và cyber recovery |
| DR coordinator | Kích hoạt, timeline, communication và exercise |
| Finance/control owner | Xác minh subledger, GL, cash và control |
| Vendor/partner owner | Liên hệ nhà cung cấp và SLA bên ngoài |
| Internal audit/risk | Review evidence và risk acceptance theo governance |

Không để một nhóm kỹ thuật tự quyết định RPO nghiệp vụ mà không có data/process owner. Cũng không để process owner tự tuyên bố hệ thống an toàn nếu chưa có xác minh kỹ thuật và bảo mật.

## 16. Hồ sơ và chỉ số theo dõi

### 16.1. Recovery requirement register

Mỗi dịch vụ cần:
- Service ID/name.
- Business process.
- Owner.
- Criticality.
- MTD/MAO.
- RTO target.
- RPO target.
- WRT.
- Minimum service level.
- Dependencies.
- Data classification.
- Recovery strategy.
- Test frequency.
- Evidence location.
- Last test date/result.
- Open risk/action.

### 16.2. Chỉ số theo dõi

- Actual RTO theo từng lần test/sự cố.
- Actual RPO và replication lag.
- Tỷ lệ restore test thành công.
- Tỷ lệ backup job thành công.
- Thời gian phát hiện và tuyên bố DR.
- Thời gian phục hồi database/application/interface.
- Thời gian business validation.
- Số giao dịch cần reconcile/replay.
- Số duplicate/missing transaction sau recovery.
- Số defect và hành động quá hạn.
- Tỷ lệ runbook/contact được review đúng hạn.
- Số lần failback thành công.

Báo cáo trung bình cần đi kèm maximum/percentile và phạm vi. Không kết luận khả năng phục hồi đạt chỉ từ tỷ lệ backup job xanh.

## 17. Tiêu chí nghiệm thu RTO/RPO

| Mã | Tiêu chí | Bằng chứng |
|---|---|---|
| AC-DR-01 | RTO/RPO có owner và phê duyệt từ BIA | BIA/requirement register |
| AC-DR-02 | Mốc bắt đầu/kết thúc RTO được định nghĩa | Measurement protocol |
| AC-DR-03 | Recovery point được đo từ dữ liệu nhất quán | DB/log/replication evidence |
| AC-DR-04 | Backup được restore thành công | Restore log và data check |
| AC-DR-05 | Dịch vụ phục hồi trong RTO | Timeline và business validation |
| AC-DR-06 | Dữ liệu không cũ hơn RPO | Recovery point và reconciliation |
| AC-DR-07 | Dependency thiết yếu được phục hồi | Health check/partner test |
| AC-DR-08 | Queue và giao dịch không duplicate/mất ngoài ngưỡng | Message ledger/reconciliation |
| AC-DR-09 | Quyền, identity và audit hoạt động | Access/security test |
| AC-DR-10 | Failover và failback được kiểm tra theo scope | DR exercise report |
| AC-DR-11 | Runbook, contact và escalation được xác minh | Exercise record |
| AC-DR-12 | Ngoại lệ/rủi ro có owner và phê duyệt | Risk register |
| AC-DR-13 | Business owner xác nhận dịch vụ tối thiểu | Service restoration sign-off |
| AC-DR-14 | Kế hoạch cải tiến có hạn và người chịu trách nhiệm | Action plan |

Không ký đạt nếu chỉ có backup log hoặc ảnh server up mà thiếu recovery point, dữ liệu, dependency và business validation.

## 18. Bài tập thực hành: đánh giá RTO/RPO cho ERP

### Đề bài

Doanh nghiệp An Phú có các dịch vụ:
- Đặt hàng và xử lý đơn bán.
- Nhận/xuất kho.
- AP/AR và thanh toán.
- GL và báo cáo tài chính.
- Dashboard quản trị.

BIA đã phê duyệt mục tiêu:
- Đơn hàng: RTO 2 giờ, RPO 15 phút.
- Kho: RTO 2 giờ, RPO 15 phút.
- AP/AR: RTO 4 giờ, RPO 15 phút.
- GL: RTO 8 giờ, RPO 1 giờ.
- Dashboard: RTO 8 giờ, RPO 4 giờ.

Một cuộc diễn tập có timeline:
- Dịch vụ bị gián đoạn: 10:00.
- Monitoring phát hiện: 10:04.
- Tuyên bố DR: 10:20.
- Database available: 11:00.
- ERP login available: 11:20.
- Middleware và queue available: 11:45.
- Đối soát dữ liệu hoàn tất: 12:10.
- Process owner xác nhận giao dịch ưu tiên: 12:30.
- Điểm dữ liệu nhất quán gần nhất: 09:50.

Kết quả kiểm tra:
- Đơn hàng và kho có thể chạy giao dịch thử sau 12:30.
- AP/AR có thể tra cứu nhưng payment integration chưa xác nhận.
- GL có thể xem nhưng chưa hoàn tất đối chiếu subledger.
- Dashboard hiển thị data-as-of 09:50.
- Một message payment gửi trước sự cố chưa rõ ngân hàng đã thực hiện hay chưa.
- Không có bằng chứng failback trong cuộc diễn tập.

**Yêu cầu:**

1. Tính technical recovery time, business RTO và actual RPO.
2. Đánh giá từng dịch vụ đạt/chưa đạt so với mục tiêu.
3. Xác định vì sao AP/AR và GL chưa thể kết luận đã phục hồi đầy đủ.
4. Nêu cách xử lý payment message chưa rõ trạng thái.
5. Phân biệt kết quả failover với failback.
6. Đề xuất bằng chứng cần bổ sung.
7. Đề xuất điều kiện mở lại từng dịch vụ.
8. Xác định rủi ro còn mở và owner xử lý.

### Tự đối chiếu

- Technical recovery tới ERP login: 11:20 − 10:00 = 1 giờ 20 phút.
- Business service recovery: 12:30 − 10:00 = 2 giờ 30 phút.
- Actual RPO: 10:00 − 09:50 = 10 phút.

Đơn hàng và kho:
- RTO 2 giờ, business recovery 2 giờ 30 phút: chưa đạt.
- RPO 15 phút, actual 10 phút: đạt về điểm phục hồi dữ liệu, với điều kiện dữ liệu nhất quán đã được chứng minh.

AP/AR:
- RTO mục tiêu 4 giờ chưa thể kết luận chỉ từ khả năng tra cứu; payment integration và trạng thái giao dịch chưa rõ.
- RPO có điểm phục hồi 10 phút nhưng cần xác minh open item, payment và bank status.

GL:
- RTO mục tiêu 8 giờ chưa thể kết luận vì subledger chưa đối soát và process owner chưa xác nhận.
- RPO mục tiêu 1 giờ; actual 10 phút đạt về thời gian, nhưng vẫn cần chứng minh tính nhất quán giữa subledger và GL.

Dashboard:
- RTO mục tiêu 8 giờ; dashboard đã hiển thị sau khi hệ thống phục hồi, nhưng phải đo mốc dashboard được người dùng xác nhận sẵn sàng.
- RPO mục tiêu 4 giờ; data-as-of 09:50 so với sự cố 10:00 là 10 phút, đạt về freshness nếu dữ liệu được đối soát và hiển thị rõ timestamp.

Payment chưa rõ trạng thái:
1. Không gửi lại lệnh ngay.
2. Tra cứu theo payment reference/business key ở ngân hàng hoặc simulator.
3. Đối chiếu statement và trạng thái beneficiary/amount.
4. Liên kết kết quả với request gốc.
5. Chỉ retry khi có bằng chứng chưa thực hiện và được policy cho phép.
6. Ghi audit, owner và quyết định.

Failover đã chuyển dịch vụ sang môi trường dự phòng. Failback chưa được chứng minh vì chưa có diễn tập đồng bộ dữ liệu và chuyển về site chính.

Bằng chứng bổ sung:
- Timeline có timestamp đồng bộ.
- Recovery point và transaction log.
- ERP transaction read-back.
- Queue/message ledger.
- Bank status/statement.
- AP/AR open item theo đối tác.
- Subledger–GL reconciliation.
- Dashboard data-as-of và nguồn.
- Role/identity/audit.
- Process owner acceptance.
- Failback plan và kết quả nếu thuộc scope.

Điều kiện mở dịch vụ:
- Đơn hàng/kho: giao dịch ưu tiên, stock ledger và queue khớp; không có duplicate.
- AP/AR: open item khớp; payment status rõ; không phát hành lại lệnh chưa xác định.
- GL: journal/subledger khớp; kỳ và audit đúng.
- Dashboard: timestamp rõ; người dùng hiểu dữ liệu có thể chưa cập nhật sau 09:50.

## 19. Checklist nghiệm thu RTO/RPO

1. **BIA:** mục tiêu được suy ra từ tác động nghiệp vụ và có owner phê duyệt?
2. **Definitions:** RTO, RPO, MTD/MAO và WRT được định nghĩa thống nhất?
3. **Measurement:** mốc bắt đầu/kết thúc và timezone được ghi?
4. **Service scope:** đo theo dịch vụ nghiệp vụ, không chỉ server?
5. **Dependencies:** identity, network, database, middleware, đối tác và file store được tính?
6. **Backup:** backup có retention, integrity và restore test?
7. **Replication:** lag, consistency và failure domain được kiểm tra?
8. **Recovery point:** có transaction/log/queue evidence và reconciliation?
9. **Application:** ERP login và giao dịch ưu tiên hoạt động?
10. **Integration:** queue, retry, duplicate và response không xác định được xử lý?
11. **Data:** subledger, GL, inventory và open item khớp theo chiều?
12. **Security:** quyền, key, secret và audit được khôi phục an toàn?
13. **Failover:** chuyển sang DR theo runbook và ngăn split-brain?
14. **Failback:** đồng bộ ngược và quay về site chính được kiểm chứng?
15. **Business validation:** process owner xác nhận dịch vụ tối thiểu?
16. **Evidence:** timeline, recovery point, logs, test data và sign-off đầy đủ?
17. **Cyber recovery:** recovery point sạch và backup độc lập được xác minh?
18. **Exceptions:** rủi ro còn lại có owner, hạn và phê duyệt?
19. **Improvement:** sai lệch RTO/RPO có root cause và action plan?
20. **Review cadence:** kiến trúc, volume, dependency và mục tiêu được rà soát sau thay đổi?

## Ghi nhớ

RTO là thời gian tối đa để dịch vụ trở lại mức hoạt động được chấp nhận; RPO là khoảng dữ liệu có thể phải khôi phục lùi tối đa. Hai mục tiêu phải xuất phát từ BIA và được xác định theo dịch vụ nghiệp vụ, không chỉ theo máy chủ. Phải ghi rõ mốc bắt đầu/kết thúc, tính cả dependency, xác minh điểm dữ liệu nhất quán và thời gian phục hồi công việc. Backup, snapshot và replication có vai trò khác nhau; replication không thay thế bản backup độc lập. Sau failover cần kiểm tra queue, giao dịch chưa rõ trạng thái, số dư và quyền; failback phải được kiểm chứng riêng. Chỉ kết luận đạt khi thời gian thực tế, recovery point, tính nhất quán dữ liệu và khả năng tiếp tục nghiệp vụ đều có bằng chứng.
