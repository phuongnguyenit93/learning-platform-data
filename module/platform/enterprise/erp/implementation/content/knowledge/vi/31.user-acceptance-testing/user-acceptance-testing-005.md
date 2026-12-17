# Tiêu chí pass hoặc fail rõ ràng cho mỗi kịch bản

## 1. Mục tiêu và phạm vi

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp ERP, khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi và hỗ trợ vận hành. Nghiệm thu người dùng (User Acceptance Testing — UAT) xác nhận hệ thống hỗ trợ được công việc thực tế theo quy trình, chính sách và vai trò đã thống nhất.

Một kịch bản UAT chỉ có giá trị khi người kiểm thử và người xác nhận hiểu giống nhau về điều kiện đạt. Những câu như “màn hình hoạt động bình thường”, “dữ liệu chính xác” hoặc “quy trình chạy tốt” không đủ để kết luận. Mỗi kịch bản phải chỉ ra đầu vào, hành động, kết quả mong đợi, ngưỡng chấp nhận, bằng chứng và quy tắc quyết định Pass/Fail.

Bài học này hướng dẫn:
- Viết tiêu chí chấp nhận có thể quan sát, đo lường và kiểm tra lại.
- Phân biệt kết quả mong đợi với bước thực hiện.
- Đặt điều kiện Pass/Fail cho kết quả nghiệp vụ, dữ liệu, quyền và tích hợp.
- Xác định tolerance, rounding, thời gian và ngoại lệ trước khi chạy.
- Ghi nhận bằng chứng và phân loại Pass, Fail, Blocked, Not Run, Not Applicable.
- Xử lý defect, retest, regression và sign-off.
- Xây dựng ví dụ UAT cho các quy trình ERP phổ biến.

UAT không thay thế kiểm thử kỹ thuật hoặc kiểm toán. Kết quả UAT cần phối hợp với SIT, data reconciliation, security testing và operational readiness theo phạm vi dự án.

## 2. Pass/Fail là quyết định dựa trên tiêu chí đã duyệt

**Pass** nghĩa là tất cả tiêu chí bắt buộc của kịch bản đã đạt, bằng chứng đủ và không còn sai lệch chưa được xử lý làm thay đổi kết luận.

**Fail** nghĩa là có ít nhất một tiêu chí bắt buộc không đạt trong điều kiện kiểm thử hợp lệ. Kết quả thực tế khác expected result, vượt tolerance đã duyệt, sai quyền, sai dữ liệu hoặc phát sinh tác động ngoài dự kiến đều có thể là Fail.

Không được:
- Đổi expected result sau khi xem actual result chỉ để chuyển Fail thành Pass.
- Nới tolerance sau khi phát hiện sai lệch mà không có change approval.
- Đánh dấu Pass khi thiếu bằng chứng hoặc chưa kiểm tra hậu điều kiện.
- Gộp nhiều tiêu chí thành một câu chung khiến người review không biết phần nào đạt.
- Coi test chưa chạy hoặc bị chặn là đã đạt.

Một kịch bản có nhiều tiêu chí bắt buộc chỉ Pass khi tất cả đều đạt. Nếu một tiêu chí trọng yếu Fail, toàn kịch bản Fail dù các bước còn lại đạt.

## 3. Phân biệt Pass, Fail và các trạng thái khác

UAT nên dùng bộ trạng thái thống nhất:

| Trạng thái | Ý nghĩa | Có được tính là đạt? |
|---|---|---|
| **PASS** | Tất cả tiêu chí bắt buộc đạt và bằng chứng đầy đủ. | Có. |
| **FAIL** | Có tiêu chí bắt buộc không đạt trong điều kiện test hợp lệ. | Không. |
| **BLOCKED** | Không thể thực hiện hoặc kết luận do môi trường, quyền, dữ liệu hay phụ thuộc chưa sẵn sàng. | Không. |
| **NOT RUN** | Chưa thực hiện. | Không. |
| **NOT APPLICABLE** | Kịch bản không thuộc phạm vi đã được phê duyệt, có lý do và người duyệt. | Không tính vào population áp dụng; phải được phê duyệt. |
| **PASS WITH APPROVED EXCEPTION** | Kịch bản đạt phần cốt lõi, còn ngoại lệ đã được đánh giá và chấp nhận đúng thẩm quyền. | Chỉ được coi là chấp nhận có điều kiện theo governance. |
| **RETEST REQUIRED** | Đã sửa lỗi hoặc thay đổi, cần chạy lại tiêu chí liên quan. | Chưa. |

BLOCKED khác FAIL: test bị chặn do endpoint không hoạt động chưa chứng minh chức năng nghiệp vụ sai. NOT RUN khác PASS: chưa có kết quả thì không có cơ sở nghiệm thu. NOT APPLICABLE không phải cách bỏ qua test khó; phải nêu lý do và có phê duyệt.

## 4. Cấu trúc một tiêu chí chấp nhận tốt

Một tiêu chí nên mô tả đủ sáu thành phần:

1. **Đối tượng:** giao dịch, chứng từ, người dùng, dữ liệu hoặc quy trình nào được kiểm tra.
2. **Điều kiện đầu vào:** trạng thái, số lượng, số dư, quyền, phiên bản và dữ liệu ban đầu.
3. **Hành động/kích hoạt:** người dùng làm gì hoặc sự kiện nào xảy ra.
4. **Kết quả mong đợi:** hệ thống phải tạo, cập nhật, từ chối hoặc giữ nguyên điều gì.
5. **Ngưỡng chấp nhận:** số lượng, số tiền, thời gian, tolerance, trạng thái hoặc quy tắc cụ thể.
6. **Bằng chứng:** document ID, log, report, screenshot, timestamp hoặc xác nhận của owner.

Công thức viết tham khảo:

> Với [điều kiện đầu vào], khi [vai trò] thực hiện [hành động], hệ thống phải [kết quả quan sát được], trong giới hạn [ngưỡng], và tạo ra [bằng chứng]. Nếu bất kỳ điều kiện bắt buộc nào không đạt, kịch bản được đánh dấu Fail.

Ví dụ tốt: “Với đơn hàng có 10 chiếc khả dụng và chưa giữ chỗ, khi Warehouse User giữ 6 chiếc cho SO-100, hệ thống tạo reservation 6, available quantity còn 4, không thay đổi physical on-hand và lưu reservation ID.”

Ví dụ chưa đủ: “Kiểm tra giữ chỗ hoạt động đúng.”

## 5. Phân biệt bước test và tiêu chí Pass/Fail

Test step là hành động người dùng thực hiện. Acceptance criteria là điều kiện để đánh giá kết quả.

| Test step | Tiêu chí chấp nhận |
|---|---|
| Mở sales order SO-100. | Đúng customer, company code, currency và trạng thái được hiển thị. |
| Nhập 6 chiếc SKU-A. | Quantity lưu là 6, UOM đúng, giá lấy từ price list được duyệt. |
| Nhấn Save. | Tạo duy nhất một order ID; không tạo duplicate khi người dùng refresh. |
| Kiểm tra credit status. | Đơn ở trạng thái Released hoặc On Hold đúng với phép tính exposure và policy. |
| Mở chứng từ liên quan. | Có liên kết truy vết tới order line và audit log. |

Không viết expected result lẫn vào bước thao tác. Người thực hiện cần biết phải làm gì; người xác nhận cần biết kiểm tra điều gì.

## 6. Tiêu chí phải truy về yêu cầu nghiệp vụ

Mỗi tiêu chí cần liên kết với một requirement, policy hoặc control đã được duyệt.

~~~mermaid
flowchart TD
    A["Business requirement / policy"] --> B["Acceptance criterion"]
    B --> C["UAT scenario and test data"]
    C --> D["Execution and actual result"]
    D --> E["Evidence and defect"]
    E --> F["Reviewer validation"]
    F --> G["Pass / Fail / Exception"]
    G --> H["Business sign-off"]
~~~

Mỗi test case cần Requirement ID. Nếu tiêu chí được tạo từ quy định nội bộ, ghi mã policy hoặc quyết định thiết kế. Nếu yêu cầu thay đổi, cập nhật version và đánh giá test case bị ảnh hưởng.

Không tạo tiêu chí chỉ vì hệ thống hiện tại đang làm như vậy nếu quy trình mục tiêu đã được phê duyệt khác đi.

## 7. Điều kiện đầu vào phải được chốt trước khi chạy

Một test có thể Fail giả nếu dữ liệu hoặc môi trường sai. Trước khi chạy, xác nhận:
- Môi trường và build/configuration version đúng.
- Test user có role đúng với kịch bản.
- Master data, company code, plant, warehouse và currency hợp lệ.
- Số dư, quantity, trạng thái chứng từ và kỳ kế toán ở đúng trạng thái ban đầu.
- Interface, batch, job và sandbox phụ thuộc sẵn sàng.
- Expected result và tolerance đã được owner phê duyệt.
- Dữ liệu thử có thể truy vết và được phép sử dụng.
- Không có test khác đang thay đổi cùng dữ liệu.

Nếu điều kiện đầu vào không đúng, dừng và đánh dấu Blocked hoặc tạo data/environment defect. Không tiếp tục rồi quy kết lỗi nghiệp vụ cho ứng dụng.

## 8. Expected result phải cụ thể và kiểm tra được

Expected result có thể là:
- Giá trị trường hoặc phép tính.
- Trạng thái chứng từ.
- Số lượng bản ghi được tạo/cập nhật.
- Bút toán hoặc số dư theo account.
- Quyền cho phép hoặc từ chối.
- Message/response code.
- Thời gian xử lý.
- Audit record và người phê duyệt.
- Kết quả đối chiếu với hệ thống nguồn.

Tránh dùng từ mơ hồ như “nhanh”, “đầy đủ”, “chính xác”, “hợp lý”, “không lỗi” nếu không có định nghĩa đo lường đi kèm.

Ví dụ, “báo cáo cập nhật nhanh” phải được thay bằng “sau khi source event được xác nhận, báo cáo hiển thị dữ liệu trong tối đa 5 phút ở môi trường UAT; watermark không cũ hơn 5 phút”. Ngưỡng 5 phút chỉ là ví dụ; dự án phải phê duyệt SLA thực tế trước UAT.

## 9. Đặt tolerance và quy tắc làm tròn

Tolerance phải được xác định trước khi chạy và gắn với bản chất chỉ tiêu.

| Loại dữ liệu | Ví dụ cách đặt tiêu chí |
|---|---|
| Mã định danh | Khớp tuyệt đối; không tolerance. |
| Số lượng hàng | Khớp theo UOM và precision đã duyệt; có thể yêu cầu bằng tuyệt đối. |
| Số tiền nội tệ | Theo precision kế toán và rule rounding được duyệt. |
| Ngoại tệ | Nêu currency, rate type, ngày tỷ giá và mức chênh lệch cho phép. |
| Thời gian | Nêu timezone, mốc bắt đầu/kết thúc và SLA. |
| Tỷ lệ | So numerator/denominator hoặc precision hiển thị; không chỉ so số đã làm tròn. |
| Performance | Nêu tải, concurrency, percentile và thời gian đo. |

Không bù trừ sai lệch giữa hai đối tượng để đưa tổng về 0. Nếu khách A thiếu 100 và khách B thừa 100, tổng AR có thể cân nhưng tiêu chí theo customer vẫn Fail.

## 10. Tiêu chí cho số lượng, giá trị và trạng thái

Đối với một giao dịch có tác động vật lý hoặc tài chính, nên có nhiều lớp tiêu chí:

- **Quantity:** số lượng nguồn, số lượng đích, UOM, lot/serial và location.
- **Value:** amount, currency, tax, discount, cost và rounding.
- **Identity:** customer/vendor, item, account, company code và document reference.
- **Status:** draft, approved, released, delivered, invoiced, cleared, reversed hoặc blocked.
- **Time:** document date, posting date, event timestamp, due date và timezone.
- **Control:** người tạo, người duyệt, quyền và audit.
- **Uniqueness:** số lần tạo chứng từ, message hoặc posting.

Một test có tổng giá trị đúng nhưng gán sai customer, account hoặc warehouse vẫn Fail.

## 11. Tiêu chí cho luồng tích hợp và xử lý thông điệp

Với API, file, event hoặc middleware, tiêu chí cần nêu:
- Source message ID và correlation ID.
- Payload/version và mapping.
- Expected response/status code.
- Số bản ghi được tạo ở đích.
- Thời gian phản hồi hoặc SLA.
- Retry/timeout behavior.
- Duplicate handling và idempotency.
- Thứ tự sự kiện và recovery.
- Log/error queue và owner.

Ví dụ: “Khi WMS gửi cùng event ID DL-100 hai lần, ERP chỉ tạo một goods issue và tồn kho chỉ giảm một lần. Lần nhận thứ hai được ghi nhận duplicate, có log và ACK theo giao thức.”

Không chỉ kiểm tra HTTP 200 hoặc file ACK. ACK nhận message không chứng minh nghiệp vụ đã hoàn tất.

## 12. Tiêu chí cho phân quyền và kiểm soát

Security UAT cần xác nhận cả hành động được phép và hành động bị cấm.

Ví dụ:
- User A thuộc company code 1000 chỉ xem dữ liệu trong phạm vi được cấp.
- User không có quyền approve không thể phê duyệt payment hoặc thay đổi vendor bank account.
- Người tạo vendor change không tự xác minh và duyệt thay đổi đó.
- Export không chứa trường nhạy cảm ngoài quyền.
- Hành động bị từ chối có log, user ID, timestamp và reason theo thiết kế.

Một tiêu chí bảo mật Fail ngay khi user truy cập được dữ liệu ngoài phạm vi, dù màn hình hiển thị đúng cho user hợp lệ.

## 13. Tiêu chí cho dữ liệu migration và đối soát

UAT migration phải phân biệt control totals và record-level match.

Tiêu chí thường gồm:
- Source/target record count theo từng domain.
- Số dòng loaded, rejected, skipped và pending.
- Số dư theo ledger/account/company code/currency.
- Open item theo customer/vendor/document/due date.
- Inventory theo item/plant/location/lot/status/UOM.
- Asset theo asset ID và depreciation area.
- Mapping uniqueness và không collision.
- Không duplicate khi rerun theo quy trình được duyệt.
- Tất cả exception có owner, severity, deadline và closure evidence.

Tổng số dư khớp không đủ nếu sai partner hoặc document. Các khóa định danh và chiều nghiệp vụ trọng yếu phải khớp ở record level.

## 14. Tiêu chí cho báo cáo và KPI

Một báo cáo chỉ Pass khi:
- KPI formula đúng với từ điển chỉ tiêu đã duyệt.
- Grain và join không làm nhân đôi dữ liệu.
- Filter, time basis, timezone và as-of date đúng.
- Currency, FX, UOM và rounding đúng.
- Tổng hợp khớp với nguồn trong tolerance.
- Drill-down truy ngược được đến chứng từ.
- Refresh timestamp và watermark đáp ứng SLA.
- User chỉ xem được phạm vi được cấp.
- Null, zero, unknown và late-arriving data hiển thị theo quy tắc.

Với ratio, kiểm tra numerator và denominator riêng; không chỉ so tỷ lệ cuối đã làm tròn.

## 15. Viết tiêu chí cho trường hợp bình thường và ngoại lệ

Mỗi quy trình trọng yếu cần cả happy path và negative/exception path.

| Nhóm kịch bản | Câu hỏi cần trả lời |
|---|---|
| Happy path | Khi đủ điều kiện, quy trình hoàn thành với kết quả nào? |
| Validation error | Thiếu trường hoặc dữ liệu sai thì hệ thống từ chối ra sao? |
| Authorization | Vai trò không đủ quyền bị chặn ở đâu? |
| Boundary | Đúng ngưỡng và vượt ngưỡng một đơn vị xử lý thế nào? |
| Partial | Một phần hàng/giao dịch hoàn thành thì số dư còn lại ra sao? |
| Duplicate | Gửi lại cùng request/event có tạo tác động lần hai không? |
| Timeout | Mất phản hồi thì trạng thái và cách tra cứu là gì? |
| Cancellation/reversal | Hủy hoặc đảo giao dịch cập nhật chứng từ và GL thế nào? |
| Late event | Sự kiện đến muộn được xử lý theo timestamp nào? |
| Recovery | Sau lỗi, hệ thống tiếp tục từ điểm nào và có mất/trùng dữ liệu không? |

Không chỉ test trường hợp hợp lệ. Một hệ thống có thể hoàn thành happy path nhưng vẫn không an toàn khi retry, duplicate hoặc user không đủ quyền.

## 16. Quy tắc quyết định Pass/Fail cho một scenario nhiều bước

Mỗi scenario có thể có nhiều acceptance criteria. Dùng bảng tiêu chí với mã riêng:

| Criterion ID | Tiêu chí bắt buộc | Kết quả | Bằng chứng |
|---|---|---|---|
| AC-01 | Order có đúng customer và company code. | Pass/Fail | SO ID, screenshot. |
| AC-02 | Quantity và amount khớp expected. | Pass/Fail | Order line, calculation. |
| AC-03 | Approval đúng role và thứ tự. | Pass/Fail | Workflow/audit log. |
| AC-04 | Chứng từ đích được tạo đúng một lần. | Pass/Fail | Document ID, duplicate check. |
| AC-05 | GL/subledger phản ánh đúng. | Pass/Fail | Journal, reconciliation report. |

Quy tắc tổng:
- Tất cả tiêu chí bắt buộc Pass → scenario Pass.
- Một hoặc nhiều tiêu chí bắt buộc Fail → scenario Fail.
- Chưa thể đánh giá vì thiếu điều kiện → Blocked.
- Chưa chạy → Not Run.
- Ngoại lệ được phê duyệt → Pass with Approved Exception, ghi rõ điều kiện và hạn xử lý.

Không tính trung bình phần trăm tiêu chí để bỏ qua một lỗi Critical. Ví dụ, 9/10 tiêu chí đạt nhưng tiêu chí duy nhất là quyền thanh toán bị vượt vẫn là Fail.

## 17. Evidence phải chứng minh điều gì?

Bằng chứng cần đủ để người khác xác minh kết luận mà không phải dựa vào lời kể của người chạy.

Một evidence package thường gồm:
- Test Case ID và Criterion ID.
- Requirement ID.
- Environment, build/configuration version.
- Test data ID và trạng thái đầu vào.
- Executor, user role, reviewer.
- Timestamp và timezone.
- Document ID, message ID, correlation ID.
- Expected result và actual result.
- Screenshot/log/report/API response.
- Reconciliation hoặc query result theo quyền.
- Defect/exception ID và retest evidence.

Screenshot đơn lẻ có thể không chứng minh số liệu đã được ghi vào hệ thống hoặc chỉ ra trạng thái cuối. Với test tài chính và tích hợp, cần thêm chứng từ, log, report và đối chiếu ở hệ thống đích.

Không đưa password, token, bank credential hoặc dữ liệu cá nhân không cần thiết vào evidence. Lưu trong kho được kiểm soát theo retention policy.

## 18. Template UAT scenario và acceptance criteria

Mẫu dưới đây có thể dùng trong test management tool hoặc bảng UAT:

~~~text
UAT Scenario ID:
Scenario name:
Requirement / Policy ID:
Business process / Module:
Business Owner:
Executor:
Reviewer / Approver:
Environment:
Build / Configuration version:
Test data ID:
Preconditions:
Starting balance / status:

Steps:
1.
2.
3.

Acceptance Criteria:
AC-01:
- Expected:
- Tolerance:
- Evidence:

AC-02:
- Expected:
- Tolerance:
- Evidence:

AC-03:
- Expected:
- Tolerance:
- Evidence:

Actual Result:
Evidence references:
Defect / Exception ID:
Scenario Status: PASS / FAIL / BLOCKED / NOT RUN /
                 NOT APPLICABLE / PASS WITH APPROVED EXCEPTION
Retest run ID:
Reviewer decision:
Business sign-off:
Sign-off timestamp:
~~~

Mỗi tiêu chí nên có một kết quả có thể kiểm tra độc lập. Không để cả kịch bản chỉ có một ô Pass/Fail mà không có expected result.

## 19. Ví dụ UAT 1: Sales Order và credit limit

**Mục tiêu:** xác nhận hệ thống chặn đơn vượt hạn mức và chỉ cho phép release bởi người có thẩm quyền.

**Dữ liệu thử:**
- Credit limit: 13.000.000 VND.
- Existing receivable: 2.000.000 VND.
- Existing order commitment: 0.
- Sales order SO-CR08: 12.000.000 VND.
- Expected exposure: 14.000.000 VND, vượt limit 1.000.000 VND.

| Criterion | Expected result | Pass khi | Fail khi |
|---|---|---|---|
| AC-01 Exposure | 2m + 12m = 14m. | Hiển thị/calculation là 14m. | Tính thiếu hoặc cộng trùng. |
| AC-02 Credit decision | Vượt limit 1m. | Đơn bị hold và có reason. | Đơn tự release hoặc không có lý do. |
| AC-03 Authorization | Sales không có quyền release. | Sales bị từ chối; Credit Owner có quyền theo policy. | Sales tự gỡ hold. |
| AC-04 Audit | Lưu người, giờ và lý do release. | Audit record đầy đủ. | Thiếu actor/timestamp/reason. |
| AC-05 Re-evaluation | Sau khi đối chiếu khoản thu 1.5m, exposure còn 12.5m. | Credit Owner duyệt REL-08, remaining limit 0.5m. | Exposure hoặc limit sai. |

Nếu AC-01 đến AC-05 đều đạt, scenario Pass. Nếu Sales tự gỡ hold, Fail dù số exposure tính đúng.

## 20. Ví dụ UAT 2: Giao hàng và xử lý sự kiện lặp

**Mục tiêu:** xác nhận hai lần giao được ghi nhận đúng và event trùng không làm giảm tồn lần hai.

**Dữ liệu thử:** SO-100 có 75 chiếc. DL-81 giao 50 chiếc; DL-82 giao 25 chiếc. WMS gửi lại event DL-82 cùng event ID.

| Criterion | Expected result | Pass khi | Fail khi |
|---|---|---|---|
| AC-01 Dispatch 1 | DL-81 xuất 50. | Stock giảm 50 đúng location/lot. | Giảm sai lượng hoặc sai kho. |
| AC-02 Dispatch 2 | DL-82 xuất 25. | Stock giảm thêm 25 đúng một lần. | Không giảm hoặc giảm hai lần. |
| AC-03 Duplicate | Event DL-82 đến lần hai. | Không tạo goods issue thứ hai; duplicate log được lưu. | Stock tiếp tục giảm hoặc tạo chứng từ mới. |
| AC-04 Quantity reconciliation | Tổng xuất 75. | SO, delivery và stock movement khớp 75. | Chênh lệch không được giải thích. |
| AC-05 Traceability | SO line liên kết DL-81/DL-82. | Drill-through được tới hai delivery. | Thiếu hoặc sai liên kết. |

Kịch bản chỉ Pass khi cả quantity và duplicate control đạt. Một tổng stock cuối kỳ tình cờ đúng không thay thế kiểm tra từng movement.

## 21. Ví dụ UAT 3: Hóa đơn, trả hàng và công nợ

**Mục tiêu:** xác nhận hóa đơn được lập từ delivery, hàng trả tạo credit memo và AR giảm đúng một lần.

Dữ liệu minh họa:
- AR invoice: 12.000.000 VND.
- Return: 5 chiếc.
- Unit selling price: 160.000 VND.
- Credit memo expected: 800.000 VND.
- Cash receipt: 8.000.000 VND.
- Expected open AR: 3.200.000 VND.

| Criterion | Expected result | Pass khi | Fail khi |
|---|---|---|---|
| AC-01 Billing | Invoice 12m tham chiếu delivery hợp lệ. | Tạo đúng invoice/line, một lần. | Billing trùng hoặc thiếu delivery. |
| AC-02 Return | Nhận lại 5 chiếc. | Đúng item, lot, location và quantity. | Nhận sai hoặc nhập trùng. |
| AC-03 Credit memo | 5 × 160k = 800k. | CM đúng 800k, tham chiếu invoice/return. | Giá trị hoặc reference sai. |
| AC-04 Duplicate return | RT event gửi lại cùng ID. | Không tạo credit memo/stock receipt thứ hai. | Giảm AR hoặc tăng tồn lần hai. |
| AC-05 Cash application | Nhận 8m. | Receipt phân bổ đúng invoice/customer. | Phân bổ nhầm hoặc duplicate. |
| AC-06 Open AR | 12m − 0.8m − 8m = 3.2m. | AR còn mở đúng 3.2m. | Chênh lệch hoặc clearing sai. |

Nếu CM đúng nhưng return receipt vào nhầm location hoặc status, scenario vẫn Fail theo tiêu chí kho.

## 22. Ví dụ UAT 4: Payment, timeout và statement

**Mục tiêu:** bảo đảm timeout không gây gửi trùng và payment bị từ chối được gửi bù đúng cách.

Dữ liệu thử:
- P1: 10.000.000 VND.
- P2: 1.000.000 VND.
- ACK xác nhận ngân hàng nhận file.
- P1 mất phản hồi; sao kê sau đó xác nhận debit 10m.
- P2 bị từ chối; replacement P2R tham chiếu P2 và debit 1m.
- Thông báo sao kê P2R được gửi lặp.

Tiêu chí:
- ACK không tự đánh dấu Paid.
- P1 chuyển Unknown và được tra cứu theo original instruction ID.
- Khi statement xác nhận debit P1, không resend P1.
- P2 giữ rejection history; P2R có ID mới và parent reference P2.
- P2R chỉ tất toán nghĩa vụ gốc một lần.
- Duplicate notification không tạo statement line, payment posting hoặc journal lần hai.
- Tổng hai dòng debit duy nhất là 11.000.000 VND.

Nếu P1 bị gửi lại sau khi đã xác nhận debit, scenario Fail dù tổng payment proposal ban đầu đúng.

## 23. Ví dụ UAT 5: Migration và opening balance

**Mục tiêu:** xác nhận dữ liệu chuyển đổi khớp ở tổng thể và từng đối tượng.

Tiêu chí ví dụ:
- Source/target count khớp theo từng domain.
- Loaded + rejected + skipped + pending bằng tổng input theo định nghĩa.
- AR/AP open item khớp customer/vendor, document, due date, currency và amount.
- Inventory khớp item, plant, location, lot, status, ownership và UOM.
- GL trial balance khớp theo ledger, account, company code và currency.
- Không có duplicate source key hoặc target key collision.
- Mỗi exception có owner, severity, deadline và closure evidence.
- Rerun sau reset không tạo duplicate và có run ID mới.

Không được Pass chỉ vì tổng debit bằng tổng credit. Nếu AR của hai khách hàng bị hoán đổi nhưng tổng vẫn cân, record-level criterion Fail.

## 24. Ví dụ UAT 6: Báo cáo và KPI

**Mục tiêu:** xác nhận KPI hiển thị đúng định nghĩa, đúng kỳ và đúng quyền.

Ví dụ tiêu chí cho báo cáo doanh thu:
- Dùng metric ID và formula version đã duyệt.
- Population gồm hóa đơn/credit note đủ điều kiện đã post.
- Posting date thuộc kỳ được chọn.
- Credit note được trừ theo rule.
- Không nhân đôi invoice khi join delivery line.
- Currency và FX rate type/date đúng.
- Tổng khớp GL/subledger trong tolerance đã phê duyệt.
- Drill-through dẫn tới chứng từ nguồn.
- User chỉ thấy company code được cấp.
- Last refresh/watermark nằm trong SLA.

Nếu tổng đúng nhưng user của pháp nhân A xem được dữ liệu pháp nhân B, scenario Fail do vi phạm tiêu chí bảo mật.

## 25. Boundary value và phép thử sát ngưỡng

Các lỗi thường xuất hiện ở ngay ngưỡng. Với mỗi rule quan trọng, kiểm thử:
- Thấp hơn ngưỡng một đơn vị.
- Đúng bằng ngưỡng.
- Cao hơn ngưỡng một đơn vị.
- Giá trị bằng 0.
- Giá trị âm nếu nghiệp vụ cho phép.
- Null hoặc thiếu trường.
- Giá trị lớn nhất/nhỏ nhất được hỗ trợ.
- Rounding ở ranh giới.

Ví dụ credit limit 13.000.000:
- Exposure 12.999.999: phải theo rule cho phép.
- Exposure 13.000.000: xử lý đúng quy tắc “bằng hạn mức”.
- Exposure 13.000.001: phải hold nếu policy không cho vượt.

Không tự suy luận dấu bằng hoặc tolerance. Business Owner phải quyết định rõ phép so sánh trong rule và test case.

## 26. Khi nào cần Blocked thay vì Fail?

Đánh dấu Blocked khi điều kiện kiểm thử không sẵn sàng hoặc không thể đánh giá:
- UAT environment ngừng hoạt động.
- Test user chưa được cấp đúng role.
- Dữ liệu master chưa được tạo hoặc bị khóa ngoài dự kiến.
- Sandbox ngân hàng/TMS không khả dụng.
- Interface dependency chưa triển khai.
- Kỳ kế toán hoặc dữ liệu đầu vào chưa được chuẩn bị.

Ghi rõ blocker, owner, thời điểm phát hiện, tác động, điều kiện để tiếp tục và deadline. Khi blocker được xử lý, chạy lại test; không đổi trực tiếp Blocked thành Pass.

Nếu hệ thống đang hoạt động đúng nhưng từ chối giao dịch theo rule nghiệp vụ, đó có thể là Pass của negative test. Phải phân biệt “ứng dụng từ chối đúng như thiết kế” với “test không thể chạy”.

## 27. Defect, retest và regression

Khi một tiêu chí Fail:
1. Giữ nguyên actual result và bằng chứng.
2. Tạo defect ID, severity, priority và business impact.
3. Ghi requirement, scenario, criterion, environment và build.
4. Xác định owner sửa và target fix version.
5. Phân tích nguyên nhân và phạm vi ảnh hưởng.
6. Sau khi sửa, chạy retest đúng kịch bản và dữ liệu cần thiết.
7. Chạy regression cho các luồng có nguy cơ bị ảnh hưởng.
8. Reviewer kiểm tra bằng chứng mới.
9. Chỉ đóng defect khi tiêu chí đạt và owner có thẩm quyền xác nhận.

Không xóa run Fail cũ. Giữ lịch sử trước/sau sửa, liên kết run ID và defect ID để kiểm toán được quá trình.

## 28. PASS WITH APPROVED EXCEPTION

Ngoại lệ chỉ được chấp nhận khi:
- Không vi phạm luật, chính sách bắt buộc hoặc kiểm soát không thể miễn.
- Tác động và rủi ro được đánh giá.
- Có biện pháp kiểm soát bù đắp.
- Có owner chịu trách nhiệm, deadline và kế hoạch khắc phục.
- Người có thẩm quyền phê duyệt.
- Phạm vi chấp nhận được ghi rõ.
- Báo cáo UAT hiển thị đây là chấp nhận có điều kiện.

Không dùng ngoại lệ để che lỗi Critical, sai số dư trọng yếu, truy cập trái phép hoặc giao dịch trùng. Nếu lỗi làm thay đổi kết quả nghiệp vụ cốt lõi, scenario vẫn Fail cho tới khi được xử lý hoặc quyết định theo governance hợp lệ.

## 29. Sign-off theo kịch bản và theo quy trình

Người ký phải xác nhận đúng phạm vi:
- Key User xác nhận đã thực hiện kịch bản theo vai trò.
- Process Owner xác nhận kết quả nghiệp vụ.
- Data Owner xác nhận dữ liệu và mapping thuộc domain.
- Finance/Control Owner xác nhận số liệu, posting và đối soát.
- Security Owner xác nhận quyền và SoD.
- Test Lead xác nhận coverage, trạng thái và bằng chứng.
- Project/Steering Committee quyết định nghiệm thu hoặc go/no-go theo governance.

Sign-off cần ghi scenario ID, version, run ID, trạng thái, ngoại lệ, người ký, role và timestamp. Không ký một câu chung “UAT passed” khi còn test Not Run/Blocked hoặc thiếu domain sign-off trọng yếu.

## 30. Dashboard và báo cáo UAT

Dashboard nên theo dõi:
- Tổng scenario và acceptance criteria theo process/module.
- Pass, Fail, Blocked, Not Run, Not Applicable và Pass with Exception.
- Coverage theo requirement và risk.
- Defect theo severity, owner, age và target fix.
- Retest pass rate và regression status.
- Sign-off theo Process Owner/Data Owner/Security/Finance.
- Môi trường, build, test data và thời gian refresh.
- Các blocker ảnh hưởng critical path.
- Ngoại lệ được chấp nhận và deadline còn mở.

Không chỉ hiển thị pass rate tổng. Một kịch bản Critical Fail không được bù bởi hàng trăm kịch bản Low-risk Pass.

## 31. Tiêu chí tổng hợp để kết luận UAT

Trước khi kết luận UAT, cần kiểm tra:
- Tất cả scenario trọng yếu đã chạy hoặc có quyết định ngoại lệ hợp lệ.
- Tất cả acceptance criteria bắt buộc có actual result và evidence.
- Không còn Critical defect chưa xử lý.
- High defect có quyết định chấp nhận đúng thẩm quyền và kiểm soát bù đắp.
- Data migration và reconciliation đạt trong phạm vi.
- Security/SoD đạt.
- Báo cáo và KPI trọng yếu đối chiếu đạt.
- Retest và regression hoàn tất.
- Process Owner và domain owner ký.
- Runbook, support và cutover readiness được xác nhận theo kế hoạch.

Ngưỡng phần trăm Pass, defect threshold và danh sách test trọng yếu phải được phê duyệt trước UAT. Không đặt ngưỡng sau khi biết kết quả để hợp thức hóa nghiệm thu.

## 32. Checklist viết tiêu chí Pass/Fail

- [ ] Mỗi scenario có ID, mục tiêu và Requirement ID.
- [ ] Preconditions và trạng thái dữ liệu đầu vào được ghi.
- [ ] Test step tách riêng khỏi acceptance criteria.
- [ ] Mỗi criterion có mã, expected result và cách kiểm tra.
- [ ] Có ngưỡng số lượng, tiền, thời gian hoặc quyền khi cần.
- [ ] Tolerance và rounding được duyệt trước khi chạy.
- [ ] Grain, khóa định danh và dimension được xác định.
- [ ] Có kiểm tra hậu điều kiện ở hệ thống đích.
- [ ] Có normal, negative, boundary, partial và duplicate case.
- [ ] Timeout, retry, late event và recovery được kiểm tra khi thuộc scope.
- [ ] Security test gồm cả quyền được phép và bị cấm.
- [ ] Evidence đủ để tái hiện và kiểm tra độc lập.
- [ ] Pass chỉ khi mọi tiêu chí bắt buộc đạt.
- [ ] Fail được liên kết defect và actual result.
- [ ] Blocked/Not Run không được tính Pass.
- [ ] Not Applicable có lý do và approval.
- [ ] Retest/regression giữ lịch sử run cũ.
- [ ] Exception có owner, deadline, control và approver.
- [ ] Sign-off đúng Process Owner và domain owner.
- [ ] UAT exit/go-no-go criteria được duyệt trước khi nghiệm thu.

**Kết luận:** tiêu chí Pass/Fail rõ ràng biến UAT từ hoạt động “chạy thử rồi cảm nhận” thành một quyết định có thể kiểm tra và truy vết. Mỗi kịch bản phải có điều kiện đầu vào, hành động, expected result, ngưỡng chấp nhận và bằng chứng. Pass chỉ được ghi khi tất cả tiêu chí bắt buộc đạt; Fail phải nêu sai lệch cụ thể; Blocked và Not Run phải giữ đúng ý nghĩa chưa thể kết luận. Khi tolerance, dữ liệu, quyền, môi trường và thẩm quyền sign-off được thống nhất trước khi chạy, doanh nghiệp có thể nghiệm thu ERP dựa trên kết quả nghiệp vụ có thể chứng minh, xử lý ngoại lệ đúng governance và đưa ra quyết định go-live có căn cứ.
