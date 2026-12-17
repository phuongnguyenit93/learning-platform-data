# Checklist sẵn sàng về quy trình, dữ liệu, hệ thống và con người

## 1. Mục tiêu và bối cảnh quyết định Go-live

Go-live là thời điểm doanh nghiệp cho phép hệ thống ERP mới trở thành môi trường vận hành chính thức trong phạm vi đã xác định. Quyết định này ảnh hưởng trực tiếp đến giao dịch, số dư, hàng tồn, công nợ, quyền truy cập, kết nối với hệ thống vệ tinh và khả năng phục vụ khách hàng. Vì vậy, quyết định Go-live phải dựa trên bằng chứng rằng quy trình, dữ liệu, hệ thống và con người đều sẵn sàng.

**Checklist sẵn sàng Go-live** là tập hợp tiêu chí cần xác nhận trước khi mở hệ thống cho hoạt động thật. Mỗi tiêu chí phải có phạm vi, người chịu trách nhiệm, bằng chứng, ngưỡng đạt và trạng thái. Checklist giúp nhóm dự án nhận biết khoảng trống còn lại, phân biệt điều kiện bắt buộc với điểm có thể theo dõi sau mở hệ thống và đưa ra quyết định Go/No-go có thể kiểm toán.

Một dự án không nên được cho phép Go-live chỉ vì:
- Ngày triển khai đã được công bố.
- Hệ thống đã khởi động hoặc giao diện đăng nhập hoạt động.
- Tổng Trial Balance cân.
- Tỷ lệ test pass cao.
- Không còn nhiều defect trên dashboard.
- Ban dự án đã hoàn thành phần lớn công việc.

Các bằng chứng này có giá trị nhưng không thay thế việc xác nhận từng quy trình, đối tượng dữ liệu, quyền truy cập, kết nối và năng lực hỗ trợ. Một Trial Balance cân vẫn có thể che giấu việc khoản phải thu được gán nhầm khách hàng; một giao diện hoạt động vẫn có thể gửi thông điệp trùng; một tài khoản đăng nhập được vẫn có thể có quyền quá rộng.

Bài học thuộc chương **Quyết định go-live** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, readiness phải xem xét đồng thời quy trình nghiệp vụ, migration, integration, authorization, cutover, vận hành và trách nhiệm sau chuyển đổi.

Sau bài học, người học có thể:
- Thiết kế checklist readiness theo bốn trụ cột: quy trình, dữ liệu, hệ thống và con người.
- Phân biệt điều kiện bắt buộc, điều kiện có thể chấp nhận có kiểm soát và mục chưa áp dụng.
- Xác định bằng chứng cần có cho từng tiêu chí.
- Đánh giá dữ liệu theo khóa, đối tác, chứng từ, số lượng và giá trị, không chỉ tổng số.
- Kiểm tra quyền, tích hợp, phục hồi, hỗ trợ và năng lực vận hành.
- Tổ chức sign-off theo vai trò và thẩm quyền.
- Ra quyết định Go, Conditional Go hoặc No-go theo thời gian và rủi ro.
- Theo dõi các giao dịch ngoại tuyến và công việc còn tồn sau khi mở hệ thống.

**Phạm vi:** bài sử dụng tình huống CD-09 của công ty giả lập CT09, VND, giờ Việt Nam. Các số dư trong bảng được tính bằng triệu đồng, trừ khi nêu đơn vị khác. Môi trường đích là môi trường thử có thể đặt lại. Kết quả trong bài là dữ kiện diễn tập, không phải bằng chứng rằng một hệ thống production đã đạt readiness.

## 2. Go-live là một quyết định có điều kiện

Go-live không phải là bước kỹ thuật cuối cùng trong kế hoạch. Đây là quyết định quản trị chấp nhận chuyển trách nhiệm từ dự án sang vận hành và cho phép giao dịch thật phát sinh.

Quyết định phải trả lời:
1. Phạm vi nào được mở: pháp nhân, site, module, nhóm người dùng và loại giao dịch?
2. Quy trình trọng yếu nào đã được kiểm thử đầu-cuối?
3. Dữ liệu nguồn và dữ liệu đích có đối chiếu được theo khóa và giá trị?
4. Hệ thống, tích hợp, phân quyền và bảo mật có đáp ứng yêu cầu?
5. Người dùng và đội hỗ trợ có đủ năng lực?
6. Lỗi và rủi ro còn lại nào được chấp nhận, bởi ai và đến khi nào?
7. Nếu điều kiện không đạt, quyết định dừng hoặc rollback được thực hiện lúc nào?
8. Sau khi mở, ai theo dõi queue, giao dịch ngoại tuyến, batch và sai lệch?

Go-live có thể được phê duyệt theo phạm vi. Ví dụ một pháp nhân hoặc site có thể sẵn sàng trong khi site khác chưa đạt. Tuy nhiên, chia phạm vi chỉ có giá trị khi dependency, dữ liệu dùng chung, tích hợp và quyền giữa các đơn vị được kiểm soát rõ. Không chia nhỏ phạm vi chỉ để che giấu một lỗi ảnh hưởng toàn hệ thống.

## 3. Bốn trụ cột readiness

| Trụ cột | Câu hỏi chính | Bằng chứng tiêu biểu |
|---|---|---|
| Quy trình | Người dùng có thể hoàn tất công việc đúng chính sách không? | UAT sign-off, process test, SOP, approval workflow |
| Dữ liệu | Dữ liệu đích có đúng, đủ, duy nhất và đối soát được không? | Snapshot, mapping, reconciliation, control totals |
| Hệ thống | Ứng dụng, tích hợp, bảo mật, hiệu năng và phục hồi có sẵn sàng không? | Technical health, interface test, access test, restore evidence |
| Con người | Người dùng, hỗ trợ và người ra quyết định có sẵn sàng không? | Training completion, roster, support plan, sign-off |

Bốn trụ cột có quan hệ phụ thuộc. Quy trình không thể được nghiệm thu nếu dữ liệu master sai; dữ liệu đúng vẫn không giúp được người dùng nếu role thiếu; ứng dụng ổn định vẫn không thể mở nếu không có đội hỗ trợ hoặc phương án phục hồi.

Bên cạnh bốn trụ cột, checklist phải có các điều kiện xuyên suốt:
- Quản trị và thẩm quyền quyết định.
- Cutover timeline và rollback window.
- Quản lý defect, workaround và residual risk.
- Bằng chứng, audit trail và quản lý phiên bản.
- Hypercare và theo dõi sau Go-live.

## 4. Cách thiết kế một mục checklist có thể kiểm chứng

Mỗi tiêu chí readiness nên có tối thiểu các trường:

| Trường | Nội dung |
|---|---|
| Checklist ID | Mã duy nhất |
| Pillar/workstream | Process, Data, System, People hoặc Governance |
| Criterion | Điều kiện phải đạt |
| Scope | Pháp nhân, site, module, user hoặc loại giao dịch |
| Criticality | Mandatory, conditional hoặc informational |
| Owner | Người chịu trách nhiệm hoàn thành |
| Confirmer | Người xác nhận độc lập |
| Evidence reference | Báo cáo, log, test run, snapshot hoặc biên bản |
| Threshold | Ngưỡng hoặc kết quả mong đợi |
| Status | Pass, Fail, Blocked, Pending hoặc N/A |
| Exception/Risk ID | Mã lỗi/rủi ro nếu chưa đạt |
| Due date | Hạn xử lý |
| Decision | Chấp nhận, hoãn, giới hạn phạm vi hoặc rollback |

Không đánh dấu Pass chỉ vì owner nói đã hoàn thành. Phải có bằng chứng phù hợp với tiêu chí. Với N/A, ghi lý do và người phê duyệt; không dùng N/A để bỏ qua một điều kiện chưa kiểm tra.

## 5. Trạng thái và mức độ quan trọng của tiêu chí

### 5.1. Trạng thái

- **Pass:** có bằng chứng đạt ngưỡng đã duyệt.
- **Fail:** kết quả không đạt hoặc có sai lệch.
- **Blocked:** chưa thể thực hiện do dependency hoặc điều kiện tiên quyết.
- **Pending:** chưa có kết quả hoặc chưa đủ bằng chứng.
- **N/A:** không thuộc phạm vi, có lý do và phê duyệt.

Pending và Blocked không được tính là Pass. Một checklist có 98% Pass vẫn có thể No-go nếu 2% còn lại là tiêu chí critical.

### 5.2. Criticality

- **Mandatory:** phải đạt trước khi mở giao dịch thật.
- **Conditional:** có thể chấp nhận trong phạm vi giới hạn nếu có workaround, kiểm soát bù, owner, expiry và phê duyệt đúng thẩm quyền.
- **Informational:** cần ghi nhận nhưng không trực tiếp chặn Go-live nếu không phát sinh tác động khác.

Không tự động gán một lỗi là Conditional chỉ vì ngày Go-live đã gần. Phân loại phải dựa trên tác động, policy và khẩu vị rủi ro.

## 6. Checklist trụ cột quy trình nghiệp vụ

### 6.1. Quy trình đầu-cuối

- [ ] Các quy trình trong phạm vi Go-live có process owner.
- [ ] Luồng đầu-cuối đã được thống nhất từ điểm bắt đầu đến kết quả cuối.
- [ ] Các bước bàn giao giữa phòng ban có owner và SLA.
- [ ] Các ngoại lệ thường gặp có quy trình xử lý.
- [ ] Vai trò người tạo, kiểm tra, duyệt và ghi sổ được phân biệt.
- [ ] Các điểm kiểm soát tài chính và vận hành được xác định.
- [ ] Các quy trình có phụ thuộc hệ thống ngoài ERP đã được kiểm thử.
- [ ] Quy trình thủ công hoặc workaround có hướng dẫn và audit.

### 6.2. Nghiệm thu theo domain

| Domain | Điều kiện readiness | Người xác nhận điển hình |
|---|---|---|
| Procure-to-Pay | PR/PO, nhận hàng, invoice, AP, payment và bank match đúng | Procurement, Warehouse, AP, Treasury |
| Order-to-Cash | Customer, order, delivery, billing, receipt và AR đúng | Sales, Warehouse, AR |
| Plan-to-Produce | BOM, routing, material issue, confirmation, WIP và settlement đúng | Planning, Production, Costing |
| Inventory | Tồn theo site/location/lot/status đúng và truy xuất được | Warehouse, Inventory Controller |
| Record-to-Report | Subledger, GL, period, journal và financial report đối chiếu được | Finance Controller |
| Fixed Assets | Asset master, nguyên giá, hao mòn và NBV đúng | Asset Owner, Finance |
| HR/Identity | Joiner-Mover-Leaver, role và phạm vi truy cập đúng | HR, Security, Process Owner |
| Reporting | Báo cáo trọng yếu có số liệu và quyền truy cập đúng | Report Owner, Business Owner |

### 6.3. Approval và kiểm soát

- [ ] Approval matrix đã được Process Owner phê duyệt.
- [ ] Hạn mức và điều kiện duyệt được cấu hình đúng.
- [ ] Maker-checker được kiểm thử.
- [ ] Segregation of Duties (SoD) được kiểm thử với positive và negative case.
- [ ] Delegation và temporary access có thời hạn.
- [ ] Các thay đổi master nhạy cảm có kiểm soát độc lập.
- [ ] Quy trình mở/khóa supplier, customer và payment có thẩm quyền.
- [ ] Giao dịch bị từ chối hoặc giữ lại có queue và owner.

## 7. Checklist trụ cột dữ liệu

### 7.1. Data migration readiness

- [ ] Source snapshot có thời điểm chốt và owner.
- [ ] Source-to-target mapping có version và người duyệt.
- [ ] Khóa nguồn và khóa đích được kiểm tra uniqueness.
- [ ] Không chuẩn hóa mất phần phân biệt có ý nghĩa.
- [ ] Master data được nạp trước các đối tượng phụ thuộc.
- [ ] Open AR/AP được đối chiếu theo partner và chứng từ.
- [ ] Inventory được đối chiếu theo plant, location, material, lot, quantity và value.
- [ ] Fixed asset đối chiếu gross cost, accumulated depreciation và NBV.
- [ ] Bank balance khớp sao kê đã đối chiếu.
- [ ] GL Trial Balance cân và các tài khoản kiểm soát được đối chiếu chi tiết.
- [ ] Duplicate, missing, rejected và pending records có disposition.
- [ ] Dữ liệu lịch sử cần tra cứu được xác nhận.
- [ ] Giao dịch sau cut-off có delta/offline register.
- [ ] Không có migration run chồng dữ liệu ngoài kế hoạch.
- [ ] Mỗi phương án chuyển đổi có công cụ, run ID và nhật ký riêng.
- [ ] Không dùng Migration Cockpit để nạp chồng dữ liệu vào hệ thống vừa chuyển đổi; thử lại phải dùng môi trường có thể đặt lại hoặc thủ tục reset/reverse được duyệt.

### 7.2. Data quality và control totals

Kiểm tra ít nhất:
- Completeness: trường bắt buộc và record scope đầy đủ.
- Uniqueness: không có khóa trùng ngoài quy tắc.
- Validity: giá trị, status, date và reference hợp lệ.
- Referential integrity: quan hệ master/transaction không bị orphan.
- Consistency: subledger và GL nhất quán.
- Accuracy: giá trị đúng theo source và mapping.
- Timeliness: snapshot và effective date đúng mốc.
- Traceability: source key, target key, run ID và evidence còn liên kết.

Tổng tiền cân là một kiểm tra cần thiết nhưng không đủ. Phải đối chiếu từng khóa nghiệp vụ, partner, chứng từ, due date, quantity và giá trị.

## 8. Checklist trụ cột hệ thống và tích hợp

### 8.1. Ứng dụng và hạ tầng

- [ ] Phiên bản ERP và cấu hình production đã được đóng băng.
- [ ] Môi trường, database, storage và network đạt cấu hình được duyệt.
- [ ] Batch/job trọng yếu có lịch, owner và monitoring.
- [ ] Backup và restore đã được kiểm chứng.
- [ ] Monitoring, alert và log hoạt động.
- [ ] Hiệu năng đáp ứng workload và SLO đã duyệt.
- [ ] License, certificate, endpoint và secret còn hiệu lực.
- [ ] Không còn thay đổi chưa kiểm soát trong cửa sổ cutover.

### 8.2. Integration readiness

- [ ] Danh sách source/target/interface đầy đủ.
- [ ] Mapping và schema version được phê duyệt.
- [ ] Authentication, certificate và network route hoạt động.
- [ ] Success, reject, timeout, retry và duplicate đã được kiểm thử.
- [ ] Idempotency và correlation ID được kiểm chứng.
- [ ] Queue, dead-letter và backlog có monitoring.
- [ ] Trạng thái Unknown có quy trình inquiry/reconciliation.
- [ ] Không coi technical ACK là bằng chứng giao dịch nghiệp vụ hoàn tất.
- [ ] Interface có runbook stop/start và người trực.
- [ ] Downstream systems xác nhận dữ liệu nhận đúng.

### 8.3. Security và access

- [ ] User, role, group và scope đã được cấp theo least privilege.
- [ ] SSO/MFA và session policy hoạt động.
- [ ] Privileged account và break-glass được kiểm soát.
- [ ] Service account có owner, purpose và credential rotation.
- [ ] Leaver và vendor account không còn quyền ngoài phạm vi.
- [ ] SoD conflict được xử lý hoặc có exception được duyệt.
- [ ] Audit trail ghi được thay đổi và hành động trọng yếu.
- [ ] Tài khoản dùng để cutover có quyền đúng và được thu hồi sau khi hoàn tất.

## 9. Checklist trụ cột con người và tổ chức

### 9.1. Người dùng nghiệp vụ

- [ ] Danh sách user theo pháp nhân/site được xác nhận.
- [ ] Key user và backup key user đã được chỉ định.
- [ ] Đào tạo theo vai trò đã hoàn thành.
- [ ] Người dùng thực hành các tác vụ trọng yếu.
- [ ] Hướng dẫn thao tác và SOP có phiên bản cuối.
- [ ] Người dùng biết cách báo lỗi và tìm hỗ trợ.
- [ ] Người dùng hiểu thay đổi quy trình và quyền hạn.
- [ ] Người dùng biết cách xử lý giao dịch đang dở hoặc offline.

### 9.2. Đội hỗ trợ

- [ ] Service desk biết phạm vi ERP và cách phân loại incident.
- [ ] L1/L2/L3 và vendor support có owner.
- [ ] Contact tree và escalation path đã được kiểm tra.
- [ ] Có lịch trực trong cutover và hypercare.
- [ ] Có người thay thế khi owner chính vắng mặt.
- [ ] Knowledge base, runbook và known issue được bàn giao.
- [ ] Có kênh war room và quy tắc cập nhật trạng thái.
- [ ] SLA response/resolution và severity matrix được phê duyệt.

### 9.3. Quyền quyết định

- [ ] Business Sponsor có mặt hoặc có người được ủy quyền.
- [ ] Process Owner có quyền ký nghiệp vụ.
- [ ] Data Owner có quyền xác nhận số dư.
- [ ] Operations Lead có quyền báo khả năng phục hồi.
- [ ] Cutover Manager có quyền điều phối dừng/mở theo quyết định.
- [ ] Steering Committee có người ra quyết định Go/No-go.
- [ ] Người thực hiện và người xác nhận độc lập ở các bước trọng yếu.

## 10. Checklist cutover và khả năng quay lui

- [ ] Cutover scope, timeline và dependency được phê duyệt.
- [ ] Freeze window và thời điểm chốt dữ liệu được thông báo.
- [ ] Job, batch và interface có danh sách dừng/mở.
- [ ] Snapshot nguồn và control totals được lưu.
- [ ] Backup/restore có bằng chứng và thời lượng đã kiểm chứng.
- [ ] Migration tool, run ID và log được xác định.
- [ ] Rerun/reset/reverse có quy trình và người phê duyệt.
- [ ] Rollback duration đã được đo hoặc diễn tập.
- [ ] Decision deadline được tính ngược từ hạn mở lại và thời gian rollback.
- [ ] Có trigger No-go và người có quyền kích hoạt.
- [ ] Có kế hoạch xử lý in-flight transaction và offline register.
- [ ] Có kiểm tra sau reopen trước khi mở giao dịch thật.
- [ ] Có kế hoạch theo dõi backlog và giao dịch phát sinh trong freeze.

## 11. Checklist quản trị lỗi và rủi ro còn lại

- [ ] Defect log có expected/actual, evidence, owner và severity.
- [ ] Không còn blocker critical chưa được xử lý hoặc có disposition hợp lệ.
- [ ] Workaround đã được kiểm thử trên dữ liệu đại diện.
- [ ] Workaround không bỏ qua authorization, SoD, audit hoặc validation.
- [ ] Residual risk có risk owner, mitigation, expiry và approver.
- [ ] Change request được tách khỏi defect.
- [ ] Retest và regression đã hoàn tất theo phạm vi ảnh hưởng.
- [ ] Conditional Go có phạm vi, điều kiện, trigger và thời hạn.
- [ ] Rủi ro vượt policy hoặc thẩm quyền không được chấp nhận.
- [ ] Có decision log và bằng chứng sign-off.

## 12. Bộ dữ liệu và phép đối chiếu CD-09

### 12.1. Dữ kiện nguồn lúc 20:00 ngày 30/09/2026

Công ty CT09 dùng VND, giờ Việt Nam. Snapshot nguồn được chốt lúc 20:00. Giá trị trong bảng tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 12.2. Trial Balance đúng

Bên Nợ:
- Phải thu: 130.
- Tồn kho: 60.
- Nguyên giá tài sản: 120.
- Tiền gửi: 40.

Tổng Nợ = 130 + 60 + 120 + 40 = **350**.

Bên Có:
- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.

Tổng Có = 30 + 70 + 250 = **350**.

Giá trị tài sản ròng 90 là 120 nguyên giá trừ 30 hao mòn. Không ghi thêm 90 vào sổ cái. Nếu open item đã tạo số dư tài khoản kiểm soát thì không nhập thêm số dư tổng tương ứng. Inventory subledger và GL cũng không được ghi nhận hai lần.

### 12.3. Các tiêu chí data readiness

- AR-01 phải thuộc BP-A và giữ hạn 25/09, trạng thái quá hạn.
- AR-02 phải thuộc BP-B và giữ hạn 12/10, chưa đến hạn.
- AP-01 phải thuộc BP-C và còn chưa thanh toán.
- ST-01 phải thuộc đúng PL1/K01/M01/L01, 100 chiếc và giá trị 60 triệu.
- FA-01 phải map TS-01, gross 120, accumulated depreciation 30, NBV 90.
- BK-01 phải map NH-01, số dư 40 và có bằng chứng đối chiếu sao kê.
- Mọi khoản mở phải khớp khóa, số lượng và tiền; không chấp nhận variance trong bài thử.
- Tổng Trial Balance phải cân 350/350 và subledger/control accounts phải khớp.

## 13. Tình huống R1: tổng cân nhưng mapping sai

Ở lượt R1, bước chuẩn hóa rút A-09 và B-09 thành cùng khóa 09. Bảng mapping sửa tay bị hoán đổi:
- AR-01 bị gán sang BP-B.
- AR-02 bị gán sang BP-A.

Kết quả:
- BP-A nhận 50 thay vì 80: variance đích trừ nguồn = **-30**.
- BP-B nhận 80 thay vì 50: variance = **+30**.
- Tổng AR vẫn là 130.
- Trial Balance vẫn cân 350/350.
- Khoản quá hạn của A-09 bị gán sang sai khách hàng.

Vì vậy R1 không đạt readiness. Không được ký số liệu chỉ dựa trên tổng AR hoặc Trial Balance. Sai lệch theo khóa và đối tác là lỗi trọng yếu vì ảnh hưởng tuổi nợ, thu hồi công nợ, thông tin khách hàng và khả năng truy vết.

Checklist phải yêu cầu:
1. Đánh dấu hai dòng sai.
2. Giữ nguyên log và run ID R1.
3. Lưu source key, target key sai và target key đúng.
4. Sửa mapping đã được Data Owner xác nhận.
5. Reset hoặc reverse hợp lệ trong môi trường thử.
6. Chạy R2 với run ID mới.
7. Xác nhận đúng một dòng cho mỗi source key.
8. Đối chiếu lại partner, chứng từ, due date và tài khoản.
9. Finance/Data Owner ký kết quả R2.

Không nạp chồng hai khoản mới lên hai khoản sai và không xóa nhật ký R1.

## 14. Nhánh kiểm tra required field và giao dịch thử sau R2

### 14.1. Nhánh thiếu trường BP-B

Trong một nhánh riêng, bỏ trường bắt buộc của BP-B để xác nhận:
- Đối tượng BP-B bị từ chối.
- Lỗi và dependency được ghi nhận.
- AR-02 không trở thành open item mồ côi.
- Sau khi bổ sung trường hợp lệ, tải lại theo thứ tự phụ thuộc.
- Không cộng kết quả nhánh lỗi vào R2 chuẩn.

### 14.2. Thu thử 20 triệu trên bản sao

Sau R2 đúng, tạo bản sao để thử thu 20 triệu cho AR-01:
- BP-A/AR-01 giảm từ 80 xuống **60**.
- BP-B/AR-02 giữ **50**.
- Bank NH-01 tăng từ 40 lên **60**.
- Tổng AR còn 110.

Giao dịch này chỉ dùng để xác nhận luồng AR, bank và clearing trên bản sao. Không cộng giao dịch thu thử vào snapshot nguồn 20:00 ngày 30/09 hoặc biên bản số dư chốt.

## 15. Giao dịch ngoại tuyến OFF-09

OFF-09 phát sinh lúc **21:55**, trong thời gian freeze. Đây là giao dịch ngoại tuyến, không thuộc snapshot nguồn lúc 20:00.

Trước khi nhập:
- Ghi OFF-09 vào offline register được phê duyệt.
- Có mã theo dõi duy nhất, thời điểm, người tạo và chứng từ gốc.
- Ghi customer, hàng hóa, số lượng, giá trị và trạng thái chưa nhập ERP.
- Chỉ định performer và confirmer.

Sau khi hệ thống được chọn mở giao dịch:
1. Kiểm tra OFF-09 chưa có chứng từ tại hệ thống đích.
2. Kiểm tra master data, giá, tồn kho và quyền.
3. Nhập đúng một lần.
4. Gắn reference OFF-09 vào chứng từ đích.
5. Người khác xác nhận và ghi target document ID.
6. Đánh dấu offline register đã xử lý.
7. Đối chiếu báo cáo sau mở lại.

Nếu đã tồn tại chứng từ tương ứng, tra cứu và liên kết kết quả hiện hữu; không tạo thêm. Không nhập OFF-09 vào cả hệ thống cũ và mới.

## 16. Quyết định Go/No-go theo thời gian CD-09

### 16.1. Timeline diễn tập ban đầu

| Thời gian | Công việc | Bằng chứng |
|---|---|---|
| 20:00–20:30 | Freeze, dừng job/interface, snapshot và xác nhận bản phục hồi | Freeze log, snapshot, restore evidence |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master, số dư và open items | Mapping, load log, run ID |
| 21:40–22:10 | Đối chiếu R1 và phát hiện AR mapping bị hoán đổi | Reconciliation report |
| 22:10 | Ước lượng sửa/chạy R2 40 phút, kiểm chứng 20 phút | Forecast xác minh lúc 23:10 |
| 22:45 | Hạn quyết định cuối để giữ cửa sổ rollback | Decision log |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Service restoration target |

### 16.2. Tính rollback window

Quay lui cần:
- 45 phút khôi phục.
- 15 phút xác minh.
- 15 phút dự phòng.

Tổng thời gian = 45 + 15 + 15 = **75 phút**.

Hạn phục vụ 00:00 trừ 75 phút cho ra quyết định cuối **22:45**. Nếu bắt đầu rollback lúc 22:45:
- 23:30 dự kiến hoàn tất restore.
- 23:45 hoàn tất xác minh.
- 15 phút còn lại là dự phòng đến 00:00.

Nếu chờ R2 được xác minh lúc 23:10, chỉ còn 50 phút đến 00:00, không đủ 75 phút rollback. Vì vậy không được chờ đến 23:10.

### 16.3. Kết luận cho lần diễn tập ban đầu

Tại 22:10:
- R1 có sai lệch theo đối tác.
- Chủ nghiệp vụ không ký số liệu R1.
- R2 chỉ dự kiến xác minh lúc 23:10.
- Rollback cần 75 phút.
- Hạn quyết định là 22:45.

Kết quả đúng là **No-go/hoãn và khôi phục**, bắt đầu trước hoặc tại 22:45. Không được đổi kết luận chỉ vì tổng Trial Balance vẫn cân.

## 17. Điều kiện của lần diễn tập độc lập tiếp theo

Ở lần diễn tập tiếp theo, R2 đúng khóa và giao dịch thử phải hoàn tất trước **22:35**. Chỉ đề xuất Go khi có đủ bằng chứng:
- AR/AP đúng partner, chứng từ, due date và giá trị.
- Inventory đúng plant/location/material/quantity/value.
- Fixed asset đúng gross, accumulated depreciation và NBV.
- Bank balance khớp statement.
- Trial Balance và tài khoản kiểm soát khớp.
- Phân quyền và SoD đạt.
- Kết nối, interface, job và queue đạt.
- Backup/restore và khả năng phục hồi được xác nhận.
- Người dùng và đội trực hỗ trợ sẵn sàng.
- OFF-09 có kế hoạch nhập đúng một lần sau mở.
- Các Process Owner và người có thẩm quyền ký đúng phạm vi.

Mốc 22:35 là điều kiện của lần diễn tập độc lập tiếp theo, không phải sửa lại kết quả của lần diễn tập ban đầu.

## 18. Ma trận quyết định Go, Conditional Go và No-go

| Điều kiện | Go | Conditional Go | No-go |
|---|---|---|---|
| Quy trình critical | Đạt end-to-end | Giới hạn phạm vi có phê duyệt | Không thể hoàn tất an toàn |
| Data reconciliation | Khớp theo khóa và số dư | Ngoại lệ không trọng yếu, có kiểm soát | Sai khóa/tiền/số lượng trọng yếu |
| Security/SoD | Đạt | Ngoại lệ được policy cho phép và kiểm soát | Trái quyền hoặc mất kiểm soát |
| Integration | Success/retry/reconcile đạt | Interface phụ có workaround được test | Mất/duplicate giao dịch trọng yếu |
| Recovery | Restore và rollback khả thi | Phạm vi giới hạn có biện pháp bù | Không đủ thời gian/không phục hồi được |
| People/support | Đủ người và trực | Thiếu hụt nhỏ có kế hoạch bù | Không có owner hoặc hỗ trợ critical |
| Defect/risk | Không còn blocker | Risk được đúng cấp chấp nhận | Blocker hoặc risk vượt policy |
| Evidence/sign-off | Đủ và hợp lệ | Điều kiện, owner, expiry rõ | Thiếu xác nhận bắt buộc |

Conditional Go chỉ hợp lệ khi governance cho phép, phạm vi được giới hạn, workaround đã kiểm chứng, risk owner và approver rõ ràng, có expiry và trigger dừng. Không dùng Conditional Go để hợp thức hóa lỗi critical hoặc số dư chưa đối chiếu.

## 19. Cấu trúc cuộc họp Go/No-go

### 19.1. Thành phần

- Cutover Manager: điều phối và tổng hợp trạng thái.
- Business Sponsor/Steering: ra quyết định cuối.
- Process Owners: xác nhận quy trình.
- Finance Controller: xác nhận AR/AP/GL/bank.
- Warehouse/Inventory Owner: xác nhận số lượng và giá trị tồn.
- Asset Owner: xác nhận tài sản.
- Data Migration Lead: báo mapping, run và exception.
- Technical/Operations Lead: báo hệ thống và recovery.
- Integration Lead: báo interface, queue và unknown.
- Security Owner: xác nhận quyền, SoD và audit.
- Support Lead: xác nhận staffing và hypercare.

### 19.2. Agenda bắt buộc

1. Xác nhận phạm vi và thời điểm Go-live.
2. Báo trạng thái từng trụ cột readiness.
3. Xem các tiêu chí Mandatory chưa Pass.
4. Đọc kết quả reconciliation theo domain.
5. Xem defect, workaround và residual risk.
6. Xác nhận rollback window còn đủ.
7. Xác nhận người trực và support readiness.
8. Nghe khuyến nghị của Cutover Manager.
9. Ra quyết định Go/Conditional Go/No-go.
10. Ghi quyết định, người duyệt, thời gian và điều kiện.

Không bỏ qua tiêu chí fail chỉ vì cuộc họp đã kéo dài hoặc ngày triển khai đã được thông báo.

## 20. Mẫu biên bản quyết định Go-live

| Trường | Nội dung |
|---|---|
| Decision ID | Mã quyết định duy nhất |
| Project/entity/site | Phạm vi dự án và đơn vị |
| Target date/time | Thời điểm mở dự kiến |
| Checklist version | Phiên bản checklist |
| Data snapshot/run ID | Snapshot và migration run |
| Process readiness | Pass/Fail/Pending và evidence |
| Data readiness | Pass/Fail/Pending và evidence |
| System readiness | Pass/Fail/Pending và evidence |
| People readiness | Pass/Fail/Pending và evidence |
| Open defects/risks | Danh sách ID, severity và disposition |
| Rollback deadline | Mốc cuối để quyết định |
| Recommendation | Go/Conditional Go/No-go |
| Final decision | Quyết định của người có thẩm quyền |
| Conditions | Phạm vi, workaround, trigger, expiry |
| Approvers | Vai trò và xác nhận |
| Timestamp | Ngày giờ quyết định |
| Follow-up owner | Người theo dõi sau quyết định |

Biên bản phải trỏ đến evidence reference thay vì chỉ ghi “đã kiểm tra”. Các chữ ký nghiệp vụ, kỹ thuật và quyết định cuối có mục đích khác nhau; phải giữ riêng nhưng liên kết cùng Decision ID.

## 21. Kế hoạch hypercare sau Go-live

Readiness không kết thúc khi người dùng đăng nhập được. Trong giai đoạn hypercare cần:
- War room với owner và giờ trực.
- Theo dõi incident theo severity.
- Theo dõi queue, dead-letter và interface retry.
- Theo dõi batch/job và thời gian hoàn tất.
- Đối chiếu giao dịch đầu tiên theo từng domain.
- Theo dõi số dư, open items và báo cáo.
- Theo dõi user access, leaver và privileged activity.
- Theo dõi giao dịch offline như OFF-09.
- Có quy trình dừng nhận giao dịch nếu sai lệch vượt threshold.
- Có escalation tới Process Owner và Steering.
- Ghi known issue, workaround và risk expiry.
- Chuyển giao từ hypercare sang support BAU theo tiêu chí được duyệt.

Định nghĩa trước các chỉ số theo dõi: số transaction pending, error rate, duplicate, unknown, reconciliation variance, job failure, incident aging và thời gian phản hồi hỗ trợ.

## 22. Bộ test case xác nhận checklist readiness

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| GLR-01 | Process Owner xác nhận P2P end-to-end | Có sign-off và evidence |
| GLR-02 | Thiếu approval cho quy trình critical | Mandatory criterion Fail |
| GLR-03 | AR-01/AR-02 map đúng BP-A/BP-B | Khớp từng partner và due date |
| GLR-04 | AR mapping bị hoán đổi nhưng tổng AR vẫn 130 | No-go do key-level variance |
| GLR-05 | Trial Balance 350/350 nhưng subledger sai | Không cho Pass data readiness |
| GLR-06 | FA gross 120, depreciation 30, NBV 90 | Không ghi trùng NBV |
| GLR-07 | Open AR/AP đã tạo control balance | Không nạp trùng control account |
| GLR-08 | Interface gửi message lặp | Không tạo giao dịch trùng |
| GLR-09 | Có unknown outcome chưa đối chiếu | Chưa Pass integration readiness |
| GLR-10 | Leaver hoặc user trái quyền còn access | Security criterion Fail |
| GLR-11 | Restore chưa được kiểm chứng | No-go nếu không có phương án phục hồi đạt |
| GLR-12 | Key user chưa được đào tạo | People readiness chưa đạt cho scope đó |
| GLR-13 | Owner thiếu người trực thay thế | Support readiness Fail hoặc giới hạn scope |
| GLR-14 | R1 sai mapping, R2 chưa hoàn tất | Không ký Go |
| GLR-15 | R2 đúng nhưng trial 20m chưa đối soát | Chưa đạt tiêu chí rehearsal |
| GLR-16 | OFF-09 chưa có offline register | Không mở luồng xử lý ngoại tuyến |
| GLR-17 | OFF-09 đã có chứng từ tại đích | Tra cứu và liên kết, không nhập lần hai |
| GLR-18 | Rollback 75 phút, decision deadline 22:45 | Kích hoạt No-go đúng hạn nếu chưa đạt |
| GLR-19 | R2 dự kiến xong 23:10 | Không chờ quá decision deadline |
| GLR-20 | Lần diễn tập sau hoàn tất R2 và trial trước 22:35 | Chỉ xem xét Go khi mọi trụ cột còn lại đạt |
| GLR-21 | Checklist có mục N/A không lý do | Không chấp nhận trạng thái N/A |
| GLR-22 | Conditional Go thiếu expiry hoặc risk owner | Không đủ điều kiện phê duyệt |
| GLR-23 | Support roster và escalation đã diễn tập | Có evidence và owner |
| GLR-24 | Sau mở, queue còn pending hoặc unknown | Chưa đóng readiness/hypercare gate |

## 23. Sai lầm thường gặp khi đánh giá Go-live readiness

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chỉ dựa vào tỷ lệ test pass | Bỏ sót một tiêu chí critical | Xem từng mandatory gate |
| Chỉ nhìn Trial Balance tổng | Mapping sai partner vẫn lọt | Reconcile theo khóa và domain |
| Coi system up là system ready | Job/interface/security có thể chưa hoạt động | Kiểm tra end-to-end và recovery |
| Checklist không có owner | Không ai chịu trách nhiệm hoàn thành | Gán owner và confirmer |
| Không lưu evidence | Không thể kiểm toán quyết định | Evidence reference và version |
| Dùng N/A cho mục chưa test | Che giấu khoảng trống | N/A có lý do và approver |
| Conditional Go không có expiry | Workaround kéo dài vô hạn | Owner, expiry, trigger và review |
| Không tính rollback window | Hết thời gian khôi phục | Tính ngược decision deadline |
| Nhập offline transaction vào snapshot | Sai baseline và có thể duplicate | Offline register và exactly-once entry |
| Mở hệ thống trước khi xác nhận quyền | Truy cập trái phép | Security sign-off là mandatory |
| Không chuẩn bị support roster | Incident không có người xử lý | Roster, escalation và hypercare |
| Đánh đồng sign-off kỹ thuật và nghiệp vụ | Quyết định thiếu chủ sở hữu | Sign-off riêng theo domain và authority |

## 24. Checklist tổng hợp trước khi ký Go-live

### Quy trình
- [ ] Process Owner và scope được xác nhận.
- [ ] Quy trình critical đã qua UAT end-to-end.
- [ ] Approval, maker-checker và SoD đạt.
- [ ] Ngoại lệ và workaround có hướng dẫn, owner và evidence.
- [ ] Báo cáo trọng yếu được business xác nhận.

### Dữ liệu
- [ ] Snapshot, source key, target key và mapping version rõ.
- [ ] Master/reference data đủ và hợp lệ.
- [ ] AR/AP khớp partner, chứng từ, due date và amount.
- [ ] Inventory khớp location, quantity và value.
- [ ] Fixed asset khớp gross, accumulated depreciation và NBV.
- [ ] Bank khớp statement.
- [ ] GL và control account khớp subledger.
- [ ] Duplicate, rejected, missing và pending records có disposition.
- [ ] OFF-09 và các giao dịch sau cut-off được quản lý riêng.

### Hệ thống
- [ ] Production configuration và endpoint đã khóa.
- [ ] Job, batch và interface được kiểm thử.
- [ ] Queue, retry, duplicate và unknown được giám sát.
- [ ] SSO/MFA, role và privileged access đạt.
- [ ] Monitoring, alert, backup và restore đạt.
- [ ] Performance và recovery đáp ứng tiêu chí.
- [ ] Rollback trigger, performer và confirmer rõ.

### Con người
- [ ] Key user và backup đã được đào tạo.
- [ ] SOP và tài liệu hỗ trợ đã phát hành.
- [ ] Service desk, L2/L3 và vendor support sẵn sàng.
- [ ] Roster, contact tree và escalation đã diễn tập.
- [ ] Process Owner, Data Owner và Operations ký đúng phạm vi.
- [ ] Sponsor/Steering có thẩm quyền ra quyết định.

### Governance và quyết định
- [ ] Defect và residual risk được phân loại.
- [ ] Không còn blocker chưa xử lý hoặc chưa có disposition hợp lệ.
- [ ] Conditional Go có owner, expiry, trigger và approval.
- [ ] Decision deadline còn đủ cửa sổ rollback.
- [ ] Go/No-go được ghi vào decision log.
- [ ] Có hypercare plan và tiêu chí kết thúc.
- [ ] Bằng chứng được lưu và liên kết với Decision ID.

**Ghi nhớ:** Readiness phải được chứng minh trên bốn trụ cột quy trình, dữ liệu, hệ thống và con người. CD-09 cho thấy tổng Trial Balance 350/350 vẫn có thể che giấu khoản phải thu bị gán nhầm khách hàng; do đó phải đối chiếu theo khóa và đối tác. Trong lần diễn tập ban đầu, R2 dự kiến xác minh lúc 23:10 nhưng rollback cần 75 phút trước hạn 00:00, nên quyết định đúng là No-go và khôi phục trước hoặc tại 22:45. Chỉ xem xét Go ở lần diễn tập độc lập khi R2 và giao dịch thử hoàn tất trước 22:35, các số dư và quyền được xác nhận, kết nối và phục hồi đạt, nhân sự trực sẵn sàng, và OFF-09 được quản lý để nhập đúng một lần sau khi mở hệ thống.
