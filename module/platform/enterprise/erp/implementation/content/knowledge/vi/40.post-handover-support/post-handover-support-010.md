# Tổ chức thử bản cập nhật ERP với các giao dịch trọng yếu và tiêu chí hoãn phát hành

## 1. Vì sao phải thử bản cập nhật ERP sau bàn giao?

Sau khi ERP chuyển sang vận hành thường xuyên, hệ thống vẫn tiếp tục thay đổi. Nhà cung cấp phát hành bản vá bảo mật, bản sửa lỗi, nâng cấp phiên bản hoặc cập nhật thư viện; doanh nghiệp điều chỉnh cấu hình, workflow, biểu mẫu, báo cáo, quyền, tích hợp và quy tắc nghiệp vụ. Mỗi thay đổi đều có thể ảnh hưởng tới giao dịch đang hoạt động, kể cả khi nội dung cập nhật chỉ nhắm vào một phân hệ.

Một thay đổi ở phần dùng chung có thể làm hỏng quy trình ở nơi khác. Ví dụ, thay đổi quy tắc làm tròn có thể tác động hóa đơn, thuế, công nợ và bút toán; cập nhật API có thể làm message bị gửi lặp; thay đổi role có thể khiến người duyệt không còn thấy hàng đợi; cập nhật lịch batch có thể làm dữ liệu chưa đồng bộ khi kế toán chạy đối soát.

**Thử bản cập nhật ERP** là hoạt động xác minh rằng thay đổi được đề xuất hoạt động đúng trong phạm vi dự kiến, không làm hỏng giao dịch hiện có, không phá vỡ tích hợp hoặc kiểm soát, và có thể triển khai/khôi phục theo kế hoạch. Việc thử phải tập trung vào các giao dịch trọng yếu theo rủi ro kinh doanh, không chỉ kiểm tra màn hình hoặc chức năng vừa sửa.

Bài này hướng dẫn tổ chức một đợt thử bản cập nhật sau khi dự án đã bàn giao: xác định tác động, chọn giao dịch trọng yếu, chuẩn bị môi trường và dữ liệu, thực hiện regression/integration/UAT, thu thập bằng chứng, đánh giá release readiness và quyết định hoãn khi điều kiện chưa đạt.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — hoạt động này duy trì tính liên tục của quy trình sau go-live. Service owner, process owner, application owner và operations phải phối hợp với nhà cung cấp và người dùng để kiểm tra tác động xuyên module.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân loại bản cập nhật theo phạm vi, rủi ro và mức ảnh hưởng.
2. Xác định giao dịch trọng yếu cần regression test.
3. Lập ma trận truy vết giữa change, yêu cầu, quy trình, test case và bằng chứng.
4. Chuẩn bị môi trường, dữ liệu và baseline có thể so sánh.
5. Thử giao dịch đầu-cuối và các nhánh ngoại lệ xuyên phòng ban.
6. Kiểm tra tích hợp, phân quyền, báo cáo, số dư và kiểm soát.
7. Phân loại defect, đánh giá tác động và yêu cầu retest.
8. Đặt tiêu chí Go/No-go và hoãn release có căn cứ.
9. Chuẩn bị rollback, truyền thông và theo dõi sau release.

## 2. Phạm vi của một bản cập nhật ERP

Trước khi lập test plan, phải biết chính xác điều gì thay đổi và thành phần nào có thể bị ảnh hưởng.

### 2.1. Các dạng cập nhật

| Dạng cập nhật | Ví dụ | Rủi ro cần đánh giá |
|---|---|---|
| Security patch | Vá lỗ hổng, cập nhật thư viện | Authentication, integration, compatibility |
| Application upgrade | Nâng phiên bản ERP hoặc module | Regression, data model, extension |
| Configuration change | Sửa workflow, validation, parameter | Quy tắc giao dịch và phê duyệt |
| Role/access update | Sửa role, authorization, SoD | Quyền thừa/thiếu và kiểm soát |
| Interface/API update | Đổi schema, endpoint, mapping | Message loss, duplicate, ordering |
| Report/form update | Sửa báo cáo, biểu mẫu, output | Số liệu, filter, layout và quyền |
| Database/platform update | Nâng database, OS, middleware | Performance, connectivity, recovery |
| Localization/tax update | Đổi thuế, tiền tệ, định dạng | Tính toán, posting và tuân thủ |
| Customization/extension | Sửa code hoặc extension | Compatibility, regression, supportability |
| Batch/scheduler update | Đổi lịch hoặc logic job | Cutoff, thứ tự và dữ liệu trễ |

Một bản cập nhật có thể chứa nhiều loại thay đổi. Release owner cần phân rã package thành change item, xác định dependency và owner kiểm thử cho từng phần.

### 2.2. Phân loại mức rủi ro

Đánh giá theo:
- Mức trọng yếu của quy trình bị ảnh hưởng.
- Số lượng pháp nhân, đơn vị và người dùng.
- Giá trị giao dịch và ảnh hưởng tài chính.
- Tác động dữ liệu và khả năng khôi phục.
- Bảo mật, quyền và phân tách nhiệm vụ.
- Số lượng interface hoặc hệ thống phụ thuộc.
- Mức độ thay đổi code/cấu hình.
- Khả năng kiểm thử và độ giống production của môi trường.
- Thời điểm triển khai so với payroll, close, kiểm kê hoặc cao điểm vận hành.

Không xếp rủi ro chỉ theo số lượng file thay đổi. Một thay đổi nhỏ trong logic posting hoặc authorization có thể có tác động rộng hơn một thay đổi giao diện lớn.

### 2.3. Phân biệt phạm vi sửa và phạm vi regression

- **Test phạm vi sửa:** xác nhận yêu cầu thay đổi đã được thực hiện đúng.
- **Regression test:** xác nhận chức năng hiện có vẫn hoạt động sau cập nhật.
- **Integration test:** xác nhận các hệ thống và luồng dữ liệu liên quan vẫn trao đổi đúng.
- **End-to-end test:** xác nhận toàn bộ quy trình từ trigger đến kết quả cuối.
- **Non-functional test:** kiểm tra hiệu năng, khả năng phục hồi, bảo mật và vận hành theo mức cần thiết.

Không lấy kết quả test phạm vi sửa để kết luận regression đã đạt.

## 3. Xác định giao dịch trọng yếu

Giao dịch trọng yếu là giao dịch mà lỗi có thể làm gián đoạn hoạt động, sai số dư, sai nghĩa vụ tài chính, mất kiểm soát hoặc ảnh hưởng dữ liệu không dễ khôi phục. Danh sách phải dựa trên process map và dữ liệu vận hành thực tế.

### 3.1. Tiêu chí chọn

Một giao dịch cần được đưa vào bộ regression trọng yếu khi có một hoặc nhiều đặc điểm:
- Tạo hoặc thay đổi số dư tài chính.
- Tạo nghĩa vụ phải thu, phải trả hoặc thanh toán.
- Thay đổi tồn kho, tài sản hoặc chi phí.
- Tạo dữ liệu đầu vào cho một quy trình khác.
- Có interface với ngân hàng, nhà cung cấp, khách hàng, thuế hoặc hệ thống sản xuất.
- Có approval, SoD hoặc kiểm soát pháp lý.
- Được thực hiện thường xuyên hoặc có khối lượng lớn.
- Khó đảo ngược hoặc có hậu quả lớn khi trùng/mất.
- Có lịch sử incident hoặc lỗi sau release.
- Là bước bắt buộc của đóng kỳ hoặc hoạt động trọng yếu.

### 3.2. Phân tầng test coverage

| Tầng | Nội dung | Cách sử dụng |
|---|---|---|
| Critical transaction set | Các giao dịch ảnh hưởng trực tiếp tới tiền, hàng, sổ và kiểm soát | Bắt buộc mỗi release liên quan |
| High-risk regression | Quy trình liên quan trực tiếp hoặc có dependency | Chạy theo impact assessment |
| Standard regression | Chức năng thường dùng và quy trình lân cận | Theo chu kỳ và phạm vi |
| Exploratory testing | Tìm hành vi bất ngờ ở vùng thay đổi | Bổ sung khi có rủi ro chưa biết |
| Non-functional suite | Hiệu năng, bảo mật, restore, monitoring | Theo loại cập nhật và criticality |

Không cần chạy toàn bộ mọi test case cho mọi bản cập nhật. Tuy nhiên, việc bỏ test phải có lý do dựa trên dependency và rủi ro, được owner phù hợp chấp nhận.

### 3.3. Danh mục giao dịch trọng yếu mẫu

| Quy trình | Giao dịch cần kiểm tra | Kết quả cần xác nhận |
|---|---|---|
| Procure-to-Pay | Requisition, approval, PO, receipt, invoice match, payment | Đúng số lượng/giá, trạng thái và công nợ |
| Order-to-Cash | Sales order, delivery, goods issue, billing, receipt | Đúng đơn, tồn, doanh thu, AR và tiền |
| Record-to-Report | Journal, posting, reversal, close | Đúng kỳ, tài khoản, phê duyệt và số dư |
| Inventory | Receipt, issue, transfer, count, adjustment | Đúng lượng, vị trí, batch và valuation |
| Production | Material issue, confirmation, scrap, finished goods | Đúng tiêu hao, sản lượng và chi phí |
| HR/Payroll | Employee change, timesheet, payroll, payment | Đúng hiệu lực, phân bổ, lương và quyền |
| Fixed assets | Acquisition, depreciation, transfer, disposal | Đúng nguyên giá, khấu hao và giá trị còn lại |
| Bank/Treasury | Payment file, ACK, statement, reconciliation | Không trùng, trạng thái và số dư đúng |
| Access/approval | Create, review, approve, reject, delegate | Đúng role, SoD và audit trail |
| Integration | Outbound/inbound message, retry, reject, replay | Không mất, không trùng, đúng thứ tự |

Đây là danh mục tham khảo. Release owner phải chọn các giao dịch thực sự nằm trong dependency của thay đổi.

## 4. Phân tích tác động và ma trận truy vết

### 4.1. Bắt đầu từ change record

Change record phải mô tả:
- Lý do và mục tiêu.
- Component/module thay đổi.
- Phiên bản hiện tại và phiên bản đích.
- Cấu hình hoặc schema thay đổi.
- Interface và hệ thống phụ thuộc.
- Nhóm người dùng và quy trình bị ảnh hưởng.
- Rủi ro dữ liệu, tài chính, bảo mật và vận hành.
- Kế hoạch triển khai và rollback.

### 4.2. Lập dependency map

Với mỗi thành phần, xác định:
- Thành phần gọi hoặc nhận dữ liệu.
- Master data được tham chiếu.
- Job/batch chạy trước và sau.
- Tài khoản hoặc role cần có.
- Tài khoản GL/subledger bị ảnh hưởng.
- Báo cáo và control total liên quan.
- Vendor hoặc dịch vụ bên ngoài.
- Process owner xác nhận kết quả.

### 4.3. Ma trận truy vết

| Change item | Quy trình | Giao dịch | Test case | Owner | Evidence |
|---|---|---|---|---|---|
| CHG-01 API schema | P2P | Invoice inbound | INT-AP-01 | Integration owner | Message log |
| CHG-02 posting rule | R2R/AP | Invoice posting | REG-AP-04 | Finance owner | Document + GL |
| CHG-03 role update | Approval | Approve PO | SEC-PO-02 | IAM/process owner | Access test |
| CHG-04 report field | Inventory | Stock valuation | REG-INV-03 | Inventory accountant | Report comparison |

Một change item không có test case hoặc owner là dấu hiệu kế hoạch chưa đầy đủ. Một test case không truy được tới yêu cầu hoặc rủi ro cũng cần xem xét tính cần thiết.

## 5. Thiết lập baseline trước cập nhật

Để biết bản cập nhật có làm thay đổi kết quả hay không, cần có baseline trước khi triển khai vào môi trường test.

### 5.1. Baseline chức năng và dữ liệu

Ghi nhận:
- Phiên bản ERP và package.
- Cấu hình liên quan.
- Role và approval matrix.
- Interface schema và mapping version.
- Job schedule.
- Test data và master data.
- Số dư ban đầu.
- Expected result của critical transaction.
- Báo cáo và control total.
- Known issue đã được chấp nhận.

### 5.2. Baseline giao dịch

Với mỗi giao dịch trọng yếu, lưu:
- Input data và trạng thái ban đầu.
- Người/role thực hiện.
- Thời điểm và môi trường.
- Transaction ID.
- Trạng thái từng bước.
- Chứng từ tạo ra.
- Bút toán và số dư.
- Message/correlation ID nếu có.
- Báo cáo đầu ra.
- Evidence và người xác nhận.

Dùng baseline để so sánh trước/sau. Nếu kết quả thay đổi do test data hoặc cấu hình khác, không thể kết luận tác động chỉ từ hai báo cáo không cùng điều kiện.

### 5.3. Snapshot và reset dữ liệu

- Dùng dữ liệu giả lập hoặc đã mask.
- Ghi snapshot ID và thời điểm.
- Đặt quy tắc reset/reversal.
- Tách dữ liệu của từng test run.
- Đảm bảo transaction key không va chạm giữa nhóm.
- Không gửi giao dịch thử ra ngân hàng, khách hàng hoặc nhà cung cấp thật.
- Xác nhận môi trường không kết nối production ngoài phạm vi được phê duyệt.

## 6. Chuẩn bị môi trường thử

Môi trường thử phải đủ tương đồng với production ở những yếu tố ảnh hưởng kết quả.

### 6.1. Kiểm tra parity

- Phiên bản ứng dụng và database.
- Cấu hình module và feature flag.
- Role, authorization và workflow.
- Interface endpoint và certificate test.
- Scheduler và batch timing.
- Extension/customization.
- Report variant và localization.
- Volume và cấu trúc dữ liệu.
- Monitoring, logging và audit.
- Network và dependency.

Nếu môi trường test khác production, ghi rõ khác biệt và đánh giá rủi ro. Không tuyên bố test đạt đầy đủ khi một dependency quan trọng chưa được mô phỏng hoặc kết nối.

### 6.2. Chuẩn bị dữ liệu

Bộ dữ liệu cần có:
- Master data hợp lệ.
- Giao dịch happy path.
- Trường hợp biên.
- Dữ liệu bị từ chối.
- Giao dịch đang pending.
- Bản ghi đã post để kiểm tra reversal/adjustment.
- Đối tượng có role khác nhau.
- Dữ liệu để kiểm tra currency, UoM, tax và rounding.
- Số dư và control total ban đầu.

Dữ liệu phải đủ để kiểm tra cả đầu vào, trạng thái trung gian và kết quả cuối.

### 6.3. Tài khoản thử theo vai trò

Tạo tài khoản test cho:
- Người lập.
- Người kiểm tra.
- Người phê duyệt.
- Người post.
- Người tra cứu.
- Người quản trị được giới hạn.
- Người dùng không có quyền.

Không dùng tài khoản production cá nhân trong lớp test. Không chia sẻ mật khẩu hoặc dùng chung một tài khoản để chạy toàn bộ kịch bản vì sẽ mất bằng chứng SoD.

## 7. Thiết kế test case cho giao dịch trọng yếu

Mỗi test case cần có đủ dữ kiện để người khác chạy lại và đánh giá cùng một kết quả.

### 7.1. Cấu trúc test case

| Trường | Mô tả |
|---|---|
| Test ID | Mã duy nhất |
| Change/requirement ID | Thay đổi hoặc yêu cầu liên quan |
| Process | Quy trình đầu-cuối |
| Criticality | Critical/high/standard |
| Preconditions | Dữ liệu, quyền và trạng thái ban đầu |
| Test data | Giá trị và reference cụ thể |
| Steps | Các bước thực hiện |
| Expected result | Kết quả mong đợi theo từng bước |
| Actual result | Kết quả quan sát |
| Evidence | Ảnh, log, document ID, report |
| Status | Not run/pass/fail/blocked |
| Defect ID | Liên kết lỗi |
| Tester/reviewer | Người thực hiện và xác nhận |
| Run/version | Môi trường, build và thời điểm |

### 7.2. Expected result phải đo được

Không viết “hệ thống xử lý đúng”. Hãy xác định:
- Chứng từ được tạo hay không.
- Trạng thái cuối.
- Số lượng, đơn giá, thuế và tổng tiền.
- Tài khoản và posting period.
- Business partner, material, plant hoặc cost center.
- Người duyệt và audit trail.
- Message status/correlation.
- Số dư trước/sau.
- Báo cáo và control total.
- Giao dịch không được phép tạo.

### 7.3. Happy path và negative path

Mỗi giao dịch trọng yếu nên có:
- Happy path: dữ liệu hợp lệ, đủ quyền và dependency sẵn sàng.
- Negative path: thiếu dữ liệu, sai trạng thái, vượt hạn mức hoặc thiếu quyền.
- Boundary path: số lượng/giá trị ở ngưỡng, rounding, ngày hiệu lực, kỳ khóa.
- Retry path: timeout, pending, duplicate và replay.
- Recovery path: rollback/reversal/correction nếu được phép.

Không chỉ test trường hợp thuận lợi. Các lỗi khó khôi phục thường xuất hiện ở nhánh retry, pending hoặc posting một phần.

## 8. Bộ giao dịch xuyên module cần regression

### 8.1. Procure-to-Pay (P2P)

Kiểm tra:
1. Tạo requisition với cost center và account assignment.
2. Duyệt theo hạn mức.
3. Tạo PO và gửi interface nếu có.
4. Nhận hàng theo số thực tế.
5. Xử lý giao thiếu, giao thừa hoặc hàng hỏng.
6. Nhận invoice và match PO/receipt.
7. Xử lý mismatch/hold.
8. Post AP và GL.
9. Duyệt payment proposal.
10. Gửi payment instruction và đối chiếu phản hồi.

Expected result:
- Không nhận vượt số thực tế nếu chưa có phê duyệt.
- Không post hóa đơn sai điều kiện matching.
- Không tạo AP hoặc payment trùng.
- Posting date và account đúng.
- Số dư AP/GL khớp.

### 8.2. Order-to-Cash (O2C)

Kiểm tra:
1. Tạo sales order.
2. Kiểm tra credit và giá.
3. ATP/reservation.
4. Picking/packing.
5. Goods issue.
6. Proof of delivery.
7. Billing.
8. AR posting.
9. Cash receipt.
10. Clearing và reconciliation.

Expected result:
- Không giao hàng vượt tồn/credit policy.
- Chỉ lập hóa đơn theo điều kiện được duyệt.
- Receipt được match đúng khách và invoice.
- Credit note/reversal tham chiếu chứng từ gốc.
- AR, revenue và bank clearing khớp.

### 8.3. Record-to-Report (R2R)

Kiểm tra:
- Journal entry và approval.
- Posting period và document date.
- Reversal và correction.
- Subledger-to-GL reconciliation.
- Accrual, allocation và depreciation nếu liên quan.
- Suspense/clearing.
- Period close và báo cáo.

Expected result:
- Debit/credit cân.
- Đúng account, currency, cost center và kỳ.
- Người lập/duyệt/post đúng SoD.
- Không ghi trùng journal.
- Báo cáo sau cập nhật khớp control total.

### 8.4. Inventory và Warehouse

Kiểm tra:
- Goods receipt.
- Putaway và bin transfer.
- Picking/issue.
- Stock transfer.
- Cycle count và adjustment.
- Batch/serial/quality status.
- Inventory valuation.
- Subledger-to-GL.

Expected result:
- Số lượng, UoM, bin và stock type đúng.
- Không double count movement.
- Lot/serial truy vết được.
- Adjustment có approval.
- Giá trị tồn và tài khoản đúng.

### 8.5. Production

Kiểm tra:
- BOM/routing.
- Material availability.
- Material issue.
- Production confirmation.
- Scrap/rework.
- Finished goods receipt.
- Costing/variance.

Expected result:
- Tiêu hao không vượt logic và quyền.
- Sản lượng, scrap và WIP nhất quán.
- Chi phí được phân bổ đúng.
- Không xác nhận trùng operation.

### 8.6. HR và Payroll

Kiểm tra:
- Hồ sơ và ngày hiệu lực.
- Điều chuyển/cost center.
- Timesheet/leave/OT.
- Payroll calculation và lock.
- Adjustment kỳ sau.
- GL posting và payment file.
- Access change sau chuyển vai trò/nghỉ việc.

Expected result:
- Ngày hiệu lực và phân bổ lịch sử đúng.
- Không sửa bảng lương đã khóa ngoài workflow.
- Không tạo payment trùng.
- Dữ liệu lương được bảo vệ.
- Số liệu payroll, payable và GL đối chiếu.

### 8.7. Treasury và ngân hàng

Kiểm tra:
- Payment file generation.
- File validation/signature.
- ACK và status inquiry.
- Bank statement import.
- Cash application.
- Reconciliation.
- Duplicate/retry.

Expected result:
- ACK không bị hiểu nhầm là tiền đã thanh toán.
- Unknown outcome phải inquiry trước retry.
- Không phát hành lệnh trùng.
- Bank statement khớp tài khoản và giao dịch.
- Clearing account được xử lý.

## 9. Kiểm thử tích hợp và giao dịch bất đồng bộ

Bản cập nhật interface cần kiểm tra cả đường đi và phản hồi.

### 9.1. Các tình huống cần thử

- Message hợp lệ được nhận và xử lý.
- Message bị từ chối vì schema hoặc master data.
- Timeout sau khi hệ thống đích đã xử lý.
- ACK bị mất hoặc đến muộn.
- Retry cùng reference.
- Duplicate message.
- Message đến sai thứ tự.
- Batch bị dừng giữa chừng.
- Một phần batch thành công, phần còn lại thất bại.
- Replay sau khi sửa dữ liệu.
- Certificate/token hết hạn.
- Queue backlog và recovery.

### 9.2. Kiểm soát idempotency

Với mỗi luồng, xác định business key hoặc idempotency key để hệ thống nhận biết giao dịch đã xử lý. Kiểm tra:
- Cùng reference gửi lại có tạo chứng từ thứ hai không?
- Retry sau timeout có trả lại trạng thái cũ hay tạo mới?
- Replay có giữ được liên kết source-target?
- Duplicate được ghi log và định tuyến ra sao?
- Người dùng có cách inquiry trước retry không?

Không giả định middleware hoặc API tự chống trùng nếu chưa có bằng chứng test.

### 9.3. Đối chiếu hai đầu

Đối chiếu:
- Số message gửi/nhận.
- Số message accepted/rejected/pending.
- Source reference và target document ID.
- Tổng số lượng/giá trị.
- Thời điểm event và posting.
- Duplicate, missing và orphan message.
- Batch total và control total.

## 10. Kiểm thử phân quyền và kiểm soát

Bản cập nhật có thể thay đổi role hoặc cách đánh giá authorization ngay cả khi không sửa module security.

### 10.1. Positive access test

Xác nhận người dùng đúng vai trò có thể thực hiện tác vụ được cấp trong đúng:
- Pháp nhân.
- Plant/kho.
- Cost center.
- Purchasing/sales organization.
- Approval limit.
- Data scope.

### 10.2. Negative access test

Xác nhận người dùng không thể:
- Duyệt giao dịch do chính mình tạo nếu SoD cấm.
- Post ngoài kỳ hoặc ngoài phạm vi.
- Truy cập dữ liệu đơn vị khác.
- Xem lương hoặc dữ liệu cá nhân ngoài nhiệm vụ.
- Thay đổi master data không có quyền.
- Sử dụng emergency access quá thời hạn.

### 10.3. Kiểm tra audit

- Ai tạo, sửa, duyệt, post hoặc đảo chứng từ?
- Có timestamp và user ID?
- Có lý do khi override?
- Có log thay đổi role?
- Có lưu trace của giao dịch interface?
- Có thể truy từ report tới document và approval?

Một giao dịch thành công nhưng thiếu audit trail có thể không đạt yêu cầu kiểm soát.

## 11. Báo cáo, số dư và đối soát sau cập nhật

Regression phải kiểm tra đầu ra của quy trình, không chỉ chứng từ đầu vào.

### 11.1. Báo cáo cần đối chiếu

Tùy phạm vi:
- AP/AR aging.
- Inventory valuation và stock by location.
- GL trial balance.
- Bank reconciliation.
- Fixed asset register.
- Payroll summary và cost allocation.
- Production/WIP/variance.
- Tax report.
- Interface/batch monitoring.
- Approval and audit report.

### 11.2. Cách so sánh

Dùng cùng dữ liệu, cùng cutoff, cùng filter, cùng currency và cùng quyền xem. Ghi rõ khác biệt được mong đợi do thay đổi. Mọi chênh lệch ngoài dự kiến cần có owner điều tra.

### 11.3. Control total

Kiểm tra:
- Số lượng chứng từ.
- Tổng debit/credit.
- Tổng AR/AP theo đối tác.
- Tồn theo material/location/stock type.
- Tổng giá trị tài sản.
- Payment total và bank total.
- Số message và số target document.
- Số giao dịch pending/rejected.

Tổng hợp khớp không đủ nếu chi tiết bị gán sai đối tác, kho, kỳ hoặc tài khoản. Kiểm tra ở cấp chi tiết và cấp tổng.

## 12. Kiểm thử hiệu năng, khả năng phục hồi và vận hành

Mức độ kiểm thử phi chức năng phụ thuộc rủi ro cập nhật. Với thay đổi nền tảng, database, batch hoặc interface, không nên bỏ qua.

### 12.1. Hiệu năng

- Thời gian mở và lưu giao dịch trọng yếu.
- Thời gian chạy batch.
- Queue throughput và message age.
- Response time trong giờ cao điểm.
- Thời gian báo cáo.
- Khả năng xử lý khối lượng dự kiến.
- Ảnh hưởng đồng thời tới các module.

So sánh với baseline và ngưỡng đã phê duyệt. Không tự đặt target mới trong lúc test.

### 12.2. Khả năng phục hồi

- Backup/restore có thể thực hiện.
- Job restart không tạo giao dịch trùng.
- Queue có thể tiếp tục từ checkpoint.
- Interface có thể inquiry và replay an toàn.
- Rollback hoặc forward fix có runbook.
- Dữ liệu sau phục hồi được đối chiếu.
- Monitoring và alert trở lại bình thường.

### 12.3. Vận hành

- Log có đủ correlation ID.
- Alert đến đúng resolver group.
- Runbook có thể truy cập.
- Service desk biết known issue.
- Vendor support có mặt nếu cần.
- Người trực và escalation roster sẵn sàng.

## 13. Tổ chức test cycle và vai trò

### 13.1. Trình tự test cycle

1. Review change và impact assessment.
2. Chốt critical transaction set.
3. Chuẩn bị môi trường, data và role.
4. Smoke test sau khi cài package.
5. Test chức năng phạm vi sửa.
6. Regression test.
7. Integration và end-to-end.
8. Security/SoD và negative test.
9. Performance/recovery nếu áp dụng.
10. UAT/process owner validation.
11. Defect triage và retest.
12. Test summary và release readiness review.

Không bắt đầu regression nếu package cài đặt chưa qua smoke test hoặc môi trường chưa ổn định. Không ký UAT khi dữ liệu test hoặc expected result chưa được xác nhận.

### 13.2. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Chấp nhận rủi ro dịch vụ và quyết định readiness theo thẩm quyền |
| Change owner | Sở hữu mục tiêu, phạm vi và change record |
| Release manager | Lập lịch, package, dependency và decision gate |
| Test lead | Test strategy, coverage, execution và defect control |
| Process owner | Xác nhận quy trình và kết quả nghiệp vụ |
| Key user | Chạy case thực tế, kiểm tra usability và ngoại lệ |
| Application/functional owner | Cấu hình, xử lý lỗi ứng dụng |
| Integration owner | Kiểm tra interface, message và retry |
| Data owner | Xác nhận dữ liệu, mapping và chất lượng |
| IAM/security | Xác nhận quyền, SoD và audit |
| Operations | Monitoring, backup, deployment và rollback |
| Vendor | Hỗ trợ sản phẩm theo hợp đồng |

### 13.3. Độc lập trong xác nhận

Người phát triển hoặc cấu hình thay đổi không nên là người duy nhất xác nhận test. Các giao dịch tài chính, quyền và dữ liệu trọng yếu cần process owner hoặc reviewer độc lập ký.

## 14. Quản lý defect và retest

### 14.1. Defect record

Mỗi defect cần:
- Defect ID.
- Test ID và change ID.
- Môi trường, version và thời điểm.
- Preconditions/test data.
- Steps to reproduce.
- Expected/actual result.
- Evidence và transaction reference.
- Severity/priority.
- Phạm vi ảnh hưởng.
- Owner và target fix.
- Retest result.
- Regression impact.

### 14.2. Phân loại severity

| Mức | Đặc điểm | Ảnh hưởng tới release |
|---|---|---|
| Critical | Sai số dư, mất/trùng giao dịch, vi phạm bảo mật/SoD, dừng quy trình trọng yếu | Block release |
| High | Hỏng quy trình quan trọng, không có workaround an toàn | Thông thường block release |
| Medium | Chức năng phụ bị lỗi, có workaround được duyệt và không ảnh hưởng kiểm soát trọng yếu | Đánh giá rủi ro và chấp nhận chính thức nếu policy cho phép |
| Low | Lỗi hiển thị/tài liệu, không ảnh hưởng kết quả hoặc kiểm soát | Có thể theo dõi backlog nếu được duyệt |

Severity phải dựa trên tác động, không dựa vào việc sửa lỗi dễ hay khó.

### 14.3. Retest và regression sau sửa

Khi defect được sửa:
- Chạy lại test case gốc.
- Kiểm tra vùng code/config liên quan.
- Chạy regression cho dependency.
- Kiểm tra không phát sinh duplicate hoặc thay đổi số dư.
- Lưu build/version và evidence mới.
- Đóng defect chỉ sau khi reviewer xác nhận.

Không xóa lịch sử fail. Báo cáo phải thể hiện lần fail, fix, retest và kết quả cuối.

## 15. Tiêu chí hoãn phát hành

Hoãn release là quyết định kiểm soát rủi ro khi điều kiện an toàn chưa đạt. Không coi hoãn là thất bại của đội dự án; tiếp tục khi chưa đủ bằng chứng có thể gây thiệt hại lớn hơn.

### 15.1. Điều kiện bắt buộc phải hoãn

| Điều kiện | Lý do hoãn |
|---|---|
| Critical transaction test fail | Giao dịch trọng yếu chưa được chứng minh hoạt động |
| Sai số dư hoặc đối soát chưa giải thích | Rủi ro tài chính/dữ liệu |
| Mất, trùng hoặc sai trạng thái giao dịch | Rủi ro toàn vẹn dữ liệu |
| Interface critical chưa ổn định | Quy trình liên hệ thống có thể bị gián đoạn |
| SoD hoặc quyền critical sai | Vi phạm kiểm soát và bảo mật |
| Defect Critical/High chưa xử lý, không có workaround an toàn | Tác động nghiệp vụ không chấp nhận được |
| Không đủ test evidence hoặc coverage | Không thể đánh giá rủi ro |
| Môi trường test không đại diện và chưa có biện pháp bù | Kết quả không đáng tin |
| Rollback/restore chưa kiểm chứng | Không bảo đảm khả năng khôi phục |
| Không đủ thời gian cho smoke test và post-check | Dễ mở hệ thống khi chưa xác minh |
| Thiếu process owner, operations hoặc người trực | Không có người chịu trách nhiệm |
| Vendor/dependency trọng yếu chưa sẵn sàng | Không thể hỗ trợ khi có lỗi |
| Change chưa được phê duyệt | Không đủ thẩm quyền triển khai |
| Đang có close/payroll/cutoff xung đột | Nguy cơ gián đoạn hoạt động trọng yếu |

### 15.2. Điều kiện có thể xem xét chấp nhận có kiểm soát

Một lỗi nhỏ chỉ có thể được chấp nhận khi:
- Không ảnh hưởng giao dịch trọng yếu, dữ liệu, tài chính, bảo mật hoặc kiểm soát.
- Có workaround rõ, đã thử và có owner.
- Phạm vi người dùng bị ảnh hưởng được biết.
- Có hạn xử lý và kế hoạch sửa.
- Process owner và service owner chấp nhận rủi ro bằng văn bản.
- Chính sách release cho phép ngoại lệ đó.

Không dùng “có workaround” để bỏ qua lỗi critical. Workaround cũng cần được kiểm thử và kiểm soát.

### 15.3. Thiếu bằng chứng cũng là lý do hoãn

Nếu test chưa chạy, kết quả chưa được reviewer ký hoặc dữ liệu chưa được đối soát, trạng thái phải là chưa xác nhận. Không diễn giải “không thấy lỗi” thành “đã pass”.

## 16. Release readiness và Go/No-go

### 16.1. Readiness pack

Trước cuộc họp quyết định, release manager chuẩn bị:
- Change summary và scope.
- Impact/dependency map.
- Critical transaction matrix.
- Test execution summary.
- Defect list và risk acceptance.
- Data/report reconciliation.
- Security/access/SoD result.
- Integration and batch result.
- Performance/recovery evidence.
- Deployment and rollback plan.
- Support roster và vendor confirmation.
- User communication.
- Open issue và residual risk.

### 16.2. Go criteria

Chỉ Go khi:
- Test bắt buộc đã chạy và pass.
- Critical transaction set đạt.
- Không còn defect Critical/High chưa được xử lý hoặc ngoại lệ không hợp lệ.
- Đối soát tài chính và dữ liệu khớp.
- Quyền và SoD đạt.
- Interface và batch đạt.
- Performance/recovery đạt theo phạm vi.
- Rollback/restore sẵn sàng.
- Owner nghiệp vụ và operations ký.
- Lịch, nhân sự, vendor và truyền thông sẵn sàng.
- Người có thẩm quyền phê duyệt.

### 16.3. No-go criteria

No-go khi một gate bắt buộc không đạt, có dữ liệu chưa rõ, thiếu người chịu trách nhiệm hoặc thời gian còn lại không đủ để kiểm thử và khôi phục an toàn.

Quyết định phải ghi:
- Release ID.
- Thời điểm.
- Các gate pass/fail.
- Lý do No-go.
- Hệ thống tiếp tục hoạt động theo trạng thái nào.
- Ticket/defect/problem liên quan.
- Owner khắc phục.
- Điều kiện và mốc đánh giá lại.
- Người phê duyệt.

## 17. Lập kế hoạch triển khai và rollback

### 17.1. Deployment runbook

Mỗi bước cần:
- Step ID và thứ tự.
- Owner thực hiện.
- Start/end dự kiến.
- Dependency.
- Lệnh/thao tác được phê duyệt hoặc hướng dẫn package.
- Expected result.
- Evidence.
- Stop condition.
- Người xác nhận.

### 17.2. Rollback plan

Nêu:
- Trigger rollback.
- Người có quyền quyết định.
- Điểm restore và version trước.
- Thời gian khôi phục.
- Dữ liệu phát sinh trong cửa sổ triển khai.
- Xử lý message, batch và giao dịch pending.
- Kiểm tra sau restore.
- Cách mở lại dịch vụ.
- Thông báo người dùng.
- Owner và người xác nhận nghiệp vụ.

Không giả định rollback package tự đảo dữ liệu đã post. Giao dịch tài chính hoặc message đã gửi ra ngoài có thể cần reversal, inquiry hoặc đối soát riêng.

### 17.3. Decision deadline

Tính ngược từ giờ phải đưa dịch vụ trở lại và thời gian cần cho rollback, verification, buffer. Đặt mốc quyết định cuối trước khi bắt đầu triển khai. Nếu tới mốc đó vẫn còn gate chưa đạt, hoãn theo phương án đã phê duyệt; không kéo dài cửa sổ bằng cách bỏ smoke test hoặc sign-off.

## 18. Truyền thông khi hoãn release

Thông báo hoãn phải rõ ràng, không đổ lỗi và không hứa ngày mới chưa được duyệt.

Nội dung cần có:
- Release ID và phạm vi.
- Quyết định No-go/hoãn và người phê duyệt.
- Hệ thống hiện tại tiếp tục được sử dụng.
- Thời điểm triển khai cũ bị hủy.
- Giao dịch người dùng cần tiếp tục/giữ lại.
- Hướng dẫn với giao dịch pending/unknown outcome.
- Ticket hoặc defect đang được xử lý ở mức phù hợp.
- Đầu mối hỗ trợ và thời điểm cập nhật tiếp theo.
- Cách công bố lịch mới sau khi được duyệt.

Không để người dùng tự suy luận bản cập nhật đã cài một phần hay chưa. Operations phải xác nhận trạng thái thực tế và truyền thông thống nhất.

## 19. Ví dụ minh họa: cập nhật xử lý invoice và interface

### 19.1. Bối cảnh giả định

Sau bàn giao, doanh nghiệp nhận invoice nhà cung cấp qua interface vào ERP. Một bản cập nhật dự kiến:
- Thay đổi validation trường tham chiếu PO.
- Cập nhật xử lý ACK và retry.
- Điều chỉnh một role AP để hiển thị trạng thái invoice pending.
- Sửa báo cáo đối chiếu invoice với PO/receipt.

Đây là thay đổi có tác động tới P2P, AP, integration, IAM và báo cáo tài chính.

### 19.2. Bộ giao dịch cần thử

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| P2P-01 | Invoice hợp lệ, PO/receipt khớp | Một AP document, đúng giá trị |
| P2P-02 | Invoice vượt số lượng receipt | Hold/reject theo rule, không post sai |
| P2P-03 | Thiếu PO reference | Validation rõ, không tạo chứng từ |
| INT-01 | ACK thành công | Source/target status đồng bộ |
| INT-02 | ACK mất sau khi ERP post | Inquiry trả về AP document hiện hữu |
| INT-03 | Retry cùng reference | Không tạo AP duplicate |
| SEC-01 | AP clerk tra cứu pending | Chỉ thấy dữ liệu trong scope |
| SEC-02 | AP clerk tự duyệt invoice bị cấm | Hệ thống từ chối |
| REP-01 | Báo cáo invoice matching | Số lượng/giá trị khớp chứng từ |
| GL-01 | Post invoice | AP subledger và GL khớp |

### 19.3. Phát hiện lỗi trong test

Giả sử INT-02 cho thấy ERP đã post invoice nhưng response timeout. Khi tester gửi lại cùng source reference, INT-03 tạo AP document thứ hai. Đây là lỗi critical vì có thể làm tăng công nợ và thanh toán trùng.

Đội dự án phải:
- Dừng test release path liên quan.
- Ghi defect với source reference, correlation ID và hai AP document ID.
- Giữ log và bằng chứng.
- Xác định cách reversal/correction trong môi trường test.
- Sửa idempotency/retry logic.
- Chạy lại INT-02 và INT-03.
- Chạy regression P2P, AP/GL và báo cáo.
- Xác nhận không duplicate và số dư đúng.
- Chỉ xem xét release sau khi các gate khác đạt.

Không chấp nhận lỗi này bằng cách hướng dẫn người dùng kiểm tra thủ công nếu bản cập nhật được quảng bá là xử lý retry tự động và không có kiểm soát bù đủ mạnh.

## 20. Tình huống thực hành: quyết định phát hành bản cập nhật ERP

### 20.1. Bối cảnh

Một bản cập nhật sau bàn giao tác động tới P2P, interface invoice, role AP và báo cáo đối chiếu. Nhóm test đã chạy:
- P2P-01: pass.
- P2P-02: pass.
- P2P-03: pass.
- INT-01: pass.
- INT-02: ERP đã post invoice nhưng ACK bị timeout.
- INT-03: retry cùng reference tạo thêm một AP document.
- SEC-01: pass.
- SEC-02: pass.
- REP-01: pass trên bộ dữ liệu hiện tại.
- GL-01: tổng GL khớp nhưng có hai chứng từ AP cho cùng source reference.

Tester ghi nhận hai AP document có cùng source reference; process owner chưa ký UAT. Release window dự kiến bắt đầu lúc 22:00. Deployment và smoke test cần 30 phút; rollback cần 45 phút; xác minh sau rollback cần 15 phút; buffer tối thiểu theo runbook là 15 phút. Hạn dịch vụ phải sẵn sàng trở lại là 00:00.

### 20.2. Nhiệm vụ

1. Xác định test nào đã pass và test nào fail.
2. Giải thích vì sao tổng GL khớp không chứng minh invoice matching đúng.
3. Phân loại defect INT-03 và nêu tác động nghiệp vụ.
4. Quyết định Go hay No-go tại thời điểm review.
5. Tính tổng thời gian cần cho rollback gồm buffer.
6. Tính thời điểm bắt đầu rollback muộn nhất nếu deadline là 00:00.
7. Đánh giá cửa sổ còn lại nếu bắt đầu triển khai lúc 22:00.
8. Liệt kê bằng chứng cần giữ trước khi reset dữ liệu test.
9. Nêu test phải chạy lại sau khi sửa retry/idempotency.
10. Soạn nội dung chính của thông báo hoãn release.
11. Xác định điều kiện để release được đánh giá lại.
12. Nêu owner ký xác nhận kết quả AP, integration, security và operations.

### 20.3. Gợi ý tự đối chiếu

- INT-02 và INT-03 cho thấy lỗi unknown outcome/retry: ERP đã post nhưng ACK mất; retry tạo chứng từ thứ hai.
- Đây là defect Critical vì có thể làm tăng AP và dẫn tới thanh toán trùng.
- Tổng GL có thể vẫn cân vì cả hai chứng từ đều tạo bút toán cân; tổng cân không chứng minh source reference duy nhất hoặc nghĩa vụ đúng.
- Quyết định là No-go/hoãn vì giao dịch trọng yếu bị trùng và process owner chưa ký.
- Rollback cần 45 + 15 + 15 = 75 phút.
- Hạn 00:00 trừ 75 phút là 22:45. Đây là mốc bắt đầu rollback muộn nhất.
- Nếu triển khai lúc 22:00, chỉ còn 45 phút tới mốc 22:45; thời gian này không đủ để triển khai 30 phút, smoke test và vẫn giữ cửa sổ rollback 75 phút.
- Giữ source reference, correlation/message ID, hai AP document ID, log, test run, package version, defect ID và trạng thái GL/AP trước reset.
- Sau fix, chạy lại INT-02, INT-03, P2P-01/02/03, GL-01, REP-01, kiểm tra duplicate, AP aging và retry/replay; chạy regression các dependency.
- Thông báo nêu release ID, quyết định hoãn, hệ thống hiện tại tiếp tục dùng, không retry invoice pending, kênh hỗ trợ và mốc cập nhật tiếp theo; không tự đặt ngày mới.
- Release chỉ được đánh giá lại khi defect được sửa, retest/regression pass, không duplicate, AP/GL/reports khớp, process owner ký, rollback và support readiness đạt.
- Integration owner xác nhận message/retry; AP/Finance owner xác nhận nghĩa vụ và GL; IAM/security xác nhận quyền; Operations/release manager xác nhận triển khai, monitoring và rollback; người có thẩm quyền quyết định Go.

## 21. Báo cáo test summary và release decision

Một test summary cần cho người quyết định biết tình trạng thật, không chỉ phần trăm pass.

### 21.1. Nội dung test summary

- Release ID và package version.
- Scope và change item.
- Environment và data snapshot.
- Critical transaction coverage.
- Số test planned/executed/pass/fail/blocked/not run.
- Defect theo severity và owner.
- Kết quả regression/integration/UAT.
- Đối soát tài chính/dữ liệu.
- Access/SoD và security result.
- Performance/recovery nếu áp dụng.
- Known issue và risk acceptance.
- Khuyến nghị Go/No-go.
- Chữ ký tester, process owner và test lead.

### 21.2. Không dùng một tỷ lệ pass đơn lẻ

Ví dụ 98% test pass vẫn có thể là No-go nếu 2% còn lại là giao dịch thanh toán, posting hoặc kiểm soát critical. Ngược lại, một số test phụ chưa chạy có thể được đánh giá theo phạm vi và rủi ro nếu policy cho phép. Mỗi test chưa chạy phải có lý do, owner và quyết định chấp nhận.

### 21.3. Decision log

Ghi:
- Thời điểm và người dự họp.
- Release ID.
- Gate pass/fail.
- Defect và rủi ro còn lại.
- Quyết định Go/No-go/defer.
- Phạm vi được phép.
- Điều kiện trước triển khai.
- Người chịu trách nhiệm và deadline.
- Mốc đánh giá lại.

## 22. Theo dõi sau release

Sau khi cập nhật được phê duyệt và triển khai:
- Chạy smoke test và critical transaction validation.
- Theo dõi queue, batch, error rate và response time.
- Kiểm tra chứng từ và số dư đầu tiên.
- Theo dõi duplicate, pending và rejected transaction.
- Kiểm tra quyền và audit trail.
- Theo dõi incident theo module.
- Cập nhật known issue/FAQ.
- Thực hiện post-implementation review (PIR).
- Đóng release khi evidence và owner confirmation đầy đủ.

Nếu xuất hiện dấu hiệu vi phạm gate sau release, kích hoạt incident/rollback theo runbook; không chờ tới cuộc review định kỳ.

## 23. KPI cho kiểm thử và quản trị release

| KPI | Cách đo | Ý nghĩa |
|---|---|---|
| Critical transaction coverage | Test critical đã chạy / test critical trong scope | Mức bao phủ |
| Critical pass rate | Test critical pass / test critical đã chạy | Kết quả giao dịch trọng yếu |
| Regression escape rate | Defect regression phát hiện sau release | Chất lượng test trước release |
| Defect reopen rate | Defect mở lại / defect đã retest | Chất lượng fix |
| Duplicate transaction count | Giao dịch trùng phát sinh trong test/production | Toàn vẹn giao dịch |
| Reconciliation variance | Chênh lệch số dư/giá trị chưa giải thích | Tính đúng dữ liệu |
| Change failure rate | Change gây incident/rollback / tổng change | Chất lượng thay đổi |
| Rollback success rate | Rollback hoàn tất đúng tiêu chí / lượt cần rollback | Khả năng phục hồi |
| Release delay rate | Release hoãn / release dự kiến | Chất lượng chuẩn bị và lập lịch |
| Post-release incident rate | Incident liên quan release trong cửa sổ theo dõi | Độ ổn định sau phát hành |
| Evidence completeness | Test có evidence/reviewer / test yêu cầu evidence | Khả năng audit |

KPI cần định nghĩa phạm vi, mẫu số, thời gian đo và owner. Không đặt mục tiêu giảm release delay bằng cách nới lỏng gate an toàn.

## 24. Checklist nghiệm thu và tiêu chí hoãn phát hành

1. **Change scope rõ:** package, version, module và dependency được xác định.
2. **Impact assessment đầy đủ:** quy trình, dữ liệu, quyền, interface và báo cáo.
3. **Critical transaction set:** có owner và test case.
4. **Traceability:** change/requirement liên kết test và evidence.
5. **Baseline:** dữ liệu, cấu hình và kết quả trước cập nhật được lưu.
6. **Environment parity:** khác biệt test/production được đánh giá.
7. **Test data:** đủ happy, negative, boundary, retry và recovery.
8. **Smoke test:** package cài đặt đạt.
9. **Regression:** giao dịch trọng yếu và vùng phụ thuộc đạt.
10. **Integration:** message, retry, duplicate và ordering được kiểm tra.
11. **Security/SoD:** quyền đúng, quyền cấm bị từ chối và audit đầy đủ.
12. **Finance/data:** số dư, chứng từ và control total khớp.
13. **Non-functional:** performance/recovery đạt theo phạm vi.
14. **Defect:** critical/high được xử lý hoặc không còn blocker theo policy.
15. **Retest:** fix được chạy lại và regression liên quan đạt.
16. **Business sign-off:** process owner xác nhận.
17. **Operations readiness:** monitoring, runbook, người trực và vendor sẵn sàng.
18. **Rollback:** trigger, thời lượng và kiểm chứng có bằng chứng.
19. **Decision gate:** người có thẩm quyền ký Go/No-go.
20. **Communication:** người dùng biết lịch, phạm vi và kênh hỗ trợ.
21. **Post-release monitoring:** có owner, KPI và PIR.

Hoãn phát hành khi một giao dịch trọng yếu thất bại, số dư hoặc dữ liệu chưa đối soát, có nguy cơ duplicate/loss, quyền hoặc SoD sai, defect critical/high chưa được kiểm soát, thiếu bằng chứng, rollback chưa sẵn sàng hoặc không còn đủ thời gian xác minh và khôi phục. Một quyết định hoãn có căn cứ bảo vệ tính liên tục của hoạt động, dữ liệu và kiểm soát tài chính. Bản cập nhật chỉ nên được đưa vào production khi test evidence, business sign-off, operations readiness và thẩm quyền phê duyệt đều đạt.
