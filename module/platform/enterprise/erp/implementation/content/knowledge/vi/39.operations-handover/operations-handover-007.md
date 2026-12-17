# Quản lý sự cố, vấn đề, thay đổi và release sau dự án

## 1. Mục tiêu bàn giao từ dự án sang vận hành

Khi dự án ERP kết thúc, trách nhiệm duy trì dịch vụ chuyển từ nhóm triển khai sang mô hình vận hành thường xuyên. Hệ thống có thể đã được nghiệm thu và mở cho người dùng, nhưng công việc chưa dừng lại: sự cố vẫn phát sinh, nguyên nhân gốc cần được xử lý, cấu hình và quy trình có thể phải thay đổi, bản vá và release mới cần được kiểm soát, tri thức phải được cập nhật và chất lượng dịch vụ cần được theo dõi.

**Bàn giao vận hành (operations handover)** là quá trình chuyển giao có xác nhận về trách nhiệm, thông tin, công cụ, quyền hạn, quy trình và bằng chứng từ dự án sang các owner vận hành. Bàn giao chỉ hoàn tất khi đội tiếp nhận có thể giám sát, hỗ trợ, khôi phục và cải tiến dịch vụ theo mô hình đã thống nhất.

Bốn quy trình quản trị cần phân biệt rõ:

- **Quản lý sự cố (Incident Management):** khôi phục dịch vụ hoặc giảm ảnh hưởng nhanh nhất có thể.
- **Quản lý vấn đề (Problem Management):** tìm và xử lý nguyên nhân gốc của sự cố, ngăn tái diễn.
- **Quản lý thay đổi (Change Enablement/Management):** đánh giá, phê duyệt và kiểm soát thay đổi đối với dịch vụ, cấu hình, dữ liệu, quy trình hoặc hạ tầng.
- **Quản lý release (Release Management):** lập kế hoạch, đóng gói, kiểm thử, truyền thông và đưa một tập hợp thay đổi vào sử dụng có kiểm soát.

Bốn quy trình có liên hệ nhưng không thay thế nhau. Một incident có thể dẫn tới problem record; problem có thể tạo change request; change được đóng gói vào release; release sau đó cần theo dõi incident và kết quả vận hành. Không phải mọi incident đều cần thay đổi phần mềm, và không phải mọi release đều bắt nguồn từ incident.

Trong phạm vi **ERP_IMPLEMENTATION** — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — bàn giao phải bao gồm cả nghiệp vụ, ứng dụng, tích hợp, dữ liệu, hạ tầng, bảo mật, nhà cung cấp và người dùng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt incident, problem, service request, change và release.
2. Thiết kế luồng tiếp nhận, phân loại, ưu tiên, định tuyến và đóng sự cố.
3. Điều tra nguyên nhân gốc và quản lý known error/workaround.
4. Đánh giá rủi ro, phê duyệt và thực hiện thay đổi có kiểm soát.
5. Lập kế hoạch release, kiểm thử, triển khai và rollback.
6. Xác định owner, RACI, SLA/OLA và ranh giới với nhà cung cấp.
7. Chuẩn bị runbook, knowledge base, cấu hình và hồ sơ bàn giao.
8. Đo chất lượng vận hành và cải tiến sau khi dự án rút lui.

## 2. Mô hình vận hành sau dự án

Mô hình vận hành cần chỉ rõ ai chịu trách nhiệm cho từng dịch vụ, quy trình và thành phần ERP. Không thể chỉ bàn giao tài khoản quản trị hoặc danh sách tài liệu rồi coi như đã chuyển giao.

### 2.1. Các lớp trách nhiệm

| Lớp | Phạm vi | Owner điển hình |
|---|---|---|
| Business service | Quy trình mua hàng, bán hàng, kế toán, kho, sản xuất, HR | Process owner |
| Application | Phân hệ ERP, workflow, báo cáo và cấu hình | Application owner |
| Integration | API, middleware, message, batch và kết nối hệ thống | Integration owner |
| Data | Master data, mapping, chất lượng và lưu trữ | Data owner/steward |
| Infrastructure | Compute, database, network, storage, backup | IT operations |
| Security and access | Identity, role, privileged access, audit | IAM/security owner |
| Service desk | Tiếp nhận người dùng, ticket và định tuyến | Service desk manager |
| Vendor service | Hỗ trợ sản phẩm, hợp đồng và escalation | Vendor/service manager |
| Release/change | Lịch thay đổi, phê duyệt, triển khai và kiểm chứng | Change/release manager |

Một quy trình nghiệp vụ có thể phụ thuộc nhiều lớp. Ví dụ, người dùng không tạo được hóa đơn có thể do quyền, dữ liệu khách hàng, cấu hình, interface hoặc hạ tầng. Service desk tiếp nhận và điều phối; resolver group chịu trách nhiệm điều tra chuyên môn; process owner xác nhận kết quả nghiệp vụ.

### 2.2. Service owner và process owner

- **Service owner** chịu trách nhiệm tổng thể về chất lượng dịch vụ, chi phí, SLA, rủi ro và cải tiến.
- **Process owner** chịu trách nhiệm quy tắc nghiệp vụ, kiểm soát, ngoại lệ và kết quả quy trình.
- **Application owner** chịu trách nhiệm vòng đời ứng dụng, cấu hình, tích hợp và hỗ trợ kỹ thuật.
- **Data owner** chịu trách nhiệm định nghĩa, chất lượng, quyền truy cập và vòng đời dữ liệu.

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng trách nhiệm và quyền phê duyệt vẫn phải được phân biệt, đặc biệt ở các bước tài chính, bảo mật và release production.

## 3. Phân biệt incident, problem, service request, change và release

Phân loại đúng ngay từ đầu giúp ticket đến đúng owner và không dùng quy trình khẩn cấp để bỏ qua kiểm soát.

| Loại | Câu hỏi chính | Ví dụ ERP | Kết quả mong đợi |
|---|---|---|---|
| Incident | Dịch vụ đang bị gián đoạn hoặc hoạt động sai? | Người dùng không post được chứng từ | Khôi phục dịch vụ/giảm ảnh hưởng |
| Problem | Nguyên nhân nào gây ra một hoặc nhiều incident? | Batch thường xuyên lỗi do mapping thiếu | Root cause và hành động phòng ngừa |
| Service request | Người dùng cần một dịch vụ chuẩn đã định nghĩa? | Yêu cầu cấp role theo chức năng | Fulfillment theo workflow |
| Change | Có cần sửa dịch vụ, cấu hình, dữ liệu hoặc hạ tầng? | Thay đổi rule validation | Đánh giá và phê duyệt rủi ro |
| Release | Những thay đổi nào được đóng gói và đưa vào môi trường? | Bản cập nhật cấu hình và sửa interface | Triển khai có kế hoạch, kiểm thử và rollback |

### 3.1. Ví dụ phân loại

Một người dùng không thấy menu AP:
- Nếu chức năng vốn phải có nhưng role bị mất ngoài dự kiến, đây có thể là incident access.
- Nếu người dùng mới cần role chuẩn đã được phê duyệt, đây là service request.
- Nếu ma trận quyền được thiết kế sai và cần sửa cho cả nhóm, cần problem hoặc change tùy phạm vi.
- Nếu bản sửa quyền được triển khai theo đợt, đó là một phần của release hoặc change implementation.

Không mở change chỉ để xử lý mọi incident. Nếu có thao tác khôi phục chuẩn đã được phê duyệt, đội vận hành có thể thực hiện theo runbook. Ngược lại, không dùng thao tác hỗ trợ thường ngày để thay đổi cấu hình production ngoài quy trình.

## 4. Quản lý sự cố (Incident Management)

Mục tiêu của incident management là khôi phục dịch vụ nhanh, an toàn và có thông tin minh bạch. Việc tìm nguyên nhân gốc có thể tiếp tục trong problem management sau khi dịch vụ đã được phục hồi.

### 4.1. Nguồn phát hiện sự cố

- Người dùng tạo ticket.
- Service desk phát hiện qua cuộc gọi hoặc kênh hỗ trợ.
- Monitoring cảnh báo batch, interface, database hoặc hạ tầng.
- Đối soát phát hiện dữ liệu thiếu, trùng hoặc sai.
- Nhà cung cấp thông báo lỗi dịch vụ.
- Security monitoring phát hiện hành vi bất thường.
- Process owner phát hiện quy trình không đạt kết quả.

Mọi sự cố cần có incident ID hoặc reference có thể truy vết. Nếu nhiều người cùng gặp một lỗi chung, incident manager có thể tạo parent incident và liên kết ticket con.

### 4.2. Vòng đời incident

~~~mermaid
flowchart TD
    A[Phát hiện sự cố] --> B[Tiếp nhận và tạo incident ID]
    B --> C[Phân loại và đánh giá impact/urgency]
    C --> D[Định tuyến tới resolver owner]
    D --> E[Điều tra và cập nhật người dùng]
    E --> F{Có workaround an toàn?}
    F -->|Có| G[Áp dụng theo phê duyệt]
    F -->|Không| H[Escalate theo mức độ]
    G --> I[Kiểm tra kỹ thuật và nghiệp vụ]
    H --> E
    I --> J{Dịch vụ đã phục hồi?}
    J -->|Chưa| E
    J -->|Rồi| K[Resolved và xác nhận]
    K --> L[Đóng incident, liên kết problem/change nếu cần]
~~~

### 4.3. Thông tin tối thiểu khi tạo incident

| Trường | Nội dung |
|---|---|
| Incident ID | Mã do hệ thống ticket cấp |
| Người báo/đơn vị | Theo danh tính công việc được phép |
| Dịch vụ/quy trình | AP, AR, inventory, payroll, close... |
| Hệ thống/môi trường | ERP, WMS, interface; production/test |
| Thời điểm | Ngày giờ và timezone |
| Transaction reference | Mã chứng từ, batch, message hoặc correlation ID |
| Bước xảy ra lỗi | Hành động ngay trước lỗi |
| Expected result | Kết quả người dùng cần |
| Actual result | Trạng thái/thông báo thực tế |
| Scope/impact | Một người, một đơn vị hay nhiều quy trình |
| Last known success | Lần gần nhất hoạt động đúng |
| Evidence | Ảnh đã mask, mã lỗi hoặc log được phép |
| Action taken | Các bước đã thử |

Không yêu cầu người dùng gửi mật khẩu, OTP, token, secret hoặc dữ liệu nhạy cảm qua email/chat. Đội hỗ trợ tra cứu bằng công cụ và quyền được cấp.

### 4.4. Ưu tiên sự cố

Ưu tiên cần căn cứ mức độ ảnh hưởng, tính khẩn cấp, rủi ro dữ liệu và khả năng có workaround an toàn.

| Mức | Định nghĩa | Ví dụ |
|---|---|---|
| P1 – Critical | Dừng quy trình trọng yếu diện rộng, có nguy cơ nghiêm trọng về dữ liệu/tài chính/bảo mật, không có workaround an toàn | Không thể xử lý giao dịch thiết yếu trên toàn wave |
| P2 – High | Quy trình quan trọng của một đơn vị bị ảnh hưởng đáng kể, hạn nghiệp vụ bị đe dọa | Kho không thể xác nhận xuất hàng trong ca |
| P3 – Medium | Ảnh hưởng giới hạn, có workaround được phê duyệt | Một báo cáo lỗi nhưng giao dịch nền vẫn hoạt động |
| P4 – Low | Câu hỏi hoặc lỗi nhỏ không làm gián đoạn công việc | Cần giải thích một trường dữ liệu |

SLA phản hồi, thời gian cập nhật và mục tiêu khôi phục phải được phê duyệt trong service model. Không tự hứa một thời gian xử lý khi chưa có SLA/OLA hoặc chưa xác nhận dependency.

### 4.5. Xử lý giao dịch có kết quả chưa rõ

Đây là kiểm soát quan trọng trong ERP. Khi người dùng gửi chứng từ nhưng không nhận phản hồi, hệ thống đích có thể đã xử lý thành công trong khi phản hồi bị mất.

Người dùng cần:
1. Ghi lại mã chứng từ hoặc transaction reference.
2. Ghi thời điểm và môi trường.
3. Tra cứu trạng thái theo hướng dẫn.
4. Tạo incident nếu trạng thái chưa xác định.
5. Chờ inquiry của resolver owner.
6. Chỉ retry khi xác nhận an toàn và có cơ chế chống trùng.

Không gửi lại ngay, không tạo chứng từ thay thế và không sửa trực tiếp dữ liệu. ACK kỹ thuật không nhất thiết đồng nghĩa nghiệp vụ đã hoàn tất; phải kiểm tra trạng thái ở hệ thống đích.

### 4.6. Major incident

Khi sự cố ảnh hưởng diện rộng hoặc có rủi ro nghiêm trọng, kích hoạt quy trình major incident theo ngưỡng đã định. Incident manager điều phối:
- Mục tiêu khôi phục.
- Phạm vi và tác động hiện tại.
- War room và các resolver workstream.
- Người phát ngôn.
- Decision log và action log.
- Cập nhật người dùng theo cadence đã duyệt.
- Escalation tới sponsor, security, vendor hoặc ban chỉ đạo.
- Xác nhận phục hồi nghiệp vụ trước khi đóng.

Không chờ xác định root cause mới truyền thông một sự cố nghiêm trọng đã được xác nhận. Phải tách điều đã biết, điều chưa biết và hành động người dùng cần thực hiện.

## 5. Quản lý vấn đề (Problem Management)

Incident management khôi phục dịch vụ; problem management tìm nguyên nhân gốc và giảm khả năng tái diễn. Một incident đơn lẻ có thể cần problem record nếu tác động lớn hoặc rủi ro tái diễn cao. Nhiều incident lặp lại cùng một triệu chứng thường là tín hiệu cần điều tra problem.

### 5.1. Khi nào mở problem record?

- Một incident P1/P2 hoặc sự cố có tác động tài chính/bảo mật đáng kể.
- Incident lặp lại theo cùng mẫu.
- Có nhiều incident khác nhau nhưng cùng một nguyên nhân.
- Workaround đang được dùng kéo dài.
- Monitoring phát hiện lỗi tiềm ẩn trước khi người dùng bị ảnh hưởng.
- Đối soát thường xuyên phát hiện cùng loại sai lệch.
- Nhà cung cấp công bố lỗi sản phẩm có ảnh hưởng tới cấu hình đang dùng.

### 5.2. Nội dung problem record

- Problem ID và liên kết incident.
- Mô tả triệu chứng.
- Dịch vụ, module và nhóm người dùng bị ảnh hưởng.
- Timeline và tần suất.
- Phạm vi dữ liệu/giao dịch.
- Root cause hoặc giả thuyết đang kiểm chứng.
- Workaround và rủi ro còn lại.
- Corrective/preventive action.
- Owner, due date và trạng thái.
- Change/release liên quan.
- Tiêu chí xác nhận nguyên nhân đã được loại bỏ.

### 5.3. Phân tích nguyên nhân gốc

Có thể sử dụng:
- 5 Whys.
- Fishbone/Ishikawa.
- Fault tree.
- Timeline correlation.
- Log và message tracing.
- So sánh cấu hình trước/sau.
- Phân tích dữ liệu và pattern tái diễn.

Không dừng ở câu trả lời “người dùng thao tác sai” nếu hệ thống thiếu validation, hướng dẫn không rõ hoặc quyền được thiết kế không phù hợp. Phân tích root cause phải xem xét con người, quy trình, dữ liệu, cấu hình, tích hợp và môi trường.

### 5.4. Known error và workaround

Khi đã hiểu lỗi nhưng chưa có bản sửa, tạo known error record:
- Triệu chứng nhận diện.
- Phạm vi và điều kiện xuất hiện.
- Workaround đã được phê duyệt.
- Điều không được làm.
- Rủi ro và giới hạn.
- Owner và thời hạn xem xét.
- Change/release dự kiến nếu có.

Workaround không trở thành giải pháp vĩnh viễn nếu chưa đánh giá kiểm soát. Mọi workaround phải có thời hạn, người phê duyệt và bước đối soát sau khi dịch vụ phục hồi.

## 6. Quản lý yêu cầu dịch vụ (Service Request)

Service request là yêu cầu chuẩn được catalog hóa và có workflow đã định nghĩa. Nó khác incident vì dịch vụ không nhất thiết đang lỗi.

Ví dụ:
- Cấp role theo ma trận quyền đã phê duyệt.
- Tạo tài khoản cho nhân viên mới.
- Mở quyền tạm thời có ngày hết hạn.
- Yêu cầu trích xuất báo cáo chuẩn.
- Hỗ trợ hướng dẫn sử dụng.
- Cấp thiết bị hoặc truy cập môi trường theo policy.

Mỗi request nên có:
- Catalog item và điều kiện.
- Người yêu cầu và người được hưởng.
- Approver theo thẩm quyền.
- Kiểm tra SoD và phạm vi.
- SLA fulfillment.
- Bằng chứng hoàn thành.
- Ngày hết hạn với quyền tạm.
- Cơ chế thu hồi hoặc đóng.

Không phân loại yêu cầu cấp quyền thành incident để bỏ qua phê duyệt. Nếu quyền bị mất ngoài dự kiến và làm gián đoạn công việc, incident access có thể được mở song song với request/correction cần thiết.

## 7. Quản lý thay đổi (Change Enablement)

Change management kiểm soát thay đổi có thể ảnh hưởng dịch vụ, cấu hình, dữ liệu, quy trình, quyền, tích hợp hoặc hạ tầng. Mục tiêu là cho phép thay đổi có lợi nhưng kiểm soát rủi ro, dependency, thời gian và khả năng khôi phục.

### 7.1. Phạm vi thay đổi

- Cấu hình ERP và workflow.
- Role, authorization và approval matrix.
- Master data rule hoặc mapping.
- API, interface, middleware và batch schedule.
- Report, form, extension và customization.
- Database, infrastructure, network và security.
- Quy trình nghiệp vụ và SOP.
- Tham số định giá, kỳ kế toán hoặc quy tắc posting.
- Backup, monitoring và disaster recovery.

### 7.2. Phân loại change

| Loại | Đặc điểm | Kiểm soát |
|---|---|---|
| Standard change | Lặp lại, rủi ro thấp, thủ tục đã được duyệt trước | Thực hiện theo model và log chuẩn |
| Normal change | Cần đánh giá tác động/rủi ro và phê duyệt | Review, test, approval và schedule |
| Emergency change | Cần xử lý khẩn để khôi phục hoặc giảm rủi ro nghiêm trọng | Phê duyệt khẩn theo thẩm quyền, ghi nhận và review sau |

Standard change không có nghĩa là bỏ log hoặc không kiểm tra. Emergency change không có nghĩa là bỏ kiểm soát; cần ghi rõ lý do khẩn, người phê duyệt, phạm vi và hậu kiểm.

### 7.3. Change request tối thiểu

| Trường | Nội dung |
|---|---|
| Change ID | Mã duy nhất |
| Requestor/owner | Người đề xuất và chịu trách nhiệm |
| Business reason | Lý do và kết quả mong muốn |
| Scope | Dịch vụ, module, pháp nhân, hệ thống và người dùng |
| Change type | Standard/normal/emergency |
| Risk/impact | Ảnh hưởng dữ liệu, tài chính, bảo mật, vận hành |
| Dependencies | Interface, vendor, hạ tầng, quy trình liên quan |
| Test evidence | Unit, SIT, regression, UAT nếu áp dụng |
| Implementation plan | Các bước, owner và thời lượng |
| Rollback plan | Trigger, bước khôi phục và owner |
| Communication | Người nhận và thời điểm thông báo |
| Approval | Approver/CAB theo policy |
| Schedule | Cửa sổ triển khai |
| Validation | Tiêu chí xác nhận thành công |
| Closure | Kết quả thực tế và PIR nếu cần |

### 7.4. Đánh giá rủi ro thay đổi

Đánh giá tối thiểu:
- Mức độ ảnh hưởng tới quy trình trọng yếu.
- Số lượng người dùng/đơn vị.
- Tác động dữ liệu và khả năng phục hồi.
- Tác động tài chính, kỳ và chứng từ.
- Bảo mật, quyền và SoD.
- Dependency với interface/vendor.
- Khả năng kiểm thử và regression.
- Thời gian triển khai và rollback.
- Khả năng hỗ trợ ngoài giờ.
- Xung đột với release hoặc close calendar.

Không phê duyệt chỉ vì thay đổi nhỏ về số dòng code hoặc cấu hình. Một thay đổi một trường master data có thể ảnh hưởng hàng loạt giao dịch.

### 7.5. CAB và thẩm quyền phê duyệt

Change Advisory Board (CAB) là cơ chế tham vấn/ra quyết định theo governance của tổ chức. CAB cần xem:
- Business owner và technical owner.
- Lợi ích và lý do.
- Rủi ro và dependency.
- Test evidence.
- Cửa sổ triển khai.
- Rollback và tiêu chí dừng.
- Truyền thông.
- Tài nguyên hỗ trợ.
- Các thay đổi xung đột.

Không phải mọi change đều cần cùng một hội đồng. Standard change có thể được phê duyệt trước theo mẫu; emergency change cần cơ chế phê duyệt khẩn; thay đổi ảnh hưởng tài chính, bảo mật hoặc quy trình trọng yếu cần owner chuyên môn ký.

## 8. Quản lý release (Release Management)

Release là tập hợp thay đổi được đóng gói và đưa qua các môi trường theo kế hoạch. Một release có thể chứa nhiều change; một change có thể được triển khai trong một release hoặc theo nhiều đợt.

### 8.1. Các giai đoạn release

1. Lập kế hoạch và xác định scope.
2. Chốt danh sách change được duyệt.
3. Kiểm tra dependency và compatibility.
4. Build/package hoặc chuẩn bị cấu hình.
5. Kiểm thử chức năng và regression.
6. Kiểm thử tích hợp và UAT khi cần.
7. Đánh giá readiness.
8. Phê duyệt lịch và phương án rollback.
9. Truyền thông và triển khai.
10. Smoke test và business validation.
11. Theo dõi sau release.
12. Đóng release và ghi nhận bài học.

### 8.2. Phân biệt môi trường

- **Development:** nơi phát triển/cấu hình ban đầu.
- **Test/QA:** nơi kiểm tra chức năng, tích hợp và regression.
- **UAT:** nơi người dùng nghiệp vụ xác nhận.
- **Pre-production/staging:** môi trường gần production để diễn tập nếu kiến trúc có.
- **Production:** môi trường vận hành thật.

Không chuyển thẳng thay đổi chưa kiểm thử vào production trừ ngoại lệ khẩn đã được phê duyệt và có kiểm soát tương ứng. Cấu hình môi trường phải được quản lý để tránh “works in test, fails in production”.

### 8.3. Release package

Release package nên chứa:
- Release ID, version và scope.
- Change ID liên quan.
- Component/configuration list.
- Dependency và compatibility.
- Test evidence.
- Deployment runbook.
- Rollback runbook.
- Communication plan.
- Approval record.
- Validation checklist.
- Known issue và workaround.
- Owner và support roster.

### 8.4. Lịch release và freeze window

Release calendar phải xét:
- Kỳ đóng sổ tài chính.
- Payroll run.
- Đợt kiểm kê.
- Cao điểm bán hàng/sản xuất.
- Cutover hoặc migration.
- Lịch bảo trì của vendor.
- Thời gian trực và khả năng hỗ trợ.
- Các release phụ thuộc.

Không triển khai thay đổi rủi ro cao trong thời điểm doanh nghiệp không có đủ owner để kiểm tra hoặc rollback, trừ khi có quyết định ngoại lệ đúng thẩm quyền.

## 9. Triển khai, rollback và xác nhận sau release

### 9.1. Trước khi triển khai

- Xác nhận release package đúng version.
- Kiểm tra phê duyệt và cửa sổ.
- Xác nhận backup/restore point nếu cần.
- Xác nhận người thực hiện và người kiểm tra.
- Dừng hoặc drain job/interface theo runbook.
- Thông báo người dùng bị ảnh hưởng.
- Kiểm tra rollback trigger và thời điểm quyết định.
- Xác nhận môi trường và quyền triển khai.

### 9.2. Trong khi triển khai

- Ghi start/end time từng bước.
- Kiểm tra checksum/version/package.
- Lưu log triển khai.
- Theo dõi service health, queue, job và interface.
- Không chạy bước tiếp theo nếu dependency chưa đạt.
- Dừng khi validation critical thất bại hoặc rollback trigger xảy ra.
- Cập nhật trạng thái cho incident/release channel.

### 9.3. Sau triển khai

- Smoke test kỹ thuật.
- Kiểm tra giao dịch nghiệp vụ mẫu theo phạm vi.
- Xác nhận quyền và SoD.
- Kiểm tra interface, batch và monitoring.
- Đối chiếu dữ liệu hoặc số dư nếu thay đổi có tác động.
- Người dùng/process owner xác nhận.
- Theo dõi incident tăng bất thường.
- Đóng release khi tiêu chí đạt và bằng chứng đầy đủ.

### 9.4. Rollback và forward fix

Rollback đưa hệ thống về trạng thái trước thay đổi nếu phương án đã được thiết kế và kiểm chứng. Một số thay đổi dữ liệu hoặc schema không thể đảo đơn giản; khi đó cần forward fix hoặc restore có kiểm soát. Kế hoạch phải nêu rõ:
- Trigger để rollback.
- Người có quyền quyết định.
- Trình tự và thời lượng.
- Dữ liệu phát sinh trong lúc triển khai.
- Cách đối chiếu sau khôi phục.
- Điều kiện mở lại dịch vụ.
- Truyền thông và xử lý ticket đang mở.

Không giả định rằng gỡ package sẽ tự đảo mọi dữ liệu đã ghi. Đặc biệt với posting tài chính hoặc giao dịch đã gửi ra ngoài, cần reversal/correction theo quy trình và bằng chứng.

## 10. Quản lý cấu hình và tài sản dịch vụ

Để điều tra incident và đánh giá change, đội vận hành cần biết các thành phần nào tạo nên dịch vụ và chúng phụ thuộc nhau ra sao.

### 10.1. Configuration item (CI)

CI có thể gồm:
- ERP instance/tenant.
- Module và application service.
- Database/schema.
- Middleware/API gateway.
- Interface endpoint.
- Batch/job.
- Server, network và storage.
- Identity provider và role group.
- Report, extension và integration package.
- Vendor-managed service.

### 10.2. CMDB và dependency map

Configuration Management Database (CMDB) hoặc repository tương đương cần lưu:
- CI ID và tên.
- Owner và support group.
- Environment.
- Version/configuration baseline.
- Relationship/dependency.
- Vendor và contract reference.
- Criticality.
- Backup/DR classification.
- Change history.
- Monitoring and runbook links.

CMDB không nên trở thành danh sách thiết bị không có owner. Giá trị của nó là giúp trả lời dịch vụ nào bị ảnh hưởng khi một CI lỗi hoặc thay đổi.

### 10.3. Baseline và drift

Sau khi release, ghi nhận baseline version/configuration. Monitoring hoặc audit phát hiện drift cần tạo record và đánh giá có phải incident, security event hay change trái phép. Không sửa drift trực tiếp mà không xác định nguồn và phê duyệt.

## 11. Bàn giao tài liệu và tri thức vận hành

Tài liệu chỉ hữu ích khi đội nhận biết nơi tìm, phiên bản nào có hiệu lực và cách dùng trong tình huống thật.

| Tài liệu | Nội dung |
|---|---|
| Service description | Phạm vi, giờ hoạt động, owner và dependency |
| Process map/SOP | Quy trình, vai trò, kiểm soát và ngoại lệ |
| Support model | Service desk, resolver group, escalation |
| SLA/OLA/UC | Cam kết dịch vụ và phụ thuộc nhà cung cấp |
| Incident runbook | Chẩn đoán, workaround, khôi phục và xác nhận |
| Problem/known error register | Root cause, workaround, corrective action |
| Change policy | Loại change, approval, risk và CAB |
| Release calendar | Version, scope, cửa sổ và owner |
| Deployment/rollback guide | Các bước thực hiện và điều kiện dừng |
| Integration catalog | Interface, owner, schedule, retry và error handling |
| Data dictionary/lineage | Định nghĩa dữ liệu, nguồn và mapping |
| Access matrix | Role, scope, approver và review |
| Backup/DR plan | Backup, restore, RTO/RPO và bằng chứng thử |
| Vendor contact/contract | Hỗ trợ, escalation, warranty và renewal |
| Knowledge articles/FAQ | Lỗi thường gặp và hướng dẫn người dùng |

### 11.1. Tiêu chuẩn tài liệu

Mỗi tài liệu quan trọng phải có:
- Document ID và tiêu đề.
- Owner và reviewer.
- Version và ngày hiệu lực.
- Phạm vi áp dụng.
- Môi trường/phiên bản hệ thống.
- Link tới tài liệu liên quan.
- Lịch sử thay đổi.
- Trạng thái hiện hành hoặc superseded.

### 11.2. Kiểm tra khả năng sử dụng

Đừng chỉ kiểm tra file đã được upload. Hãy diễn tập để người trực:
- Tìm được runbook từ ticket.
- Xác định đúng owner.
- Thực hiện được bước chẩn đoán.
- Biết bước nào cần approval.
- Xác nhận kết quả.
- Ghi evidence và cập nhật knowledge.

## 12. SLA, OLA và hợp đồng hỗ trợ

### 12.1. Phân biệt

- **SLA:** cam kết chất lượng dịch vụ giữa nhà cung cấp dịch vụ và khách hàng nội bộ/bên ngoài.
- **OLA:** thỏa thuận vận hành giữa các nhóm nội bộ để cùng đáp ứng SLA.
- **Underpinning Contract (UC):** điều khoản hỗ trợ của nhà cung cấp/đối tác làm nền cho SLA.

SLA không thể đạt nếu OLA không phân công resolver group hoặc hợp đồng vendor không hỗ trợ thời gian cần thiết.

### 12.2. Nội dung cần thống nhất

- Phạm vi dịch vụ và giờ hỗ trợ.
- Severity/priority definition.
- Response, update và restoration target.
- Availability và maintenance window.
- Ranh giới trách nhiệm nội bộ/vendor.
- Kênh mở và escalation ticket.
- Cách đo, báo cáo và loại trừ.
- Nghĩa vụ thông báo sự cố bảo mật.
- Backup/restore và disaster recovery.
- Service review và xử lý vi phạm.

Không đặt mục tiêu SLA chỉ dựa trên mong muốn. Phải xem năng lực nhân sự, dependency, hợp đồng, thời gian khôi phục và dữ liệu lịch sử.

## 13. Bảo mật, quyền và tuân thủ trong vận hành

Sau dự án, quyền tạm thời và tài khoản triển khai phải được rà soát. Không để quyền của consultant, vendor hoặc project user tiếp tục hoạt động nếu không còn nhu cầu.

### 13.1. Access handover

- Danh sách tài khoản quản trị và owner.
- Privileged access và cơ chế phê duyệt.
- Role theo pháp nhân, đơn vị và chức năng.
- Tài khoản dịch vụ và secret rotation theo policy.
- Tài khoản vendor và thời hạn truy cập.
- Thu hồi quyền dự án không còn cần.
- Access review định kỳ.
- Audit trail cho cấp, đổi và thu hồi quyền.

### 13.2. Kiểm soát thay đổi và production access

- Phân tách người đề xuất, phê duyệt, triển khai và xác nhận.
- Hạn chế truy cập production theo nhiệm vụ.
- Ghi nhận session/command hoặc activity theo policy.
- Không dùng tài khoản chung nếu có thể gán danh tính.
- Emergency access có thời hạn và hậu kiểm.
- Dữ liệu nhạy cảm chỉ được truy cập theo quyền và mục đích.

### 13.3. Bảo vệ dữ liệu và bằng chứng

Incident, problem và release record có thể chứa thông tin cá nhân, tài chính hoặc bảo mật. Chỉ lưu dữ liệu cần thiết, mask bằng chứng khi chia sẻ rộng và tuân thủ thời hạn lưu trữ. Không đính kèm credential hoặc secret vào ticket.

## 14. Giám sát dịch vụ và vận hành chủ động

Quản lý incident hiệu quả cần monitoring phát hiện lỗi trước khi người dùng bị ảnh hưởng.

### 14.1. Các tín hiệu ERP cần theo dõi

- Availability và response time.
- Login/authentication failures.
- Job/batch completion và duration.
- Interface queue, retry, reject và backlog.
- Message age và unknown outcome.
- Database capacity và performance.
- Storage, backup và restore status.
- Error rate theo module.
- Posting failures và pending documents.
- Reconciliation exceptions.
- License/certificate expiry.
- Privileged access và security alerts.

### 14.2. Alert có thể hành động

Một alert nên nêu:
- Service/CI bị ảnh hưởng.
- Mức độ và ngưỡng.
- Thời điểm phát hiện.
- Runbook liên quan.
- Resolver owner.
- Cách xác nhận false positive.
- Hành động an toàn đầu tiên.

Tránh cảnh báo quá nhiều hoặc không có owner; alert fatigue làm giảm khả năng nhận biết sự cố quan trọng.

## 15. Backup, restore và disaster recovery

Bàn giao phải chứng minh đội vận hành có thể phục hồi dữ liệu và dịch vụ theo yêu cầu.

- **RPO:** mức mất dữ liệu tối đa chấp nhận được theo thời gian.
- **RTO:** thời gian mục tiêu để phục hồi dịch vụ.
- Backup frequency và retention.
- Encryption và quyền truy cập bản backup.
- Offsite/immutable copy nếu chính sách yêu cầu.
- Restore test và bằng chứng.
- Dependency giữa database, app, interface và identity.
- DR activation criteria và decision authority.
- Business validation sau restore.

Backup thành công không đồng nghĩa restore thành công. Cần diễn tập khôi phục và kiểm tra dữ liệu, quyền, kết nối và quy trình nghiệp vụ sau phục hồi.

## 16. Quản lý nhà cung cấp và bên thứ ba

ERP thường phụ thuộc nhà cung cấp phần mềm, cloud, ngân hàng, e-invoice, tích hợp và dịch vụ hỗ trợ. Bàn giao cần làm rõ:
- Hợp đồng và phạm vi dịch vụ.
- Support portal và entitlement.
- Severity và escalation contact.
- Giờ hỗ trợ và múi giờ.
- Thời hạn phản hồi/khắc phục theo hợp đồng.
- Quy trình cung cấp log và bằng chứng.
- Trách nhiệm dữ liệu và bảo mật.
- Lịch bảo trì/release của vendor.
- Thông báo end-of-support và upgrade.
- Quyền sở hữu cấu hình, mã nguồn và tài liệu theo hợp đồng.

Vendor có thể xử lý lỗi sản phẩm nhưng không thay thế process owner trong việc xác nhận kết quả nghiệp vụ. Ticket gửi vendor vẫn cần incident owner nội bộ theo dõi tới khi đóng.

## 17. Chuyển giao từ hypercare sang BAU

Hypercare là giai đoạn hỗ trợ tăng cường sau go-live. Chuyển sang Business as Usual (BAU) cần điều kiện rõ, không chỉ căn cứ vào ngày kết thúc hợp đồng dự án.

### 17.1. Điều kiện exit hypercare

- Incident critical đã đóng hoặc có quyết định rủi ro được duyệt.
- Không còn sai lệch dữ liệu trọng yếu chưa kiểm soát.
- Ticket còn mở có owner, priority và due date.
- SLA/OLA và resolver group hoạt động.
- Service desk có knowledge và quyền cần thiết.
- Runbook, monitoring và escalation đã được diễn tập.
- Vendor support và entitlement sẵn sàng.
- Backup/restore và access review có bằng chứng.
- Release/change calendar đã chuyển owner.
- Process owner và service owner ký nhận.

### 17.2. Chuyển giao từng nhóm việc

| Nhóm | Đội dự án bàn giao | Đội BAU tiếp nhận |
|---|---|---|
| Incident | Ticket mở, lịch sử, workaround | Điều phối và đóng theo SLA |
| Problem | Root cause, known error, action | Theo dõi corrective action |
| Change | Backlog và change đã duyệt | Đánh giá, phê duyệt và lịch |
| Release | Package, version, calendar | Triển khai và hậu kiểm |
| Knowledge | SOP, FAQ, runbook | Duy trì và cập nhật |
| Data | Mapping, owner, exception | Data quality và access |
| Security | Role, emergency access, vendor | Access review và audit |
| Vendor | Contract, support contacts | Service review và escalation |

Không bàn giao một ticket chỉ bằng cách chuyển assignment. Cần chuyển bối cảnh, bằng chứng, next action và người chịu trách nhiệm.

## 18. RACI cho vận hành sau dự án

| Hoạt động | Service owner | Service desk | Incident manager | Process owner | App/IT ops | Change/release manager |
|---|---|---|---|---|---|---|
| Định nghĩa dịch vụ/SLA | A | I | C | C | R | I |
| Tiếp nhận incident | I | A/R | C | I | C | I |
| Ưu tiên major incident | C | R | A | C | R | I |
| Xác nhận nghiệp vụ phục hồi | I | C | R | A | C | I |
| Phân tích problem | C | I | R | A/C | R | C |
| Phê duyệt change | C | I | C | A/C | R | A/R theo policy |
| Lập kế hoạch release | C | I | C | C | R | A |
| Triển khai production | I | I | C | C | R | A theo governance |
| Xác nhận sau release | C | I | R | A | R | C |
| Service review | A | C | C | R | R | C |
| Cập nhật knowledge | C | R | R | A | R | C |

A = chịu trách nhiệm cuối cùng; R = thực hiện; C = tham vấn; I = được thông báo. Một tổ chức có thể phân vai khác nhau, nhưng phải tránh để một người tự đề xuất, duyệt và triển khai thay đổi rủi ro cao mà không có kiểm soát độc lập.

## 19. KPI và báo cáo vận hành

### 19.1. Incident metrics

| KPI | Cách đo | Cách sử dụng |
|---|---|---|
| Incident volume | Số incident theo dịch vụ/module | Nhận diện khu vực bất ổn |
| First response time | Từ tạo ticket tới phản hồi đầu tiên | Đo khả năng tiếp nhận |
| Mean time to restore | Thời gian từ ảnh hưởng tới phục hồi | Theo dõi khôi phục |
| SLA attainment | Ticket đạt mục tiêu / ticket đến hạn | Theo dõi cam kết |
| Reopen rate | Ticket mở lại / ticket resolved | Chất lượng giải quyết |
| Backlog aging | Ticket mở theo tuổi và priority | Ưu tiên tồn đọng |
| Major incident count | Số major incident theo kỳ | Theo dõi rủi ro dịch vụ |

### 19.2. Problem metrics

- Tỷ lệ incident lặp cùng root cause.
- Tuổi problem chưa đóng.
- Known error đang có workaround.
- Tỷ lệ corrective action hoàn thành đúng hạn.
- Số incident tái diễn sau release sửa lỗi.

### 19.3. Change/release metrics

- Change success rate.
- Change failure rate.
- Emergency change ratio.
- Change-related incident count.
- Release deployment duration.
- Rollback rate.
- Unauthorized change count.
- Post-release defect/reopen.
- Tỷ lệ release có đủ test evidence và PIR.

### 19.4. Cách diễn giải

Không tối ưu một KPI bằng cách làm xấu KPI khác. Ví dụ, đóng ticket nhanh nhưng người dùng phải mở lại nhiều lần không phải cải thiện. Giảm số incident bằng cách phân loại chúng thành service request không đúng cũng làm mất tính tin cậy của báo cáo. Mỗi chỉ số cần có định nghĩa, mẫu số, nguồn dữ liệu, phạm vi và owner.

## 20. Service review và cải tiến liên tục

Service review định kỳ xem xét:
- Mức đạt SLA/OLA.
- Incident và major incident.
- Problem và known error.
- Change/release outcome.
- Capacity, availability và performance.
- Security/access review.
- Vendor performance.
- Feedback của người dùng.
- Knowledge gaps.
- Rủi ro và cải tiến ưu tiên.

Mỗi action cần owner, deadline, expected outcome và cách đo. Không biến service review thành buổi đọc số liệu mà không ra quyết định.

## 21. Ví dụ thực hành: interface AP timeout sau khi gửi hóa đơn

### 21.1. Bối cảnh

Sau khi dự án ERP bàn giao, hóa đơn nhà cung cấp được gửi từ hệ thống nhận hóa đơn vào ERP qua interface. Người dùng gửi chứng từ INV-204, màn hình chờ rồi timeout. Người dùng không biết ERP đã tạo chứng từ hay chưa. Một nhân viên khác nhìn thấy trạng thái chưa có phản hồi và định gửi lại hóa đơn để kịp xử lý.

Inquiry của đội tích hợp xác nhận ERP đã nhận message và tạo chứng từ AP-204; chỉ có phản hồi ACK bị mất trên đường trả về. Hệ thống nguồn vẫn hiển thị pending. Nếu gửi lại mà không kiểm tra idempotency, có thể tạo hóa đơn trùng và tăng công nợ phải trả.

Sau điều tra, nhóm vận hành phát hiện một nhóm message response bị timeout khi queue tăng cao. Workaround tạm thời là inquiry theo source reference trước khi retry. Problem record được mở để xử lý nguyên nhân queue/response handling. Change được đề xuất để cải thiện correlation, retry và idempotency; change này được kiểm thử và đưa vào release sau khi phê duyệt.

### 21.2. Nhiệm vụ

1. Phân loại sự kiện timeout ban đầu: incident, service request hay problem?
2. Xác định hành động an toàn đầu tiên của người dùng.
3. Liệt kê thông tin cần có trong ticket.
4. Xác định owner tiếp nhận, owner điều tra và owner xác nhận nghiệp vụ.
5. Giải thích vì sao không gửi lại INV-204 ngay.
6. Nêu bằng chứng xác nhận AP-204 đã được tạo một lần.
7. Xác định khi nào cần mở problem record.
8. Viết nội dung known error/workaround.
9. Xác định change cần đánh giá và bằng chứng kiểm thử.
10. Lập điều kiện đưa change vào release.
11. Nêu smoke test và business validation sau release.
12. Xác định khi nào incident được resolved/closed và problem được đóng.

### 21.3. Gợi ý tự đối chiếu

- Timeout làm người dùng không biết trạng thái giao dịch, nên mở incident để xác minh và khôi phục thông tin trạng thái.
- Không retry ngay. Tra cứu theo source reference/correlation ID và xác nhận AP-204 ở ERP.
- Ticket cần thời điểm, môi trường, source reference INV-204, bước gửi, expected/actual, đơn vị, ảnh đã mask và phạm vi ảnh hưởng.
- Service desk tiếp nhận; integration operations điều tra; AP/process owner xác nhận chứng từ và công nợ.
- ERP đã tạo AP-204; ACK mất không đồng nghĩa transaction thất bại. Retry mù có thể tạo duplicate.
- Bằng chứng gồm message ID, correlation ID, source reference, AP document ID, trạng thái post và duplicate check.
- Problem record cần khi có pattern queue timeout lặp lại hoặc rủi ro tái diễn.
- Workaround: inquiry trước retry; owner integration; áp dụng trong phạm vi và thời hạn được duyệt; không tạo chứng từ thay thế.
- Change đánh giá queue handling, response correlation, retry/idempotency và monitoring; cần unit/SIT/regression/UAT theo tác động.
- Release cần approval, package version, deployment plan, rollback, test evidence, communication và support roster.
- Sau release, kiểm tra một giao dịch thử hợp lệ, phản hồi đúng correlation, không duplicate, AP/GL đúng và monitoring hoạt động.
- Incident đóng khi người dùng/AP xác nhận trạng thái rõ và công việc tiếp tục; problem đóng khi root cause/corrective action được xác minh và tiêu chí ngăn tái diễn đạt.

## 22. Mẫu biểu vận hành

### 22.1. Incident record

| Trường | Nội dung |
|---|---|
| Incident ID | [mã] |
| Service/CI | [dịch vụ/thành phần] |
| Priority | [P1/P2/P3/P4] |
| Reported at | [ngày giờ/timezone] |
| Impact | [phạm vi và tác động] |
| Transaction reference | [mã giao dịch] |
| Symptom | [triệu chứng] |
| Workaround | [nếu có, kèm approval] |
| Resolver owner | [nhóm/người] |
| Next update | [thời điểm] |
| Business validation | [owner/kết quả] |
| Resolution/closure | [bằng chứng] |

### 22.2. Problem record

| Trường | Nội dung |
|---|---|
| Problem ID | [mã] |
| Related incidents | [danh sách ID] |
| Symptoms/pattern | [mô tả] |
| Root cause | [đã xác nhận/đang điều tra] |
| Known error | [nếu có] |
| Workaround | [phạm vi/thời hạn/owner] |
| Corrective action | [hành động] |
| Related change/release | [ID] |
| Validation criteria | [cách chứng minh] |
| Owner/due date | [trách nhiệm] |

### 22.3. Change request

| Trường | Nội dung |
|---|---|
| Change ID/type | [mã/standard-normal-emergency] |
| Business reason | [lý do] |
| Scope/impact | [dịch vụ, module, dữ liệu, người dùng] |
| Risk/dependencies | [đánh giá] |
| Test evidence | [liên kết] |
| Implementation | [bước/owner/thời lượng] |
| Rollback | [trigger và cách thực hiện] |
| Approver | [thẩm quyền] |
| Schedule | [cửa sổ] |
| Post-check | [tiêu chí] |

### 22.4. Release record

| Trường | Nội dung |
|---|---|
| Release ID/version | [mã/phiên bản] |
| Included changes | [danh sách change ID] |
| Package/baseline | [tham chiếu] |
| Test status | [kết quả] |
| Approval | [người duyệt] |
| Deployment window | [ngày giờ] |
| Deployment owner | [nhóm] |
| Rollback plan | [tham chiếu] |
| Communication | [đối tượng/kênh] |
| Post-release validation | [kết quả] |
| PIR/closure | [bài học và trạng thái] |

## 23. Checklist bàn giao vận hành sau dự án

1. **Service owner được chỉ định:** có trách nhiệm và quyền quyết định rõ.
2. **Process owner đầy đủ:** từng quy trình có owner nghiệp vụ.
3. **Support model rõ:** service desk, resolver group và escalation.
4. **Phân loại thống nhất:** incident, problem, request, change và release.
5. **Priority model:** impact, urgency, data risk và workaround.
6. **SLA/OLA/UC:** phạm vi và mục tiêu được phê duyệt.
7. **Incident runbook:** có thể thực hiện và đã diễn tập.
8. **Problem register:** known error, workaround và corrective action có owner.
9. **Change policy:** standard/normal/emergency và approval matrix.
10. **Release calendar:** version, dependency, freeze window và owner.
11. **Deployment/rollback:** runbook, trigger và thời lượng được xác nhận.
12. **Configuration baseline:** CI, dependency và version có owner.
13. **Monitoring:** alert có ngưỡng, runbook và resolver.
14. **Backup/DR:** RPO/RTO, restore evidence và decision authority.
15. **Access/security:** quyền dự án/vendor được rà soát, emergency access có hậu kiểm.
16. **Vendor support:** contract, entitlement, contact và escalation.
17. **Knowledge base:** SOP, FAQ, runbook và tài liệu có version.
18. **Open tickets:** được chuyển giao cùng next action, evidence và owner.
19. **Hypercare exit:** điều kiện exit được đánh giá và ký.
20. **KPI/service review:** định nghĩa, nguồn dữ liệu và cadence.
21. **BAU acceptance:** service owner, process owner và operations ký nhận.

## 24. Điều kiện đóng bàn giao và vận hành ổn định

Bàn giao được chấp nhận khi đội BAU có thể tự vận hành theo mô hình đã duyệt, không phụ thuộc vào trí nhớ của thành viên dự án. Điều đó đòi hỏi:
- Trách nhiệm và quyền hạn đã được chuyển giao.
- Ticket và vấn đề còn mở có owner, trạng thái và hạn xử lý.
- Runbook và tài liệu được kiểm tra bằng diễn tập.
- Change/release có quy trình và lịch.
- Monitoring và escalation hoạt động.
- Vendor và hợp đồng hỗ trợ sẵn sàng.
- Access review, backup/restore và bảo mật có bằng chứng.
- KPI và service review được thiết lập.
- Người dùng biết nơi yêu cầu hỗ trợ.
- Các owner ký nhận và chấp nhận rủi ro còn lại theo thẩm quyền.

Sau bàn giao, service owner duy trì nhịp review để theo dõi chất lượng, problem backlog, change success, release failure, incident lặp và phản hồi người dùng. Các cải tiến phải được đưa vào backlog, đánh giá rủi ro, phê duyệt và phát hành theo cùng cơ chế quản trị.

Quản lý sự cố, vấn đề, thay đổi và release là chuỗi kiểm soát liên tục sau dự án. Khi incident được khôi phục đúng, problem loại bỏ nguyên nhân gốc, change được đánh giá và release được triển khai có kiểm chứng, ERP có thể duy trì độ tin cậy và tiếp tục phát triển mà vẫn bảo vệ dữ liệu, quy trình và hoạt động kinh doanh.
