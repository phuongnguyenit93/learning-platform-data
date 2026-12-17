# Tái hiện sự cố trên dữ liệu thử để phân biệt sai thao tác, sai cấu hình và lỗi tích hợp

## 1. Mục tiêu của việc tái hiện sự cố

Sau khi ERP được bàn giao, đội hỗ trợ cần xử lý các vấn đề phát sinh trong hoạt động thật. Một triệu chứng có thể có nhiều nguyên nhân: người dùng nhập sai dữ liệu hoặc thực hiện sai bước; rule/cấu hình ERP không đúng yêu cầu; hoặc thông điệp giữa ERP và hệ thống ngoài bị mất, trùng, sai thứ tự hay bị từ chối. Nếu kết luận quá sớm, đội hỗ trợ có thể sửa nhầm nơi, cấp quyền quá rộng, thay cấu hình không cần thiết hoặc gửi lại giao dịch đã được hệ thống đích xử lý.

Tái hiện sự cố trên dữ liệu thử (controlled reproduction) là cách dựng lại điều kiện đủ gần với sự cố ban đầu trong môi trường an toàn để kiểm tra giả thuyết nguyên nhân. Mục tiêu là làm cho hiện tượng có thể quan sát, lặp lại và so sánh được; từ đó xác định lớp xử lý chịu trách nhiệm và bằng chứng cần chuyển cho nhóm tiếp theo.

Trong ERP_IMPLEMENTATION, hoạt động này liên quan trực tiếp tới hỗ trợ ứng dụng, phân quyền, cấu hình quy trình, master data, tích hợp, đối soát dữ liệu và vận hành sau bàn giao. Việc tái hiện phải giữ được quan hệ giữa người dùng, role, dữ liệu, chứng từ, trạng thái workflow và message liên quan.

### Kết quả học tập

Sau bài học, người học có thể:

- Thu thập đủ thông tin để hiểu và tái hiện một sự cố ERP.
- Chuẩn bị môi trường và dữ liệu thử an toàn, có thể đặt lại.
- Phân biệt sai thao tác/đầu vào, sai cấu hình và lỗi tích hợp.
- Thiết kế phép thử đối chứng và thay đổi từng biến có kiểm soát.
- Đọc trạng thái chứng từ, workflow, application log và integration trace.
- Tránh gửi lại giao dịch có thể đã được hệ thống đích xử lý.
- Viết issue report có bằng chứng, giả thuyết, kết quả và tuyến chuyển cấp rõ ràng.

## 2. Ba nhóm nguyên nhân cần phân biệt

### 2.1. Sai thao tác hoặc đầu vào người dùng

Nhóm này xảy ra khi người dùng thực hiện khác quy trình đã duyệt hoặc cung cấp dữ liệu không đáp ứng điều kiện nghiệp vụ. Ví dụ:

- Chọn nhầm company code, plant, storage location hoặc supplier.
- Nhập quantity theo đơn vị khác với base UOM mà không quy đổi đúng.
- Dùng ngày chứng từ hoặc posting date không phù hợp.
- Bỏ qua bước xác nhận, chọn sai trạng thái hoặc gửi yêu cầu nhiều lần.
- Chọn nhầm account/session hoặc sử dụng chức năng không thuộc nhiệm vụ được giao.
- Không đọc thông báo validation hoặc không xử lý theo hướng dẫn.

Không kết luận người dùng sai chỉ vì giao dịch bị từ chối. Validation có thể đang phát hiện một lỗi master data hoặc rule cấu hình.

Nếu người dùng được gán role sai, thiếu scope hoặc có quyền vượt mức, đó là vấn đề provisioning/authorization cần điều tra ở lớp IAM và cấu hình quyền; không quy thành lỗi thao tác của người dùng.

### 2.2. Sai cấu hình ERP

Nhóm này xảy ra khi hệ thống áp dụng rule, workflow, authorization, mapping nội bộ hoặc tham số không đúng thiết kế được phê duyệt. Ví dụ:

- Approval threshold hoặc approver determination sai.
- Account determination, tax code hoặc payment term không đúng.
- Credit limit, tolerance hoặc matching rule cấu hình sai.
- Role thiếu hoặc thừa quyền, scope company code sai.
- Posting period, calendar, currency hoặc UOM conversion sai.
- Workflow không kích hoạt đúng nhánh hoặc không chuyển tới đúng người.

Một cấu hình được lưu thành công không chứng minh nó đúng nghiệp vụ. Cần đối chiếu với process design, requirement, configuration decision và expected result đã được duyệt.

### 2.3. Lỗi tích hợp

Nhóm này xảy ra khi dữ liệu hoặc trạng thái không được trao đổi đúng giữa ERP và hệ thống khác, chẳng hạn WMS, ngân hàng, tax service, EDI, CRM hoặc nền tảng vận chuyển. Ví dụ:

- Message không được gửi hoặc không tới endpoint.
- Payload sai schema, thiếu trường hoặc mapping sai.
- Target từ chối do master data hoặc business rule.
- Target đã commit nhưng response bị mất.
- Message bị gửi lặp, xử lý lặp hoặc đến sai thứ tự.
- Technical ACK có nhưng business response chưa thành công.
- Queue, certificate, endpoint, credential hoặc network gặp lỗi.

Không được kết luận lỗi tích hợp chỉ vì người dùng thấy timeout. Timeout có thể xảy ra trước khi target nhận request hoặc sau khi target đã ghi chứng từ. Phải truy vấn trạng thái bằng business key/correlation ID trước khi retry.

## 3. Phân biệt triệu chứng, nguyên nhân và tác động

Ba khái niệm cần được ghi riêng:

- **Triệu chứng:** điều người dùng hoặc monitoring quan sát được, ví dụ “không thấy shipment confirmation”.
- **Nguyên nhân:** điều kiện làm triệu chứng xảy ra, ví dụ mapping sai status code hoặc user thiếu quyền.
- **Tác động:** hậu quả nghiệp vụ, ví dụ hàng đã xuất nhưng hệ thống logistics chưa nhận trạng thái.

Một triệu chứng có thể do nhiều nguyên nhân; một nguyên nhân có thể gây nhiều triệu chứng. Issue report ban đầu nên ghi dữ kiện quan sát được và các giả thuyết, không biến giả thuyết thành kết luận.

## 4. Nguyên tắc điều tra có kiểm soát

1. Bảo toàn bằng chứng trước khi thay đổi trạng thái hoặc dữ liệu.
2. Ghi lại môi trường, build, cấu hình, user, role và thời điểm.
3. Tái hiện trên môi trường thử được phê duyệt.
4. Dùng dữ liệu mẫu hoặc dữ liệu đã ẩn danh, không sao chép dữ liệu nhạy cảm không cần thiết.
5. Thay đổi một biến tại một thời điểm để biết yếu tố nào làm kết quả đổi.
6. Chạy phép thử đối chứng với dữ liệu/role/đường xử lý đã biết là hợp lệ.
7. Không thực hiện thao tác ghi trực tiếp database hoặc bỏ qua kiểm soát.
8. Không retry một giao dịch tích hợp chưa rõ trạng thái.
9. Ghi expected result, actual result và evidence cho từng lần chạy.
10. Chỉ kết luận nguyên nhân khi bằng chứng đủ loại trừ các giả thuyết cạnh tranh.

## 5. Chọn môi trường tái hiện

### 5.1. Môi trường phù hợp

Ưu tiên môi trường sandbox/test hoặc bản sao đã được phê duyệt có thể reset. Môi trường cần tương đồng đủ với nơi xảy ra sự cố về:

- Phiên bản ứng dụng và transport/build.
- Cấu hình liên quan.
- Role và authorization scope.
- Master data và trạng thái chứng từ.
- Interface endpoint/schema/mapping.
- Batch/job/queue behavior nếu có liên quan.
- Timezone, calendar, currency và kỳ kế toán.

Nếu không thể tái hiện trên môi trường thử vì thiếu một dependency, ghi rõ giới hạn và đề xuất phép kiểm tra an toàn khác. Không chuyển thử nghiệm rủi ro sang production chỉ để làm cho hiện tượng xuất hiện.

### 5.2. Đồng bộ phiên bản

Ghi build, configuration version, interface mapping version và thời điểm đồng bộ dữ liệu. Nếu môi trường thử khác production ở một tham số liên quan, kết quả không thể được coi là tái hiện tương đương cho đến khi khác biệt được đánh giá.

### 5.3. Reset và làm sạch dữ liệu thử

Trước khi chạy:

- Xác nhận dữ liệu thử không ảnh hưởng người dùng khác.
- Ghi snapshot hoặc trạng thái ban đầu.
- Xác định cách hủy/reverse giao dịch hợp lệ.
- Đánh dấu test document bằng prefix hoặc reference riêng.
- Xác định cách loại giao dịch thử khỏi báo cáo/reconciliation.
- Chỉ reset theo cơ chế được hỗ trợ và được ủy quyền.

Không xóa lịch sử chứng từ hoặc log để làm sạch môi trường. Nếu phải refresh bản sao, lưu lại run ID và cách bảo toàn evidence trước refresh.

## 6. Thu thập thông tin trước khi tái hiện

### 6.1. Thông tin từ người báo

- Người dùng, role và pháp nhân/site.
- Nhiệm vụ đang thực hiện và mục tiêu nghiệp vụ.
- Các bước đã thực hiện theo thứ tự.
- Thời điểm, timezone và tần suất xảy ra.
- Dữ liệu đầu vào và trạng thái trước khi thao tác.
- Thông báo lỗi nguyên văn hoặc error code.
- Document ID, transaction ID, business key.
- Kết quả mong đợi và kết quả thực tế.
- Có xảy ra với người dùng khác hoặc giao dịch khác không?
- Có thay đổi gần đây về role, cấu hình, dữ liệu hoặc interface không?

### 6.2. Bằng chứng hệ thống

- Application log và audit log.
- Workflow history và approver decision.
- Authorization trace theo công cụ được phép.
- Integration message ID, correlation ID và payload đã che dữ liệu nhạy cảm.
- Technical ACK và business response.
- Queue status, retry count và target document ID.
- Batch/job run ID, rejected row và timestamp.
- Chứng từ nguồn/đích và báo cáo đối chiếu.

### 6.3. Bảo vệ dữ liệu

Không đưa password, access token, secret, private key hoặc dữ liệu cá nhân không cần thiết vào ticket. Nếu cần payload để điều tra, dùng bản đã mask theo chính sách. Giữ bản gốc trong kho bảo vệ có kiểm soát nếu yêu cầu điều tra và retention cho phép.

## 7. Viết giả thuyết nguyên nhân

Mỗi giả thuyết nên có:

- Mô tả nguyên nhân có thể xảy ra.
- Bằng chứng ủng hộ.
- Bằng chứng đang thiếu.
- Phép thử có thể xác nhận hoặc bác bỏ.
- Kết quả dự kiến nếu giả thuyết đúng.
- Nhóm chịu trách nhiệm kiểm tra.

Ví dụ với “invoice không post được”:

| Giả thuyết | Phép thử |
|---|---|
| User chọn sai company code | Kiểm tra company code trên chứng từ và thử bằng user đúng scope với dữ liệu tương đương |
| User nhập quantity sai UOM | So sánh invoice UOM, PO UOM, base UOM và conversion |
| Tolerance cấu hình sai | Đối chiếu giá trị cấu hình với policy đã duyệt và chạy test boundary |
| GR chưa được post | Kiểm tra material document/GR status và open quantity |
| Interface invoice từ OCR/EDI bị mapping sai | So sánh source payload, transformed payload và ERP document |

Không chạy mọi phép thử cùng lúc. Sắp xếp từ phép kiểm tra read-only ít rủi ro tới phép thử có thể tạo chứng từ.

## 8. Thiết kế test case tái hiện

Một test case cần có:

| Trường | Nội dung |
|---|---|
| Reproduction ID | Mã lần tái hiện |
| Linked issue | Ticket/incident gốc |
| Hypothesis | Giả thuyết đang kiểm tra |
| Environment/build | Môi trường, phiên bản |
| User/role/scope | Persona và quyền |
| Test data | Master, transaction và trạng thái ban đầu |
| Preconditions | Điều kiện bắt buộc |
| Steps | Thao tác cụ thể theo thứ tự |
| Expected result | Kết quả theo quy trình đã duyệt |
| Actual result | Kết quả quan sát được |
| Evidence | Log, ID, screenshot, trace |
| Variable changed | Biến duy nhất được thay đổi |
| Cleanup/reversal | Cách reset hoặc đảo |
| Conclusion | Supported, rejected hoặc inconclusive |

### 8.1. Test đối chứng

Nên có ít nhất:

- **Positive control:** một giao dịch tương đương đã biết là hợp lệ, dùng để xác nhận môi trường và đường xử lý cơ bản.
- **Negative control:** một dữ liệu/điều kiện cố ý không hợp lệ để xác nhận validation hoặc kiểm soát từ chối đúng.
- **Reproduction case:** điều kiện cụ thể từ sự cố gốc.

Nếu cả positive control và reproduction case đều thất bại, có thể môi trường/dependency đang lỗi hoặc khác phiên bản. Nếu positive control đạt nhưng reproduction case thất bại, tập trung vào khác biệt dữ liệu, role hoặc trạng thái.

## 9. Thay đổi từng biến và kiểm tra đối chứng

Các biến thường cần kiểm tra:

- User/role.
- Company code/plant/storage location.
- Master data.
- Quantity/UOM/currency/date.
- Approval state.
- Document status.
- Configuration rule.
- Interface payload/mapping.
- Endpoint/queue/response.

Giữ nguyên các biến khác khi thay một yếu tố. Ví dụ, để kiểm tra lỗi thao tác, dùng cùng dữ liệu và cấu hình nhưng thay user đã được hướng dẫn; để kiểm tra cấu hình, dùng cùng user và dữ liệu nhưng so sánh rule với bản cấu hình được duyệt; để kiểm tra tích hợp, so sánh giao dịch nhập trực tiếp trong ERP với giao dịch đến qua interface.

Không thay đồng thời user, dữ liệu và cấu hình vì sẽ không biết yếu tố nào làm kết quả thay đổi.

## 10. Dấu hiệu nhận biết sai thao tác hoặc đầu vào

Các dấu hiệu thường gặp:

- Giao dịch thành công khi dùng đúng dữ liệu hoặc đúng trình tự.
- Cùng user tái hiện được lỗi khi lặp lại một bước nhập sai cụ thể.
- User khác cùng role thực hiện đúng trên cùng cấu hình và dữ liệu hợp lệ.
- Validation message chỉ rõ trường hoặc điều kiện không hợp lệ.
- Không có bằng chứng workflow, cấu hình hoặc interface bị lỗi.

### 10.1. Cách xác nhận

1. Đối chiếu thao tác với work instruction đã duyệt.
2. Kiểm tra input, field, đơn vị, ngày và trạng thái.
3. Chạy cùng dữ liệu bằng một persona được cấp quyền đúng.
4. Chạy lại sau khi sửa đúng input.
5. Xác nhận kết quả và ghi nhận bước người dùng cần được hướng dẫn.

### 10.2. Không quy lỗi cho người dùng khi

- Hướng dẫn không cập nhật so với giao diện hiện hành.
- Thông báo lỗi không đủ rõ hoặc gây hiểu nhầm.
- Quyền/role không khớp nhiệm vụ được giao.
- Master data hoặc cấu hình khiến thao tác hợp lệ bị từ chối.
- Workflow không phản hồi hoặc trạng thái không cập nhật.

Kết quả có thể là training/how-to issue, nhưng cũng có thể là defect usability, authorization hoặc configuration.

## 11. Dấu hiệu nhận biết sai cấu hình

Các dấu hiệu thường gặp:

- Nhiều user hợp lệ gặp cùng một kết quả sai.
- Dữ liệu đầu vào và thao tác đều đúng theo quy trình.
- Hành vi thực tế khác requirement hoặc configuration decision đã duyệt.
- Workflow, threshold, account determination hoặc authorization áp dụng sai rule.
- Lỗi xuất hiện sau transport/configuration change.
- Giao dịch nhập trực tiếp và giao dịch tương đương đều sai trong ERP.

### 11.1. Cách xác nhận

1. Xác định requirement/process rule làm chuẩn.
2. Đọc configuration record qua công cụ quản trị được phép.
3. So sánh giá trị thực tế với baseline/approved design.
4. Dựng test case trên môi trường thử.
5. Thay một tham số được phép trong bản sao thử để kiểm tra tác động.
6. Ghi lại before/after và kết quả.
7. Chuyển change/fix qua quy trình quản lý thay đổi.

Không sửa trực tiếp production để “thử xem có hết không”. Mọi thay đổi phải có approval, test, rollback plan và audit trail.

## 12. Dấu hiệu nhận biết lỗi tích hợp

Các dấu hiệu thường gặp:

- Giao dịch nhập trực tiếp ERP hoạt động, nhưng giao dịch đến từ hệ thống ngoài thất bại.
- Source request có nhưng target document không có.
- Message đã được gửi nhưng queue/retry tăng.
- Target đã tạo chứng từ nhưng source hiển thị timeout/unknown.
- Source và target khác trạng thái hoặc dữ liệu.
- Payload có giá trị sai sau bước transformation/mapping.
- Lỗi tập trung theo endpoint, schema, certificate hoặc một nhóm message.

### 12.1. Kiểm tra theo chuỗi

Theo dõi một giao dịch từ đầu đến cuối:

1. Source event hoặc source document.
2. Outbound message được tạo.
3. Middleware/queue nhận message.
4. Transformation/mapping thực hiện.
5. Target endpoint nhận request.
6. Target validation và commit.
7. Technical ACK.
8. Business response.
9. Source cập nhật trạng thái.

Xác định message dừng ở tầng nào. Technical ACK chỉ xác nhận một bước truyền nhận kỹ thuật; không chứng minh nghiệp vụ đã post thành công.

### 12.2. Timeout sau khi target commit

Nếu target đã commit nhưng response bị mất, source có thể hiển thị timeout. Trước khi retry:

- Tra cứu target theo business key/correlation ID.
- Xác định target document ID và trạng thái commit.
- Nếu đã tạo, đồng bộ/trả lại trạng thái cũ theo thiết kế.
- Nếu chưa tạo, retry theo cơ chế idempotency đã phê duyệt.
- Nếu chưa xác định được, giữ trạng thái UNKNOWN và chuyển Integration Owner.

Không gửi lại một request tạo chứng từ chỉ vì người dùng không thấy phản hồi.

## 13. So sánh ba nhóm nguyên nhân

| Tiêu chí | Sai thao tác/đầu vào | Sai cấu hình | Lỗi tích hợp |
|---|---|---|---|
| Phạm vi ảnh hưởng | Có thể giới hạn ở user/giao dịch | Thường ảnh hưởng nhóm user hoặc nhiều giao dịch cùng rule | Phụ thuộc interface, endpoint hoặc nhóm message |
| Dấu hiệu | Sai field, sai trình tự, sai role hoặc dữ liệu | Hành vi khác approved rule | Message fail, timeout, mapping/response mismatch |
| Phép thử chính | Cùng dữ liệu với thao tác đúng/role khác | So cấu hình với requirement và test trên bản sao | So source, transformed payload, target và response |
| Bằng chứng | Input, steps, validation, user/role | Config version, workflow trace, approval rule | Message ID, correlation ID, payload, ACK, business response |
| Nhóm xử lý | L1/key user/trainer; L2 nếu còn nghi ngờ | Functional/configuration L2, process owner | Integration L2/L3, vendor, target owner |
| Hướng xử lý | Sửa input, hướng dẫn, cập nhật job aid | Change có kiểm soát, test và deploy | Sửa mapping/endpoint/retry theo idempotency |

Đây là dấu hiệu định hướng, không phải quy tắc kết luận tuyệt đối. Một sự cố có thể có nhiều nguyên nhân kết hợp, ví dụ master data sai làm target từ chối message; cần ghi rõ nguyên nhân gốc và yếu tố góp phần.

Data issue là một chiều cần kiểm tra xuyên suốt: dữ liệu sai có thể bắt nguồn từ input, master data, transformation/mapping hoặc quy trình quản trị dữ liệu. Ghi nhận riêng tác động dữ liệu, đồng thời xác định lớp đã tạo ra sai lệch để giao đúng owner.

## 14. Chẩn đoán theo từng lớp hệ thống

### 14.1. Lớp người dùng và giao diện

- User, role, scope và session.
- Màn hình, trường dữ liệu và validation.
- Thứ tự thao tác và thông báo.
- Khác biệt theo browser/device nếu liên quan.

### 14.2. Lớp ứng dụng và nghiệp vụ

- Business rule và trạng thái chứng từ.
- Workflow, approval, tolerance và account determination.
- Master data và quan hệ giữa chứng từ.
- Posting period, currency, UOM và tax.

### 14.3. Lớp tích hợp

- Source/target business key.
- Schema và payload.
- Transformation/mapping.
- Queue, retry, ACK và business response.
- Endpoint, certificate, credential và connectivity.

### 14.4. Lớp vận hành/nền tảng

- Application service, database health và resource.
- Scheduler, batch, queue depth.
- Monitoring, alert và log retention.
- Thay đổi gần đây và dependency.

Không truy cập hoặc sửa database trực tiếp nếu không thuộc quyền và quy trình được duyệt. Chẩn đoán phải dùng công cụ hỗ trợ chính thức.

## 15. Ví dụ 1: Invoice bị payment block

### 15.1. Triệu chứng

AP processor báo invoice không được đưa vào payment proposal dù đã nhập đầy đủ thông tin.

### 15.2. Các giả thuyết

- GR chưa được post hoặc quantity nhận thấp hơn invoice.
- PO price/UOM không khớp invoice.
- Tolerance hoặc matching rule cấu hình sai.
- Supplier đang bị block hoặc payment term không hợp lệ.
- Invoice được gửi từ OCR/EDI với mapping sai.

### 15.3. Phép thử

1. Ghi invoice ID, supplier, PO, GR, quantity, UOM, amount và trạng thái.
2. Kiểm tra read-only trạng thái PO/GR và payment block reason.
3. Tạo test invoice tương đương trong sandbox bằng cùng supplier/PO/GR.
4. Nhập trực tiếp ERP với dữ liệu chuẩn để kiểm tra nhánh tích hợp.
5. So sánh invoice được nhập trực tiếp với invoice qua OCR/EDI.
6. Nếu cả hai đều bị block, kiểm tra GR, matching rule và tolerance.
7. Nếu chỉ OCR/EDI bị lỗi, so sánh source payload và transformed fields.

### 15.4. Kết luận mẫu

Nếu invoice nhập trực tiếp được xử lý đúng nhưng invoice qua EDI có UOM sai sau transformation, nguyên nhân nằm ở mapping tích hợp. Nếu cả hai bị block do GR chỉ nhận 8/10 chiếc và policy yêu cầu three-way match, đây có thể là hành vi đúng của hệ thống; cần xử lý phần hàng chưa nhận theo quy trình. Không xóa payment block để làm cho giao dịch đi tiếp.

## 16. Ví dụ 2: Goods issue không post được

### 16.1. Triệu chứng

Nhân viên kho không thể post goods issue cho một delivery.

### 16.2. Các giả thuyết

- User không có quyền post ở plant/storage location.
- Delivery chưa được release hoặc quantity picked chưa đủ.
- Material đang bị block hoặc stock nằm ở quality/blocked stock.
- Movement type hoặc posting period cấu hình sai.
- WMS đã gửi goods issue nhưng ERP chưa cập nhật response.

### 16.3. Phép thử

1. Ghi delivery ID, material, plant, location, batch/serial và user.
2. Kiểm tra trạng thái delivery, picked quantity và stock type.
3. Kiểm tra authorization theo công cụ được phép.
4. Thử một delivery hợp lệ khác với cùng user trên sandbox.
5. Thử cùng delivery bằng role được phê duyệt phù hợp, không mượn tài khoản.
6. Nếu WMS tham gia, truy message ID và target document.
7. Đối chiếu material document và stock balance sau test.

### 16.4. Kết luận mẫu

Nếu user khác có cùng role cũng bị từ chối và authorization đúng, kiểm tra workflow, delivery status, stock và cấu hình. Nếu ERP post được khi thao tác trực tiếp nhưng message từ WMS bị từ chối do plant code mapping, nguyên nhân thuộc tích hợp. Nếu chỉ user cụ thể không có quyền plant, đây là access/role issue.

## 17. Ví dụ 3: Approval workflow không tới đúng manager

### 17.1. Triệu chứng

Purchase requisition vượt ngưỡng nhưng không tới đúng approver.

### 17.2. Các giả thuyết

- Requester chọn sai cost center hoặc company code.
- Manager hierarchy/master data chưa cập nhật.
- Approval threshold hoặc workflow rule sai.
- Delegation hết hạn hoặc người duyệt không active.
- Một interface đồng bộ organization data bị lỗi.

### 17.3. Phép thử

1. Ghi PR ID, amount, currency, cost center, company code và workflow history.
2. Đối chiếu approver matrix đã được duyệt.
3. Kiểm tra master data manager/hierarchy và validity date.
4. Dùng một PR test với cùng giá trị nhưng cost center đã biết.
5. Kiểm tra cấu hình rule trong sandbox.
6. Kiểm tra log đồng bộ organization data nếu hierarchy được cấp từ hệ thống khác.

### 17.4. Kết luận mẫu

Nếu chỉ PR có cost center sai đi tới approver sai, kiểm tra dữ liệu đầu vào/master. Nếu nhiều PR hợp lệ cùng đi sai nhánh, nghi cấu hình workflow. Nếu master hierarchy ở nguồn đúng nhưng ERP chưa nhận thay đổi, điều tra interface đồng bộ.

## 18. Ví dụ 4: Shipment confirmation timeout

### 18.1. Triệu chứng

ERP gửi shipment confirmation tới hệ thống logistics nhưng hiển thị timeout. Người dùng muốn gửi lại ngay.

### 18.2. Các giả thuyết

- Network/endpoint không nhận request.
- Payload sai schema hoặc mapping status.
- Target đã commit nhưng response bị mất.
- Queue đang retry hoặc message bị dead-letter.

### 18.3. Phép thử

1. Ghi shipment ID, business key, message ID và correlation ID.
2. Kiểm tra outbound status, queue và retry count.
3. Tra cứu target theo business key.
4. Nếu target đã có shipment confirmation, không gửi request tạo mới.
5. Nếu target chưa nhận, kiểm tra endpoint/schema và retry theo runbook.
6. Đối chiếu trạng thái ở ERP và logistics sau khi xử lý.

### 18.4. Kết luận mẫu

Target đã commit nhưng response bị mất là tình huống unknown outcome. Cần query và đồng bộ trạng thái; retry phải idempotent. Nếu target chưa nhận request và queue xác nhận delivery failure, Integration Owner xử lý endpoint/queue theo runbook.

## 19. Decision tree để khoanh vùng

### 19.1. Trình tự câu hỏi

1. Có đủ transaction ID/business key và thời điểm không? Nếu không, yêu cầu bổ sung.
2. Môi trường và build có đúng với sự cố không? Nếu không, ghi giới hạn tái hiện.
3. Có thể đọc trạng thái chứng từ và log mà không thay đổi dữ liệu không?
4. Giao dịch nhập trực tiếp ERP có tái hiện lỗi không?
5. Kết quả có thay đổi khi dùng input/role hợp lệ đã được xác nhận không?
6. Actual behavior có khác requirement/configuration đã duyệt không?
7. Nếu chỉ qua interface lỗi, message dừng ở tầng nào?
8. Target đã commit hay chưa?
9. Có thể kết luận một nguyên nhân hay cần giữ nhiều giả thuyết?

### 19.2. Cách diễn giải

- Lỗi biến mất khi sửa input theo hướng dẫn: nghi sai thao tác/đầu vào; xác nhận thêm bằng test lặp lại.
- Lỗi xảy ra với nhiều user và dữ liệu hợp lệ, hành vi khác approved rule: nghi cấu hình.
- Nhập trực tiếp ERP thành công nhưng luồng interface thất bại: nghi tích hợp; kiểm tra payload và response.
- Không thể tái hiện và thiếu log: kết luận inconclusive, không tuyên bố đã sửa.
- Có nhiều lớp cùng lỗi: mở issue liên kết và chỉ định incident owner điều phối.

## 20. Viết kết quả điều tra và chuyển cấp

Issue report cần đủ để nhóm nhận không phải bắt đầu lại từ đầu:

- Issue ID và mức ưu tiên.
- Quy trình, module, pháp nhân và người dùng.
- Triệu chứng, tác động và thời điểm.
- Transaction ID, document ID và correlation ID.
- Environment/build/configuration.
- Steps to reproduce và test data.
- Expected result/actual result.
- Positive/negative control result.
- Giả thuyết đã xác nhận, đã loại trừ và còn mở.
- Evidence/log/trace đã mask.
- Workaround an toàn (nếu có) và người phê duyệt.
- Nhóm cần nhận: functional, configuration, data, IAM, integration, infrastructure hoặc vendor.
- Next action, owner và due time.

Không ghi “lỗi do user”, “lỗi hệ thống” hoặc “lỗi interface” nếu chưa có bằng chứng cụ thể.

## 21. Retest và xác nhận nguyên nhân đã được xử lý

Sau khi sửa:

1. Xác nhận fix/build/configuration đã được triển khai đúng môi trường.
2. Chạy lại test case gốc với dữ liệu tương đương.
3. Chạy positive control để bảo đảm đường xử lý hợp lệ vẫn hoạt động.
4. Chạy negative control để xác nhận validation/kiểm soát vẫn hoạt động.
5. Kiểm tra downstream document, subledger, GL hoặc hệ thống đích.
6. Kiểm tra duplicate, audit trail và trạng thái retry.
7. Chạy regression cho các quy trình bị ảnh hưởng.
8. Ghi evidence, reviewer và kết quả.

Một lỗi không còn tái hiện không đồng nghĩa đã tìm đúng root cause. Cần ghi rõ fix đã giải quyết triệu chứng hay đã xác nhận nguyên nhân gốc.

## 22. Vai trò trong quy trình điều tra

| Vai trò | Trách nhiệm |
|---|---|
| Service desk/L1 | Thu thập thông tin, phân loại, xác minh phạm vi và hướng dẫn an toàn |
| Functional L2 | Kiểm tra quy trình, chứng từ, master và cấu hình chức năng |
| Configuration owner | Đối chiếu rule với approved design và đề xuất change |
| Data owner/steward | Xác nhận dữ liệu, mapping và chất lượng master |
| Integration L2/L3 | Theo dõi message, payload, queue, endpoint và response |
| Infrastructure/Operations | Kiểm tra platform, network, database, scheduler và monitoring |
| Security/IAM | Kiểm tra role, scope, SoD và audit |
| Process owner | Xác nhận expected business behavior và workaround |
| Vendor | Điều tra lỗi sản phẩm hoặc thành phần thuộc hợp đồng |
| Incident owner | Điều phối giả thuyết, dependency, cập nhật và quyết định escalation |

Mỗi issue cần một owner điều phối chính, dù nhiều nhóm cùng tham gia. Owner không nhất thiết tự sửa mọi lớp; trách nhiệm là giữ timeline, bằng chứng và hành động tới khi có kết quả.

## 23. Bài tập vận dụng

### 23.1. Dữ kiện

AP processor ở LE01 báo invoice INV-700 không được post. Invoice tham chiếu PO-700, supplier S-700 và GR-700. Trên giao diện, thông báo là “Quantity variance exceeds tolerance”. Người dùng cho biết đã nhập đúng invoice.

Nhóm hỗ trợ thu thập được:

- PO-700 có 10 EA, đơn giá 200.000 VND/EA.
- GR-700 đã post 8 EA.
- Invoice INV-700 ghi 10 EA.
- Policy yêu cầu three-way match; phần vượt lượng đã nhận phải bị block.
- Cùng lúc đó, một invoice khác INV-701 được gửi qua EDI, source payload có UOM EA nhưng ERP document hiển thị BOX.
- Một user AP khác thử nhập trực tiếp invoice INV-701 với cùng supplier và PO, kết quả UOM được giữ là EA.
- EDI message có correlation ID EDI-7001; target ERP đã tạo document INV-701 nhưng source vẫn hiển thị timeout.

### 23.2. Yêu cầu

1. Phân loại nguyên nhân của INV-700.
2. Xác định INV-700 có phải defect hay hành vi đúng theo policy.
3. Khoanh vùng nguyên nhân UOM sai của INV-701.
4. Giải thích vì sao không được retry EDI-7001 ngay.
5. Nêu phép thử tái hiện trên sandbox cho từng trường hợp.
6. Liệt kê bằng chứng và nhóm cần nhận issue.

### 23.3. Gợi ý tự đối chiếu

- INV-700 có 10 EA nhưng GR mới nhận 8 EA; theo three-way match và policy, phần vượt 2 EA phải bị block. Đây là hành vi kiểm soát đúng, không phải lỗi cấu hình chỉ vì người dùng muốn post toàn bộ invoice.
- Có thể thử invoice 8 EA trên sandbox để xác nhận phần đã nhận được xử lý theo rule, và thử 10 EA để xác nhận phần vượt bị block. Không sửa GR giả hoặc bỏ payment block để làm test pass.
- INV-701 được nhập trực tiếp giữ UOM EA nhưng qua EDI thành BOX; nghi mapping/conversion trong integration path. So source payload, transformed payload, mapping table và target document.
- EDI-7001 đã tạo document INV-701 ở target nhưng source hiển thị timeout. Đây là unknown outcome; tra document ID và trạng thái target, sau đó đồng bộ response. Không gửi lại lệnh tạo invoice vì có thể tạo duplicate.
- Bằng chứng gồm PO/GR/invoice, quantity/UOM, matching result, policy tolerance, source payload, correlation ID, target document và business response.
- INV-700 chuyển AP/process owner xác nhận exception theo policy; INV-701 chuyển Integration L2/L3 và Data/Mapping Owner; Incident Owner giữ liên kết và cập nhật requester.

## 24. Checklist tái hiện sự cố an toàn

- [ ] Ghi nhận triệu chứng, tác động, thời điểm và transaction/business key.
- [ ] Xác định user, role, pháp nhân và nhiệm vụ.
- [ ] Thu thập expected result và actual result.
- [ ] Bảo toàn log, document ID, message ID và audit evidence.
- [ ] Xác nhận environment, build, configuration và interface version.
- [ ] Dùng dữ liệu thử đã mask và được phép.
- [ ] Có snapshot, reset/reversal method và cách loại test transaction.
- [ ] Xây dựng giả thuyết có thể kiểm chứng.
- [ ] Có positive control, negative control và reproduction case.
- [ ] Thay đổi từng biến một.
- [ ] Phân biệt user input, configuration và integration path.
- [ ] Kiểm tra target status trước khi retry.
- [ ] Không sửa trực tiếp production hoặc bypass approval.
- [ ] Ghi kết quả, evidence, kết luận và giới hạn.
- [ ] Retest, regression và xác nhận downstream.
- [ ] Giao owner, next action, SLA và escalation rõ.

## 25. Ghi nhớ

Tái hiện sự cố trên dữ liệu thử là phương pháp điều tra có kiểm soát, không phải thao tác thử ngẫu nhiên. Bắt đầu từ triệu chứng và bằng chứng, dựng điều kiện tương đương, thay đổi từng biến và so sánh với test đối chứng. Sai thao tác/đầu vào thường được phát hiện khi đối chiếu steps và dữ liệu; sai cấu hình được xác nhận bằng cách so rule thực tế với thiết kế đã duyệt; lỗi tích hợp cần truy theo source event, payload, mapping, queue, target commit và business response.

Không quy lỗi cho người dùng khi chưa kiểm tra cấu hình và dữ liệu. Không thay đổi production để thử. Không retry message có trạng thái chưa rõ. Một kết luận tốt phải có transaction ID, môi trường, bước tái hiện, expected/actual result, bằng chứng và giới hạn của phép thử. Khi nguyên nhân vượt phạm vi, chuyển đúng resolver group nhưng vẫn giữ một incident owner điều phối tới khi vấn đề được xác nhận và đóng.
