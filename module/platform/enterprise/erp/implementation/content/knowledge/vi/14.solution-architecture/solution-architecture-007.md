# Chiến lược sao lưu, phục hồi và khôi phục thảm họa

## 1. Vì sao ERP cần chiến lược phục hồi xuyên suốt?

ERP lưu và điều phối những giao dịch cốt lõi của doanh nghiệp: mua hàng, bán hàng, tồn kho, sản xuất, tài chính, công nợ, nhân sự và báo cáo. Khi hệ thống ngừng hoạt động hoặc dữ liệu bị mất, ảnh hưởng không chỉ nằm ở máy chủ hay cơ sở dữ liệu. Đơn hàng có thể không được xác nhận, kho không thể xuất hàng, hóa đơn không được phát hành, thanh toán bị treo và số dư kế toán không còn đối chiếu được.

Trong dịch vụ **ERP_IMPLEMENTATION**, chiến lược sao lưu và phục hồi phải được thiết kế cùng kiến trúc giải pháp, tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, cutover và hỗ trợ vận hành. Mục tiêu là xác định **dịch vụ nào phải khôi phục trước, dữ liệu có thể mất tối đa bao nhiêu, hệ thống phải hoạt động trở lại trong bao lâu, và ai xác nhận kết quả đã an toàn để mở nghiệp vụ**.

Ba năng lực cần phân biệt:

- **Sao lưu (backup):** tạo bản dữ liệu hoặc cấu hình có thể dùng để phục hồi về một thời điểm/phiên bản xác định.
- **Phục hồi (restore/recovery):** đưa dữ liệu, ứng dụng và phụ thuộc về trạng thái hoạt động nhất quán sau lỗi.
- **Khôi phục thảm họa (disaster recovery – DR):** tổ chức con người, quy trình, hạ tầng và dữ liệu để duy trì hoặc khôi phục dịch vụ khi một sự cố lớn làm mất khả năng vận hành tại địa điểm/hệ thống chính.

Một bản backup thành công chưa chứng minh ERP có thể khôi phục. Một cụm máy chủ dự phòng chưa chứng minh doanh nghiệp có bản sao dữ liệu sạch. Một site DR được dựng lên nhưng thiếu khóa mã hóa, cấu hình tích hợp hoặc người có quyền vận hành vẫn không thể đưa ERP trở lại phục vụ nghiệp vụ.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt backup, restore, high availability (HA), replication và DR.
2. Xác định **RPO** và **RTO** theo mức trọng yếu của quy trình và dữ liệu ERP.
3. Lựa chọn phương pháp sao lưu, retention, bản sao ngoài site và bảo vệ chống ransomware.
4. Thiết kế thứ tự khôi phục cơ sở dữ liệu, ứng dụng, tích hợp, danh tính, khóa và dịch vụ phụ thuộc.
5. Viết runbook, tổ chức diễn tập restore/DR và nghiệm thu bằng bằng chứng.

## 2. Phân biệt backup, restore, HA, replication và DR

| Khái niệm | Mục tiêu | Câu hỏi cần trả lời | Giới hạn |
|---|---|---|---|
| **Backup** | Giữ bản sao dữ liệu/cấu hình ở các thời điểm xác định | Có bản sao nào, lưu ở đâu, giữ bao lâu, có bất biến không? | Bản sao có thể lỗi, thiếu dữ liệu hoặc không khôi phục được nếu chưa thử |
| **Restore** | Đọc bản sao và đưa dữ liệu trở lại môi trường đích | Khôi phục đúng phiên bản, thời điểm và tính nhất quán thế nào? | Có thể cần dựng lại hạ tầng, cấu hình và kiểm tra nghiệp vụ |
| **Replication** | Sao chép thay đổi từ hệ thống chính sang hệ thống khác | Độ trễ sao chép là bao nhiêu, dữ liệu nào được đồng bộ? | Lỗi logic, xóa nhầm hoặc ransomware có thể được sao chép sang đích |
| **High availability (HA)** | Giảm thời gian gián đoạn do lỗi thành phần đơn lẻ | Khi một node/dịch vụ lỗi, thành phần nào tiếp quản? | Không tự bảo vệ khỏi xóa dữ liệu, lỗi ứng dụng hoặc sự cố toàn vùng |
| **Disaster recovery (DR)** | Khôi phục dịch vụ sau sự cố diện rộng hoặc mất site chính | Chuyển sang site/region khác ra sao, ai ra quyết định? | Cần dữ liệu, hạ tầng, quyền, tích hợp, nhân lực và diễn tập thực tế |
| **Business continuity (BC)** | Duy trì hoạt động kinh doanh ở mức chấp nhận được trong khủng hoảng | Quy trình nào vẫn chạy, dùng phương án tạm nào? | Không chỉ là bài toán công nghệ; cần cả con người và quy trình nghiệp vụ |

### 2.1. HA không thay thế backup

HA có thể chuyển dịch vụ sang node khác khi máy chủ hoặc kết nối gặp lỗi. Nhưng nếu người dùng xóa nhầm một nhóm đơn hàng, một tiến trình ghi sai dữ liệu hoặc mã độc mã hóa dữ liệu, lỗi có thể lan đến node dự phòng. Backup có điểm phục hồi trước sự cố giúp quay về trạng thái cũ; HA chủ yếu giúp giảm thời gian gián đoạn do một số loại lỗi.

### 2.2. Replication không phải bản sao độc lập

Replication đồng bộ thay đổi thường xuyên, có thể hỗ trợ RPO thấp. Tuy nhiên, xóa nhầm, ghi đè sai, dữ liệu hỏng logic hoặc ransomware có thể được đồng bộ sang site dự phòng. Cần kết hợp replication với **backup có lịch sử phiên bản, quyền tách biệt và khả năng chống sửa/xóa**.

### 2.3. DR không đồng nghĩa có một máy chủ dự phòng

DR bao gồm ít nhất:

- Hạ tầng và năng lực chạy ứng dụng ở vị trí phục hồi.
- Bản dữ liệu và cấu hình phù hợp với thời điểm cần khôi phục.
- Danh tính, DNS, mạng, firewall, chứng thư, khóa mã hóa và bí mật tích hợp.
- Các kết nối ngân hàng, thuế, CRM, WMS, EDI, nhà cung cấp và người dùng.
- Quy trình quyết định chuyển site, kiểm tra dữ liệu và cho phép nghiệp vụ chạy lại.
- Đội vận hành, đối tác, key user, thông tin liên lạc và thẩm quyền phê duyệt.

## 3. RPO, RTO và mức độ gián đoạn chấp nhận được

Hai chỉ tiêu nền tảng của chiến lược phục hồi:

- **Recovery Point Objective (RPO):** lượng dữ liệu tối đa doanh nghiệp chấp nhận có thể mất, thường biểu diễn bằng khoảng thời gian giữa điểm dữ liệu phục hồi được và thời điểm sự cố.
- **Recovery Time Objective (RTO):** thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động đã định nghĩa sau khi sự cố bắt đầu.

RPO/RTO phải được xác định theo **dịch vụ và quy trình**, không mặc định một con số cho toàn bộ ERP. Kho dữ liệu báo cáo có thể chấp nhận RPO dài hơn hệ thống ghi nhận đơn hàng hoặc thanh toán. Một quy trình có thể mở lại ở chế độ chỉ đọc trước khi được phép ghi giao dịch mới.

### 3.1. Phân biệt RPO, RTO và các khái niệm liên quan

| Chỉ tiêu | Ý nghĩa | Ví dụ |
|---|---|---|
| **RPO** | Mốc dữ liệu gần nhất có thể phục hồi mà doanh nghiệp chấp nhận | RPO 15 phút: mục tiêu mất tối đa khoảng 15 phút giao dịch dữ liệu trong kịch bản đã xác định |
| **RTO** | Thời gian từ lúc sự cố đến lúc dịch vụ đạt mức phục vụ đã định nghĩa | RTO 4 giờ: mục tiêu khôi phục dịch vụ trong vòng 4 giờ |
| **Maximum Tolerable Period of Disruption (MTPD)** | Thời gian gián đoạn tối đa mà hoạt động có thể chịu trước khi hậu quả vượt ngưỡng chấp nhận | Nếu quy trình xuất hàng không thể dừng quá 8 giờ, RTO cần nhỏ hơn giới hạn này |
| **Work Recovery Time (WRT)** | Thời gian cần để xử lý tồn đọng và đưa quy trình về nhịp bình thường sau khi hệ thống đã hoạt động | Có thể mất thêm 2 giờ để đối soát giao dịch nhập tạm trong thời gian gián đoạn |
| **Service restoration target** | Mức dịch vụ cụ thể cần đạt để coi là phục hồi | Cho phép tra cứu trước; sau đó mới mở tạo đơn, xuất kho và hạch toán |

RTO không nên chỉ đo đến lúc máy chủ khởi động. Phải xác định **điểm kết thúc**: ứng dụng đăng nhập được, dữ liệu đã kiểm tra, tích hợp trọng yếu hoạt động và chủ nghiệp vụ cho phép xử lý giao dịch hay chưa. Nếu RTO chỉ tính đến khi database online, chỉ tiêu có thể tạo cảm giác đạt nhưng doanh nghiệp vẫn chưa thể vận hành.

### 3.2. Cách xác định mục tiêu

1. Liệt kê quy trình và dịch vụ ERP theo phạm vi go-live.
2. Đánh giá tác động gián đoạn theo thời gian: 30 phút, 2 giờ, 8 giờ, 1 ngày và dài hơn nếu cần.
3. Xác định giao dịch/dữ liệu có thể tái tạo, đối soát hoặc không thể tái tạo.
4. Xác định yêu cầu từ khách hàng, hợp đồng, kiểm soát, quy định và lịch hoạt động.
5. Đặt RPO/RTO mục tiêu theo từng tier dịch vụ.
6. Kiểm tra kiến trúc, chi phí và khả năng kỹ thuật có đáp ứng mục tiêu không.
7. Phê duyệt phần rủi ro còn lại và phương án kinh doanh khi không đạt mục tiêu.

Không chọn RPO 0 hoặc RTO vài phút chỉ vì nghe có vẻ tốt. Mục tiêu càng thấp thường đòi hỏi replication, hạ tầng dự phòng, mạng, vận hành và kiểm thử phức tạp hơn; phải chứng minh lợi ích so với chi phí.

### 3.3. Ma trận tier dịch vụ ERP minh họa

Các con số dưới đây là **mục tiêu ví dụ** để minh họa cách phân tầng; doanh nghiệp cần xác nhận bằng BIA, chính sách, hợp đồng và kiến trúc thực tế.

| Tier | Dịch vụ/quy trình | RPO mục tiêu | RTO mục tiêu | Cách vận hành khi phục hồi |
|---|---|---:|---:|---|
| **Tier 1 – Tối trọng yếu** | Ghi nhận đơn bán, xuất/nhập kho, thanh toán, sổ giao dịch tài chính đang hoạt động | 15 phút | 4 giờ | Ưu tiên phục hồi, kiểm tra giao dịch và đối soát trước khi mở ghi |
| **Tier 2 – Quan trọng** | Mua hàng, lập hóa đơn, AR/AP, tích hợp CRM/WMS không ở đường giao dịch khẩn cấp | 1 giờ | 8 giờ | Có thể mở theo từng nhóm chức năng sau khi xác nhận dữ liệu |
| **Tier 3 – Hỗ trợ** | Báo cáo quản trị, BI, kho dữ liệu phân tích, portal nội bộ không thiết yếu | 24 giờ | 2 ngày | Có thể phục hồi sau luồng giao dịch chính |
| **Tier 4 – Lưu trữ/tham chiếu** | Kho tài liệu lịch sử, bản xuất báo cáo cũ, dữ liệu tham chiếu ít truy cập | 24–72 giờ hoặc theo chính sách | 3–5 ngày hoặc theo nhu cầu | Ưu tiên tính toàn vẹn và khả năng truy xuất, không cần mở đồng thời với giao dịch |

Không phải mọi phân hệ có thể xếp tier độc lập. Nếu dịch vụ BI là nguồn duy nhất cung cấp danh sách kiểm soát xuất kho trong ngày, nó có thể trở thành phụ thuộc quan trọng hơn dự kiến. Cần đánh giá **luồng nghiệp vụ và phụ thuộc thực tế**, không chỉ tên module.

## 4. Kiểm kê tài sản cần sao lưu trong một ERP

Sao lưu mỗi cơ sở dữ liệu có thể không đủ. ERP thường bao gồm nhiều thành phần có quan hệ chặt chẽ.

| Nhóm tài sản | Ví dụ | Lưu ý phục hồi |
|---|---|---|
| **Cơ sở dữ liệu giao dịch** | Đơn hàng, phiếu kho, hóa đơn, công nợ, GL, master data | Backup nhất quán, log giao dịch, điểm khôi phục và kiểm tra toàn vẹn |
| **Tệp đính kèm và kho tài liệu** | Hợp đồng, hóa đơn scan, ảnh POD, tài liệu kỹ thuật | Phải giữ liên kết ID với record trong database; kiểm tra snapshot đồng bộ |
| **Mã nguồn và extension** | Tùy biến, module bổ sung, integration code | Quản lý version, artifact đã build, dependency và cấu hình triển khai |
| **Cấu hình ứng dụng** | Workflow, form, role, report, tham số hệ thống | Export cấu hình, ghi phiên bản và môi trường; kiểm thử tái triển khai |
| **Tích hợp và middleware** | API gateway, message broker, ETL, scheduler, mapping | Lưu cấu hình, trạng thái hàng đợi cần thiết, credential và quy trình replay an toàn |
| **Danh tính và quyền** | Identity provider, service account, role mapping, MFA policy | Có cách khôi phục tài khoản đặc quyền, khóa truy cập và quyền tối thiểu |
| **Khóa và chứng thư** | KMS/HSM key, certificate, secrets, signing key | Sao lưu theo quy trình riêng, kiểm soát truy cập và khả năng sử dụng sau DR |
| **Hạ tầng** | Network, DNS, firewall, load balancer, storage, VM/container manifests | Infrastructure as Code, cấu hình mạng và phụ thuộc vùng |
| **Báo cáo và dữ liệu phân tích** | Semantic model, data warehouse, ETL schedule, dashboard | Xác định dữ liệu nào có thể tái tạo từ nguồn và dữ liệu nào cần backup |
| **Nhật ký kiểm toán** | Audit trail, security log, integration log | Retention và bảo vệ chống sửa/xóa theo chính sách |

### 4.1. Đồng bộ database với tệp đính kèm

Giả sử database ghi nhận một hóa đơn và tham chiếu tới file scan trong object storage. Nếu backup database ở 23:00 nhưng snapshot tệp ở 22:00, khi phục hồi có thể tồn tại record hóa đơn mà file chưa được sao lưu. Ngược lại, file có thể còn nhưng record tham chiếu không tồn tại.

Cần chọn cách tạo **consistent recovery point**: snapshot đồng bộ, cơ chế versioning có timestamp, transaction boundary, hoặc quy trình reconciliation để xác định tệp thuộc tập dữ liệu phục hồi. Tiêu chí nghiệm thu phải thử cả record và file đính kèm, không chỉ đăng nhập ứng dụng.

### 4.2. Cấu hình và bí mật không nên nằm chung một bản xuất tùy tiện

File cấu hình có thể chứa endpoint, token, mật khẩu hoặc khóa. Cần phân loại:

- Cấu hình thông thường có thể lưu trong repository có kiểm soát.
- Secrets và private key phải lưu trong secret manager/KMS/HSM hoặc kho bảo vệ riêng.
- Backup key phải có kiểm soát độc lập và người được ủy quyền phục hồi.
- Không đưa bí mật vào log, file cấu hình xuất cho người không có quyền hoặc tài liệu runbook phổ thông.

Một bản backup được mã hóa nhưng khóa giải mã bị mất cũng không có giá trị phục hồi. Ngược lại, nếu khóa bị lộ cùng bản backup, dữ liệu có thể bị truy cập trái phép.

## 5. Phương pháp sao lưu dữ liệu

### 5.1. Full backup

Sao lưu toàn bộ phạm vi dữ liệu được chọn tại thời điểm thực hiện.

**Ưu điểm:** dễ hiểu, là điểm nền cho các phương pháp backup khác, có thể đơn giản hóa một số quy trình phục hồi.

**Hạn chế:** tốn dung lượng và thời gian hơn khi dữ liệu lớn; cửa sổ backup có thể ảnh hưởng hiệu năng nếu không thiết kế đúng.

### 5.2. Incremental backup

Chỉ lưu các thay đổi kể từ lần backup gần nhất (full hoặc incremental, tùy công cụ).

**Ưu điểm:** thường giảm lượng dữ liệu mỗi lần chạy và thời gian backup.

**Hạn chế:** phục hồi có thể cần full backup cùng toàn bộ chuỗi incremental liên quan; mất một mắt xích có thể làm hỏng khả năng khôi phục.

### 5.3. Differential backup

Lưu thay đổi kể từ lần full backup gần nhất.

**Ưu điểm:** phục hồi thường cần full backup và bản differential gần nhất; ít mắt xích hơn chuỗi incremental dài.

**Hạn chế:** lượng dữ liệu differential có thể tăng dần đến lần full tiếp theo.

### 5.4. Transaction log backup / point-in-time recovery

Với cơ sở dữ liệu hỗ trợ, sao lưu log giao dịch định kỳ cho phép phục hồi đến một thời điểm gần trước sự cố, nếu chuỗi log và full/differential backup còn đầy đủ, hợp lệ.

Phải kiểm tra:

- Database engine và recovery mode có hỗ trợ cơ chế đó không.
- Tần suất backup log có đáp ứng RPO không.
- Chuỗi log có liên tục, không bị thiếu hoặc bị ghi đè không.
- Có thể phục hồi tới timestamp hoặc transaction marker cần thiết không.
- Tốc độ replay log có nằm trong RTO không.

Không áp dụng thuật ngữ point-in-time recovery cho mọi loại dữ liệu. Một object store, file share hoặc SaaS ERP có thể dùng versioning, snapshot hoặc export theo cách khác.

### 5.5. Snapshot và backup ứng dụng nhất quán

Snapshot lưu trạng thái volume, máy ảo hoặc dịch vụ lưu trữ tại một thời điểm. Snapshot nhanh nhưng cần kiểm tra tính nhất quán:

- **Crash-consistent:** tương tự trạng thái sau khi máy bị tắt đột ngột; ứng dụng có thể cần recovery khi mở lại.
- **Application-consistent:** ứng dụng/database được đưa vào trạng thái nhất quán theo cơ chế hỗ trợ trước khi snapshot.

Snapshot trên cùng storage hoặc cùng tài khoản quản trị không nên được coi là bản backup độc lập nếu sự cố storage, xóa nhầm hoặc tài khoản bị chiếm quyền có thể xóa cả hai.

### 5.6. Sao lưu theo từng lớp

Một chính sách ERP có thể phối hợp:

- Backup database full theo chu kỳ, incremental/differential và log theo mục tiêu RPO.
- Snapshot/versioning cho tệp đính kèm và object storage.
- Export cấu hình, mã nguồn, manifest hạ tầng và tài liệu triển khai.
- Backup metadata của integration, queue và scheduler; xác định message nào được replay.
- Backup audit log và dữ liệu phục vụ kiểm tra theo retention đã duyệt.

Không có lịch “full hằng ngày, incremental mỗi giờ” phù hợp cho mọi hệ thống. Tần suất phải xuất phát từ RPO, khối lượng thay đổi, khả năng công cụ, chi phí lưu trữ, thời gian phục hồi và yêu cầu retention.

## 6. Kiến trúc lưu trữ backup và bảo vệ chống mất bản sao

### 6.1. Nguyên tắc 3-2-1 và mở rộng

Nguyên tắc **3-2-1** thường được dùng như điểm khởi đầu:

- Có ít nhất **3 bản dữ liệu** (bản chính và hai bản sao).
- Lưu trên ít nhất **2 loại phương tiện hoặc miền lưu trữ độc lập**.
- Có ít nhất **1 bản ở ngoài địa điểm chính** (*offsite*).

Một số chương trình mở rộng thành **3-2-1-1-0**: thêm ít nhất một bản offline/immutable và kiểm tra để không còn lỗi backup chưa được xác minh. Đây là mô hình hướng dẫn, không thay thế phân tích rủi ro và chính sách cụ thể.

### 6.2. Immutable và air-gapped backup

- **Immutable backup:** bản sao được bảo vệ khỏi sửa/xóa trong khoảng thời gian khóa đã cấu hình, kể cả khi tài khoản quản trị thông thường bị xâm nhập.
- **Air-gapped/offline copy:** bản sao tách khỏi mạng hoặc tài khoản vận hành thường xuyên, giảm khả năng bị mã độc truy cập đồng thời.

Chỉ gọi một bản backup là immutable khi đã xác minh quyền, retention lock, khả năng chống xóa bởi admin thông thường và quy trình hết hạn. Nếu tài khoản có quyền cao vẫn xóa được hoặc thời gian khóa không đủ, mức bảo vệ thực tế thấp hơn tuyên bố.

### 6.3. Phân tách quyền và miền lỗi

Thiết kế lưu trữ nên giảm khả năng một sự cố ảnh hưởng cả hệ thống chính và bản sao:

- Tài khoản backup riêng, MFA và quyền tối thiểu.
- Tách vai trò tạo backup, quản lý retention và phục hồi.
- Bản ngoài site hoặc tài khoản/cloud subscription khác khi phù hợp.
- Không dùng cùng credential đặc quyền cho production và backup repository.
- Ghi log hoạt động backup/restore và cảnh báo khi có xóa, thay đổi retention hoặc lỗi bất thường.
- Kiểm tra quyền phục hồi khi nhân sự chủ chốt không có mặt.

### 6.4. Mã hóa và vị trí lưu trữ

Backup cần được mã hóa khi truyền và khi lưu theo phân loại dữ liệu. Phải biết:

- Ai quản lý khóa, ai có quyền giải mã và cách thu hồi quyền.
- Khóa được backup/khôi phục như thế nào khi mất site chính.
- Dữ liệu có bị đưa ra ngoài quốc gia/khu vực hoặc nhà cung cấp được phép không.
- Retention có phù hợp nghĩa vụ lưu trữ, hợp đồng và yêu cầu xóa dữ liệu không.
- Bản backup có chứa dữ liệu cá nhân, tài chính, bí mật thương mại hoặc credential nào?

Yêu cầu pháp lý và lưu trữ dữ liệu khác nhau theo quốc gia, ngành và loại dữ liệu. Dự án phải được pháp chế, an toàn thông tin và chủ dữ liệu xác nhận; không suy ra một thời hạn lưu trữ chung cho mọi ERP.

## 7. Thiết kế DR: hot, warm và cold recovery

| Kiểu site/phương án | Mô tả | Thời gian khôi phục tương đối | Chi phí/độ phức tạp | Phù hợp khi |
|---|---|---|---|---|
| **Hot site / active-active** | Hạ tầng và dữ liệu dự phòng gần như sẵn sàng, một số dịch vụ có thể chạy đồng thời | Thấp nhất nếu thiết kế và chuyển đổi hoạt động đúng | Cao; cần đồng bộ, fencing, định tuyến, dữ liệu và vận hành phức tạp | Dịch vụ có RTO/RPO rất thấp và ngân sách phù hợp |
| **Warm site** | Có sẵn phần lớn hạ tầng và bản sao dữ liệu, cần kích hoạt/mở rộng một số thành phần | Trung bình | Trung bình đến cao | Cần phục hồi trong vài giờ và chấp nhận quy trình kích hoạt |
| **Cold site** | Có địa điểm/tài nguyên dự phòng nhưng phần lớn phải dựng hoặc khôi phục khi sự cố | Cao hơn | Thường thấp hơn chi phí duy trì thường xuyên, nhưng cần thời gian dựng | Dịch vụ ít trọng yếu, RTO dài hơn và có thể dùng phương án thủ công |
| **Restore from backup** | Dựng môi trường đích và phục hồi từ bản sao đã lưu | Phụ thuộc dung lượng, băng thông, chuỗi backup và kiểm tra | Có thể thấp hơn vận hành site nóng nhưng RTO biến động | Phạm vi phục hồi, lỗi dữ liệu hoặc sự cố không cần failover tức thời |

Không phải mọi hệ thống cần active-active. Với ERP, việc ghi đồng thời hai site có thể tạo rủi ro split-brain, xung đột sequence, giao dịch trùng hoặc dữ liệu lệch nếu kiến trúc không hỗ trợ. Phải kiểm tra cơ chế **single-writer/fencing**, thứ tự commit và khả năng failback.

### 7.1. DR theo vùng và DR theo thành phần

Một site DR có thể bảo vệ khỏi mất trung tâm dữ liệu nhưng không tự bảo vệ khỏi:

- Lỗi logic hoặc cập nhật ứng dụng gây hỏng dữ liệu.
- Sai cấu hình hoặc xóa nhầm được triển khai đồng thời ở cả hai vùng.
- Chiếm quyền tài khoản quản trị chung.
- Sự cố nhà cung cấp cloud hoặc dịch vụ SaaS dùng chung.
- Mất khóa mã hóa, DNS, identity provider hoặc kết nối mạng.

Do đó, kiến trúc phải kết hợp **backup độc lập, DR site, HA tại mỗi site, bảo vệ danh tính và quy trình phục hồi sạch** theo loại sự cố.

## 8. Thiết kế chiến lược theo kiến trúc ERP

### 8.1. ERP on-premises

Doanh nghiệp thường chịu trách nhiệm trực tiếp hoặc cùng đối tác về:

- Database backup, transaction log, kiểm tra restore.
- Máy chủ ứng dụng, file server, report server và middleware.
- Storage, mạng, firewall, DNS, load balancer, backup repository.
- Hệ điều hành, database engine, license, patch và cấu hình.
- Hạ tầng DR và đường truyền đến site dự phòng.

Phải xác định RACI giữa đội nội bộ, nhà cung cấp ERP, đơn vị hosting, nhà cung cấp database và đội an toàn thông tin. Hợp đồng hỗ trợ cần nêu thời gian phản hồi và trách nhiệm thực hiện phục hồi.

### 8.2. ERP cloud/SaaS

Với SaaS, nhà cung cấp có thể chịu trách nhiệm backup nền tảng và khả năng phục hồi dịch vụ theo hợp đồng. Nhưng doanh nghiệp vẫn phải xác minh:

- SLA và cam kết RPO/RTO của nhà cung cấp áp dụng cho **dịch vụ nào**.
- Khả năng export dữ liệu, tệp đính kèm, audit history, cấu hình và metadata.
- Khả năng khôi phục một pháp nhân, một bảng dữ liệu hoặc một tenant riêng lẻ.
- Thời gian nhà cung cấp thực hiện restore và ai có quyền yêu cầu.
- Chính sách retention, vùng lưu trữ, mã hóa, khóa và xóa dữ liệu.
- Backup của integration platform, middleware, extension và dữ liệu ngoài SaaS.
- Phương án thoát nhà cung cấp hoặc chuyển sang hệ thống khác.

**Không mặc định “SaaS đã backup tất cả”** hoặc doanh nghiệp có thể tự tải bản backup đầy đủ bất kỳ lúc nào. Phải đọc hợp đồng, tài liệu dịch vụ, giới hạn API/export và xác nhận trách nhiệm chia sẻ.

### 8.3. ERP hybrid và tích hợp nhiều hệ thống

Trong kiến trúc hybrid, ERP có thể chạy cloud nhưng kết nối WMS tại nhà máy, ngân hàng, CRM, hệ thống hóa đơn và kho tài liệu tại chỗ. DR phải kiểm tra toàn chuỗi:

1. ERP có hoạt động nhưng VPN/site-to-site bị lỗi thì người dùng và hệ thống nào còn truy cập được?
2. Message đã gửi đi nhưng chưa nhận ACK được xử lý thế nào khi chuyển site?
3. Scheduler/batch có chạy lại và tạo trùng giao dịch không?
4. Tệp đính kèm, certificate, private key và service account có sẵn ở site DR không?
5. Hệ thống ngoài ERP có biết endpoint mới và tin cậy certificate sau failover không?

Không chỉ backup cấu hình interface; cần có **quy trình đối soát và replay an toàn** cho message đang xử lý.

## 9. Thứ tự phục hồi theo phụ thuộc

ERP có nhiều thành phần phụ thuộc lẫn nhau. Phục hồi database trước khi danh tính hoặc khóa sẵn sàng có thể làm kéo dài RTO; mở giao dịch trước khi queue được đối soát có thể tạo trùng hoặc mất message.

### 9.1. Sơ đồ phụ thuộc tham khảo

~~~mermaid
flowchart TD
  A["Quyết định DR / cô lập sự cố"] --> B["Nhân sự, quyền đặc quyền, MFA"]
  B --> C["Mạng, DNS, firewall, định tuyến"]
  C --> D["KMS/HSM, certificate, secrets"]
  D --> E["Storage và dữ liệu backup"]
  E --> F["Database + transaction logs"]
  F --> G["Tệp đính kèm và liên kết dữ liệu"]
  G --> H["Ứng dụng ERP và cấu hình"]
  H --> I["Middleware, API, queue, scheduler"]
  I --> J["Kiểm tra tích hợp và đối soát"]
  J --> K["Xác nhận nghiệp vụ, mở ghi giao dịch"]
  K --> L["Giám sát tăng cường và BAU"]
~~~

Thứ tự thực tế có thể khác theo nền tảng. Ví dụ, một số dịch vụ identity và KMS là cloud-managed và cần hoạt động trước khi khôi phục; một số thành phần mạng phải được chuẩn bị song song. Sơ đồ là **mối phụ thuộc cần xác nhận**, không phải thứ tự lệnh kỹ thuật áp dụng cho mọi nhà cung cấp.

### 9.2. Phân lớp phục hồi

| Lớp | Hạng mục | Kiểm tra trước khi chuyển lớp |
|---|---|---|
| **0. Điều phối và an toàn** | Incident commander, liên lạc, phân quyền khẩn cấp, cô lập hệ thống bị xâm nhập | Có sự cố được xác nhận, người ra quyết định, phạm vi ảnh hưởng và bằng chứng lưu giữ |
| **1. Hạ tầng nền** | Mạng, DNS, storage, compute, KMS/HSM, identity | Có quyền truy cập an toàn, khóa và certificate dùng được |
| **2. Dữ liệu** | Database, log, file/object store, backup catalog | Restore đến điểm được chọn; consistency và checksum/validation đạt |
| **3. Ứng dụng** | ERP application, extension, config, report service | Phiên bản và cấu hình khớp dữ liệu; đăng nhập và tác vụ kiểm tra được |
| **4. Tích hợp** | API, queue, EDI, bank, CRM, WMS, tax, scheduler | Message in-flight được phân loại; retry không tạo trùng; endpoint đã cập nhật |
| **5. Nghiệp vụ** | Mua, bán, kho, kế toán, báo cáo | Key user chạy giao dịch mẫu và đối soát số dư/stock |
| **6. Vận hành ổn định** | Monitoring, support, backlog, báo cáo sự cố | KPI đạt, ticket có owner, đội BAU tiếp nhận |

## 10. Ví dụ định lượng RPO/RTO và lựa chọn phương án

Giả sử một doanh nghiệp thương mại vận hành ERP trong giờ làm việc **07:00–22:00**, có đơn hàng, kho, công nợ và kế toán. Sau BIA, Ban chỉ đạo phê duyệt mục tiêu học tập sau:

- ERP giao dịch trọng yếu: **RPO 15 phút, RTO 4 giờ**.
- Báo cáo phân tích: **RPO 24 giờ, RTO 2 ngày**.
- Không được mất các giao dịch đã xác nhận trước điểm phục hồi; giao dịch chưa xác nhận phải được đối soát với hệ thống nguồn.

### 10.1. Kiểm tra backup cadence

Giả sử database tạo full backup hằng đêm và backup transaction log mỗi **10 phút**. Nếu chuỗi log liên tục và điểm phục hồi gần nhất hợp lệ là 14:40, sự cố bắt đầu lúc 14:52, thì khoảng dữ liệu chưa được bao phủ có thể là **12 phút**. Mục tiêu RPO 15 phút có thể đạt trong tình huống này, nhưng chỉ khi:

- Full backup nền còn hợp lệ và toàn bộ log từ điểm nền đến 14:40 không bị thiếu.
- Có thể khôi phục log đến đúng điểm cần thiết.
- Dữ liệu tệp đính kèm và message tích hợp được đồng bộ/đối soát tương ứng.
- Thời gian phát hiện, quyết định, restore và validation vẫn nằm trong RTO.

Backup log mỗi 10 phút **không tự bảo đảm RPO 10 phút** nếu job thất bại, log chain đứt hoặc backup repository không truy cập được. Cần cảnh báo theo **độ tuổi điểm phục hồi gần nhất thành công**, không chỉ theo trạng thái job cuối.

### 10.2. Phân rã RTO 4 giờ

Một kế hoạch phục hồi có thể phân bổ thời gian mục tiêu:

| Hoạt động | Ngân sách thời gian minh họa |
|---|---:|
| Phát hiện, đánh giá và quyết định kích hoạt DR | 20 phút |
| Chuẩn bị mạng, identity, khóa và hạ tầng | 35 phút |
| Restore database/log và tệp liên quan | 90 phút |
| Khởi động ERP, middleware và tích hợp trọng yếu | 35 phút |
| Kiểm tra dữ liệu, chạy giao dịch mẫu và đối soát | 40 phút |
| Người có thẩm quyền cho phép mở nghiệp vụ | 20 phút |
| **Tổng** | **240 phút = 4 giờ** |

Đây là ngân sách kế hoạch, không phải số đo. Nếu diễn tập thực tế mất 5 giờ, RTO 4 giờ chưa đạt dù từng nhóm công việc có vẻ gần mục tiêu. Phải điều chỉnh kiến trúc, quy trình, nguồn lực hoặc mục tiêu được phê duyệt.

### 10.3. Dung lượng và thời gian truyền dữ liệu

Giả sử cần khôi phục **2 TB** dữ liệu qua đường truyền hiệu dụng **500 Mbps**. Bỏ qua overhead, thời gian lý thuyết tối thiểu:

\[
\text{Thời gian} =
\frac{2 \times 10^{12}\ \text{byte}\times8}
{500\times10^6\ \text{bit/giây}}
=32.000\ \text{giây}\approx8{,}9\ \text{giờ}.
\]

Chỉ riêng truyền 2 TB đã vượt RTO 4 giờ. Thực tế còn overhead, giải mã, giải nén, restore database, replay log và kiểm tra. Do đó, nếu cần RTO 4 giờ, có thể phải dùng replication, dữ liệu được dựng sẵn tại site DR, đường truyền lớn hơn hoặc phân tầng dữ liệu. Không thể giải quyết bằng cách viết một runbook nhanh hơn nếu giới hạn vật lý không đáp ứng.

## 11. Runbook phục hồi từ sự cố

Runbook phải có thể thực hiện bởi đội trực được phân công, ngay cả khi người thiết kế ban đầu không có mặt. Nó cần chứa:

- Điều kiện kích hoạt và mức độ sự cố.
- Người có quyền tuyên bố DR, người điều phối và kênh liên lạc thay thế.
- Tài sản, thứ tự, endpoint, dependency và phiên bản cấu hình.
- Thông tin truy cập được bảo vệ theo quy trình; không ghi mật khẩu/secret dạng rõ trong tài liệu.
- Bản backup/restore point cần dùng, cách xác minh tính hợp lệ và người phê duyệt chọn điểm.
- Lệnh hoặc quy trình thực hiện theo nền tảng, đầu ra mong đợi và bước kiểm tra.
- Tiêu chí dừng, quay lại, forward-fix hoặc chuyển sang phương án nghiệp vụ thủ công.
- Bằng chứng thực hiện, timestamp, người làm, kết quả và ngoại lệ.

### 11.1. Quy trình phản ứng tổng quát

1. **Phát hiện và phân loại:** xác định lỗi thành phần, lỗi dữ liệu, ransomware, mất site hay sự cố nhà cung cấp.
2. **Cô lập và bảo toàn bằng chứng:** ngăn lan rộng, bảo vệ log, xác định tài khoản và hệ thống bị ảnh hưởng.
3. **Đánh giá phạm vi:** dịch vụ, pháp nhân, dữ liệu, tích hợp và thời điểm có thể bị xâm phạm.
4. **Chọn chiến lược:** failover HA/DR, restore tại site mới, khôi phục sạch hoặc vận hành tạm.
5. **Chọn điểm dữ liệu:** xác minh backup sạch và đủ chuỗi; không chọn điểm mới nhất nếu có thể đã bị xâm nhập.
6. **Khôi phục theo dependency:** danh tính, mạng, khóa, storage, database, file, ERP, middleware.
7. **Xác minh kỹ thuật và nghiệp vụ:** kiểm tra đăng nhập, chứng từ, số dư, tồn, API, batch và audit trail.
8. **Cho phép mở dịch vụ:** người có thẩm quyền quyết định chỉ đọc, mở một phần hay mở đầy đủ.
9. **Theo dõi tăng cường:** đối soát giao dịch, hàng đợi, log, ticket và hiệu năng.
10. **Đóng sự cố và cải tiến:** lưu timeline, root cause, dữ liệu mất/được phục hồi, bài học và hành động khắc phục.

### 11.2. Phân biệt failover, failback và restore

- **Failover:** chuyển dịch vụ từ môi trường chính sang môi trường dự phòng.
- **Failback:** chuyển hoạt động trở lại môi trường chính sau khi môi trường đó được khôi phục và đồng bộ an toàn.
- **Restore:** phục hồi dữ liệu/ứng dụng từ bản sao; có thể xảy ra ở site chính hoặc site DR.

Failback cần kế hoạch riêng: xác định nguồn dữ liệu authoritative, đồng bộ thay đổi phát sinh ở DR, kiểm tra sequence/ID, ngăn hai site cùng ghi và xác nhận cutover ngược. Không tự động chuyển về site chính ngay khi nó bật lại nếu dữ liệu ở DR đang mới hơn.

## 12. Phục hồi sau ransomware hoặc xâm nhập dữ liệu

Sự cố an ninh có yêu cầu khác với lỗi phần cứng thông thường. Mục tiêu không chỉ là khôi phục nhanh mà còn **không đưa mã độc, tài khoản bị xâm nhập hoặc dữ liệu đã bị sửa trở lại môi trường sạch**.

### 12.1. Nguyên tắc xử lý

- Kích hoạt quy trình incident response và DR theo phân quyền.
- Cô lập hệ thống, credential và kết nối nghi bị xâm nhập; phối hợp đội an toàn thông tin/ứng cứu.
- Bảo toàn log, snapshot, thời điểm phát hiện và bằng chứng phục vụ điều tra.
- Xác định khoảng thời gian có thể bị xâm nhập, không chỉ thời điểm phát hiện mã hóa.
- Chọn điểm backup sạch trước khi xâm nhập theo đánh giá chuyên môn.
- Dựng môi trường phục hồi sạch, vá nguyên nhân và đổi credential/secret bị ảnh hưởng.
- Quét và kiểm tra dữ liệu, mã nguồn, extension, scheduler, integration và tài khoản đặc quyền.
- Đối soát giao dịch phát sinh trong khoảng bị gián đoạn trước khi mở ghi.

### 12.2. Vì sao bản sao bất biến quan trọng?

Nếu tài khoản production có quyền xóa cả backup repository, kẻ tấn công chiếm tài khoản đó có thể làm mất cả hệ thống chính và bản sao. Backup immutable/offline, credential tách biệt, MFA và cảnh báo xóa hàng loạt làm giảm khả năng sự cố lan đến mọi bản sao.

Tuy nhiên, immutable không có nghĩa dữ liệu bên trong chắc chắn sạch. Nếu bản sao đã chứa mã độc hoặc dữ liệu bị sửa trước khi khóa, vẫn cần xác định điểm phục hồi sạch, kiểm tra malware và đối soát nghiệp vụ.

### 12.3. Không bật lại tích hợp quá sớm

Sau khi khôi phục ERP, cần xem xét queue và message có thể đã bị sửa, lặp hoặc chứa lệnh chưa hoàn tất. Trước khi mở kết nối ngân hàng, thuế, WMS hoặc CRM:

- Đối soát message đã gửi/đã nhận theo ID.
- Phân loại giao dịch đã commit, chưa commit, chưa rõ kết quả và bị từ chối.
- Replay có idempotency và kiểm tra duplicate.
- Xác nhận endpoint, certificate, secret và tài khoản dịch vụ đã được thay/kiểm tra.
- Cho chủ nghiệp vụ xác nhận các giao dịch tài chính/vật lý nhạy cảm.

## 13. Kiểm thử backup và diễn tập DR

Một chính sách backup chỉ có giá trị khi **restore được kiểm chứng**. Báo cáo job xanh không đủ.

### 13.1. Các cấp độ kiểm thử

| Cấp | Nội dung | Tần suất tham khảo |
|---|---|---|
| **Kiểm tra job và cảnh báo** | Job chạy, dung lượng, tuổi điểm phục hồi, chuỗi log | Liên tục/hằng ngày theo công cụ |
| **Restore mẫu** | Khôi phục database/tệp sang môi trường cô lập và kiểm tra checksum/record | Theo lịch nội bộ, ví dụ hằng tháng hoặc theo mức trọng yếu |
| **Application recovery test** | Dựng ứng dụng, đăng nhập, kiểm tra cấu hình và luồng giao dịch mẫu | Theo mỗi đợt thay đổi lớn hoặc theo kế hoạch |
| **DR technical exercise** | Kích hoạt hạ tầng dự phòng, phục hồi dữ liệu và dịch vụ | Định kỳ theo rủi ro/hợp đồng, ví dụ hằng năm hoặc nửa năm |
| **Business continuity exercise** | Người dùng chạy quy trình thay thế, đối soát và bàn giao | Theo kế hoạch BCP và mức độ trọng yếu |
| **Cyber recovery exercise** | Phục hồi từ bản sao sạch trong môi trường cô lập, xác nhận credential và dữ liệu | Theo chương trình an toàn thông tin và rủi ro |

Tần suất cụ thể phải được phê duyệt theo chính sách, khả năng thay đổi hệ thống và yêu cầu pháp lý/hợp đồng. Không coi ví dụ trên là chuẩn chung cho mọi tổ chức.

### 13.2. Tiêu chí nghiệm thu một lần restore

- Bản backup đúng hệ thống, pháp nhân, phiên bản và thời điểm.
- Chuỗi full/differential/incremental/log đầy đủ theo phương pháp đã chọn.
- Database mở được, integrity check và các kiểm tra kỹ thuật đạt.
- Record, số lượng, giá trị, tệp đính kèm và liên kết được kiểm tra bằng mẫu có chủ đích.
- ERP đăng nhập được với quyền đúng; không dùng tài khoản khẩn cấp vượt quyền ngoài quy trình.
- Giao dịch mẫu mua, bán, kho, AR/AP và GL chạy được trong môi trường phục hồi nếu thuộc phạm vi.
- RPO/RTO đo thực tế và ghi rõ điểm bắt đầu/kết thúc.
- Log và bằng chứng được lưu; lỗi có owner và ngày khắc phục.

### 13.3. Tiêu chí nghiệm thu DR

Ngoài các kiểm tra restore, cần chứng minh:

1. Site/region dự phòng được kích hoạt theo runbook và người có quyền ra quyết định.
2. DNS, mạng, identity, khóa, certificate và endpoint hoạt động.
3. Các hệ thống ngoài ERP kết nối được hoặc có phương án xử lý.
4. Message in-flight được đối soát và không tạo trùng.
5. Key user xác nhận số dư, tồn, chứng từ và quy trình trọng yếu.
6. Thời gian khôi phục thực tế nằm trong RTO đã phê duyệt hoặc có quyết định chấp nhận ngoại lệ.
7. Điểm dữ liệu phục hồi nằm trong RPO; nếu không, lượng giao dịch cần nhập bù được xác định và phê duyệt.
8. Kế hoạch failback/forward-fix được hiểu rõ, có người sở hữu.

## 14. Quản trị vai trò và nhà cung cấp

DR cần phân công trước, không chờ sự cố mới tìm người:

| Vai trò | Trách nhiệm |
|---|---|
| **Incident commander** | Điều phối sự cố, triệu tập nhóm, quản lý timeline và quyết định theo thẩm quyền |
| **IT infrastructure/Cloud** | Hạ tầng, network, storage, compute, DNS, backup repository |
| **Database administrator** | Chọn restore point, phục hồi database/log, kiểm tra integrity |
| **Application owner/ERP partner** | Phiên bản ứng dụng, cấu hình, extension, license và kiểm tra chức năng |
| **Security team** | Cô lập, điều tra, clean recovery, credential, key và audit |
| **Integration owner** | API, queue, scheduler, message reconciliation và replay |
| **Data owner/Finance** | Đối soát master, tồn, AR/AP, GL và giao dịch mở |
| **Process owner/key user** | Kiểm tra nghiệp vụ, chấp nhận mở quy trình và xử lý tồn đọng |
| **Business/Steering authority** | Tuyên bố DR, chấp nhận rủi ro còn lại, quyết định mở/đóng dịch vụ |
| **Nhà cung cấp dịch vụ** | Thực hiện phần trách nhiệm theo hợp đồng, cung cấp thời gian, bằng chứng và hỗ trợ |

Hợp đồng với nhà cung cấp cần xác định:

- RPO/RTO và phạm vi dịch vụ được cam kết.
- Thời gian thông báo sự cố, thời gian phản hồi và kênh escalation.
- Ai khởi tạo yêu cầu restore/DR, ai chịu phí và ai có quyền phê duyệt.
- Cách lấy dữ liệu/export và tệp đính kèm; giới hạn dung lượng/tần suất.
- Retention, vùng lưu trữ, mã hóa, quyền truy cập và thông báo vi phạm.
- Hỗ trợ kiểm thử, cung cấp bằng chứng và quy trình kết thúc hợp đồng.

## 15. Từ yêu cầu đến kiến trúc và nghiệm thu ERP

### 15.1. Deliverable cần có

| Giai đoạn | Deliverable | Nội dung tối thiểu |
|---|---|---|
| **Khảo sát** | Business Impact Analysis (BIA) | Quy trình, thời gian gián đoạn, tác động, MTPD, phụ thuộc |
| **Thiết kế** | Backup/Recovery Strategy | RPO/RTO theo tier, loại backup, retention, offsite/immutable |
| **Kiến trúc** | DR Architecture Diagram | Site chính/dự phòng, database, network, identity, KMS, integrations |
| **Bảo mật** | Backup Access & Key Management Matrix | Role, MFA, key custody, retention lock, audit |
| **Triển khai** | Backup Configuration & Monitoring | Job, lịch, cảnh báo, catalog, repository, capacity |
| **Kiểm thử** | Restore/DR Test Plan & Report | Kịch bản, dữ liệu, thời gian, kết quả, lỗi và owner |
| **Cutover** | Go-live Recovery Runbook | Điểm backup trước go-live, restore point, liên hệ, quyết định |
| **Vận hành** | DR Runbook & Contact Tree | Điều kiện kích hoạt, thứ tự phục hồi, escalation, failback |
| **Bàn giao** | BAU Recovery Calendar | Lịch backup, restore test, DR exercise, rà soát retention và báo cáo |

### 15.2. Traceability mẫu

| Requirement | Thiết kế | Kiểm thử | Bằng chứng chấp nhận |
|---|---|---|---|
| ERP giao dịch có RPO 15 phút | Backup log/replication theo kiến trúc được duyệt | Đo tuổi điểm phục hồi và restore tới timestamp | Báo cáo RPO thực tế |
| ERP giao dịch có RTO 4 giờ | Warm/hot DR và runbook theo dependency | Diễn tập từ tuyên bố sự cố đến mở nghiệp vụ | Timeline, người xác nhận và RTO thực tế |
| Bản sao không bị xóa cùng production | Immutable/offline repository, quyền tách biệt | Thử quyền xóa và quy trình phục hồi bản sao | Log kiểm soát và bằng chứng retention lock |
| Dữ liệu nhất quán với tệp đính kèm | Snapshot/versioning có điểm đồng bộ | Restore record và file, kiểm tra liên kết | Báo cáo reconciliation |
| Tích hợp không tạo trùng sau DR | Message ID, idempotency và replay procedure | Test queue in-flight, timeout và retry | Log nguồn–đích và báo cáo không trùng |

## 16. Bài tập vận dụng

### Đề bài

Một doanh nghiệp thương mại vận hành ERP với các quy trình bán hàng, kho, mua hàng và kế toán. Sau BIA, doanh nghiệp dự kiến đặt mục tiêu cho hệ thống giao dịch:

- **RPO: 15 phút**
- **RTO: 4 giờ**

Hệ thống hiện có database **2 TB**, full backup mỗi đêm, transaction log backup mỗi **10 phút**; băng thông phục hồi hiệu dụng từ kho backup là **500 Mbps**. Bản sao đang nằm trong cùng tài khoản quản trị với production. Tệp đính kèm được lưu ở object storage và hiện chưa có quy tắc đồng bộ snapshot với database. Chưa từng thực hiện restore toàn ứng dụng.

**Yêu cầu:**

1. Phân biệt ba vấn đề hiện tại: backup, HA và DR. Vì sao cấu hình hiện tại chưa đủ chứng minh đạt RPO/RTO?
2. Tính thời gian lý thuyết tối thiểu để truyền 2 TB qua đường 500 Mbps. So sánh với RTO 4 giờ.
3. Đề xuất ít nhất năm thay đổi kiến trúc/quy trình để giảm rủi ro mất backup và tăng khả năng phục hồi.
4. Xây thứ tự phục hồi các thành phần database, tệp đính kèm, identity, KMS, ERP, middleware và kết nối ngoài.
5. Đề xuất ba kịch bản kiểm thử: restore database, restore toàn ứng dụng và DR/cyber recovery.
6. Nêu bằng chứng cần có trước khi người có thẩm quyền cho phép mở lại giao dịch.

### Gợi ý tự đối chiếu

Thời gian truyền lý thuyết:

\[
\frac{2\times10^{12}\times8}{500\times10^6}
=32.000\text{ giây}\approx8{,}9\text{ giờ}.
\]

Chỉ riêng truyền dữ liệu đã vượt RTO 4 giờ, chưa kể restore, replay log và kiểm tra. Vì vậy cần xem xét dữ liệu được đồng bộ sẵn ở site DR, đường truyền lớn hơn, replication phù hợp hoặc phân tầng dữ liệu theo RPO/RTO.

Các thay đổi có thể gồm: repository ngoài site/tài khoản riêng; immutable/offline copy; MFA và tách quyền backup; backup key/certificate; log backup có cảnh báo theo tuổi điểm phục hồi; snapshot đồng bộ database với object store; DR site có sẵn năng lực; Infrastructure as Code; kiểm thử restore định kỳ; message idempotency và đối soát sau phục hồi.

Thứ tự phụ thuộc phải xác nhận theo kiến trúc cụ thể, nhưng thông thường cần bảo đảm **quyền/identity và mạng**, **KMS/keys**, **storage**, **database và log**, **file/object**, **ERP**, **middleware/queue**, **tích hợp ngoài**, rồi **kiểm tra nghiệp vụ và mở giao dịch**. Một số thành phần có thể chuẩn bị song song.

Ba kịch bản: (1) khôi phục database tới một timestamp và kiểm tra integrity; (2) dựng ERP cùng file đính kèm, identity và tích hợp trong môi trường cô lập; (3) diễn tập mất site hoặc ransomware, chọn backup sạch, khôi phục ở DR, đo RPO/RTO và kiểm tra giao dịch trùng.

Trước khi mở lại, cần có báo cáo restore point, integrity, kiểm tra record/file, stock, AR/AP/GL, queue/in-flight, endpoint, quyền, giao dịch mẫu, RPO/RTO thực tế và quyết định go/no-go của người được ủy quyền.

## 17. Checklist trước khi nghiệm thu chiến lược backup/DR

- [ ] Có BIA và danh mục quy trình/dịch vụ ERP theo mức trọng yếu.
- [ ] RPO, RTO và MTPD được xác định theo dịch vụ, có người phê duyệt và nguồn căn cứ.
- [ ] Đã phân biệt backup, replication, HA, restore và DR trong kiến trúc.
- [ ] Database, transaction log, tệp đính kèm, cấu hình, code, integration, identity, key và audit log đều có phương án bảo vệ.
- [ ] Backup có bản ngoài site và miền quản trị tách biệt; bản immutable/offline được kiểm tra quyền thực tế.
- [ ] Khóa mã hóa, certificate và secrets có quy trình backup/khôi phục an toàn.
- [ ] Lịch backup và retention đáp ứng RPO, yêu cầu lưu trữ và khả năng phục hồi.
- [ ] Có cảnh báo khi backup thất bại, log chain bị đứt, repository đầy hoặc điểm phục hồi quá cũ.
- [ ] Đã kiểm tra consistency giữa database và object/file store.
- [ ] Site DR có đủ năng lực compute, storage, network, license, identity và kết nối ngoài.
- [ ] Runbook nêu trigger, người quyết định, thứ tự, tiêu chí dừng, failover, failback và phương án nghiệp vụ tạm.
- [ ] Đã restore thử và diễn tập ứng dụng/DR; có số đo RPO/RTO thực tế.
- [ ] Có kịch bản cyber recovery, cô lập, chọn điểm sạch, đổi credential và kiểm tra mã độc.
- [ ] Message tích hợp và giao dịch đang bay có quy trình đối soát/replay chống trùng.
- [ ] Chủ quy trình, kế toán, dữ liệu, IT, security và nhà cung cấp đã xác nhận phần trách nhiệm.
- [ ] Bằng chứng, lỗi, ngoại lệ và kế hoạch khắc phục được lưu; BAU có lịch kiểm thử định kỳ.

## Kết luận

Chiến lược backup, restore và DR phải bắt đầu từ **mức gián đoạn và mất dữ liệu mà doanh nghiệp có thể chấp nhận**, rồi mới chọn công nghệ và lịch sao lưu. RPO/RTO theo từng quy trình, backup độc lập và bất biến, dữ liệu nhất quán, thứ tự phục hồi theo phụ thuộc, quyền và khóa sẵn sàng, kiểm thử thực tế cùng người có thẩm quyền xác nhận là những điều kiện để ERP phục hồi được trong tình huống thật. Một hệ thống chỉ được coi là sẵn sàng khi doanh nghiệp chứng minh có thể khôi phục cả dữ liệu, ứng dụng, tích hợp và quy trình nghiệp vụ trong các mục tiêu đã phê duyệt.
