# Biên bản xác nhận dữ liệu kèm bằng chứng có thể truy vết

## 1. Mục tiêu

Trong dịch vụ ERP_IMPLEMENTATION, biên bản xác nhận dữ liệu ghi nhận phạm vi, tiêu chí, kết quả đối soát, bằng chứng, ngoại lệ, người chịu trách nhiệm và quyết định chấp nhận. Hồ sơ phải nối được dữ liệu nguồn, mapping, lượt nạp, bản ghi đích, báo cáo đối soát và chữ ký nghiệp vụ.

Một thông báo load completed hoặc tổng số dư cân bằng chưa đủ để ký. Dữ liệu có thể giữ nguyên tổng giá trị nhưng gán nhầm khách hàng, nhà cung cấp, tài khoản hoặc vị trí. Do đó, biên bản phải truy vết từ tổng số xuống từng đối tượng và ngược lại.

## 2. Phân biệt các hồ sơ

| Hồ sơ | Chứng minh điều gì? | Nội dung |
|---|---|---|
| Technical run log | Hệ thống đã chạy gì? | Run ID, batch, thời điểm, số dòng đọc/nạp/từ chối, lỗi và retry. |
| Reconciliation report | Nguồn và đích khớp đến đâu? | Control totals, record-level match, mapping và exception. |
| Business sign-off | Chủ nghiệp vụ chấp nhận điều gì? | Phạm vi, tiêu chí, bằng chứng, ngoại lệ và chữ ký. |
| Decision minutes | Dự án quyết định gì? | Go/no-go, hoãn, rollback, lý do và người quyết định. |

Log kỹ thuật không chứng minh dữ liệu đúng về nghiệp vụ. Báo cáo đối soát không tự cấp thẩm quyền chấp nhận. Biên bản quyết định không thay thế bằng chứng chi tiết.

## 3. Sáu câu hỏi truy vết

Một bằng chứng cần trả lời:
1. What: đối tượng, dữ liệu hoặc tiêu chí nào được kiểm tra?
2. Where: hệ thống, báo cáo, file hoặc môi trường nào là nguồn?
3. When: trích xuất, xử lý, nạp và xác nhận lúc nào, theo timezone nào?
4. How: mapping, transformation, rule, version và run ID nào đã dùng?
5. Who: ai thực hiện, kiểm tra, sở hữu và phê duyệt?
6. Result: khớp/lệch ra sao, ngoại lệ và quyết định cuối là gì?

~~~mermaid
flowchart LR
    A["Source snapshot"] --> B["Mapping and transformation"]
    B --> C["Migration run"]
    C --> D["Target records"]
    D --> E["Reconciliation report"]
    E --> F["Exception and evidence register"]
    F --> G["Business sign-off"]
    G --> H["Go / No-go decision"]
~~~

Mỗi dòng chênh lệch phải dẫn tới source record, target record, mapping row và run ID. Giữ nguyên snapshot và log cũ; không ghi đè R1 bằng R2. Nếu dùng checksum/hash, lưu thuật toán, giá trị và artifact được kiểm tra.

## 4. Phạm vi và cut-off

Biên bản ghi module/process, pháp nhân, company code, ledger, plant/warehouse, currency, kỳ, loại đối tượng, hệ thống nguồn/đích, môi trường và phạm vi loại trừ. Ghi rõ ai sở hữu dữ liệu và ai phê duyệt.

Snapshot cần ngày giờ, timezone, bộ lọc, trạng thái freeze, kỳ kế toán, số dòng, số lượng, giá trị, người trích xuất và source artifact ID. Phân biệt số dư tại cut-off với giao dịch phát sinh trong freeze hoặc sau khi mở hệ thống.

Không cộng giao dịch phát sinh sau cut-off vào opening snapshot. Nếu có late transaction, lập danh sách riêng, xác định hệ thống ghi, người nhập, reference và bằng chứng chỉ ghi một lần.

## 5. Đơn vị đối soát

Đơn vị đối soát là tổ hợp khóa xác định duy nhất một đối tượng nghiệp vụ, không nhất thiết là một dòng file.

| Miền | Khóa/chiều cần đối chiếu |
|---|---|
| AR | Source item, customer/partner, company code, document, due date, currency. |
| AP | Source item, vendor, company code, document, due date, currency. |
| Inventory | Item, plant, warehouse, location, lot/serial, status, ownership, UOM. |
| Fixed assets | Asset ID, component/subnumber, company code, depreciation area. |
| Bank | Account, currency, statement date/reference, balance. |
| GL | Ledger, account, company code, currency, debit/credit. |

Nếu khóa nguồn không duy nhất, phải bổ sung chiều phân biệt hoặc mapping key có kiểm soát. Không rút gọn mã làm mất tính duy nhất.

## 6. Evidence Register

Evidence Register là danh mục bằng chứng được dùng trong đợt đối soát. Mỗi artifact có Evidence ID duy nhất để biên bản và exception dẫn chiếu.

| Trường | Ý nghĩa |
|---|---|
| Evidence ID | Mã duy nhất. |
| Evidence type | Source snapshot, mapping, run log, target extract, report, approval, test. |
| Description/scope | Nội dung, module, pháp nhân, kỳ và đối tượng. |
| Source/target | Hệ thống và môi trường. |
| File/document reference | URI hoặc mã artifact trong kho được kiểm soát. |
| Version/run ID | Phiên bản mapping, script hoặc lượt chạy. |
| Timestamp/timezone | Thời điểm tạo/trích xuất. |
| Owner/preparer/reviewer | Người sở hữu, lập và kiểm tra. |
| Integrity reference | Checksum/hash hoặc version control. |
| Classification/retention | Mức nhạy cảm và thời hạn lưu. |
| Related exception/sign-off | Các mã sai lệch và biên bản sử dụng. |

Ví dụ: EV-SRC-001 là snapshot nguồn; EV-MAP-001 là mapping R1; EV-RUN-R1 là log R1; EV-REC-R1 là báo cáo R1; EV-MAP-002 là mapping sửa; EV-RUN-R2 và EV-REC-R2 là bằng chứng lượt R2; EV-SIGN-001 là xác nhận nghiệp vụ. ID là ví dụ, dự án phải sinh mã duy nhất.

Không nhúng toàn bộ dữ liệu nhạy cảm vào biên bản. Lưu artifact trong kho có kiểm soát và dẫn chiếu bằng Evidence ID, URI hoặc mã tài liệu.

## 7. Mapping và transformation evidence

Bảng mapping cần source key, target key, object, rule chuẩn hóa, lookup, transformation, trường bắt buộc, cách xử lý null/duplicate/invalid/unmatched, version, ngày hiệu lực, người tạo/reviewer/approver và lịch sử thay đổi.

Giữ source ID nguyên vẹn. Ví dụ A-09 và B-09 không được cùng chuẩn hóa thành 09. Nếu đích dùng khóa khác, lưu source ID như external reference và tạo mapping được kiểm soát.

Mỗi transformation quan trọng cần ví dụ trước/sau, điều kiện áp dụng, số dòng bị ảnh hưởng, uniqueness/collision test, kết quả validation và cách reset/reverse trong môi trường thử. Lưu cả mapping thực tế R1 đã chạy, không chỉ bản mapping cuối cùng.

## 8. Control totals và record-level reconciliation

Đối soát tổng phát hiện sai lệch quy mô lớn; đối soát từng dòng phát hiện sai đối tượng.

Control totals gồm source/target count, loaded/rejected/skipped/pending, quantity theo UOM, amount theo currency, số dư Nợ/Có theo account/ledger, số đối tác, duplicate và unmatched.

Record-level so source key với target key, partner/item/asset/account, document reference, due/value/transaction date, currency, amount, quantity/UOM, status, ownership và organization assignment.

Hai khoản AR có thể bị hoán đổi khách hàng nhưng tổng vẫn bằng nhau. Khoản quá hạn có thể bị gán nhầm đối tác trong khi GL cân. Vì vậy, tổng cân bằng là điều kiện cần; không thay thế đối soát định danh và từng open item.

## 9. Quy ước chênh lệch và tolerance

Dùng một quy ước thống nhất: chênh lệch = giá trị đích trừ giá trị nguồn. Delta bằng 0 là khớp trường đang so; dương là đích cao hơn; âm là đích thấp hơn.

Tính riêng chênh lệch số dòng, quantity, amount, currency, partner, account và status. Không bù trừ giữa hai đối tác hoặc hai tài khoản để đưa tổng về 0.

Tolerance phải được phê duyệt trước khi chạy: trường nào phải khớp tuyệt đối, rounding, FX, ngưỡng warning/blocker, người có quyền chấp nhận và deadline. Không đặt tolerance sau khi thấy lỗi. Sai khóa định danh, partner, quantity hoặc amount của open item thường cần xử lý như lỗi trọng yếu theo tiêu chí dự án.

| Kết quả | Ý nghĩa |
|---|---|
| PASS | Đạt tất cả tiêu chí trong phạm vi. |
| PASS WITH APPROVED EXCEPTION | Ngoại lệ được phê duyệt, có owner/deadline/kiểm soát bù đắp. |
| FAIL | Lỗi chưa xử lý hoặc vượt tolerance. |
| NOT TESTED | Chưa thực hiện hoặc thiếu bằng chứng. |
| BLOCKED | Chưa kiểm tra được do phụ thuộc hoặc quyền. |

NOT TESTED và BLOCKED không được diễn giải thành PASS.

## 10. Exception Register

Mỗi sai lệch có Exception ID, source/target key, run ID, mapping version, evidence reference, expected/actual, delta, loại lỗi, severity, impact, owner, reviewer, root cause, corrective/preventive action, deadline, trạng thái và closure evidence.

Critical có thể gồm sai pháp nhân, partner, account, quyền hoặc số dư trọng yếu. High ảnh hưởng quy trình/báo cáo trọng yếu. Medium có phạm vi hẹp và kiểm soát bù đắp được duyệt. Low có thể là lỗi trình bày nhưng vẫn cần owner.

Chỉ đóng exception khi nguyên nhân được xác định, xử lý được duyệt, có bằng chứng sau sửa, đối soát lại phạm vi ảnh hưởng và reviewer độc lập xác nhận. Không hạ severity chỉ để đáp ứng lịch cutover.

## 11. Cấu trúc biên bản chính

Biên bản nên có:
1. Document control: ID, version, ngày lập, trạng thái, người lập.
2. Purpose/scope: module, pháp nhân, kỳ, loại dữ liệu, phạm vi loại trừ.
3. Source cut-off: ngày/giờ/timezone, snapshot ID, trạng thái freeze.
4. Target/run: môi trường, run ID, batch, mapping/script version.
5. Reconciliation criteria: khóa, trường, công thức, tolerance, PASS criteria.
6. Summary: count, quantity, amount, control totals.
7. Record-level: source/target key, partner, document, due date, dimension.
8. Exceptions: ID, severity, impact, owner, action, status.
9. Evidence index: ID, type, version, reference, owner.
10. Decision: accept, accept with conditions, reject, defer, rollback.
11. Sign-off: preparer, reviewer, data owner, process owner, authority.
12. Post-cutover: late transactions, interface, monitoring, deadline, owner.

Bản ký phải trỏ đúng phiên bản báo cáo và evidence register. Nếu cần sửa, phát hành revision mới, ghi lý do và giữ bản cũ.

## 12. Ký xác nhận và phân tách trách nhiệm

| Vai trò | Phạm vi xác nhận |
|---|---|
| Migration Lead | Phạm vi nạp, mapping, run ID, số dòng và log. |
| Reconciliation Lead | Phương pháp, tiêu chí, báo cáo và exception. |
| Finance/AR/AP/GL Owner | Công nợ, trial balance, tài khoản và cut-off tài chính. |
| Warehouse/Inventory Owner | Số lượng, vị trí, UOM, status và giá trị tồn. |
| Asset Accounting Owner | Asset master, gross, accumulated depreciation và NBV nếu thuộc scope. |
| Operations Lead | Thời gian, interface, nhân sự trực và phục hồi. |
| Security/IAM Owner | Quyền và phạm vi truy cập khi là tiêu chí nghiệm thu. |
| Cutover Manager | Điều phối, go/no-go và action còn mở. |
| Steering Committee | Quyết định cuối theo governance. |

Người thực hiện migration không nên tự đóng vai reviewer độc lập cho kết quả do mình tạo. Data Owner xác nhận ý nghĩa nghiệp vụ; IT xác nhận kỹ thuật; Finance/Operations xác nhận phần thuộc trách nhiệm.

## 13. Go/no-go và cửa sổ rollback

Go chỉ khi số dư/open items khớp, không còn lỗi trọng yếu chưa được chấp nhận đúng thẩm quyền, mapping/quyền đúng, interface/background jobs hoạt động, phục hồi và nhân sự trực sẵn sàng, data owners ký và ban chỉ đạo quyết định.

No-go/rollback khi có sai định danh hoặc số dư trọng yếu chưa giải thích, chủ nghiệp vụ không ký, không truy vết được snapshot/run/mapping, không còn đủ thời gian phục hồi hoặc quyền/kết nối/backup chưa sẵn sàng.

Thời điểm muộn nhất để bắt đầu rollback:

\[
T_{\text{rollback start}} = T_{\text{service deadline}} - (T_{\text{restore}} + T_{\text{verify}} + T_{\text{buffer}})
\]

Không dùng hết thời gian đến deadline để sửa lỗi; phải giữ đủ thời gian khôi phục, xác minh và dự phòng.

## 14. R1/R2, reset và rerun

Giữ nguyên log R1 và đánh dấu các dòng sai bằng Exception ID. Sửa mapping có change record/approval, kiểm tra uniqueness, dùng reset hoặc reversal hợp lệ trong môi trường thử rồi mới chạy R2. Không nạp chồng bản ghi mới lên dữ liệu sai.

R2 có run ID mới, mapping version mới, source input rõ, một dòng cho mỗi source key, không duplicate và report riêng. R1 không bị ghi đè. Báo cáo R2 phải chỉ ra lỗi R1, cách sửa và test ngăn tái diễn.

Retry một message thất bại khác với rerun toàn batch. Cả hai cần idempotency, kiểm tra trạng thái hiện tại, phạm vi tác động và bằng chứng. Negative test thiếu trường bắt buộc phải tách riêng, ghi error và không cộng vào số liệu sign-off.

## 15. Quy trình đối soát và xác nhận

~~~mermaid
flowchart TD
    A["Chốt snapshot và scope"] --> B["Nạp theo run ID"]
    B --> C["Thu log và target extract"]
    C --> D["Đối soát control totals"]
    D --> E["Đối soát từng bản ghi"]
    E --> F{"Có sai lệch?"}
    F -->|Có| G["Exception và giữ evidence"]
    G --> H["Sửa mapping / reset / reversal"]
    H --> I["Chạy lượt mới và readback"]
    I --> D
    F -->|Không| J["Lập evidence index và biên bản"]
    J --> K["Reviewer kiểm tra độc lập"]
    K --> L{"Data Owner ký?"}
    L -->|Không| M["No-go / xử lý ngoại lệ"]
    L -->|Có| N["Ban chỉ đạo quyết định"]
    N --> O["Lưu quyết định và theo dõi sau mở"]
~~~

Nếu sai lệch không thể sửa trong cửa sổ cutover, chuyển sang hoãn/rollback thay vì lặp vô hạn.

## 16. Giao dịch phát sinh quanh cut-off

Giao dịch phát sinh trong freeze hoặc trước khi hệ thống mở lại cần danh sách riêng: transaction ID, source, timestamp, người yêu cầu, trạng thái, hệ thống được chọn để ghi, người nhập/kiểm tra, reference/idempotency key, target document ID và readback.

Không cộng giao dịch sau cut-off vào opening snapshot. Sau khi mở, đối chiếu riêng biến động sau chốt và chứng minh giao dịch chỉ được ghi đúng một lần.

## 17. Evidence package theo miền

| Miền | Bằng chứng nguồn | Bằng chứng đích và tiêu chí |
|---|---|---|
| AR | Customer, document, due date, currency, amount, status. | Target partner/item, open amount, due date; đối chiếu từng khoản. |
| AP | Vendor, document, due date, currency, amount. | Target vendor/item, open amount, payment status. |
| Inventory | Item, plant, location, UOM, quantity, value, status. | Đúng item + location + lot/serial + ownership. |
| Fixed assets | Asset ID, gross, accumulated depreciation, NBV, area. | Target asset và GL khớp từng asset/area. |
| Bank | Account, statement date/reference, reconciled balance. | Target account, currency và balance. |
| GL | Trial balance, ledger, account, currency. | Target trial balance theo account/ledger/currency. |

Ghi Not in scope nếu domain chưa được kiểm tra. Không suy rộng chữ ký của một domain thành xác nhận tất cả dữ liệu.

## 18. Mẫu biên bản

~~~text
BIÊN BẢN XÁC NHẬN DỮ LIỆU

Document ID / Version:
Project / Module:
Legal Entity / Company Code:
Data Domain:
Source / Target System and Environment:
Source Cut-off (date, time, timezone):
Migration Run ID / Batch ID:
Mapping / Transformation Version:
Prepared by / Independent Reviewer:

1. Phạm vi và tiêu chí
2. Source count / Target count
3. Loaded / Rejected / Skipped / Pending
4. Source total / Target total / Delta
5. Record-level match / mismatch
6. Evidence ID, type, version, timestamp, owner
7. Exception ID, severity, impact, owner, deadline
8. Corrective action and closure evidence
9. Finance / Warehouse / Asset / Operations sign-off
10. Decision: ACCEPT / CONDITIONAL / REJECT / DEFER / ROLLBACK
11. Conditions, residual risks, owner and due date
12. Post-cutover transaction and monitoring

Prepared by:
Reviewed by:
Data Owner:
Process Owner:
Authorized Decision Maker:
Approval timestamps:
~~~

Mẫu nội dung cần được điều chỉnh theo template quản lý tài liệu, xác thực chữ ký và retention của doanh nghiệp.

## 19. Thực hành CD-09: phạm vi và snapshot

Bộ dữ liệu **CD-09 · Diễn tập chuyển đổi và quyết định vận hành** dùng công ty CT09, VND, giờ Việt Nam. Snapshot chốt lúc **20:00 ngày 30/09/2026**. Đích là môi trường thử có thể đặt lại. Đơn vị số liệu là triệu đồng, trừ khi ghi rõ số lượng/đơn giá.

CD-09 có hai phương án với công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Biên bản của mỗi phương án phải ghi rõ công cụ, môi trường và run ID tương ứng; không trộn log hoặc kết quả giữa hai phương án.

| Source key | Target key đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, quá hạn. |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn. |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán. |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng. |
| FA-01 | TS-01 | Tài sản | 90 | Gross 120, accumulated depreciation 30. |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê. |

Trial balance:
- Nợ: AR 130 + inventory 60 + gross asset 120 + bank 40 = **350**.
- Có: accumulated depreciation 30 + AP 70 + equity 250 = **350**.

Dòng tài sản trình bày NBV 90; không ghi thêm 90 vào GL. Nếu khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

## 20. Sai lệch R1: tổng cân nhưng đối tác bị hoán đổi

Ở lượt R1, chuẩn hóa sai đã rút A-09 và B-09 thành cùng khóa 09. Mapping bị sửa tay nhưng ghép nhầm AR-01 sang BP-B và AR-02 sang BP-A.

Theo quy ước đích trừ nguồn:

| Partner | Nguồn đúng | R1 | Delta | Kết quả |
|---|---:|---:|---:|---|
| BP-A | 80 | 50 | **-30** | Sai |
| BP-B | 50 | 80 | **+30** | Sai |
| Tổng | 130 | 130 | 0 | Tổng cân, chi tiết sai |

Khoản quá hạn của A-09 bị gán cho BP-B. Biên bản phải ghi đây là lỗi định danh, tuổi nợ và đối tác; không được bù trừ vì tổng bằng nhau.

Tạo exception với expected/actual mapping, root cause, impact, severity, owner và action. Giữ log R1; đánh dấu hai dòng sai; sửa mapping và kiểm tra collision/uniqueness. Dùng reset hoặc reversal hợp lệ trong môi trường thử trước R2. Không nạp chồng hai khoản mới.

## 21. R2 và nhánh thử lỗi

R2 phải có run ID mới, mapping version đã sửa và cùng đầu vào nguồn. Tiêu chí:
- AR-01 chỉ có một dòng tại BP-A.
- AR-02 chỉ có một dòng tại BP-B.
- Không còn collision A-09/B-09.
- Đối chiếu theo partner, document, due date và account.
- Tổng AR 130 nhưng từng khoản cũng phải khớp.
- Lưu mapping, log, target extract, report và người review.

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải lại. Ghi error code, dòng bị reject, ảnh hưởng tới dòng hợp lệ và cách retry không duplicate. Tách negative test khỏi số liệu sign-off.

## 22. Giao dịch thử sau R2

Trong bản sao sau R2, thử thu **20 triệu VND** cho AR-01:
- AR-01 tại BP-A còn **60**.
- AR-02 tại BP-B còn **50**.
- Tiền gửi tăng từ **40 lên 60**.

Đây là giao dịch thử sau R2, không thuộc snapshot mở lúc 20:00 ngày 30/09/2026. Lưu transaction test, thời điểm và môi trường riêng; chứng minh AR giảm đúng một lần và bank tăng tương ứng. Loại giao dịch này khỏi biên bản số dư tại cut-off.

## 23. Đồng hồ cutover và quyết định rollback

| Giờ Việt Nam | Mốc |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ/giao diện, chụp số dư nguồn, xác nhận bản phục hồi. |
| 20:30–21:40 | Chuẩn hóa khóa, nạp master, số dư và open items theo thứ tự phụ thuộc. |
| 21:40–22:10 | Đối soát R1, phát hiện hai khóa khách hàng bị hoán đổi. |
| 22:10 | Ước lượng sửa/chạy R2 40 phút và kiểm chứng 20 phút. |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ. |

Rollback cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng, tổng **75 phút**. Do đó mốc quyết định cuối để bắt đầu rollback là **22:45 ngày 30/09**.

Nếu tiếp tục theo ước lượng tại 22:10, R2 chỉ được xác nhận lúc **23:10**. Từ 23:10 đến 00:00 còn 50 phút, thiếu 25 phút so với cửa sổ rollback 75 phút. Trưởng vận hành báo không còn đủ dự phòng, chủ nghiệp vụ không ký R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45, không chờ 23:10.

Biên bản quyết định phải lưu sai lệch, lý do không ký R1, estimate R2, phép tính rollback, ý kiến các owner, người quyết định, thời điểm và bằng chứng khôi phục/xác minh.

## 24. Diễn tập độc lập tiếp theo và điều kiện phê duyệt

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và thử giao dịch hoàn tất trước **22:35**. Mốc thời gian không tự động đồng nghĩa được go-live.

Chỉ phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận; các data owner ký đúng phạm vi; ban chỉ đạo quyết định cuối. Lần diễn tập độc lập có run ID mới và liên kết bài học R1, không trộn bằng chứng thành một lượt chạy.

## 25. Đơn ngoại tuyến OFF-09 sau mở hệ thống

Đơn ngoại tuyến **OFF-09** phát sinh lúc **21:55** trong cửa sổ chuyển đổi. Đơn phải được nhập đúng một lần trên hệ thống được chọn, sau khi mở giao dịch.

Biên bản lưu mã đơn, nguồn, thời điểm, người yêu cầu, hệ thống được chọn, người nhập/kiểm tra, reference/idempotency key, target document ID, readback và bằng chứng không có bản ghi trùng. OFF-09 không được cộng vào snapshot 20:00 ngày 30/09/2026; theo dõi riêng trong reconciliation sau cutover.

## 26. Bàn giao CT09

Theo dữ kiện thực hành:
- Trưởng tài chính ký đối chiếu công nợ và sổ cái.
- Trưởng kho ký lượng và giá trị.
- Trưởng vận hành xác nhận thời gian và khả năng phục hồi.
- Ban chỉ đạo ký quyết định cuối.

Lưu run ID, timestamp, khóa sai/đúng, báo cáo chênh lệch trước/sau, người thực hiện, người kiểm tra và quyết định. Theo dõi OFF-09, tác vụ nền, giao diện và số dư sau mở lại.

Phân biệt:
1. Biên bản quyết định dự án.
2. Nhật ký kỹ thuật.
3. Xác nhận nghiệp vụ.

## 27. Kiểm thử khả năng truy vết

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| REC-01 | Mở biên bản từ Evidence ID. | Tìm đúng snapshot, mapping, run log và report version. |
| REC-02 | Từ target record truy về nguồn. | Xác định source row, transformation và run ID. |
| REC-03 | Tổng AR khớp nhưng partner bị hoán đổi. | Record-level reconciliation phát hiện FAIL. |
| REC-04 | Mapping thay đổi sau R1. | R1 giữ mapping/log cũ; R2 dùng version mới. |
| REC-05 | Rerun cùng input sau reset hợp lệ. | Một dòng mỗi source key, không duplicate. |
| REC-06 | Thiếu trường BP-B trong negative test. | Reject có error/evidence, không tính vào sign-off. |
| REC-07 | Exception không có owner. | Không đóng hoặc ký PASS. |
| REC-08 | Người lập tự ký reviewer độc lập. | Chặn theo SoD/governance. |
| REC-09 | Evidence reference sai version/hash. | Phát hiện mismatch, yêu cầu xác minh. |
| REC-10 | Rollback quyết định 22:45. | Lưu phép tính 75 phút và bằng chứng phục hồi. |
| REC-11 | OFF-09 sau mở. | Nhập đúng một lần, không nằm trong snapshot 20:00. |
| REC-12 | Báo cáo sau go-live. | Tách opening snapshot và movement sau cut-off. |

## 28. Lỗi thường gặp

| Lỗi | Hệ quả | Phòng ngừa |
|---|---|---|
| Chỉ ghi tổng nguồn/đích | Che giấu sai partner/key. | Bắt buộc record-level reconciliation. |
| Không ghi timezone/cut-off | Không xác định giao dịch thuộc snapshot nào. | Ghi timestamp và timezone. |
| Ghi đè log R1 bằng R2 | Mất lịch sử lỗi. | Giữ run ID/evidence riêng. |
| Chỉ lưu mapping cuối | Không tái dựng được lỗi cũ. | Version hóa mapping và change history. |
| Không có Evidence ID | Không truy xuất được bằng chứng. | Evidence Register. |
| Exception không có owner/deadline | Sai lệch không được xử lý. | Gán owner, due date, closure evidence. |
| Nới tolerance sau khi thấy lỗi | Hợp thức hóa sai lệch. | Duyệt tolerance trước khi chạy. |
| Gộp giao dịch sau cut-off vào opening | Sai số dư mở. | Tách snapshot và movement. |
| Ký trước readback | Không chứng minh dữ liệu đích. | Đọc lại target trước sign-off. |
| Chỉ có chữ ký ban chỉ đạo | Thiếu xác nhận data owner. | Chữ ký theo domain. |
| Không tính rollback window | Mất khả năng phục hồi. | Tính deadline trước cutover. |
| Nhầm technical success với business acceptance | Dữ liệu load xong nhưng sai. | Tách log, reconciliation, sign-off. |

## 29. Checklist nghiệm thu

- [ ] Document ID, version, owner và trạng thái biên bản rõ.
- [ ] Scope có module, pháp nhân, kỳ, currency và phạm vi loại trừ.
- [ ] Cut-off có ngày/giờ/timezone và snapshot reference.
- [ ] Target environment, run ID, batch ID và mapping version được ghi.
- [ ] Source/target counts, rejected, skipped và pending được đối chiếu.
- [ ] Control totals và record-level keys được kiểm tra riêng.
- [ ] Quy ước dấu, đơn vị đo, currency và tolerance được công bố.
- [ ] Mapping có source key, target key, transformation và uniqueness check.
- [ ] Evidence Register có ID, version, timestamp, owner và reference.
- [ ] R1 và các lượt trước được giữ nguyên; R2 có run ID riêng.
- [ ] Exception có severity, impact, owner, deadline và closure evidence.
- [ ] Negative test được tách khỏi số liệu sign-off.
- [ ] Giao dịch sau cut-off được theo dõi riêng và chống ghi trùng.
- [ ] Báo cáo sau load được readback từ hệ thống đích.
- [ ] Finance, Warehouse, Operations và data owner ký đúng phạm vi.
- [ ] Decision minutes ghi accept/no-go/rollback và authority.
- [ ] Thời gian phục hồi, xác minh và buffer được tính trước cutover.
- [ ] Bàn giao lưu run ID, timestamp, mapping, discrepancies, performers, reviewers và decision.
- [ ] Sau mở hệ thống có theo dõi OFF-09, background jobs, interface và số dư.

**Kết luận:** biên bản xác nhận dữ liệu có giá trị khi mỗi kết luận đều truy ngược được tới nguồn, mapping, lượt chạy, bản ghi đích, báo cáo đối soát và người chịu trách nhiệm. Tổng số cân bằng là điều kiện cần, nhưng phải kiểm tra thêm định danh, đối tác, chứng từ, hạn thanh toán, số lượng, giá trị và trạng thái. Giữ nguyên bằng chứng R1, chứng minh R2 sau sửa, tách giao dịch sau cut-off và ký đúng vai trò giúp dự án đưa ra quyết định go/no-go có căn cứ, có thể kiểm toán và bàn giao vận hành.
