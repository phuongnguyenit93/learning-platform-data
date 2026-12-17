# Đặc tả phần mở rộng phê duyệt đơn mua kèm tiêu chí giữ nguyên hành vi sau nâng cấp

## 1. Bối cảnh và mục tiêu

Trong **ERP_IMPLEMENTATION**, doanh nghiệp cần cấu hình quy trình mua hàng để kiểm soát ngân sách, thẩm quyền, rủi ro nhà cung cấp và tính hợp lệ của đơn mua (Purchase Order – PO). Phần lớn giải pháp ERP có sẵn chức năng phê duyệt theo hạn mức, pháp nhân, nhóm mua, loại chứng từ hoặc đơn vị tổ chức. Tuy nhiên, có thể xuất hiện yêu cầu đặc thù mà cấu hình chuẩn không đáp ứng đầy đủ, chẳng hạn phải bổ sung một bước kiểm tra nguồn ngân sách dự án, đánh giá rủi ro nhà cung cấp hoặc xác minh một điều kiện liên phòng ban trước khi phát hành PO.

Khi đó, dự án có thể cần **phần mở rộng (extension)** cho workflow phê duyệt. Nếu chỉ viết yêu cầu “thêm bước duyệt” hoặc “kiểm tra thêm điều kiện”, nhóm phát triển dễ tạo ra một thay đổi gắn chặt vào mã nội bộ của ERP, làm sai thứ tự phê duyệt, bỏ qua kiểm soát chuẩn hoặc bị hỏng khi nhà cung cấp nâng cấp sản phẩm.

Một đặc tả tốt phải trả lời rõ: vấn đề nghiệp vụ nào chưa được đáp ứng; vì sao cấu hình chuẩn chưa đủ; phần mở rộng được gọi tại điểm nào; dữ liệu đầu vào và kết quả đầu ra là gì; nó được phép thay đổi hành vi nào; những hành vi chuẩn nào phải giữ nguyên; lỗi được xử lý ra sao; và làm thế nào chứng minh phần mở rộng vẫn hoạt động sau nâng cấp.

Sau bài học, người học có thể:

- Phân biệt cấu hình chuẩn, thay đổi quy trình và phần mở rộng kỹ thuật.
- Chuyển khoảng trống fit–gap thành yêu cầu phần mở rộng có thể kiểm thử.
- Đặc tả trigger, input, output, business rule, extension point, quyền và audit.
- Xác định ranh giới giữa chức năng chuẩn của ERP và logic tùy biến.
- Thiết kế hợp đồng tương thích để hạn chế phụ thuộc vào chi tiết nội bộ không được hỗ trợ.
- Xây dựng baseline hành vi và bộ kiểm thử hồi quy trước/sau nâng cấp.
- Đặt tiêu chí nghiệm thu về chức năng, bảo mật, hiệu năng, khả năng bảo trì và khả năng nâng cấp.

Bài dùng ví dụ doanh nghiệp muốn bổ sung kiểm tra ngân sách dự án cho PO. Các hạn mức và dữ liệu trong ví dụ là giả định đào tạo; đặc tả thực tế phải được Process Owner, Procurement, Finance, IT và nhà cung cấp giải pháp xác nhận.

## 2. Bắt đầu bằng fit–gap và nguyên tắc “chuẩn trước, mở rộng sau”

Không nên quyết định viết extension chỉ vì người dùng quen một thao tác trong hệ thống cũ. Trước khi thiết kế, cần kiểm tra chức năng chuẩn của ERP, tham số cấu hình, workflow engine, business rules, API và các điểm mở rộng được nhà cung cấp hỗ trợ.

### 2.1. Phân biệt các cách đáp ứng

| Cách đáp ứng | Khi phù hợp | Ví dụ |
| --- | --- | --- |
| **Cấu hình chuẩn** | Chức năng có sẵn, chỉ cần tham số hóa | Ngưỡng duyệt PO, cấp duyệt theo pháp nhân |
| **Điều chỉnh quy trình** | Doanh nghiệp có thể thay cách làm để dùng chức năng chuẩn | Thống nhất một nhóm mua hoặc chuẩn hóa loại PO |
| **Extension được hỗ trợ** | Có extension point/API chính thức và logic đặc thù không thể cấu hình | Gọi dịch vụ kiểm tra ngân sách dự án tại thời điểm submit |
| **Tích hợp hệ thống ngoài** | Dữ liệu hoặc quyết định thuộc một hệ thống chuyên trách | Lấy trạng thái phê duyệt ngân sách từ hệ thống quản lý dự án |
| **Customization sâu/core modification** | Chỉ xem xét khi không có cách phù hợp khác và rủi ro được chấp nhận | Sửa logic lõi hoặc đối tượng nội bộ không có hợp đồng mở rộng ổn định |

Ưu tiên cấu hình chuẩn và extension point được hỗ trợ. Tránh sửa trực tiếp mã lõi hoặc phụ thuộc vào bảng nội bộ, hook không công bố, tên class không cam kết ổn định hay thao tác database ngoài API. Các cách này có thể làm tăng chi phí kiểm thử và nâng cấp.

### 2.2. Bằng chứng cần có trước khi đề xuất extension

- Kết quả fit–gap mô tả chức năng chuẩn đã kiểm tra.
- Cấu hình hoặc workflow chuẩn đã thử và lý do chưa đáp ứng.
- Yêu cầu nghiệp vụ và rủi ro nếu không xử lý.
- Các phương án thay thế, chi phí và tác động vận hành.
- Extension point/API được nhà cung cấp hỗ trợ (nếu có).
- Chủ sở hữu nghiệp vụ và người phê duyệt quyết định tùy biến.

Nếu chưa xác minh được sản phẩm có extension point phù hợp hay không, ghi đây là **điểm cần xác nhận với nhà cung cấp/kiến trúc sư**, không giả định một API cụ thể tồn tại.

## 3. Tình huống nghiệp vụ mẫu

Doanh nghiệp dùng ERP để tạo và phê duyệt PO. Quy trình chuẩn hiện có:

1. Người mua tạo PO từ PR hoặc hợp đồng đã duyệt.
2. ERP kiểm tra trường bắt buộc và hạn mức theo ma trận.
3. PO đi qua các cấp phê duyệt theo giá trị và pháp nhân.
4. Khi đủ phê duyệt, PO được phát hành tới nhà cung cấp.

Một số PO thuộc **dự án đầu tư (CAPEX/project procurement)** cần xác minh ngân sách dự án trước khi chuyển sang cấp duyệt tiếp theo. Hệ thống quản lý dự án bên ngoài là nguồn chuẩn về hạn mức ngân sách đã được phê duyệt và số tiền còn khả dụng. ERP chuẩn chưa có điều kiện cấu hình để truy vấn trạng thái này theo dự án tại đúng điểm gửi duyệt.

Yêu cầu đề xuất: khi PO thuộc loại CAPEX và có mã dự án, workflow gọi dịch vụ ngân sách để xác minh phần cam kết mới không vượt số dư ngân sách được phép. Nếu dịch vụ trả về đủ điều kiện, PO tiếp tục tuyến duyệt chuẩn. Nếu vượt ngân sách hoặc dự án không hợp lệ, PO bị giữ và chuyển tới Finance/Project Owner theo quy trình ngoại lệ.

### 3.1. Giới hạn phạm vi

Extension chỉ bổ sung **bước kiểm tra ngân sách dự án**. Nó không tự:

- Phê duyệt PO thay cho các cấp có thẩm quyền.
- Thay đổi giá trị PO hoặc dòng hàng.
- Sửa số dư ngân sách trong hệ thống nguồn.
- Bỏ qua kiểm tra chuẩn của ERP.
- Ghi sổ kế toán hoặc phát hành PO.
- Thay thế phê duyệt CAPEX nếu ma trận yêu cầu một cấp duyệt riêng.

Ranh giới này giúp tránh việc extension dần trở thành một workflow độc lập, khó kiểm soát và trùng chức năng chuẩn.

## 4. Chuyển nhu cầu thành yêu cầu có thể kiểm thử

Một yêu cầu extension nên có ID, mục tiêu, tác nhân, phạm vi, điều kiện, kết quả và tiêu chí nghiệm thu.

### 4.1. Mẫu yêu cầu chức năng

| Thành phần | Nội dung mẫu |
| --- | --- |
| Requirement ID | EXT-PO-BUD-001 |
| Tên | Kiểm tra ngân sách dự án trước khi tiếp tục phê duyệt PO CAPEX |
| Vấn đề | ERP chuẩn chưa kiểm tra số dư ngân sách dự án từ hệ thống nguồn tại thời điểm submit |
| Người dùng | Buyer, Finance, Project Owner, Approver |
| Trigger | PO CAPEX được gửi vào workflow hoặc tới approval node đã định nghĩa |
| Phạm vi | Pháp nhân TM01, nhóm mua M01, PO có project ID hợp lệ |
| Ngoài phạm vi | PO thường, PO không gắn dự án, sửa số dư trong hệ thống ngân sách |
| Input | PO ID/version, pháp nhân, project ID, currency, approval amount, ngày hiệu lực |
| Rule | Xác minh dự án còn hiệu lực và số dư đủ cho phần cam kết cần kiểm tra |
| Output | PASS, HOLD, REJECT/INVALID hoặc TECHNICAL_ERROR theo hợp đồng |
| Tác động workflow | Chỉ PASS mới được tiếp tục node duyệt chuẩn |
| Audit | Lưu request ID, response ID, thời điểm, policy version và kết quả |
| Owner | Process Owner Procurement phối hợp Finance |
| Acceptance | Test case đạt, không bypass kiểm soát chuẩn, có audit và xử lý lỗi |

### 4.2. User story

> Là người phụ trách mua hàng CAPEX, tôi muốn ERP xác minh ngân sách dự án trước khi PO đi tiếp trong workflow, để tránh cam kết vượt ngân sách và bảo đảm mọi quyết định có thể truy vết.

User story chỉ diễn đạt nhu cầu. Nó cần được bổ sung bằng rule, dữ liệu, ngoại lệ, bảo mật, thời gian phản hồi và tiêu chí nghiệm thu.

## 5. Xác định trigger và vị trí trong workflow

Extension phải được gọi tại một điểm rõ ràng của vòng đời PO. Trigger sai có thể dẫn đến kiểm tra quá sớm, quá muộn hoặc lặp lại không cần thiết.

### 5.1. Trigger đề xuất

Với tình huống mẫu, trigger là **sự kiện submit PO CAPEX vào workflow phê duyệt** sau khi dữ liệu cơ bản đã được xác thực và trước khi PO chuyển tới node phê duyệt tiếp theo.

Cần xác định:

- Gọi khi tạo mới hay mỗi lần gửi duyệt?
- Gọi lại khi thay đổi project ID, giá trị, currency, dòng hàng hoặc pháp nhân?
- Có gọi lại khi trả về rồi gửi lại không?
- Có cần kiểm tra trước khi phát hành PO hay ở từng approval node?
- Có cần giữ reservation ngân sách trong lúc chờ duyệt không?
- Khi PO bị hủy hoặc giảm giá trị, có giải phóng reservation không?

Không gọi ở mọi lần người dùng mở màn hình. Cũng không chỉ gọi lúc phát hành nếu chính sách yêu cầu kiểm tra trước khi cấp duyệt.

### 5.2. Sơ đồ vị trí extension

```mermaid
flowchart TD
    A["Buyer tạo/sửa PO"] --> B["ERP chuẩn: kiểm tra dữ liệu và trạng thái"]
    B --> C{"PO có thuộc CAPEX/project scope?"}
    C -->|Không| D["Tiếp tục workflow chuẩn"]
    C -->|Có| E["Extension: kiểm tra ngân sách dự án"]
    E --> F{"Kết quả dịch vụ"}
    F -->|PASS| G["Tiếp tục approval matrix chuẩn"]
    F -->|HOLD/INVALID| H["Giữ PO và tạo exception task"]
    F -->|TECHNICAL_ERROR| I["Retry theo policy hoặc giữ chờ"]
    G --> J["Các cấp duyệt chuẩn"]
    J --> K["Đủ phê duyệt"]
    K --> L["ERP chuẩn: phát hành PO"]
```

Extension là một checkpoint trước tuyến duyệt, không phải một cấp duyệt thay thế. Nếu quy trình chuẩn yêu cầu Trưởng bộ phận → Giám đốc chức năng → CFO, tất cả node đó vẫn phải được thực hiện sau khi checkpoint ngân sách đạt.

## 6. Đặc tả input, output và data contract

Hợp đồng dữ liệu cần rõ để ERP và dịch vụ ngân sách không hiểu khác nhau về giá trị, tiền tệ, phiên bản hoặc trạng thái.

### 6.1. Input tối thiểu

| Trường | Kiểu/ý nghĩa | Kiểm soát |
| --- | --- | --- |
| request_id | ID duy nhất cho lần gọi | Dùng truy vết và chống xử lý lặp |
| document_id | PO ID trong ERP | Không dùng tên hiển thị làm khóa |
| document_version | Version của PO tại thời điểm submit | Phát hiện kết quả cũ cho chứng từ đã sửa |
| legal_entity_id | Pháp nhân sở hữu PO | Phải thuộc phạm vi dịch vụ |
| project_id | Mã dự án | Bắt buộc với PO CAPEX thuộc phạm vi |
| approval_amount | Giá trị cần kiểm tra | Dùng đúng value basis đã thống nhất |
| currency | Tiền tệ giá trị | Có quy tắc quy đổi rõ nếu nguồn dùng tiền khác |
| commitment_scope | Phạm vi cam kết cần xét | Ví dụ tổng PO hoặc phần thay đổi |
| effective_date | Ngày nghiệp vụ áp dụng | Dùng xác định hiệu lực ngân sách |
| requester_id | Người gửi/đề nghị | Phục vụ audit, không dùng làm nguồn quyết định ngân sách |

Không gửi toàn bộ hồ sơ PO nếu dịch vụ chỉ cần các trường trên. Tuân thủ nguyên tắc dữ liệu tối thiểu.

### 6.2. Output chuẩn hóa

| Trường | Ý nghĩa |
| --- | --- |
| response_id | ID phản hồi |
| request_id | Tham chiếu request tương ứng |
| decision | PASS, HOLD, INVALID hoặc ERROR |
| project_status | Trạng thái dự án theo hệ thống nguồn |
| available_budget | Số dư có thể cam kết, nếu được phép trả về |
| evaluated_amount | Giá trị đã kiểm tra |
| currency | Tiền tệ của kết quả |
| policy_version | Version quy tắc ngân sách |
| evaluated_at | Thời điểm kiểm tra |
| reason_code | Mã lý do chuẩn hóa |
| message | Thông báo an toàn, không lộ dữ liệu không cần thiết |
| correlation_id | Khóa liên kết log giữa hai hệ thống |

ERP phải xác minh response khớp đúng request_id và document_version. Không nhận kết quả PASS của một phiên bản PO cũ sau khi người dùng đã thay đổi giá trị hoặc project ID.

### 6.3. Data contract và versioning

Data contract cần quy định:

- Schema và kiểu dữ liệu.
- Trường bắt buộc/tùy chọn.
- Đơn vị tiền, precision và rounding.
- Mã trạng thái và reason code.
- Quy tắc timeout, retry và idempotency.
- Authentication/authorization.
- Version tương thích và quy trình thay đổi.
- SLA/độ trễ và người sở hữu giao diện.

Thay đổi tên trường, ý nghĩa amount hoặc mã trạng thái là thay đổi hợp đồng, phải đánh giá tác động tới cả hai hệ thống và test regression.

## 7. Quy tắc nghiệp vụ của extension

### 7.1. Quy tắc chính

Giả định dịch vụ ngân sách trả về số dư đã khả dụng theo cùng loại tiền tệ với giá trị cần kiểm tra. Quy tắc minh họa:

```text
Nếu PO không thuộc CAPEX/project scope:
    Không gọi extension; tiếp tục workflow chuẩn.

Nếu PO thuộc scope nhưng thiếu project_id:
    HOLD/INVALID; yêu cầu bổ sung dữ liệu.

Nếu project không hoạt động hoặc không hợp lệ:
    HOLD; chuyển Project Owner/Finance xử lý.

Nếu available_budget >= approval_amount:
    PASS; tiếp tục approval matrix chuẩn.

Nếu available_budget < approval_amount:
    HOLD; không phát hành PO; chuyển exception workflow.

Nếu dịch vụ lỗi kỹ thuật:
    Retry theo chính sách; nếu vẫn lỗi, giữ chờ và cảnh báo.
```

Ví dụ, PO cần kiểm tra 80 triệu VND, ngân sách còn khả dụng 100 triệu thì PASS. Nếu PO cần 120 triệu và ngân sách còn 100 triệu thì HOLD. Đây là kiểm tra điều kiện ngân sách, không phải quyết định cuối cùng cho phép mua hàng.

### 7.2. Giá trị kiểm tra và phần cam kết

Cần xác định dịch vụ ngân sách kiểm tra:

- Tổng giá trị PO hay giá trị tăng thêm.
- Có tính thuế, phí, cước, chiết khấu không.
- Có cộng các PO khác cùng dự án đang chờ duyệt không.
- Có tính reservation đã tạo nhưng chưa phát hành không.
- Khi sửa PO, kiểm tra tổng mới hay phần chênh lệch.
- Khi hủy PO, khi nào giải phóng cam kết.

Nếu dịch vụ chỉ kiểm tra số dư hiện tại nhưng không giữ reservation, hai PO có thể cùng thấy ngân sách 100 triệu còn lại và cùng PASS cho 80 triệu, dẫn đến tổng cam kết 160 triệu. Cần có cơ chế reservation/atomic commitment hoặc bước xác nhận lại trước khi phát hành. Cơ chế cụ thể phải do chủ ngân sách và kiến trúc sư thống nhất.

### 7.3. Thời điểm kiểm tra lại

Có thể cần kiểm tra lại:

- Khi PO được gửi duyệt lần đầu.
- Khi giá trị hoặc dự án thay đổi.
- Khi PO bị trả lại và gửi lại.
- Khi ngân sách thay đổi trong thời gian chờ.
- Ngay trước phát hành nếu reservation đã hết hạn hoặc không được giữ xuyên suốt.

Không gọi lại không cần thiết cho thay đổi không ảnh hưởng điều kiện (ví dụ sửa ghi chú), trừ khi policy yêu cầu. Ghi rõ các trường nào làm mất hiệu lực kết quả kiểm tra trước.

## 8. Trạng thái workflow và xử lý ngoại lệ

### 8.1. Trạng thái tham chiếu

| Trạng thái | Ý nghĩa |
| --- | --- |
| DRAFT | PO đang soạn |
| PENDING_BUDGET_CHECK | Đang gọi dịch vụ kiểm tra ngân sách |
| BUDGET_CHECK_PASSED | Checkpoint đạt; được tiếp tục workflow chuẩn |
| BUDGET_HOLD | Không đủ ngân sách hoặc cần quyết định bổ sung |
| BUDGET_INVALID | Thiếu/sai dữ liệu dự án hoặc dữ liệu đầu vào |
| BUDGET_TECHNICAL_ERROR | Dịch vụ không phản hồi hoặc trả lỗi kỹ thuật |
| PENDING_APPROVAL | Đang chờ các cấp duyệt chuẩn |
| APPROVED | Đủ cấp phê duyệt |
| RELEASED | PO đã phát hành |
| CANCELLED | PO bị hủy theo quyền |

Tên trạng thái là ví dụ. Cần ánh xạ vào workflow engine thực tế mà không tạo trạng thái trùng nghĩa hoặc làm sai luồng chuẩn.

### 8.2. Phân biệt lỗi nghiệp vụ và lỗi kỹ thuật

| Trường hợp | Loại | Hành động |
| --- | --- | --- |
| Không đủ ngân sách | Nghiệp vụ | HOLD và tạo exception cho Finance/Project Owner |
| Project ID không tồn tại | Dữ liệu | INVALID, yêu cầu Data Owner sửa |
| Project đã đóng | Nghiệp vụ | HOLD, không tự bỏ kiểm tra |
| API timeout | Kỹ thuật | Retry an toàn theo policy; sau ngưỡng thì giữ chờ |
| Token hết hạn | Bảo mật/kỹ thuật | Cảnh báo IT, không retry vô hạn |
| Response sai request/version | Tính toàn vẹn | Loại response, log và kiểm tra |
| Response trùng | Kỹ thuật | Idempotency; không tạo task hoặc reservation lặp |
| Dịch vụ không khả dụng | Kỹ thuật | Giữ PO ở trạng thái chờ; không mặc định PASS |

Không nên dùng một kết quả chung “failed” cho mọi trường hợp. Người dùng và đội support cần biết họ phải sửa dữ liệu, xin quyết định ngân sách hay chờ khắc phục tích hợp.

### 8.3. Fail closed hay fail open?

Với kiểm tra ngân sách là một kiểm soát bắt buộc, mặc định an toàn thường là **fail closed**: nếu không xác minh được ngân sách, PO không được đi tiếp như thể đã PASS. Chỉ được dùng ngoại lệ fail open nếu có quy định được phê duyệt, giới hạn phạm vi/giá trị, người có thẩm quyền, thời hạn và audit trail. Không để extension tự quyết định fail open chỉ để tránh gián đoạn.

## 9. Bảo toàn hành vi chuẩn của ERP

Đặc tả phải nói rõ extension được phép bổ sung điều gì và những hành vi chuẩn nào phải giữ nguyên.

### 9.1. Hành vi chuẩn cần bảo toàn

- Kiểm tra trường bắt buộc và tính hợp lệ của PO.
- Quy tắc trạng thái chứng từ và điều kiện submit.
- Approval matrix theo giá trị, pháp nhân và đơn vị.
- Phân tách nhiệm vụ, quyền người tạo/người duyệt.
- Thứ tự, phê duyệt tuần tự/song song và delegation theo policy.
- Audit trail và lịch sử thay đổi.
- Quy tắc phát hành PO và gửi thông tin cho nhà cung cấp.
- Kiểm soát sửa/hủy sau phê duyệt.
- Quy tắc tích hợp, chống trùng và xử lý giao dịch đang mở.

Extension không được:

- Bỏ qua hoặc thay thế approval node chuẩn.
- Tự thay đổi approver hoặc hạn mức ngoài ma trận.
- Ghi đè trạng thái APPROVED/RELEASED bằng cách cập nhật trực tiếp dữ liệu.
- Sửa giá trị, currency hoặc project ID mà không qua kiểm soát chứng từ.
- Tạo một PO thứ hai khi retry.
- Cho phép người dùng gọi endpoint bỏ qua kiểm tra workflow.
- Tự ghi sổ hoặc phát hành chứng từ thay cho ERP chuẩn.

### 9.2. Baseline hành vi trước khi có extension

Trước khi triển khai, lưu baseline của workflow chuẩn:

| ID | Hành vi chuẩn | Bằng chứng baseline |
| --- | --- | --- |
| BASE-01 | PO thường vẫn đi đúng ma trận chuẩn | Test PO thường dưới/trên ngưỡng |
| BASE-02 | PO CAPEX vẫn phải qua các cấp duyệt chuẩn | Test approval chain |
| BASE-03 | Người tạo không tự duyệt nếu SoD cấm | Test quyền và actor |
| BASE-04 | PO chỉ RELEASED sau khi đủ phê duyệt | Chứng từ và audit |
| BASE-05 | Sửa giá trị sau submit kích hoạt re-evaluation | Test change order |
| BASE-06 | Lỗi tích hợp không tạo PO/approval task trùng | Log và duplicate test |
| BASE-07 | Các loại PO ngoài scope không bị extension tác động | Regression scope test |

Baseline này là hợp đồng hành vi để so sánh sau khi thêm extension và sau mỗi lần nâng cấp.

## 10. Thiết kế kỹ thuật ở ranh giới được hỗ trợ

### 10.1. Dùng extension point/API được hỗ trợ

Ưu tiên hook, workflow action, business event, plugin interface hoặc API mà nhà cung cấp công bố và cam kết hỗ trợ. Đặc tả cần ghi:

- Tên/loại extension point và phiên bản API.
- Thời điểm gọi và ngữ cảnh giao dịch.
- Input/output schema.
- Quy tắc timeout và transaction boundary.
- Cơ chế authentication, authorization và secret rotation.
- Quy tắc tương thích và deprecation.
- Cách quan sát log, metrics và correlation ID.

Không giả định một tên extension point cụ thể nếu chưa xác nhận từ tài liệu sản phẩm/đối tác.

### 10.2. Không phụ thuộc vào cấu trúc nội bộ không được cam kết

Hạn chế:

- Đọc/ghi trực tiếp bảng database nội bộ.
- Gọi private method hoặc hook không công bố.
- Gắn logic vào màn hình UI thay vì quy tắc nghiệp vụ.
- Dựa vào ID tự sinh không ổn định.
- Dùng trường ẩn hoặc side effect không được mô tả.
- Chỉnh sửa core object làm mất khả năng áp dụng bản vá.

Nếu không có extension point được hỗ trợ, cần đánh giá phương án tích hợp ngoài, quy trình thủ công có kiểm soát hoặc chấp nhận rủi ro customization sâu với phê duyệt kiến trúc và chi phí nâng cấp được nêu rõ.

### 10.3. Tách logic nghiệp vụ và adapter kỹ thuật

Có thể tổ chức extension thành:

1. **Workflow adapter:** nhận event/command từ ERP và trả kết quả về đúng node.
2. **Validation layer:** kiểm tra schema, document version, scope và trường bắt buộc.
3. **Budget service client:** gọi dịch vụ nguồn với timeout, auth, correlation ID.
4. **Decision mapper:** ánh xạ response thành PASS/HOLD/INVALID/ERROR.
5. **Audit/observability:** ghi sự kiện, metrics và log không chứa dữ liệu nhạy cảm.
6. **Configuration:** endpoint, timeout, feature flag và policy version theo môi trường.

Tách các lớp giúp thay API hoặc nhà cung cấp dịch vụ mà không phải sửa logic workflow cốt lõi.

## 11. Tính nhất quán, idempotency và giao dịch đồng thời

### 11.1. Retry không được tạo tác động lặp

Nếu ERP gọi dịch vụ ngân sách và timeout trước khi nhận response, không biết dịch vụ đã xử lý request hay chưa. Cần request_id/idempotency key ổn định cho một lần kiểm tra logic; dịch vụ có thể trả lại kết quả trước đó thay vì tạo reservation mới.

Nếu người dùng gửi lại PO sau khi sửa version, đó là lần đánh giá mới và cần key mới hoặc key gắn với document version mới. Không dùng cùng key cho hai phiên bản nội dung khác nhau.

### 11.2. Chống vượt ngân sách do hai PO đồng thời

Giả sử ngân sách còn 100 triệu. Hai PO độc lập, mỗi PO 80 triệu, được kiểm tra gần như đồng thời. Nếu cả hai chỉ đọc available budget 100 triệu rồi trả PASS, tổng cam kết có thể vượt mức.

Có một số cách thiết kế:

- Dịch vụ ngân sách tạo reservation nguyên tử cho mỗi PO.
- Dịch vụ dùng optimistic concurrency/version để chỉ chấp nhận một cập nhật hợp lệ.
- ERP kiểm tra lại và giữ cam kết trước khi phát hành.
- Có cơ chế giới hạn giao dịch đồng thời theo dự án.

Đặc tả phải chỉ rõ **ai sở hữu reservation**, thời điểm tạo/giải phóng, thời hạn, cách xử lý PO sửa/hủy và đối soát reservation với cam kết thực tế. Chỉ đọc số dư không đủ nếu yêu cầu là ngăn cam kết vượt ngân sách trong môi trường nhiều giao dịch đồng thời.

### 11.3. Giao dịch giữa hai hệ thống

ERP và dịch vụ ngân sách không nhất thiết nằm trong cùng một transaction database. Không giả định rollback một phía sẽ tự rollback phía kia. Cần quy tắc bù trừ:

- Nếu ERP submit thất bại sau khi reservation thành công, gửi yêu cầu release reservation.
- Nếu release reservation thất bại, tạo reconciliation item và cảnh báo.
- Nếu response đến muộn sau khi PO đã bị hủy, bỏ qua hoặc bù trừ theo state machine.
- Nếu PO đổi version trong lúc request đang xử lý, không áp dụng response cho version mới.

## 12. Bảo mật, phân quyền và dữ liệu

Extension thường dùng service account để gọi dịch vụ ngoài. Cần xác định:

- Danh tính service account và quyền tối thiểu.
- Authentication mechanism và cách quản lý/luân chuyển secret.
- Phạm vi pháp nhân/dự án được phép truy vấn.
- Mã hóa khi truyền và bảo vệ dữ liệu ở log/monitoring.
- Dữ liệu nào được phép gửi sang dịch vụ ngoài.
- Người có quyền xem kết quả ngân sách và lý do HOLD.
- Quy trình thu hồi quyền khi extension ngừng hoạt động.
- Kiểm tra lỗ hổng, dependency và quyền của package trước release.

Không gửi thông tin nhà cung cấp, giá mua hoặc dữ liệu dự án nhiều hơn mức cần thiết. Không ghi token, password hoặc toàn bộ payload nhạy cảm vào log. Các lỗi hiển thị cho người dùng nên dùng reason code an toàn; chi tiết kỹ thuật để trong log có phân quyền.

## 13. Khả năng quan sát và hỗ trợ vận hành

Một extension không thể vận hành ổn định nếu không biết request nào đang chờ, response nào lỗi hoặc reservation nào chưa được giải phóng.

### 13.1. Log và metrics

| Loại | Trường/metric gợi ý |
| --- | --- |
| Correlation | request_id, document_id, document_version, correlation_id |
| Decision | decision, reason_code, policy_version, evaluated_amount/currency |
| Timing | request_time, response_time, latency, timeout_count |
| Reliability | success rate, error rate, retry count, duplicate count |
| Queue | số request pending, tuổi request, dead-letter count |
| Budget control | reservation created/released, reservation mismatch |
| Security | service account, scope, authorization failure (không log secret) |

### 13.2. Cảnh báo và runbook

Cần cảnh báo khi:

- Tỷ lệ timeout/error vượt ngưỡng.
- Request chờ quá SLA.
- Có response sai document version.
- Reservation không được giải phóng sau hủy PO.
- Một PO nhận nhiều kết quả khác nhau cho cùng request.
- Extension không thể kết nối dịch vụ ngân sách.
- Có dấu hiệu gọi API ngoài phạm vi hoặc lỗi xác thực.

Runbook phải có người sở hữu nghiệp vụ và kỹ thuật, cách kiểm tra trạng thái dịch vụ nguồn, retry an toàn, xử lý exception và đối soát reservation. Không hướng dẫn người dùng tự đổi trạng thái PO sang PASS để “làm tiếp”.

## 14. Tiêu chí tương thích và giữ hành vi sau nâng cấp

Đây là trọng tâm của đặc tả. Một extension chỉ hoạt động ở phiên bản hiện tại chưa đủ; phải có cơ sở kiểm chứng khi ERP, workflow engine, API hoặc dịch vụ ngoài thay đổi phiên bản.

### 14.1. Phân loại mức tương thích

| Lớp | Nội dung cần theo dõi | Rủi ro nâng cấp |
| --- | --- | --- |
| ERP platform | Phiên bản sản phẩm, runtime, extension framework | Thay đổi lifecycle hoặc runtime |
| Workflow engine | Trigger, state transition, approval node, event semantics | Extension được gọi sai thời điểm hoặc nhiều lần |
| API/contract | Endpoint, schema, enum, auth, error code | Request/response không còn tương thích |
| Data model | Field, ID, type, precision, status | Mapping sai hoặc mất trường |
| Security | Role, service account, token scope | Quyền bị thiếu hoặc mở rộng quá mức |
| Integration | Timeout, retry, event ordering, idempotency | Trùng/mất sự kiện |
| Configuration | Feature flag, endpoint, parameter | Trỏ sai môi trường hoặc tắt nhầm kiểm soát |
| Business policy | Approval matrix, value basis, project rule | Hành vi hợp lệ thay đổi nhưng test không cập nhật |

### 14.2. Hợp đồng hành vi phải ổn định

Đặc tả cần xác định các bất biến (*invariants*):

1. PO ngoài scope không bị extension chặn hoặc thay đổi tuyến chuẩn.
2. PO CAPEX thuộc scope phải qua checkpoint ngân sách trước node đã quy định.
3. Chỉ response PASS hợp lệ cho đúng document version mới cho phép tiếp tục.
4. HOLD/INVALID/ERROR không được chuyển thành PASS ngầm.
5. Extension không thay thế hoặc bỏ qua bất kỳ approval node chuẩn nào.
6. Người không đủ quyền không thể gọi endpoint để vượt workflow.
7. Retry cùng request không tạo reservation hoặc task trùng.
8. Hủy/sửa PO xử lý reservation theo quy tắc.
9. Mọi quyết định đều có audit trail và correlation ID.
10. Khi extension không khả dụng, hành vi theo fail policy đã được phê duyệt.

Các bất biến này là tiêu chí nghiệm thu và là nền tảng regression test sau nâng cấp.

### 14.3. API compatibility

Với mỗi API, ghi:

- Phiên bản đang dùng và phiên bản hỗ trợ.
- Trường bắt buộc, tùy chọn và mặc định.
- Enum/status và cách xử lý giá trị chưa biết.
- Error code có thể retry và không retry.
- Chính sách deprecation và thời gian chuyển đổi.
- Cách kiểm thử contract trước khi nâng cấp.
- Chủ sở hữu phía ERP và phía dịch vụ ngân sách.

Nếu API thêm trường tùy chọn, extension có thể bỏ qua nếu hợp đồng cho phép. Nếu đổi ý nghĩa trường amount hoặc trạng thái PASS, đó là thay đổi phá vỡ tương thích và phải có phiên bản/adapter mới cùng kiểm thử.

## 15. Bộ kiểm thử baseline và regression trước/sau nâng cấp

### 15.1. Baseline trước khi có extension

Chạy và lưu kết quả của các kịch bản chuẩn trước khi cài extension:

| ID | Kịch bản | Kết quả baseline |
| --- | --- | --- |
| BASE-01 | PO thường, giá trị dưới ngưỡng | Theo approval matrix chuẩn |
| BASE-02 | PO thường, giá trị trên ngưỡng | Đủ các cấp duyệt chuẩn |
| BASE-03 | PO CAPEX trước extension | Ghi nhận hành vi hiện tại và khoảng trống |
| BASE-04 | Người tạo cũng là approver/delegate | SoD chuẩn được thực thi |
| BASE-05 | Sửa PO sau submit | Re-evaluation theo workflow chuẩn |
| BASE-06 | Hủy PO đang chờ | Trạng thái và task được xử lý đúng |
| BASE-07 | API chuẩn hoặc tích hợp khác | Không bị ảnh hưởng ngoài phạm vi |

Baseline giúp chứng minh extension chỉ bổ sung đúng hành vi đã yêu cầu.

### 15.2. Kiểm thử chức năng extension

| Test ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| EXT-01 | PO thường không thuộc scope | Không gọi dịch vụ; workflow chuẩn giữ nguyên |
| EXT-02 | PO CAPEX, project hợp lệ, ngân sách đủ | PASS và tiếp tục approval matrix chuẩn |
| EXT-03 | PO CAPEX vượt ngân sách | HOLD; không đi tiếp hoặc phát hành |
| EXT-04 | Thiếu project ID | INVALID/HOLD; yêu cầu bổ sung |
| EXT-05 | Project không hoạt động | HOLD và chuyển đúng owner |
| EXT-06 | Dịch vụ timeout | Retry theo policy; cuối cùng giữ chờ, không PASS |
| EXT-07 | Response sai request ID/document version | Loại response và ghi log |
| EXT-08 | Gửi lại cùng request | Không tạo reservation/task trùng |
| EXT-09 | PO tăng giá trị sau PASS | Hủy hiệu lực kết quả cũ và kiểm tra lại |
| EXT-10 | PO bị hủy sau reservation | Reservation được giải phóng hoặc tạo reconciliation case |
| EXT-11 | Hai PO đồng thời cùng dùng ngân sách | Không cho tổng cam kết vượt quy tắc |
| EXT-12 | User gọi endpoint trực tiếp | Bị từ chối nếu không có quyền/đúng workflow context |

### 15.3. Kiểm thử nâng cấp

Mỗi lần nâng ERP hoặc thành phần phụ thuộc, tối thiểu:

- Cài extension trên phiên bản đích trong môi trường thử.
- Kiểm tra extension point và API contract.
- Chạy smoke test và contract test.
- Chạy lại các bất biến BASE và EXT.
- Kiểm tra workflow state transition và approval chain.
- Kiểm tra SoD, role, service account và secret reference.
- Kiểm tra timeout, retry, duplicate, reservation và compensation.
- So sánh kết quả với baseline đã ký.
- Ghi nhận sai khác và quyết định sửa extension, điều chỉnh policy hay hoãn nâng cấp.

Không chỉ chạy lại test “PASS ngân sách đủ”. Các tình huống lỗi, sửa PO, hủy PO, giao dịch đồng thời và PO ngoài scope thường phát hiện regression quan trọng hơn.

## 16. Quy trình nâng cấp và quản trị phiên bản extension

### 16.1. Trước nâng cấp

1. Kiểm tra release note và compatibility matrix của ERP/vendor.
2. Xác định API/extension point bị thêm, đổi hoặc ngừng hỗ trợ.
3. Lập danh sách extension, version, dependency và owner.
4. Tạo môi trường thử tương ứng phiên bản đích.
5. Backup cấu hình, package và dữ liệu kiểm thử cần thiết.
6. Chạy baseline/regression trên phiên bản hiện tại để xác nhận bộ test còn dùng được.
7. Đánh giá tác động, chi phí sửa và cửa sổ nâng cấp.

### 16.2. Trong nâng cấp

- Cài phiên bản extension tương thích với ERP đích.
- Kiểm tra migration/schema nếu có.
- Gán đúng endpoint, secret reference và feature flag theo môi trường.
- Chạy contract, security và workflow tests.
- Không bật extension cho toàn bộ phạm vi trước khi qua smoke test.
- Ghi version artifact, cấu hình và kết quả từng checkpoint.

### 16.3. Sau nâng cấp

- Chạy regression suite và so sánh baseline.
- Đối soát PO đang chờ, reservation và các task workflow.
- Xác nhận các PO ngoài scope vẫn đi tuyến chuẩn.
- Kiểm tra log, metrics và cảnh báo.
- Process Owner ký xác nhận hành vi nghiệp vụ.
- IT/Architect ký xác nhận tương thích kỹ thuật.
- Cập nhật compatibility matrix, release manifest và runbook.

### 16.4. Ma trận tương thích tham chiếu

| Thành phần | Phiên bản hiện tại | Phiên bản nâng cấp | Kết quả kiểm tra |
| --- | --- | --- | --- |
| ERP platform | ERP-X.Y | ERP-X.Z | Pending/Pass/Fail |
| Workflow extension API | API-v2 | API-v2 hoặc API-v3 | Contract test |
| PO Budget Extension | EXT-1.4.0 | EXT-1.4.1 | Regression |
| Budget service | BUD-2.1 | BUD-2.2 | Contract/timeout test |
| Data contract | schema-1.3 | schema-1.3/1.4 | Compatibility |
| Security role | PO-BUDGET-CHECK | role version mới | SoD/permission test |

Tên phiên bản chỉ minh họa. Không giả định vendor giữ nguyên extension API giữa mọi phiên bản; phải dựa vào tài liệu hỗ trợ và xác nhận của nhà cung cấp.

## 17. Rollback, tắt extension và phục hồi hành vi

Có thể cần tắt extension nếu dịch vụ ngân sách gặp sự cố nghiêm trọng. Tuy nhiên, tắt extension không có nghĩa tự động cho phép PO đi tiếp.

### 17.1. Các phương án

- **Feature flag OFF:** ngừng gọi extension; chỉ dùng nếu có chính sách fallback được phê duyệt.
- **Rollback extension version:** quay về bản extension tương thích trước nếu dữ liệu và API cho phép.
- **Roll-forward fix:** phát hành bản sửa mới nếu rollback có thể gây sai trạng thái/reservation.
- **Manual controlled exception:** người có thẩm quyền xử lý từng trường hợp theo quy trình khẩn cấp, có giới hạn và audit.
- **Suspend affected scope:** tạm dừng PO CAPEX thuộc phạm vi, trong khi PO thường vẫn chạy.

### 17.2. Không mở lối bypass kiểm soát

Nếu extension là kiểm soát ngân sách bắt buộc, feature flag OFF phải dẫn đến một trong các hành động được phê duyệt: giữ chờ, tạm dừng loại PO đó hoặc dùng quy trình ngoại lệ có phê duyệt độc lập. Không được tắt extension và để PO CAPEX đi qua workflow như thể đã kiểm tra ngân sách.

### 17.3. Đối soát sau phục hồi

Kiểm tra:

- PO đã PASS/HOLD trong thời gian sự cố.
- Reservation đã tạo nhưng chưa giải phóng.
- Request chưa nhận response hoặc response đến muộn.
- PO đã sửa/hủy trong thời gian dịch vụ không sẵn sàng.
- Task workflow đang chờ và các giao dịch đã phát hành.
- Bản ghi ngân sách và tổng cam kết sau khi đồng bộ lại.

## 18. Quản trị thay đổi, ownership và tài liệu bàn giao

Extension cần owner cả nghiệp vụ và kỹ thuật:

| Vai trò | Trách nhiệm |
| --- | --- |
| Process Owner Procurement | Phê duyệt yêu cầu, phạm vi, rule và hành vi mong muốn |
| Finance/Budget Owner | Xác nhận nguồn ngân sách, value basis, reservation và ngoại lệ |
| Solution Architect | Xác nhận fit–gap, extension point và tác động kiến trúc |
| ERP Functional Consultant | Cấu hình workflow chuẩn và mô tả tương tác |
| Developer/Integration Engineer | Xây adapter, xử lý API, retry và log |
| QA/Test Lead | Quản lý baseline, SIT, regression và bằng chứng |
| Security | Xác nhận service account, scope, secrets và quyền |
| Release Manager/Operations | Promotion, nâng cấp, monitoring, rollback và handover |
| Vendor/Product Support | Xác nhận API/extension compatibility và hỗ trợ phiên bản |

Hồ sơ bàn giao tối thiểu:

1. Fit–gap và quyết định vì sao cần extension.
2. Business requirement, user story và acceptance criteria.
3. Sơ đồ workflow và vị trí extension.
4. Data contract, API version và error mapping.
5. Thiết kế kỹ thuật, dependency và security model.
6. Source/artifact version, package và cấu hình theo môi trường.
7. Baseline và regression test suite.
8. Compatibility matrix và lịch sử nâng cấp.
9. Runbook, monitoring, retry, compensation và rollback.
10. Danh sách owner, SLA, known limitations và quyết định còn mở.

## 19. Bài tập thực hành

### Đề bài

Một doanh nghiệp sử dụng ERP chuẩn để phê duyệt PO. Bộ phận đầu tư yêu cầu bổ sung bước kiểm tra ngân sách dự án cho PO CAPEX.

Dữ kiện:

- PO thường không có project ID và phải tiếp tục workflow chuẩn.
- PO CAPEX có project ID và phải kiểm tra ngân sách trước cấp phê duyệt chức năng.
- Hệ thống quản lý dự án là nguồn chuẩn của ngân sách khả dụng.
- Dịch vụ ngân sách có thể trả về PASS, INSUFFICIENT_BUDGET, PROJECT_CLOSED hoặc ERROR.
- Giá trị cần kiểm tra là tổng cam kết PO sau chiết khấu, trước VAT được khấu trừ; đơn vị tiền tệ của approval policy là VND.
- PO có thể bị sửa sau khi gửi duyệt; nếu thay đổi giá trị hoặc project ID thì kết quả kiểm tra cũ không còn hiệu lực.
- Dịch vụ ngân sách có thể timeout sau khi đã nhận request; retry không được tạo reservation trùng.
- Nếu dịch vụ không khả dụng, PO CAPEX phải giữ chờ; PO thường không bị ảnh hưởng.
- Các cấp duyệt chuẩn của ERP vẫn phải được thực hiện sau khi checkpoint ngân sách PASS.

**Yêu cầu:**

1. Viết requirement ID, user story, phạm vi và ngoài phạm vi cho extension.
2. Đặc tả trigger, input, output và decision rule cho bốn response của dịch vụ.
3. Xác định cách xử lý khi PO thay đổi giá trị/project ID, bị hủy hoặc gửi lại.
4. Đề xuất cơ chế chống reservation trùng và kiểm tra hai PO đồng thời cùng dùng ngân sách.
5. Liệt kê ít nhất sáu hành vi chuẩn của ERP phải giữ nguyên.
6. Xây dựng ít nhất tám test case cho chức năng và ba test case nâng cấp.
7. Nêu tiêu chí no-go nếu extension không tương thích với phiên bản ERP mới.
8. Chỉ rõ bằng chứng cần lưu để Process Owner và IT nghiệm thu.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- PO thường: không gọi extension; giữ nguyên approval chain chuẩn.
- PO CAPEX thiếu project ID: INVALID/HOLD; không bỏ checkpoint.
- PASS: tiếp tục workflow chuẩn.
- INSUFFICIENT_BUDGET: HOLD và chuyển Finance/Project Owner; không phát hành.
- PROJECT_CLOSED: HOLD/INVALID theo policy; cần owner xác minh.
- ERROR/timeout: retry an toàn, quá ngưỡng thì giữ chờ; không fail open.
- Sửa giá trị hoặc project ID: vô hiệu kết quả cũ, đánh giá lại theo document version mới.
- Hủy PO: giải phóng reservation; nếu giải phóng lỗi, tạo reconciliation case.
- Retry cùng request: dùng idempotency key; không tạo reservation/task thứ hai.
- Hai PO đồng thời: cần reservation nguyên tử hoặc version/concurrency control; chỉ đọc số dư không đủ.
- Baseline: PO thường không bị tác động; PO CAPEX vẫn qua approval matrix; SoD, audit, trạng thái và phát hành chuẩn không bị bỏ.
- Upgrade tests: API contract, workflow trigger/state, regression ngoài scope, security/service account, retry/idempotency và reservation reconciliation.
- No-go: extension point/API không còn hỗ trợ, test baseline thất bại, response lỗi bị coi là PASS, bypass approval/SoD, hoặc không có cách đối soát reservation.
- Bằng chứng: release/version, request/response IDs, document version, rule, policy version, reservation, log, test results và sign-off.

</details>

## 20. Checklist nghiệm thu đặc tả phần mở rộng

- [ ] Có fit–gap chứng minh chức năng chuẩn/cấu hình không đáp ứng yêu cầu.
- [ ] Có quyết định kiến trúc ưu tiên extension point/API được hỗ trợ.
- [ ] Yêu cầu có ID, owner, phạm vi và ngoài phạm vi rõ ràng.
- [ ] Trigger và vị trí gọi extension trong workflow được xác định.
- [ ] Input/output, schema, version, error code và timeout được đặc tả.
- [ ] Giá trị, tiền tệ, ngày hiệu lực và reservation có định nghĩa thống nhất.
- [ ] PO ngoài scope giữ nguyên hành vi chuẩn.
- [ ] PO trong scope chỉ tiếp tục khi response hợp lệ đạt điều kiện.
- [ ] Extension không bỏ qua approval matrix, SoD, audit hoặc trạng thái chuẩn.
- [ ] Retry/idempotency và giao dịch đồng thời không tạo cam kết trùng.
- [ ] Sửa/hủy/gửi lại PO có quy tắc vô hiệu kết quả và bù trừ.
- [ ] Service account, secrets và dữ liệu gửi đi được bảo vệ.
- [ ] Có baseline trước extension và regression suite sau thay đổi/nâng cấp.
- [ ] Có compatibility matrix và kế hoạch kiểm tra API/extension point khi nâng cấp.
- [ ] Có no-go, rollback/roll-forward, feature flag và quy trình exception được phê duyệt.
- [ ] Có monitoring, runbook, owner và bằng chứng SIT/UAT.
- [ ] Process Owner, Finance, Architect, Security, QA và Operations ký theo thẩm quyền.

**Điểm cần ghi nhớ:** đặc tả extension phê duyệt PO phải mô tả cả **điều được bổ sung** và **hành vi chuẩn phải giữ nguyên**. Khi trigger, data contract, rule, lỗi, quyền, audit và cơ chế tương thích được xác định rõ, nhóm triển khai có thể kiểm thử phần mở rộng ở phiên bản hiện tại và chứng minh nó vẫn hoạt động sau nâng cấp ERP mà không phá vỡ workflow chuẩn.

