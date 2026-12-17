# Quy trình chấp nhận kỹ thuật và nghiệp vụ trước khi phát hành

## 1. Vì sao extension và tùy chỉnh cần hai lớp chấp nhận?

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp có thể mở rộng ERP bằng cấu hình, workflow, báo cáo, API, add-on hoặc mã tùy chỉnh để đáp ứng quy trình đặc thù. Một giải pháp có thể chạy đúng trong môi trường phát triển nhưng vẫn chưa đủ điều kiện phát hành: có thể làm lộ dữ liệu, phá vỡ phân nhiệm, chậm khi tải lớn, không tương thích bản nâng cấp hoặc không có cách giám sát và khôi phục. Ngược lại, một extension có chất lượng kỹ thuật tốt vẫn có thể không đáp ứng nghiệp vụ, thiếu bằng chứng, gây thao tác khó hiểu hoặc tạo bút toán sai.

Vì vậy, trước khi phát hành cần hai lớp chấp nhận:

- **Chấp nhận kỹ thuật (Technical Acceptance):** xác nhận giải pháp được xây dựng đúng kiến trúc và tiêu chuẩn, an toàn, ổn định, có thể kiểm thử, triển khai, giám sát, bảo trì và nâng cấp.
- **Chấp nhận nghiệp vụ (Business Acceptance):** xác nhận quy trình và kết quả đáp ứng yêu cầu đã duyệt, người dùng thao tác được, dữ liệu và kiểm soát đúng, ngoại lệ được xử lý và chủ nghiệp vụ đồng ý đưa vào sử dụng.

Hai lớp này bổ sung cho nhau. Không thể lấy việc UAT đạt để bỏ qua lỗ hổng bảo mật hoặc không có rollback. Cũng không thể lấy kết quả build, unit test và review code để thay thế xác nhận của process owner.

**Cổng phát hành (Release Acceptance Gate)** là điểm quyết định có đủ bằng chứng để chuyển một extension/customization sang môi trường tiếp theo hoặc production hay không. Cổng này cần tiêu chí, người có thẩm quyền, bằng chứng và cách xử lý điều kiện chưa đạt.

Sau bài học, người học có thể:

1. Phân biệt extension, cấu hình và tùy chỉnh mã lõi; xác định lý do cần mở rộng ERP.
2. Lập tiêu chí chấp nhận kỹ thuật và nghiệp vụ từ yêu cầu đã được phê duyệt.
3. Thiết kế test, review và bằng chứng cho chất lượng, bảo mật, hiệu năng, tương thích và quy trình đầu cuối.
4. Tổ chức UAT, xử lý defect, ngoại lệ và sign-off đúng thẩm quyền.
5. Đánh giá readiness của release package, dữ liệu, vận hành, monitoring và rollback.
6. Ra quyết định phát hành, hoãn hoặc từ chối dựa trên rủi ro và bằng chứng.

## 2. Phân biệt cấu hình, extension và customization

Trước khi nghiệm thu, cần xác định chính xác thứ được xây dựng và phạm vi hỗ trợ:

| Cách thực hiện | Mô tả | Ví dụ ERP | Điểm cần nghiệm thu |
|---|---|---|---|
| **Cấu hình (Configuration)** | Dùng khả năng có sẵn của sản phẩm để điều chỉnh hành vi. | Workflow duyệt PO, dung sai đối chiếu, tham số kho. | Phạm vi hiệu lực, quyền thay đổi, kế thừa, audit và regression. |
| **Extension** | Bổ sung khả năng qua cơ chế mở rộng được sản phẩm hỗ trợ, thường qua API, event, plugin, custom field hoặc add-on. | Thêm trường tham chiếu hợp đồng trên PO và đồng bộ tới hệ thống hợp đồng qua API. | Hợp đồng API, tương thích phiên bản, quyền, lỗi tích hợp và khả năng nâng cấp. |
| **Customization** | Sửa hoặc bổ sung hành vi riêng cho doanh nghiệp; có thể dùng extension point được hỗ trợ hoặc mã riêng. | Quy tắc phân bổ chi phí đặc thù, xử lý nghiệp vụ không có trong chuẩn. | Lý do khác biệt, chi phí vòng đời, bảo trì, kiểm thử hồi quy và phụ thuộc nhà cung cấp. |
| **Core modification** | Thay trực tiếp mã lõi hoặc thành phần không được thiết kế để mở rộng. | Sửa mã xử lý chuẩn trong ERP. | Rủi ro nâng cấp và hỗ trợ rất cao; cần phê duyệt ngoại lệ đặc biệt và kế hoạch thay thế. |

Tên gọi của nhà cung cấp có thể khác nhau. Điều quan trọng là xác minh giải pháp có dùng giao diện mở rộng được hỗ trợ hay đã phụ thuộc vào thành phần nội bộ không ổn định. Không mặc định mọi custom field, script hoặc plugin đều được nhà cung cấp hỗ trợ ở mọi phiên bản.

### 2.1. Chứng minh lý do cần mở rộng

Một yêu cầu mới không tự động đồng nghĩa phải viết code. Trước khi chấp nhận giải pháp, hồ sơ quyết định nên chứng minh:

1. Quy trình chuẩn đã được khảo sát và cấu hình phù hợp chưa?
2. Có thể đáp ứng bằng cấu hình, workflow, báo cáo hoặc API chuẩn không?
3. Khác biệt là yêu cầu pháp lý/kiểm soát, lợi thế kinh doanh hay chỉ là thói quen cũ?
4. Nếu mở rộng, có ảnh hưởng đến quy trình, dữ liệu, quyền, tích hợp và báo cáo nào?
5. Ai sở hữu giải pháp, ai bảo trì và ai chịu trách nhiệm khi ERP nâng cấp?
6. Chi phí vòng đời và rủi ro có được chấp thuận không?

Nếu dùng extension để xử lý một yêu cầu chưa rõ chủ sở hữu hoặc chưa được process owner xác nhận, nhóm có thể xây đúng code nhưng giải sai vấn đề.

### 2.2. Hồ sơ thiết kế phải được baseline

Trước khi nghiệm thu, phải có các tài liệu đang có hiệu lực:

- Requirement ID, nguồn, mục tiêu, phạm vi và acceptance criteria.
- Fit-gap hoặc decision record giải thích vì sao cần extension/customization.
- Process design và business rules, gồm luồng chính và ngoại lệ.
- Solution/technical design, sơ đồ thành phần và phụ thuộc.
- Data mapping, API contract, event schema hoặc cấu trúc báo cáo.
- Security design, role/permission matrix và phân nhiệm.
- Test plan, test data, release plan và vận hành.

Không nghiệm thu theo một bản thiết kế nháp hoặc một yêu cầu chỉ được trao đổi miệng. Nếu thiết kế đổi trong quá trình làm, cập nhật baseline và truy vết thay đổi.

## 3. Mô hình cổng chấp nhận trước phát hành

Một quy trình có thể chia thành năm cổng. Tên và số cổng có thể điều chỉnh theo phương pháp dự án, nhưng đầu ra và trách nhiệm phải rõ.

| Cổng | Mục đích | Điều kiện chính | Người chịu trách nhiệm |
|---|---|---|---|
| **G1 – Design Approval** | Chấp nhận thiết kế trước khi xây dựng. | Yêu cầu, phương án, phạm vi, dữ liệu, quyền và tiêu chí test đã rõ. | Process owner và Design Authority/Architect. |
| **G2 – Technical Acceptance** | Chấp nhận chất lượng kỹ thuật của bản dựng. | Code review, build, test kỹ thuật, bảo mật, hiệu năng, tương thích và tài liệu đạt. | Technical lead/solution architect, security và QA kỹ thuật. |
| **G3 – Business Acceptance** | Chấp nhận hành vi nghiệp vụ. | SIT/UAT, dữ liệu, báo cáo, kiểm soát, hướng dẫn và ngoại lệ được xác nhận. | Process owner, key user, finance/control theo phạm vi. |
| **G4 – Release Readiness** | Xác nhận đủ điều kiện triển khai. | Gói phát hành, migration, runbook, monitoring, rollback, hỗ trợ và phê duyệt đầy đủ. | Release manager, operations, project manager và change authority. |
| **G5 – Post-release Verification** | Xác nhận sau triển khai. | Smoke test, số liệu, log, quyền và hoạt động vận hành đạt. | Application owner, operations và process owner. |

### 3.1. Điều kiện quyết định

Một cổng chỉ được đánh dấu **Passed** khi:

- Tiêu chí đã được định nghĩa trước khi kiểm thử.
- Bằng chứng gắn với đúng phiên bản, môi trường và phạm vi.
- Defect và ngoại lệ được phân loại, có người chịu trách nhiệm.
- Phê duyệt đến từ người có thẩm quyền.
- Các điều kiện bắt buộc không bị bỏ qua bằng cách đổi trạng thái thủ công.

Các trạng thái có thể dùng:

- **Pass:** đạt toàn bộ tiêu chí bắt buộc.
- **Pass with accepted exceptions:** chỉ còn ngoại lệ được phép, có rủi ro, owner, hạn xử lý và chữ ký đúng thẩm quyền.
- **Blocked:** thiếu bằng chứng, phụ thuộc hoặc phê duyệt.
- **Fail:** có tiêu chí trọng yếu không đạt.
- **Waived:** một tiêu chí được miễn theo quyết định có thẩm quyền, có lý do và kiểm soát bù; không dùng để che giấu lỗi.

Không gộp Blocked và Fail. Thiếu kết quả test do môi trường chưa sẵn sàng khác với test đã chạy và thất bại; cả hai đều chưa đủ điều kiện phát hành nhưng cách khắc phục khác nhau.

## 4. Tiêu chí chấp nhận kỹ thuật

Technical Acceptance đánh giá giải pháp được xây dựng có thể vận hành an toàn và bền vững trong kiến trúc ERP hay không.

### 4.1. Kiến trúc và tuân thủ nền tảng

Kiểm tra:

- Dùng đúng extension point, API, event hoặc cơ chế tùy biến được hỗ trợ.
- Không phụ thuộc trực tiếp vào bảng, hàm nội bộ hoặc giao diện không được cam kết ổn định nếu chưa có phê duyệt.
- Luồng dữ liệu, ranh giới transaction và nguồn dữ liệu chuẩn được mô tả.
- Phụ thuộc module, thư viện, dịch vụ ngoài và phiên bản được định danh.
- Thiết kế phù hợp mô hình pháp nhân, tenant, quyền và môi trường.
- Có sơ đồ thành phần, luồng tích hợp và quyết định kiến trúc.

Nếu phải sửa mã lõi, cần hồ sơ ngoại lệ nêu lý do không có phương án được hỗ trợ, tác động nâng cấp, chủ bảo trì, chi phí và kế hoạch thoát khỏi phụ thuộc đó.

### 4.2. Chất lượng mã và khả năng bảo trì

| Tiêu chí | Bằng chứng gợi ý |
|---|---|
| Tuân thủ coding standard và quy tắc repository | Kết quả lint/static analysis, checklist review. |
| Cấu trúc rõ, trách nhiệm thành phần hợp lý | Technical design, code review, dependency graph. |
| Xử lý lỗi có chủ đích | Test lỗi, log mã lỗi, hướng dẫn vận hành. |
| Không hard-code bí mật hoặc tham số môi trường | Secret scan, config review, manifest. |
| Không có dependency dễ tổn thương chưa xử lý | Dependency/SCA report, danh sách ngoại lệ. |
| Có unit test cho logic quan trọng | Test report và coverage phù hợp với rủi ro. |
| Có tài liệu cấu hình và triển khai | README kỹ thuật, deployment note, runbook. |
| Có owner bảo trì | Support model, backlog và đầu mối chịu trách nhiệm. |

Coverage cao không tự chứng minh code tốt. Cần kiểm tra chất lượng assertion, nhánh lỗi, dữ liệu biên và khả năng test tái lập.

### 4.3. Bảo mật và phân quyền

Kiểm tra:

- Xác thực và ủy quyền được thực hiện ở server/API, không chỉ ẩn nút trên giao diện.
- Người dùng chỉ truy cập đúng pháp nhân, kho, dữ liệu và hành động được cấp.
- Secret được lưu trong cơ chế quản lý bí mật, có quyền và thời hạn.
- Dữ liệu nhạy cảm được mã hóa/truyền an toàn theo chính sách.
- Log không chứa token, mật khẩu hoặc dữ liệu cá nhân không cần thiết.
- Extension không tạo đường vòng bỏ qua workflow, SoD hoặc audit trail.
- Kiểm thử cả quyền hợp lệ và quyền bị từ chối.
- Lỗ hổng bảo mật trọng yếu được xử lý trước phát hành.

Một extension chạy dưới service account có quyền quá rộng có thể vượt qua giới hạn người dùng cuối. Cần kiểm tra quyền hiệu lực của cả user, service identity và luồng gọi chéo.

### 4.4. Hiệu năng và khả năng mở rộng

Xác định ngưỡng theo yêu cầu thực tế, không tự đặt một con số chung cho mọi hệ thống:

- Thời gian phản hồi ở tải bình thường và tải cao.
- Số giao dịch đồng thời, số dòng dữ liệu và kích thước batch.
- Tác động đến truy vấn, khóa dữ liệu, transaction và hàng đợi.
- Timeout, retry, rate limit và back-pressure.
- Thời gian chạy job nền và ảnh hưởng đến cửa sổ khóa sổ.
- Mức sử dụng CPU, memory, database connection và API quota.
- Hành vi khi tải tăng hoặc dịch vụ phụ thuộc chậm.

Kiểm thử bằng dữ liệu và tải đại diện. Một extension xử lý nhanh với 20 bản ghi có thể chậm hoặc khóa bảng khi chạy 200.000 dòng.

### 4.5. Tính ổn định và khả năng phục hồi

Kiểm tra:

- Timeout và lỗi dịch vụ ngoài không làm mất hoặc nhân đôi giao dịch.
- Retry có giới hạn, backoff và idempotency khi thao tác có thể được gửi lặp.
- Transaction có ranh giới rõ; lỗi giữa chừng không để dữ liệu nửa hoàn tất.
- Queue có cơ chế dead-letter/replay hoặc xử lý thủ công phù hợp.
- Dữ liệu được đối soát sau khi phục hồi.
- Có cảnh báo, log, metric và correlation ID.
- Có thể dừng/tắt extension hoặc quay lại phiên bản trước theo runbook.

### 4.6. Tương thích và khả năng nâng cấp

Xác minh:

- Phiên bản ERP, edition, module, API và extension framework được hỗ trợ.
- Add-on và thư viện phụ thuộc có giấy phép và tương thích.
- Schema/data migration có thể chạy lặp an toàn hoặc có cách kiểm tra trước.
- Không phụ thuộc vào hành vi chưa được tài liệu hóa.
- Có regression test cho các luồng bị ảnh hưởng khi nâng bản.
- Có kế hoạch kiểm tra tương thích ở phiên bản ERP mục tiêu tiếp theo nếu cần.
- Có owner theo dõi thông báo deprecation và lộ trình nâng cấp.

Không chỉ kiểm tra extension chạy trên phiên bản hiện tại. Cần đánh giá chi phí khi ERP thay đổi API, schema, authentication hoặc event contract.

## 5. Tiêu chí chấp nhận nghiệp vụ

Business Acceptance chứng minh giải pháp giải quyết đúng vấn đề và có thể dùng trong vận hành thực tế.

### 5.1. Đáp ứng yêu cầu và quy trình

- Mỗi yêu cầu trong phạm vi có trạng thái và bằng chứng.
- Quy trình to-be và các vai trò khớp thiết kế được duyệt.
- Luồng chính, ngoại lệ, từ chối, hủy, sửa và gửi lại hoạt động đúng.
- Quy tắc nghiệp vụ, ngưỡng, ngày hiệu lực và điều kiện phê duyệt chính xác.
- Người dùng biết khi nào cần hành động và vì sao giao dịch bị chặn.
- Không phát sinh bước thủ công ngoài quy trình mà không được kiểm soát.

### 5.2. Dữ liệu và kết quả tài chính

Với extension ảnh hưởng giao dịch ERP, phải xác nhận:

- Dữ liệu nguồn và mapping đúng.
- Quan hệ chứng từ và trạng thái không bị sai.
- Số lượng, đơn giá, tiền tệ, thuế và làm tròn theo quy tắc.
- Tài khoản, cost center, dimension và kỳ ghi nhận đúng.
- Báo cáo chi tiết và tổng hợp đối chiếu được.
- Không tạo trùng, mất giao dịch hoặc thay đổi lịch sử ngoài thẩm quyền.

### 5.3. Kiểm soát và tuân thủ nghiệp vụ

Kiểm tra:

- Tuyến phê duyệt và hạn mức đúng.
- Người lập, người sửa và người duyệt được phân nhiệm theo chính sách.
- Ngoại lệ có lý do, người duyệt và audit trail.
- Dữ liệu pháp nhân không bị truy cập chéo ngoài phạm vi.
- Báo cáo và bằng chứng đáp ứng yêu cầu quản trị/kiểm toán.
- Người có trách nhiệm nghiệp vụ xác nhận các quy tắc thuộc phạm vi của họ.

### 5.4. Khả năng sử dụng và sẵn sàng vận hành

- Key user thực hiện được công việc mà không cần hỗ trợ liên tục.
- Nhãn, thông báo, lỗi và hướng dẫn dễ hiểu.
- Có SOP, hướng dẫn, đào tạo và kênh hỗ trợ.
- Có cách xử lý giao dịch bị treo hoặc lỗi.
- Bộ phận vận hành hiểu dashboard, cảnh báo và escalation.
- Chủ quy trình xác nhận quy trình có thể đưa vào hoạt động.

## 6. Ma trận tiêu chí chấp nhận kỹ thuật và nghiệp vụ

| Chủ đề | Chấp nhận kỹ thuật | Chấp nhận nghiệp vụ | Bằng chứng kết hợp |
|---|---|---|---|
| Tích hợp | API contract, retry, timeout, idempotency và log đúng. | Dữ liệu được chuyển đúng và đúng thời điểm nghiệp vụ. | SIT report, message log, đối soát nghiệp vụ. |
| Phân quyền | Server-side authorization, secret và audit an toàn. | Người đúng vai trò làm được việc, người sai vai trò bị chặn. | Security test, role matrix, UAT. |
| Báo cáo | Truy vấn ổn định, quyền dữ liệu và hiệu năng đạt. | Chỉ tiêu, bộ lọc và số liệu đúng định nghĩa. | Performance report, reconciliation, process owner sign-off. |
| Workflow | Trạng thái, transaction và thông báo vận hành ổn định. | Luồng duyệt, từ chối và ngoại lệ đúng chính sách. | Workflow test, approval evidence, UAT. |
| Dữ liệu | Mapping, migration, integrity và backup đạt. | Số dư và hồ sơ nghiệp vụ đúng, truy vết được. | Migration report, data sign-off, reconciliation. |
| Nâng cấp | API/dependency tương thích, regression kỹ thuật đạt. | Quy trình sau nâng cấp vẫn đúng. | Compatibility report, regression/UAT evidence. |
| Vận hành | Monitoring, log, alert, runbook và rollback có thể thực hiện. | Người vận hành biết nhận cảnh báo và xử lý sự cố. | Operational readiness review, diễn tập và xác nhận BAU. |

## 7. Ví dụ thực hành: extension tham chiếu hợp đồng trên đơn mua

### 7.1. Bối cảnh

Doanh nghiệp cần bổ sung mã hợp đồng trên Purchase Order (PO) để đối chiếu với hệ thống quản lý hợp đồng. Yêu cầu đề xuất:

- PO thuộc nhóm mua theo hợp đồng phải có mã hợp đồng hợp lệ.
- Mã được tra cứu hoặc xác thực qua API của hệ thống hợp đồng.
- Người dùng được phân quyền mới được chọn/thay mã.
- Mã hợp đồng được lưu cùng PO và truyền sang hệ thống nhận theo API contract.
- PO đã duyệt không được tự ý thay mã nếu chưa có quy trình thay đổi được duyệt.

Giải pháp dự kiến là extension dùng custom field được nền tảng hỗ trợ, một API tra cứu hợp đồng và một validation hook trước khi gửi PO. Không sửa trực tiếp mã lõi ERP.

### 7.2. Yêu cầu và tiêu chí nghiệp vụ

| Requirement ID | Yêu cầu | Acceptance criteria |
|---|---|---|
| REQ-PO-021 | PO thuộc nhóm bắt buộc phải có mã hợp đồng. | Không thể gửi duyệt/confirm PO nếu thiếu mã trong nhóm áp dụng. |
| REQ-PO-022 | Mã hợp đồng phải hợp lệ và còn hiệu lực. | Mã không tồn tại/hết hiệu lực bị chặn; lý do hiển thị cho người dùng. |
| REQ-PO-023 | Chỉ vai trò được cấp mới được sửa mã. | Người không có quyền bị từ chối ở cả UI và API; audit ghi nhận. |
| REQ-PO-024 | Mã hợp đồng truyền đúng sang hệ thống hợp đồng. | PO và thông điệp tích hợp có cùng mã; đối soát được bằng correlation ID. |
| REQ-PO-025 | Thay mã sau duyệt phải qua kiểm soát. | Thay đổi bị chặn hoặc tạo change workflow theo thiết kế; lịch sử giữ giá trị cũ/mới. |

### 7.3. Tiêu chí kỹ thuật

- Custom field dùng extension mechanism được hỗ trợ ở phiên bản ERP mục tiêu.
- API tra cứu có xác thực, timeout, rate limit và xử lý lỗi rõ.
- Không lưu token trong mã nguồn hoặc log.
- Validation không gọi API đồng bộ kéo dài đến mức làm treo giao dịch; có timeout và thông báo.
- Nếu API hợp đồng không khả dụng, hệ thống xử lý theo chính sách đã duyệt: chặn an toàn hoặc dùng cache có thời hạn/nguồn tin cậy, không tự chấp nhận mã bất kỳ.
- Event/PO payload có schema version và correlation ID.
- Gửi lại message không tạo PO hoặc cập nhật hợp đồng trùng.
- Có test tương thích và hướng dẫn cấu hình endpoint theo môi trường.

### 7.4. Bộ test mẫu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| TC-PO-021 | PO thuộc nhóm bắt buộc, để trống mã hợp đồng. | Bị chặn đúng bước; thông báo rõ trường cần bổ sung. |
| TC-PO-022 | Mã hợp đồng tồn tại, còn hiệu lực và đúng pháp nhân. | Validation đạt; người có quyền tiếp tục quy trình. |
| TC-PO-023 | Mã không tồn tại hoặc thuộc pháp nhân khác. | Bị chặn; không gửi PO sang bước tiếp theo. |
| TC-PO-024 | Mã đã hết hiệu lực. | Bị chặn hoặc yêu cầu ngoại lệ theo rule đã duyệt. |
| TC-PO-025 | Người dùng không có quyền sửa mã. | UI/API đều từ chối; có audit log. |
| TC-PO-026 | Người có quyền thay mã trước khi PO duyệt. | Lưu giá trị mới, người sửa, thời điểm và lý do nếu quy định. |
| TC-PO-027 | Người dùng thử đổi mã sau khi PO duyệt. | Bị chặn hoặc chuyển change workflow; không sửa âm thầm. |
| TC-PO-028 | API hợp đồng timeout. | Hành vi theo chính sách đã duyệt; không tự xác nhận mã không kiểm chứng. |
| TC-PO-029 | Gửi lại cùng event PO. | Không tạo bản ghi/tác động trùng; correlation ID truy vết được. |
| TC-PO-030 | Tích hợp truyền PO sang hệ thống hợp đồng. | Payload đúng schema, mã hợp đồng đúng và đối soát được. |
| TC-PO-031 | Nâng phiên bản ERP trong môi trường thử. | Extension build, validation, API và regression đạt trên phiên bản mục tiêu. |
| TC-PO-032 | Báo cáo PO theo hợp đồng. | Bộ lọc, quyền dữ liệu và tổng hợp đúng định nghĩa. |

### 7.5. Bằng chứng cần có

- Design decision và sơ đồ extension.
- API contract, schema version và tài liệu cấu hình endpoint.
- Code review, build artifact, dependency/security scan.
- Unit, integration, security và performance test report phù hợp rủi ro.
- UAT result gắn với REQ-PO-021 đến REQ-PO-025.
- Audit log cho sửa mã và từ chối quyền.
- Báo cáo đối soát PO với hệ thống hợp đồng.
- Runbook, monitoring/alert, rollback và owner vận hành.
- Sign-off kỹ thuật và nghiệp vụ theo đúng vai trò.

## 8. Quy trình Technical Acceptance

### Bước 1 – Xác định build cần nghiệm thu

Ghi release/build ID, commit hoặc package version, ERP version, extension version, dependency và môi trường. Không nghiệm thu “bản mới nhất” nếu không có định danh cụ thể.

### Bước 2 – Kiểm tra hồ sơ thiết kế và phạm vi

Đối chiếu yêu cầu, design baseline, decision record và phạm vi extension. Xác định mọi thay đổi kể từ lần review trước.

### Bước 3 – Review mã và thành phần

Kiểm tra coding standard, kiến trúc, quyền, dependency, secret, lỗi, log, transaction, idempotency và khả năng bảo trì. Lưu reviewer, kết luận và finding.

### Bước 4 – Chạy kiểm thử kỹ thuật

Chạy build, unit/component, integration, security, performance, resilience và compatibility test theo rủi ro. Test phải gắn với đúng build.

### Bước 5 – Xác minh khả năng triển khai và vận hành

Kiểm tra package, migration, config, secret, monitoring, alert, runbook, rollback và hỗ trợ. Diễn tập thao tác có rủi ro trước release khi cần.

### Bước 6 – Đóng finding và ký kỹ thuật

Phân loại finding, xác nhận defect đã sửa, ghi ngoại lệ được chấp nhận và yêu cầu tái kiểm thử. Technical lead/architect và các chủ chuyên môn ký theo ma trận.

## 9. Quy trình Business Acceptance

### Bước 1 – Chuẩn bị UAT

Chốt requirement baseline, test scenario, dữ liệu, role, expected result, phiên bản extension và môi trường. Người dùng biết phạm vi nào được kiểm tra và điều kiện nào được coi là đạt.

### Bước 2 – Chạy quy trình đầu cuối

Thực hiện cả luồng chuẩn và ngoại lệ: tạo, sửa, gửi duyệt, từ chối, gửi lại, hủy, tích hợp, ghi sổ và báo cáo nếu thuộc phạm vi.

### Bước 3 – Kiểm tra dữ liệu và kiểm soát

Đối soát số lượng, giá trị, trạng thái, quyền, nhật ký, phân nhiệm và báo cáo. Không chỉ đánh giá giao diện có hiển thị đúng.

### Bước 4 – Đánh giá người dùng và vận hành

Key user thử tác vụ thực tế; operations xác nhận runbook, cảnh báo, hỗ trợ và cách xử lý ngoại lệ. Đào tạo và SOP phải cập nhật theo phiên bản được nghiệm thu.

### Bước 5 – Xử lý defect và ngoại lệ

Ghi test result, defect ID, mức độ, owner và hạn. Nếu muốn thay đổi yêu cầu, mở CR; không sửa expected result trong test để làm cho một lỗi trở thành pass.

### Bước 6 – Sign-off nghiệp vụ

Process owner xác nhận kết quả trong phạm vi; finance/control/security hoặc pháp nhân ký thêm nếu có trách nhiệm chuyên môn riêng. Sign-off phải ghi phiên bản, phạm vi, điều kiện và ngoại lệ được chấp nhận.

## 10. Defect, ngoại lệ và waiver

### 10.1. Phân biệt các trạng thái

| Loại | Ý nghĩa | Xử lý |
|---|---|---|
| **Defect** | Kết quả không đáp ứng yêu cầu hoặc thiết kế đã duyệt. | Sửa, kiểm thử lại và lưu bằng chứng. |
| **Change Request** | Đề xuất thay đổi yêu cầu/phạm vi sau baseline. | Phân tích tác động và xin phê duyệt trước khi làm. |
| **Accepted exception** | Khác biệt đã được đánh giá và chấp nhận trong giới hạn. | Có owner, lý do, rủi ro, kiểm soát bù và hạn xử lý. |
| **Waiver** | Miễn một tiêu chí theo thẩm quyền. | Có lý do, người phê duyệt, phạm vi và điều kiện; không dùng cho rủi ro không thể chấp nhận. |
| **Blocked** | Chưa có đủ điều kiện/bằng chứng để kết luận. | Bổ sung môi trường, dữ liệu, phụ thuộc hoặc phê duyệt. |

### 10.2. Không phải defect nào cũng được waiver

Không chấp nhận waiver để bỏ qua:

- Lỗ hổng nghiêm trọng có thể gây truy cập trái phép hoặc mất dữ liệu.
- Giao dịch tài chính trọng yếu sai hoặc không thể đối soát.
- Vi phạm phân nhiệm hoặc quyền pháp lý bắt buộc.
- Mất dấu vết kiểm toán cần thiết.
- Lỗi có thể tạo giao dịch trùng hoặc thanh toán sai.
- Không có khả năng khôi phục khi triển khai có rủi ro trọng yếu.

Các tiêu chí có thể được miễn phải nằm trong chính sách và được người có thẩm quyền chấp nhận rủi ro. Không tự coi một defect là Low để đủ điều kiện phát hành.

### 10.3. Hồ sơ waiver/exception

Ghi tối thiểu:

- ID và mô tả tiêu chí không đạt.
- Build/phiên bản, môi trường và phạm vi ảnh hưởng.
- Bằng chứng và phân tích nguyên nhân.
- Rủi ro còn lại và đối tượng chịu tác động.
- Biện pháp giảm thiểu/kiểm soát bù.
- Owner và hạn xử lý.
- Người phê duyệt, ngày và điều kiện hết hiệu lực.
- Cách giám sát sau phát hành và điều kiện đóng.

## 11. Release Readiness trước production

Sau khi kỹ thuật và nghiệp vụ chấp nhận, Release Manager kiểm tra tổng thể:

| Hạng mục | Điều kiện |
|---|---|
| Release package | Đúng build/version, checksum hoặc định danh, dependency và release note. |
| Configuration | Đúng baseline, tham số môi trường, quyền và endpoint. |
| Database/schema migration | Có thứ tự, kiểm tra trước/sau, tính lặp an toàn và phương án phục hồi. |
| Data migration | Mapping, backup, đối soát, owner và sign-off. |
| Security | Secret, certificate, role, quyền service account và audit được kiểm tra. |
| Integration | Endpoint production, credential, retry, queue và giám sát được xác nhận. |
| Monitoring | Log, metric, alert, dashboard, ngưỡng và người nhận cảnh báo. |
| Runbook | Triển khai, smoke test, rollback, xử lý lỗi và escalation. |
| Support | Owner, lịch trực, hypercare, SLA và kênh hỗ trợ. |
| Communication | Người dùng, đơn vị liên quan và thời gian gián đoạn đã được thông báo. |
| Approval | Technical Acceptance, Business Acceptance và change approval đã đủ. |

### 11.1. Triển khai theo từng bước

Một release có thể gồm:

1. Xác nhận change window và đóng băng thay đổi liên quan.
2. Backup/snapshot và kiểm tra khả năng phục hồi.
3. Triển khai extension package và migration theo thứ tự.
4. Áp cấu hình và secret theo môi trường.
5. Chạy smoke test và kiểm tra log/monitoring.
6. Mở dần quyền hoặc traffic nếu kiến trúc hỗ trợ.
7. Process owner/key user xác nhận luồng nghiệp vụ trọng yếu.
8. Theo dõi hypercare, đối soát và đóng release khi đạt tiêu chí.

### 11.2. Rollback và forward-fix

Quyết định rollback phải xem:

- Extension có thể tắt độc lập hay không.
- Schema/data migration có tương thích ngược không.
- Giao dịch đã phát sinh có thể giữ, đảo hoặc xử lý tiếp như thế nào.
- API/message đã gửi ra hệ thống ngoài có cần đối soát hoặc bù trừ không.
- Cấu hình và phiên bản trước có thể phục hồi không.

Không giả định gỡ package sẽ tự đảo dữ liệu đã tạo. Với migration không thể đảo, có thể cần forward-fix hoặc script khôi phục dữ liệu được phê duyệt. Runbook phải nêu điều kiện chọn phương án và người ra quyết định.

## 12. Post-release verification và bàn giao vận hành

Sau production release:

- Xác nhận build/version và cấu hình thực tế khớp release manifest.
- Chạy smoke test trên các luồng trọng yếu.
- Kiểm tra log, metric, alert, queue, job và API.
- Đối soát số lượng/chứng từ/bút toán phát sinh đầu tiên.
- Xác nhận role và phạm vi dữ liệu.
- Theo dõi defect, ticket và hiệu năng trong hypercare.
- Xác nhận người dùng đã nhận hướng dẫn và operations đã nhận runbook.
- Cập nhật known issues, support owner và backlog cải tiến.

Khi bàn giao, phải xác định ai sở hữu source/package, ai được triển khai, ai theo dõi cảnh báo, ai sửa lỗi và ai phê duyệt nâng cấp tiếp theo. Một extension không có owner vận hành sẽ trở thành phụ thuộc khó kiểm soát sau khi đội dự án rút đi.

## 13. Ma trận trách nhiệm và sign-off

| Vai trò | Technical Acceptance | Business Acceptance | Release Readiness |
|---|---|---|---|
| Solution Architect/Technical Lead | A/R cho kiến trúc và chất lượng kỹ thuật. | C | C |
| Developer/Extension team | R khắc phục finding và cung cấp bằng chứng. | C | R triển khai theo package |
| QA/Test Lead | R kiểm thử kỹ thuật và quản lý defect. | R điều phối UAT/test evidence. | C |
| Process Owner | C về tác động quy trình. | A cho nghiệp vụ thuộc phạm vi. | C/đồng ý go-live theo thẩm quyền |
| Key User | C và xác nhận khả năng sử dụng. | R thực hiện UAT. | I |
| Security/Compliance | A/R trong phạm vi bảo mật/tuân thủ được giao. | C | C hoặc phê duyệt bắt buộc theo policy |
| Data/Integration Owner | A/R trong miền dữ liệu/tích hợp. | C | R xác nhận readiness miền phụ trách |
| Release Manager/Operations | C | C | A/R điều phối phát hành và vận hành |
| Sponsor/Change Authority | I hoặc quyết định ngoại lệ vượt thẩm quyền | I hoặc phê duyệt phạm vi lớn | A với quyết định release theo charter |

RACI cần điều chỉnh theo cơ cấu thật. Mỗi quyết định phải có một người A rõ ràng; các chữ ký chuyên môn bắt buộc được ghi thành điều kiện riêng. Không dùng chữ ký của Project Manager để thay process owner hoặc security owner xác nhận chuyên môn.

## 14. Hồ sơ Acceptance Pack

Một bộ hồ sơ nghiệm thu có thể gồm:

1. Requirement baseline và traceability matrix.
2. Design decision, kiến trúc và mô tả extension/customization.
3. Source/package ID, version, dependency manifest và release note.
4. Code review, build, lint/static analysis và dependency/security scan.
5. Unit, integration, performance, security, resilience và compatibility test.
6. SIT/UAT plan, test execution, kết quả, defect và bằng chứng.
7. Data mapping, đối soát và xác nhận dữ liệu.
8. Role/SoD matrix, audit evidence và xác nhận kiểm soát.
9. Technical Acceptance report và Business Acceptance sign-off.
10. Exception/waiver register và quyết định chấp nhận rủi ro.
11. Deployment, migration, monitoring, rollback và support runbook.
12. Release manifest, post-release verification và biên bản bàn giao.

Hồ sơ phải có phiên bản, ngày, người tạo, reviewer, approver, môi trường và liên kết tới build được phát hành. Không gom ảnh chụp rời rạc thành “evidence pack” mà không biết ảnh thuộc test nào hoặc phiên bản nào.

## 15. Chỉ số theo dõi chất lượng chấp nhận và phát hành

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| Tỷ lệ tiêu chí kỹ thuật đạt lần đầu | Tiêu chí kỹ thuật pass lần đầu / tổng tiêu chí. | Đánh giá chất lượng build và thiết kế. |
| Tỷ lệ yêu cầu có test và bằng chứng | Yêu cầu có test result/evidence / tổng yêu cầu trong phạm vi. | Đo traceability. |
| Defect theo mức độ | Số defect Critical/High/Medium/Low tại mỗi cổng. | Theo dõi rủi ro tồn đọng. |
| Tỷ lệ UAT đạt | Test case đạt / tổng test case đã chạy, kèm phân loại. | Đánh giá mức đáp ứng nghiệp vụ; không dùng riêng lẻ làm tiêu chí release. |
| Tỷ lệ rollback/hotfix | Release phải rollback hoặc hotfix / tổng release. | Đánh giá chất lượng phát hành. |
| Sự cố sau phát hành | Số incident liên quan extension trong hypercare và BAU. | Theo dõi độ ổn định thực tế. |
| Thời gian đóng finding | Từ lúc ghi finding đến khi xác minh đóng. | Theo dõi hiệu quả khắc phục. |
| Tỷ lệ release đủ hồ sơ | Release có đủ acceptance pack / tổng release. | Đánh giá kỷ luật quản trị. |

Chỉ số cần phân theo loại extension, mức rủi ro và phạm vi. Không khuyến khích che giấu defect hoặc hạ mức độ chỉ để cải thiện tỷ lệ pass.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ có UAT, không có technical review | Lỗ hổng bảo mật, hiệu năng và nâng cấp bị bỏ sót. | Cổng kỹ thuật độc lập với cổng nghiệp vụ. |
| Chỉ có build/test code | Quy trình và dữ liệu có thể sai dù code chạy. | UAT theo yêu cầu và sign-off process owner. |
| Không baseline build được nghiệm thu | Test pass trên một build, release lại package khác. | Định danh artifact và khóa version. |
| Test chỉ luồng thành công | Bỏ sót từ chối, retry, lỗi API và dữ liệu biên. | Test ngoại lệ, quyền, phục hồi và tích hợp. |
| Không kiểm tra scope quyền | Extension có thể đọc/ghi dữ liệu pháp nhân khác. | Security test theo user/service identity và company scope. |
| Waive defect trọng yếu | Phát hành khi rủi ro chưa được kiểm soát. | Quy tắc không-waive cho tiêu chí trọng yếu và phê duyệt rủi ro. |
| Không có owner vận hành | Không ai theo dõi lỗi sau khi dự án đóng. | Bàn giao owner, runbook, monitoring và support model. |
| Nghĩ rollback package sẽ hoàn tác dữ liệu | Giao dịch hoặc migration vẫn còn trong ERP/hệ thống ngoài. | Kế hoạch dữ liệu, forward-fix và đối soát riêng. |
| Chỉ kiểm thử phiên bản hiện tại | Extension hỏng khi ERP nâng cấp. | Compatibility review và regression trên phiên bản mục tiêu. |

## 17. Bài tập áp dụng

Doanh nghiệp triển khai extension tham chiếu hợp đồng trên PO. Extension dùng custom field, gọi API hệ thống hợp đồng để xác thực mã và gửi mã sang hệ thống nhận. Trong SIT:

- Build EXT-PO-1.4.2 vượt qua unit test và phần lớn integration test.
- API hợp đồng timeout đôi lúc; khi timeout, màn hình hiện thông báo chung nhưng không ghi correlation ID.
- Người dùng có role AP-CLERK có thể sửa mã hợp đồng qua API trực tiếp dù nút sửa đã bị ẩn trên giao diện.
- UAT cho thấy PO có mã hợp đồng hợp lệ chạy đúng; tuy nhiên chưa kiểm thử mã hết hiệu lực, mã thuộc pháp nhân khác và thay mã sau khi PO đã duyệt.
- Extension chưa có runbook rollback schema migration và chưa xác định operations owner.

**Yêu cầu:**

1. Phân loại từng phát hiện vào technical, business, security, operational hoặc documentation gap.
2. Quyết định Technical Acceptance và Business Acceptance hiện tại là Pass, Blocked hay Fail; giải thích.
3. Xác định các test cần bổ sung trước khi xem xét phát hành.
4. Nêu các bằng chứng cần có cho lần nghiệm thu tiếp theo.
5. Đề xuất điều kiện tối thiểu để Release Readiness được thông qua.

### Hướng tự đối chiếu

| Phát hiện | Phân loại | Hành động |
|---|---|---|
| API timeout, thông báo chung, thiếu correlation ID | Technical/operational | Bổ sung timeout handling, mã lỗi, correlation ID, log, retry policy và test dịch vụ chậm/mất kết nối. |
| AP-CLERK sửa mã qua API | Security/SoD defect | Chặn ở server, kiểm tra quyền hiệu lực, audit log và chạy test âm qua API. |
| Chưa test mã hết hạn/khác pháp nhân/thay sau duyệt | Business test coverage gap | Bổ sung test case, expected result và UAT với process owner. |
| Không có rollback schema migration | Release/technical readiness gap | Thiết kế và diễn tập rollback hoặc forward-fix có kiểm soát; xác nhận dữ liệu sau phục hồi. |
| Chưa có operations owner | Operational readiness gap | Chỉ định owner, SLA, lịch trực, dashboard, alert, escalation và bàn giao. |

Với dữ kiện hiện tại, Technical Acceptance **Fail hoặc Blocked** do quyền API sai và thiếu kiểm soát lỗi/vận hành; Business Acceptance **Blocked** vì chưa đủ test ngoại lệ và sign-off. Không nên phát hành production. Trước lần đánh giá lại, cần build mới có định danh, kết quả test kỹ thuật, test bảo mật, test nghiệp vụ bổ sung, runbook, owner và bằng chứng UAT.

## 18. Checklist trước khi phát hành extension/customization

### Thiết kế và phạm vi

- [ ] Có lý do kinh doanh và quyết định fit-to-standard/fit-gap được phê duyệt.
- [ ] Requirement baseline, design, phạm vi, owner và acceptance criteria rõ.
- [ ] Extension point/API được hỗ trợ và tương thích phiên bản mục tiêu.
- [ ] Có đánh giá phụ thuộc, chi phí vòng đời và kế hoạch nâng cấp.

### Technical Acceptance

- [ ] Build/artifact có định danh, version và dependency manifest.
- [ ] Code review, lint/static analysis và kiểm tra dependency hoàn tất.
- [ ] Unit/integration/security/performance/resilience test đạt theo rủi ro.
- [ ] Quyền server-side, secret, dữ liệu và audit được kiểm tra.
- [ ] Retry, idempotency, timeout, log và monitoring được xác minh.
- [ ] Tương thích phiên bản và migration được đánh giá.
- [ ] Technical Acceptance report được ký đúng thẩm quyền.

### Business Acceptance

- [ ] RTM liên kết yêu cầu, thiết kế, test và evidence.
- [ ] Luồng chính, ngoại lệ, từ chối, sửa, gửi lại và hủy được kiểm thử.
- [ ] Dữ liệu, báo cáo, kế toán và phân nhiệm được đối soát.
- [ ] Key user hoàn thành UAT và process owner ký nhận.
- [ ] SOP, hướng dẫn và đào tạo được cập nhật.
- [ ] Defect/exception có owner, hạn, rủi ro và phê duyệt.

### Release và vận hành

- [ ] Release package, config, migration và endpoint đúng baseline.
- [ ] Backup, rollback/forward-fix và runbook được xác minh.
- [ ] Monitoring, alert, dashboard và escalation sẵn sàng.
- [ ] Operations owner và support model đã nhận bàn giao.
- [ ] Release Readiness có đủ Technical Acceptance và Business Acceptance.
- [ ] Post-release smoke test, hypercare và tiêu chí đóng release được xác định.

**Đầu ra cần đạt:** một bộ Acceptance Pack chứng minh extension/customization đáp ứng đồng thời yêu cầu kỹ thuật và nghiệp vụ, được phê duyệt đúng thẩm quyền, có gói phát hành định danh, kế hoạch phục hồi và chủ sở hữu vận hành. Chỉ khi cả hai lớp chấp nhận và điều kiện release readiness đạt, dự án mới có đủ căn cứ phát hành giải pháp vào ERP.
