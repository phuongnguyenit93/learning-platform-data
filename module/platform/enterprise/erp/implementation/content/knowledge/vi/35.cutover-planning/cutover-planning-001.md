# Runbook chuyển đổi với nhiệm vụ, người làm và người xác nhận

## 1. Mục tiêu và bối cảnh cutover ERP

Cutover là giai đoạn chuyển từ hệ thống hoặc quy trình cũ sang hệ thống ERP mới theo một cửa sổ thời gian đã được phê duyệt. Trong cửa sổ này, dự án phải khóa hoặc kiểm soát giao dịch, dừng các tác vụ và giao diện có thể làm thay đổi dữ liệu nguồn, chụp số liệu tại thời điểm chốt, chuyển dữ liệu, đối chiếu, xác nhận khả năng vận hành và quyết định mở hệ thống.

**Runbook cutover** là tài liệu điều hành có thứ tự công việc, mốc bắt đầu/kết thúc, điều kiện đầu vào, người thực hiện, người xác nhận, bằng chứng cần lưu và tiêu chí Go/No-go. Runbook giúp mọi nhóm biết chính xác phải làm gì, ai có quyền xác nhận và khi nào phải dừng để quay lui.

Một kế hoạch chỉ liệt kê “backup, migrate, test, go-live” chưa đủ để điều hành. Mỗi bước cần xác định:
- Công việc cụ thể và thứ tự phụ thuộc.
- Người trực tiếp thực hiện (performer).
- Người kiểm tra/xác nhận độc lập (confirmer).
- Thời gian dự kiến và thời hạn cuối.
- Dữ liệu, hệ thống và quyền cần thiết.
- Bằng chứng hoàn thành.
- Điều kiện pass/fail và hành động nếu fail.
- Điểm quyết định tiếp tục, tạm dừng hoặc rollback.

Bài học thuộc chương **Kế hoạch cutover** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, runbook phải điều phối đồng thời dữ liệu, ứng dụng, tích hợp, phân quyền, người dùng, đối soát và hỗ trợ vận hành.

Sau bài học, người học có thể:
- Xây dựng runbook theo trình tự và dependency của cutover.
- Phân công performer, confirmer, approver và người ra quyết định.
- Kiểm soát freeze, dừng job/interface, snapshot và phục hồi.
- Điều phối chuyển master data, số dư và khoản mở theo thứ tự.
- Đối chiếu dữ liệu theo khóa nguồn, đối tác, chứng từ, số lượng và tiền.
- Phát hiện lỗi mapping dù tổng Trial Balance vẫn cân.
- Đưa ra Go/No-go theo thời gian còn lại của cửa sổ rollback.
- Quản lý giao dịch ngoại tuyến và ghi nhận đúng một lần sau khi mở hệ thống.
- Lưu bằng chứng, nhật ký và biên bản quyết định có thể truy vết.

**Phạm vi:** tình huống CD-09 dùng công ty giả lập CT09, VND, giờ Việt Nam, môi trường thử có thể đặt lại. Các giá trị được tính bằng triệu đồng trừ khi nêu đơn vị khác. Hai phương án chuyển đổi có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi để chồng dữ liệu hoặc sửa lỗi sau cutover.

## 2. Runbook, checklist và decision log

Ba loại tài liệu hỗ trợ nhau nhưng có mục đích khác nhau:

| Tài liệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Cutover plan | Cần làm những việc nào, theo mốc nào? | Timeline, dependency, resource |
| Cutover runbook | Ai thực hiện, ai xác nhận, làm ra sao? | Step-by-step task, command/procedure, evidence |
| Checklist | Từng điều kiện đã được kiểm tra chưa? | Freeze, backup, reconciliation, access |
| Issue/exception log | Điều gì không đạt và đang do ai xử lý? | Mapping mismatch, failed interface |
| Decision log | Ai quyết định tiếp tục, hoãn hoặc rollback? | Go/No-go, rationale, timestamp |
| Recovery/rollback plan | Khôi phục trạng thái vận hành như thế nào? | Restore, validation, reopen |

Runbook là tài liệu thao tác chính trong cửa sổ cutover. Không thay thế runbook bằng slide lịch trình hoặc biên bản họp.

## 3. Nguyên tắc thiết kế runbook

### 3.1. Một nguồn điều phối và một người chỉ huy

- Chỉ định một Cutover Manager/Lead điều phối timeline và cập nhật trạng thái.
- Mỗi workstream có một owner chịu trách nhiệm kết quả.
- Mỗi bước trọng yếu có người xác nhận độc lập.
- Chỉ người có thẩm quyền mới quyết định Go/No-go.
- Mọi thay đổi trình tự hoặc thời gian phải được ghi nhận.

Không để nhiều nhóm tự ý quyết định mở giao dịch hoặc chạy lại migration khi chưa có lệnh điều phối.

### 3.2. Không bỏ qua dependency

Ví dụ:
- Organization/reference data phải sẵn sàng trước khi tạo master phụ thuộc.
- Business Partner phải được map đúng trước khi nạp open AR/AP.
- Material, plant, warehouse và UOM phải hợp lệ trước khi nạp tồn kho.
- Asset master và cấu trúc khấu hao phải sẵn sàng trước khi nạp số dư tài sản.
- Bank account và statement reference phải được xác nhận trước khi đối chiếu tiền.
- User/role/scope phải được cấp và kiểm tra trước khi mở cho người dùng.

Trình tự cụ thể phụ thuộc công cụ và kiến trúc của phương án thử. Runbook phải thể hiện dependency thực tế, không chỉ xếp các bước theo tên module.

### 3.3. Tách người làm và người xác nhận

Người chạy job không tự xác nhận kết quả của chính job đó khi kiểm soát yêu cầu độc lập. Với số dư tài chính, tồn kho, quyền đặc quyền và quyết định rollback, phải chỉ rõ người xác nhận có thẩm quyền.

### 3.4. Một giao dịch chỉ được xử lý một lần

- Mỗi lượt migration có run ID và source key.
- Giữ mapping từ khóa nguồn đến khóa đích.
- Không nạp chồng dữ liệu khi chưa reset/đảo hợp lệ.
- Retry phải giữ tham chiếu gốc và kiểm tra trạng thái tại đích.
- Giao dịch ngoại tuyến phải có sổ theo dõi và người nhập sau mở lại.

### 3.5. Có điểm dừng và thời hạn rollback

Runbook phải tính ngược từ hạn mở lại hệ thống và thời gian cần để khôi phục, xác minh, dự phòng. Không chờ đến khi một bước kỹ thuật kết thúc nếu thời gian còn lại không đủ rollback an toàn.

## 4. Phạm vi và giả định của diễn tập CD-09

- Công ty: **CT09**.
- Tiền tệ: **VND**.
- Giờ: Việt Nam.
- Chốt dữ liệu nguồn: **20:00 ngày 30/09/2026**.
- Môi trường đích: môi trường thử có thể đặt lại.
- Hạn đưa hệ thống đã xác minh trở lại phục vụ: **00:00 ngày 01/10/2026**.
- Các giá trị trong bảng số dư: triệu đồng.
- Hai phương án chuyển đổi sử dụng công cụ và nhật ký riêng.
- Không chạy Migration Cockpit để nạp lại chồng dữ liệu vào hệ thống vừa chuyển đổi.
- Giao dịch thử sau R2 được chạy trên bản sao, không cộng vào snapshot lúc 20:00.
- Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55, được ghi sổ theo dõi và nhập đúng một lần sau khi mở giao dịch.

Runbook phải giữ đúng thời điểm chốt nguồn. Dữ liệu phát sinh sau 20:00 cần được quản lý như delta hoặc giao dịch ngoại tuyến theo quy trình đã chọn; không tự ý sửa snapshot gốc.

## 5. Cơ cấu vai trò và trách nhiệm

| Vai trò | Người thực hiện (performer) | Người xác nhận (confirmer) | Trách nhiệm |
|---|---|---|---|
| Cutover Manager | Điều phối và cập nhật runbook | Project Director/Steering delegate | Timeline, dependency, escalation |
| Source Data Owner | Chốt và cung cấp dữ liệu nguồn | Business Data Owner | Tính đầy đủ và trạng thái nguồn |
| Migration Lead | Chuẩn hóa, mapping, chạy load | Functional/Data Owner | Run ID, kết quả load, source-to-target |
| Finance Lead | Nạp AR/AP/GL và đối chiếu | Controller/Finance Owner | Công nợ, Trial Balance, bank |
| Warehouse Lead | Nạp và kiểm đếm tồn | Inventory Controller | Số lượng, vị trí, giá trị |
| Fixed Asset Owner | Nạp asset master và số dư | Finance/Asset Controller | Nguyên giá, hao mòn, NBV |
| Integration Lead | Dừng/mở interface, giám sát queue | Application Owner | Kết nối, message, retry, duplicate |
| ERP Technical Lead | Backup, restore, job và hệ thống | Infrastructure/Operations Lead | Khả năng phục hồi và sức khỏe kỹ thuật |
| Security Lead | Provision role và kiểm tra access | Security Owner/Process Owner | Quyền, SoD, tài khoản vận hành |
| Operations Lead | Chuẩn bị trực vận hành và hỗ trợ | Cutover Manager | Staffing, monitoring, support |
| Business Process Owner | Xác nhận quy trình và số liệu nghiệp vụ | Business Sponsor | Nghiệm thu nghiệp vụ |
| Steering Committee | Ra quyết định Go/No-go | Chủ tịch/người được ủy quyền | Quyết định cuối theo governance |

Tên cá nhân, số điện thoại, kênh liên hệ và người thay thế phải được điền trong bản runbook triển khai thật. Bài học chỉ quy định vai trò, không tự đặt tên người chịu trách nhiệm.

## 6. Cấu trúc một dòng runbook

Mỗi bước nên có các trường:

| Trường | Nội dung cần ghi |
|---|---|
| Step ID | Mã bước duy nhất |
| Workstream | Data, Finance, Warehouse, Integration, Security, Operations |
| Planned start/end | Thời gian dự kiến |
| Task | Hành động cụ thể |
| Preconditions | Điều kiện bắt đầu |
| Performer | Người trực tiếp thực hiện |
| Confirmer | Người kiểm tra độc lập |
| System/tool | Hệ thống hoặc công cụ được phép dùng |
| Input/reference | File, snapshot, batch, source key |
| Expected result | Trạng thái/số liệu phải đạt |
| Evidence | Log, report, screenshot, sign-off |
| Status | Not started, In progress, Pass, Fail, Blocked |
| Escalation/rollback | Owner và hành động khi fail |

Một bước không có expected result hoặc confirmer thì chưa đủ điều kiện đánh dấu hoàn tất.

## 7. Lịch tổng thể và các mốc không được vượt

### 7.1. Timeline của CD-09

| Thời gian | Hoạt động | Kết quả/bằng chứng |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi | Freeze log, snapshot, restore readiness |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master, số dư và khoản mở theo dependency | Migration logs, source-to-target mapping |
| 21:40–22:10 | Đối chiếu R1, phát hiện hai khóa khách hàng bị hoán đổi | Reconciliation report, defect record |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút, kiểm chứng lại mất 20 phút | Forecast R2 complete at 23:10 |
| 22:45 | Hạn quyết định cuối để còn đủ 75 phút rollback | Signed Go/No-go decision |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Service restoration deadline |

### 7.2. Vì sao 22:45 là mốc quyết định cuối?

Quay lui cần:
- Khôi phục: **45 phút**.
- Xác minh sau khôi phục: **15 phút**.
- Dự phòng: **15 phút**.

Tổng thời gian: 45 + 15 + 15 = **75 phút**.

Hạn đưa hệ thống trở lại phục vụ là 00:00. Vì vậy:

00:00 − 75 phút = **22:45**.

Nếu chờ đến 23:10 mới xác nhận R2, thời gian còn lại chỉ 50 phút, không đủ 75 phút rollback đã định. Vì vậy, không được chờ tới 23:10 trong lần diễn tập này.

## 8. Runbook trước cutover: readiness và phê duyệt

| Step | Task | Performer | Confirmer | Evidence/exit condition |
|---|---|---|---|---|
| PRE-01 | Chốt phạm vi pháp nhân, module, interface và dữ liệu | Cutover Manager | Business Sponsor | Scope baseline đã ký |
| PRE-02 | Chốt source snapshot time và quy tắc delta | Data Migration Lead | Data Owner | Snapshot/cut-off definition |
| PRE-03 | Kiểm kê job, batch, interface và kết nối cần dừng | Integration Lead | Application Owner | Interface inventory |
| PRE-04 | Xác nhận dependency và thứ tự load | Migration Lead | Functional Owners | Approved load sequence |
| PRE-05 | Kiểm tra mapping, required fields và source keys | Data Lead | Data Owners | Mapping validation report |
| PRE-06 | Xác nhận công cụ và log riêng cho từng phương án | Migration Lead | Cutover Manager | Run ID/tool/log register |
| PRE-07 | Xác nhận backup và khả năng restore | Technical Lead | Operations Lead | Restore readiness evidence |
| PRE-08 | Chuẩn bị role, quyền khẩn cấp và danh sách user | Security Lead | Security Owner | Access matrix/SoD approval |
| PRE-09 | Chốt người trực, escalation và contact tree | Operations Lead | Cutover Manager | Roster và contact tree |
| PRE-10 | Phê duyệt go/no-go criteria và rollback trigger | Cutover Manager | Steering Committee | Decision criteria signed |

Không bắt đầu cutover nếu chưa biết ai có quyền dừng hệ thống, ai được chạy load, ai xác nhận số liệu và ai ra quyết định cuối.

## 9. Giai đoạn 20:00–20:30: freeze, dừng giao dịch và chụp nguồn

### 9.1. Khóa giao dịch và dừng tác vụ

Performer: Operations Lead, Integration Lead và Application Owner theo từng hệ thống.

Confirmer: Cutover Manager và Process Owners.

Các bước:
1. Thông báo bắt đầu freeze theo lịch đã duyệt.
2. Chặn tạo/sửa giao dịch nghiệp vụ mới theo phạm vi.
3. Dừng batch/job có thể làm thay đổi dữ liệu nguồn.
4. Dừng hoặc đưa interface vào chế độ kiểm soát.
5. Kiểm tra queue, in-flight message và giao dịch đang xử lý.
6. Ghi nhận các giao dịch chưa hoàn tất vào exception/offline register.
7. Xác nhận không còn người dùng ghi dữ liệu ngoài kế hoạch.

Expected result: hệ thống nguồn không phát sinh thay đổi ngoài kiểm soát sau mốc chốt.

### 9.2. Chụp số dư nguồn lúc 20:00

Finance, Warehouse và Asset Owner thực hiện snapshot theo domain; Data Owner xác nhận.

Snapshot phải bao gồm:
- AR open items theo customer, invoice và due date.
- AP open items theo supplier và invoice.
- Inventory theo plant, warehouse, material, lot và quantity/value.
- Fixed asset theo asset ID, gross cost, accumulated depreciation và NBV.
- Bank balance theo tài khoản và sao kê đã đối chiếu.
- GL Trial Balance và các tài khoản kiểm soát.
- User/role/scope và trạng thái account nếu thuộc phạm vi migration.

Lưu snapshot ID, thời điểm, số dòng, tổng tiền, người trích xuất và checksum/hash nếu quy trình hỗ trợ.

### 9.3. Xác nhận khả năng phục hồi

Technical Lead thực hiện kiểm tra backup/restore readiness; Operations Lead xác nhận thời lượng và người trực.

Bằng chứng:
- Backup ID và timestamp.
- Vị trí lưu và quyền truy cập.
- Kết quả kiểm tra khả năng đọc/khôi phục.
- Hệ thống và dữ liệu thuộc phạm vi restore.
- Thời gian khôi phục dự kiến 45 phút.
- Người thực hiện và người xác nhận.

Không chỉ xác nhận “backup job success”; phải chứng minh bản phục hồi có thể sử dụng theo quy trình đã định.

## 10. Giai đoạn 20:30–21:40: chuẩn hóa khóa và nạp dữ liệu

### 10.1. Thứ tự phụ thuộc

Thứ tự logic tham khảo:
1. Organization, legal entity, plant, warehouse và cấu trúc tài khoản.
2. Currency, UOM, payment terms, calendar và reference data.
3. Business Partner/customer/supplier và các khóa liên kết.
4. Material, inventory attributes và fixed asset master.
5. Bank account reference đã xác minh.
6. Inventory quantity/value, asset balances và các số dư domain.
7. AR/AP open items theo partner và chứng từ.
8. GL opening/control balances theo thiết kế.
9. User/role/scope và cấu hình vận hành.
10. Kiểm tra interface/crosswalk và reconciliation.

Trình tự thực tế phải theo dependency của công cụ/phương án đã chọn. Không nạp open item trước khi target BP và khóa đối tác đã tồn tại, nếu hệ thống cần BP làm khóa tham chiếu.

### 10.2. Chuẩn hóa khóa nguồn

- Giữ nguyên source system và source key.
- Không loại bỏ phần phân biệt có ý nghĩa trong mã đối tác.
- Không rút A-09 và B-09 thành cùng một khóa 09.
- Dùng namespace và quy tắc normalization đã duyệt.
- Kiểm tra uniqueness trước khi tạo mapping.
- Lưu source key, target key, mapping version và run ID.
- Các candidate trùng hoặc thiếu thông tin phải đưa vào exception, không tự gán.

### 10.3. Công cụ và nhật ký riêng

CD-09 yêu cầu hai phương án có công cụ và nhật ký riêng:
- Mỗi phương án có run ID, input set, output log và reconciliation report riêng.
- Không trộn log của phương án này vào phương án kia.
- Không chạy hai phương án đồng thời trên cùng tập target records nếu có nguy cơ ghi chồng.
- Ghi rõ phương án nào đang là phương án được đánh giá.
- Không dùng Migration Cockpit để nạp lại dữ liệu chồng vào hệ thống vừa chuyển đổi.
- Nếu cần thử lại, dùng môi trường có thể đặt lại hoặc thủ tục reset/reverse hợp lệ đã được phê duyệt.

## 11. Baseline số dư CD-09 lúc 20:00

### 11.1. Dữ liệu nguồn và đích đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

### 11.2. Trial Balance

Bên Nợ:
- Phải thu: 130.
- Tồn kho: 60.
- Nguyên giá tài sản: 120.
- Tiền gửi: 40.

Tổng Nợ: 130 + 60 + 120 + 40 = **350**.

Bên Có:
- Hao mòn lũy kế: 30.
- Phải trả: 70.
- Vốn: 250.

Tổng Có: 30 + 70 + 250 = **350**.

Trial Balance cân ở mức tổng thể. Tuy nhiên, chỉ cân tổng không đủ chứng minh mapping đúng.

### 11.3. Quy tắc không đếm trùng

- Dòng FA-01 thể hiện NBV 90 = gross cost 120 − accumulated depreciation 30. Không ghi thêm 90 vào GL như một khoản tài sản thứ hai.
- Nếu asset subledger đã nạp gross cost 120 và accumulated depreciation 30, không cộng thêm NBV 90 vào tổng tài khoản.
- Nếu open AR/AP đã tạo số dư trong tài khoản kiểm soát, không nạp thêm số dư tổng tương ứng lần nữa.
- Nếu inventory subledger đã nạp 60 và GL opening đã phản ánh 60, không post thêm một lần inventory control.
- Bank balance 40 phải khớp sao kê đã đối chiếu, không cộng lại từ một nguồn khác.

## 12. Đối soát R1: phát hiện mapping khách hàng bị hoán đổi

### 12.1. Lỗi chuẩn hóa và ghép nhầm

Ở lượt R1:
- Bước chuẩn hóa rút A-09 và B-09 thành cùng khóa 09.
- Bảng ánh xạ bị sửa tay.
- AR-01 bị ghép nhầm sang BP-B.
- AR-02 bị ghép nhầm sang BP-A.

Kết quả thực tế:
- BP-A nhận AR-02 = 50, trong khi đúng phải là 80.
- BP-B nhận AR-01 = 80, trong khi đúng phải là 50.

### 12.2. Variance theo đối tác

Quy ước variance = đích − nguồn đúng:

| Đối tác | Số đúng | R1 thực tế | Variance |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| **Tổng AR** | **130** | **130** | **0** |

Tổng AR vẫn là 130 và Trial Balance vẫn cân 350/350. Tuy nhiên:
- Khóa nguồn bị ánh xạ sai.
- Khoản quá hạn của A-09 bị gắn sang BP-B.
- Báo cáo tuổi nợ và trách nhiệm thu hồi sai đối tác.
- Không thể ký nghiệm thu chỉ dựa trên tổng AR hoặc Trial Balance.

### 12.3. Điều kiện kết luận R1 fail

R1 phải bị đánh dấu fail vì có sai lệch theo khóa và đối tác. Không chấp nhận variance -30/+30 chỉ vì tổng variance bằng 0. Không được ký số liệu R1.

## 13. Xử lý lỗi R1 và chuẩn bị R2

### 13.1. Giữ nguyên bằng chứng R1

Migration Lead:
- Giữ run ID và toàn bộ log R1.
- Đánh dấu hai dòng AR bị ghép sai.
- Lưu source key, target key sai và target key đúng.
- Lưu reconciliation report theo BP-A/BP-B.
- Ghi defect ID, thời điểm phát hiện và người thực hiện.
- Không xóa log hoặc sửa đè kết quả R1.

Confirmer: Finance/Data Owner xác nhận sai lệch và mapping đúng.

### 13.2. Reset hoặc reverse hợp lệ

Trên môi trường thử có thể đặt lại:
- Xác định các chứng từ/bản ghi do R1 tạo.
- Dùng thủ tục reset/rollback được thiết kế hoặc reverse đúng quy tắc.
- Xác nhận target không còn hai khoản AR sai.
- Kiểm tra không xóa nhầm dữ liệu ngoài run R1.
- Chụp trạng thái sau reset và lưu bằng chứng.

Không nạp chồng hai khoản mới lên hai khoản sai. Không dùng Migration Cockpit để ghi đè lại dữ liệu trong hệ thống vừa chuyển đổi.

### 13.3. Sửa mapping và chạy R2

Mapping đúng:
- AR-01 → BP-A.
- AR-02 → BP-B.

R2 phải:
- Dùng cùng input đã được xác nhận.
- Có run ID mới.
- Tạo đúng một dòng cho mỗi source key.
- Giữ due date và trạng thái quá hạn đúng đối tác.
- Không tạo duplicate.
- Có log và reconciliation report riêng.
- Được người khác với người chạy xác nhận.

### 13.4. Nhánh thử thiếu trường BP-B

Đây là nhánh độc lập:
- Bỏ trường bắt buộc của BP-B.
- Xác nhận đối tượng bị từ chối.
- Ghi error và dependency bị ảnh hưởng.
- Bổ sung trường hợp lệ.
- Chạy lại theo thứ tự phụ thuộc.
- Xác nhận không có bản ghi BP-B thiếu trường hoặc AR-02 orphan.

Không cộng dữ liệu của nhánh thiếu trường vào R2 chuẩn.

## 14. Đối soát sau R2 theo từng domain

| Domain | Kiểm tra | Expected result |
|---|---|---|
| AR | Partner, invoice, due date, amount | AR-01/BP-A = 80 overdue; AR-02/BP-B = 50 not due |
| AP | Supplier, open item, amount | AP-01/BP-C = 70 unpaid |
| Inventory | Plant/location/material/lot/quantity/value | PL1/K01/M01/L01 = 100 chiếc, 60 triệu |
| Fixed Asset | Asset ID, gross, accumulated depreciation, NBV | TS-01: 120 − 30 = 90 |
| Bank | Account reference và statement reconciliation | NH-01 = 40 |
| GL | Control accounts và Trial Balance | Nợ 350, Có 350 |
| Security | User, role, company/site scope | Đúng quyền, không có quyền dư |
| Integration | Queue, message, connection, reference | Không còn message trọng yếu chưa xử lý |

Đối soát phải thực hiện theo:
- Khóa nguồn và khóa đích.
- Đối tác và chứng từ.
- Số lượng, đơn vị và giá trị.
- Ngày đến hạn và trạng thái.
- Tài khoản kiểm soát.
- Tổng số dòng và tổng tiền.
- Exception và disposition.

Không chỉ so tổng. Với khoản mở, không cho phép lệch khóa, số lượng hoặc tiền trong bài thử.

## 15. Giao dịch thử thu 20 triệu trên bản sao sau R2

### 15.1. Mục tiêu

Sau R2, tạo một bản sao có thể đặt lại để thử thu **20 triệu đồng** cho AR-01. Mục tiêu là xác nhận luồng AR, bank và GL sau khi dữ liệu đã map đúng.

### 15.2. Kết quả mong đợi

| Chỉ tiêu | Trước giao dịch thử | Sau thu thử |
|---|---:|---:|
| BP-A / AR-01 | 80 | 60 |
| BP-B / AR-02 | 50 | 50 |
| Bank NH-01 | 40 | 60 |
| Tổng AR | 130 | 110 |
| Tổng tiền tăng | — | +20 |

Giao dịch thu thử phải:
- Tham chiếu đúng AR-01/BP-A.
- Không thu nhầm AR-02/BP-B.
- Tăng tiền gửi từ 40 lên 60.
- Lưu receipt, bank reference và clearing evidence.
- Chỉ thực hiện một lần trong bản sao.

### 15.3. Không cộng vào snapshot chốt nguồn

Giao dịch thu 20 triệu là phép thử sau R2 trên bản sao. Không cộng vào biên bản số dư nguồn lúc 20:00 ngày 30/09. Không dùng kết quả bản sao thay thế số liệu baseline đã chụp.

## 16. Giao dịch ngoại tuyến OFF-09

### 16.1. Ghi nhận trong thời gian freeze

OFF-09 phát sinh lúc **21:55**, trong cửa sổ chuyển đổi. Khi hệ thống đang khóa:
- Ghi nhận vào offline register được phê duyệt.
- Cấp mã theo dõi duy nhất.
- Ghi thời điểm phát sinh, người tạo, khách hàng, hàng hóa, số lượng và giá trị.
- Lưu chứng từ/đề nghị gốc.
- Ghi rõ trạng thái chưa nhập ERP.
- Chỉ định người chịu trách nhiệm và người kiểm tra.

Không nhập vào cả hệ thống cũ và hệ thống mới. Không đưa OFF-09 vào snapshot nguồn 20:00.

### 16.2. Nhập sau khi mở lại

Sau khi quyết định hệ thống nào là hệ thống được chọn và mở giao dịch:
1. Đối chiếu OFF-09 với offline register.
2. Kiểm tra chưa có chứng từ ERP nào được tạo.
3. Kiểm tra customer/material/price/stock và quyền.
4. Nhập đúng một lần vào hệ thống được chọn.
5. Gắn reference OFF-09 vào chứng từ đích.
6. Người khác xác nhận kết quả.
7. Đánh dấu offline register đã nhập và lưu target document ID.
8. Đối chiếu báo cáo sau mở lại.

Nếu đã có chứng từ tại đích, không tạo thêm; tra cứu và liên kết kết quả hiện hữu.

## 17. Quyết định Go/No-go trong cửa sổ CD-09

### 17.1. Trạng thái tại 22:10

- R1 đã phát hiện hai khóa khách hàng bị hoán đổi.
- Finance không ký số liệu R1.
- Sửa và chạy R2 ước lượng 40 phút.
- Xác minh lại ước lượng 20 phút.
- R2 chỉ có thể được xác nhận lúc **23:10** theo ước lượng ban đầu.
- Rollback cần 75 phút.
- Hạn mở lại hệ thống là 00:00.

### 17.2. Quyết định cuối

Tại 22:45, hệ thống phải bắt đầu rollback nếu chưa có dữ liệu đã xác minh và đủ điều kiện tiếp tục. Với ước lượng R2 23:10, không còn đủ thời gian rollback nếu tiếp tục chờ.

Kết quả mong đợi của diễn tập:
- Trưởng vận hành báo không còn đủ cửa sổ dự phòng.
- Chủ nghiệp vụ không ký số liệu R1.
- Ban chỉ đạo quyết định hoãn.
- Bắt đầu khôi phục trước hoặc tại 22:45.
- Không chờ đến 23:10.
- Khôi phục hoàn tất trong 45 phút, xác minh 15 phút và giữ 15 phút dự phòng trước 00:00.

### 17.3. Quyền quyết định

- Migration/Data Lead báo tình trạng dữ liệu và lỗi.
- Finance, Warehouse và Asset Owner xác nhận domain của mình.
- Operations Lead báo khả năng phục hồi và thời gian còn lại.
- Cutover Manager tổng hợp khuyến nghị.
- Business Sponsor/Steering Committee quyết định cuối.
- Không một kỹ sư hoặc một workstream tự tuyên bố Go khi Process Owner chưa ký số liệu.

## 18. Runbook rollback và khôi phục dịch vụ

| Step | Task | Performer | Confirmer | Expected result |
|---|---|---|---|---|
| RB-01 | Phát lệnh No-go và dừng hoạt động load mới | Cutover Manager/Technical Lead | Steering delegate | Có decision timestamp |
| RB-02 | Dừng job/interface đang chạy theo thứ tự an toàn | Integration/Operations | Application Owner | Không phát sinh thêm dữ liệu |
| RB-03 | Ghi nhận run ID và trạng thái giao dịch cuối | Migration Lead | Data Owner | Có danh sách in-flight/partial |
| RB-04 | Khôi phục bản nguồn theo backup đã xác nhận | Technical Lead | Operations Lead | Hệ thống nguồn phục hồi |
| RB-05 | Kiểm tra dịch vụ, database và kết nối | Operations Lead | Technical/Application Owner | Technical health pass |
| RB-06 | Đối chiếu số dư và giao dịch nguồn | Finance/Warehouse/Asset Owner | Controller/Domain Owners | Số liệu khớp snapshot |
| RB-07 | Kiểm tra user, role, interface và job | Security/Integration | Security/Application Owner | Quyền và kết nối đúng |
| RB-08 | Mở lại giao dịch theo lệnh | Operations Lead | Cutover Manager | Người dùng được thông báo |
| RB-09 | Theo dõi backlog, OFF-09 và giao dịch phát sinh | Operations/Business Owners | Cutover Manager | Không bỏ sót/nhập trùng |
| RB-10 | Lập biên bản rollback và action plan | Cutover Manager | Steering/Business Sponsor | Có sign-off và lịch diễn tập lại |

Không mở giao dịch chỉ vì máy chủ đã khởi động. Phải hoàn tất xác minh dữ liệu, quyền, kết nối và khả năng xử lý giao dịch.

## 19. Runbook cho lần diễn tập độc lập tiếp theo

Ở lần diễn tập tiếp theo:
- Dùng môi trường thử có thể đặt lại.
- Dùng đúng công cụ và nhật ký của phương án được chọn.
- Chạy R2 với mapping đúng.
- Xác nhận R2 và giao dịch thử hoàn tất trước **22:35**.
- Đối chiếu từng khóa AR, AP, inventory, asset và bank.
- Kiểm tra phân quyền và SoD.
- Kiểm tra kết nối, job, interface và queue.
- Xác nhận khả năng phục hồi.
- Xác nhận người trực và đường escalation.
- Chỉ đề xuất Go sau khi các domain owner ký.

Mốc 22:35 là điều kiện của lần diễn tập độc lập; không dùng nó để thay đổi kết quả timeline của lần diễn tập ban đầu. Giao dịch thu 20 triệu chỉ chạy trên bản sao và phải được tách khỏi snapshot.

## 20. Bằng chứng, nhật ký và biên bản bàn giao

### 20.1. Bộ bằng chứng tối thiểu

- Cutover run ID và phương án/công cụ sử dụng.
- Source snapshot ID và timestamp.
- Backup/restore evidence.
- Freeze log và interface/job stop log.
- Mapping file/version và exception list.
- R1 log và reconciliation report.
- Reset/reverse evidence.
- R2 log và reconciliation report.
- Trial transaction evidence.
- Security/access test.
- Interface/queue status.
- OFF-09 offline register và target reference sau nhập.
- Go/No-go/rollback decision log.
- Sign-off theo domain.

### 20.2. Hai loại hồ sơ phải phân biệt

**Nhật ký kỹ thuật** ghi:
- Job, tool, batch, timestamp, response, error, retry, run ID.
- Người chạy, môi trường và phiên bản.
- Backup, restore, interface và queue.

**Biên bản nghiệp vụ/quyết định** ghi:
- Số liệu nguồn và đích.
- Khóa sai và khóa đúng.
- Variance theo partner/domain.
- Người xác nhận số liệu.
- Lý do Go/No-go/rollback.
- Phạm vi, điều kiện và người có thẩm quyền ký.

Không dùng log kỹ thuật thay cho xác nhận nghiệp vụ. Không dùng biên bản quyết định thay cho bằng chứng hệ thống đã chạy.

### 20.3. Bàn giao theo CD-09

- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký lượng và giá trị tồn.
- Trưởng vận hành xác nhận thời gian và khả năng phục hồi.
- Ban chỉ đạo ký quyết định cuối.
- Theo dõi OFF-09, tác vụ nền, giao diện và số dư sau khi mở lại.
- Lưu mã lượt chạy, thời điểm, khóa sai/đúng, báo cáo chênh lệch trước/sau, người thực hiện và người kiểm tra.

## 21. Quản lý giao dịch sau khi mở hệ thống

Sau khi mở lại:
- Kiểm tra các batch/job được phép chạy.
- Mở interface theo thứ tự đã duyệt.
- Kiểm tra backlog và dead-letter.
- Đối chiếu các giao dịch phát sinh trong thời gian freeze.
- Nhập OFF-09 đúng một lần.
- Kiểm tra số dư AR/AP/Inventory/Asset/Bank.
- Kiểm tra quyền người dùng và service account.
- Theo dõi lỗi, thời gian phản hồi và các giao dịch chưa rõ kết quả.
- Có war room và owner trực trong giai đoạn hypercare.
- Ghi nhận mọi điều chỉnh sau cutover bằng chứng từ và approval hợp lệ.

Không mở đồng thời hệ thống cũ và mới cho cùng một loại giao dịch nếu chưa có quy tắc phân vùng nguồn ghi (system of record). Tránh dual-write và xử lý trùng.

## 22. Mẫu bảng điều hành trạng thái cutover

| Step ID | Task | Performer | Confirmer | Planned time | Actual time | Status | Evidence/Issue |
|---|---|---|---|---|---|---|---|
| PRE-07 | Backup/restore readiness | Technical Lead | Operations Lead | Trước 20:00 | Ghi thực tế | Pending | Backup/restore ID |
| CUT-01 | Freeze và dừng job/interface | Operations/Integration | Cutover Manager | 20:00–20:30 | Ghi thực tế | Pending | Freeze log |
| CUT-02 | Snapshot nguồn | Domain Data Owners | Finance/Data Owner | 20:00–20:30 | Ghi thực tế | Pending | Snapshot ID |
| CUT-03 | Normalize và load | Migration Lead | Functional Owners | 20:30–21:40 | Ghi thực tế | Pending | Run ID/log |
| REC-01 | Reconcile R1 | Finance/Data Owners | Controller | 21:40–22:10 | Ghi thực tế | Pending | Variance report |
| DEC-01 | Go/No-go decision | Cutover Manager | Steering | Không muộn hơn 22:45 | Ghi thực tế | Pending | Decision ID |
| RB-01 | Restore nếu No-go | Technical/Operations | Operations Lead | Bắt đầu trước/đúng 22:45 | Ghi thực tế | Pending | Restore evidence |
| POST-01 | Reopen and monitor | Operations Lead | Cutover Manager | Sau xác minh | Ghi thực tế | Pending | Health/reconciliation |

Bản triển khai thật phải thay “Ghi thực tế” bằng timestamp, tên người và evidence reference sau khi chạy. Không điền trước kết quả pass khi công việc chưa thực hiện.

## 23. Các lỗi runbook thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chỉ ghi task, không ghi performer/confirmer | Không rõ ai chịu trách nhiệm | Gán vai trò làm và xác nhận riêng |
| Chỉ dựa vào Trial Balance tổng | Mapping sai partner vẫn bị bỏ sót | Đối chiếu theo khóa, partner và chứng từ |
| Nạp open item rồi nạp lại control balance | Double count | Phân biệt subledger và control account |
| Ghi NBV 90 thêm ngoài gross/accumulated depreciation | Tài sản bị ghi trùng | Giữ gross 120, accumulated 30, NBV 90 |
| Dùng chung tool/log cho hai phương án | Mất khả năng truy vết | Run ID, công cụ và log riêng |
| Nạp chồng dữ liệu sau khi đã chuyển đổi | Duplicate và sai số dư | Reset/reverse trên môi trường thử; không reload vào hệ thống đã chuyển |
| Sửa mapping nhưng xóa log R1 | Mất audit | Giữ R1, đánh dấu sai, chạy R2 riêng |
| Không tính ngược rollback | Mất cửa sổ phục hồi | Chốt decision deadline theo thời gian khôi phục |
| Chờ R2 đến 23:10 | Không đủ 75 phút rollback | Quyết định trước/đúng 22:45 |
| Nhập OFF-09 vào snapshot 20:00 | Sai baseline và có thể ghi trùng | Offline register, nhập một lần sau mở |
| Mở hệ thống khi chỉ technical health pass | Dữ liệu/quyền chưa được xác minh | Cần cả technical và business sign-off |
| Không theo dõi queue sau reopen | Giao dịch bị bỏ sót hoặc xử lý lặp | Reconcile backlog và business references |

## 24. Checklist nghiệm thu runbook cutover

- [ ] Scope, ngày giờ, timezone, pháp nhân và hệ thống được xác định.
- [ ] Có Cutover Manager và người thay thế.
- [ ] Mỗi task có performer, confirmer, planned time và expected result.
- [ ] Dependency và thứ tự load được phê duyệt.
- [ ] Source snapshot và cut-off được xác nhận.
- [ ] Freeze, job stop và interface stop có người thực hiện/xác nhận.
- [ ] Backup có bằng chứng restore readiness.
- [ ] Hai phương án có công cụ, run ID và log riêng.
- [ ] Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.
- [ ] Mapping giữ source key và target key, có uniqueness validation.
- [ ] AR/AP được đối chiếu theo partner, chứng từ và due date.
- [ ] Inventory được đối chiếu theo plant/location/material/quantity/value.
- [ ] Fixed asset đối chiếu gross, accumulated depreciation và NBV.
- [ ] Bank balance khớp statement đã đối chiếu.
- [ ] Trial Balance Nợ/Có khớp nhưng cũng có đối soát chi tiết.
- [ ] R1 log được giữ; sai lệch có defect và owner.
- [ ] Reset/reverse trước R2 có bằng chứng.
- [ ] R2 tạo đúng một dòng cho mỗi source key.
- [ ] Nhánh thiếu required field được test riêng.
- [ ] Giao dịch thử 20 triệu chạy trên bản sao và không nhập vào snapshot.
- [ ] OFF-09 có offline register và được nhập đúng một lần sau mở.
- [ ] Rollback duration 75 phút được kiểm chứng.
- [ ] Decision deadline 22:45 được đưa vào runbook.
- [ ] Không chờ kết quả R2 dự kiến 23:10 khi cửa sổ rollback không còn đủ.
- [ ] Lần diễn tập tiếp theo hoàn tất R2 và trial trước 22:35.
- [ ] Access, SoD, connectivity, recovery và on-call staffing được xác nhận.
- [ ] Có decision log Go/No-go/rollback.
- [ ] Finance, Warehouse, Operations và Steering ký đúng phạm vi.
- [ ] Có kế hoạch mở job/interface, theo dõi queue và hypercare.
- [ ] Bằng chứng kỹ thuật và biên bản nghiệp vụ được lưu riêng, liên kết được với nhau.

**Ghi nhớ:** Runbook cutover phải biến kế hoạch thành các bước có người làm, người xác nhận, thời hạn, bằng chứng và điều kiện dừng. CD-09 cho thấy tổng Trial Balance có thể vẫn cân dù khoản phải thu bị gán nhầm khách hàng; do đó phải đối chiếu theo khóa và đối tác. Khi R2 chỉ có thể xác minh lúc 23:10 nhưng rollback cần 75 phút trước hạn 00:00, quyết định cuối phải được đưa ra trước hoặc tại 22:45. OFF-09 được ghi nhận ngoại tuyến và nhập đúng một lần sau khi mở hệ thống, không cộng vào snapshot 20:00.
